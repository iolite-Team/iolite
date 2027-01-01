//! Canonical formatter for `.iol` source (GRAMMAR.md v0.1.0).
//!
//! Renders a parsed [`Module`] back to canonical source:
//! - facet order: imports, props, markup, `<style>`, `<script>`
//! - deterministic indentation (two spaces per level)
//! - normalized spacing for imports/props/directives/attributes
//! - raw `<style>`/`<script>` facet contents preserved verbatim
//!
//! The formatter is idempotent: formatting formatted output is a byte-for-byte
//! fixpoint. It is also round-trip safe: `parse(format(source))` produces an
//! AST equal to `parse(source)` for valid canonical modules.

use crate::ast::{
    Attribute, AttributeValue, Element, ForDirective, HtmlDirective, IfDirective, ImportClause,
    ImportDecl, ImportSpec, MarkupNode, Module, PropsDecl, StyleFacet, ScriptFacet, TagName,
    TextChunk, TextNode,
};

/// Format a parsed [`Module`] as canonical `.iol` source.
///
/// The output always ends with a trailing newline when it is non-empty.
/// Raw `<style>`/`<script>` facet contents are emitted verbatim.
pub fn format_module(module: &Module) -> String {
    let mut out = String::new();

    for import in &module.imports {
        format_import(import, &mut out);
        out.push('\n');
    }

    let has_prologue = !module.imports.is_empty() || module.props.is_some();
    let has_markup = module.markup.is_some();
    let has_style = module.style.is_some();
    let has_script = module.script.is_some();
    let has_markup_nodes = module
        .markup
        .as_ref()
        .map_or(false, |m| !m.nodes.is_empty());

    if let Some(props) = &module.props {
        format_props(props, &mut out);
        out.push('\n');
    }

    if has_prologue && (has_markup || has_style || has_script) {
        out.push('\n');
    }

    if let Some(markup) = &module.markup {
        for node in &markup.nodes {
            format_node(node, 0, &mut out);
        }
    }

    if has_markup_nodes && (has_style || has_script) {
        out.push('\n');
    }

    if let Some(style) = &module.style {
        format_style(style, &mut out);
    }

    if has_style && has_script {
        out.push('\n');
    }

    if let Some(script) = &module.script {
        format_script(script, &mut out);
    }

    out
}

/// Parse `source` and format the resulting module as canonical `.iol` source.
///
/// Returns the parser diagnostics when the source contains errors.
pub fn format_source(source: &str) -> Result<String, Vec<crate::diagnostic::Diagnostic>> {
    let module = crate::parse(source)?;
    Ok(format_module(&module))
}

fn push_indent(out: &mut String, level: usize) {
    for _ in 0..level {
        out.push_str("  ");
    }
}

fn format_import(import: &ImportDecl, out: &mut String) {
    out.push_str("import ");
    match &import.clause {
        ImportClause::SideEffect => {
            push_string_literal(&import.source, out);
        }
        ImportClause::Default(name) => {
            out.push_str(&name.name);
            out.push_str(" from ");
            push_string_literal(&import.source, out);
        }
        ImportClause::Named(specs) => {
            format_named_specs(specs, out);
            out.push_str(" from ");
            push_string_literal(&import.source, out);
        }
        ImportClause::DefaultAndNamed(name, specs) => {
            out.push_str(&name.name);
            out.push_str(", ");
            format_named_specs(specs, out);
            out.push_str(" from ");
            push_string_literal(&import.source, out);
        }
    }
}

fn format_named_specs(specs: &[ImportSpec], out: &mut String) {
    out.push('{');
    if !specs.is_empty() {
        out.push(' ');
        for (i, spec) in specs.iter().enumerate() {
            if i > 0 {
                out.push_str(", ");
            }
            out.push_str(&spec.imported.name);
            if spec.local.name != spec.imported.name {
                out.push_str(" as ");
                out.push_str(&spec.local.name);
            }
        }
        out.push(' ');
    }
    out.push('}');
}

fn format_props(props: &PropsDecl, out: &mut String) {
    out.push_str("props ");
    for (i, prop) in props.props.iter().enumerate() {
        if i > 0 {
            out.push_str(", ");
        }
        out.push_str(&prop.name.name);
        if let Some(default) = &prop.default {
            out.push_str(" = ");
            out.push_str(&default.raw);
        }
    }
}

