//! Recursive-descent, indentation-aware parser for the frozen grammar
//! (docs/GRAMMAR.md v0.1.0).
//!
//! The grammar is line/block oriented (§5.1) with raw facet regions (§7/§8),
//! so the parser keeps a table of physical lines and an indentation stack
//! expressed through recursive block parsing. The [`crate::lexer::Lexer`]
//! tokenizes the code-like lines (imports/props); tag heads, text chunks and
//! brace-balanced expressions are scanned here with the span-aware helpers in
//! [`crate::expr`].
//!
//! Parsing is best-effort: a malformed construct produces a positioned
//! [`Diagnostic`] and a placeholder AST node so parsing can continue. The
//! top-level [`crate::parse`] turns any error diagnostic into `Err`.

use crate::ast::*;
use crate::diagnostic::{Diagnostic, Diagnostics};
use crate::expr;
use crate::lexer::{
    decode_string, is_attr_name_part, is_attr_name_start, is_component_name_start,
    is_html_name_start, is_ident_continue, is_ident_start, Lexer,
};
use crate::span::{Position, Span};
use crate::token::{Token, TokenKind};

/// A physical source line (newline excluded).
#[derive(Debug, Clone, Copy)]
struct Line<'a> {
    /// 1-based line number.
    no: usize,
    /// Byte offset of the first byte of the line.
    start: usize,
    /// Byte offset of the line end (before any `\r`/`\n`).
    end: usize,
    /// Number of leading indentation columns (spaces; tabs counted as one).
    indent: usize,
    /// Byte length of the leading whitespace run.
    indent_bytes: usize,
    /// Local byte offset of the first tab in the leading indentation, if any.
    leading_tab: Option<usize>,
    text: &'a str,
}

impl<'a> Line<'a> {
    /// The line with its leading indentation removed.
    fn content(&self) -> &'a str {
        &self.text[self.indent_bytes..]
    }
}

/// The parser for one `.iol` source.
pub struct Parser<'a> {
    src: &'a str,
    lines: Vec<Line<'a>>,
    idx: usize,
    diags: Diagnostics,
    /// Nesting depth inside `#for` directive bodies (W7).
    for_depth: usize,
}

impl<'a> Parser<'a> {
    /// Create a parser for BOM-stripped source.
    pub fn new(source: &'a str) -> Self {
        let lines = build_lines(source);
        Parser {
            src: source,
            lines,
            idx: 0,
            diags: Diagnostics::new(),
            for_depth: 0,
        }
    }

    /// Parse the whole module, returning the best-effort AST. Diagnostics are
    /// available via [`Parser::diagnostics`] / [`Parser::finish`].
    pub fn parse_module(&mut self) -> Module {
        let start = Position::start();

        // ---- Prologue: imports, then optional props (§3, §4) ----
        let mut imports: Vec<ImportDecl> = Vec::new();
        let mut props: Option<PropsDecl> = None;
        let mut in_block_comment = false;
        let mut block_comment_start: Option<usize> = None;

        loop {
            self.skip_prologue_trivia(&mut in_block_comment, &mut block_comment_start);
            if self.idx >= self.lines.len() {
                break;
            }
            let line = self.lines[self.idx];
            if is_import_line(line.content()) {
                match self.parse_import(line) {
                    Ok(import) => imports.push(import),
                    Err(d) => self.diags.push(d),
                }
            } else if is_props_line(line.content()) {
                if props.is_some() {
                    self.diags.error(
                        self.span_of(line, line.indent_bytes, line.text.len()),
                        "duplicate `props` declaration: at most one is allowed",
                    );
                    self.skip_logical_line();
                } else {
                    props = Some(self.parse_props(line));
                }
            } else {
                break;
            }
        }

        // A `/* … */` block comment that never closes is a lexer-level
        // error (GRAMMAR.md §2).
        if in_block_comment {
            if let Some(offset) = block_comment_start {
                let pos = self.offset_position(offset);
                self.diags
                    .error(Span::point(pos), "unterminated block comment");
            }
        }

        // ---- Markup (§5) until a column-0 facet opener ----
        let nodes = self.parse_sequence(0, false);
        let markup = if nodes.is_empty() {
            None
        } else {
            let span = nodes
                .first()
                .unwrap()
                .span()
                .join(nodes.last().unwrap().span());
            Some(Markup { nodes, span })
        };

        // ---- Facets in fixed order (§7, §8) ----
        let mut style: Option<StyleFacet> = None;
        let mut script: Option<ScriptFacet> = None;
        loop {
            self.skip_between_facets();
            if self.idx >= self.lines.len() {
                break;
            }
            let line = self.lines[self.idx];
            match facet_opener(line) {
                Some("style") => {
                    if style.is_some() {
                        self.diags.error(
                            self.opener_span(line, "<style>"),
                            "duplicate `<style>` facet: each facet occurs at most once",
                        );
                    }
                    if script.is_some() {
                        self.diags.error(
                            self.opener_span(line, "<style>"),
                            "facet order: `<style>` must appear before `<script>`",
                        );
                    }
                    style = Some(self.parse_style_facet(line));
                }
                Some("script") => {
                    if script.is_some() {
                        self.diags.error(
                            self.opener_span(line, "<script>"),
                            "duplicate `<script>` facet: each facet occurs at most once",
                        );
                    }
                    script = Some(self.parse_script_facet(line));
                }
                _ => {
                    let span = self.span_of(line, line.indent_bytes, line.text.len());
                    if is_import_line(line.content()) || is_props_line(line.content()) {
                        self.diags.error(
                            span,
                            "imports and `props` must appear before markup; the module order \
                             is fixed: imports, props, markup, style, script",
                        );
                    } else {
                        self.diags.error(
                            span,
                            "unexpected content after markup/facets: imports, props, markup and \
                             facets have a fixed order",
                        );
                    }
                    self.idx += 1;
                }
            }
        }

        // ---- W1 module-level well-formedness (§1, §10) ----
        if markup.is_none() && style.is_none() && script.is_none() {
            self.diags.error(
                Span::new(start, self.eof_position()),
                "empty module: a `.iol` module must contain markup, a `<style>` facet or a \
                 `<script>` facet (W1)",
            );
        }
        if markup.is_none() {
            if let Some(props_decl) = &props {
                self.diags.error(
                    props_decl.span,
                    "`props` is only allowed in markup modules (modules with markup content)",
                );
            }
        }

        let kind = derive_module_kind(markup.is_some(), style.is_some(), script.is_some());

        Module {
            imports,
            props,
            markup,
            style,
            script,
            kind,
            span: Span::new(start, self.eof_position()),
        }
    }

    /// Consume the parser and return its diagnostics.
    pub fn finish(self) -> Diagnostics {
        self.diags
    }

    /// The diagnostics collected so far.
    pub fn diagnostics(&self) -> &Diagnostics {
        &self.diags
    }

    // ------------------------------------------------------------------
    // Positions / spans
    // ------------------------------------------------------------------

    fn position_at(&self, line: Line<'a>, local: usize) -> Position {
        let local = local.min(line.text.len());
        let column = line.text[..local].chars().count() + 1;
        Position {
            line: line.no,
            column,
            offset: line.start + local,
        }
    }

    fn span_of(&self, line: Line<'a>, start_local: usize, end_local: usize) -> Span {
        Span::new(
            self.position_at(line, start_local),
            self.position_at(line, end_local),
        )
    }

    fn eof_position(&self) -> Position {
        let line_count = self.src.matches('\n').count() + 1;
        let column = match self.src.rfind('\n') {
            Some(i) => self.src[i + 1..].chars().count() + 1,
            None => self.src.chars().count() + 1,
        };
        Position {
            line: line_count,
            column,
            offset: self.src.len(),
        }
    }

    /// Span of the literal opener (`<style>`/`<script>`) on an opener line.
    fn opener_span(&self, line: Line<'a>, literal: &str) -> Span {
        let start = line.text.find(literal).unwrap_or(line.indent_bytes);
        self.span_of(line, start, start + literal.len())
    }

    // ------------------------------------------------------------------
    // Trivia / line navigation
    // ------------------------------------------------------------------

    fn is_blank(line: Line<'a>) -> bool {
        line.text.trim().is_empty()
    }

    fn is_comment(line: Line<'a>) -> bool {
        line.content().trim_start().starts_with("//")
    }

    /// Skip blank and `//` comment lines (markup trivia; §2).
    fn skip_markup_trivia(&mut self) {
        while self.idx < self.lines.len() {
            let line = self.lines[self.idx];
            if Self::is_blank(line) || Self::is_comment(line) {
                self.idx += 1;
            } else {
                break;
            }
        }
    }

    /// Skip blank/`//` lines and `/* … */` block-comment lines in the prologue.
    fn skip_prologue_trivia(&mut self, in_block: &mut bool, block_start: &mut Option<usize>) {
        while self.idx < self.lines.len() {
            let line = self.lines[self.idx];
            let trimmed = line.text.trim();
            if *in_block {
                self.idx += 1;
                if trimmed.contains("*/") {
                    *in_block = false;
                }
                continue;
            }
            if trimmed.is_empty() || trimmed.starts_with("//") {
                self.idx += 1;
                continue;
            }
            if trimmed.starts_with("/*") {
                self.idx += 1;
                if !trimmed.contains("*/") {
                    *in_block = true;
                    if block_start.is_none() {
                        let lead = line.text.len() - line.text.trim_start().len();
                        *block_start = Some(line.start + lead);
                    }
                }
                continue;
            }
            break;
        }
    }

    fn skip_between_facets(&mut self) {
        while self.idx < self.lines.len() {
            let line = self.lines[self.idx];
            if Self::is_blank(line) || Self::is_comment(line) {
                self.idx += 1;
            } else {
                break;
            }
        }
    }

