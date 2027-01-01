//! CLI integration tests for `iolite build` (issue #139).
//!
//! Build transpiles one `.iol` source into the HTML/CSS/JS artifact set next
//! to the source, returns stable exit codes (0 success / 1 failure / 2 usage),
//! and reports machine-readable failures on stderr.

use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

fn bin() -> Command {
    Command::new(env!("CARGO_BIN_EXE_iolite"))
}

fn tmp_path(name: &str) -> PathBuf {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("time went backwards")
        .as_nanos();
    std::env::temp_dir().join(format!(
        "iolite-build-{}-{name}-{nanos}.iol",
        std::process::id()
    ))
}

fn write_temp(name: &str, contents: &str) -> PathBuf {
    let path = tmp_path(name);
    fs::write(&path, contents).expect("write temp .iol file");
    path
}

fn artifact_exists(dir: &PathBuf, stem: &str, ext: &str) -> bool {
    dir.join(format!("{stem}.{ext}")).exists()
}

#[test]
fn build_writes_html_css_js_and_exits_zero() {
    let path = write_temp(
        "build-valid",
        "props title = \"Counter\"\n<h1>{title}\n<style>\nbutton { padding: .5rem; }\n</style>\n<script>\nlet count = state(0)\n</script>\n",
    );
    let dir = path.parent().unwrap().to_path_buf();
    let stem = path.file_stem().unwrap().to_str().unwrap();

    let output = bin()
        .args(["build", path.to_str().unwrap()])
        .output()
        .expect("run iolite build");

    assert!(
        output.status.success(),
        "expected exit 0, got {:?}\nstderr:\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stderr)
    );

    for ext in ["html", "css", "js"] {
        assert!(
            artifact_exists(&dir, stem, ext),
            "build did not produce {}.{}",
            stem,
            ext
        );
    }

    let html = fs::read_to_string(dir.join(format!("{stem}.html"))).expect("read html");
    assert!(html.contains("<h1>Counter</h1>"), "html: {html}");

    let _ = fs::remove_file(&path);
    for ext in ["html", "css", "js"] {
        let _ = fs::remove_file(dir.join(format!("{stem}.{ext}")));
    }
}

#[test]
fn build_invalid_source_exits_one_and_reports_located_diagnostic() {
    // Empty module is a parse error.
    let path = write_temp("build-invalid", "");
    let dir = path.parent().unwrap().to_path_buf();
    let stem = path.file_stem().unwrap().to_str().unwrap();

    let output = bin()
        .args(["build", path.to_str().unwrap()])
        .output()
        .expect("run iolite build");

    assert_eq!(output.status.code(), Some(1));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("error") && stderr.contains(":1:"),
        "stderr should contain a located error diagnostic, got:\n{stderr}"
    );
    assert!(
        stderr.contains(path.to_str().unwrap()),
        "stderr should mention the source file, got:\n{stderr}"
    );

    // No artifact set may be left behind for a failed build.
    for ext in ["html", "css", "js"] {
        assert!(
            !artifact_exists(&dir, stem, ext),
            "no artifact for failed build: {stem}.{ext}"
        );
    }

    let _ = fs::remove_file(&path);
}

#[test]
fn build_without_file_argument_prints_usage_and_exits_2() {
    let output = bin().args(["build"]).output().expect("run iolite build");
    assert_eq!(output.status.code(), Some(2));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(stderr.contains("usage:"), "stderr should show usage, got:\n{stderr}");
}

#[test]
fn build_missing_file_exits_nonzero() {
    let output = bin()
        .args(["build", "no-such-issue139.iol"])
        .output()
        .expect("run iolite build");
    assert!(!output.status.success());
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("cannot read") || stderr.contains("error"),
        "stderr should report the read error, got:\n{stderr}"
    );
}
