//! Iolite compiler core.
//!
//! Phase 1 (issue #27): a lexer and parser for the frozen grammar
//! (`docs/GRAMMAR.md` v0.1.0). [`parse`] turns one `.iol` source into a typed
//! [`ast::Module`] plus positioned [`diagnostic::Diagnostic`]s.
//!
//! Phase 2 (issue #57): [`transpile`] emits HTML, CSS and JS from the same
//! parsed `.iol` source (structure/style/state+handlers).
//!
//! Only the compiler core is Rust. The runtime helper layer
//! (signals/effects/list reconciliation/shared stores) remains authored
//! JavaScript/TypeScript per docs/plan.md §D14.

pub mod ast;
pub mod codegen;
pub mod debug;
pub mod diagnostic;
pub mod expr;
pub mod format;
pub mod lexer;
pub mod parser;
pub mod span;
pub mod token;

pub use ast::{
    derive_module_kind, Attribute, AttributeValue, Element, Expr, ForDirective, HtmlDirective,
    IfDirective, ImportClause, ImportDecl, ImportSpec, Markup, MarkupNode, Module, ModuleKind,
    Prop, PropsDecl, RawEscapeBlock, RawEscapeTarget, ScriptFacet, StyleFacet, TagName, TextChunk,
    TextNode,
};
pub use diagnostic::{Code, Diagnostic, DiagnosticReport, Diagnostics, Severity};
pub use format::{format_module, format_source};
pub use parser::Parser;
pub use span::{Position, Span};
pub use token::{Token, TokenKind};

/// Parse a `.iol` source into a typed [`Module`].
///
/// Returns `Err(diagnostics)` when the lexer/parser produced any error
/// diagnostic; the diagnostics always carry source positions. Use
/// [`parse_recovering`] if you want the best-effort AST even when the source
/// is invalid.
///
/// A leading UTF-8 BOM is stripped (GRAMMAR.md §2); LF and CRLF are both
/// accepted.
pub fn parse(source: &str) -> Result<Module, Vec<Diagnostic>> {
    let (module, diagnostics) = parse_recovering(source);
    if diagnostics.iter().any(|d| d.severity == Severity::Error) {
        Err(diagnostics)
    } else {
        Ok(module)
    }
}

/// Parse without treating diagnostics as failure: always returns the
/// best-effort [`Module`] and every diagnostic collected.
pub fn parse_recovering(source: &str) -> (Module, Vec<Diagnostic>) {
    let source = source.strip_prefix('\u{feff}').unwrap_or(source);
    let mut parser = Parser::new(source);
    let module = parser.parse_module();
    (module, parser.finish().into_vec())
}

/// One `.iol` source file transpiled into the three outputs a browser needs.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Output {
    pub html: String,
    pub css: String,
    pub js: String,
}

/// Transpile a single `.iol` source into HTML, CSS and JS.
///
/// Parses the source (best-effort) and emits:
/// - `html`: rendered markup structure
/// - `css`: the raw `<style>` facet content
/// - `js`: the raw `<script>` facet content plus markup event-handler bindings
///
/// The three outputs are produced from the same source and are deterministic.
pub fn transpile(source: &str) -> Output {
    let (module, _) = parse_recovering(source);
    let out = codegen::emit(&module);
    Output {
        html: out.html,
        css: out.css,
        js: out.js,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_entry_point_accepts_counter_example() {
        let src = "props title = \"X\"\n<h1>{title}\n<style>\na{}\n</style>\n<script>\nlet x = state(0)\n</script>\n";
        let module = parse(src).expect("counter-like module should parse");
        assert_eq!(module.kind, Some(ModuleKind::Markup));
        assert!(module.style.is_some());
        assert!(module.script.is_some());
    }

    #[test]
    fn parse_entry_point_rejects_empty_module() {
        let err = parse("").expect_err("empty source must be rejected");
        assert!(err.iter().any(|d| d.message.contains("empty module")));
    }

    #[test]
    fn bom_and_crlf_are_accepted() {
        let src = "\u{feff}<p>hi\r\n<style>\r\na{}\r\n</style>\r\n";
        let module = parse(src).expect("BOM + CRLF should parse");
        assert_eq!(module.kind, Some(ModuleKind::Markup));
    }

    #[test]
    fn transpile_produces_html_css_js_from_same_source() {
        let src = r#"props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<style>
  button { padding: .5rem 1rem; border-radius: .5rem; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = `${title}: ${count}` })
</script>
"#;
        let out = transpile(src);
        // HTML structure
        assert!(out.html.contains("<h1>Counter</h1>"), "html: {}", out.html);
        assert!(out.html.contains("<p>Count:"), "html: {}", out.html);
        assert!(out.html.contains("<button"), "html: {}", out.html);
        // CSS from style facet
        assert!(
            out.css.contains("button { padding: .5rem 1rem; border-radius: .5rem; }"),
            "css: {}",
            out.css
        );
        // JS from script facet + handlers
        assert!(out.js.contains("let count = state(0)"), "js: {}", out.js);
        assert!(
            out.js.contains("addEventListener(\"click\""),
            "js should contain handler binding: {}",
            out.js
        );
    }

    #[test]
    fn transpile_empty_source_produces_empty_outputs() {
        let out = transpile("");
        assert_eq!(out.html, "");
        assert!(out.css.is_empty());
        assert!(out.js.is_empty());
    }

    #[test]
    fn transpile_is_deterministic() {
        let source = "<p>Hello\n<style>\np { color: red; }\n</style>\n";
        assert_eq!(transpile(source), transpile(source));
    }

    #[test]
    fn output_fields_are_independent() {
        let out = Output {
            html: "<h1>hi</h1>".to_string(),
            css: "h1{color:red}".to_string(),
            js: "console.log(1);".to_string(),
        };
        assert_eq!(out.html, "<h1>hi</h1>");
        assert_eq!(out.css, "h1{color:red}");
        assert_eq!(out.js, "console.log(1);");
    }

    #[test]
    fn transpile_style_only_module_emits_css() {
        let src = "<style>\nbody { margin: 0; }\n</style>\n";
        let out = transpile(src);
        assert!(out.html.is_empty());
        assert!(out.css.contains("body { margin: 0; }"));
        assert!(out.js.is_empty());
    }
}
