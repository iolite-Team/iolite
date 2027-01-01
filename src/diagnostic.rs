//! Diagnostics produced by the lexer and parser.
//!
//! Every diagnostic carries a human-readable message and a source [`Span`];
//! diagnostics emitted by the lexer and parser additionally carry a stable
//! [`Code`] (part of the machine-readable contract of `iolite check
//! --format json`, docs/COMPILATION.md). Grammar v0.1.0 §12 freezes these
//! codes: once assigned, a code's spelling and meaning do not change, even
//! if the message text is reworded.

use crate::span::Span;
use std::fmt;

/// Severity of a diagnostic. The v0.1.0 parser only emits errors today; the
/// variant exists so later checker passes can add warnings without changing
/// the type.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Severity {
    Error,
    Warning,
}

/// Stable diagnostic code.
///
/// Codes are namespaced by origin (`lexer.*`, `parser.*`) and are emitted in
/// the JSON report of `iolite check --format json` so agents and tooling can
/// match on a stable identifier rather than parsing human-readable text.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Code {
    // --- lexer (docs/GRAMMAR.md §2) ---
    LexerUnterminatedBlockComment,
    LexerUnexpectedCharacter,
    LexerUnterminatedString,
    LexerUnterminatedTemplate,
    // --- parser (docs/GRAMMAR.md §3-§9) ---
    ParserEmptyModule,
    ParserPropsWithoutMarkup,
    ParserDuplicateProps,
    ParserSelfClosingTag,
    ParserDuplicateFacet,
    ParserFacetOrder,
    ParserImportAfterMarkup,
    ParserUnexpectedContentAfterMarkup,
    ParserExpectedImportKeyword,
    ParserNamespaceImportsNotSupported,
    ParserMalformedImportDeclaration,
    ParserMissingImportModuleSpecifier,
    ParserUnexpectedTokenInImport,
    ParserUnterminatedImportList,
    ParserExpectedImportedName,
    ParserExpectedLocalName,
    ParserExpectedCommaBetweenImportSpecifiers,
    ParserBarePropsDeclaration,
    ParserExpectedPropName,
    ParserInvalidPropName,
    ParserExpectedDefaultExpression,
    ParserUnexpectedTokenInPropDeclaration,
    ParserUnexpectedAfterPropName,
    ParserDuplicateProp,
    ParserUnexpectedIndentation,
    ParserTabInIndentation,
    ParserEmptyInterpolation,
    ParserUnterminatedInterpolation,
    ParserClosingTagNotAllowed,
    ParserHtmlCommentNotAllowed,
    ParserInvalidTagName,
    ParserInvalidComponentName,
    ParserInvalidTagChar,
    ParserFacetUsedAsElement,
    ParserUnterminatedOpeningTag,
    ParserDuplicateAttribute,
    ParserInlineContentAndChildBlock,
    ParserVoidElementWithContent,
    ParserAttributeBracesMustBeSpread,
    ParserUnterminatedAttributeExpression,
    ParserExpectedAttributeName,
    ParserExpectedAttributeValue,
    ParserUnterminatedAttributeString,
    ParserUnterminatedBraceExpression,
    ParserUnquotedAttributeValue,
    ParserUnknownDirective,
    ParserElseWithoutIfBlock,
    ParserElseTakesNoExpression,
    ParserElseIfNotSupported,
    ParserForRequiresLoopVariable,
    ParserExpectedIndexIdentifier,
    ParserExpectedInKeyword,
    ParserForRequiresIterable,
    ParserUnclosedFacet,
    ParserDirectiveRequiresChildBlock,
    ParserDirectiveRequiresCondition,
    ParserRawEscapeRequiresContent,
    ParserSingleLineDirectiveWithChildBlock,
    ParserRawEscapeTakesNoInlineExpression,
}

