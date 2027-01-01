"""Acceptance tests for issue #30: benchmark programs (counter/todo/form).

Covers:
- the three ``examples/<name>/`` pairs (``.iol`` source plus hand-written
  ``index.html``) exist,
- the ``.iol`` fixtures conform to docs/GRAMMAR.md §1 module structure
  (fixed facet order, at most one of each facet) and §11 exclusions,
- ``examples/TOKENS.md`` exists, documents the counting method and what
  the comparison does and does not prove,
- the counts are reproducible: re-running ``examples/count_tokens.py``
  regenerates ``TOKENS.md`` byte-for-byte and matches an independent
  whitespace/word count of the fixtures.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = REPO_ROOT / "examples"
SCRIPT = EXAMPLES / "count_tokens.py"
TOKENS_PATH = EXAMPLES / "TOKENS.md"

PAIRS = ("counter", "todo", "form", "fetch")

# --- grammar structural exclusions (docs/GRAMMAR.md §11 / §2) ---
EXCLUDED_SNIPPETS = ("/>", "#else if", 'app "')
ALLOWED_CLOSING_TAGS = ("</style>", "</script>")

# phase order for top-level facets: imports -> props -> markup -> style -> script
PHASE_ORDER = {"imports": 0, "props": 1, "markup": 2, "style": 3, "script": 4}


def _top_level_lines(text: str) -> list[str]:
    """Non-blank, non-comment lines at indentation 0, in file order."""
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        if line != line.lstrip():
            continue  # indented line (belongs to a facet or block)
        lines.append(stripped)
    return lines


def _phase_of(line: str) -> str | None:
    if line.startswith("import "):
        return "imports"
    if line.startswith("props "):
        return "props"
    if line == "<style>":
        return "style"
    if line == "<script>":
        return "script"
    return "markup"


def _check_grammar_structure(text: str, errors: list[str]) -> None:
    """Lightweight structural check of docs/GRAMMAR.md §1 and §11 rules."""
    for snippet in EXCLUDED_SNIPPETS:
        if snippet in text:
            errors.append(f"uses v0.1.0-excluded syntax: {snippet!r}")
    for line in text.splitlines():
        leading = line[: len(line) - len(line.lstrip())]
        if "\t" in leading:
            errors.append("uses a tab in leading indentation")
            break
        if "</" in line:
            token = line[line.index("</"):].split(None, 1)[0]
            if not any(token.startswith(allowed) for allowed in ALLOWED_CLOSING_TAGS):
                errors.append(
                    f"uses a closing tag outside style/script facets: {line.strip()!r}"
                )
                break
    phase = "imports"
    seen_style = seen_script = seen_props = False
    for line in _top_level_lines(text):
        if line.startswith("</"):
            continue  # facet closer, not a new facet
        kind = _phase_of(line)
        if PHASE_ORDER[kind] < PHASE_ORDER[phase]:
            errors.append(
                f"facet out of order (imports, props, markup, style, script): {line!r}"
            )
            continue
        if kind == "props":
            if seen_props:
                errors.append("duplicate props declaration")
            seen_props = True
        elif kind == "style":
            if seen_style:
                errors.append("duplicate <style> facet")
            seen_style = True
        elif kind == "script":
            if seen_script:
                errors.append("duplicate <script> facet")
            seen_script = True
        phase = kind
    if "<style>" in text and text.count("</style>") != 1:
        errors.append("<style> facet is not closed exactly once")
    if "<script>" in text and text.count("</script>") != 1:
        errors.append("<script> facet is not closed exactly once")


class BenchmarkFixtureTests(unittest.TestCase):
    def test_example_pairs_exist(self) -> None:
        for name in PAIRS:
            iol = EXAMPLES / name / f"{name}.iol"
            html = EXAMPLES / name / "index.html"
            with self.subTest(example=name):
                self.assertTrue(iol.is_file(), f"missing {iol.relative_to(REPO_ROOT)}")
                self.assertTrue(html.is_file(), f"missing {html.relative_to(REPO_ROOT)}")

    def test_index_html_is_a_full_page(self) -> None:
        for name in PAIRS:
            html = (EXAMPLES / name / "index.html").read_text(encoding="utf-8")
            with self.subTest(example=name):
                self.assertIn("<html", html.lower())
                self.assertIn("<body", html.lower())
                self.assertIn("<style", html.lower())
                self.assertIn("<script", html.lower())

    def test_iol_fixtures_conform_to_grammar_structure(self) -> None:
        for name in PAIRS:
            text = (EXAMPLES / name / f"{name}.iol").read_text(encoding="utf-8")
            with self.subTest(example=name):
                errors: list[str] = []
                _check_grammar_structure(text, errors)
                self.assertEqual([], errors, "\n".join(errors))


class TokenCountsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tokens_before = TOKENS_PATH.read_bytes()
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        cls.stdout = result.stdout
        cls.returncode = result.returncode
        cls.tokens_after = TOKENS_PATH.read_bytes()

    def test_script_runs_cleanly(self) -> None:
        self.assertEqual(
            self.returncode,
            0,
            f"count_tokens.py failed (rc={self.returncode}):\n{self.stdout}",
        )

    def test_tokens_md_regenerates_byte_for_byte(self) -> None:
        self.assertEqual(
            self.tokens_before,
            self.tokens_after,
            "re-running examples/count_tokens.py must regenerate TOKENS.md byte-for-byte",
        )

    def test_tokens_md_matches_independent_count(self) -> None:
        text = TOKENS_PATH.read_text(encoding="utf-8")
        rows = re.findall(
            r"\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([+-]?\d+)\s*\|",
            text,
        )
        self.assertEqual(len(rows), len(PAIRS), f"expected {len(PAIRS)} table rows")
        for name in PAIRS:
            iol_text = (EXAMPLES / name / f"{name}.iol").read_text(encoding="utf-8")
            html_text = (EXAMPLES / name / "index.html").read_text(encoding="utf-8")
            expected_iol = len(iol_text.split())
            expected_html = len(html_text.split())
            matching = [
                row
                for row in rows
                if row[0] == name
                and int(row[1]) == expected_iol
                and int(row[2]) == expected_html
                and int(row[3]) == expected_html - expected_iol
            ]
            with self.subTest(example=name):
                self.assertTrue(matching, f"no table row for {name} matching {expected_iol}/{expected_html}")

    def test_tokens_md_documents_counting_method(self) -> None:
        text = TOKENS_PATH.read_text(encoding="utf-8").lower()
        for needle in (
            "whitespace-delimited",
            "len(text.split())",
            "no network",
            "no api keys",
            "byte-for-byte",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_tokens_md_states_scope_of_comparison(self) -> None:
        text = TOKENS_PATH.read_text(encoding="utf-8").lower()
        for needle in (
            "does not prove",
            "source-size baseline",
            "transpiler",
            "phase 2",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_check_mode_exits_zero_when_up_to_date(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_check_mode_fails_on_drift(self) -> None:
        """--check must exit non-zero when TOKENS.md no longer matches the fixtures."""
        original_text = TOKENS_PATH.read_text(encoding="utf-8")
        original_bytes = TOKENS_PATH.read_bytes()
        stale = original_text.replace("| fetch | 51 | 102 | +51 |", "| fetch | 51 | 102 | +99 |")
        self.assertNotEqual(
            stale, original_text, "tamper placeholder must actually change TOKENS.md"
        )
        try:
            TOKENS_PATH.write_text(stale, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--check"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(
                result.returncode,
                0,
                f"--check should fail on stale TOKENS.md:\n{result.stdout}\n{result.stderr}",
            )
        finally:
            TOKENS_PATH.write_bytes(original_bytes)


if __name__ == "__main__":
    unittest.main()
