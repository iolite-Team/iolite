//! Iolite command-line interface.
//!
//! A thin wrapper around the compiler core. `iolite <file.iol>` transpiles one
//! source into JSON `{html, css, js}`; `iolite build <file.iol>` (the
//! end-to-end build, alias `iolite compile <file.iol>`) writes the `.html`/
//! `.css`/`.js` files next to the source (docs/COMPILATION.md); `parse`/`check`
//! validate it; `fmt` formats the canonical source in place and echoes it to
//! stdout. `build --debug <file.iol>` additionally writes debug artifacts
//! (`<stem>.ast.json`, `<stem>.map.json`) next to the source.
//! `fmt --check` reports drift without rewriting (exit 1 when the file
//! is not canonical, exit 0 otherwise) and `fmt --diff` prints a unified diff
//! of the changes. Exit codes are machine-readable for CI. No external
//! dependencies: the core and CLI are pure std.

use std::env;
use std::fs;
use std::path::Path;
use std::process;

use iolite::{
    format_source, parse, transpile, Diagnostic, DiagnosticReport, Severity,
};

fn main() {
    let args: Vec<String> = env::args().collect();

    match args.as_slice() {
        [_, cmd, rest @ ..] if cmd == "parse" || cmd == "check" => {
            run_parse(cmd, rest);
        }
        [_, cmd, rest @ ..] if cmd == "compile" || cmd == "build" => {
            run_compile(rest);
        }
        [_, cmd, rest @ ..] if cmd == "fmt" || cmd == "format" => {
            run_format(rest);
        }
        [_, cmd]
            if cmd == "parse" || cmd == "check" || cmd == "fmt" || cmd == "format" =>
        {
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
            eprintln!("       iolite build [--debug] <file.iol>");
            eprintln!("       iolite compile [--debug] <file.iol>");
            eprintln!("       iolite fmt [--check|--diff] <file.iol>");
            process::exit(2);
        }
    }
}

