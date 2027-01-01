//! CLI integration tests for `iolite parse` / `iolite check` (issue #49).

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
        "iolite-cli-{}-{name}-{nanos}.iol",
        std::process::id()
    ))
}

fn write_temp(name: &str, contents: &str) -> PathBuf {
    let path = tmp_path(name);
    fs::write(&path, contents).expect("write temp .iol file");
    path
}

#[test]
fn parse_valid_file_exits_zero() {
    let path = write_temp(
        "valid",
        "props title = \"Counter\"\n<h1>{title}\n<style>\nbutton { padding: .5rem; }\n</style>\n<script>\nlet count = state(0)\n</script>\n",
    );

    let output = bin()
        .args(["parse", path.to_str().unwrap()])
        .output()
        .expect("run iolite parse");

    let _ = fs::remove_file(&path);

    assert!(
        output.status.success(),
        "expected exit 0 for valid input, got {:?}\nstdout:\n{}\nstderr:\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn parse_invalid_file_prints_diagnostic_with_location_and_exits_nonzero() {
    // `props` without markup is rejected (W1 / props-only-in-markup-module rule).
    let path = write_temp("invalid", "props title = \"X\"\n");

    let output = bin()
        .args(["parse", path.to_str().unwrap()])
        .output()
        .expect("run iolite parse");

    let _ = fs::remove_file(&path);

    assert!(
        !output.status.success(),
        "expected non-zero exit for invalid input\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );

    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("error"),
        "stderr should contain an error diagnostic, got:\n{stderr}"
    );
    // Location must be present (line:col). The file starts with `props` on line 1.
    assert!(
        stderr.contains(":1:"),
        "stderr should contain a line location, got:\n{stderr}"
    );
    assert!(
        stderr.contains(path.to_str().unwrap()),
        "stderr should mention the source file, got:\n{stderr}"
    );
}

#[test]
fn check_alias_accepts_valid_file() {
    let path = write_temp("check-valid", "<p>Hello\n");

    let output = bin()
        .args(["check", path.to_str().unwrap()])
        .output()
        .expect("run iolite check");

    let _ = fs::remove_file(&path);

    assert!(
        output.status.success(),
        "expected exit 0 for `iolite check` on valid input, got {:?}\nstdout:\n{}\nstderr:\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn check_alias_reports_invalid_file() {
    // Empty module is a parse error.
    let path = write_temp("check-invalid", "");

    let output = bin()
        .args(["check", path.to_str().unwrap()])
        .output()
        .expect("run iolite check");

    let _ = fs::remove_file(&path);

    assert!(
        !output.status.success(),
        "expected non-zero exit for invalid input via check"
    );
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("error") && stderr.contains(":1:"),
        "stderr should contain a located diagnostic, got:\n{stderr}"
    );
}

#[test]
fn parse_missing_file_exits_nonzero() {
    let output = bin()
        .args(["parse", "no-such-file-49.iol"])
        .output()
        .expect("run iolite parse");

    assert!(!output.status.success());
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("cannot read") || stderr.contains("error"),
        "stderr should report the read error, got:\n{stderr}"
    );
}

#[test]
fn parse_without_file_argument_prints_usage_and_exits_2() {
    let output = bin().args(["parse"]).output().expect("run iolite parse");

    assert_eq!(output.status.code(), Some(2));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("usage:"),
        "stderr should show usage, got:\n{stderr}"
    );
}