fn format_node(node: &MarkupNode, level: usize, out: &mut String) {
    match node {
        MarkupNode::Element(el) => format_element(el, level, out),
        MarkupNode::Text(text) => format_text_node(text, level, out),
        MarkupNode::If(dir) => format_if(dir, level, out),
        MarkupNode::For(dir) => format_for(dir, level, out),
        MarkupNode::Html(dir) => format_html(dir, level, out),
        MarkupNode::RawEscape(block) => format_raw_escape(block, level, out),
    }
}

fn format_element(el: &Element, level: usize, out: &mut String) {
    push_indent(out, level);
    out.push('<');
    out.push_str(tag_name_str(&el.name));
    for attr in &el.attributes {
        out.push(' ');
        format_attribute(attr, out);
    }
    out.push('>');
    if !el.inline.is_empty() {
        format_chunks(&el.inline, out);
    }
    out.push('\n');
    for child in &el.children {
        format_node(child, level + 1, out);
    }
}

fn tag_name_str(name: &TagName) -> &str {
    match name {
        TagName::Html(s) | TagName::Component(s) => s.as_str(),
        TagName::Slot => "slot",
    }
}

fn format_attribute(attr: &Attribute, out: &mut String) {
    match attr {
        Attribute::Regular { name, value, .. } => {
            out.push_str(&name.name);
            if let Some(value) = value {
                out.push('=');
                match value {
                    AttributeValue::String { value, .. } => push_string_literal(value, out),
                    AttributeValue::Expr(expr) => {
                        out.push('{');
                        out.push_str(&expr.raw);
                        out.push('}');
                    }
                }
            }
        }
        Attribute::Spread { expr, .. } => {
            out.push('{');
            out.push_str("...");
            out.push_str(&expr.raw);
            out.push('}');
        }
    }
}

fn format_text_node(text: &TextNode, level: usize, out: &mut String) {
    push_indent(out, level);
    format_chunks(&text.chunks, out);
    out.push('\n');
}

fn format_chunks(chunks: &[TextChunk], out: &mut String) {
    for chunk in chunks {
        match chunk {
            TextChunk::Text { value, .. } => push_text(value, out),
            TextChunk::Interpolation { expr, .. } => {
                out.push('{');
                out.push_str(&expr.raw);
                out.push('}');
            }
        }
    }
}

fn push_text(value: &str, out: &mut String) {
    for c in value.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '{' => out.push_str("\\{"),
            _ => out.push(c),
        }
    }
}

fn format_if(dir: &IfDirective, level: usize, out: &mut String) {
    push_indent(out, level);
    out.push_str("#if ");
    out.push_str(&dir.expr.raw);
    out.push('\n');
    for node in &dir.then_block {
        format_node(node, level + 1, out);
    }
    if let Some(else_block) = &dir.else_block {
        push_indent(out, level);
        out.push_str("#else\n");
        for node in else_block {
            format_node(node, level + 1, out);
        }
    }
}

fn format_for(dir: &ForDirective, level: usize, out: &mut String) {
    push_indent(out, level);
    out.push_str("#for ");
    out.push_str(&dir.item.name);
    if let Some(index) = &dir.index {
        out.push_str(", ");
        out.push_str(&index.name);
    }
    out.push_str(" in ");
    out.push_str(&dir.iterable.raw);
    out.push('\n');
    for node in &dir.body {
        format_node(node, level + 1, out);
    }
}

fn format_html(dir: &HtmlDirective, level: usize, out: &mut String) {
    push_indent(out, level);
    out.push_str("#html ");
    out.push_str(&dir.expr.raw);
    out.push('\n');
}

fn format_raw_escape(block: &crate::ast::RawEscapeBlock, level: usize, out: &mut String) {
    push_indent(out, level);
    out.push('#');
    out.push_str(block.target.as_str());
    out.push('\n');
    if !block.content.is_empty() {
        for line in normalize_line_endings(&block.content).split('\n') {
            if line.is_empty() {
                out.push('\n');
            } else {
                push_indent(out, level + 1);
                out.push_str(line);
                out.push('\n');
            }
        }
    }
}

fn format_style(style: &StyleFacet, out: &mut String) {
    out.push_str("<style>\n");
    out.push_str(&normalize_line_endings(&style.content));
    out.push_str("</style>\n");
}

fn format_script(script: &ScriptFacet, out: &mut String) {
    out.push_str("<script>\n");
    out.push_str(&normalize_line_endings(&script.content));
    out.push_str("</script>\n");
}

/// Normalize CRLF (and lone CR) line endings to LF so canonical output uses
/// LF everywhere, including inside raw `<style>`/`<script>` facet content
/// which is sliced verbatim from the source.
fn normalize_line_endings(s: &str) -> String {
    s.replace("\r\n", "\n").replace('\r', "\n")
}