fn run_parse(cmd: &str, args: &[String]) {
    let (mut file, mut format_json) = (None, false);
    let mut i = 0usize;
    while i < args.len() {
        match args[i].as_str() {
            "--format" => {
                format_json = true;
                if i + 1 < args.len() && args[i + 1] == "json" {
                    i += 2;
                } else {
                    usage_exit();
                }
            }
            name if !name.starts_with('-') => {
                if file.is_some() {
                    usage_exit();
                }
                file = Some(name.to_string());
                i += 1;
            }
            _ => usage_exit(),
        }
    }

    let Some(file) = file else {
        eprintln!("usage: iolite {cmd} <file.iol>");
        process::exit(2);
    };

    let source = match fs::read_to_string(&file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    match parse(&source) {
        Ok(_) => {
            if format_json {
                let report = DiagnosticReport::from_diagnostics(&[]);
                print!("{}", report.to_json_string());
            }
        }
        Err(diagnostics) => {
            if format_json {
                let report = DiagnosticReport::from_diagnostics(&diagnostics);
                print!("{}", report.to_json_string());
                process::exit(1);
            }
            for diagnostic in &diagnostics {
                eprintln!("{}", format_diagnostic(&file, diagnostic));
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

/// `iolite fmt [--check|--diff] <file.iol>`: parse and format the source.
///
/// Without flags, the file is formatted in place (rewritten with the canonical
/// source) and the canonical source is echoed to stdout.
///
/// With `--check`, the file is not rewritten: it exits 0 when already
/// formatted and exits 1 when drift is detected, printing a unified diff of
/// the changes to stdout so CI can consume the result.
///
/// With `--diff`, a unified diff of the changes is printed to stdout and the
/// command exits 0 (whether or not there is a diff).
fn run_format(args: &[String]) {
    let mut check = false;
    let mut diff = false;
    let mut file: Option<String> = None;

    for arg in args {
        match arg.as_str() {
            "--check" => check = true,
            "--diff" => diff = true,
            name if !name.starts_with('-') => {
                if file.is_some() {
                    usage_exit();
                }
                file = Some(name.to_string());
            }
            _ => usage_exit(),
        }
    }

    let Some(file) = file else {
        usage_exit();
    };

    let source = match fs::read_to_string(&file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    let formatted = match format_source(&source) {
        Ok(formatted) => formatted,
        Err(diagnostics) => {
            for diagnostic in &diagnostics {
                eprintln!("{}", format_diagnostic(&file, diagnostic));
            }
            process::exit(1);
        }
    };

    if check || diff {
        let drifted = source != formatted;
        if drifted {
            print!("{}", unified_diff(&source, &formatted, &file));
            if check {
                process::exit(1);
            }
        }
        return;
    }

    // Format in place: rewrite the file and echo the canonical source.
    if let Err(error) = fs::write(&file, &formatted) {
        eprintln!("error: cannot write {file}: {error}");
        process::exit(1);
    }
    print!("{formatted}");
}

fn usage_exit() -> ! {
    eprintln!("usage: iolite <source.iol>");
    eprintln!("       iolite parse <file.iol>");
    eprintln!("       iolite check <file.iol>");
    eprintln!("       iolite build [--debug] <file.iol>");
    eprintln!("       iolite compile [--debug] <file.iol>");
    eprintln!("       iolite fmt [--check|--diff] <file.iol>");
    process::exit(2);
}

/// Unified diff of `original` versus `revised`, labelled with `path`.
///
/// Lines are compared as-is (trailing newlines are part of the last line's
/// representation via `str::split('\n')`), so a drift that is only a trailing
/// newline still shows up as an empty-line change.
fn unified_diff(original: &str, revised: &str, path: &str) -> String {
    let a: Vec<&str> = original.split('\n').collect();
    let b: Vec<&str> = revised.split('\n').collect();
    if a == b {
        return format!("--- a/{path}\n+++ b/{path}\n");
    }
    let ops = diff_lines(&a, &b);
    const CTX: usize = 3;
    let mut out = String::new();
    out.push_str(&format!("--- a/{path}\n+++ b/{path}\n"));
    let mut i = 0usize; // lines consumed from `a`
    let mut j = 0usize; // lines consumed from `b`
    let mut pending: Vec<String> = Vec::new(); // equal lines awaiting context emit
    let mut k = 0usize;
    let n = ops.len();
    while k < n {
        match &ops[k] {
            DiffOp::Equal(s) => {
                pending.push(s.clone());
                i += 1;
                j += 1;
                if pending.len() > CTX {
                    pending.remove(0);
                }
                k += 1;
            }
            DiffOp::Insert(_) | DiffOp::Delete(_) => {
                let start_i = i;
                let start_j = j;
                let mut del_count = 0usize;
                let mut ins_count = 0usize;
                let mut run_ops = Vec::new();
                while k < n && !matches!(ops[k], DiffOp::Equal(_)) {
                    match &ops[k] {
                        DiffOp::Delete(_) => del_count += 1,
                        DiffOp::Insert(_) => ins_count += 1,
                        DiffOp::Equal(_) => unreachable!(),
                    }
                    run_ops.push(ops[k].clone());
                    k += 1;
                }
                // Context after the change: up to CTX following equal lines.
                let mut ctx_after = 0usize;
                let mut after = Vec::new();
                while ctx_after < CTX && k < n && matches!(ops[k], DiffOp::Equal(_)) {
                    if let DiffOp::Equal(s) = &ops[k] {
                        after.push(s.clone());
                    }
                    i += 1;
                    j += 1;
                    k += 1;
                    ctx_after += 1;
                }
                let ctx_before = pending.len();
                let old_count = ctx_before + del_count + ctx_after;
                let new_count = ctx_before + ins_count + ctx_after;
                let old_start = if old_count == 0 { 0 } else { start_i - ctx_before + 1 };
                let new_start = if new_count == 0 { 0 } else { start_j - ctx_before + 1 };
                out.push_str(&format!(
                    "@@ -{},{} +{},{} @@\n",
                    old_start, old_count, new_start, new_count
                ));
                for s in &pending {
                    out.push_str(&format!(" {s}\n"));
                }
                pending.clear();
                for op in &run_ops {
                    match op {
                        DiffOp::Delete(s) => out.push_str(&format!("-{s}\n")),
                        DiffOp::Insert(s) => out.push_str(&format!("+{s}\n")),
                        DiffOp::Equal(_) => unreachable!(),
                    }
                }
                for s in &after {
                    out.push_str(&format!(" {s}\n"));
                }
            }
        }
    }
    out
}

/// One operation in a line-based diff.
#[derive(Clone, Debug)]
enum DiffOp {
    Equal(String),
    Insert(String),
    Delete(String),
}

/// Compute a longest-common-subsequence diff of two line slices.
fn diff_lines(a: &[&str], b: &[&str]) -> Vec<DiffOp> {
    let m = a.len();
    let n = b.len();
    // dp[i][j] = LCS length of a[..i] and b[..j].
    let mut dp = vec![vec![0usize; n + 1]; m + 1];
    for i in 1..=m {
        for j in 1..=n {
            if a[i - 1] == b[j - 1] {
                dp[i][j] = dp[i - 1][j - 1] + 1;
            } else {
                dp[i][j] = dp[i - 1][j].max(dp[i][j - 1]);
            }
        }
    }
    let mut ops = Vec::new();
    let (mut i, mut j) = (m, n);
    while i > 0 || j > 0 {
        if i > 0 && j > 0 && a[i - 1] == b[j - 1] {
            ops.push(DiffOp::Equal(a[i - 1].to_string()));
            i -= 1;
            j -= 1;
        } else if j > 0 && (i == 0 || dp[i][j - 1] >= dp[i - 1][j]) {
            ops.push(DiffOp::Insert(b[j - 1].to_string()));
            j -= 1;
        } else {
            ops.push(DiffOp::Delete(a[i - 1].to_string()));
            i -= 1;
        }
    }
    ops.reverse();
    ops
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

/// `iolite build [--debug] <file.iol>` / `iolite compile [--debug] <file.iol>`:
/// transpile one source and write the three outputs next to it
/// (`out.html`, `out.css`, `out.js` for `out.iol`) — the file mapping in
/// docs/COMPILATION.md.
///
/// With `--debug`, the command additionally writes the debug artifacts
/// `<stem>.ast.json` (the parsed AST) and `<stem>.map.json` (the
/// source-to-output mapping) next to the source.
///
/// Fails fast: a source that does not parse is reported as machine-readable
/// diagnostics on stderr and the command exits 1 *before* any output file is
/// written, so a broken source never leaves a partial artifact set behind.
fn run_compile(args: &[String]) {
    let mut debug = false;
    let mut file: Option<String> = None;

    for arg in args {
        match arg.as_str() {
            "--debug" => debug = true,
            name if !name.starts_with('-') => {
                if file.is_some() {
                    usage_exit();
                }
                file = Some(name.to_string());
            }
            _ => usage_exit(),
        }
    }

    let Some(file) = file else {
        usage_exit();
    };

    let source = match fs::read_to_string(&file) {
        Ok(source) => source,
        Err(error) => {
            eprintln!("error: cannot read {file}: {error}");
            process::exit(1);
        }
    };

    let module = match iolite::parse(&source) {
        Ok(module) => module,
        Err(diagnostics) => {
            for diagnostic in &diagnostics {
                eprintln!("{}", format_diagnostic(&file, diagnostic));
            }
            process::exit(1);
        }
    };

    let output = iolite::codegen::emit(&module);
    let path = Path::new(&file);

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

    if debug {
        let ast_path = path.with_extension("ast.json");
        if let Err(error) = fs::write(&ast_path, iolite::debug::ast_document(&module)) {
            eprintln!("error: cannot write {}: {error}", ast_path.display());
            process::exit(1);
        }
        let map_path = path.with_extension("map.json");
        if let Err(error) = fs::write(&map_path, iolite::debug::mapping_document(&module, &file)) {
            eprintln!("error: cannot write {}: {error}", map_path.display());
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