impl Code {
    /// The machine-readable spelling of the code, e.g. `parser.empty-module`.
    pub fn as_str(self) -> &'static str {
        match self {
            Code::LexerUnterminatedBlockComment => "lexer.unterminated-block-comment",
            Code::LexerUnexpectedCharacter => "lexer.unexpected-character",
            Code::LexerUnterminatedString => "lexer.unterminated-string",
            Code::LexerUnterminatedTemplate => "lexer.unterminated-template",
            Code::ParserEmptyModule => "parser.empty-module",
            Code::ParserPropsWithoutMarkup => "parser.props-without-markup",
            Code::ParserDuplicateProps => "parser.duplicate-props",
            Code::ParserSelfClosingTag => "parser.self-closing-tag",
            Code::ParserDuplicateFacet => "parser.duplicate-facet",
            Code::ParserFacetOrder => "parser.facet-order",
            Code::ParserImportAfterMarkup => "parser.import-after-markup",
            Code::ParserUnexpectedContentAfterMarkup => {
                "parser.unexpected-content-after-markup"
            }
            Code::ParserExpectedImportKeyword => "parser.expected-import-keyword",
            Code::ParserNamespaceImportsNotSupported => "parser.namespace-imports-not-supported",
            Code::ParserMalformedImportDeclaration => "parser.malformed-import-declaration",
            Code::ParserMissingImportModuleSpecifier => {
                "parser.missing-import-module-specifier"
            }
            Code::ParserUnexpectedTokenInImport => "parser.unexpected-token-in-import",
            Code::ParserUnterminatedImportList => "parser.unterminated-import-list",
            Code::ParserExpectedImportedName => "parser.expected-imported-name",
            Code::ParserExpectedLocalName => "parser.expected-local-name",
            Code::ParserExpectedCommaBetweenImportSpecifiers => {
                "parser.expected-comma-between-import-specifiers"
            }
            Code::ParserBarePropsDeclaration => "parser.bare-props-declaration",
            Code::ParserExpectedPropName => "parser.expected-prop-name",
            Code::ParserInvalidPropName => "parser.invalid-prop-name",
            Code::ParserExpectedDefaultExpression => "parser.expected-default-expression",
            Code::ParserUnexpectedTokenInPropDeclaration => {
                "parser.unexpected-token-in-prop-declaration"
            }
            Code::ParserUnexpectedAfterPropName => "parser.unexpected-after-prop-name",
            Code::ParserDuplicateProp => "parser.duplicate-prop",
            Code::ParserUnexpectedIndentation => "parser.unexpected-indentation",
            Code::ParserTabInIndentation => "parser.tab-in-indentation",
            Code::ParserEmptyInterpolation => "parser.empty-interpolation",
            Code::ParserUnterminatedInterpolation => "parser.unterminated-interpolation",
            Code::ParserClosingTagNotAllowed => "parser.closing-tag-not-allowed",
            Code::ParserHtmlCommentNotAllowed => "parser.html-comment-not-allowed",
            Code::ParserInvalidTagName => "parser.invalid-tag-name",
            Code::ParserInvalidComponentName => "parser.invalid-component-name",
            Code::ParserInvalidTagChar => "parser.invalid-tag-char",
            Code::ParserFacetUsedAsElement => "parser.facet-used-as-element",
            Code::ParserUnterminatedOpeningTag => "parser.unterminated-opening-tag",
            Code::ParserDuplicateAttribute => "parser.duplicate-attribute",
            Code::ParserInlineContentAndChildBlock => "parser.inline-content-and-child-block",
            Code::ParserVoidElementWithContent => "parser.void-element-with-content",
            Code::ParserAttributeBracesMustBeSpread => "parser.attribute-braces-must-be-spread",
            Code::ParserUnterminatedAttributeExpression => {
                "parser.unterminated-attribute-expression"
            }
            Code::ParserExpectedAttributeName => "parser.expected-attribute-name",
            Code::ParserExpectedAttributeValue => "parser.expected-attribute-value",
            Code::ParserUnterminatedAttributeString => "parser.unterminated-attribute-string",
            Code::ParserUnterminatedBraceExpression => "parser.unterminated-brace-expression",
            Code::ParserUnquotedAttributeValue => "parser.unquoted-attribute-value",
            Code::ParserUnknownDirective => "parser.unknown-directive",
            Code::ParserElseWithoutIfBlock => "parser.else-without-if-block",
            Code::ParserElseTakesNoExpression => "parser.else-takes-no-expression",
            Code::ParserElseIfNotSupported => "parser.else-if-not-supported",
            Code::ParserForRequiresLoopVariable => "parser.for-requires-loop-variable",
            Code::ParserExpectedIndexIdentifier => "parser.expected-index-identifier",
            Code::ParserExpectedInKeyword => "parser.expected-in-keyword",
            Code::ParserForRequiresIterable => "parser.for-requires-iterable",
            Code::ParserUnclosedFacet => "parser.unclosed-facet",
            Code::ParserDirectiveRequiresChildBlock => "parser.directive-requires-child-block",
            Code::ParserDirectiveRequiresCondition => "parser.directive-requires-condition",
            Code::ParserRawEscapeRequiresContent => "parser.raw-escape-requires-content",
            Code::ParserSingleLineDirectiveWithChildBlock => {
                "parser.single-line-directive-with-child-block"
            }
            Code::ParserRawEscapeTakesNoInlineExpression => {
                "parser.raw-escape-takes-no-inline-expression"
            }
        }
    }
}

