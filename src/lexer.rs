//! Lexer for the structural/code parts of `.iol` source (GRAMMAR.md §2).
//!
//! The lexer turns a slice of source into [`Token`]s, each carrying an
//! absolute [`Span`] (line/column are 1-based). It understands:
//!
//! - ECMAScript-style identifiers and contextual words (`props`, `import`,
//!   `from`, `as`, `in`, …),
//! - single/double quoted strings with escape decoding,
//! - numeric literals,
//! - the operators/punctuation used by imports, props, directives and
//!   expressions,
//! - `//` and `/* … */` comments (skipped as trivia).
//!
//! Markup tag/attribute *names* follow the ASCII rules in §5.2/§5.3 which
//! allow `-`, `.` and `:` inside a name; the parser reads those with
//! [`is_tag_name_start`]/[`is_attr_name_start`]. Brace-balanced expression
//! extraction lives in [`crate::expr`].

use crate::diagnostic::{Code, Diagnostics};
use crate::span::{Position, Span};
use crate::token::{Token, TokenKind};

/// Lex a whole source string starting at [`Position::start`].
pub fn tokenize(source: &str) -> (Vec<Token<'_>>, Diagnostics) {
    let mut lexer = Lexer::new(source);
    let mut tokens = Vec::new();
    loop {
        let token = lexer.next_token();
        let is_eof = token.kind == TokenKind::Eof;
        tokens.push(token);
        if is_eof {
            break;
        }
    }
    (tokens, lexer.diagnostics)
}

/// A stateful cursor producing tokens from a source slice.
///
/// The slice may be a single line or a multi-line region (a props
/// declaration); `base` is the absolute position of its first byte so every
/// token span maps back to the whole file.
pub struct Lexer<'a> {
    src: &'a str,
    idx: usize,
    pos: Position,
    /// Lexer diagnostics (unterminated strings, illegal characters).
    pub diagnostics: Diagnostics,
}

impl<'a> Lexer<'a> {
    /// Lex `src` with positions starting at 1:1.
    pub fn new(src: &'a str) -> Self {
        Lexer::at(src, Position::start())
    }

    /// Lex `src` whose first byte sits at `base` in the whole file.
    pub fn at(src: &'a str, base: Position) -> Self {
        Lexer {
            src,
            idx: 0,
            pos: base,
            diagnostics: Diagnostics::new(),
        }
    }

    /// Current absolute position.
    pub fn position(&self) -> Position {
        self.pos
    }

    fn peek(&self) -> Option<char> {
        self.src[self.idx..].chars().next()
    }

    fn peek2(&self) -> Option<char> {
        let mut it = self.src[self.idx..].chars();
        it.next()?;
        it.next()
    }

    fn bump(&mut self) -> Option<char> {
        let c = self.peek()?;
        self.idx += c.len_utf8();
        if c == '\n' {
            self.pos.line += 1;
            self.pos.column = 1;
        } else if c == '\r' {
            // CRLF is one line ending; swallow the following LF in bump_lf.
            self.pos.line += 1;
            self.pos.column = 1;
        } else {
            self.pos.column += 1;
        }
        self.pos.offset += c.len_utf8();
        Some(c)
    }

    /// Bump, treating CRLF as a single newline.
    fn bump_char(&mut self) -> Option<char> {
        let c = self.bump()?;
        if c == '\r' && self.peek() == Some('\n') {
            // Consume LF without counting another line.
            let lf = self.peek().unwrap();
            self.idx += lf.len_utf8();
            self.pos.offset += lf.len_utf8();
        }
        Some(c)
    }

    fn span_from(&self, start: Position) -> Span {
        Span::new(start, self.pos)
    }

