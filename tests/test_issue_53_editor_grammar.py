"""Acceptance tests for issue #53: Add editor grammar for .iol syntax highlighting.

Acceptance criteria (from the issue):
- A syntax highlighting grammar for the `.iol` language is added to the repository.
- The grammar is associated with the `.iol` file extension so highlighting activates automatically.
- Core `.iol` language constructs are tokenized and displayed with distinct syntax highlighting (not rendered as plain text).
- Documentation includes instructions for installing or enabling the grammar in a supported editor.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAMMAR_PATH = REPO_ROOT / "editors" / "iolite.tmLanguage.json"
LANG_CONFIG_PATH = REPO_ROOT / "editors" / "language-configuration.json"
PACKAGE_PATH = REPO_ROOT / "editors" / "package.json"
FIXTURE_PATH = REPO_ROOT / "editors" / "fixtures" / "sample.iol"
README_PATH = REPO_ROOT / "README.md"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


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


def collect_pattern_strings(obj: object) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for key in ("match", "begin", "end"):
            val = obj.get(key)
            if isinstance(val, str):
                out.append(val)
        for value in obj.values():
            out.extend(collect_pattern_strings(value))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(collect_pattern_strings(item))
    return out


def has_scope(scopes: set[str], needle: str) -> bool:
    return any(s == needle or s.startswith(needle + ".") or needle in s for s in scopes)


class Issue53GrammarAddedTests(unittest.TestCase):
    def test_grammar_file_exists_and_is_textmate_json(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), "A .iol syntax highlighting grammar must be added to the repository")
        grammar = load_json(GRAMMAR_PATH)
        self.assertEqual(grammar.get("scopeName"), "source.iolite")
        self.assertEqual(grammar.get("name"), "Iolite")
        self.assertIsInstance(grammar.get("patterns"), list)
        self.assertGreater(len(grammar["patterns"]), 0)
        self.assertIsInstance(grammar.get("repository"), dict)
        self.assertGreater(len(grammar["repository"]), 0)

    def test_grammar_associated_with_iol_extension(self) -> None:
        grammar = load_json(GRAMMAR_PATH)
        file_types = grammar.get("fileTypes", [])
        self.assertIn("iol", file_types, "Grammar must declare the .iol file type")

        package = load_json(PACKAGE_PATH)
        languages = package.get("contributes", {}).get("languages", [])
        iolite_lang = next((l for l in languages if l.get("id") == "iolite"), None)
        self.assertIsNotNone(iolite_lang, "VS Code manifest must contribute the iolite language")
        self.assertIn(".iol", iolite_lang.get("extensions", []), "iolite language must be mapped to .iol")
        self.assertEqual(iolite_lang.get("configuration"), "./language-configuration.json")

        grammars = package.get("contributes", {}).get("grammars", [])
        iolite_grammar = next((g for g in grammars if g.get("language") == "iolite"), None)
        self.assertIsNotNone(iolite_grammar, "VS Code manifest must contribute the iolite grammar")
        self.assertEqual(iolite_grammar.get("scopeName"), "source.iolite")
        self.assertEqual(iolite_grammar.get("path"), "./iolite.tmLanguage.json")

        self.assertTrue(LANG_CONFIG_PATH.is_file(), "Language configuration should exist for editor integration")


class Issue53CoreConstructsTokenizedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.grammar = load_json(GRAMMAR_PATH)
        cls.scopes = collect_scope_names(cls.grammar)
        cls.patterns = "\n".join(collect_pattern_strings(cls.grammar))

    def test_core_constructs_have_distinct_scopes_not_plain_text(self) -> None:
        # The grammar must assign distinct scopes to core .iol constructs so
        # editors render syntax highlighting rather than plain text.
        required_scope_groups = {
            "comment": ["comment.line.double-slash.iolite"],
            "string": ["string.quoted.double.iolite"],
            "keyword/control": ["keyword.control.import.iolite", "keyword.control.directive.iolite", "keyword.declaration.props.iolite"],
            "tag": ["entity.name.tag.html.iolite", "entity.name.tag.component.iolite"],
            "attribute": ["entity.other.attribute-name.iolite"],
            "interpolation": ["meta.interpolation.iolite"],
            "style facet": ["meta.facet.style.iolite"],
            "script facet": ["meta.facet.script.iolite"],
        }
        for label, candidates in required_scope_groups.items():
            self.assertTrue(
                any(has_scope(self.scopes, c) for c in candidates),
                f"Grammar must define a scope for {label} (expected one of {candidates})",
            )

    def test_primary_v010_constructs_are_matched(self) -> None:
        # Core constructs from docs/GRAMMAR.md v0.1.0.
        for token in ("import", "from", "props", "if", "else", "for", "html", "state", "derived"):
            self.assertRegex(
                self.patterns,
                re.compile(rf"\b{re.escape(token)}\b"),
                f"Grammar must recognize '{token}'",
            )
        # Directive markers / facets / interpolation.
        for marker in ("#if", "#for", "#html", "#else"):
            self.assertIn(marker, self.patterns, f"Grammar must recognize directive marker '{marker}'")
        # Facet delimiters must be recognized.
        self.assertIn("style", self.patterns)
        self.assertIn("script", self.patterns)
        self.assertTrue(has_scope(self.scopes, "punctuation.section.interpolation.begin.iolite"))
        self.assertTrue(has_scope(self.scopes, "punctuation.section.interpolation.end.iolite"))

    def test_fixture_exercises_core_constructs(self) -> None:
        self.assertTrue(FIXTURE_PATH.is_file(), "A representative .iol fixture should exist")
        fixture = FIXTURE_PATH.read_text(encoding="utf-8")
        # Representative constructs that should be highlighted, not plain text.
        for snippet in ("import ", "props ", "<h1", "{title}", "#if ", "#for ", "#html ", "<style>", "<script>", "//"):
            self.assertIn(snippet, fixture, f"Fixture should exercise '{snippet.strip()}'")


class Issue53DocumentationTests(unittest.TestCase):
    def test_readme_includes_enable_install_instructions(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8").lower()
        # Must mention the grammar and .iol association.
        self.assertIn("iolite.tmlanguage.json", readme)
        self.assertIn(".iol", readme)
        # Must include instructions for enabling/installing in a supported editor.
        self.assertTrue(
            "extensiondevelopmentpath" in readme or "extensions folder" in readme or "install" in readme,
            "README must include instructions for installing or enabling the grammar in a supported editor",
        )
        # Name the supported editor/context explicitly.
        self.assertIn("vs code", readme)


if __name__ == "__main__":
    unittest.main()
