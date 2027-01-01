//! Phase 2 code generation: emit HTML, CSS and JS from a parsed `.iol` module.
//!
//! This is a deterministic, minimal MVP emitter. It renders markup structure as
//! HTML, extracts the raw `<style>` facet as CSS, and emits the raw `<script>`
//! facet plus markup event-handler bindings as JS.

use std::collections::BTreeMap;
use std::fmt::Write as _;

use crate::ast::{
    Attribute, AttributeValue, Element, Expr, ForDirective, HtmlDirective, IfDirective,
    MarkupNode, Module, Prop, RawEscapeBlock, RawEscapeTarget, TextChunk, TextNode,
};

/// Generated outputs for one module.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Output {
    pub html: String,
    pub css: String,
    pub js: String,
}

/// Transpile a parsed module into HTML/CSS/JS.
pub fn emit(module: &Module) -> Output {
    let mut ctx = EmitCtx::new(module);
    let html = ctx.emit_markup();

    let mut css = String::new();
    for block in &ctx.raw_css_blocks {
        css.push_str(block);
        if !block.is_empty() && !block.ends_with('\n') {
            css.push('\n');
        }
    }
    if let Some(style) = &module.style {
        css.push_str(&style.content);
    }

    let js = ctx.emit_js();
    Output { html, css, js }
}

struct EmitCtx<'a> {
    module: &'a Module,
    /// Per-tag element ordinal counter (pre-order traversal).
    tag_counts: BTreeMap<String, usize>,
    /// Collected handler bindings: (tag_name, ordinal, event_name, handler_expr).
    handlers: Vec<(String, usize, String, String)>,
    /// Prop name -> default literal text (stringified) for simple substitution.
    prop_defaults: BTreeMap<String, String>,
    /// Raw CSS escape blocks encountered in markup (verbatim).
    raw_css_blocks: Vec<String>,
    /// Raw JS escape blocks encountered in markup (verbatim).
    raw_js_blocks: Vec<String>,
}

impl<'a> EmitCtx<'a> {
    fn new(module: &'a Module) -> Self {
        let mut prop_defaults = BTreeMap::new();
        if let Some(props) = &module.props {
            for prop in &props.props {
                if let Some(value) = prop_default_text(prop) {
                    prop_defaults.insert(prop.name.name.clone(), value);
                }
            }
        }
        EmitCtx {
            module,
            tag_counts: BTreeMap::new(),
            handlers: Vec::new(),
            prop_defaults,
            raw_css_blocks: Vec::new(),
            raw_js_blocks: Vec::new(),
        }
    }

    fn emit_markup(&mut self) -> String {
        let Some(markup) = &self.module.markup else {
            return String::new();
        };
        let mut out = String::new();
        for (i, node) in markup.nodes.iter().enumerate() {
            if i > 0 {
                out.push('\n');
            }
            self.emit_node(node, 0, &mut out);
        }
        if !out.is_empty() {
            out.push('\n');
        }
        out
    }

    fn emit_node(&mut self, node: &MarkupNode, indent: usize, out: &mut String) {
        match node {
            MarkupNode::Element(el) => self.emit_element(el, indent, out),
            MarkupNode::Text(text) => self.emit_text_node(text, indent, out),
            MarkupNode::If(dir) => self.emit_if(dir, indent, out),
            MarkupNode::For(dir) => self.emit_for(dir, indent, out),
            MarkupNode::Html(dir) => self.emit_html_directive(dir, indent, out),
            MarkupNode::RawEscape(block) => self.emit_raw_escape(block, indent, out),
        }
    }

