//! Iolite command-line interface.
//!
//! A thin wrapper around the compiler core. `iolite <file.iol>` transpiles one
//! source into JSON `{html, css, js}`; `iolite compile <file.iol>` writes the
//! `.html`/`.css`/`.js` files next to the source (docs/COMPILATION.md);
//! `parse`/`check` validate it.
//! No external dependencies: the core and CLI are pure std.

use std::env;
use std::fs;
use std::path::Path;
use std::process;

use iolite::{parse, transpile, Diagnostic, Severity};

fn main() {
    let args: Vec<String> = env::args().collect();

    match args.as_slice() {
        [_, cmd, file] if cmd == "parse" || cmd == "check" => {
            run_parse(file);
        }
        [_, cmd, file] if cmd == "compile" => {
            run_compile(file);
        }
        [_, cmd] if cmd == "parse" || cmd == "check" || cmd == "compile" => {
            eprintln!("usage: iolite {cmd} <file.iol>");
            process::exit(2);
        }
        [_, file] => {
            run_transpile(file);
        }
        _ => {
            eprintln!("usage: iolite <source.iol>");
            eprintln!("       iolite parse <file.iol>");
            eprintln!("       iolite check <file.iol>");
            eprintln!("       iolite compile <file.iol>");
            process::exit(2);
        }
    }
}

fn run_parse(file: &str) {
    let source = match fs::read_to_string(file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    match parse(&source) {
        Ok(_) => {}
        Err(diagnostics) => {
            for diagnostic in &diagnostics {
                eprintln!("{}", format_diagnostic(file, diagnostic));
            }
            process::exit(1);
        }
    }
}

fn format_diagnostic(file: &str, diagnostic: &Diagnostic) -> String {
    let level = match diagnostic.severity {
        Severity::Error => "error",
        Severity::Warning => "warning",
    };
    format!(
        "{file}:{}:{}: {level}: {}",
        diagnostic.span.start.line,
        diagnostic.span.start.column,
        diagnostic.message
    )
}

fn run_transpile(file: &str) {
    let source = match fs::read_to_string(file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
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

/// `iolite compile <file.iol>`: transpile one source and write the three
/// outputs next to it, replacing its extension (`out.html`, `out.css`,
/// `out.js` for `out.iol`) — the file mapping in docs/COMPILATION.md.
fn run_compile(file: &str) {
    let source = match fs::read_to_string(file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    let output = transpile(&source);
    let source_path = Path::new(file);
    for (extension, contents) in [
        ("html", output.html.as_str()),
        ("css", output.css.as_str()),
        ("js", output.js.as_str()),
    ] {
        let dest = source_path.with_extension(extension);
        if let Err(error) = fs::write(&dest, contents) {
            eprintln!("error: cannot write {}: {error}", dest.display());
            process::exit(1);
        }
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