    fn skip_whitespace_and_comments(&mut self) {
        loop {
            match self.peek() {
                Some(' ') | Some('\t') | Some('\n') | Some('\r') => {
                    self.bump_char();
                }
                Some('/') if self.peek2() == Some('/') => {
                    while let Some(c) = self.peek() {
                        if c == '\n' {
                            break;
                        }
                        self.bump_char();
                    }
                }
                Some('/') if self.peek2() == Some('*') => {
                    let start = self.pos;
                    self.bump_char();
                    self.bump_char();
                    let mut closed = false;
                    while let Some(c) = self.peek() {
                        if c == '*' && self.peek2() == Some('/') {
                            self.bump_char();
                            self.bump_char();
                            closed = true;
                            break;
                        }
                        self.bump_char();
                    }
                    if !closed {
                        self.diagnostics.error_with_code(
                            self.span_from(start),
                            Code::LexerUnterminatedBlockComment,
                            "unterminated block comment",
                        );
                    }
                }
                _ => break,
            }
        }
    }

    /// Read the next token. At end of input returns an [`TokenKind::Eof`]
    /// token with a zero-width span.
    pub fn next_token(&mut self) -> Token<'a> {
        self.skip_whitespace_and_comments();
        let start = self.pos;
        let start_idx = self.idx;

        let Some(c) = self.peek() else {
            return Token::new(TokenKind::Eof, "", Span::point(self.pos));
        };

        // Strings.
        if c == '"' || c == '\'' {
            return self.scan_string(c, start, start_idx);
        }
        // Template literals are one atom (their internals are only needed for
        // brace matching, handled by crate::expr).
        if c == '`' {
            return self.scan_template(start, start_idx);
        }
        // Numbers.
        if c.is_ascii_digit() || (c == '.' && self.peek2().is_some_and(|d| d.is_ascii_digit())) {
            return self.scan_number(start, start_idx);
        }
        // Identifiers / contextual words.
        if is_ident_start(c) {
            return self.scan_ident(start, start_idx);
        }

        // Operators and punctuation (longest match first).
        let three = self.src.get(self.idx..self.idx + 3);
        if let Some(op) = three {
            let kind = match op {
                "..." => Some(TokenKind::DotDotDot),
                "===" => Some(TokenKind::EqEqEq),
                "!==" => Some(TokenKind::BangEqEq),
                "**=" => None, // not in v0.1.0 examples; fall through
                _ => None,
            };
            if let Some(kind) = kind {
                for _ in 0..3 {
                    self.bump_char();
                }
                return Token::new(kind, &self.src[start_idx..self.idx], self.span_from(start));
            }
        }
        let two = self.src.get(self.idx..self.idx + 2);
        if let Some(op) = two {
            let kind = match op {
                "==" => Some(TokenKind::EqEq),
                "!=" => Some(TokenKind::BangEq),
                "=>" => Some(TokenKind::FatArrow),
                "++" => Some(TokenKind::PlusPlus),
                "--" => Some(TokenKind::MinusMinus),
                "**" => Some(TokenKind::StarStar),
                "&&" => Some(TokenKind::AmpAmp),
                "||" => Some(TokenKind::PipePipe),
                "<=" => Some(TokenKind::LtEq),
                ">=" => Some(TokenKind::GtEq),
                "<<" => Some(TokenKind::LtLt),
                ">>" => Some(TokenKind::GtGt),
                _ => None,
            };
            if let Some(kind) = kind {
                self.bump_char();
                self.bump_char();
                return Token::new(kind, &self.src[start_idx..self.idx], self.span_from(start));
            }
        }

