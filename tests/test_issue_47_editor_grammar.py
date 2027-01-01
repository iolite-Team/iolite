"""Acceptance tests for issue #47: Add editor syntax highlighting grammar for .iol files.

Maps to the issue acceptance criteria:
- A syntax highlighting grammar for `.iol` files is added to the repository.
- The grammar is mapped to the `.iol` file extension.
- A `.iol` file displays syntax highlighting (not plain text only) when opened
  with the grammar enabled.
- The grammar highlights the primary syntax constructs used in `.iol` source files.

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
    found: set[str] = set()
    if isinstance(obj, dict):
        for key in ("name", "contentName"):
            val = obj.get(key)
            if isinstance(val, str):
                found.add(val)
        for value in obj.values():
            found.update(collect_scope_names(value))
    elif isinstance(obj, list):
        for item in obj:
            found.update(collect_scope_names(item))
    return found


def collect_patterns(obj: object) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for key in ("match", "begin", "end"):
            val = obj.get(key)
            if isinstance(val, str):
                out.append(val)
        for value in obj.values():
            out.extend(collect_patterns(value))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(collect_patterns(item))
    return out


def has_scope_prefix(scopes: set[str], prefix: str) -> bool:
    return any(s == prefix or s.startswith(prefix + ".") or prefix in s for s in scopes)


class Issue47GrammarPresenceTests(unittest.TestCase):
    def test_grammar_file_added_to_repository(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), f"Missing grammar file: {GRAMMAR_PATH}")
        grammar = load_grammar()
        self.assertEqual(grammar.get("scopeName"), "source.iolite")
        self.assertIsInstance(grammar.get("patterns"), list)
        self.assertIsInstance(grammar.get("repository"), dict)
        self.assertGreater(len(grammar["repository"]), 0)

    def test_grammar_mapped_to_iol_extension(self) -> None:
        grammar = load_grammar()
        self.assertIn("iol", grammar.get("fileTypes", []))
        # Also confirm the representative fixture uses the mapped extension.
        self.assertTrue(FIXTURE_PATH.is_file(), f"Missing .iol fixture: {FIXTURE_PATH}")
        self.assertEqual(FIXTURE_PATH.suffix, ".iol")


class Issue47HighlightingCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.grammar = load_grammar()
        cls.scopes = collect_scope_names(cls.grammar)
        cls.pattern_text = "\n".join(collect_patterns(cls.grammar))
        cls.fixture = FIXTURE_PATH.read_text(encoding="utf-8")

    def test_fixture_is_not_plain_text_only_when_grammar_enabled(self) -> None:
        # The grammar must assign scopes to real .iol constructs. As a concrete
        # proxy for "displays syntax highlighting", verify the grammar declares
        # scopes for multiple distinct construct categories and the fixture
        # exercises them.
        required_scope_prefixes = [
            "comment",
            "string",
            "keyword",
            "entity.name.tag",
            "meta.interpolation",
        ]
        for prefix in required_scope_prefixes:
            self.assertTrue(
                has_scope_prefix(self.scopes, prefix),
                f"Grammar must define scopes for '{prefix}' so .iol is not plain text",
            )
        # Fixture must contain representative constructs (not empty/plain).
        self.assertIn("<h1", self.fixture)
        self.assertIn("{", self.fixture)
        self.assertIn("//", self.fixture)
        self.assertIn('"', self.fixture)

    def test_highlights_primary_iol_constructs(self) -> None:
        # Primary constructs from docs/GRAMMAR.md v0.1.0: imports, props, markup
        # tags (html + component), attributes, directives (#if/#else/#for/#html),
        # interpolation, comments, strings, and style/script facets.
        for token in ("import", "from", "props", "if", "for", "html", "else", "state", "derived"):
            self.assertRegex(
                self.pattern_text,
                re.compile(rf"\b{re.escape(token)}\b"),
                f"Grammar must match primary construct/token '{token}'",
            )

        # Directive markers.
        self.assertIn("#if", self.pattern_text)
        self.assertIn("#for", self.pattern_text)
        self.assertIn("#html", self.pattern_text)
        self.assertIn("#else", self.pattern_text)

        # Facets.
        self.assertRegex(self.pattern_text, re.compile(r"\bstyle\b"))
        self.assertRegex(self.pattern_text, re.compile(r"\bscript\b"))

        # Tag/attribute/interpolation scope categories.
        self.assertTrue(has_scope_prefix(self.scopes, "entity.name.tag.html.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "entity.name.tag.component.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "entity.other.attribute-name.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "meta.interpolation.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "meta.facet.style.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "meta.facet.script.iolite"))

        # Comments and strings.
        self.assertTrue(has_scope_prefix(self.scopes, "comment.line.double-slash.iolite"))
        self.assertTrue(has_scope_prefix(self.scopes, "string.quoted.double.iolite"))

    def test_readme_documents_editor_grammar_enablement(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertIn("editors/iolite.tmLanguage.json", readme)
        self.assertIn("source.iolite", readme)
        self.assertIn(".iol", readme)


if __name__ == "__main__":
    unittest.main()
