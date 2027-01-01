"""Acceptance tests for issue #317: conformance fixtures for W5/W8 script-facet
restrictions.

Covers (invalid, each asserting a positioned diagnostic):
- `import` declarations inside a `<script>` facet (W5).
- Top-level `await` (W8).
- Dynamic `import()` (W8).
- `import.meta` (W8).
- JSX syntax in a script facet (W8).
- TypeScript syntax in a script facet (W8).
- Redeclaration of built-in names `state`/`derived`/`ref`/`effect` (W5).

And (valid) that existing script/state/derived/ref/effect samples still parse.

The fixture suite lives in ``tests/fixtures/issue_317``:
- ``invalid/*.iol``: one file per invalid construct;
- ``manifest.json``: the located diagnostics each invalid fixture must report.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "issue_317"
INVALID_DIR = FIXTURES / "invalid"
MANIFEST = FIXTURES / "manifest.json"

# Test sources are written to a temp dir. Prefer /tmp/opencode (repo
# convention), but fall back to /tmp when /tmp/opencode is not writable.
_TEST_TMP = Path("/tmp/opencode")
if not os.access(_TEST_TMP, os.W_OK):
    _TEST_TMP = Path("/tmp")

BIN = REPO_ROOT / "target" / "debug" / "iolite"


def iolite_cmd(*args: str) -> list[str]:
    if BIN.exists():
        return [str(BIN), *args]
    return ["cargo", "run", "-q", "--", *args]


def parse_source(source: str, name: str = "case.iol") -> tuple[int, str, str]:
    path = _TEST_TMP / name
    path.write_text(source, encoding="utf-8")
    result = subprocess.run(
        iolite_cmd("parse", str(path)),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


def parse_ok(source: str, name: str = "ok.iol") -> None:
    code, out, err = parse_source(source, name)
    assert code == 0, f"expected parse to succeed\nstdout:\n{out}\nstderr:\n{err}"


def parse_err(source: str, name: str = "err.iol") -> str:
    code, out, err = parse_source(source, name)
    assert code != 0, f"expected parse to fail\nstdout:\n{out}\nstderr:\n{err}"
    return out + err


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_fixture_manifest_lists_every_invalid_fixture() -> None:
    manifest = load_manifest()
    actual = sorted(p.name for p in INVALID_DIR.glob("*.iol"))
    assert sorted(manifest) == actual


def test_invalid_fixtures_report_the_expected_diagnostics() -> None:
    manifest = load_manifest()
    for name, expected in sorted(manifest.items()):
        path = INVALID_DIR / name
        result = subprocess.run(
            iolite_cmd("parse", str(path)),
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0, (
            f"expected `iolite parse` to fail for invalid fixture {path}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
        text = result.stderr + result.stdout
        for spec in expected:
            assert any(
                f"{path}:{spec['line']}:{spec['column']}: error:" in line
                and spec["message"] in line
                for line in text.splitlines()
            ), (
                f"{name}: no diagnostic at {spec['line']}:{spec['column']} "
                f"with message containing {spec['message']!r}\nfound:\n{text}"
            )


def test_counter_script_facet_still_parses() -> None:
    parse_ok(
        "<script>\n  let count = state(0)\n  effect(() => { document.title = `c: ${count}` })\n</script>\n",
        "counter.iol",
    )


def test_utility_module_still_parses() -> None:
    parse_ok(
        "<script>\n  export let count = state(0)\n  export const doubled = derived(() => count * 2)\n  const el = ref(null)\n  function increment(step = 1) { count += step }\n</script>\n",
        "utility.iol",
    )


def test_builtin_names_can_still_be_called() -> None:
    parse_ok(
        "<script>\n  const el = ref(null)\n  effect(() => { el.current.focus() })\n</script>\n",
        "builtin_calls.iol",
    )
