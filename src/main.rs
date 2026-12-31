//! Iolite command-line interface.
//!
//! Phase 0: a thin wrapper around the compiler core. The grammar is not frozen
//! (docs/SPEC.md), so `transpile` is a passthrough; real `build`/`fmt`/`check`
//! subcommands land once the grammar sketch is frozen (docs/ROADMAP.md).
//! No external dependencies: the core and CLI are pure std.

use std::env;
use std::fs;
use std::process;

use iolite::transpile;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 2 {
        eprintln!("usage: iolite <source.iol>");
        process::exit(2);
    }

    let source = match fs::read_to_string(&args[1]) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {}: {}", args[1], error);
            process::exit(1);
        }
    };

    let output = transpile(&source);

    // Emit one JSON document so consumers can split the three facets.
    println!("{{");
    println!("  \"html\": {},", json_string(&output.html));
    println!("  \"css\": {},", json_string(&output.css));
    println!("  \"js\": {}", json_string(&output.js));
    println!("}}");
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
