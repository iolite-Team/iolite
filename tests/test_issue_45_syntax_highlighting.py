"""Acceptance tests for issue #45: Add syntax highlighting grammar for .iol files.

These tests map directly to the issue acceptance criteria:
- A grammar definition exists for the `.iol` file extension.
- The grammar highlights core `.iol` language constructs, including at least
  keywords, comments, and string literals.
- A representative `.iol` sample is available to verify highlighting covers
  those constructs.
- Setup or usage instructions for enabling the grammar are documented.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAMMAR_PATH = REPO_ROOT / "editors" / "iolite.tmLanguage.json"
FIXTURE_PATH = REPO_ROOT / "editors" / "fixtures" / "sample.iol"
README_PATH = REPO_ROOT / "README.md"


def load_grammar() -> dict:
    return json.loads(GRAMMAR_PATH.read_text(encoding="utf-8"))


def collect_scope_names(obj: object) -> set[str]:
    """Recursively collect all TextMate scope names declared in the grammar."""
    found: set[str] = set()
    if isinstance(obj, dict):
        name = obj.get("name")
        if isinstance(name, str):
            found.add(name)
        for key in ("contentName",):
            val = obj.get(key)
            if isinstance(val, str):
                found.add(val)
        for value in obj.values():
            found.update(collect_scope_names(value))
    elif isinstance(obj, list):
        for item in obj:
            found.update(collect_scope_names(item))
    return found


def collect_match_patterns(obj: object) -> list[str]:
    """Collect regex 'match' and 'begin'/'end' patterns for smoke checks."""
    patterns: list[str] = []
    if isinstance(obj, dict):
        for key in ("match", "begin", "end"):
            val = obj.get(key)
            if isinstance(val, str):
                patterns.append(val)
        for value in obj.values():
            patterns.extend(collect_match_patterns(value))
    elif isinstance(obj, list):
        for item in obj:
            patterns.extend(collect_match_patterns(item))
    return patterns


class Issue45GrammarDefinitionTests(unittest.TestCase):
    def test_grammar_file_exists_for_iol_extension(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), f"Missing grammar: {GRAMMAR_PATH}")
        grammar = load_grammar()
        self.assertEqual(grammar.get("scopeName"), "source.iolite")
        file_types = grammar.get("fileTypes", [])
        self.assertIn("iol", file_types, "Grammar must declare the .iol file extension")

    def test_grammar_is_valid_json_with_required_top_level_fields(self) -> None:
        grammar = load_grammar()
        for field in ("name", "scopeName", "fileTypes", "patterns", "repository"):
            self.assertIn(field, grammar, f"Grammar missing top-level field: {field}")
        self.assertIsInstance(grammar["patterns"], list)
        self.assertGreater(len(grammar["patterns"]), 0)
        self.assertIsInstance(grammar["repository"], dict)
        self.assertGreater(len(grammar["repository"]), 0)


class Issue45CoreConstructHighlightingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.grammar = load_grammar()
        cls.scopes = collect_scope_names(cls.grammar)
        cls.patterns = collect_match_patterns(cls.grammar)

    def test_highlights_comments(self) -> None:
        comment_scopes = [s for s in self.scopes if s.startswith("comment.")]
        self.assertTrue(
            comment_scopes,
            f"Grammar must define comment scopes; found scopes: {sorted(self.scopes)}",
        )
        # Must cover line comments (//) used by .iol surface.
        line_comment_scopes = [s for s in comment_scopes if "line" in s]
        self.assertTrue(line_comment_scopes, "Grammar must define a line comment scope")
        # The actual // pattern must be present.
        has_slash_comment = any("//" in p for p in self.patterns)
        self.assertTrue(has_slash_comment, "Grammar must contain a // line comment pattern")

    def test_highlights_string_literals(self) -> None:
        string_scopes = [s for s in self.scopes if s.startswith("string.")]
        self.assertTrue(
            string_scopes,
            f"Grammar must define string scopes; found scopes: {sorted(self.scopes)}",
        )
        # Double-quoted strings are the canonical .iol string form.
        double_scopes = [s for s in string_scopes if "double" in s or "quoted" in s]
        self.assertTrue(double_scopes, "Grammar must define a double-quoted string scope")

    def test_highlights_keywords(self) -> None:
        keyword_scopes = [s for s in self.scopes if s.startswith("keyword.")]
        self.assertTrue(
            keyword_scopes,
            f"Grammar must define keyword scopes; found scopes: {sorted(self.scopes)}",
        )
        # Core .iol keywords/directives named by the grammar sketch must be matched.
        keyword_patterns = " ".join(self.patterns)
        for token in ("import", "if", "for", "state"):
            self.assertRegex(
                keyword_patterns,
                re.compile(rf"\b{re.escape(token)}\b"),
                f"Grammar patterns must match keyword/token '{token}'",
            )

    def test_highlights_interpolation_and_tags(self) -> None:
        # Beyond the minimum, the grammar should cover .iol's signature constructs.
        self.assertTrue(
            any("meta.interpolation" in s for s in self.scopes),
            "Grammar should scope {{...}} interpolations",
        )
        self.assertTrue(
            any("entity.name.tag" in s for s in self.scopes),
            "Grammar should scope tag names",
        )


class Issue45RepresentativeSampleTests(unittest.TestCase):
    def test_sample_fixture_exists(self) -> None:
        self.assertTrue(FIXTURE_PATH.is_file(), f"Missing sample fixture: {FIXTURE_PATH}")

    def test_sample_covers_comments_keywords_and_strings(self) -> None:
        text = FIXTURE_PATH.read_text(encoding="utf-8")
        # Comments
        self.assertIn("//", text, "Sample must include a line comment")
        # Strings (double-quoted)
        self.assertRegex(text, re.compile(r'"[^"\n]+"'), "Sample must include a double-quoted string")
        # Keywords / core constructs
        for token in ("import", "props", "#if", "#for", "state", "derived"):
            self.assertIn(token, text, f"Sample must include '{token}' to exercise highlighting")
        # Interpolation
        self.assertIn("{", text, "Sample must include interpolation braces")
        # Style/script facets
        self.assertIn("<style>", text)
        self.assertIn("<script>", text)

    def test_sample_uses_iol_extension(self) -> None:
        self.assertEqual(FIXTURE_PATH.suffix, ".iol")


class Issue45DocumentationTests(unittest.TestCase):
    def test_readme_documents_how_to_enable_grammar(self) -> None:
        self.assertTrue(README_PATH.is_file(), "README.md must exist")
        readme = README_PATH.read_text(encoding="utf-8")
        lower = readme.lower()
        # Must mention the grammar location / editor support.
        self.assertIn("iolite.tmlanguage.json", lower, "README must reference the grammar file")
        self.assertIn("editor", lower, "README must include editor/setup instructions")
        # Must give actionable setup guidance (VS Code is the documented path).
        self.assertIn("vs code", lower, "README must mention VS Code setup path")
        self.assertIn(".iol", readme, "README must mention the .iol extension")

    def test_readme_points_to_scope_name_or_grammar_contribution(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        # The instructions should be concrete enough to follow.
        self.assertTrue(
            "source.iolite" in readme or "contributes.grammars" in readme,
            "README should mention the scope name or grammar contribution mechanism",
        )


if __name__ == "__main__":
    unittest.main()
