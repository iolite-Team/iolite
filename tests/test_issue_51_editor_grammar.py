"""Acceptance tests for issue #51: Add editor grammar for .iol syntax highlighting.

Maps to the issue acceptance criteria:
- An editor grammar for `.iol` files is added.
- Opening a `.iol` file in the supported editor applies syntax highlighting using the grammar.
- The grammar is included in the repository's editor/language support so it can be used for `.iol` files.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EDITORS_DIR = REPO_ROOT / "editors"
GRAMMAR_PATH = EDITORS_DIR / "iolite.tmLanguage.json"
PACKAGE_PATH = EDITORS_DIR / "package.json"
LANGCONFIG_PATH = EDITORS_DIR / "language-configuration.json"
FIXTURE_PATH = EDITORS_DIR / "fixtures" / "sample.iol"
README_PATH = REPO_ROOT / "README.md"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Issue51GrammarAddedTests(unittest.TestCase):
    def test_textmate_grammar_exists_for_iol_files(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), f"Missing grammar: {GRAMMAR_PATH}")
        grammar = load_json(GRAMMAR_PATH)
        self.assertEqual(grammar.get("scopeName"), "source.iolite")
        self.assertEqual(grammar.get("name"), "Iolite")
        self.assertIn("iol", grammar.get("fileTypes", []))
        self.assertIsInstance(grammar.get("patterns"), list)
        self.assertGreater(len(grammar["patterns"]), 0)
        self.assertIsInstance(grammar.get("repository"), dict)
        self.assertGreater(len(grammar["repository"]), 0)

    def test_grammar_covers_primary_v010_constructs(self) -> None:
        grammar = load_json(GRAMMAR_PATH)
        repo = grammar["repository"]
        # Core construct buckets required for useful highlighting.
        for key in ("comment", "styleFacet", "scriptFacet", "import", "props", "directive", "tag", "interpolation"):
            self.assertIn(key, repo, f"grammar repository missing '{key}' rules")

        # Must not encode syntax outside the frozen v0.1.0 sketch.
        serialized = json.dumps(grammar)
        for banned in ("#else if", "entity.name.tag.closing", "meta.tag.self-closing"):
            self.assertNotIn(banned, serialized)


class Issue51EditorLanguageSupportTests(unittest.TestCase):
    def test_vscode_extension_manifest_maps_iol_extension_to_grammar(self) -> None:
        self.assertTrue(PACKAGE_PATH.is_file(), f"Missing editor manifest: {PACKAGE_PATH}")
        package = load_json(PACKAGE_PATH)

        languages = package.get("contributes", {}).get("languages", [])
        iolite_langs = [lang for lang in languages if lang.get("id") == "iolite"]
        self.assertTrue(iolite_langs, "package.json must contribute the 'iolite' language")
        lang = iolite_langs[0]
        self.assertIn(".iol", lang.get("extensions", []), "language must be mapped to .iol")
        config = lang.get("configuration")
        self.assertIsInstance(config, str)
        self.assertTrue((EDITORS_DIR / config).is_file(), f"language configuration missing: {config}")

        grammars = package.get("contributes", {}).get("grammars", [])
        iolite_grammars = [g for g in grammars if g.get("language") == "iolite"]
        self.assertTrue(iolite_grammars, "package.json must contribute a grammar for 'iolite'")
        gram = iolite_grammars[0]
        self.assertEqual(gram.get("scopeName"), "source.iolite")
        grammar_path = gram.get("path")
        self.assertIsInstance(grammar_path, str)
        # The referenced grammar file must exist so the editor can load it.
        resolved = (EDITORS_DIR / grammar_path).resolve()
        self.assertTrue(resolved.is_file(), f"grammar path in manifest does not exist: {grammar_path}")
        self.assertEqual(resolved, GRAMMAR_PATH.resolve())

    def test_language_configuration_supports_iol_comments(self) -> None:
        self.assertTrue(LANGCONFIG_PATH.is_file(), f"Missing language configuration: {LANGCONFIG_PATH}")
        config = load_json(LANGCONFIG_PATH)
        self.assertEqual(config.get("comments", {}).get("lineComment"), "//")
        block = config.get("comments", {}).get("blockComment")
        self.assertEqual(block, ["/*", "*/"])


class Issue51UsableHighlightingSupportTests(unittest.TestCase):
    def test_representative_iol_fixture_exists_for_editor_use(self) -> None:
        self.assertTrue(FIXTURE_PATH.is_file(), f"Missing sample .iol fixture: {FIXTURE_PATH}")
        self.assertEqual(FIXTURE_PATH.suffix, ".iol")
        text = FIXTURE_PATH.read_text(encoding="utf-8")
        # Representative constructs that should be highlighted (not plain text).
        for needle in ("<style>", "<script>", "props ", "#if ", "#for ", "#html ", "//", "{title}", "import "):
            self.assertIn(needle, text, f"fixture missing representative construct: {needle}")

    def test_readme_documents_how_to_enable_editor_support(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        lower = readme.lower()
        self.assertIn("editors/iolite.tmlanguage.json", lower)
        self.assertIn("editors/package.json", lower)
        self.assertIn(".iol", readme)
        self.assertIn("vs code", lower)
        self.assertIn("syntax highlighting", lower)


if __name__ == "__main__":
    unittest.main()