        let simple = match c {
            '<' => TokenKind::Lt,
            '>' => TokenKind::Gt,
            '/' => TokenKind::Slash,
            '=' => TokenKind::Eq,
            '.' => TokenKind::Dot,
            ',' => TokenKind::Comma,
            ';' => TokenKind::Semicolon,
            ':' => TokenKind::Colon,
            '?' => TokenKind::Question,
            '(' => TokenKind::LParen,
            ')' => TokenKind::RParen,
            '[' => TokenKind::LBracket,
            ']' => TokenKind::RBracket,
            '{' => TokenKind::LBrace,
            '}' => TokenKind::RBrace,
            '+' => TokenKind::Plus,
            '-' => TokenKind::Minus,
            '*' => TokenKind::Star,
            '%' => TokenKind::Percent,
            '&' => TokenKind::Amp,
            '|' => TokenKind::Pipe,
            '^' => TokenKind::Caret,
            '~' => TokenKind::Tilde,
            '!' => TokenKind::Bang,
            '#' => TokenKind::Hash,
            '@' => TokenKind::At,
            _ => {
                self.bump_char();
                let span = self.span_from(start);
                self.diagnostics.error_with_code(
                    span,
                    Code::LexerUnexpectedCharacter,
                    format!("unexpected character {c:?} in iolite source"),
                );
                return Token::new(TokenKind::Error, &self.src[start_idx..self.idx], span);
            }
        };
        self.bump_char();
        Token::new(
            simple,
            &self.src[start_idx..self.idx],
            self.span_from(start),
        )
    }

    fn scan_ident(&mut self, start: Position, start_idx: usize) -> Token<'a> {
        while let Some(c) = self.peek() {
            if is_ident_continue(c) {
                self.bump_char();
            } else {
                break;
            }
        }
        Token::new(
            TokenKind::Ident,
            &self.src[start_idx..self.idx],
            self.span_from(start),
        )
    }

    fn scan_number(&mut self, start: Position, start_idx: usize) -> Token<'a> {
        // Decimal digits, optional fraction, optional exponent. The leading
        // `.5` form is accepted (used in CSS-ish contexts too, though CSS is
        // raw in facets).
        while self.peek().is_some_and(|c| c.is_ascii_digit()) {
            self.bump_char();
        }
        if self.peek() == Some('.') && self.peek2().is_some_and(|c| c.is_ascii_digit()) {
            self.bump_char();
            while self.peek().is_some_and(|c| c.is_ascii_digit()) {
                self.bump_char();
            }
        }
        if matches!(self.peek(), Some('e') | Some('E')) {
            let save_idx = self.idx;
            let save_pos = self.pos;
            self.bump_char();
            if matches!(self.peek(), Some('+') | Some('-')) {
                self.bump_char();
            }
            if self.peek().is_some_and(|c| c.is_ascii_digit()) {
                while self.peek().is_some_and(|c| c.is_ascii_digit()) {
                    self.bump_char();
                }
            } else {
                // Not an exponent; rewind to the `e`.
                self.idx = save_idx;
                self.pos = save_pos;
            }
        }
        Token::new(
            TokenKind::Number,
            &self.src[start_idx..self.idx],
            self.span_from(start),
        )
    }

    fn scan_string(&mut self, quote: char, start: Position, start_idx: usize) -> Token<'a> {
        self.bump_char(); // opening quote
        let mut closed = false;
        while let Some(c) = self.peek() {
            if c == quote {
                self.bump_char();
                closed = true;
                break;
            }
            if c == '\n' || c == '\r' {
                break; // raw newline forbidden in these strings (§2)
            }
            if c == '\\' {
                self.bump_char();
                if self.peek().is_some() {
                    self.bump_char();
                }
            } else {
                self.bump_char();
            }
        }
        let span = self.span_from(start);
        if !closed {
            self.diagnostics.error_with_code(
                span,
                Code::LexerUnterminatedString,
                format!("unterminated string literal: missing closing {quote}"),
            );
            return Token::new(TokenKind::Error, &self.src[start_idx..self.idx], span);
        }
        Token::new(TokenKind::String, &self.src[start_idx..self.idx], span)
    }

    fn scan_template(&mut self, start: Position, start_idx: usize) -> Token<'a> {
        // Templates may contain nested `${...}`; reuse the balanced scanner to
        // find the true closing backtick.
        let close_idx = match crate::expr::match_template(self.src, self.idx) {
            Ok(idx) => idx,
            Err(_) => {
                while self.bump_char().is_some() {}
                let span = self.span_from(start);
                self.diagnostics.error_with_code(
                    span,
                    Code::LexerUnterminatedTemplate,
                    "unterminated template literal: missing closing backtick",
                );
                return Token::new(TokenKind::Error, &self.src[start_idx..self.idx], span);
            }
        };
        while self.idx <= close_idx {
            if self.bump_char().is_none() {
                break;
            }
        }
        let span = self.span_from(start);
        Token::new(TokenKind::Template, &self.src[start_idx..self.idx], span)
    }
}

