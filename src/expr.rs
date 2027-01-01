//! Brace/string/comment-aware scanning helpers (GRAMMAR.md §2).
//!
//! Interpolations, attribute expressions and spreads may contain nested
//! `{}`, strings (including template literals with `${…}`), and comments.
//! A naive split on the first `}` or `>` would mis-read e.g.
//! `onclick={() => count++}`. These helpers implement the required stack
//! scanner. They work on byte offsets local to the `&str` passed in; the
//! parser maps those back to absolute [`crate::span::Span`]s.

/// A scanning failure (an unclosed bracket/string). Offsets are local to the
/// scanned string.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ScanError {
    pub message: String,
    pub offset: usize,
}

impl ScanError {
    fn new(message: impl Into<String>, offset: usize) -> Self {
        ScanError {
            message: message.into(),
            offset,
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum State {
    Code,
    String(char),
    Template,
    LineComment,
    BlockComment,
}

/// A cursor over a `&str` at a byte offset.
struct Cursor<'a> {
    src: &'a str,
    idx: usize,
}

impl<'a> Cursor<'a> {
    fn new(src: &'a str, idx: usize) -> Self {
        Cursor { src, idx }
    }

    fn peek(&self) -> Option<char> {
        self.src[self.idx..].chars().next()
    }

    fn peek2(&self) -> Option<char> {
        let mut chars = self.src[self.idx..].chars();
        chars.next()?;
        chars.next()
    }

    fn advance(&mut self) -> Option<char> {
        let c = self.peek()?;
        self.idx += c.len_utf8();
        Some(c)
    }

    fn advance_by(&mut self, bytes: usize) {
        self.idx = (self.idx + bytes).min(self.src.len());
    }
}

/// Stack-driven scanner shared by the public helpers.
struct Walker<'a> {
    cur: Cursor<'a>,
    state: State,
    /// Open brackets in code state. The bool marks a `{` opened by `${` in a
    /// template literal so its matching `}` returns us to template state.
    brackets: Vec<(char, bool)>,
}

impl<'a> Walker<'a> {
    fn new(src: &'a str, start: usize) -> Self {
        Walker {
            cur: Cursor::new(src, start),
            state: State::Code,
            brackets: Vec::new(),
        }
    }

