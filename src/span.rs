//! Source positions and spans shared by tokens, AST nodes and diagnostics.
//!
//! Lines and columns are 1-based (the convention diagnostics show to users).
//! Byte offsets are 0-based and count UTF-8 bytes from the start of the
//! (BOM-stripped) source, so spans can always slice back into the input.

use std::fmt;

/// A single position in `.iol` source.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Position {
    /// 1-based line number.
    pub line: usize,
    /// 1-based column, counted in Unicode scalar values.
    pub column: usize,
    /// 0-based byte offset from the start of the source.
    pub offset: usize,
}

impl Position {
    /// The position at the very start of a source file.
    pub const fn start() -> Self {
        Position {
            line: 1,
            column: 1,
            offset: 0,
        }
    }

    /// Create a position with the given coordinates.
    pub const fn new(line: usize, column: usize, offset: usize) -> Self {
        Position {
            line,
            column,
            offset,
        }
    }
}

impl fmt::Debug for Position {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}:{}", self.line, self.column)
    }
}

impl fmt::Display for Position {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}:{}", self.line, self.column)
    }
}

/// An inclusive-start, exclusive-end range of source.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Span {
    pub start: Position,
    pub end: Position,
}

impl Span {
    /// A zero-width span at `position`.
    pub fn point(position: Position) -> Self {
        Span {
            start: position,
            end: position,
        }
    }

    /// A span covering `start..end`.
    pub const fn new(start: Position, end: Position) -> Self {
        Span { start, end }
    }

    /// Merge two spans into one covering both (and everything between).
    pub fn join(self, other: Span) -> Span {
        let start =
            if (self.start.line, self.start.column) <= (other.start.line, other.start.column) {
                self.start
            } else {
                other.start
            };
        let end = if (self.end.line, self.end.column) >= (other.end.line, other.end.column) {
            self.end
        } else {
            other.end
        };
        Span { start, end }
    }

    /// Return the source slice covered by this span.
    pub fn slice<'a>(&self, source: &'a str) -> &'a str {
        let start = self.start.offset.min(source.len());
        let end = self.end.offset.min(source.len());
        if start <= end {
            &source[start..end]
        } else {
            ""
        }
    }
}

impl fmt::Debug for Span {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}..{}", self.start, self.end)
    }
}

impl fmt::Display for Span {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.start.line == self.end.line {
            write!(f, "{}:{}", self.start.line, self.start.column)
        } else {
            write!(
                f,
                "{}:{}-{}:{}",
                self.start.line, self.start.column, self.end.line, self.end.column
            )
        }
    }
}