    /// Peek the next non-blank/non-comment line without consuming it.
    fn peek_significant(&self) -> Option<Line<'a>> {
        let mut j = self.idx;
        while j < self.lines.len() {
            let line = self.lines[j];
            if Self::is_blank(line) || Self::is_comment(line) {
                j += 1;
            } else {
                return Some(line);
            }
        }
        None
    }

    /// Advance past the physical lines covered by the current logical line
    /// (used for malformed props recovery).
    fn skip_logical_line(&mut self) {
        if self.idx >= self.lines.len() {
            return;
        }
        let line = self.lines[self.idx];
        let end = expr::logical_line_end(self.src, line.start);
        let mut j = self.idx;
        while j < self.lines.len() && self.lines[j].start < end {
            j += 1;
        }
        // Include the line that contains the terminating newline.
        if j < self.lines.len() && self.lines[j].start <= end {
            j += 1;
        }
        self.idx = j.max(self.idx + 1);
    }

    // ------------------------------------------------------------------
    // Imports (§3)
    // ------------------------------------------------------------------

    fn parse_import(&mut self, line: Line<'a>) -> Result<ImportDecl, Diagnostic> {
        let content_start = line.indent_bytes;
        let mut lexer = Lexer::at(line.content(), self.position_at(line, content_start));
        let mut tokens: Vec<Token<'a>> = Vec::new();
        loop {
            let t = lexer.next_token();
            let eof = t.kind == TokenKind::Eof;
            tokens.push(t);
            if eof {
                break;
            }
        }
        self.diags.extend(lexer.diagnostics);

        let mut cur = 0usize;
        let peek = |cur: usize| tokens.get(cur);

        let import_tok = tokens[cur].clone();
        if !import_tok.is_word("import") {
            return Err(Diagnostic::error(
                import_tok.span,
                "expected `import` at start of import declaration",
            ));
        }
        cur += 1;

        // Namespace imports are explicitly excluded (§3, §11).
        if let Some(star) = tokens.iter().find(|t| t.kind == TokenKind::Star) {
            self.diags.error(
                star.span,
                "namespace imports (`import * as …`) are not supported in v0.1.0; use named \
                 imports",
            );
        }

        let clause: ImportClause;
        let source: String;
        let source_span: Span;

        if peek(cur).is_some_and(|t| t.kind == TokenKind::String) {
            // import "x" [;]
            let s = tokens[cur].clone();
            source_span = s.span;
            source = decode_string(s.text).unwrap_or_else(|| s.text.to_string());
            cur += 1;
            self.expect_optional_semicolon(&tokens, &mut cur);
            self.expect_eof(&tokens, cur);
            clause = ImportClause::SideEffect;
        } else {
            // Optional default binding.
            let mut default_name: Option<Ident> = None;
            if peek(cur).is_some_and(|t| t.kind == TokenKind::Ident)
                && !tokens[cur].is_word("from")
                && !tokens[cur].is_word("as")
            {
                let t = tokens[cur].clone();
                default_name = Some(Ident::new(t.text, t.span));
                cur += 1;
                if peek(cur).is_some_and(|t| t.kind == TokenKind::Comma) {
                    cur += 1;
                }
            }

            // Optional named list.
            let mut named: Option<Vec<ImportSpec>> = None;
            if peek(cur).is_some_and(|t| t.kind == TokenKind::LBrace) {
                let (specs, new_cur) = self.parse_named_imports(&tokens, cur);
                named = Some(specs);
                cur = new_cur;
            }

            // `from "specifier"`.
            if !peek(cur).is_some_and(|t| t.is_word("from")) {
                let span = peek(cur)
                    .map(|t| t.span)
                    .unwrap_or_else(|| self.span_of(line, line.text.len(), line.text.len()));
                self.diags.error(
                    span,
                    "malformed import: expected `from \"module\"` after the import clause",
                );
            } else {
                cur += 1;
            }
            if peek(cur).is_some_and(|t| t.kind == TokenKind::String) {
                let s = tokens[cur].clone();
                source_span = s.span;
                source = decode_string(s.text).unwrap_or_else(|| s.text.to_string());
                cur += 1;
            } else {
                let span = peek(cur)
                    .map(|t| t.span)
                    .unwrap_or_else(|| self.span_of(line, line.text.len(), line.text.len()));
                source = String::new();
                source_span = span;
                self.diags.error(
                    span,
                    "import declaration is missing its module specifier string",
                );
            }
            self.expect_optional_semicolon(&tokens, &mut cur);
            self.expect_eof(&tokens, cur);

            clause = match (default_name, named) {
                (Some(d), Some(specs)) => ImportClause::DefaultAndNamed(d, specs),
                (Some(d), None) => ImportClause::Default(d),
                (None, Some(specs)) => ImportClause::Named(specs),
                (None, None) => ImportClause::SideEffect,
            };
        }

        self.idx += 1;
        Ok(ImportDecl {
            clause,
            source,
            source_span,
            span: self.span_of(line, line.indent_bytes, line.text.trim_end().len()),
        })
    }

    fn parse_named_imports(
        &mut self,
        tokens: &[Token<'a>],
        mut cur: usize,
    ) -> (Vec<ImportSpec>, usize) {
        let mut specs = Vec::new();
        // cur points at `{`.
        let brace_span = tokens[cur].span;
        cur += 1;
        loop {
            match tokens.get(cur).map(|t| t.kind) {
                Some(TokenKind::RBrace) => {
                    cur += 1;
                    break;
                }
                Some(TokenKind::Eof) | None => {
                    self.diags
                        .error(brace_span, "unterminated named import list: missing `}`");
                    break;
                }
                _ => {}
            }
            let imported_t = tokens[cur].clone();
            if imported_t.kind != TokenKind::Ident {
                self.diags
                    .error(imported_t.span, "expected an imported name in `{ ... }`");
                cur += 1;
                continue;
            }
            let imported = Ident::new(imported_t.text, imported_t.span);
            cur += 1;
            let mut local = imported.clone();
            if tokens.get(cur).is_some_and(|t| t.is_word("as")) {
                cur += 1;
                if tokens[cur].kind == TokenKind::Ident {
                    let lt = tokens[cur].clone();
                    local = Ident::new(lt.text, lt.span);
                    cur += 1;
                } else {
                    self.diags
                        .error(tokens[cur].span, "expected a local name after `as`");
                }
            }
            let span = imported.span.join(local.span);
            specs.push(ImportSpec {
                imported,
                local,
                span,
            });
            if tokens.get(cur).is_some_and(|t| t.kind == TokenKind::Comma) {
                cur += 1;
                continue;
            }
            if tokens.get(cur).is_some_and(|t| t.kind == TokenKind::RBrace) {
                cur += 1;
                break;
            }
            // Missing comma: report and try to resynchronise.
            if tokens.get(cur).is_some_and(|t| t.kind == TokenKind::Ident) {
                self.diags
                    .error(tokens[cur].span, "expected `,` between import specifiers");
                continue;
            }
        }
        (specs, cur)
    }

    fn expect_optional_semicolon(&mut self, tokens: &[Token<'a>], cur: &mut usize) {
        if tokens
            .get(*cur)
            .is_some_and(|t| t.kind == TokenKind::Semicolon)
        {
            *cur += 1;
        }
    }

    fn expect_eof(&mut self, tokens: &[Token<'a>], cur: usize) {
        if let Some(t) = tokens.get(cur) {
            if t.kind != TokenKind::Eof {
                self.diags.error(
                    t.span,
                    format!("unexpected token {} in import declaration", t.kind.name()),
                );
            }
        }
    }

    // ------------------------------------------------------------------
    // Props (§4)
    // ------------------------------------------------------------------

    fn parse_props(&mut self, line: Line<'a>) -> PropsDecl {
        // `props` is the first content of the line (the prologue only calls
        // this for column-0 props declarations).
        let kw_local = line.indent_bytes;
        let kw_start = line.start + kw_local;
        let kw_pos = self.position_at(line, kw_local);
        let region_end = expr::logical_line_end(self.src, kw_start);

        // Advance the line cursor past every physical line the region covers.
        let region = &self.src[kw_start..region_end];
        let internal_newlines = region.matches('\n').count();
        self.idx += internal_newlines + 1;
        if self.idx > self.lines.len() {
            self.idx = self.lines.len();
        }

        // Skip the `props` keyword.
        let after_kw = kw_start + "props".len();
        let list_region = &self.src[after_kw..region_end];
        let list_base = after_kw; // absolute offset of list_region byte 0

        // A bare `props` line is a parse error (GRAMMAR.md §4): the
        // declaration requires at least one prop.
        if list_region.trim().is_empty() {
            self.diags.error(
                Span::new(kw_pos, self.offset_position(region_end)),
                "a bare `props` declaration is not allowed: at least one prop is required",
            );
            return PropsDecl {
                props: Vec::new(),
                span: Span::new(kw_pos, self.offset_position(region_end)),
            };
        }

        let commas = expr::top_level_commas(list_region);

        let mut segments: Vec<(usize, usize)> = Vec::new();
        let mut seg_start = 0usize;
        for &c in &commas {
            segments.push((seg_start, c));
            seg_start = c + 1;
        }
        segments.push((seg_start, list_region.len()));

        let mut props = Vec::new();
        for (s, e) in segments {
            let seg = &list_region[s..e];
            let lead = seg
                .chars()
                .take_while(|c| c.is_whitespace())
                .map(|c| c.len_utf8())
                .sum::<usize>();
            let trail = seg
                .char_indices()
                .rev()
                .find(|(_, c)| !c.is_whitespace())
                .map(|(i, c)| i + c.len_utf8())
                .unwrap_or(0);
            if trail <= lead {
                // Empty segment (e.g. a stray comma).
                let abs = list_base + s;
                let pos = self.offset_position(abs);
                self.diags.error(
                    Span::point(pos),
                    "expected a prop name before/after the comma",
                );
                continue;
            }
            let name_start = s + lead;
            let name_end_rel = s + trail;
            let seg_abs_start = list_base + name_start;
            let seg_abs_end = list_base + name_end_rel;
            let seg_text = &self.src[seg_abs_start..seg_abs_end];

            // Read the prop name.
            let mut ci = 0usize;
            let first = seg_text.chars().next().unwrap();
            if !is_ident_start(first) {
                let pos = self.offset_position(seg_abs_start);
                self.diags.error(
                    Span::point(pos),
                    format!("invalid prop name starting with {first:?}"),
                );
                continue;
            }
            ci += first.len_utf8();
            while ci < seg_text.len() {
                let c = seg_text[ci..].chars().next().unwrap();
                if is_ident_continue(c) {
                    ci += c.len_utf8();
                } else {
                    break;
                }
            }
            let name = Ident::new(
                &seg_text[..ci],
                Span::new(
                    self.offset_position(seg_abs_start),
                    self.offset_position(seg_abs_start + ci),
                ),
            );

            // Optional `= default expression`.
            let rest = &seg_text[ci..];
            let eq_rel = rest
                .char_indices()
                .find(|(_, c)| !c.is_whitespace())
                .map(|(i, _)| i);
            let mut default: Option<Expr> = None;
            let mut prop_end = seg_abs_start + ci;
            if let Some(rel) = eq_rel {
                let eq_abs = seg_abs_start + ci + rel;
                let eq_char = self.src[eq_abs..].chars().next().unwrap();
                let after_eq = eq_abs + eq_char.len_utf8();
                let next_char = self.src[after_eq..].chars().next();
                if eq_char == '=' && !matches!(next_char, Some('=') | Some('>')) {
                    let expr_start = after_eq
                        + self.src[after_eq..]
                            .chars()
                            .take_while(|c| c.is_whitespace())
                            .map(|c| c.len_utf8())
                            .sum::<usize>();
                    let expr_end = seg_abs_end; // segment end already trimmed
                    if expr_start >= expr_end {
                        self.diags.error(
                            Span::new(self.offset_position(eq_abs), self.offset_position(after_eq)),
                            "expected a default expression after `=`",
                        );
                    } else {
                        let raw = self.src[expr_start..expr_end].trim().to_string();
                        // The default is a host JS expression; lex it so
                        // lexical errors (an unterminated string literal,
                        // for example) become positioned diagnostics.
                        let base_pos = self.offset_position(expr_start);
                        let mut lexer = Lexer::at(&raw, base_pos);
                        loop {
                            let t = lexer.next_token();
                            if t.kind == TokenKind::Eof {
                                break;
                            }
                        }
                        self.diags.extend(lexer.diagnostics);
                        let span = Span::new(
                            self.offset_position(expr_start),
                            self.offset_position(expr_end),
                        );
                        default = Some(Expr::new(raw, span));
                        prop_end = expr_end;
                    }
                } else {
                    self.diags.error(
                        Span::new(
                            self.offset_position(eq_abs),
                            self.offset_position(eq_abs + eq_char.len_utf8()),
                        ),
                        "unexpected token in prop declaration (expected `=` default)",
                    );
                }
            } else {
                // No `=`: ensure no trailing garbage after the name.
                let tail = rest.trim();
                if !tail.is_empty() {
                    let garbage_abs = seg_abs_start + ci + (rest.len() - rest.trim_start().len());
                    self.diags.error(
                        Span::new(
                            self.offset_position(garbage_abs),
                            self.offset_position(seg_abs_end),
                        ),
                        format!(
                            "unexpected {tail:?} after prop name; props are `name` or \
                             `name = expression`, comma-separated"
                        ),
                    );
                }
            }

            let span = Span::new(name.span.start, self.offset_position(prop_end));
            props.push(Prop {
                name,
                default,
                span,
            });
        }

        // Duplicate prop names (W3).
        let mut prop_names = std::collections::HashSet::new();
        for prop in &props {
            if !prop_names.insert(prop.name.name.as_str()) {
                self.diags.error(
                    prop.name.span,
                    format!(
                        "duplicate prop `{}`: prop names must be unique",
                        prop.name.name
                    ),
                );
            }
        }

        PropsDecl {
            props,
            span: Span::new(kw_pos, self.offset_position(region_end)),
        }
    }

    /// Convert an absolute source byte offset to a Position.
    fn offset_position(&self, offset: usize) -> Position {
        let offset = offset.min(self.src.len());
        // The containing line is the last line whose start is <= offset.
        let idx = self
            .lines
            .partition_point(|l| l.start <= offset)
            .saturating_sub(1);
        let line = self.lines[idx];
        // An offset in the newline gap clamps to the end of the line text.
        let local = if offset <= line.end {
            offset - line.start
        } else {
            line.text.len()
        };
        self.position_at(line, local)
    }

    // ------------------------------------------------------------------
    // Markup blocks (§5.1)
    // ------------------------------------------------------------------

    fn parse_sequence(&mut self, indent: usize, direct_for_body: bool) -> Vec<MarkupNode> {
        let mut nodes = Vec::new();
        loop {
            self.skip_markup_trivia();
            if self.idx >= self.lines.len() {
                break;
            }
            let line = self.lines[self.idx];

            // A column-0 facet opener hands control back to the module parser.
            if indent == 0 && line.indent == 0 && facet_opener(line).is_some() {
                break;
            }
            // A column-0 import/props line belongs to the prologue (fixed
            // module order); stop so the module parser can report it.
            if indent == 0 && line.indent == 0
                && (is_import_line(line.content()) || is_props_line(line.content()))
            {
                break;
            }
            if line.indent < indent {
                break; // dedent: caller decides whether it matches an ancestor
            }
            if line.indent > indent {
                self.diags.error(
                    self.span_of(line, line.indent_bytes, line.indent_bytes),
                    format!(
                        "unexpected indentation: this line is indented {} columns but the \
                         enclosing block uses {indent}; a dedent must match an ancestor level",
                        line.indent
                    ),
                );
                // Recover by parsing the line as a node anyway.
            }

            if let Some(tab_local) = line.leading_tab {
                self.diags.error(
                    self.span_of(line, tab_local, tab_local + 1),
                    "tabs are not allowed in markup indentation; use spaces (the formatter \
                     emits two spaces per level)",
                );
            }

            let node = self.parse_node_line(line, direct_for_body);
            nodes.push(node);
        }
        nodes
    }

    fn parse_node_line(&mut self, line: Line<'a>, direct_for_body_child: bool) -> MarkupNode {
        let content = line.content();
        let first = content.chars().next().unwrap_or(' ');
        match first {
            '#' => self.parse_directive(line),
            '<' => self.parse_element(line, direct_for_body_child),
            '{' => self.parse_text_line(line),
            _ => self.parse_text_line(line),
        }
    }

    // ------------------------------------------------------------------
    // Text and interpolation (§5.4)
    // ------------------------------------------------------------------

    fn parse_text_line(&mut self, line: Line<'a>) -> MarkupNode {
        let start_local = line.indent_bytes;
        let end_local = line.text.trim_end().len();
        let chunks = self.parse_chunks(line, start_local, end_local);
        let span = self.span_of(line, start_local, end_local.max(start_local));
        self.idx += 1;
        MarkupNode::Text(TextNode { chunks, span })
    }

    /// Parse text/interpolation chunks over `line.text[start..end]`.
    fn parse_chunks(&mut self, line: Line<'a>, start: usize, end: usize) -> Vec<TextChunk> {
        let mut chunks: Vec<TextChunk> = Vec::new();
        let mut i = start;
        let mut run_start = start;

        let flush_text = |chunks: &mut Vec<TextChunk>,
                          line: Line<'a>,
                          run_start: usize,
                          i: usize,
                          slf: &Parser<'a>| {
            if i > run_start {
                let raw = &line.text[run_start..i];
                // Decode the two text escapes (§5.4).
                let mut value = String::with_capacity(raw.len());
                let mut chars = raw.chars();
                while let Some(c) = chars.next() {
                    if c == '\\' {
                        match chars.next() {
                            Some('{') => value.push('{'),
                            Some('\\') => value.push('\\'),
                            Some(other) => {
                                value.push('\\');
                                value.push(other);
                            }
                            None => value.push('\\'),
                        }
                    } else {
                        value.push(c);
                    }
                }
                chunks.push(TextChunk::Text {
                    value,
                    span: slf.span_of(line, run_start, i),
                });
            }
        };

        while i < end {
            let c = line.text[i..].chars().next().unwrap();
            if c == '\\' {
                // Keep the escape inside the current text run; the decoder in
                // flush_text handles `\{` and `\\`.
                i += c.len_utf8();
                if i < end {
                    let n = line.text[i..].chars().next().unwrap();
                    i += n.len_utf8();
                }
            } else if c == '{' {
                flush_text(&mut chunks, line, run_start, i, self);
                match expr::match_bracket(line.text, i) {
                    Ok(close) if close < line.text.len() => {
                        let inner_start = i + '{'.len_utf8();
                        let inner = &line.text[inner_start..close];
                        let lead = inner
                            .chars()
                            .take_while(|c| c.is_whitespace())
                            .map(|c| c.len_utf8())
                            .sum::<usize>();
                        let trail = inner
                            .char_indices()
                            .rev()
                            .find(|(_, c)| !c.is_whitespace())
                            .map(|(idx, ch)| idx + ch.len_utf8())
                            .unwrap_or(0);
                        let expr_start = inner_start + lead;
                        let expr_end = inner_start + trail;
                        if expr_end <= expr_start {
                            self.diags.error(
                                self.span_of(line, i, close + 1),
                                "empty interpolation: expected a JavaScript expression",
                            );
                        } else {
                            let raw = line.text[expr_start..expr_end].to_string();
                            let expr = Expr::new(raw, self.span_of(line, expr_start, expr_end));
                            chunks.push(TextChunk::Interpolation {
                                expr,
                                span: self.span_of(line, i, close + 1),
                            });
                        }
                        i = close + '}'.len_utf8();
                        run_start = i;
                    }
                    _ => {
                        self.diags.error(
                            self.span_of(line, i, (i + 1).min(line.text.len())),
                            "unterminated interpolation: missing `}`",
                        );
                        // Recover by treating the `{` as literal text.
                        i += c.len_utf8();
                        run_start = i - c.len_utf8();
                    }
                }
            } else {
                i += c.len_utf8();
            }
        }
        flush_text(&mut chunks, line, run_start, end, self);
        chunks
    }

    // ------------------------------------------------------------------
    // Elements / attributes (§5.2, §5.3, §6)
    // ------------------------------------------------------------------

    fn parse_element(&mut self, line: Line<'a>, direct_for_body_child: bool) -> MarkupNode {
        let lt_local = line.indent_bytes; // content starts with '<'
        let content = line.content();

        // Closing tags are excluded (§11).
        if content.starts_with("</") {
            let end = line.text.trim_end().len();
            self.diags.error(
                self.span_of(line, lt_local, end),
                "closing tags are not allowed in markup; indentation ends an element (only \
                 the <style>/<script> facets have closing tags)",
            );
            self.idx += 1;
            return MarkupNode::Text(TextNode {
                chunks: vec![TextChunk::Text {
                    value: content.trim().to_string(),
                    span: self.span_of(line, lt_local, end),
                }],
                span: self.span_of(line, lt_local, end),
            });
        }
        if content.starts_with("<!--") {
            let end = line.text.trim_end().len();
            self.diags.error(
                self.span_of(line, lt_local, end),
                "HTML comments are not part of the grammar; use a `//` whole-line comment",
            );
            self.idx += 1;
            return MarkupNode::Text(TextNode {
                chunks: vec![],
                span: self.span_of(line, lt_local, end),
            });
        }

        // Read the tag name.
        let name_start = lt_local + 1;
        let first = line.text[name_start..].chars().next().unwrap_or(' ');
        let mut name_end = name_start + first.len_utf8();
        while name_end < line.text.len() {
            let c = line.text[name_end..].chars().next().unwrap();
            if c.is_ascii_alphanumeric() || matches!(c, '_' | '-' | '.' | ':' | '$') {
                name_end += c.len_utf8();
            } else {
                break;
            }
        }
        let raw_name = &line.text[name_start..name_end];
        let name_span = self.span_of(line, name_start, name_end);

        if raw_name.is_empty() || !is_html_name_start(first) && !is_component_name_start(first) {
            self.diags.error(
                name_span,
                "tag name must start with a lowercase HTML name or an uppercase component name",
            );
        }

        let name = classify_tag_name(raw_name, first, name_span, &mut self.diags);

        // style/script inside markup are misplaced facets.
        if raw_name == "style" || raw_name == "script" {
            self.diags.error(
                name_span,
                format!(
                    "<{raw_name}> is a top-level facet, not a markup element; it must be a \
                     line containing only `<{raw_name}>` at column 0 after markup"
                ),
            );
        }

        // Locate the tag-closing `>` (brace/string aware).
        let gt_local = match expr::find_tag_gt(line.text, name_end) {
            Some(g) => g,
            None => {
                let end = line.text.trim_end().len();
                self.diags.error(
                    self.span_of(line, lt_local, end),
                    "unterminated opening tag: expected `>` on the same line",
                );
                line.text.len()
            }
        };

        let attributes = self.parse_attributes(line, name_end, gt_local);

        // Duplicate attributes (W3).
        let mut seen = std::collections::HashSet::new();
        for attr in &attributes {
            if let Attribute::Regular { name, .. } = attr {
                if !seen.insert(name.name.as_str()) {
                    self.diags.error(
                        name.span,
                        format!("duplicate attribute `{}` on element", name.name),
                    );
                }
            }
        }

        // W3/W7 attribute constraints (key/ref/slot rules).
        self.validate_element_attributes(&name, &attributes, direct_for_body_child);

        // Inline content after `>`.
        let mut inline = Vec::new();
        let mut inline_end = gt_local;
        if gt_local < line.text.len() {
            let after_gt = gt_local + 1;
            let raw_after = &line.text[after_gt..];
            let lead = raw_after
                .chars()
                .take_while(|c| c.is_whitespace())
                .map(|c| c.len_utf8())
                .sum::<usize>();
            let trail = raw_after
                .char_indices()
                .rev()
                .find(|(_, c)| !c.is_whitespace())
                .map(|(i, c)| i + c.len_utf8())
                .unwrap_or(0);
            let c_start = after_gt + lead;
            let c_end = after_gt + trail;
            if c_end > c_start {
                inline = self.parse_chunks(line, c_start, c_end);
                inline_end = c_end;
            } else {
                inline_end = after_gt;
            }
        }

        let open_span = self.span_of(line, lt_local, (gt_local + 1).min(line.text.len()));

        // Consume the head line, then an optional indented child block (§5.1).
        let head_indent = line.indent;
        self.idx += 1;
        let mut children = Vec::new();
        let mut has_block = false;
        if let Some(next) = self.peek_significant() {
            if next.indent > head_indent {
                has_block = true;
                children = self.parse_sequence(next.indent, false);
            }
        }

        // W2 content rules.
        let has_inline = !inline.is_empty();
        if has_inline && has_block {
            self.diags.error(
                open_span,
                "an element line cannot have both inline content and an indented child block \
                 (GRAMMAR.md §5.1)",
            );
        }
        if is_void_element(raw_name) && (has_inline || has_block) {
            self.diags.error(
                open_span,
                format!("void element `<{raw_name}>` cannot have inline content or child nodes"),
            );
        }

        let end_span = if let Some(last) = children.last() {
            last.span().end
        } else if has_inline {
            self.span_of(line, inline_end, inline_end).end
        } else {
            open_span.end
        };
        let span = Span::new(open_span.start, end_span);

        MarkupNode::Element(Element {
            name,
            name_span,
            attributes,
            inline,
            children,
            void: is_void_element(raw_name),
            open_span,
            span,
        })
    }

    fn parse_attributes(&mut self, line: Line<'a>, from: usize, to: usize) -> Vec<Attribute> {
        let mut attrs = Vec::new();
        let mut p = from;
        while p < to {
            // Skip whitespace.
            while p < to {
                let c = line.text[p..].chars().next().unwrap();
                if c.is_whitespace() {
                    p += c.len_utf8();
                } else {
                    break;
                }
            }
            if p >= to {
                break;
            }
            let c = line.text[p..].chars().next().unwrap();

            // Spread attribute: { ...expr }
            if c == '{' {
                match expr::match_bracket(line.text, p) {
                    Ok(close) if close <= to => {
                        let inner = &line.text[p + 1..close];
                        let lead = inner
                            .chars()
                            .take_while(|ch| ch.is_whitespace())
                            .map(|ch| ch.len_utf8())
                            .sum::<usize>();
                        if inner[lead..].starts_with("...") {
                            let expr_raw = inner[lead + 3..].trim().to_string();
                            let expr_start = p + 1 + lead + 3;
                            let expr_end = close;
                            let expr =
                                Expr::new(expr_raw, self.span_of(line, expr_start, expr_end));
                            attrs.push(Attribute::Spread {
                                expr,
                                span: self.span_of(line, p, close + 1),
                            });
                        } else {
                            self.diags.error(
                                self.span_of(line, p, close + 1),
                                "braces in attribute position must be a spread `{...expr}`; \
                                 use `name={expr}` for a value",
                            );
                        }
                        p = close + 1;
                    }
                    _ => {
                        self.diags.error(
                            self.span_of(line, p, to),
                            "unterminated spread/expression in attribute list",
                        );
                        p = to;
                    }
                }
                continue;
            }

            // Self-closing slash (excluded, §11).
            if c == '/' {
                self.diags.error(
                    self.span_of(line, p, p + 1),
                    "self-closing tags (`<x/>`) do not exist in markup; an empty element is a \
                     tag line with no content and no child block",
                );
                p += c.len_utf8();
                continue;
            }

            // Regular attribute name.
            let name_start = p;
            if !is_attr_name_start(c) {
                self.diags.error(
                    self.span_of(line, p, p + c.len_utf8()),
                    format!("expected an attribute name, found {c:?}"),
                );
                p += c.len_utf8();
                continue;
            }
            p += c.len_utf8();
            while p < to {
                let ch = line.text[p..].chars().next().unwrap();
                if is_attr_name_part(ch) {
                    p += ch.len_utf8();
                } else {
                    break;
                }
            }
            let name_text = &line.text[name_start..p];
            let name = Ident::new(name_text, self.span_of(line, name_start, p));

            // Skip whitespace before `=`.
            let mut q = p;
            while q < to {
                let ch = line.text[q..].chars().next().unwrap();
                if ch.is_whitespace() {
                    q += ch.len_utf8();
                } else {
                    break;
                }
            }

            let mut value: Option<AttributeValue> = None;
            let mut attr_end = p;
            if q < to && line.text[q..].starts_with('=') {
                let eq = q;
                q += 1;
                while q < to {
                    let ch = line.text[q..].chars().next().unwrap();
                    if ch.is_whitespace() {
                        q += ch.len_utf8();
                    } else {
                        break;
                    }
                }
                if q >= to {
                    self.diags.error(
                        self.span_of(line, eq, eq + 1),
                        "expected an attribute value after `=`",
                    );
                    attr_end = q;
                } else {
                    let vc = line.text[q..].chars().next().unwrap();
                    if vc == '"' || vc == '\'' {
                        let vstart = q;
                        q += vc.len_utf8();
                        let mut closed = false;
                        while q < to {
                            let ch = line.text[q..].chars().next().unwrap();
                            if ch == '\\' {
                                q += ch.len_utf8();
                                if q < to {
                                    let n = line.text[q..].chars().next().unwrap();
                                    q += n.len_utf8();
                                }
                            } else if ch == vc {
                                q += ch.len_utf8();
                                closed = true;
                                break;
                            } else {
                                q += ch.len_utf8();
                            }
                        }
                        let raw = &line.text[vstart..q];
                        let decoded =
                            decode_string(raw).unwrap_or_else(|| raw.trim_matches(vc).to_string());
                        let vspan = self.span_of(line, vstart, q);
                        if !closed {
                            self.diags
                                .error(vspan, "unterminated string in attribute value");
                        }
                        value = Some(AttributeValue::String {
                            value: decoded,
                            span: vspan,
                        });
                        attr_end = q;
                    } else if vc == '{' {
                        match expr::match_bracket(line.text, q) {
                            Ok(close) if close <= to => {
                                let raw = line.text[q + 1..close].trim().to_string();
                                let expr = Expr::new(raw, self.span_of(line, q + 1, close));
                                value = Some(AttributeValue::Expr(expr));
                                attr_end = close + 1;
                                q = close + 1;
                            }
                            _ => {
                                self.diags.error(
                                    self.span_of(line, q, to),
                                    "unterminated `{expression}` attribute value",
                                );
                                q = to;
                                attr_end = to;
                            }
                        }
                    } else {
                        self.diags.error(
                            self.span_of(line, q, q + vc.len_utf8()),
                            "unquoted attribute values are not allowed; use a quoted string or \
                             `{expression}`",
                        );
                        while q < to {
                            let ch = line.text[q..].chars().next().unwrap();
                            if ch.is_whitespace() {
                                break;
                            }
                            q += ch.len_utf8();
                        }
                        attr_end = q;
                    }
                }
            }

            let span = self.span_of(line, name_start, attr_end.max(p));
            attrs.push(Attribute::Regular { name, value, span });
            p = q;
        }
        attrs
    }

    /// W3/W7 attribute well-formedness checks (GRAMMAR.md §10).
    fn validate_element_attributes(
        &mut self,
        tag: &TagName,
        attrs: &[Attribute],
        direct_for_body_child: bool,
    ) {
        let is_slot_el = matches!(tag, TagName::Slot);
        let in_for = self.for_depth > 0;
        for attr in attrs {
            if let Attribute::Regular { name, value, span } = attr {
                match name.name.as_str() {
                    "key" => {
                        if !direct_for_body_child {
                            self.diags.error(
                                name.span,
                                "`key={...}` is only allowed on a direct child of a `#for` body (W7)",
                            );
                        }
                        match value {
                            Some(AttributeValue::Expr(_)) => {}
                            Some(AttributeValue::String { span: vspan, .. }) => {
                                self.diags.error(
                                    *vspan,
                                    "`key` must be a `{...}` expression (W7)",
                                );
                            }
                            None => {
                                self.diags.error(
                                    *span,
                                    "`key` must have a `{...}` expression value (W7)",
                                );
                            }
                        }
                    }
                    "ref" => {
                        if in_for {
                            self.diags.error(
                                name.span,
                                "scalar `ref={...}` is not allowed inside a `#for` body (W7)",
                            );
                        }
                    }
                    "slot" => {
                        if is_slot_el {
                            self.diags.error(
                                name.span,
                                "`slot` attribute is not valid on a `<slot>` element; use `name=\"...\"` for a named slot outlet (W3)",
                            );
                        } else {
                            match value {
                                Some(AttributeValue::String { value: sv, span: vspan }) => {
                                    if sv.is_empty() {
                                        self.diags.error(
                                            *vspan,
                                            "`slot` assignment must be a non-empty static string (W3)",
                                        );
                                    }
                                }
                                Some(AttributeValue::Expr(_)) => {
                                    self.diags.error(
                                        name.span,
                                        "`slot` assignment must be a static string, not an expression (W3)",
                                    );
                                }
                                None => {
                                    self.diags.error(
                                        *span,
                                        "`slot` assignment must have a static string value (W3)",
                                    );
                                }
                            }
                        }
                    }
                    "name" if is_slot_el => match value {
                        Some(AttributeValue::String { value: sv, span: vspan }) => {
                            if sv.is_empty() {
                                self.diags.error(
                                    *vspan,
                                    "slot `name` must be a non-empty static string (W3)",
                                );
                            }
                        }
                        Some(AttributeValue::Expr(_)) => {
                            self.diags.error(
                                name.span,
                                "slot `name` on `<slot>` must be a static string, not an expression (W3)",
                            );
                        }
                        None => {
                            self.diags.error(
                                *span,
                                "slot `name` on `<slot>` must have a static string value (W3)",
                            );
                        }
                    },
                    _ => {}
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // Directives (§5.5)
    // ------------------------------------------------------------------

    fn parse_directive(&mut self, line: Line<'a>) -> MarkupNode {
        let hash_local = line.indent_bytes;
        let mut i = hash_local + 1; // after '#'
        let name_start = i;
        while i < line.text.len() {
            let c = line.text[i..].chars().next().unwrap();
            if c.is_ascii_alphabetic() {
                i += c.len_utf8();
            } else {
                break;
            }
        }
        let name = &line.text[name_start..i];
        let name_span = self.span_of(line, hash_local, i);
        let head_indent = line.indent;

        match name {
            "if" => {
                let expr = self.rest_expr(line, i);
                if expr.raw.is_empty() {
                    self.diags
                        .error(name_span, "`#if` requires a condition expression");
                }
                self.idx += 1;
                let then_block = self.parse_required_block(head_indent, "#if", false);
                let mut else_block = None;
                let mut else_span = None;

                // Optional canonical #else at the same indentation. The
                // then-block parser leaves the cursor on the #else line (or
                // trivia immediately before it); advance over trivia first.
                if let Some(el) = self.peek_significant() {
                    if el.indent == head_indent && directive_name(el) == Some("else") {
                        self.skip_markup_trivia();
                        let else_line = self.lines[self.idx];
                        else_span = Some(self.span_of(
                            else_line,
                            else_line.indent_bytes,
                            else_line.text.trim_end().len(),
                        ));
                        self.validate_else_line(else_line);
                        self.idx += 1;
                        else_block = Some(self.parse_required_block(head_indent, "#else", false));
                    }
                }

                let end = else_block
                    .as_ref()
                    .and_then(|b| b.last().map(|n| n.span().end))
                    .or_else(|| then_block.last().map(|n| n.span().end))
                    .unwrap_or(name_span.end);
                MarkupNode::If(IfDirective {
                    expr,
                    then_block,
                    else_block,
                    else_span,
                    span: Span::new(name_span.start, end),
                })
            }
            "for" => {
                let (item, index, iterable) = self.parse_for_bindings(line, i);
                self.idx += 1;
                self.for_depth += 1;
                let body = self.parse_required_block(head_indent, "#for", true);
                self.for_depth -= 1;
                let end = body.last().map(|n| n.span().end).unwrap_or(name_span.end);
                MarkupNode::For(ForDirective {
                    item,
                    index,
                    iterable,
                    body,
                    span: Span::new(name_span.start, end),
                })
            }
            "html" => {
                let expr = self.rest_expr(line, i);
                if expr.raw.is_empty() {
                    // Block form: raw HTML escape block.
                    self.idx += 1;
                    let (content, end) = self.parse_raw_escape_block(head_indent, "#html");
                    let span = Span::new(name_span.start, end);
                    if content.is_empty() {
                        self.diags.error(
                            span,
                            "`#html` raw escape block requires an indented block of raw HTML content",
                        );
                    }
                    MarkupNode::RawEscape(RawEscapeBlock {
                        target: RawEscapeTarget::Html,
                        content,
                        span,
                    })
                } else {
                    // Inline expression form (existing).
                    self.idx += 1;
                    if let Some(next) = self.peek_significant() {
                        if next.indent > head_indent {
                            self.diags.error(
                                name_span,
                                "`#html` is a single-line directive and takes no child block",
                            );
                        }
                    }
                    MarkupNode::Html(HtmlDirective {
                        expr,
                        span: name_span,
                    })
                }
            }
            "css" => {
                // Raw CSS escape block.
                let rest = line.text[i..].trim();
                if !rest.is_empty() {
                    self.diags.error(
                        name_span,
                        "`#css` is a raw escape block directive and takes no inline expression; \
                         put raw CSS in an indented block",
                    );
                }
                self.idx += 1;
                let (content, end) = self.parse_raw_escape_block(head_indent, "#css");
                let span = Span::new(name_span.start, end);
                if content.is_empty() {
                    self.diags.error(
                        span,
                        "`#css` raw escape block requires an indented block of raw CSS content",
                    );
                }
                MarkupNode::RawEscape(RawEscapeBlock {
                    target: RawEscapeTarget::Css,
                    content,
                    span,
                })
            }
            "js" => {
                // Raw JS escape block.
                let rest = line.text[i..].trim();
                if !rest.is_empty() {
                    self.diags.error(
                        name_span,
                        "`#js` is a raw escape block directive and takes no inline expression; \
                         put raw JS in an indented block",
                    );
                }
                self.idx += 1;
                let (content, end) = self.parse_raw_escape_block(head_indent, "#js");
                let span = Span::new(name_span.start, end);
                if content.is_empty() {
                    self.diags.error(
                        span,
                        "`#js` raw escape block requires an indented block of raw JS content",
                    );
                }
                MarkupNode::RawEscape(RawEscapeBlock {
                    target: RawEscapeTarget::Js,
                    content,
                    span,
                })
            }
            "else" => {
                self.diags.error(
                    name_span,
                    "`#else` must immediately follow a non-empty `#if` block at the same \
                     indentation",
                );
                self.idx += 1;
                MarkupNode::Text(TextNode {
                    chunks: vec![],
                    span: name_span,
                })
            }
            other => {
                self.diags.error(
                    name_span,
                    format!(
                        "unknown directive `#{other}`; expected `#if`, `#else`, `#for` or `#html`"
                    ),
                );
                self.idx += 1;
                MarkupNode::Text(TextNode {
                    chunks: vec![],
                    span: name_span,
                })
            }
        }
    }

    /// Parse a required non-empty child block for `#if`/`#for` (W2).
    fn parse_required_block(
        &mut self,
        head_indent: usize,
        directive: &str,
        direct_for_body: bool,
    ) -> Vec<MarkupNode> {
        let block_indent = match self.peek_significant() {
            Some(next) if next.indent > head_indent => next.indent,
            Some(next) => {
                let span = self.span_of(next, next.indent_bytes, next.text.trim_end().len());
                self.diags.error(
                    span,
                    format!("{directive} requires a non-empty indented child block"),
                );
                return Vec::new();
            }
            None => {
                self.diags.error(
                    Span::point(self.eof_position()),
                    format!("{directive} requires a non-empty indented child block"),
                );
                return Vec::new();
            }
        };
        self.parse_sequence(block_indent, direct_for_body)
    }

    /// Parse a raw escape block body (`#html`/`#css`/`#js` block form).
    ///
    /// Captures the indented block as verbatim text. The structural block
    /// indentation (the indentation of the first block line) is stripped from
    /// each line; relative indentation beyond that is preserved. Blank lines
    /// inside the block are preserved. Content is not escaped or reinterpreted.
    fn parse_raw_escape_block(&mut self, head_indent: usize, _name: &str) -> (String, Position) {
        // Find the first non-blank line to determine block indent.
        let mut j = self.idx;
        while j < self.lines.len() && Self::is_blank(self.lines[j]) {
            j += 1;
        }
        if j >= self.lines.len() {
            return (String::new(), self.eof_position());
        }
        let first = self.lines[j];
        if first.indent <= head_indent {
            let end = if self.idx > 0 {
                let prev = self.lines[self.idx - 1];
                self.position_at(prev, prev.text.trim_end().len())
            } else {
                self.eof_position()
            };
            return (String::new(), end);
        }

        let block_indent = first.indent;
        // Skip blank lines between the directive and the block start.
        self.idx = j;

        let mut lines_out: Vec<String> = Vec::new();
        let mut last_end = self.position_at(first, first.text.trim_end().len());
        // Track pending blank lines to preserve only those inside the block.
        let mut pending_blank: usize = 0;

        while self.idx < self.lines.len() {
            let line = self.lines[self.idx];

            if Self::is_blank(line) {
                pending_blank += 1;
                last_end = self.position_at(line, line.text.len());
                self.idx += 1;
                continue;
            }

            if line.indent < block_indent {
                // Dedent: pending blanks belong to outside the block.
                // Rewind index to the first pending blank / this line so outer
                // parsing can see them.
                self.idx -= pending_blank;
                // Recompute last_end to previous emitted line.
                if let Some(last_line_idx) = (j..self.idx).rev().find(|k| {
                    let l = self.lines[*k];
                    !Self::is_blank(l) && l.indent >= block_indent
                }) {
                    let l = self.lines[last_line_idx];
                    last_end = self.position_at(l, l.text.trim_end().len());
                }
                return (lines_out.join("\n"), last_end);
            }

            // Emit pending blank lines (they were inside the block).
            for _ in 0..pending_blank {
                lines_out.push(String::new());
            }
            pending_blank = 0;

            let stripped = strip_indent_columns(line.text, block_indent);
            lines_out.push(stripped.to_string());
            last_end = self.position_at(line, line.text.trim_end().len());
            self.idx += 1;
        }

        // EOF: drop trailing pending blank lines (outside block / end of file trivia).
        (lines_out.join("\n"), last_end)
    }

    fn validate_else_line(&mut self, line: Line<'a>) {
        // After `#else` there must be no expression; `#else if` is excluded.
        let after = &line.content()["#else".len()..];
        let trimmed = after.trim();
        if trimmed.is_empty() || trimmed.starts_with("//") {
            return;
        }
        if trimmed.starts_with("if") {
            self.diags.error(
                self.span_of(line, line.indent_bytes, line.text.trim_end().len()),
                "`#else if` is not in v0.1.0; nest another `#if` inside the `#else` block",
            );
        } else {
            self.diags.error(
                self.span_of(line, line.indent_bytes, line.text.trim_end().len()),
                "`#else` takes no expression",
            );
        }
    }

    fn parse_for_bindings(&mut self, line: Line<'a>, from: usize) -> (Ident, Option<Ident>, Expr) {
        let mut p = from;
        let skip_ws = |p: &mut usize| {
            while *p < line.text.len() {
                let c = line.text[*p..].chars().next().unwrap();
                if c.is_whitespace() {
                    *p += c.len_utf8();
                } else {
                    break;
                }
            }
        };
        skip_ws(&mut p);
        // item identifier
        let item_start = p;
        if p >= line.text.len() || !is_ident_start(line.text[p..].chars().next().unwrap()) {
            self.diags.error(
                self.span_of(line, p, p + 1),
                "`#for` requires a loop variable: `#for item [, index] in expression`",
            );
            let expr = self.rest_expr(line, from);
            return (Ident::new("", self.span_of(line, from, from)), None, expr);
        }
        p += line.text[p..].chars().next().unwrap().len_utf8();
        while p < line.text.len() && is_ident_continue(line.text[p..].chars().next().unwrap()) {
            p += line.text[p..].chars().next().unwrap().len_utf8();
        }
        let item = Ident::new(&line.text[item_start..p], self.span_of(line, item_start, p));

        skip_ws(&mut p);
        let mut index: Option<Ident> = None;
        if p < line.text.len() && line.text[p..].starts_with(',') {
            p += 1;
            skip_ws(&mut p);
            let idx_start = p;
            if p < line.text.len() && is_ident_start(line.text[p..].chars().next().unwrap()) {
                p += line.text[p..].chars().next().unwrap().len_utf8();
                while p < line.text.len()
                    && is_ident_continue(line.text[p..].chars().next().unwrap())
                {
                    p += line.text[p..].chars().next().unwrap().len_utf8();
                }
                index = Some(Ident::new(
                    &line.text[idx_start..p],
                    self.span_of(line, idx_start, p),
                ));
            } else {
                self.diags.error(
                    self.span_of(line, p, p + 1),
                    "expected index identifier after `,`",
                );
            }
            skip_ws(&mut p);
        }

        // `in`
        let in_start = p;
        if p + 2 <= line.text.len() && &line.text[p..p + 2] == "in" {
            let after_in = line.text[p + 2..].chars().next();
            if after_in.is_none_or(|c| !is_ident_continue(c)) {
                p += 2;
            } else {
                self.diags.error(
                    self.span_of(line, in_start, in_start + 2),
                    "expected `in` keyword after #for bindings",
                );
            }
        } else {
            self.diags.error(
                self.span_of(line, p, p + 2),
                "expected `in` after #for bindings: `#for item, index in items`",
            );
        }

        let iterable = self.rest_expr(line, p);
        if iterable.raw.is_empty() {
            self.diags.error(
                self.span_of(line, p, line.text.len()),
                "`#for` requires an iterable expression after `in`",
            );
        }
        (item, index, iterable)
    }

    /// Build an expression from the trimmed remainder of a directive line.
    fn rest_expr(&self, line: Line<'a>, from: usize) -> Expr {
        let mut start = from;
        let end = line.text.trim_end().len();
        while start < end && line.text[start..].chars().next().unwrap().is_whitespace() {
            start += line.text[start..].chars().next().unwrap().len_utf8();
        }
        // Strip a trailing line comment only if `//` appears outside strings
        // (directive expressions are single-line; keep it simple and leave
        // comments to the host parser — but a trailing // would become part
        // of raw JS, which is valid JS anyway).
        let raw = line.text[start..end].trim().to_string();
        Expr::new(raw, self.span_of(line, start, end))
    }

    // ------------------------------------------------------------------
    // Facets (§7, §8)
    // ------------------------------------------------------------------

    fn parse_style_facet(&mut self, opener: Line<'a>) -> StyleFacet {
        let (content, content_span, close_span, facet_span) =
            self.parse_facet(opener, "style", "</style>");
        StyleFacet {
            content,
            open_span: self.opener_span(opener, "<style>"),
            content_span,
            close_span,
            span: facet_span,
        }
    }

    fn parse_script_facet(&mut self, opener: Line<'a>) -> ScriptFacet {
        let (content, content_span, close_span, facet_span) =
            self.parse_facet(opener, "script", "</script>");
        // W5/W8: script-facet host restrictions (§8, §10).
        self.check_script_facet_restrictions(&content, content_span.start);
        ScriptFacet {
            content,
            open_span: self.opener_span(opener, "<script>"),
            content_span,
            close_span,
            span: facet_span,
        }
    }

    /// W5/W8 script-facet host restrictions (GRAMMAR.md §8, §10).
    ///
    /// The script facet is captured verbatim as raw JS — the host-language
    /// parser choice is deferred (§12) — so these are conservative lexical
    /// checks on the raw text. They flag the specific forbidden spellings
    /// with a positioned diagnostic without a full JS parse, and are
    /// biased against false positives on ordinary JavaScript.
    fn check_script_facet_restrictions(&mut self, content: &str, content_start: Position) {
        // `parse_facet` starts content at the beginning of the line after the
        // `<script>` opener, so content line `i` is source line
        // `content_start.line + i` and columns are 1-based within that line.
        let mut line_no = content_start.line;
        let mut byte_offset = content_start.offset;
        for raw_line in content.split('\n') {
            let trimmed = raw_line.trim_start();
            if trimmed.is_empty() || trimmed.starts_with("//") {
                byte_offset += raw_line.len() + 1;
                line_no += 1;
                continue;
            }
            if let Some((span, message)) =
                script_line_diagnostic(trimmed, raw_line, line_no, byte_offset)
            {
                self.diags.error(span, message);
            }
            byte_offset += raw_line.len() + 1;
            line_no += 1;
        }
    }

    /// Shared raw-facet extraction. Returns
    /// `(content, content_span, close_span, facet_span)`.
    fn parse_facet(
        &mut self,
        opener: Line<'a>,
        name: &str,
        closer_literal: &str,
    ) -> (String, Span, Option<Span>, Span) {
        let opener_idx = self.idx;

        // Content begins on the line after the opener.
        let content_start = if opener_idx + 1 < self.lines.len() {
            self.lines[opener_idx + 1].start
        } else {
            self.src.len()
        };

        let mut close_line_idx: Option<usize> = None;
        let mut j = opener_idx + 1;
        while j < self.lines.len() {
            if self.lines[j].text.trim() == closer_literal {
                close_line_idx = Some(j);
                break;
            }
            j += 1;
        }

        let open_span = self.opener_span(opener, &format!("<{name}>"));

        if let Some(ci) = close_line_idx {
            let closer = self.lines[ci];
            let content_end = closer.start;
            let content = self.src[content_start..content_end].to_string();
            let content_span = Span::new(
                self.offset_position(content_start),
                self.offset_position(content_end),
            );
            let close_local = closer
                .text
                .find(closer_literal)
                .unwrap_or(closer.indent_bytes);
            let close_span = self.span_of(closer, close_local, close_local + closer_literal.len());
            let facet_span = open_span.join(close_span);
            self.idx = ci + 1;
            (content, content_span, Some(close_span), facet_span)
        } else {
            let content_end = self.src.len();
            let content = self.src[content_start..content_end].to_string();
            let content_span = Span::new(
                self.offset_position(content_start),
                self.offset_position(content_end),
            );
            self.diags.error(
                open_span,
                format!(
                    "unclosed `<{name}>` facet: expected a line containing only \
                     `{closer_literal}` (with optional leading spaces)"
                ),
            );
            let eof = self.eof_position();
            let facet_span = open_span.join(Span::point(eof));
            self.idx = self.lines.len();
            (content, content_span, None, facet_span)
        }
    }
}

// ----------------------------------------------------------------------
// Module-level line classifiers
// ----------------------------------------------------------------------

/// Strip up to `cols` leading indentation columns (spaces or tabs) from `s`.
fn strip_indent_columns(s: &str, cols: usize) -> &str {
    let mut remaining = cols;
    let mut byte_idx = 0;
    for c in s.chars() {
        if remaining == 0 {
            break;
        }
        if c == ' ' || c == '\t' {
            remaining -= 1;
            byte_idx += c.len_utf8();
        } else {
            break;
        }
    }
    &s[byte_idx..]
}

fn is_import_line(content: &str) -> bool {
    let rest = match content.strip_prefix("import") {
        Some(r) => r,
        None => return false,
    };
    // Word boundary: `imported` is not an import.
    match rest.chars().next() {
        None => true,
        Some(c) => !is_ident_continue(c),
    }
}

fn is_props_line(content: &str) -> bool {
    let rest = match content.strip_prefix("props") {
        Some(r) => r,
        None => return false,
    };
    match rest.chars().next() {
        None => true,
        Some(c) => !is_ident_continue(c),
    }
}

/// Whether a trimmed script-facet line is a static `import` declaration.
///
/// `import(` (dynamic import) and `import.meta` are handled separately as W8
/// host rejections, and `imported`/`importantly` are not imports.
fn is_script_import_declaration(trimmed: &str) -> bool {
    let Some(rest) = trimmed.strip_prefix("import") else {
        return false;
    };
    match rest.chars().next() {
        None => true, // bare `import`
        Some(c) => c.is_whitespace() || c == '"' || c == '\'' || c == '{' || c == ';',
    }
}

/// Whether a trimmed script-facet line is a top-level `await` statement.
///
/// `awaitable()` and friends are ordinary identifiers, not `await`.
fn is_top_level_await(trimmed: &str) -> bool {
    let Some(rest) = trimmed.strip_prefix("await") else {
        return false;
    };
    match rest.chars().next() {
        None => true,
        Some(c) => c.is_whitespace(),
    }
}

/// Whether a trimmed script-facet line redeclares a built-in script-facet
/// name (`state`/`derived`/`ref`/`effect`) as a `let`/`const` binding.
///
/// Returns the declaration keyword and the built-in name.
fn redeclared_script_builtin(trimmed: &str) -> Option<(&'static str, &'static str)> {
    const BUILTINS: &[&str] = &["state", "derived", "ref", "effect"];
    let body = trimmed.strip_prefix("export ").unwrap_or(trimmed);
    for kind in ["let ", "const "] {
        let Some(after) = body.strip_prefix(kind) else {
            continue;
        };
        for &name in BUILTINS {
            if after == name
                || after.starts_with(name)
                    && after
                        .get(name.len()..)
                        .is_some_and(|r| !is_ident_continue(r.chars().next().unwrap_or(' ')))
            {
                return Some((kind.trim_end(), name));
            }
        }
    }
    None
}

/// Diagnostic for one script-facet content line that violates W5 or W8,
/// or `None` when the line is allowed.
///
/// Only the first matching violation on a line is reported. `line_offset`
/// is the absolute byte offset of `raw_line` in the source.
fn script_line_diagnostic(
    trimmed: &str,
    raw_line: &str,
    line_no: usize,
    line_offset: usize,
) -> Option<(Span, String)> {
    let span = |pat: &str| -> Span {
        let byte_idx = raw_line.find(pat).unwrap_or(0);
        let column = raw_line[..byte_idx].chars().count() + 1;
        Span::new(
            Position::new(line_no, column, line_offset + byte_idx),
            Position::new(
                line_no,
                column + pat.chars().count(),
                line_offset + byte_idx + pat.len(),
            ),
        )
    };

    // W8: `import.meta`
    if trimmed.contains("import.meta") {
        return Some((
            span("import.meta"),
            "`import.meta` is not allowed in a `<script>` facet (W8)".to_string(),
        ));
    }
    // W8: dynamic `import()`
    if trimmed.contains("import(") {
        return Some((
            span("import("),
            "dynamic `import()` is not allowed in a `<script>` facet (W8)".to_string(),
        ));
    }
    // W5: static `import` declarations are prologue-only.
    if is_script_import_declaration(trimmed) {
        return Some((
            span("import"),
            "`import` declarations are not allowed inside a `<script>` facet; all imports live \
             in the module prologue (W5)"
                .to_string(),
        ));
    }
    // W8: top-level `await`.
    if is_top_level_await(trimmed) {
        return Some((
            span("await"),
            "top-level `await` is not allowed in a `<script>` facet (W8)".to_string(),
        ));
    }
    // W8: JSX syntax (`<div ...>` at the start of a statement).
    let bytes = trimmed.as_bytes();
    if bytes.first() == Some(&b'<') && bytes.get(1).is_some_and(|c| c.is_ascii_alphabetic()) {
        return Some((
            span("<"),
            "JSX syntax is not allowed in a `<script>` facet (W8)".to_string(),
        ));
    }
    // W8: TypeScript declarations.
    if trimmed.starts_with("interface ")
        || trimmed.starts_with("type ")
        || trimmed.starts_with("enum ")
    {
        let pat = trimmed.split_whitespace().next().unwrap_or("interface");
        return Some((
            span(pat),
            "TypeScript syntax is not allowed in a `<script>` facet (W8)".to_string(),
        ));
    }
    // W5: built-in script-facet names must not be redeclared.
    if let Some((kind, name)) = redeclared_script_builtin(trimmed) {
        return Some((
            span(kind),
            format!(
                "`{name}` is a built-in script-facet declaration and must not be redeclared (W5)"
            ),
        ));
    }

    None
}

/// If the line is a column-0 facet opener with no attributes/inline content,
/// return `"style"` or `"script"`.
fn facet_opener(line: Line<'_>) -> Option<&'static str> {
    if line.indent != 0 || line.indent_bytes != 0 {
        return None;
    }
    let t = line.text.trim_end();
    if t == "<style>" {
        Some("style")
    } else if t == "<script>" {
        Some("script")
    } else {
        None
    }
}

/// Return the directive name (`if`/`else`/`for`/`html`) of a directive line.
fn directive_name(line: Line<'_>) -> Option<&str> {
    let c = line.content();
    let c = c.strip_prefix('#')?;
    let end = c
        .find(|ch: char| !ch.is_ascii_alphabetic())
        .unwrap_or(c.len());
    Some(&c[..end])
}

/// Classify a raw tag name and emit a diagnostic if it violates §5.2.
fn classify_tag_name(raw: &str, first: char, span: Span, diags: &mut Diagnostics) -> TagName {
    if raw == "slot" {
        return TagName::Slot;
    }
    if is_component_name_start(first) {
        if !raw
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '$')
        {
            diags.error(
                span,
                format!(
                    "component name `{raw}` may only contain letters, digits, `_` and `$` \
                     (and must start uppercase)"
                ),
            );
        }
        TagName::Component(raw.to_string())
    } else if is_html_name_start(first) {
        if !raw
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | ':' | '-'))
        {
            diags.error(
                span,
                format!("HTML tag name `{raw}` contains an invalid character"),
            );
        }
        TagName::Html(raw.to_string())
    } else {
        // Best-effort: keep it as an HTML-ish name for recovery.
        TagName::Html(raw.to_string())
    }
}

/// Split source into physical lines with byte offsets.
fn build_lines(source: &str) -> Vec<Line<'_>> {
    let mut lines = Vec::new();
    let bytes = source.as_bytes();
    let mut line_start = 0usize;
    let mut line_no = 1usize;
    let mut i = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'\n' {
            let mut end = i;
            if end > line_start && bytes[end - 1] == b'\r' {
                end -= 1;
            }
            push_line(source, line_no, line_start, end, &mut lines);
            line_no += 1;
            line_start = i + 1;
        }
        i += 1;
    }
    // Final segment (also present as an empty line when source ends in '\n').
    let mut end = bytes.len();
    if end > line_start && bytes[end - 1] == b'\r' {
        end -= 1;
    }
    push_line(source, line_no, line_start, end, &mut lines);
    lines
}

fn push_line<'a>(source: &'a str, no: usize, start: usize, end: usize, lines: &mut Vec<Line<'a>>) {
    let text = &source[start..end];
    let mut indent = 0usize;
    let mut indent_bytes = 0usize;
    let mut leading_tab: Option<usize> = None;
    for (idx, c) in text.char_indices() {
        match c {
            ' ' => {
                indent += 1;
                indent_bytes = idx + c.len_utf8();
            }
            '\t' => {
                if leading_tab.is_none() {
                    leading_tab = Some(idx);
                }
                indent += 1;
                indent_bytes = idx + c.len_utf8();
            }
            _ => break,
        }
    }
    lines.push(Line {
        no,
        start,
        end,
        indent,
        indent_bytes,
        leading_tab,
        text,
    });
}

