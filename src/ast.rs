//! Typed AST for a `.iol` module (GRAMMAR.md §1, §3–§8).
//!
//! The AST mirrors the frozen grammar: a module is a fixed-order sequence of
//! imports, an optional props declaration, optional markup, an optional raw
//! `<style>` facet and an optional raw `<script>` facet. JS expressions are
//! retained as their raw source text plus a span — the concrete JS parser is
//! explicitly deferred by GRAMMAR.md §12.

use crate::span::Span;

/// A spanned identifier.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Ident {
    pub name: String,
    pub span: Span,
}

impl Ident {
    pub fn new(name: impl Into<String>, span: Span) -> Self {
        Ident {
            name: name.into(),
            span,
        }
    }
}

/// The derived kind of a module (GRAMMAR.md §1, D2/D8).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum ModuleKind {
    /// Markup present: exactly one public component (D2).
    Markup,
    /// No markup; a script facet (and imports) only: a shared utility module.
    Utility,
    /// No markup/script; imports plus a style facet only.
    StyleOnly,
}

/// One parsed `.iol` file.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Module {
    pub imports: Vec<ImportDecl>,
    pub props: Option<PropsDecl>,
    pub markup: Option<Markup>,
    pub style: Option<StyleFacet>,
    pub script: Option<ScriptFacet>,
    /// Derived from facet presence; `None` when the module has no
    /// markup/style/script content (the parser also emits a diagnostic).
    pub kind: Option<ModuleKind>,
    pub span: Span,
}

impl Module {
    /// All markup nodes (empty when the module has no markup).
    pub fn nodes(&self) -> &[MarkupNode] {
        self.markup
            .as_ref()
            .map(|m| m.nodes.as_slice())
            .unwrap_or(&[])
    }

    /// Whether the module contains a markup facet.
    pub fn has_markup(&self) -> bool {
        self.markup.is_some()
    }

    /// Whether the module contains a `<style>` facet.
    pub fn has_style(&self) -> bool {
        self.style.is_some()
    }

    /// Whether the module contains a `<script>` facet.
    pub fn has_script(&self) -> bool {
        self.script.is_some()
    }
}

/// Derive the module kind from facet presence (GRAMMAR.md §1).
///
/// Returns `None` for a module with no markup/style/script content (or an
/// otherwise underivable combination); the parser emits the corresponding
/// W1 diagnostic.
pub fn derive_module_kind(
    has_markup: bool,
    has_style: bool,
    has_script: bool,
) -> Option<ModuleKind> {
    if has_markup {
        Some(ModuleKind::Markup)
    } else if has_script {
        // A script facet is the defining content of a utility module. The
        // raw grammar production also permits a style facet alongside it;
        // facet/kind legality beyond the three canonical shapes is reported
        // by the parser's W1 checks.
        Some(ModuleKind::Utility)
    } else if has_style {
        Some(ModuleKind::StyleOnly)
    } else {
        None
    }
}

// ---------------------------------------------------------------------------
// Imports (§3)
// ---------------------------------------------------------------------------

/// An ECMAScript import declaration in one of the v0.1.0 forms.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ImportDecl {
    pub clause: ImportClause,
    /// The decoded module specifier string (e.g. `"./TodoItem.iol#css"`).
    pub source: String,
    pub source_span: Span,
    pub span: Span,
}

/// The import clause (everything between `import` and `from`/the string).
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ImportClause {
    /// `import "./x"` — side-effect/bare import.
    SideEffect,
    /// `import X from "./x"` — default import.
    Default(Ident),
    /// `import { a, b as c } from "./x"` — named imports.
    Named(Vec<ImportSpec>),
    /// `import X, { a } from "./x"` — default plus named.
    DefaultAndNamed(Ident, Vec<ImportSpec>),
}

/// One named import specifier `imported [as local]`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ImportSpec {
    pub imported: Ident,
    pub local: Ident,
    pub span: Span,
}

// ---------------------------------------------------------------------------
// Props (§4)
// ---------------------------------------------------------------------------

/// The `props a, b = expr` declaration (one logical line).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PropsDecl {
    pub props: Vec<Prop>,
    pub span: Span,
}

/// One prop: `name` optionally followed by a default expression.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Prop {
    pub name: Ident,
    pub default: Option<Expr>,
    pub span: Span,
}

// ---------------------------------------------------------------------------
// Expressions (raw JS source, §2/§5)
// ---------------------------------------------------------------------------

/// A JavaScript expression retained as verbatim source text.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Expr {
    /// Expression source with surrounding whitespace trimmed.
    pub raw: String,
    /// Span of the expression text itself (not including enclosing braces).
    pub span: Span,
}

impl Expr {
    pub fn new(raw: impl Into<String>, span: Span) -> Self {
        Expr {
            raw: raw.into(),
            span,
        }
    }
}

// ---------------------------------------------------------------------------
// Markup (§5, §6)
// ---------------------------------------------------------------------------

/// The markup facet: a sequence of block-level nodes.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Markup {
    pub nodes: Vec<MarkupNode>,
    pub span: Span,
}

/// A node in the markup tree.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MarkupNode {
    Element(Element),
    Text(TextNode),
    If(IfDirective),
    For(ForDirective),
    Html(HtmlDirective),
    /// A raw escape block (`#html`/`#css`/`#js` block form) whose content is
    /// emitted verbatim into the corresponding output.
    RawEscape(RawEscapeBlock),
}