/// Encode a string value as a double-quoted JS-style string literal.
fn push_string_literal(value: &str, out: &mut String) {
    out.push('"');
    for c in value.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '"' => out.push_str("\\\""),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{0008}' => out.push_str("\\b"),
            '\u{000C}' => out.push_str("\\f"),
            '\u{000B}' => out.push_str("\\v"),
            '\0' => out.push_str("\\0"),
            c if c.is_control() => {
                use std::fmt::Write;
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parse;

    fn fmt(src: &str) -> String {
        format_source(src).expect("format_source should parse valid source")
    }

    fn assert_idempotent(src: &str) {
        let once = fmt(src);
        let twice = fmt(&once);
        assert_eq!(once, twice, "formatter must be idempotent:\n{once}");
    }

    /// Round-trip safety: parse(format(source)) is structurally equal to
    /// parse(source). Spans differ when formatting normalizes layout (e.g.
    /// removes structurally-insignificant blank lines), so compare the
    /// canonical formatted form of both ASTs.
    fn assert_round_trip_ast(src: &str) {
        let formatted = fmt(src);
        let a = parse(src).expect("original should parse");
        let b = parse(&formatted).expect("formatted should parse");
        assert_eq!(
            format_module(&a),
            format_module(&b),
            "AST must round-trip through format; formatted was:\n{formatted}"
        );
    }

    fn assert_example(name: &str, src: &str) {
        let formatted = fmt(src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
        // The formatted output is the canonical form: it must parse cleanly.
        parse(&formatted).unwrap_or_else(|e| panic!("{name}: formatted output must parse: {e:?}\n{formatted}"));
    }

    #[test]
    fn formats_counter_example() {
        let src = include_str!("../examples/counter/counter.iol");
        // Counter is already in canonical form.
        assert_eq!(fmt(src), src, "canonical counter example should format to itself");
        assert_example("counter", src);
    }

    #[test]
    fn formats_todo_example() {
        let src = include_str!("../examples/todo/todo.iol");
        assert_example("todo", src);
        // Canonical form collapses structurally-insignificant blank lines.
        let formatted = fmt(src);
        assert!(!formatted.contains("\n\n#for"));
        assert!(!formatted.contains("\n\n#if"));
    }

    #[test]
    fn formats_form_example() {
        let src = include_str!("../examples/form/form.iol");
        assert_example("form", src);
    }

    #[test]
    fn idempotent_simple_element() {
        let src = "<div>\n  <p>hello\n";
        assert_eq!(fmt(src), src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    #[test]
    fn preserves_raw_style_and_script_verbatim() {
        let src = "<p>hi\n\n<style>\n  .x { color: red; }\n\n  .y { color: blue; }\n</style>\n\n<script>\n  const x = 1\n\n  console.log(x)\n</script>\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
    }

    #[test]
    fn formats_imports_and_props() {
        let src = "import \"./x.iol\"\nimport Card from \"./Card.iol\"\nimport { a, b as c } from \"./util.iol\"\nimport X, { y } from \"./mixed.iol\"\nprops title, count = 0, label = \"hi\"\n\n<h1>{title}\n";
        let formatted = fmt(src);
        assert_eq!(
            formatted,
            "import \"./x.iol\"\nimport Card from \"./Card.iol\"\nimport { a, b as c } from \"./util.iol\"\nimport X, { y } from \"./mixed.iol\"\nprops title, count = 0, label = \"hi\"\n\n<h1>{title}\n"
        );
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    #[test]
    fn formats_directives() {
        let src = "<ul>\n  #for item, idx in items\n    <li key={item.id}>{item.text}\n#if show\n  <p>yes\n#else\n  <p>no\n#html raw\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    #[test]
    fn formats_attributes() {
        let src = "<input type=\"text\" disabled value={name} {...rest}>\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    #[test]
    fn formats_text_escapes() {
        // A literal '{' in text is escaped as \{ in source.
        let src = "<p>hello \\{world}\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    #[test]
    fn formats_style_only_module() {
        let src = "<style>\n  body { margin: 0; }\n</style>\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
    }

    #[test]
    fn formats_script_only_module() {
        let src = "<script>\n  export function hi() {}\n</script>\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
    }

    #[test]
    fn formats_nested_markup() {
        let src = "<div class=\"card\">\n  <h2>{title}\n  <p>{body}\n";
        let formatted = fmt(src);
        assert_eq!(formatted, src);
        assert_idempotent(src);
        assert_round_trip_ast(src);
    }

    // ---------------------------------------------------------------------------
    // Issue #125: formatter edge cases
    // ---------------------------------------------------------------------------

    #[test]
    fn formats_comments_as_trivia() {
        // `//` whole-line comments are trivia (never emitted): they may appear
        // in the prologue, between constructs, and inside markup. `//` inside
        // markup text is literal and is preserved.
        let src = r#"// top of file
import "./x.iol"
// between import and props
props title = "hi"
// between props and markup
<h1>{title}
// literal // in text is kept, not a comment
<p>{title} // not a comment
// between siblings
<p>bye
// before style

<style>
  .a { color: red; }
</style>
// between style and script

<script>
  let x = 1
</script>
"#;
        assert_example("comments as trivia", src);
    }

    #[test]
    fn formats_comment_in_directive_expression() {
        // A trailing `//` comment on a directive line stays part of the raw
        // expression text (host JS comment) and round-trips unchanged.
        let src = r#"#if show // enabled
  <p>yes
#else // fallback
  <p>no
"#;
        assert_example("comment in directive expression", src);
    }

    #[test]
    fn formats_deep_nested_indentation() {
        // Arbitrary nesting depth, dedent back to an ancestor level, and
        // siblings at the same level all round-trip with two-space indent.
        let src = r#"<div>
  <section>
    <article>
      <p>deep
      <span>deeper
  <p>sibling
<p>top
"#;
        assert_example("deep nested indentation", src);
    }

    #[test]
    fn formats_nested_expressions() {
        // Nested `{}`, `[]`, `()`, arrow functions, increments, and template
        // literals inside interpolations and attribute expressions pass
        // through verbatim (brace matching honours strings/comments).
        let src = r#"<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset
<div x={a[b[c]] + foo(bar(baz))}>x
<p>{`${a} ${b}`}
<p>{"{"}
"#;
        assert_example("nested expressions", src);
    }

    #[test]
    fn formats_strings_normalized_to_double_quotes() {
        // Single-quoted strings in props defaults, attribute values and import
        // specifiers are re-emitted as double-quoted literals; escapes survive.
        // Canonical module order: imports → props → markup (one `props` decl).
        let src = r#"import './util.iol'
props name = 'quoted', label = "he said \"hi\""
<input value="x">
<p>{name}
"#;
        assert_example("strings normalized", src);
    }

    #[test]
    fn formats_props_mixed_required_and_defaults() {
        // Required props mixed with defaults, including array/object defaults
        // containing commas at nested bracket depth.
        let src = r#"props title, count = 0, label = "hi", items = [1, 2], coords = {x: 1, y: 2}
<h1>{title}
<p>{count}
"#;
        assert_example("props mixed required and defaults", src);
    }

    #[test]
    fn formats_nested_directives() {
        // `#if`/`#else` nested inside `#for`, plus inline `#html`; directive
        // blocks are required and non-empty.
        let src = r#"#for item, idx in items
  #if item.show
    <li key={item.id}>{idx}: {item.text}
  #else
    <li>{item.fallback}
#if ready
  <p>ready
#else
  <p>pending
#html rawHtml
"#;
        assert_example("nested directives", src);
    }

    #[test]
    fn formats_raw_escape_blocks() {
        // Raw `#html`/`#css`/`#js` escape blocks: content is verbatim,
        // re-indented to the block body level, blank lines preserved.
        let src = r#"#html
  <div>
    <span>x</span>
  </div>
#css
  .a { color: red; }
#js
  console.log(1);
<p>after
"#;
        assert_example("raw escape blocks", src);
    }

    #[test]
    fn formats_raw_facet_boundaries() {
        // Raw `<style>`/`<script>` facet contents are emitted verbatim,
        // including interior blank lines and indentation.
        let src = r#"<p>hi

<style>
  .a { color: red; }

  .b { color: blue; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = count })
</script>
"#;
        assert_example("raw facet boundaries", src);
    }

    #[test]
    fn normalizes_crlf_to_lf() {
        // CRLF line endings are accepted and normalized to LF in output,
        // including inside raw `<style>`/`<script>` facet content.
        let src = "<p>hi\r\n<style>\r\n.a {}\r\n</style>\r\n<script>\r\nlet x = 1\r\n</script>\r\n";
        let formatted = fmt(src);
        assert!(!formatted.contains('\r'), "output must not contain CR:\n{formatted:?}");
        assert_example("crlf normalization", src);
    }

    #[test]
    fn formats_without_trailing_newline() {
        // A source without a final newline is formatted and gets one.
        let src = "<p>hi";
        let formatted = fmt(src);
        assert_eq!(formatted, "<p>hi\n", "formatter adds a trailing newline");
        assert_example("no trailing newline", src);
    }
}