    fn emit_element(&mut self, el: &Element, indent: usize, out: &mut String) {
        let tag = el.name.as_str().to_string();
        let ordinal = {
            let entry = self.tag_counts.entry(tag.clone()).or_insert(0);
            let n = *entry;
            *entry += 1;
            n
        };

        push_indent(out, indent);
        out.push('<');
        out.push_str(&tag);

        // Emit non-handler attributes; collect handlers for JS.
        let mut handler_attrs: Vec<(String, String)> = Vec::new();
        for attr in &el.attributes {
            match attr {
                Attribute::Regular { name, value, .. } => {
                    let is_handler = name.name.starts_with("on")
                        && matches!(value, Some(AttributeValue::Expr(_)));
                    if is_handler {
                        if let Some(AttributeValue::Expr(expr)) = value {
                            handler_attrs.push((name.name.clone(), expr.raw.clone()));
                        }
                        continue;
                    }
                    out.push(' ');
                    out.push_str(&name.name);
                    match value {
                        None => {}
                        Some(AttributeValue::String { value, .. }) => {
                            out.push_str("=\"");
                            out.push_str(&escape_html_attr(value));
                            out.push('"');
                        }
                        Some(AttributeValue::Expr(expr)) => {
                            out.push_str("=\"");
                            out.push_str(&escape_html_attr(&format!("{{{}}}", expr.raw)));
                            out.push('"');
                        }
                    }
                }
                Attribute::Spread { .. } => {
                    // Spreads cannot be rendered statically; omit from HTML.
                }
            }
        }

        for (event, handler) in handler_attrs {
            let event_name = event.strip_prefix("on").unwrap_or(&event).to_string();
            self.handlers
                .push((tag.clone(), ordinal, event_name, handler));
        }

        out.push('>');

        if !el.inline.is_empty() {
            self.emit_chunks(&el.inline, out);
        }

        if el.void {
            return;
        }

        if !el.children.is_empty() {
            out.push('\n');
            for child in &el.children {
                self.emit_node(child, indent + 1, out);
                out.push('\n');
            }
            push_indent(out, indent);
        }

        out.push_str("</");
        out.push_str(&tag);
        out.push('>');
    }

    fn emit_text_node(&mut self, text: &TextNode, indent: usize, out: &mut String) {
        push_indent(out, indent);
        self.emit_chunks(&text.chunks, out);
    }

    fn emit_chunks(&self, chunks: &[TextChunk], out: &mut String) {
        for chunk in chunks {
            match chunk {
                TextChunk::Text { value, .. } => {
                    out.push_str(&escape_html_text(value));
                }
                TextChunk::Interpolation { expr, .. } => {
                    if let Some(resolved) = self.resolve_expr(expr) {
                        out.push_str(&escape_html_text(&resolved));
                    } else {
                        out.push_str(&escape_html_text(&format!("{{{}}}", expr.raw)));
                    }
                }
            }
        }
    }

    fn resolve_expr(&self, expr: &Expr) -> Option<String> {
        let raw = expr.raw.trim();
        if is_simple_ident(raw) {
            if let Some(v) = self.prop_defaults.get(raw) {
                return Some(v.clone());
            }
        }
        None
    }

    fn emit_if(&mut self, dir: &IfDirective, indent: usize, out: &mut String) {
        push_indent(out, indent);
        let _ = write!(out, "<!-- #if {} -->", dir.expr.raw.trim());
        out.push('\n');
        for (i, node) in dir.then_block.iter().enumerate() {
            if i > 0 {
                out.push('\n');
            }
            self.emit_node(node, indent + 1, out);
        }
        if let Some(else_block) = &dir.else_block {
            out.push('\n');
            push_indent(out, indent);
            out.push_str("<!-- #else -->");
            out.push('\n');
            for (i, node) in else_block.iter().enumerate() {
                if i > 0 {
                    out.push('\n');
                }
                self.emit_node(node, indent + 1, out);
            }
        }
        out.push('\n');
        push_indent(out, indent);
        out.push_str("<!-- /if -->");
    }

    fn emit_for(&mut self, dir: &ForDirective, indent: usize, out: &mut String) {
        push_indent(out, indent);
        let binding = if let Some(index) = &dir.index {
            format!("{}, {}", dir.item.name, index.name)
        } else {
            dir.item.name.clone()
        };
        let _ = write!(
            out,
            "<!-- #for {} in {} -->",
            binding,
            dir.iterable.raw.trim()
        );
        out.push('\n');
        for (i, node) in dir.body.iter().enumerate() {
            if i > 0 {
                out.push('\n');
            }
            self.emit_node(node, indent + 1, out);
        }
        out.push('\n');
        push_indent(out, indent);
        out.push_str("<!-- /for -->");
    }

