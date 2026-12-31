//! Tokens produced by the [`crate::lexer::Lexer`].
//!
//! The lexer is an atom scanner for the structural parts of a `.iol` file
//! (imports, props, tag lines, directive bindings). Markup text and the raw
//! style/script facets are split by the parser because their boundaries are
//! line/indentation based (GRAMMAR.md §5, §7, §8).

use crate::span::Span;

/// The kind of a lexical token.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum TokenKind {
    /// An identifier, tag name, attribute name or contextual word.
    Ident,
    /// A quoted string literal (`'...'` or `"..."`). The raw token text
    /// includes the surrounding quotes; use [`crate::lexer::decode_string`]
    /// for the decoded value.
    String,
    /// A template literal (`` `...` ``), scanned as one atom including any
    /// nested `${...}` expressions.
    Template,
    /// A numeric literal (`12`, `0.5`, `.5`, `1e3`).
    Number,

    // Punctuation / operators.
    /// `<`
    Lt,
    /// `>`
    Gt,
    /// `/`
    Slash,
    /// `//` line comment (the lexer skips these; retained only for tests).
    LineComment,
    /// `/* ... */` block comment (skipped by the lexer).
    BlockComment,
    /// `=`
    Eq,
    /// `==`
    EqEq,
    /// `===`
    EqEqEq,
    /// `!=`
    BangEq,
    /// `!==`
    BangEqEq,
    /// `=>`
    FatArrow,
    /// `...`
    DotDotDot,
    /// `.`
    Dot,
    /// `,`
    Comma,
    /// `;`
    Semicolon,
    /// `:`
    Colon,
    /// `?`
    Question,
    /// `(`
    LParen,
    /// `)`
    RParen,
    /// `[`
    LBracket,
    /// `]`
    RBracket,
    /// `{`
    LBrace,
    /// `}`
    RBrace,
    /// `+`
    Plus,
    /// `++`
    PlusPlus,
    /// `-`
    Minus,
    /// `--`
    MinusMinus,
    /// `*`
    Star,
    /// `**`
    StarStar,
    /// `%`
    Percent,
    /// `&`
    Amp,
    /// `&&`
    AmpAmp,
    /// `|`
    Pipe,
    /// `||`
    PipePipe,
    /// `^`
    Caret,
    /// `~`
    Tilde,
    /// `!`
    Bang,
    /// `<=`
    LtEq,
    /// `>=`
    GtEq,
    /// `<<`
    LtLt,
    /// `>>`
    GtGt,
    /// `#` (directive sigil)
    Hash,
    /// `@` (not valid in v0.1.0 structural positions; lexed so the parser can
    /// emit a positioned diagnostic instead of panicking).
    At,

    /// A character or unterminated literal the lexer could not accept.
    Error,
    /// End of the scanned input.
    Eof,
}

impl TokenKind {
    /// A short stable name used in parser diagnostics.
    pub fn name(self) -> &'static str {
        match self {
            TokenKind::Ident => "identifier",
            TokenKind::String => "string",
            TokenKind::Template => "template literal",
            TokenKind::Number => "number",
            TokenKind::Lt => "`<`",
            TokenKind::Gt => "`>`",
            TokenKind::Slash => "`/`",
            TokenKind::LineComment => "line comment",
            TokenKind::BlockComment => "block comment",
            TokenKind::Eq => "`=`",
            TokenKind::EqEq => "`==`",
            TokenKind::EqEqEq => "`===`",
            TokenKind::BangEq => "`!=`",
            TokenKind::BangEqEq => "`!==`",
            TokenKind::FatArrow => "`=>`",
            TokenKind::DotDotDot => "`...`",
            TokenKind::Dot => "`.`",
            TokenKind::Comma => "`,`",
            TokenKind::Semicolon => "`;`",
            TokenKind::Colon => "`:`",
            TokenKind::Question => "`?`",
            TokenKind::LParen => "`(`",
            TokenKind::RParen => "`)`",
            TokenKind::LBracket => "`[`",
            TokenKind::RBracket => "`]`",
            TokenKind::LBrace => "`{`",
            TokenKind::RBrace => "`}`",
            TokenKind::Plus => "`+`",
            TokenKind::PlusPlus => "`++`",
            TokenKind::Minus => "`-`",
            TokenKind::MinusMinus => "`--`",
            TokenKind::Star => "`*`",
            TokenKind::StarStar => "`**`",
            TokenKind::Percent => "`%`",
            TokenKind::Amp => "`&`",
            TokenKind::AmpAmp => "`&&`",
            TokenKind::Pipe => "`|`",
            TokenKind::PipePipe => "`||`",
            TokenKind::Caret => "`^`",
            TokenKind::Tilde => "`~`",
            TokenKind::Bang => "`!`",
            TokenKind::LtEq => "`<=`",
            TokenKind::GtEq => "`>=`",
            TokenKind::LtLt => "`<<`",
            TokenKind::GtGt => "`>>`",
            TokenKind::Hash => "`#`",
            TokenKind::At => "`@`",
            TokenKind::Error => "invalid token",
            TokenKind::Eof => "end of input",
        }
    }
}

/// One lexical token: its kind, the exact source text and its span.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Token<'a> {
    pub kind: TokenKind,
    pub text: &'a str,
    pub span: Span,
}

impl<'a> Token<'a> {
    pub fn new(kind: TokenKind, text: &'a str, span: Span) -> Self {
        Token { kind, text, span }
    }

    /// Whether this token is an identifier/contextual word equal to `word`.
    pub fn is_word(&self, word: &str) -> bool {
        self.kind == TokenKind::Ident && self.text == word
    }
}