impl fmt::Display for Code {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

/// One positioned compiler diagnostic.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Diagnostic {
    /// Stable diagnostic code, if the emitter assigned one.
    pub code: Option<Code>,
    pub severity: Severity,
    pub message: String,
    pub span: Span,
}

impl Diagnostic {
    /// Create an error diagnostic at `span` (no code assigned yet).
    pub fn error(span: Span, message: impl Into<String>) -> Self {
        Diagnostic {
            code: None,
            severity: Severity::Error,
            message: message.into(),
            span,
        }
    }

    /// Create a warning diagnostic at `span` (no code assigned yet).
    pub fn warning(span: Span, message: impl Into<String>) -> Self {
        Diagnostic {
            code: None,
            severity: Severity::Warning,
            message: message.into(),
            span,
        }
    }

    /// Attach a stable [`Code`] to this diagnostic.
    pub fn with_code(mut self, code: Code) -> Self {
        self.code = Some(code);
        self
    }

    /// 1-based line the diagnostic starts on.
    pub fn line(&self) -> usize {
        self.span.start.line
    }

    /// 1-based column the diagnostic starts on.
    pub fn column(&self) -> usize {
        self.span.start.column
    }
}

impl std::fmt::Display for Diagnostic {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let level = match self.severity {
            Severity::Error => "error",
            Severity::Warning => "warning",
        };
        write!(f, "{level}[{}]: {}", self.span, self.message)
    }
}

impl std::error::Error for Diagnostic {}

/// A small collector for diagnostics.
#[derive(Debug, Clone, Default)]
pub struct Diagnostics {
    items: Vec<Diagnostic>,
}

impl Diagnostics {
    pub fn new() -> Self {
        Diagnostics { items: Vec::new() }
    }

    pub fn push(&mut self, diagnostic: Diagnostic) {
        self.items.push(diagnostic);
    }

    pub fn error(&mut self, span: Span, message: impl Into<String>) {
        self.push(Diagnostic::error(span, message));
    }

    pub fn warning(&mut self, span: Span, message: impl Into<String>) {
        self.push(Diagnostic::warning(span, message));
    }

    /// Record an error diagnostic carrying a stable [`Code`].
    pub fn error_with_code(&mut self, span: Span, code: Code, message: impl Into<String>) {
        self.push(Diagnostic::error(span, message).with_code(code));
    }

    /// Record a warning diagnostic carrying a stable [`Code`].
    pub fn warning_with_code(
        &mut self,
        span: Span,
        code: Code,
        message: impl Into<String>,
    ) {
        self.push(Diagnostic::warning(span, message).with_code(code));
    }

    pub fn extend(&mut self, other: Diagnostics) {
        self.items.extend(other.items);
    }

    pub fn has_errors(&self) -> bool {
        self.items.iter().any(|d| d.severity == Severity::Error)
    }

    pub fn iter(&self) -> impl Iterator<Item = &Diagnostic> {
        self.items.iter()
    }

    pub fn is_empty(&self) -> bool {
        self.items.is_empty()
    }

    pub fn len(&self) -> usize {
        self.items.len()
    }

    pub fn into_vec(self) -> Vec<Diagnostic> {
        self.items
    }
}

impl IntoIterator for Diagnostics {
    type Item = Diagnostic;
    type IntoIter = std::vec::IntoIter<Diagnostic>;

    fn into_iter(self) -> Self::IntoIter {
        self.items.into_iter()
    }
}

impl<'a> IntoIterator for &'a Diagnostics {
    type Item = &'a Diagnostic;
    type IntoIter = std::slice::Iter<'a, Diagnostic>;

    fn into_iter(self) -> Self::IntoIter {
        self.items.iter()
    }
}

/// A JSON-serializable, machine-readable diagnostic report.
///
/// `iolite check --format json <file.iol>` emits exactly this shape on
/// stdout (one JSON document, nothing else):
///
/// ```json
/// {
///   "ok": true,
///   "diagnostics": [],
///   "summary": { "errors": 0, "warnings": 0 }
/// }
/// ```
///
/// With diagnostics present `ok` is `false` and each diagnostic carries its
/// stable `code`, human `message`, `severity`, and `span` (line/column/byte,
/// all 1-based for line/column, 0-based for byte offset).
#[derive(Debug, Clone)]
pub struct DiagnosticReport {
    pub ok: bool,
    pub diagnostics: Vec<JsonDiagnostic>,
    pub summary: JsonSummary,
}

