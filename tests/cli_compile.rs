//! CLI integration tests for `iolite compile` (issue #59).

use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

fn bin() -> Command {
    Command::new(env!("CARGO_BIN_EXE_iolite"))
}

fn tmp_dir(name: &str) -> PathBuf {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("time went backwards")
        .as_nanos();
    let dir = std::env::temp_dir().join(format!(
        "iolite-compile-{}-{name}-{nanos}",
        std::process::id()
    ));
    fs::create_dir_all(&dir).expect("create temp dir");
    dir
}

#[test]
fn compile_writes_html_css_js_outputs() {
    let dir = tmp_dir("basic");
    let source = dir.join("counter.iol");
    fs::write(
        &source,
        r#"props title = "Counter"

<h1>{title}
<p>Count: {count}
<button onclick={() => count++}>+1
<button onclick={() => count = 0}>Reset

<style>
  button { padding: .5rem 1rem; border-radius: .5rem; }
</style>

<script>
  let count = state(0)
  effect(() => { document.title = `${title}: ${count}` })
</script>
"#,
    )
    .expect("write source");

    let output = bin()
        .args(["compile", source.to_str().unwrap()])
        .output()
        .expect("run iolite compile");

    assert!(
        output.status.success(),
        "expected exit 0, got {:?}\nstdout:\n{}\nstderr:\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );

    let html = fs::read_to_string(dir.join("counter.html")).expect("read html");
    let css = fs::read_to_string(dir.join("counter.css")).expect("read css");
    let js = fs::read_to_string(dir.join("counter.js")).expect("read js");

    assert!(html.contains("<h1>Counter</h1>"), "html: {html}");
    assert!(html.contains("<button>+1</button>"), "html: {html}");
    assert!(!html.contains("onclick="), "handlers must not leak into html: {html}");

    assert!(
        css.contains("button { padding: .5rem 1rem; border-radius: .5rem; }"),
        "css: {css}"
    );

    assert!(js.contains("let count = state(0)"), "js: {js}");
    assert!(js.contains("addEventListener(\"click\""), "js: {js}");

    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn compile_missing_file_exits_nonzero() {
    let output = bin()
        .args(["compile", "no-such-issue59.iol"])
        .output()
        .expect("run iolite compile");
    assert!(!output.status.success());
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(stderr.contains("cannot read") || stderr.contains("error"), "stderr: {stderr}");
}

#[test]
fn compile_without_file_argument_prints_usage_and_exits_2() {
    let output = bin().args(["compile"]).output().expect("run iolite compile");
    assert_eq!(output.status.code(), Some(2));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(stderr.contains("usage:"), "stderr: {stderr}");
}