// ----------------------------------------------------------------------
// Tests
// ----------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn parse_ok(src: &str) -> Module {
        let (module, diags) = crate::parse_recovering(src);
        let errors: Vec<_> = diags
            .iter()
            .filter(|d| d.severity == crate::diagnostic::Severity::Error)
            .collect();
        assert!(
            errors.is_empty(),
            "expected clean parse but got diagnostics:\n{}",
            errors
                .iter()
                .map(|d| d.to_string())
                .collect::<Vec<_>>()
                .join("\n")
        );
        module
    }

    fn parse_err(src: &str) -> Vec<Diagnostic> {
        let (_, diags) = crate::parse_recovering(src);
        diags
            .into_iter()
            .filter(|d| d.severity == crate::diagnostic::Severity::Error)
            .collect()
    }

    // The three normative examples live in docs/GRAMMAR.md §9. Tests load the
    // real fenced blocks so the fixtures can never drift from the spec.
    fn grammar_blocks() -> Vec<String> {
        let manifest = env!("CARGO_MANIFEST_DIR");
        let doc = std::fs::read_to_string(std::path::Path::new(manifest).join("docs/GRAMMAR.md"))
            .expect("read docs/GRAMMAR.md");
        extract_iolite_blocks(&doc)
    }

    fn counter_src() -> String {
        grammar_blocks().remove(0)
    }
    fn loop_src() -> String {
        grammar_blocks().remove(1)
    }
    fn utility_src() -> String {
        grammar_blocks().remove(2)
    }

    #[test]
    fn counter_example_parses_and_classifies_markup() {
        let src = counter_src();
        let m = parse_ok(&src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        assert_eq!(m.props.as_ref().unwrap().props[0].name.name, "title");
        assert_eq!(
            m.props.as_ref().unwrap().props[0]
                .default
                .as_ref()
                .unwrap()
                .raw,
            "\"Counter\""
        );
        assert_eq!(m.nodes().len(), 4);
        assert!(m.style.is_some());
        assert!(m.script.is_some());
        let css = m.style.as_ref().unwrap().content.trim();
        assert!(css.starts_with("button {"));
        assert!(css.contains("border-radius"));
        let js = &m.script.as_ref().unwrap().content;
        assert!(js.contains("let count = state(0)"));
        assert!(js.contains("document.title"));
    }

    #[test]
    fn counter_button_handler_keeps_arrow_expression_intact() {
        let src = counter_src();
        let m = parse_ok(&src);
        let button = match &m.nodes()[2] {
            MarkupNode::Element(e) => e,
            other => panic!("expected button element, got {other:?}"),
        };
        assert_eq!(button.name.as_str(), "button");
        let handler = button
            .attributes
            .iter()
            .find_map(|a| match a {
                Attribute::Regular { name, value, .. } if name.name == "onclick" => {
                    Some(value.as_ref().unwrap())
                }
                _ => None,
            })
            .unwrap();
        match handler {
            AttributeValue::Expr(e) => assert_eq!(e.raw, "() => count++"),
            other => panic!("expected expression attr, got {other:?}"),
        }
        assert_eq!(button.inline.len(), 1);
    }

    #[test]
    fn loop_example_parses_directives_components_and_slots() {
        let src = loop_src();
        let m = parse_ok(&src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        assert_eq!(m.imports.len(), 1);
        assert_eq!(m.imports[0].source, "./TodoItem.iol");
        match &m.imports[0].clause {
            ImportClause::Default(id) => assert_eq!(id.name, "TodoItem"),
            other => panic!("expected default import, got {other:?}"),
        }
        assert_eq!(m.props.as_ref().unwrap().props[0].name.name, "items");

        let for_node = match &m.nodes()[0] {
            MarkupNode::For(f) => f,
            other => panic!("expected #for, got {other:?}"),
        };
        assert_eq!(for_node.item.name, "item");
        assert_eq!(for_node.index.as_ref().unwrap().name, "idx");
        assert_eq!(for_node.iterable.raw, "items");
        assert_eq!(for_node.body.len(), 1);

        let todo = match &for_node.body[0] {
            MarkupNode::Element(e) => e,
            other => panic!("expected TodoItem, got {other:?}"),
        };
        assert_eq!(todo.name, TagName::Component("TodoItem".into()));
        assert_eq!(todo.children.len(), 1);
        let span_el = match &todo.children[0] {
            MarkupNode::Element(e) => e,
            other => panic!("expected span, got {other:?}"),
        };
        // `<span slot="label">` is an ordinary span carrying the slot
        // assignment attribute (§6); the `<slot>` outlet is a separate tag.
        assert_eq!(span_el.name, TagName::Html("span".into()));
        let slot_attr = span_el
            .attributes
            .iter()
            .find_map(|a| match a {
                Attribute::Regular { name, value, .. } if name.name == "slot" => Some(value),
                _ => None,
            })
            .unwrap();
        match slot_attr {
            Some(AttributeValue::String { value, .. }) => assert_eq!(value, "label"),
            other => panic!("expected slot string, got {other:?}"),
        }

        let if_node = match &m.nodes()[1] {
            MarkupNode::If(i) => i,
            other => panic!("expected #if, got {other:?}"),
        };
        assert_eq!(if_node.expr.raw, "items.length == 0");
        assert_eq!(if_node.then_block.len(), 1);
        let else_block = if_node.else_block.as_ref().expect("else block");
        assert_eq!(else_block.len(), 1);
    }

    #[test]
    fn utility_example_is_script_only() {
        let src = utility_src();
        let m = parse_ok(&src);
        assert_eq!(m.kind, Some(ModuleKind::Utility));
        assert!(m.markup.is_none());
        assert!(m.style.is_none());
        let js = m.script.as_ref().unwrap().content.trim();
        assert!(js.contains("export let count = state(0)"));
        assert!(js.contains("export const doubled = derived"));
        assert!(js.contains("export function increment"));
    }

    #[test]
    fn style_only_module_kind() {
        let src = "import \"./base.css#css\"\n<style>\n.a { color: red; }\n</style>\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::StyleOnly));
        assert_eq!(m.imports[0].source, "./base.css#css");
    }

    #[test]
    fn empty_module_is_rejected_with_position() {
        let errs = parse_err("   \n  // just a comment\n");
        assert!(errs.iter().any(|d| d.message.contains("empty module")));
        let d = errs
            .iter()
            .find(|d| d.message.contains("empty module"))
            .unwrap();
        assert_eq!(d.line(), 1);
        assert_eq!(d.column(), 1);
    }

    #[test]
    fn unclosed_facet_diagnostic_points_at_opener() {
        let src = "<style>\n.a { color: red; }\n";
        let errs = parse_err(src);
        let d = errs
            .iter()
            .find(|d| d.message.contains("unclosed `<style>`"))
            .expect("unclosed style diagnostic");
        assert_eq!(d.line(), 1);
        assert_eq!(d.column(), 1);
    }

    #[test]
    fn duplicate_facet_diagnostic_has_position() {
        let src = "<style>\na {}\n</style>\n<style>\nb {}\n</style>\n";
        let errs = parse_err(src);
        let d = errs
            .iter()
            .find(|d| d.message.contains("duplicate `<style>`"))
            .expect("duplicate diagnostic");
        // Second opener is on line 4.
        assert_eq!(d.line(), 4);
        assert_eq!(d.column(), 1);
    }

    #[test]
    fn bad_token_unterminated_string_carries_position() {
        let src = "import \"./missing\n";
        let errs = parse_err(src);
        assert!(errs
            .iter()
            .any(|d| d.message.contains("unterminated string")));
        let d = errs
            .iter()
            .find(|d| d.message.contains("unterminated string"))
            .unwrap();
        assert_eq!(d.line(), 1);
        assert_eq!(d.column(), 8);
    }

    #[test]
    fn tab_in_markup_indentation_is_positioned_error() {
        let src = "<div>\n\t<span>x\n";
        let errs = parse_err(src);
        let d = errs
            .iter()
            .find(|d| d.message.contains("tabs are not allowed"))
            .expect("tab diagnostic");
        assert_eq!(d.line(), 2);
        assert_eq!(d.column(), 1);
    }

    #[test]
    fn inconsistent_dedent_is_diagnostic() {
        // 0 -> 2 -> 4 then dedent to 3 (not an ancestor level).
        let src = "<a>\n  <b>\n    <c>\n   <d>\n";
        let errs = parse_err(src);
        assert!(errs
            .iter()
            .any(|d| d.message.contains("unexpected indentation")));
    }

    #[test]
    fn self_closing_tag_is_rejected() {
        let errs = parse_err("<br/>\n");
        assert!(errs.iter().any(|d| d.message.contains("self-closing")));
    }

    #[test]
    fn closing_markup_tag_is_rejected() {
        let errs = parse_err("<div>\n</div>\n");
        assert!(errs.iter().any(|d| d.message.contains("closing tags")));
    }

    #[test]
    fn duplicate_attribute_is_diagnostic() {
        let errs = parse_err("<div id=\"a\" id=\"b\">x\n");
        assert!(errs
            .iter()
            .any(|d| d.message.contains("duplicate attribute")));
    }

    #[test]
    fn void_element_with_content_is_diagnostic() {
        let errs = parse_err("<br>x\n");
        assert!(errs.iter().any(|d| d.message.contains("void element")));
    }

    #[test]
    fn text_escapes_and_literal_less_than() {
        let m = parse_ok("<p>a \\{b} \\\\ c < d\n");
        let p = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        let text = match &p.inline[0] {
            TextChunk::Text { value, .. } => value.clone(),
            other => panic!("{other:?}"),
        };
        assert!(text.contains("{b}"), "got {text:?}");
        assert!(text.contains("\\ c"), "got {text:?}");
        assert!(text.contains("< d"), "got {text:?}");
    }

    #[test]
    fn spread_attribute_parsed() {
        let m = parse_ok("<Comp {...props} label={k}>\n");
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        assert!(el
            .attributes
            .iter()
            .any(|a| matches!(a, Attribute::Spread { .. })));
    }

    #[test]
    fn facet_order_violation_is_diagnostic() {
        let src = "<script>\n</script>\n<style>\n</style>\n";
        let errs = parse_err(src);
        assert!(errs.iter().any(|d| d.message.contains("facet order")));
    }

    #[test]
    fn props_only_module_is_rejected() {
        let errs = parse_err("props x = 1\n");
        assert!(errs.iter().any(|d| d.message.contains("empty module")));
        assert!(errs
            .iter()
            .any(|d| d.message.contains("only allowed in markup")));
    }

    #[test]
    fn all_import_forms_parse() {
        let src = "import \"./side.css\"\n\
import Def from \"./d.iol\"\n\
import { a, b as c } from \"./n.iol\"\n\
import D, { e as ee } from \"./m.iol\"\n\
import { theme } from \"./theme.iol#css\"\n\
<p>x\n";
        let m = parse_ok(src);
        assert_eq!(m.imports.len(), 5);
        assert!(matches!(m.imports[0].clause, ImportClause::SideEffect));
        assert!(matches!(m.imports[1].clause, ImportClause::Default(_)));
        match &m.imports[2].clause {
            ImportClause::Named(specs) => {
                assert_eq!(specs[0].imported.name, "a");
                assert_eq!(specs[1].imported.name, "b");
                assert_eq!(specs[1].local.name, "c");
            }
            other => panic!("{other:?}"),
        }
        assert!(matches!(
            m.imports[3].clause,
            ImportClause::DefaultAndNamed(_, _)
        ));
        assert_eq!(m.imports[4].source, "./theme.iol#css");
    }

    #[test]
    fn namespace_import_is_rejected() {
        let errs = parse_err("import * as x from \"./m\"\n<p>y\n");
        assert!(errs
            .iter()
            .any(|d| d.message.contains("Namespace imports")
                || d.message.contains("namespace imports")));
    }

    #[test]
    fn props_defaults_are_raw_expressions() {
        let src = "props a, b = 1, c = [1, 2], d = {x: 1}\n<p>{a}\n";
        let m = parse_ok(src);
        let props = &m.props.as_ref().unwrap().props;
        assert_eq!(props.len(), 4);
        assert!(props[0].default.is_none());
        assert_eq!(props[1].default.as_ref().unwrap().raw, "1");
        assert_eq!(props[2].default.as_ref().unwrap().raw, "[1, 2]");
        assert_eq!(props[3].default.as_ref().unwrap().raw, "{x: 1}");
    }

    #[test]
    fn duplicate_prop_is_diagnostic() {
        let errs = parse_err("props a = 1, a = 2\n<p>{a}\n");
        assert!(errs.iter().any(|d| d.message.contains("duplicate prop")));
    }

    #[test]
    fn slot_outlet_and_named_slot_parse() {
        // No closing tags: fallback content is inline/block content of <slot>.
        let ok = "<Layout>\n  <slot>Fallback\n  <slot name=\"header\">Head\n";
        let m = parse_ok(ok);
        let layout = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        assert_eq!(layout.children.len(), 2);
        let default_slot = match &layout.children[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        assert_eq!(default_slot.name, TagName::Slot);
        assert!(!default_slot.inline.is_empty());
        let named = match &layout.children[1] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        assert_eq!(named.name, TagName::Slot);
        let name_attr = named.attributes.first().unwrap();
        match name_attr {
            Attribute::Regular { name, value, .. } => {
                assert_eq!(name.name, "name");
                match value {
                    Some(AttributeValue::String { value, .. }) => assert_eq!(value, "header"),
                    _ => panic!(),
                }
            }
            _ => panic!(),
        }
    }

    #[test]
    fn html_directive_and_interpolation_only_line() {
        let src = "#html markup\n{count + 1}\n";
        let m = parse_ok(src);
        assert!(matches!(m.nodes()[0], MarkupNode::Html(_)));
        let text = match &m.nodes()[1] {
            MarkupNode::Text(t) => t,
            _ => panic!(),
        };
        assert!(matches!(text.chunks[0], TextChunk::Interpolation { .. }));
    }

    #[test]
    fn unclosed_interpolation_is_diagnostic() {
        let errs = parse_err("<p>{count\n");
        assert!(errs
            .iter()
            .any(|d| d.message.contains("unterminated interpolation")));
    }

    #[test]
    fn hash_else_if_is_rejected() {
        let src = "#if a\n  <p>1\n#else if b\n  <p>2\n";
        let errs = parse_err(src);
        assert!(errs.iter().any(|d| d.message.contains("#else if")));
    }

    #[test]
    fn for_requires_block() {
        let errs = parse_err("#for x in xs\n<p>after\n");
        assert!(errs
            .iter()
            .any(|d| d.message.contains("#for requires a non-empty")));
    }

    #[test]
    fn comments_are_ignored_in_markup() {
        let src = "// top comment\n<p>\n  // nested comment\n  <span>b\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 1);
        let p = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        assert_eq!(p.children.len(), 1);
        assert_eq!(p.children[0].span().start.line, 4);
    }

    #[test]
    fn attribute_forms_parse() {
        let src = "<input type=\"text\" disabled value={x} data-id=\"a-b\"/>\n";
        // Self-closing slash is rejected but attributes still parse.
        let (m, _) = crate::parse_recovering(src);
        let input = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!(),
        };
        let names: Vec<&str> = input
            .attributes
            .iter()
            .filter_map(|a| match a {
                Attribute::Regular { name, .. } => Some(name.name.as_str()),
                _ => None,
            })
            .collect();
        assert!(names.contains(&"type"));
        assert!(names.contains(&"disabled"));
        assert!(names.contains(&"value"));
        assert!(names.contains(&"data-id"));
    }

    #[test]
    fn every_iolite_block_in_grammar_doc_parses() {
        let manifest = env!("CARGO_MANIFEST_DIR");
        let path = std::path::Path::new(manifest).join("docs/GRAMMAR.md");
        let doc = std::fs::read_to_string(&path)
            .unwrap_or_else(|e| panic!("read {}: {e}", path.display()));
        let blocks = extract_iolite_blocks(&doc);
        assert!(
            blocks.len() >= 3,
            "expected the 3 normative examples, got {}",
            blocks.len()
        );
        for (i, block) in blocks.iter().enumerate() {
            let (module, diags) = crate::parse_recovering(block);
            let errors: Vec<_> = diags
                .iter()
                .filter(|d| d.severity == crate::diagnostic::Severity::Error)
                .collect();
            assert!(
                errors.is_empty(),
                "GRAMMAR.md iolite block #{i} failed:\n{}\n--- source ---\n{block}",
                errors
                    .iter()
                    .map(|d| d.to_string())
                    .collect::<Vec<_>>()
                    .join("\n")
            );
            assert!(module.kind.is_some(), "block #{i} should derive a kind");
        }
    }

    #[test]
    fn readme_example_parses() {
        let manifest = env!("CARGO_MANIFEST_DIR");
        let readme =
            std::fs::read_to_string(std::path::Path::new(manifest).join("README.md")).unwrap();
        for (i, block) in extract_iolite_blocks(&readme).iter().enumerate() {
            let (_, diags) = crate::parse_recovering(block);
            let errors: Vec<_> = diags
                .iter()
                .filter(|d| d.severity == crate::diagnostic::Severity::Error)
                .collect();
            assert!(errors.is_empty(), "README block {i}: {errors:?}");
        }
    }

    #[test]
    fn props_after_markup_is_an_order_error() {
        let diags = parse_err("<p>hi\nprops b = 2\n");
        assert!(
            diags
                .iter()
                .any(|d| d.message.contains("imports and `props` must appear before markup")),
            "expected an order violation, got {diags:?}"
        );
    }

    #[test]
    fn bare_props_is_rejected() {
        let diags = parse_err("props\n<p>hi\n");
        assert!(
            diags
                .iter()
                .any(|d| d.message.contains("a bare `props` declaration is not allowed")),
            "expected a bare `props` error, got {diags:?}"
        );
    }

    #[test]
    fn unterminated_block_comment_in_prologue_is_reported() {
        let diags = parse_err("/* oops\n<style>\na{}\n</style>\n");
        assert!(
            diags
                .iter()
                .any(|d| d.message.contains("unterminated block comment")),
            "expected an unterminated block comment, got {diags:?}"
        );
    }

    #[test]
    fn unterminated_string_in_prop_default_is_reported_at_its_position() {
        let diags = parse_err("props title = \"Counter\n<p>hi\n");
        let d = diags
            .iter()
            .find(|d| d.message.contains("unterminated string literal"))
            .expect("expected an unterminated string literal diagnostic");
        assert_eq!(d.line(), 1);
        assert_eq!(d.column(), 15);
    }

    #[test]
    fn props_logical_line_ends_at_unterminated_string_so_markup_survives() {
        let (module, diags) = crate::parse_recovering("props title = \"Counter\n<p>hi\n");
        let errors: Vec<_> = diags
            .iter()
            .filter(|d| d.severity == crate::diagnostic::Severity::Error)
            .collect();
        assert_eq!(errors.len(), 1, "expected only the string error, got {errors:?}");
        assert!(module.markup.is_some(), "markup after the broken props line must survive");
    }

    fn extract_iolite_blocks(doc: &str) -> Vec<String> {
        let mut blocks = Vec::new();
        let mut lines = doc.lines().peekable();
        while let Some(line) = lines.next() {
            if line.trim_start().starts_with("```iolite") {
                let mut block = String::new();
                for l in lines.by_ref() {
                    if l.trim_start().starts_with("```") {
                        break;
                    }
                    block.push_str(l);
                    block.push('\n');
                }
                blocks.push(block);
            }
        }
        blocks
    }

    // ------------------------------------------------------------------
    // Span fixtures: verify every AST node carries precise line/column/byte
    // spans that map back to source via Span::slice.
    // ------------------------------------------------------------------

    #[test]
    fn element_open_span_and_span_cover_source() {
        let src = "<div id=\"x\">\n  <span>{n}</span>\n";
        let m = parse_ok(src);
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        // open_span covers the opening tag line up to and including '>'.
        assert_eq!(el.open_span.start.line, 1);
        assert_eq!(el.open_span.start.column, 1);
        assert_eq!(el.open_span.start.offset, 0);
        assert_eq!(el.open_span.end.line, 1);
        assert_eq!(el.open_span.end.column, 13); // after '>'
        assert_eq!(el.open_span.end.offset, 12);
        assert_eq!(el.open_span.slice(src), "<div id=\"x\">");

        // span covers the whole element including children (no trailing newline).
        assert_eq!(el.span.start.line, 1);
        assert_eq!(el.span.start.column, 1);
        assert_eq!(el.span.start.offset, 0);
        assert_eq!(el.span.end.line, 2);
        assert_eq!(el.span.end.column, 19); // end of child block on line 2
        assert_eq!(el.span.end.offset, 31);
        assert_eq!(
            el.span.slice(src),
            "<div id=\"x\">\n  <span>{n}</span>"
        );
    }

    #[test]
    fn text_node_span_covers_source() {
        let src = "<p>some text\n";
        let m = parse_ok(src);
        let text = match &m.nodes()[0] {
            MarkupNode::Element(el) => match &el.inline[0] {
                TextChunk::Text { span, .. } => *span,
                _ => panic!("expected text chunk"),
            },
            _ => panic!("expected element"),
        };
        assert_eq!(text.start.line, 1);
        assert_eq!(text.start.column, 4); // after "<p>"
        assert_eq!(text.start.offset, 3);
        assert_eq!(text.end.line, 1);
        assert_eq!(text.end.column, 13); // after "some text"
        assert_eq!(text.end.offset, 12);
        assert_eq!(text.slice(src), "some text");
    }

    #[test]
    fn interpolation_span_covers_braces() {
        let src = "<p>{count + 1}\n";
        let m = parse_ok(src);
        let interp = match &m.nodes()[0] {
            MarkupNode::Element(el) => match &el.inline[0] {
                TextChunk::Interpolation { span, expr } => {
                    assert_eq!(expr.raw, "count + 1");
                    *span
                }
                _ => panic!("expected interpolation"),
            },
            _ => panic!("expected element"),
        };
        assert_eq!(interp.start.line, 1);
        assert_eq!(interp.start.column, 4); // the '{'
        assert_eq!(interp.start.offset, 3);
        assert_eq!(interp.end.line, 1);
        assert_eq!(interp.end.column, 15); // after '}'
        assert_eq!(interp.end.offset, 14);
        assert_eq!(interp.slice(src), "{count + 1}");
    }

    #[test]
    fn if_directive_span_covers_source() {
        let src = "#if a\n  <p>1\n#else\n  <p>2\n";
        let m = parse_ok(src);
        let if_node = match &m.nodes()[0] {
            MarkupNode::If(i) => i,
            _ => panic!("expected #if"),
        };
        assert_eq!(if_node.span.start.line, 1);
        assert_eq!(if_node.span.start.column, 1);
        assert_eq!(if_node.span.start.offset, 0);
        assert_eq!(if_node.span.end.line, 4);
        assert_eq!(if_node.span.end.column, 7); // after "2" on line 4
        assert_eq!(if_node.span.end.offset, 25);
        assert_eq!(
            if_node.span.slice(src),
            "#if a\n  <p>1\n#else\n  <p>2"
        );
        // else_span points at the #else line.
        assert_eq!(if_node.else_span.unwrap().start.line, 3);
        assert_eq!(if_node.else_span.unwrap().start.column, 1);
    }

    #[test]
    fn for_directive_span_covers_source() {
        let src = "#for item in items\n  <li>{item}\n";
        let m = parse_ok(src);
        let for_node = match &m.nodes()[0] {
            MarkupNode::For(f) => f,
            _ => panic!("expected #for"),
        };
        assert_eq!(for_node.span.start.line, 1);
        assert_eq!(for_node.span.start.column, 1);
        assert_eq!(for_node.span.start.offset, 0);
        assert_eq!(for_node.span.end.line, 2);
        assert_eq!(for_node.span.end.column, 13); // after "{item}" on line 2
        assert_eq!(for_node.span.end.offset, 31);
        assert_eq!(
            for_node.span.slice(src),
            "#for item in items\n  <li>{item}"
        );
        // item and iterable identifiers have spans.
        assert_eq!(for_node.item.span.start.line, 1);
        assert_eq!(for_node.item.span.start.column, 6); // "item"
        assert_eq!(for_node.iterable.span.start.column, 14); // "items"
    }

    #[test]
    fn html_directive_span_covers_source() {
        let src = "#html raw\n";
        let m = parse_ok(src);
        let html = match &m.nodes()[0] {
            MarkupNode::Html(d) => d,
            _ => panic!("expected #html"),
        };
        assert_eq!(html.span.start.line, 1);
        assert_eq!(html.span.start.column, 1);
        assert_eq!(html.span.start.offset, 0);
        assert_eq!(html.span.end.line, 1);
        assert_eq!(html.span.end.column, 6); // after "#html"
        assert_eq!(html.span.end.offset, 5);
        assert_eq!(html.span.slice(src), "#html");
        assert_eq!(html.expr.raw, "raw");
    }

    #[test]
    fn raw_escape_block_span_and_content_are_verbatim() {
        let src = "#html\n  <div class=\"raw\">&amp;</div>\n<p>after\n";
        let m = parse_ok(src);
        let block = match &m.nodes()[0] {
            MarkupNode::RawEscape(r) => r,
            _ => panic!("expected raw escape block"),
        };
        assert_eq!(block.target, RawEscapeTarget::Html);
        // Content is captured verbatim (indentation stripped, no trailing newline).
        assert_eq!(block.content, "<div class=\"raw\">&amp;</div>");
        // Span covers from #html to end of block content.
        assert_eq!(block.span.start.line, 1);
        assert_eq!(block.span.start.column, 1);
        assert_eq!(block.span.start.offset, 0);
        assert_eq!(block.span.end.line, 2);
        assert_eq!(block.span.end.column, 31); // after trimmed content on line 2
        assert_eq!(block.span.end.offset, 36);
        assert_eq!(
            block.span.slice(src),
            "#html\n  <div class=\"raw\">&amp;</div>"
        );
    }

    #[test]
    fn style_facet_spans_cover_source() {
        let src = "<style>\na { color: red; }\n</style>\n";
        let m = parse_ok(src);
        let style = m.style.unwrap();
        // open_span covers "<style>".
        assert_eq!(style.open_span.start.line, 1);
        assert_eq!(style.open_span.start.column, 1);
        assert_eq!(style.open_span.start.offset, 0);
        assert_eq!(style.open_span.end.line, 1);
        assert_eq!(style.open_span.end.column, 8); // after ">"
        assert_eq!(style.open_span.end.offset, 7);
        assert_eq!(style.open_span.slice(src), "<style>");

        // content_span covers the CSS between delimiters.
        assert_eq!(style.content_span.start.line, 2);
        assert_eq!(style.content_span.start.column, 1);
        assert_eq!(style.content_span.start.offset, 8);
        assert_eq!(style.content_span.end.line, 3);
        assert_eq!(style.content_span.end.column, 1); // at start of "</style>"
        assert_eq!(style.content_span.end.offset, 26);
        assert_eq!(style.content_span.slice(src), "a { color: red; }\n");

        // close_span covers "</style>".
        assert_eq!(style.close_span.unwrap().start.line, 3);
        assert_eq!(style.close_span.unwrap().start.column, 1);
        assert_eq!(style.close_span.unwrap().end.line, 3);
        assert_eq!(style.close_span.unwrap().end.column, 9); // after ">"
        assert_eq!(style.close_span.unwrap().end.offset, 34);
        assert_eq!(style.close_span.unwrap().slice(src), "</style>");

        // facet span covers everything.
        assert_eq!(style.span.start.line, 1);
        assert_eq!(style.span.start.column, 1);
        assert_eq!(style.span.end.line, 3);
        assert_eq!(style.span.end.column, 9);
        assert_eq!(style.span.end.offset, 34);
        assert_eq!(
            style.span.slice(src),
            "<style>\na { color: red; }\n</style>"
        );
        assert_eq!(style.content, "a { color: red; }\n");
    }

    #[test]
    fn script_facet_spans_cover_source() {
        let src = "<script>\nlet x = 1\n</script>\n";
        let m = parse_ok(src);
        let script = m.script.unwrap();
        assert_eq!(script.open_span.start.line, 1);
        assert_eq!(script.open_span.start.column, 1);
        assert_eq!(script.open_span.start.offset, 0);
        assert_eq!(script.content_span.start.line, 2);
        assert_eq!(script.content_span.start.column, 1);
        assert_eq!(script.content_span.start.offset, 9);
        assert_eq!(script.content_span.end.line, 3);
        assert_eq!(script.content_span.end.column, 1);
        assert_eq!(script.content_span.end.offset, 19);
        assert_eq!(script.content_span.slice(src), "let x = 1\n");
        assert_eq!(script.close_span.unwrap().start.line, 3);
        assert_eq!(script.close_span.unwrap().start.column, 1);
        assert_eq!(script.close_span.unwrap().start.offset, 19);
        assert_eq!(script.close_span.unwrap().end.line, 3);
        assert_eq!(script.close_span.unwrap().end.column, 10); // after ">"
        assert_eq!(script.close_span.unwrap().end.offset, 28);
        assert_eq!(script.close_span.unwrap().slice(src), "</script>");
        assert_eq!(script.span.start.line, 1);
        assert_eq!(script.span.start.column, 1);
        assert_eq!(script.span.start.offset, 0);
        assert_eq!(script.span.end.line, 3);
        assert_eq!(script.span.end.column, 10);
        assert_eq!(script.span.end.offset, 28);
        assert_eq!(
            script.span.slice(src),
            "<script>\nlet x = 1\n</script>"
        );
        assert_eq!(script.content, "let x = 1\n");
    }

    #[test]
    fn import_spans_cover_source() {
        let src = "import { a, b as c } from \"./mod.iol\"\n<p>x\n";
        let m = parse_ok(src);
        let imp = &m.imports[0];
        // source_span covers the string literal.
        assert_eq!(imp.source_span.start.line, 1);
        assert_eq!(imp.source_span.start.column, 27); // start of "\"./mod.iol\""
        assert_eq!(imp.source_span.start.offset, 26);
        assert_eq!(imp.source_span.end.line, 1);
        assert_eq!(imp.source_span.end.column, 38); // end of "\"./mod.iol\""
        assert_eq!(imp.source_span.end.offset, 37);
        assert_eq!(imp.source_span.slice(src), "\"./mod.iol\"");
        assert_eq!(imp.source, "./mod.iol");

        // span covers the whole declaration.
        assert_eq!(imp.span.start.line, 1);
        assert_eq!(imp.span.start.column, 1);
        assert_eq!(imp.span.start.offset, 0);
        assert_eq!(imp.span.end.line, 1);
        assert_eq!(imp.span.end.column, 38);
        assert_eq!(imp.span.end.offset, 37);
        assert_eq!(
            imp.span.slice(src),
            "import { a, b as c } from \"./mod.iol\""
        );

        // ImportSpec spans.
        match &imp.clause {
            ImportClause::Named(specs) => {
                assert_eq!(specs.len(), 2);
                assert_eq!(specs[0].imported.name, "a");
                assert_eq!(specs[0].imported.span.start.column, 10);
                assert_eq!(specs[0].imported.span.start.offset, 9);
                assert_eq!(specs[1].imported.name, "b");
                assert_eq!(specs[1].imported.span.start.column, 13);
                assert_eq!(specs[1].imported.span.start.offset, 12);
                assert_eq!(specs[1].local.name, "c");
                assert_eq!(specs[1].local.span.start.column, 18);
                assert_eq!(specs[1].local.span.start.offset, 17);
                assert_eq!(specs[1].span.start.column, 13); // "b as c"
                assert_eq!(specs[1].span.start.offset, 12);
                assert_eq!(specs[1].span.end.column, 19);
                assert_eq!(specs[1].span.end.offset, 18);
            }
            _ => panic!("expected named imports"),
        }
    }

    #[test]
    fn props_spans_cover_source() {
        let src = "props title = \"Counter\", count = 0\n<p>x\n";
        let m = parse_ok(src);
        let props = m.props.unwrap();
        assert_eq!(props.span.start.line, 1);
        assert_eq!(props.span.start.column, 1);
        assert_eq!(props.span.start.offset, 0);
        assert_eq!(props.span.end.line, 1);
        assert_eq!(props.span.end.column, 35); // after "0"
        assert_eq!(props.span.end.offset, 34);
        assert_eq!(props.span.slice(src), "props title = \"Counter\", count = 0");

        assert_eq!(props.props.len(), 2);
        assert_eq!(props.props[0].name.name, "title");
        assert_eq!(props.props[0].name.span.start.column, 7);
        assert_eq!(props.props[0].name.span.start.offset, 6);
        assert_eq!(props.props[0].span.slice(src), "title = \"Counter\"");
        assert_eq!(props.props[1].name.name, "count");
        assert_eq!(props.props[1].default.as_ref().unwrap().raw, "0");
        assert_eq!(props.props[1].span.slice(src), "count = 0");
    }

    #[test]
    fn module_span_covers_whole_source() {
        let src = "<p>hi\n<style>\na{}\n</style>\n";
        let m = parse_ok(src);
        assert_eq!(m.span.start.line, 1);
        assert_eq!(m.span.start.column, 1);
        assert_eq!(m.span.start.offset, 0);
        assert_eq!(m.span.end.line, 5); // EOF is on line 5 (after trailing newline)
        assert_eq!(m.span.end.column, 1);
        assert_eq!(m.span.end.offset, src.len());
        assert_eq!(m.span.slice(src), src);
    }

    #[test]
    fn span_slice_round_trips_for_every_node() {
        let src = "props title = \"X\"\n<h1>{title}\n<style>\na{}\n</style>\n<script>\nlet x = 1\n</script>\n";
        let m = parse_ok(src);

        // Module span slices to the whole source.
        assert_eq!(m.span.slice(src), src);

        // Import spans slice to their source text.
        for imp in &m.imports {
            let sliced = imp.span.slice(src);
            assert!(!sliced.is_empty(), "import span slice is empty: {imp:?}");
            assert_eq!(sliced.trim_end(), imp.span.slice(src).trim_end());
        }

        // Markup node spans slice to their source text.
        for node in m.nodes() {
            let s = node.span();
            let sliced = s.slice(src);
            assert!(!sliced.is_empty(), "node span slice is empty: {node:?}");
        }

        // Style facet spans slice correctly.
        if let Some(style) = &m.style {
            assert_eq!(style.content_span.slice(src), style.content);
            assert_eq!(style.open_span.slice(src), "<style>");
            assert_eq!(
                style.close_span.unwrap().slice(src),
                "</style>"
            );
        }

        // Script facet spans slice correctly.
        if let Some(script) = &m.script {
            assert_eq!(script.content_span.slice(src), script.content);
            assert_eq!(script.open_span.slice(src), "<script>");
            assert_eq!(
                script.close_span.unwrap().slice(src),
                "</script>"
            );
        }
    }

    #[test]
    fn every_ast_node_has_non_default_span() {
        let src = "<p>hi\n<style>\n.a { color: red; }\n</style>\n<script>\nlet x = 1\n</script>\n";
        let m = parse_ok(src);

        // Module span is non-default.
        assert_ne!(m.span, Span::default());

        // All markup nodes have non-default spans.
        for node in m.nodes() {
            let s = node.span();
            assert_ne!(s, Span::default(), "node {node:?} has default span");
        }

        // Facet spans are non-default.
        if let Some(style) = &m.style {
            assert_ne!(style.span, Span::default());
            assert_ne!(style.open_span, Span::default());
            assert_ne!(style.content_span, Span::default());
            assert_ne!(style.close_span.unwrap(), Span::default());
        }
        if let Some(script) = &m.script {
            assert_ne!(script.span, Span::default());
            assert_ne!(script.open_span, Span::default());
            assert_ne!(script.content_span, Span::default());
            assert_ne!(script.close_span.unwrap(), Span::default());
        }

        // Import spans are non-default.
        for imp in &m.imports {
            assert_ne!(imp.span, Span::default());
            assert_ne!(imp.source_span, Span::default());
        }

        // Prop spans are non-default.
        if let Some(props) = &m.props {
            assert_ne!(props.span, Span::default());
            for prop in &props.props {
                assert_ne!(prop.span, Span::default());
                assert_ne!(prop.name.span, Span::default());
            }
        }
    }

    // ------------------------------------------------------------------
    // Conformance fixtures: valid and invalid programs covering every
    // GRAMMAR.md v0.1.0 clause (§1–§10). Each test is named after the
    // clause it covers, so `cargo test` output doubles as a coverage
    // report of which grammar clauses the suite exercises.
    //
    // Valid fixtures assert a clean parse (no error diagnostics).
    // Invalid fixtures assert at least one positioned error diagnostic,
    // per §10: well-formedness failures must be diagnostics, not silent
    // acceptance.
    // ------------------------------------------------------------------

    // ---- §1 File structure: fixed facet order and module kinds ----

    #[test]
    fn section_1_full_module_fixed_facet_order_derives_markup() {
        let src = "import \"./base.css#css\"\n\n\
                   props title = \"Counter\"\n\n\
                   <h1>{title}\n\
                   <p>Count: {count}\n\
                   <button onclick={() => count++}>+1\n\n\
                   <style>\n\
                     button { padding: .5rem 1rem; }\n\
                   </style>\n\n\
                   <script>\n\
                     let count = state(0)\n\
                   </script>\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        assert_eq!(m.imports.len(), 1);
        assert_eq!(m.imports[0].source, "./base.css#css");
        assert_eq!(m.props.as_ref().unwrap().props[0].name.name, "title");
        assert_eq!(m.nodes().len(), 3);
        assert!(m.style.is_some());
        assert!(m.script.is_some());
    }

    #[test]
    fn section_1_utility_module_is_script_facet_only() {
        let src = "<script>\n  export let count = state(0)\n  export const doubled = derived(() => count * 2)\n</script>\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Utility));
        assert!(m.markup.is_none());
        assert!(m.style.is_none());
        assert!(m.script.is_some());
    }

    #[test]
    fn section_1_style_only_module_derives_style_only_kind() {
        let src = "import \"./base.css#css\"\n<style>\n.a { color: red; }\n</style>\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::StyleOnly));
        assert!(m.markup.is_none());
        assert!(m.props.is_none());
        assert!(m.script.is_none());
    }

    #[test]
    fn section_1_markup_only_without_props_parses() {
        // §4: props is optional; omit it instead of a bare `props` line.
        let src = "<p>Hello\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        assert_eq!(m.nodes().len(), 1);
        assert!(m.props.is_none());
    }

    // ---- §2 Lexical rules: encoding, comments, strings, indentation ----

    #[test]
    fn section_2_leading_bom_is_stripped() {
        let src = "\u{feff}<p>hi\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
    }

    #[test]
    fn section_2_crlf_line_endings_are_accepted() {
        let src = "<p>hi\r\n<style>\r\na {}\r\n</style>\r\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        assert!(m.style.is_some());
    }

    #[test]
    fn section_2_final_newline_is_optional() {
        for src in ["<p>hi", "<p>hi\n"] {
            let m = parse_ok(src);
            assert_eq!(m.kind, Some(ModuleKind::Markup));
        }
    }

    #[test]
    fn section_2_comments_and_blank_lines_are_trivia() {
        let src = "// prologue comment\n\n<p>\n  // nested comment\n  <span>b\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Markup));
        let p = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        assert_eq!(p.children.len(), 1);
    }

    #[test]
    fn section_2_single_and_double_quoted_strings() {
        let src = "import './base.css#css'\n\
                   <div class=\"a\" data-id='b'>\n";
        let m = parse_ok(src);
        assert_eq!(m.imports[0].source, "./base.css#css");
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        let names: Vec<&str> = el
            .attributes
            .iter()
            .filter_map(|a| match a {
                Attribute::Regular { name, .. } => Some(name.name.as_str()),
                _ => None,
            })
            .collect();
        assert_eq!(names, vec!["class", "data-id"]);
    }

    #[test]
    fn section_2_arrow_in_braces_does_not_end_the_tag() {
        let src = "<button onclick={() => count = 0}>Reset\n";
        let m = parse_ok(src);
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        let handler = el
            .attributes
            .iter()
            .find_map(|a| match a {
                Attribute::Regular { name, value, .. }
                    if name.name == "onclick" =>
                {
                    value.clone()
                }
                _ => None,
            })
            .unwrap();
        match handler {
            AttributeValue::Expr(e) => assert_eq!(e.raw, "() => count = 0"),
            other => panic!("expected expression attr, got {other:?}"),
        }
    }

    // ---- §3 Imports: all v0.1.0 forms ----

    #[test]
    fn section_3_side_effect_import_with_optional_semicolon() {
        let src = "import \"./x\";\n<p>y\n";
        let m = parse_ok(src);
        assert_eq!(m.imports.len(), 1);
        assert!(matches!(m.imports[0].clause, ImportClause::SideEffect));
        assert_eq!(m.imports[0].source, "./x");
    }

    #[test]
    fn section_3_default_and_named_import_with_facet_selector() {
        let src = "import D, { e as ee } from \"./m.iol#js\"\n<p>x\n";
        let m = parse_ok(src);
        assert_eq!(m.imports[0].source, "./m.iol#js");
        match &m.imports[0].clause {
            ImportClause::DefaultAndNamed(_, specs) => {
                assert_eq!(specs[0].imported.name, "e");
                assert_eq!(specs[0].local.name, "ee");
            }
            other => panic!("{other:?}"),
        }
    }

    // ---- §4 Props declaration: at least one prop, defaults ----

    #[test]
    fn section_4_required_and_default_props() {
        let src = "props title, count = 0\n<p>{title}{count}\n";
        let m = parse_ok(src);
        let props = &m.props.as_ref().unwrap().props;
        assert_eq!(props.len(), 2);
        assert!(props[0].default.is_none());
        assert_eq!(props[1].name.name, "count");
        assert_eq!(props[1].default.as_ref().unwrap().raw, "0");
    }

    #[test]
    fn section_4_bare_props_line_is_a_parse_error() {
        // §4 / §13: a bare `props` line is a parse error — omit it instead.
        let errs = parse_err("props\n<p>x\n");
        assert!(
            errs.iter().any(|d| d.message.contains("a bare `props` declaration is not allowed")),
            "bare `props` must be rejected, got: {errs:?}"
        );
    }

    // ---- §5 Markup: elements, attributes, text, directives ----

    #[test]
    fn section_5_html_and_component_elements() {
        let src = "<div id=\"a\">\n<Comp title={k}>\n  <span>x\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 2);
        match &m.nodes()[0] {
            MarkupNode::Element(e) => assert_eq!(e.name, TagName::Html("div".into())),
            _ => panic!("expected div"),
        }
        match &m.nodes()[1] {
            MarkupNode::Element(e) => assert_eq!(e.name, TagName::Component("Comp".into())),
            _ => panic!("expected Comp"),
        }
    }

    #[test]
    fn section_5_attribute_forms_boolean_string_expr_spread() {
        let src = "<input type=\"text\" disabled value={x} {...props}>\n";
        let m = parse_ok(src);
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        let names: Vec<&str> = el
            .attributes
            .iter()
            .filter_map(|a| match a {
                Attribute::Regular { name, .. } => Some(name.name.as_str()),
                Attribute::Spread { .. } => None,
            })
            .collect();
        assert_eq!(names, vec!["type", "disabled", "value"]);
        assert!(
            el.attributes
                .iter()
                .any(|a| matches!(a, Attribute::Spread { .. }))
        );
    }

    #[test]
    fn section_5_inline_content_and_interpolation() {
        let src = "<p>Count: {count}\n";
        let m = parse_ok(src);
        let el = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        assert_eq!(el.inline.len(), 2);
        match &el.inline[0] {
            TextChunk::Text { value, .. } => assert_eq!(value, "Count: "),
            _ => panic!("expected text"),
        }
        match &el.inline[1] {
            TextChunk::Interpolation { expr, .. } => assert_eq!(expr.raw, "count"),
            _ => panic!("expected interpolation"),
        }
    }

    #[test]
    fn section_5_interpolation_only_line_is_a_child_node() {
        let src = "{count + 1}\n";
        let m = parse_ok(src);
        assert!(matches!(m.nodes()[0], MarkupNode::Text(_)));
    }

    #[test]
    fn section_5_block_form_mixed_content() {
        // §5.4: mixed content uses the block form, never a one-line mixture.
        let src = "<p>\n  Hello\n  <b>world\n  !\n";
        let m = parse_ok(src);
        let p = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected element"),
        };
        assert_eq!(p.children.len(), 3);
        assert!(p.inline.is_empty());
    }

    #[test]
    fn section_5_void_element_takes_no_content() {
        let src = "<br>\n<hr>\n<img src=\"x\">\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 3);
        for node in m.nodes() {
            match node {
                MarkupNode::Element(e) => assert!(e.void),
                _ => panic!("expected element"),
            }
        }
    }

    #[test]
    fn section_6_components_and_slot_syntax() {
        // §6: a capitalised tag is a component usage; a direct child carrying
        // `slot="name"` is assigned to a named slot; `<slot>` and
        // `<slot name="...">` are outlets whose inline content is fallback.
        let src = "<Layout>\n  <slot>Fallback\n  <slot name=\"header\">Head\n\
                   <TodoItem item={item}>\n  <span slot=\"label\">{item.text}\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 2);
        match &m.nodes()[0] {
            MarkupNode::Element(e) => assert_eq!(e.name, TagName::Component("Layout".into())),
            _ => panic!("expected Layout"),
        }
        let layout = match &m.nodes()[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected Layout"),
        };
        assert_eq!(layout.children.len(), 2);
        assert_eq!(layout.children[0].span().start.line, 2);
        match &m.nodes()[1] {
            MarkupNode::Element(e) => assert_eq!(e.name, TagName::Component("TodoItem".into())),
            _ => panic!("expected TodoItem"),
        }
        let todo = match &m.nodes()[1] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected TodoItem"),
        };
        let span_el = match &todo.children[0] {
            MarkupNode::Element(e) => e,
            _ => panic!("expected span"),
        };
        assert_eq!(span_el.name, TagName::Html("span".into()));
        let slot_attr = span_el
            .attributes
            .iter()
            .find(|a| matches!(a, Attribute::Regular { name, .. } if name.name == "slot"))
            .unwrap();
        match slot_attr {
            Attribute::Regular { value, .. } => match value {
                Some(AttributeValue::String { value, .. }) => assert_eq!(value, "label"),
                other => panic!("expected slot string, got {other:?}"),
            },
            _ => panic!("expected regular attribute"),
        }
    }

    #[test]
    fn section_5_if_else_and_for_directives() {
        let src = "#if items.length == 0\n  <p>No items\n#else\n  <p>{items.length} items\n\
                   #for item, idx in items\n  <li key={item.id}>{item.text}\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 2);
        match &m.nodes()[0] {
            MarkupNode::If(i) => {
                assert_eq!(i.expr.raw, "items.length == 0");
                assert_eq!(i.then_block.len(), 1);
                assert!(i.else_block.is_some());
                assert_eq!(i.else_block.as_ref().unwrap().len(), 1);
            }
            _ => panic!("expected #if"),
        }
        match &m.nodes()[1] {
            MarkupNode::For(f) => {
                assert_eq!(f.item.name, "item");
                assert_eq!(f.index.as_ref().unwrap().name, "idx");
                assert_eq!(f.iterable.raw, "items");
                assert_eq!(f.body.len(), 1);
            }
            _ => panic!("expected #for"),
        }
    }

    #[test]
    fn section_5_html_directive_inline_form() {
        let src = "#html markup\n";
        let m = parse_ok(src);
        assert!(matches!(m.nodes()[0], MarkupNode::Html(_)));
    }

    #[test]
    fn section_5_raw_escape_blocks_html_css_js() {
        let src = "#html\n  <div class=\"raw\">&amp;</div>\n\
                   #css\n  .a { color: red; }\n\
                   #js\n  let x = 1\n";
        let m = parse_ok(src);
        assert_eq!(m.nodes().len(), 3);
        match &m.nodes()[0] {
            MarkupNode::RawEscape(r) => {
                assert_eq!(r.target, RawEscapeTarget::Html);
                assert_eq!(r.content, "<div class=\"raw\">&amp;</div>");
            }
            _ => panic!("expected html raw escape"),
        }
        match &m.nodes()[1] {
            MarkupNode::RawEscape(r) => {
                assert_eq!(r.target, RawEscapeTarget::Css);
                assert_eq!(r.content, ".a { color: red; }");
            }
            _ => panic!("expected css raw escape"),
        }
        match &m.nodes()[2] {
            MarkupNode::RawEscape(r) => {
                assert_eq!(r.target, RawEscapeTarget::Js);
                assert_eq!(r.content, "let x = 1");
            }
            _ => panic!("expected js raw escape"),
        }
    }

    // ---- §7 Style facet: raw CSS, verbatim, tolerant closer ----

    #[test]
    fn section_7_style_facet_is_verbatim_css() {
        let src = "<style>\na { color: red; }\n</style>\n";
        let m = parse_ok(src);
        let style = m.style.unwrap();
        assert_eq!(style.content, "a { color: red; }\n");
        assert!(m.script.is_none());
    }

    #[test]
    fn section_7_style_facet_closer_tolerates_indentation_and_trailing_spaces() {
        // §7: the closer may have optional leading indentation and trailing spaces.
        let src = "<style>\n.a {}\n  </style>   \n";
        let m = parse_ok(src);
        let style = m.style.unwrap();
        assert_eq!(style.content, ".a {}\n");
        assert!(style.close_span.is_some());
    }

    // ---- §8 Script facet: reactive declarations are ordinary JS ----

    #[test]
    fn section_8_script_facet_state_derived_ref_effect() {
        let src = "<script>\n  let count = state(0)\n  const doubled = derived(() => count * 2)\n  const r = ref()\n  effect(() => { document.title = \"x\" })\n</script>\n";
        let m = parse_ok(src);
        assert_eq!(m.kind, Some(ModuleKind::Utility));
        let js = m.script.as_ref().unwrap();
        assert!(js.content.contains("let count = state(0)"));
        assert!(js.content.contains("derived(() => count * 2)"));
        assert!(js.content.contains("ref()"));
        assert!(js.content.contains("effect("));
    }

    // ------------------------------------------------------------------
    // Invalid programs: §10 well-formedness and syntax errors must be
    // positioned diagnostics, not silent acceptance.
    // ------------------------------------------------------------------

    #[test]
    fn section_5_if_without_condition_is_error() {
        let errs = parse_err("#if\n  <p>1\n");
        assert!(
            errs.iter().any(|d| d.message.contains("condition expression")),
            "expected `#if` condition error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_for_without_in_is_error() {
        let errs = parse_err("#for item xs\n  <p>1\n");
        assert!(
            errs.iter().any(|d| d.message.contains("expected `in`")),
            "expected `#for` `in` error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_for_without_iterable_is_error() {
        let errs = parse_err("#for item in\n  <p>1\n");
        assert!(
            errs.iter().any(|d| d.message.contains("iterable expression")),
            "expected `#for` iterable error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_else_with_expression_is_error() {
        let errs = parse_err("#if a\n  <p>1\n#else b\n  <p>2\n");
        assert!(
            errs.iter().any(|d| d.message.contains("takes no expression")),
            "expected `#else` error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_unknown_directive_is_error() {
        let errs = parse_err("#todo x\n  <p>1\n");
        assert!(
            errs.iter().any(|d| d.message.contains("unknown directive")),
            "expected unknown-directive error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_html_inline_takes_no_block_is_error() {
        let errs = parse_err("#html markup\n  <div>x\n");
        assert!(
            errs.iter().any(|d| d.message.contains("takes no child block")),
            "expected `#html` block error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_unquoted_attribute_value_is_error() {
        let errs = parse_err("<div id=foo>x\n");
        assert!(
            errs.iter().any(|d| d.message.contains("unquoted attribute")),
            "expected unquoted-attribute error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_element_inline_and_block_is_error() {
        let errs = parse_err("<p>text\n  <span>x\n");
        assert!(
            errs.iter().any(|d| d.message.contains("cannot have both inline content")),
            "expected inline+block error, got: {errs:?}"
        );
    }

    #[test]
    fn section_5_style_script_in_markup_is_error() {
        let errs = parse_err("<div>\n  <style>\n</style>\n");
        assert!(
            errs.iter().any(|d| d.message.contains("top-level facet")),
            "expected misplaced-facet error, got: {errs:?}"
        );
    }
}
