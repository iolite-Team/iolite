"""Acceptance tests for issue #55: Add editor grammar for .iol syntax highlighting.

Issue: https://github.com/iolite-Team/iolite/issues/55
Roadmap backlog item: "Editor grammar (syntax highlighting) for .iol files."

Acceptance criteria:
- A syntax highlighting grammar for `.iol` files is added to the project.
- Files with the `.iol` extension are recognized and associated with the grammar.
- Opening a `.iol` file applies the grammar and displays syntax-highlighted content.

These tests verify the in-repo artifacts that make editor syntax highlighting
work (TextMate grammar, VS Code language association/manifest, language
configuration, and a representative .iol fixture). "Opening a .iol file applies
the grammar" is satisfied by the VS Code extension manifest mapping the .iol
extension to the iolite language/scope; README documents how to load it.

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


class Issue55GrammarAddedTests(unittest.TestCase):
    def test_syntax_highlighting_grammar_added_for_iol(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), "A syntax highlighting grammar for .iol files must be added")
        grammar = load_json(GRAMMAR_PATH)
        self.assertEqual(grammar.get("name"), "Iolite")
        self.assertEqual(grammar.get("scopeName"), "source.iolite")
        self.assertIsInstance(grammar.get("patterns"), list)
        self.assertGreater(len(grammar["patterns"]), 0)
        self.assertIsInstance(grammar.get("repository"), dict)
        self.assertGreater(len(grammar["repository"]), 0)

    def test_iol_extension_recognized_and_associated(self) -> None:
        # Grammar declares the .iol file type.
        grammar = load_json(GRAMMAR_PATH)
        self.assertIn("iol", grammar.get("fileTypes", []))

        # VS Code/editor manifest maps .iol -> iolite language -> this grammar.
        package = load_json(PACKAGE_PATH)
        languages = package.get("contributes", {}).get("languages", [])
        iolite_lang = next((l for l in languages if l.get("id") == "iolite"), None)
        self.assertIsNotNone(iolite_lang, "Manifest must contribute the iolite language")
        self.assertIn(".iol", iolite_lang.get("extensions", []))
        self.assertEqual(iolite_lang.get("configuration"), "./language-configuration.json")

        grammars = package.get("contributes", {}).get("grammars", [])
        iolite_grammar = next((g for g in grammars if g.get("language") == "iolite"), None)
        self.assertIsNotNone(iolite_grammar, "Manifest must contribute the iolite grammar")
        self.assertEqual(iolite_grammar.get("scopeName"), "source.iolite")
        self.assertEqual(iolite_grammar.get("path"), "./iolite.tmLanguage.json")

        self.assertTrue(LANG_CONFIG_PATH.is_file(), "Language configuration must exist")

    def test_opening_iol_applies_grammar_has_highlighted_content(self) -> None:
        # A representative .iol file exists and contains core constructs that the
        # grammar tokenizes with distinct scopes (so opening it shows highlighting,
        # not plain text). The VS Code manifest wires .iol -> this grammar.
        self.assertTrue(FIXTURE_PATH.is_file(), "A representative .iol file should exist")
        fixture = FIXTURE_PATH.read_text(encoding="utf-8")
        for snippet in ("import ", "props ", "<h1", "{title}", "#if ", "#for ", "<style>", "<script>", "//"):
            self.assertIn(snippet, fixture, f"Fixture should contain '{snippet.strip()}'")

        grammar = load_json(GRAMMAR_PATH)
        scopes = collect_scope_names(grammar)
        patterns = "\n".join(collect_pattern_strings(grammar))

        # Core constructs must have distinct syntax scopes (not plain text).
        required = [
            "comment.line.double-slash.iolite",
            "string.quoted.double.iolite",
            "keyword.control.import.iolite",
            "keyword.declaration.props.iolite",
            "entity.name.tag.html.iolite",
            "entity.other.attribute-name.iolite",
            "meta.interpolation.iolite",
            "meta.facet.style.iolite",
            "meta.facet.script.iolite",
        ]
        for scope in required:
            self.assertTrue(has_scope(scopes, scope), f"Grammar must define scope '{scope}'")

        # Grammar must recognize key v0.1.0 tokens.
        for token in ("import", "from", "props", "if", "else", "for", "html", "state", "derived"):
            self.assertRegex(patterns, re.compile(rf"\b{re.escape(token)}\b"))


class Issue55DocsAndRoadmapTests(unittest.TestCase):
    def test_readme_documents_how_to_enable_grammar(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8").lower()
        self.assertIn(".iol", readme)
        self.assertIn("iolite.tmlanguage.json", readme)
        self.assertIn("vs code", readme)
        self.assertTrue(
            "extensiondevelopmentpath" in readme or "extensions folder" in readme or "install" in readme,
            "README must explain how to install/enable the grammar in a supported editor",
        )

    def test_roadmap_marks_editor_grammar_done(self) -> None:
        # This issue is the roadmap backlog item; completing it should be reflected.
        roadmap = (REPO_ROOT / "docs" / "ROADMAP.md").read_text(encoding="utf-8")
        self.assertRegex(
            roadmap,
            re.compile(r"- \[x\] Editor grammar \(syntax highlighting\) for `\.iol` files", re.IGNORECASE),
            "ROADMAP.md should mark the .iol editor grammar item as complete",
        )


if __name__ == "__main__":
    unittest.main()
