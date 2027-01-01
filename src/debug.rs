//! Debug artifact generation: JSON dumps of the parsed AST and of the
//! source-to-output mapping (issue #143).
//!
//! The debug mode is opt-in (`iolite build --debug <file.iol>`): it writes
//! the normal HTML/CSS/JS artifacts plus two JSON debug artifacts next to
//! the source: `<stem>.ast.json` (the parsed AST) and `<stem>.map.json`
//! (the source-to-output mapping). Both are deterministic: the same
//! source always produces byte-identical debug artifacts.

use std::path::Path;

use crate::ast::{
    Attribute, AttributeValue, Element, Expr, ForDirective, HtmlDirective, Ident, IfDirective,
    ImportClause, ImportDecl, ImportSpec, Markup, MarkupNode, Module, ModuleKind, PropsDecl,
    Prop, RawEscapeBlock, ScriptFacet, StyleFacet, TagName, TextChunk, TextNode,
};
use crate::span::{Position, Span};

// ---------------------------------------------------------------------------
// JSON value and rendering
// ---------------------------------------------------------------------------

/// A small JSON value used by the debug document writers.
#[derive(Debug, Clone)]
enum Json {
    Null,
    Bool(bool),
    Int(i64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

impl Json {
    fn null() -> Self {
        Json::Null
    }

    fn bool(value: bool) -> Self {
        Json::Bool(value)
    }

    fn int(value: i64) -> Self {
        Json::Int(value)
    }

    fn str(value: impl Into<String>) -> Self {
        Json::Str(value.into())
    }

    fn arr(items: Vec<Json>) -> Self {
        Json::Arr(items)
    }
}

/// Build one object field: `(key, value)`.
fn f(key: &str, value: Json) -> (String, Json) {
    (key.to_string(), value)
}

/// Build an object from `(key, value)` pairs, in order.
fn obj(pairs: Vec<(String, Json)>) -> Json {
    Json::Obj(pairs)
}

/// Render a JSON string literal.
fn render_json_string(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c.is_control() => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

impl Json {
    fn render(&self) -> String {
        match self {
            Json::Null => "null".to_string(),
            Json::Bool(b) => b.to_string(),
            Json::Int(n) => n.to_string(),
            Json::Str(s) => render_json_string(s),
            Json::Arr(items) => {
                let parts: Vec<String> = items.iter().map(|i| i.render()).collect();
                format!("[{}]", parts.join(","))
            }
            Json::Obj(fields) => {
                let parts: Vec<String> = fields
                    .iter()
                    .map(|(k, v)| format!("{}:{}", render_json_string(k), v.render()))
                    .collect();
                format!("{{{}}}", parts.join(","))
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Spans, positions, identifiers, expressions
// ---------------------------------------------------------------------------

fn position_json(p: &Position) -> Json {
    obj(vec![
        f("line", Json::int(p.line as i64)),
        f("column", Json::int(p.column as i64)),
        f("offset", Json::int(p.offset as i64)),
    ])
}

fn span_json(span: &Span) -> Json {
    obj(vec![
        f("start", position_json(&span.start)),
        f("end", position_json(&span.end)),
    ])
}

fn ident_json(ident: &Ident) -> Json {
    obj(vec![
        f("name", Json::str(ident.name.as_str())),
        f("span", span_json(&ident.span)),
    ])
}

fn expr_json(expr: &Expr) -> Json {
    obj(vec![
        f("raw", Json::str(expr.raw.as_str())),
        f("span", span_json(&expr.span)),
    ])
}

// ---------------------------------------------------------------------------
// AST node converters
// ---------------------------------------------------------------------------

fn module_kind_json(kind: &ModuleKind) -> Json {
    match kind {
        ModuleKind::Markup => obj(vec![f("kind", Json::str("Markup"))]),
        ModuleKind::Utility => obj(vec![f("kind", Json::str("Utility"))]),
        ModuleKind::StyleOnly => obj(vec![f("kind", Json::str("StyleOnly"))]),
    }
}

fn tag_name_json(name: &TagName) -> Json {
    match name {
        TagName::Html(s) => obj(vec![
            f("kind", Json::str("Html")),
            f("name", Json::str(s.as_str())),
        ]),
        TagName::Component(s) => obj(vec![
            f("kind", Json::str("Component")),
            f("name", Json::str(s.as_str())),
        ]),
        TagName::Slot => obj(vec![f("kind", Json::str("Slot"))]),
    }
}

fn import_clause_json(clause: &ImportClause) -> Json {
    match clause {
        ImportClause::SideEffect => obj(vec![f("kind", Json::str("SideEffect"))]),
        ImportClause::Default(ident) => obj(vec![
            f("kind", Json::str("Default")),
            f("ident", ident_json(ident)),
        ]),
        ImportClause::Named(specs) => obj(vec![
            f("kind", Json::str("Named")),
            f("specs", Json::arr(specs.iter().map(import_spec_json).collect())),
        ]),
        ImportClause::DefaultAndNamed(ident, specs) => obj(vec![
            f("kind", Json::str("DefaultAndNamed")),
            f("ident", ident_json(ident)),
            f("specs", Json::arr(specs.iter().map(import_spec_json).collect())),
        ]),
    }
}

fn import_spec_json(spec: &ImportSpec) -> Json {
    obj(vec![
        f("imported", ident_json(&spec.imported)),
        f("local", ident_json(&spec.local)),
        f("span", span_json(&spec.span)),
    ])
}

fn attribute_value_json(value: &AttributeValue) -> Json {
    match value {
        AttributeValue::String { value, span } => obj(vec![
            f("kind", Json::str("String")),
            f("value", Json::str(value.as_str())),
            f("span", span_json(span)),
        ]),
        AttributeValue::Expr(expr) => obj(vec![
            f("kind", Json::str("Expr")),
            f("expr", expr_json(expr)),
        ]),
    }
}

fn attribute_json(attr: &Attribute) -> Json {
    match attr {
        Attribute::Regular {
            name,
            value,
            span,
        } => obj(vec![
            f("kind", Json::str("Regular")),
            f("name", ident_json(name)),
            f(
                "value",
                match value {
                    Some(value) => attribute_value_json(value),
                    None => Json::null(),
                },
            ),
            f("span", span_json(span)),
        ]),
        Attribute::Spread { expr, span } => obj(vec![
            f("kind", Json::str("Spread")),
            f("expr", expr_json(expr)),
            f("span", span_json(span)),
        ]),
    }
}

fn text_chunk_json(chunk: &TextChunk) -> Json {
    match chunk {
        TextChunk::Text { value, span } => obj(vec![
            f("kind", Json::str("Text")),
            f("value", Json::str(value.as_str())),
            f("span", span_json(span)),
        ]),
        TextChunk::Interpolation { expr, span } => obj(vec![
            f("kind", Json::str("Interpolation")),
            f("expr", expr_json(expr)),
            f("span", span_json(span)),
        ]),
    }
}

fn text_node_json(node: &TextNode) -> Json {
    obj(vec![
        f("chunks", Json::arr(node.chunks.iter().map(text_chunk_json).collect())),
        f("span", span_json(&node.span)),
    ])
}

fn element_json(el: &Element) -> Json {
    obj(vec![
        f("name", tag_name_json(&el.name)),
        f("name_span", span_json(&el.name_span)),
        f("attributes", Json::arr(el.attributes.iter().map(attribute_json).collect())),
        f("inline", Json::arr(el.inline.iter().map(text_chunk_json).collect())),
        f("children", Json::arr(el.children.iter().map(markup_node_json).collect())),
        f("void", Json::bool(el.void)),
        f("open_span", span_json(&el.open_span)),
        f("span", span_json(&el.span)),
    ])
}

fn if_directive_json(dir: &IfDirective) -> Json {
    obj(vec![
        f("expr", expr_json(&dir.expr)),
        f(
            "then_block",
            Json::arr(dir.then_block.iter().map(markup_node_json).collect()),
        ),
        f(
            "else_block",
            match &dir.else_block {
                Some(block) => Json::arr(block.iter().map(markup_node_json).collect()),
                None => Json::null(),
            },
        ),
        f(
            "else_span",
            match &dir.else_span {
                Some(span) => span_json(span),
                None => Json::null(),
            },
        ),
        f("span", span_json(&dir.span)),
    ])
}

fn for_directive_json(dir: &ForDirective) -> Json {
    obj(vec![
        f("item", ident_json(&dir.item)),
        f(
            "index",
            match &dir.index {
                Some(ident) => ident_json(ident),
                None => Json::null(),
            },
        ),
        f("iterable", expr_json(&dir.iterable)),
        f("body", Json::arr(dir.body.iter().map(markup_node_json).collect())),
        f("span", span_json(&dir.span)),
    ])
}

fn html_directive_json(dir: &HtmlDirective) -> Json {
    obj(vec![
        f("expr", expr_json(&dir.expr)),
        f("span", span_json(&dir.span)),
    ])
}

fn raw_escape_block_json(block: &RawEscapeBlock) -> Json {
    obj(vec![
        f("target", Json::str(block.target.as_str())),
        f("content", Json::str(block.content.as_str())),
        f("span", span_json(&block.span)),
    ])
}

fn style_facet_json(facet: &StyleFacet) -> Json {
    obj(vec![
        f("content", Json::str(facet.content.as_str())),
        f("open_span", span_json(&facet.open_span)),
        f("content_span", span_json(&facet.content_span)),
        f(
            "close_span",
            match &facet.close_span {
                Some(span) => span_json(span),
                None => Json::null(),
            },
        ),
        f("span", span_json(&facet.span)),
    ])
}

fn script_facet_json(facet: &ScriptFacet) -> Json {
    obj(vec![
        f("content", Json::str(facet.content.as_str())),
        f("open_span", span_json(&facet.open_span)),
        f("content_span", span_json(&facet.content_span)),
        f(
            "close_span",
            match &facet.close_span {
                Some(span) => span_json(span),
                None => Json::null(),
            },
        ),
        f("span", span_json(&facet.span)),
    ])
}

fn import_decl_json(decl: &ImportDecl) -> Json {
    obj(vec![
        f("clause", import_clause_json(&decl.clause)),
        f("source", Json::str(decl.source.as_str())),
        f("source_span", span_json(&decl.source_span)),
        f("span", span_json(&decl.span)),
    ])
}

fn prop_json(prop: &Prop) -> Json {
    obj(vec![
        f("name", ident_json(&prop.name)),
        f(
            "default",
            match &prop.default {
                Some(expr) => expr_json(expr),
                None => Json::null(),
            },
        ),
        f("span", span_json(&prop.span)),
    ])
}

fn props_decl_json(decl: &PropsDecl) -> Json {
    obj(vec![
        f(
            "props",
            Json::arr(decl.props.iter().map(prop_json).collect()),
        ),
        f("span", span_json(&decl.span)),
    ])
}

fn markup_node_json(node: &MarkupNode) -> Json {
    match node {
        MarkupNode::Element(el) => obj(vec![
            f("kind", Json::str("Element")),
            f("element", element_json(el)),
        ]),
        MarkupNode::Text(text) => obj(vec![
            f("kind", Json::str("Text")),
            f("text", text_node_json(text)),
        ]),
        MarkupNode::If(dir) => obj(vec![
            f("kind", Json::str("If")),
            f("if", if_directive_json(dir)),
        ]),
        MarkupNode::For(dir) => obj(vec![
            f("kind", Json::str("For")),
            f("for", for_directive_json(dir)),
        ]),
        MarkupNode::Html(dir) => obj(vec![
            f("kind", Json::str("Html")),
            f("html", html_directive_json(dir)),
        ]),
        MarkupNode::RawEscape(block) => obj(vec![
            f("kind", Json::str("RawEscape")),
            f("raw_escape", raw_escape_block_json(block)),
        ]),
    }
}

fn markup_json(markup: &Markup) -> Json {
    obj(vec![
        f(
            "nodes",
            Json::arr(markup.nodes.iter().map(markup_node_json).collect()),
        ),
        f("span", span_json(&markup.span)),
    ])
}

fn module_json(module: &Module) -> Json {
    obj(vec![
        f(
            "imports",
            Json::arr(module.imports.iter().map(import_decl_json).collect()),
        ),
        f(
            "props",
            match &module.props {
                Some(props) => props_decl_json(props),
                None => Json::null(),
            },
        ),
        f(
            "markup",
            match &module.markup {
                Some(markup) => markup_json(markup),
                None => Json::null(),
            },
        ),
        f(
            "style",
            match &module.style {
                Some(facet) => style_facet_json(facet),
                None => Json::null(),
            },
        ),
        f(
            "script",
            match &module.script {
                Some(facet) => script_facet_json(facet),
                None => Json::null(),
            },
        ),
        f(
            "kind",
            match &module.kind {
                Some(kind) => module_kind_json(kind),
                None => Json::null(),
            },
        ),
        f("span", span_json(&module.span)),
    ])
}

// ---------------------------------------------------------------------------
// Mapping entries
// ---------------------------------------------------------------------------

/// One source construct and the output it maps to.
struct MappingEntry {
    kind: &'static str,
    source: String,
    target: Option<&'static str>,
}

fn collect_markup_entries(nodes: &[MarkupNode], entries: &mut Vec<MappingEntry>) {
    for node in nodes {
        match node {
            MarkupNode::RawEscape(block) => {
                entries.push(MappingEntry {
                    kind: "raw-escape",
                    source: block.span.to_string(),
                    target: Some(block.target.as_str()),
                });
            }
            _ => {
                entries.push(MappingEntry {
                    kind: "markup",
                    source: node.span().to_string(),
                    target: Some("html"),
                });
            }
        }
        match node {
            MarkupNode::Element(el) => collect_markup_entries(&el.children, entries),
            MarkupNode::If(dir) => {
                collect_markup_entries(&dir.then_block, entries);
                if let Some(else_block) = &dir.else_block {
                    collect_markup_entries(else_block, entries);
                }
            }
            MarkupNode::For(dir) => collect_markup_entries(&dir.body, entries),
            _ => {}
        }
    }
}

fn mapping_entries(module: &Module) -> Vec<MappingEntry> {
    let mut entries: Vec<MappingEntry> = Vec::new();
    for decl in &module.imports {
        entries.push(MappingEntry {
            kind: "import",
            source: decl.span.to_string(),
            target: None,
        });
    }
    if let Some(props) = &module.props {
        for prop in &props.props {
            entries.push(MappingEntry {
                kind: "prop",
                source: prop.span.to_string(),
                target: Some("html"),
            });
        }
    }
    if let Some(markup) = &module.markup {
        collect_markup_entries(&markup.nodes, &mut entries);
    }
    if let Some(style) = &module.style {
        entries.push(MappingEntry {
            kind: "style",
            source: style.span.to_string(),
            target: Some("css"),
        });
    }
    if let Some(script) = &module.script {
        entries.push(MappingEntry {
            kind: "script",
            source: script.span.to_string(),
            target: Some("js"),
        });
    }
    entries
}

// ---------------------------------------------------------------------------
// Public debug artifact writers
// ---------------------------------------------------------------------------

/// Render the parsed AST as a deterministic JSON document.
pub fn ast_document(module: &Module) -> String {
    let json = module_json(module);
    format!("{}\n", json.render())
}

/// Render the source-to-output mapping as a deterministic JSON document.
///
/// The document records the output file mapping (source stem plus the
/// html/css/js extensions) and one entry per source construct with its
/// source span and target output (or `null` for constructs with no
/// output of their own, such as imports).
pub fn mapping_document(module: &Module, source: &str) -> String {
    let entries = mapping_entries(module);
    let stem = Path::new(source)
        .file_stem()
        .map(|stem| stem.to_string_lossy().into_owned())
        .unwrap_or_else(|| source.to_string());
    let files: Vec<(String, Json)> = ["html", "css", "js"]
        .iter()
        .map(|ext| (ext.to_string(), Json::str(format!("{stem}.{ext}"))))
        .collect();
    let mappings = Json::arr(
        entries
            .iter()
            .map(|entry| {
                obj(vec![
                    f("kind", Json::str(entry.kind)),
                    f("source", Json::str(entry.source.clone())),
                    f(
                        "target",
                        match entry.target {
                            Some(target) => Json::str(target),
                            None => Json::null(),
                        },
                    ),
                ])
            })
            .collect(),
    );
    let doc = obj(vec![
        f("version", Json::int(1)),
        f("source", Json::str(source)),
        f("files", obj(files)),
        f("mappings", mappings),
    ]);
    format!("{}\n", doc.render())
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parse;

    fn parse_source(src: &str) -> Module {
        parse(src).expect("test source should parse")
    }

    #[test]
    fn ast_document_is_json_shaped_and_contains_nodes() {
        let module = parse_source("<h1>hi</h1>\n");
        let doc = ast_document(&module);
        assert!(doc.contains("\"kind\":\"Element\""), "ast: {doc}");
        assert!(doc.contains("\"name\":\"h1\""), "ast: {doc}");
        // Deterministic: the same module renders identically.
        assert_eq!(doc, ast_document(&module));
    }

    #[test]
    fn mapping_document_records_constructs_with_targets() {
        let module = parse_source("<h1>hi</h1>\n");
        let doc = mapping_document(&module, "app.iol");
        assert!(doc.contains("\"version\":1"), "map: {doc}");
        assert!(doc.contains("\"source\":\"app.iol\""), "map: {doc}");
        assert!(doc.contains("\"target\":\"html\""), "map: {doc}");
        assert!(doc.contains("\"kind\":\"markup\""), "map: {doc}");
    }

    #[test]
    fn mapping_document_targets_follow_output_concerns() {
        let src = "<style>\nh1 { color: red; }\n</style>\n<script>\nlet a = state(0)\n</script>\n";
        let module = parse_source(src);
        let doc = mapping_document(&module, "app.iol");
        assert!(doc.contains("\"kind\":\"style\""), "map: {doc}");
        assert!(doc.contains("\"target\":\"css\""), "map: {doc}");
        assert!(doc.contains("\"kind\":\"script\""), "map: {doc}");
        assert!(doc.contains("\"target\":\"js\""), "map: {doc}");
    }
}
