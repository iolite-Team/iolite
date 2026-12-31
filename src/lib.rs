//! Iolite compiler core.
//!
//! Phase 1 (issue #27): a lexer and parser for the frozen grammar
//! (`docs/GRAMMAR.md` v0.1.0). [`parse`] turns one `.iol` source into a typed
//! [`ast::Module`] plus positioned [`diagnostic::Diagnostic`]s. There is no
//! transpilation/code generation yet — that is Phase 2.
//!
//! The Phase 0 [`transpile`] entry point is retained as the original
//! passthrough so the CLI keeps working until the emitter lands.
//!
//! Only the compiler core is Rust. The runtime helper layer
//! (signals/effects/list reconciliation/shared stores) remains authored
//! JavaScript/TypeScript per docs/plan.md §D14.

pub mod ast;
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
    Prop, PropsDecl, ScriptFacet, StyleFacet, TagName, TextChunk, TextNode,
};
pub use diagnostic::{Diagnostic, Diagnostics, Severity};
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
/// Phase 0 behaviour: nothing is emitted yet, so the source is returned as a
/// raw HTML passthrough with empty CSS and JS. Real parsing and emission land
/// in Phase 2 (the parser itself already exists — see [`parse`]).
pub fn transpile(source: &str) -> Output {
    Output {
        html: source.to_string(),
        css: String::new(),
        js: String::new(),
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
    fn transpile_returns_source_as_html_passthrough() {
        let out = transpile("app \"Counter\"\n  h1 \"Counter\"\n");
        assert_eq!(out.html, "app \"Counter\"\n  h1 \"Counter\"\n");
        assert!(out.css.is_empty());
        assert!(out.js.is_empty());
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
        let source = "app \"Counter\"\n  p @count\n";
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
    fn transpile_preserves_special_characters_exactly() {
        let source = "app \"Q & A\"\n  p \"say \\\"hi\\\"\"\n";
        let out = transpile(source);
        assert_eq!(out.html, source);
        assert!(out.css.is_empty());
        assert!(out.js.is_empty());
    }
}