    fn emit_html_directive(&mut self, dir: &HtmlDirective, indent: usize, out: &mut String) {
        push_indent(out, indent);
        let _ = write!(out, "<!-- #html {} -->", dir.expr.raw.trim());
    }

    fn emit_raw_escape(&mut self, block: &RawEscapeBlock, _indent: usize, out: &mut String) {
        match block.target {
            RawEscapeTarget::Html => {
                // Emit raw HTML verbatim: no escaping, no reinterpretation.
                out.push_str(&block.content);
            }
            RawEscapeTarget::Css => {
                // Collected and emitted into the CSS output.
                self.raw_css_blocks.push(block.content.clone());
            }
            RawEscapeTarget::Js => {
                // Collected and emitted into the JS output.
                self.raw_js_blocks.push(block.content.clone());
            }
        }
    }

    fn emit_js(&self) -> String {
        let mut out = String::new();
        for block in &self.raw_js_blocks {
            out.push_str(block);
            if !block.is_empty() && !block.ends_with('\n') {
                out.push('\n');
            }
        }
        if let Some(script) = &self.module.script {
            if !out.is_empty() && !script.content.is_empty() && !out.ends_with('\n') {
                out.push('\n');
            }
            out.push_str(&script.content);
        }
        if !self.handlers.is_empty() {
            if !out.is_empty() && !out.ends_with('\n') {
                out.push('\n');
            }
            if !out.is_empty() {
                out.push('\n');
            }
            out.push_str("// iol event bindings\n");
            for (tag, ordinal, event, handler) in &self.handlers {
                let _ = writeln!(
                    out,
                    "document.querySelectorAll(\"{}\")[{}].addEventListener(\"{}\", {});",
                    escape_js_string(tag),
                    ordinal,
                    escape_js_string(event),
                    handler
                );
            }
        }
        out
    }
}

fn push_indent(out: &mut String, indent: usize) {
    for _ in 0..indent {
        out.push_str("  ");
    }
}

fn escape_html_text(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            _ => out.push(c),
        }
    }
    out
}

fn escape_html_attr(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            _ => out.push(c),
        }
    }
    out
}

fn escape_js_string(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '"' => out.push_str("\\\""),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            _ => out.push(c),
        }
    }
    out
}

fn is_simple_ident(s: &str) -> bool {
    let mut chars = s.chars();
    let Some(first) = chars.next() else {
        return false;
    };
    if !(first == '_' || first == '$' || first.is_ascii_alphabetic()) {
        return false;
    }
    chars.all(|c| c == '_' || c == '$' || c.is_ascii_alphanumeric())
}

fn prop_default_text(prop: &Prop) -> Option<String> {
    let expr = prop.default.as_ref()?;
    let raw = expr.raw.trim();
    if (raw.starts_with('"') && raw.ends_with('"') && raw.len() >= 2)
        || (raw.starts_with('\'') && raw.ends_with('\'') && raw.len() >= 2)
    {
        return Some(unquote_string(raw));
    }
    if raw == "true" || raw == "false" || raw == "null" {
        return Some(raw.to_string());
    }
    if raw.parse::<f64>().is_ok() {
        return Some(raw.to_string());
    }
    None
}

fn unquote_string(raw: &str) -> String {
    let inner = &raw[1..raw.len() - 1];
    let mut out = String::with_capacity(inner.len());
    let mut chars = inner.chars();
    while let Some(c) = chars.next() {
        if c == '\\' {
            match chars.next() {
                Some('n') => out.push('\n'),
                Some('r') => out.push('\r'),
                Some('t') => out.push('\t'),
                Some('\\') => out.push('\\'),
                Some('"') => out.push('"'),
                Some('\'') => out.push('\''),
                Some('0') => out.push('\0'),
                Some(other) => {
                    out.push(other);
                }
                None => {}
            }
        } else {
            out.push(c);
        }
    }
    out
}