/// ECMAScript `IdentifierStart` approximation (ASCII + Unicode letters).
pub fn is_ident_start(c: char) -> bool {
    c == '_' || c == '$' || c.is_alphabetic()
}

/// ECMAScript `IdentifierPart` approximation.
pub fn is_ident_continue(c: char) -> bool {
    c == '_' || c == '$' || c.is_alphanumeric()
}

/// First character of an HTML/SVG/MathML/custom tag name (§5.2).
pub fn is_html_name_start(c: char) -> bool {
    c.is_ascii_lowercase()
}

/// Continuation characters of an HTML tag name: `[A-Za-z0-9_.:-]`.
pub fn is_html_name_part(c: char) -> bool {
    c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | ':' | '-')
}

/// First character of a component name (capitalised JS identifier, §5.2).
pub fn is_component_name_start(c: char) -> bool {
    c.is_ascii_uppercase()
}

/// Continuation characters of a component name: `[A-Za-z0-9_$]`.
pub fn is_component_name_part(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_' || c == '$'
}

/// First character of an attribute name (§5.3).
pub fn is_attr_name_start(c: char) -> bool {
    c.is_ascii_alphabetic() || c == '_'
}

/// Continuation characters of an attribute name: `[A-Za-z0-9_.:-]`.
pub fn is_attr_name_part(c: char) -> bool {
    c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | ':' | '-')
}

