//! Iolite compiler core.
//!
//! Phase 0 skeleton: the grammar is not frozen (docs/SPEC.md), so there is no
//! real parser or code generator yet. This module records the implementation
//! language decision (Rust, not JavaScript — issue #20) and provides the
//! transpiler entry point that the real implementation grows out of.
//!
//! Only the compiler core is Rust. The runtime helper layer
//! (signals/effects/list reconciliation/shared stores) remains authored
//! JavaScript/TypeScript per docs/plan.md §D14.

/// One `.iol` source file transpiled into the three outputs a browser needs.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Output {
    pub html: String,
    pub css: String,
    pub js: String,
}

/// Transpile a single `.iol` source into HTML, CSS and JS.
///
/// Phase 0 behaviour: nothing is parsed yet, so the source is returned as a
/// raw HTML passthrough with empty CSS and JS. Real parsing and emission land
/// once the grammar sketch is frozen.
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
    fn transpile_returns_source_as_html_passthrough() {
        let out = transpile("app \"Counter\"\n  h1 \"Counter\"\n");
        assert_eq!(
            out.html,
            "app \"Counter\"\n  h1 \"Counter\"\n"
        );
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