    /// Advance one lexical unit, updating state and the bracket stack.
    fn step(&mut self) {
        let Some(c) = self.cur.peek() else { return };
        match self.state {
            State::Code => match c {
                '/' if self.cur.peek2() == Some('/') => {
                    self.cur.advance_by(2);
                    self.state = State::LineComment;
                }
                '/' if self.cur.peek2() == Some('*') => {
                    self.cur.advance_by(2);
                    self.state = State::BlockComment;
                }
                '"' | '\'' => {
                    self.state = State::String(c);
                    self.cur.advance();
                }
                '`' => {
                    self.state = State::Template;
                    self.cur.advance();
                }
                '{' => {
                    self.brackets.push(('{', false));
                    self.cur.advance();
                }
                '(' => {
                    self.brackets.push(('(', false));
                    self.cur.advance();
                }
                '[' => {
                    self.brackets.push(('[', false));
                    self.cur.advance();
                }
                '}' => {
                    if let Some((open, template_expr)) = self.brackets.pop() {
                        debug_assert_eq!(open, '{');
                        if template_expr {
                            self.state = State::Template;
                        }
                    }
                    self.cur.advance();
                }
                ')' => {
                    if self.brackets.last().map(|b| b.0) == Some('(') {
                        self.brackets.pop();
                    }
                    self.cur.advance();
                }
                ']' => {
                    if self.brackets.last().map(|b| b.0) == Some('[') {
                        self.brackets.pop();
                    }
                    self.cur.advance();
                }
                _ => {
                    self.cur.advance();
                }
            },
            State::String(quote) => {
                if c == '\\' {
                    self.cur.advance();
                    self.cur.advance(); // escaped char (or newline continuation)
                } else if c == quote {
                    self.state = State::Code;
                    self.cur.advance();
                } else {
                    self.cur.advance();
                }
            }
            State::Template => {
                if c == '\\' {
                    self.cur.advance();
                    self.cur.advance();
                } else if c == '`' {
                    self.state = State::Code;
                    self.cur.advance();
                } else if c == '$' && self.cur.peek2() == Some('{') {
                    self.cur.advance_by(2);
                    self.brackets.push(('{', true));
                    self.state = State::Code;
                } else {
                    self.cur.advance();
                }
            }
            State::LineComment => {
                if c == '\n' {
                    self.state = State::Code;
                }
                self.cur.advance();
            }
            State::BlockComment => {
                if c == '*' && self.cur.peek2() == Some('/') {
                    self.cur.advance_by(2);
                    self.state = State::Code;
                } else {
                    self.cur.advance();
                }
            }
        }
    }
}

/// Return the index of the bracket matching the opener at `start`.
///
/// `src[start]` must be one of `{`, `(`, `[`. The returned index points at
/// the closing bracket.
pub fn match_bracket(src: &str, start: usize) -> Result<usize, ScanError> {
    let opener = src[start..]
        .chars()
        .next()
        .ok_or_else(|| ScanError::new("unexpected end of input while matching bracket", start))?;
    if !matches!(opener, '{' | '(' | '[') {
        return Err(ScanError::new(
            format!("expected an opening bracket, found {opener:?}"),
            start,
        ));
    }
    let mut walker = Walker::new(src, start + opener.len_utf8());
    walker.brackets.push((opener, false));
    while walker.cur.idx < src.len() {
        let idx = walker.cur.idx;
        let c = walker.cur.peek().unwrap();
        // A closer that empties the stack is the match.
        if walker.state == State::Code && matches!(c, '}' | ')' | ']') && walker.brackets.len() == 1
        {
            let expected = match opener {
                '{' => '}',
                '(' => ')',
                '[' => ']',
                _ => unreachable!(),
            };
            if c == expected {
                return Ok(idx);
            }
        }
        walker.step();
        if walker.brackets.is_empty() {
            // Defensive: a mismatched closer emptied the stack.
            return Ok(walker.cur.idx.saturating_sub(c.len_utf8()));
        }
    }
    Err(ScanError::new(
        format!("unclosed {opener} bracket: no matching close found"),
        start,
    ))
}

/// Find the first tag-closing `>` at bracket depth 0 outside strings and
/// comments. `from` is the byte index to begin scanning (typically just after
/// the tag name).
pub fn find_tag_gt(src: &str, from: usize) -> Option<usize> {
    let mut walker = Walker::new(src, from);
    while walker.cur.idx < src.len() {
        let idx = walker.cur.idx;
        let c = walker.cur.peek()?;
        if walker.state == State::Code && c == '>' && walker.brackets.is_empty() {
            return Some(idx);
        }
        walker.step();
    }
    None
}

/// Find the closing backtick of a template literal starting at `start`
/// (where `src[start] == '`'`), honouring nested `${…}` expressions.
pub fn match_template(src: &str, start: usize) -> Result<usize, ScanError> {
    let mut walker = Walker::new(src, start + 1);
    walker.state = State::Template;
    while walker.cur.idx < src.len() {
        let idx = walker.cur.idx;
        let c = walker.cur.peek().unwrap();
        if walker.state == State::Template && c == '`' {
            return Ok(idx);
        }
        walker.step();
    }
    Err(ScanError::new(
        "unterminated template literal: no closing backtick",
        start,
    ))
}

/// Return the byte indices of commas at bracket depth 0 outside strings and
/// comments (used to split a props declaration into individual props).
pub fn top_level_commas(src: &str) -> Vec<usize> {
    let mut walker = Walker::new(src, 0);
    let mut commas = Vec::new();
    while walker.cur.idx < src.len() {
        let idx = walker.cur.idx;
        let c = walker.cur.peek().unwrap();
        if walker.state == State::Code && c == ',' && walker.brackets.is_empty() {
            commas.push(idx);
        }
        walker.step();
    }
    commas
}

/// Return the byte index of the newline that ends a bracket-depth-0 logical
/// line (GRAMMAR.md §4), or `src.len()` if the logical line runs to EOF.
///
/// Newlines inside brackets, strings, templates or block comments do not end
/// the declaration; the newline terminating a `//` line comment does.
pub fn logical_line_end(src: &str, from: usize) -> usize {
    let mut walker = Walker::new(src, from);
    while walker.cur.idx < src.len() {
        let idx = walker.cur.idx;
        let c = walker.cur.peek().unwrap();
        let depth_zero = walker.brackets.is_empty();
        match walker.state {
            State::Code if depth_zero && (c == '\n' || c == '\r') => return idx,
            State::LineComment if c == '\n' => return idx,
            // A raw newline inside a string literal is not allowed (§2), so
            // an unterminated string ends the logical line here.
            State::String(_) if c == '\n' || c == '\r' => return idx,
            _ => {}
        }
        walker.step();
    }
    src.len()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_nested_braces_with_arrow() {
        // The `>` in `=>` and the inner braces must not confuse matching.
        let src = "{() => count++}";
        let close = match_bracket(src, 0).unwrap();
        assert_eq!(close, src.len() - 1);
        assert_eq!(&src[1..close], "() => count++");
    }

    #[test]
    fn matches_braces_honouring_strings() {
        let src = "{a === '}' && b === \"{\"}";
        let close = match_bracket(src, 0).unwrap();
        assert_eq!(close, src.len() - 1);
    }

    #[test]
    fn matches_template_literal_with_interpolation() {
        let src = "{`${a}-${b}`}";
        let close = match_bracket(src, 0).unwrap();
        assert_eq!(close, src.len() - 1);
    }

    #[test]
    fn tag_gt_skips_arrow_and_comparisons() {
        let src = "button onclick={() => count++}>+1";
        let gt = find_tag_gt(src, 0).unwrap();
        assert_eq!(src.as_bytes()[gt], b'>');
        assert_eq!(&src[..gt], "button onclick={() => count++}");
    }

    #[test]
    fn top_level_commas_ignore_nested() {
        let src = "a = f(1, 2), b = [3, 4], c";
        let commas = top_level_commas(src);
        assert_eq!(commas.len(), 2);
    }

    #[test]
    fn logical_line_continues_inside_brackets() {
        let src = "props a = [1,\n2], b\nnext";
        let end = logical_line_end(src, 0);
        assert_eq!(&src[..end], "props a = [1,\n2], b");
    }

    #[test]
    fn logical_line_ends_at_line_comment_newline() {
        let src = "props a = 1 // note\nprops b = 2";
        let end = logical_line_end(src, 0);
        assert_eq!(&src[..end], "props a = 1 // note");
    }
}