/// One diagnostic as emitted in the JSON report.
#[derive(Debug, Clone)]
pub struct JsonDiagnostic {
    pub code: Option<String>,
    pub severity: String,
    pub message: String,
    pub span: JsonSpan,
}

/// Source span in machine-readable form.
#[derive(Debug, Clone)]
pub struct JsonSpan {
    pub start: JsonPosition,
    pub end: JsonPosition,
}

/// One source position in machine-readable form.
#[derive(Debug, Clone)]
pub struct JsonPosition {
    /// 1-based line number.
    pub line: usize,
    /// 1-based column, counted in Unicode scalar values.
    pub column: usize,
    /// 0-based byte offset from the start of the (BOM-stripped) source.
    pub offset: usize,
}

/// Counts of errors/warnings in the report.
#[derive(Debug, Clone)]
pub struct JsonSummary {
    pub errors: usize,
    pub warnings: usize,
}

impl DiagnosticReport {
    /// Build the machine-readable report for `diagnostics`.
    pub fn from_diagnostics(diagnostics: &[Diagnostic]) -> Self {
        let mut errors = 0usize;
        let mut warnings = 0usize;
        let diagnostics: Vec<JsonDiagnostic> = diagnostics
            .iter()
            .map(|d| {
                match d.severity {
                    Severity::Error => errors += 1,
                    Severity::Warning => warnings += 1,
                }
                JsonDiagnostic {
                    code: d.code.map(|c| c.as_str().to_string()),
                    severity: match d.severity {
                        Severity::Error => "error",
                        Severity::Warning => "warning",
                    }
                    .to_string(),
                    message: d.message.clone(),
                    span: JsonSpan {
                        start: JsonPosition {
                            line: d.span.start.line,
                            column: d.span.start.column,
                            offset: d.span.start.offset,
                        },
                        end: JsonPosition {
                            line: d.span.end.line,
                            column: d.span.end.column,
                            offset: d.span.end.offset,
                        },
                    },
                }
            })
            .collect();
        Self {
            ok: errors == 0,
            diagnostics,
            summary: JsonSummary { errors, warnings },
        }
    }

    /// Emit the report as a single pretty-printed JSON document (hand-rolled,
    /// no `serde` dependency — pure std).
    pub fn to_json_string(&self) -> String {
        let mut out = String::new();
        out.push_str("{\n");
        out.push_str(&format!("  \"ok\": {},\n", self.ok));
        out.push_str("  \"diagnostics\": [\n");
        for (i, d) in self.diagnostics.iter().enumerate() {
            out.push_str("    {\n");
            out.push_str(&format!(
                "      \"code\": {},\n",
                match &d.code {
                    Some(c) => json_string(c),
                    None => "null".to_string(),
                }
            ));
            out.push_str(&format!(
                "      \"severity\": {},\n",
                json_string(&d.severity)
            ));
            out.push_str(&format!("      \"message\": {},\n", json_string(&d.message)));
            out.push_str("      \"span\": {\n");
            out.push_str("        \"start\": {\n");
            out.push_str(&format!(
                "          \"line\": {},\n          \"column\": {},\n          \"offset\": {}\n        }},\n",
                d.span.start.line, d.span.start.column, d.span.start.offset
            ));
            out.push_str("        \"end\": {\n");
            out.push_str(&format!(
                "          \"line\": {},\n          \"column\": {},\n          \"offset\": {}\n        }}\n      }}",
                d.span.end.line, d.span.end.column, d.span.end.offset
            ));
            if i + 1 < self.diagnostics.len() {
                out.push_str("\n    },\n");
            } else {
                out.push_str("\n    }\n");
            }
        }
        out.push_str("  ],\n");
        out.push_str("  \"summary\": {\n");
        out.push_str(&format!("    \"errors\": {},\n", self.summary.errors));
        out.push_str(&format!("    \"warnings\": {}\n", self.summary.warnings));
        out.push_str("  }\n");
        out.push_str("}\n");
        out
    }
}

/// Escape `s` as a JSON string value, including the surrounding quotes.
fn json_string(s: &str) -> String {
    let mut out = String::from("\"");
    for ch in s.chars() {
        match ch {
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
