//! CLI integration tests for the `--debug` build mode (issue #143).
//!
//! The debug mode is opt-in: `iolite build --debug <file.iol>` additionally
//! writes `<stem>.ast.json` (the parsed AST) and `<stem>.map.json` (the
//! source-to-output mapping) next to the source, while the normal
//! HTML/CSS/JS artifacts stay identical to a non-debug build.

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
        "iolite-debug-{}-{name}-{nanos}.iol",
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

fn read_artifact(dir: &PathBuf, stem: &str, ext: &str) -> String {
    fs::read_to_string(dir.join(format!("{stem}.{ext}"))).expect("read artifact")
}

const VALID: &str = "props title = \"Counter\"\n<h1>{title}\n<style>\nbutton { padding: .5rem; }\n</style>\n<script>\nlet count = state(0)\n</script>\n";

#[test]
fn build_without_debug_writes_no_ast_or_map() {
    let path = write_temp("no-debug", VALID);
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
            "build did not produce {stem}.{ext}"
        );
    }
    assert!(
        !artifact_exists(&dir, stem, "ast.json"),
        "debug mode must be opt-in: {stem}.ast.json should not exist"
    );
    assert!(
        !artifact_exists(&dir, stem, "map.json"),
        "debug mode must be opt-in: {stem}.map.json should not exist"
    );
}

#[test]
fn build_with_debug_writes_ast_and_map_alongside_outputs() {
    let path = write_temp("with-debug", VALID);
    let dir = path.parent().unwrap().to_path_buf();
    let stem = path.file_stem().unwrap().to_str().unwrap();

    let output = bin()
        .args(["build", "--debug", path.to_str().unwrap()])
        .output()
        .expect("run iolite build --debug");

    assert!(
        output.status.success(),
        "expected exit 0, got {:?}\nstderr:\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stderr)
    );

    for ext in ["html", "css", "js", "ast.json", "map.json"] {
        assert!(
            artifact_exists(&dir, stem, ext),
            "debug build did not produce {stem}.{ext}"
        );
    }

    let ast = read_artifact(&dir, stem, "ast.json");
    assert!(
        ast.contains("\"kind\":\"Element\""),
        "ast.json should contain markup node kinds: {ast}"
    );
    let map = read_artifact(&dir, stem, "map.json");
    assert!(map.contains("\"version\":1"), "map.json: {map}");
    assert!(map.contains("\"source\":\""), "map.json should name the source: {map}");
}

#[test]
fn debug_outputs_match_normal_build_outputs() {
    let normal_path = write_temp("match-normal", VALID);
    let debug_path = write_temp("match-debug", VALID);
    let normal_dir = normal_path.parent().unwrap().to_path_buf();
    let debug_dir = debug_path.parent().unwrap().to_path_buf();
    let normal_stem = normal_path.file_stem().unwrap().to_str().unwrap();
    let debug_stem = debug_path.file_stem().unwrap().to_str().unwrap();

    let normal = bin()
        .args(["build", normal_path.to_str().unwrap()])
        .output()
        .expect("run iolite build");
    assert!(normal.status.success());

    let debug = bin()
        .args(["build", "--debug", debug_path.to_str().unwrap()])
        .output()
        .expect("run iolite build --debug");
    assert!(debug.status.success());

    for ext in ["html", "css", "js"] {
        assert_eq!(
            read_artifact(&normal_dir, normal_stem, ext),
            read_artifact(&debug_dir, debug_stem, ext),
            "{ext} output must be unchanged by the debug mode"
        );
    }
}

#[test]
fn debug_mode_is_deterministic() {
    let path = write_temp("deterministic", VALID);
    let dir = path.parent().unwrap().to_path_buf();
    let stem = path.file_stem().unwrap().to_str().unwrap();

    let run = || {
        let output = bin()
            .args(["build", "--debug", path.to_str().unwrap()])
            .output()
            .expect("run iolite build --debug");
        assert!(output.status.success());
    };

    run();
    let exts = ["html", "css", "js", "ast.json", "map.json"];
    let before: Vec<(String, String)> = exts
        .iter()
        .map(|ext| (ext.to_string(), read_artifact(&dir, stem, ext)))
        .collect();

    run();
    for (ext, content) in before {
        assert_eq!(
            content,
            read_artifact(&dir, stem, &ext),
            "{ext} debug artifact must be deterministic"
        );
    }
}

#[test]
fn build_with_debug_without_file_prints_usage_and_exits_2() {
    let output = bin()
        .args(["build", "--debug"])
        .output()
        .expect("run iolite build --debug");
    assert_eq!(output.status.code(), Some(2));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(stderr.contains("usage:"), "stderr should show usage, got:\n{stderr}");
}

#[test]
fn build_with_debug_on_invalid_source_exits_one_and_writes_nothing() {
    let path = write_temp("invalid-debug", "");
    let dir = path.parent().unwrap().to_path_buf();
    let stem = path.file_stem().unwrap().to_str().unwrap();

    let output = bin()
        .args(["build", "--debug", path.to_str().unwrap()])
        .output()
        .expect("run iolite build --debug");

    assert_eq!(output.status.code(), Some(1));
    for ext in ["html", "css", "js", "ast.json", "map.json"] {
        assert!(
            !artifact_exists(&dir, stem, ext),
            "no artifact for failed build: {stem}.{ext}"
        );
    }
}