impl MarkupNode {
    /// The span of the whole node.
    pub fn span(&self) -> Span {
        match self {
            MarkupNode::Element(e) => e.span,
            MarkupNode::Text(t) => t.span,
            MarkupNode::If(i) => i.span,
            MarkupNode::For(f) => f.span,
            MarkupNode::Html(h) => h.span,
            MarkupNode::RawEscape(r) => r.span,
        }
    }
}

/// A tag name, classified by its first letter (§5.2) or the special `slot`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TagName {
    /// Lowercase initial: HTML/SVG/MathML/custom element.
    Html(String),
    /// Capitalised initial: component usage.
    Component(String),
    /// The special `<slot>` element (§6).
    Slot,
}

impl TagName {
    /// The source spelling of the name.
    pub fn as_str(&self) -> &str {
        match self {
            TagName::Html(s) | TagName::Component(s) => s.as_str(),
            TagName::Slot => "slot",
        }
    }

    /// Whether this is a capitalised component tag.
    pub fn is_component(&self) -> bool {
        matches!(self, TagName::Component(_))
    }
}

/// An element or component usage.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Element {
    pub name: TagName,
    pub name_span: Span,
    pub attributes: Vec<Attribute>,
    /// Inline text/interpolation chunks after the opening `>` (§5.4).
    pub inline: Vec<TextChunk>,
    /// Child block nodes (the indented block, §5.1).
    pub children: Vec<MarkupNode>,
    /// True for the void elements that cannot carry content (§5.2).
    pub void: bool,
    /// Span of the opening tag line.
    pub open_span: Span,
    /// Span covering the tag line and its child block.
    pub span: Span,
}

/// An attribute: a bare boolean attribute, `name="string"`, `name={expr}`,
/// or a `{...spread}` (§5.3).
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Attribute {
    Regular {
        name: Ident,
        value: Option<AttributeValue>,
        span: Span,
    },
    Spread {
        expr: Expr,
        span: Span,
    },
}

impl Attribute {
    pub fn span(&self) -> Span {
        match self {
            Attribute::Regular { span, .. } => *span,
            Attribute::Spread { span, .. } => *span,
        }
    }
}

/// An attribute value.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AttributeValue {
    /// A quoted static string (decoded).
    String { value: String, span: Span },
    /// A `{js_expression}` value.
    Expr(Expr),
}

/// A text node: a line of text/interpolation chunks (§5.4).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TextNode {
    pub chunks: Vec<TextChunk>,
    pub span: Span,
}

/// One chunk of a text line.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TextChunk {
    /// Literal text (escapes `\{` and `\\` already processed).
    Text { value: String, span: Span },
    /// A `{js_expression}` interpolation.
    Interpolation { expr: Expr, span: Span },
}

/// `#if expr` with a required then-block and optional canonical `#else`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct IfDirective {
    pub expr: Expr,
    pub then_block: Vec<MarkupNode>,
    pub else_block: Option<Vec<MarkupNode>>,
    pub else_span: Option<Span>,
    pub span: Span,
}

/// `#for item [, index] in iterable` with a required body block.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ForDirective {
    pub item: Ident,
    pub index: Option<Ident>,
    pub iterable: Expr,
    pub body: Vec<MarkupNode>,
    pub span: Span,
}

/// `#html expr` — raw HTML injection, no block (§5.5).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HtmlDirective {
    pub expr: Expr,
    pub span: Span,
}

/// Output target for a raw escape block.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum RawEscapeTarget {
    Html,
    Css,
    Js,
}

impl RawEscapeTarget {
    /// The directive name used in source (`html`, `css`, `js`).
    pub fn as_str(self) -> &'static str {
        match self {
            RawEscapeTarget::Html => "html",
            RawEscapeTarget::Css => "css",
            RawEscapeTarget::Js => "js",
        }
    }
}

/// A raw escape block (`#html`, `#css`, or `#js` block form).
///
/// The `content` is captured verbatim (including interior newlines and
/// indentation relative to the block body as written) and emitted without
/// escaping or reinterpretation into the corresponding output.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RawEscapeBlock {
    pub target: RawEscapeTarget,
    pub content: String,
    pub span: Span,
}

// ---------------------------------------------------------------------------
// Facets (§7, §8)
// ---------------------------------------------------------------------------

/// A raw `<style>` facet.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StyleFacet {
    /// Verbatim CSS between the delimiter lines (including interior
    /// newlines/indentation).
    pub content: String,
    pub open_span: Span,
    pub content_span: Span,
    pub close_span: Option<Span>,
    pub span: Span,
}

/// A raw `<script>` facet.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ScriptFacet {
    /// Verbatim JS between the delimiter lines.
    pub content: String,
    pub open_span: Span,
    pub content_span: Span,
    pub close_span: Option<Span>,
    pub span: Span,
}

/// The HTML void elements (§5.2).
pub const VOID_ELEMENTS: &[&str] = &[
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source",
    "track", "wbr",
];

/// Whether `name` is an HTML void element.
pub fn is_void_element(name: &str) -> bool {
    VOID_ELEMENTS.contains(&name)
}
