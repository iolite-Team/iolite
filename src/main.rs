//! Iolite command-line interface.
//!
//! A thin wrapper around the compiler core. `iolite <file.iol>` transpiles one
//! source into JSON `{html, css, js}`; `iolite compile <file.iol>` writes the
//! `.html`/`.css`/`.js` files next to the source (docs/COMPILATION.md);
//! `parse`/`check` validate it; `fmt` prints the canonical formatted source.
//! No external dependencies: the core and CLI are pure std.

use std::env;
use std::fs;
use std::path::Path;
use std::process;

use iolite::{format_source, parse, transpile, Diagnostic, Severity};

fn main() {
    let args: Vec<String> = env::args().collect();

    match args.as_slice() {
        [_, cmd, file] if cmd == "parse" || cmd == "check" => {
            run_parse(file);
        }
        [_, cmd, file] if cmd == "compile" => {
            run_compile(file);
        }
        [_, cmd, file] if cmd == "fmt" || cmd == "format" => {
            run_format(file);
        }
        [_, cmd] if cmd == "parse" || cmd == "check" || cmd == "compile" || cmd == "fmt" || cmd == "format" => {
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
            eprintln!("       iolite fmt <file.iol>");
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

/// `iolite fmt <file.iol>`: parse and print the canonical formatted source
/// to stdout. The formatter has no alternate modes and is idempotent.
fn run_format(file: &str) {
    let source = match fs::read_to_string(file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    match format_source(&source) {
        Ok(formatted) => {
            print!("{formatted}");
        }
        Err(diagnostics) => {
            for diagnostic in &diagnostics {
                eprintln!("{}", format_diagnostic(file, diagnostic));
            }
            process::exit(1);
        }
    }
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
    let path = Path::new(file);

    let html_path = path.with_extension("html");
    let css_path = path.with_extension("css");
    let js_path = path.with_extension("js");

    if let Err(error) = fs::write(&html_path, output.html) {
        eprintln!("error: cannot write {}: {error}", html_path.display());
        process::exit(1);
    }
    if let Err(error) = fs::write(&css_path, output.css) {
        eprintln!("error: cannot write {}: {error}", css_path.display());
        process::exit(1);
    }
    if let Err(error) = fs::write(&js_path, output.js) {
        eprintln!("error: cannot write {}: {error}", js_path.display());
        process::exit(1);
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