/// Decode the contents of a quoted string token (including the quotes).
///
/// Implements the common ECMAScript escape rules required by GRAMMAR.md §2.
/// Returns `None` if the input is not a properly quoted string.
pub fn decode_string(raw: &str) -> Option<String> {
    let quote = raw.chars().next()?;
    if !matches!(quote, '"' | '\'') {
        return None;
    }
    let bytes = raw.as_bytes();
    if bytes.last()? != &(quote as u8) || raw.len() < 2 {
        return None;
    }
    let inner = &raw[quote.len_utf8()..raw.len() - quote.len_utf8()];
    let mut out = String::with_capacity(inner.len());
    let mut chars = inner.chars();
    while let Some(c) = chars.next() {
        if c != '\\' {
            out.push(c);
            continue;
        }
        match chars.next() {
            Some('n') => out.push('\n'),
            Some('r') => out.push('\r'),
            Some('t') => out.push('\t'),
            Some('b') => out.push('\u{0008}'),
            Some('f') => out.push('\u{000C}'),
            Some('v') => out.push('\u{000B}'),
            Some('0') => out.push('\0'),
            Some('\\') => out.push('\\'),
            Some('\'') => out.push('\''),
            Some('"') => out.push('"'),
            Some('`') => out.push('`'),
            Some('/') => out.push('/'),
            Some('x') => {
                let hex: String = chars.by_ref().take(2).collect();
                if let Ok(v) = u32::from_str_radix(&hex, 16) {
                    if let Some(ch) = char::from_u32(v) {
                        out.push(ch);
                    }
                }
            }
            Some('u') => {
                // After `\u`, either `{...}` code point or four hex digits.
                let mut hex = String::new();
                match chars.next() {
                    Some('{') => {
                        for h in chars.by_ref() {
                            if h == '}' {
                                break;
                            }
                            hex.push(h);
                        }
                    }
                    Some(first) => {
                        hex.push(first);
                        for _ in 0..3 {
                            if let Some(h) = chars.next() {
                                hex.push(h);
                            }
                        }
                    }
                    None => {}
                }
                if let Ok(v) = u32::from_str_radix(&hex, 16) {
                    if let Some(ch) = char::from_u32(v) {
                        out.push(ch);
                    }
                }
            }
            Some(other) => out.push(other),
            None => {}
        }
    }
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn kinds(src: &str) -> Vec<TokenKind> {
        let (tokens, diags) = tokenize(src);
        assert!(!diags.has_errors(), "unexpected lexer errors: {diags:?}");
        tokens
            .into_iter()
            .filter(|t| t.kind != TokenKind::Eof)
            .map(|t| t.kind)
            .collect()
    }

    #[test]
    fn tokenizes_ident_string_number_and_operators_with_spans() {
        let (tokens, diags) = tokenize("props title = \"Counter\", n = 3");
        assert!(!diags.has_errors());
        let idents: Vec<&Token> = tokens
            .iter()
            .filter(|t| t.kind == TokenKind::Ident)
            .collect();
        assert_eq!(idents[0].text, "props");
        assert_eq!(idents[0].span.start.line, 1);
        assert_eq!(idents[0].span.start.column, 1);
        // `title` starts at column 7 ("props " = 6 chars).
        assert_eq!(idents[1].span.start.column, 7);
        let string = tokens.iter().find(|t| t.kind == TokenKind::String).unwrap();
        assert_eq!(string.span.start.column, 15);
        assert_eq!(decode_string(string.text).as_deref(), Some("Counter"));
        let number = tokens.iter().find(|t| t.kind == TokenKind::Number).unwrap();
        assert_eq!(number.text, "3");
    }

    #[test]
    fn tokenizes_arrow_and_increment_as_single_operators() {
        let ks = kinds("() => count++");
        assert!(ks.contains(&TokenKind::FatArrow));
        assert!(ks.contains(&TokenKind::PlusPlus));
    }

    #[test]
    fn tokenizes_tag_delimiters_and_facet_name() {
        let (tokens, _) = tokenize("<style>");
        let texts: Vec<&str> = tokens
            .iter()
            .filter(|t| t.kind != TokenKind::Eof)
            .map(|t| t.text)
            .collect();
        assert_eq!(texts, vec!["<", "style", ">"]);
        let (tokens, _) = tokenize("</script>");
        let texts: Vec<&str> = tokens
            .iter()
            .filter(|t| t.kind != TokenKind::Eof)
            .map(|t| t.text)
            .collect();
        assert_eq!(texts, vec!["<", "/", "script", ">"]);
    }

    #[test]
    fn tracks_lines_and_columns_across_newlines() {
        let (tokens, _) = tokenize("a\nbb");
        let b = tokens.iter().find(|t| t.text == "bb").unwrap();
        assert_eq!(b.span.start.line, 2);
        assert_eq!(b.span.start.column, 1);
    }

    #[test]
    fn unterminated_string_is_diagnostic_with_position() {
        let (tokens, diags) = tokenize("import \"./oops");
        assert!(diags.has_errors());
        let d = diags.iter().next().unwrap();
        assert_eq!(d.line(), 1);
        assert_eq!(d.column(), 8); // opening quote at column 8
        assert!(tokens.iter().any(|t| t.kind == TokenKind::Error));
    }

    #[test]
    fn skips_line_and_block_comments() {
        let ks = kinds("a // comment\n /* x */ b");
        assert_eq!(ks, vec![TokenKind::Ident, TokenKind::Ident]);
    }

    #[test]
    fn decodes_escapes() {
        assert_eq!(decode_string("\"a\\nb\"").as_deref(), Some("a\nb"));
        assert_eq!(decode_string("'\\''").as_deref(), Some("'"));
        assert_eq!(decode_string("\"\\u00e9\"").as_deref(), Some("é"));
    }

    #[test]
    fn number_forms() {
        assert_eq!(kinds("0.5"), vec![TokenKind::Number]);
        assert_eq!(kinds(".5e2"), vec![TokenKind::Number]);
    }
}
