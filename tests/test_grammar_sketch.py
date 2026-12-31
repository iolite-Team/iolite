"""Acceptance tests for the frozen grammar sketch (issue #19).

The deliverable is docs/GRAMMAR.md: a stable, documented syntax sketch
frozen at v0.1.0, complete enough for Phase 1 (lexer/parser) work to
implement against. No parser is implemented by this issue.

Run with: /usr/bin/python3 -m pytest -q
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAMMAR_PATH = REPO_ROOT / "docs" / "GRAMMAR.md"
SPEC_PATH = REPO_ROOT / "docs" / "SPEC.md"
README_PATH = REPO_ROOT / "README.md"
ROADMAP_PATH = REPO_ROOT / "docs" / "ROADMAP.md"
DESIGN_PATH = REPO_ROOT / "docs" / "design.md"

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
]


class GrammarSketchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = GRAMMAR_PATH.read_text(encoding="utf-8")

    def test_grammar_exists_and_is_substantial(self) -> None:
        self.assertTrue(GRAMMAR_PATH.is_file(), "docs/GRAMMAR.md must exist")
        self.assertGreater(len(self.text.splitlines()), 150)
        self.assertTrue(self.text.endswith("\n"))

    def test_freeze_status_and_version_recorded(self) -> None:
        self.assertIn("**Grammar version:** 0.1.0", self.text)
        self.assertIn("Frozen sketch", self.text)
        # Reviewer confirmation is the merge of the introducing change.
        self.assertIn("reviewer", self.text.lower())
        self.assertIn("no breaking changes to this syntax are expected", self.text)

    def test_review_recorded(self) -> None:
        # The issue's first acceptance criterion: the sketch is reviewed.
        self.assertIn("Review record", self.text)
        self.assertIn("stable for\nPhase 1 (lexer/parser) implementation", self.text)

    def test_review_record_dated_and_frozen(self) -> None:
        # Acceptance criterion #1: the sketch is reviewed and marked frozen;
        # the review record is dated and states the freeze decision for v0.1.0.
        self.assertIn("reviewed (2026-12-31) and marked frozen for v0.1.0", self.text)
        self.assertIn("no syntax change expected", self.text)

    def test_no_unfinished_syntax_decisions_block_implementation(self) -> None:
        # Acceptance criterion #2: the sketch is stable enough that a Phase 1
        # lexer/parser can be implemented against it without breaking changes,
        # so no unfinished markers (TBD/TODO/XXX/FIXME) may remain in it.
        for marker in ("TBD", "TODO", "XXX", "FIXME"):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, self.text)
        self.assertIn("No placeholder or open", self.text)
        self.assertIn("syntax decision remains for v0.1.0", self.text)
        self.assertIn("implemented against this document as", self.text)
        self.assertIn("without breaking changes", self.text)

    def test_freeze_scope_is_syntax_only_and_honest_about_gates(self) -> None:
        self.assertIn("syntax only", self.text)
        # Final freeze of semantics/runtime still gated by design §6/§9.
        self.assertIn("§6", self.text)
        self.assertIn("§9", self.text)

    def test_breaking_change_procedure_present(self) -> None:
        self.assertRegex(self.text, r"(?m)^## 13\. Freeze and change procedure")
        self.assertIn("version bump", self.text)
        self.assertIn("0.2.0", self.text)

    def test_all_grammar_sections_present(self) -> None:
        for heading in (
            "1. File structure",
            "2. Lexical rules",
            "3. Imports (module prologue)",
            "4. Props declaration",
            "5. Markup",
            "6. Components and slots",
            "7. Style facet",
            "8. Script facet and reactive declarations",
            "9. Worked examples",
            "10. Well-formedness constraints",
            "11. Not part of this grammar",
            "12. Deferred decisions",
            "13. Freeze and change procedure",
        ):
            with self.subTest(heading=heading):
                self.assertIn(f"## {heading}", self.text)

    def test_facet_order_frozen(self) -> None:
        self.assertIn(
            "import_decl* props_decl? markup? style_facet? script_facet?",
            self.text,
        )
        for kind in ("markup module", "utility module", "style-only"):
            with self.subTest(module_kind=kind):
                self.assertIn(kind, self.text)

    def test_core_ebnf_productions_present(self) -> None:
        for production in (
            "module       ::=",
            "import_decl   ::=",
            "props_decl ::=",
            "element     ::=",
            "attribute   ::=",
            "inline_content ::=",
            "interpolation  ::=",
            "style_facet ::=",
            "script_facet ::=",
        ):
            with self.subTest(production=production.strip()):
                self.assertIn(production, self.text)

    def test_block_and_node_productions_defined(self) -> None:
        # block and node are referenced by element (§5.2) and
        # markup (§1) but must be explicit productions so a Phase 1
        # implementer can build against them without guessing.
        for production in (
            "block   ::= node+",
            "node    ::= element | directive | text_line",
            "directive ::=",
            "text_line ::=",
        ):
            with self.subTest(production=production.strip()):
                self.assertIn(production, self.text)

    def test_import_forms_and_facet_selector(self) -> None:
        self.assertIn('"import" import_clause "from" string', self.text)
        self.assertIn("#js", self.text)
        self.assertIn("#css", self.text)
        # Namespace imports are explicitly out of the frozen sketch.
        self.assertRegex(self.text, r"no namespace")

    def test_markup_constructs_defined(self) -> None:
        for directive in ('"#if"', '"#else"', '"#for"', '"#html"'):
            with self.subTest(directive=directive):
                self.assertIn(directive, self.text)
        self.assertIn("key={expr}", self.text)
        self.assertIn("ref={identifier}", self.text)
        self.assertIn("<slot>", self.text)
        self.assertIn('slot="name"', self.text)
        self.assertIn('"..."', self.text)  # spread attribute

    def test_lexical_rules_defined(self) -> None:
        self.assertIn("spaces only", self.text)  # indentation
        self.assertIn("a tab in leading indentation is an error", self.text)
        self.assertIn("//", self.text)  # comments
        self.assertIn("Brace matching", self.text)
        # The scanner rule must cover the arrow-inside-braces case.
        self.assertIn("onclick={() => count++}", self.text)

    def test_reactive_declaration_forms_defined(self) -> None:
        self.assertRegex(self.text, r'"let"\s+identifier "=" "state"')
        self.assertRegex(self.text, r'"const" identifier "=" "derived"')
        self.assertRegex(self.text, r'"const" identifier "=" "ref"')
        self.assertRegex(self.text, r'"effect" "\(" js_expression "\)"')

    def test_worked_examples_use_frozen_syntax(self) -> None:
        # Counter: props, handlers, state, facets.
        self.assertIn('<button onclick={() => count++}>+1', self.text)
        self.assertIn("let count = state(0)", self.text)
        # Loop with key + named slot assignment.
        self.assertIn("#for item, idx in items", self.text)
        self.assertIn("key={item.id}", self.text)
        self.assertIn('<span slot="label">{item.text}', self.text)
        # Conditional with canonical else.
        self.assertIn("#if items.length == 0", self.text)
        self.assertIn("#else\n", self.text)
        # Utility/shared-store example.
        self.assertIn("export let count = state(0)", self.text)
        self.assertIn("export const doubled = derived(() => count * 2)", self.text)

    def test_superseded_sketch_forms_excluded(self) -> None:
        section = self.text.split("## 11. Not part of this grammar")[1]
        section = section.split("## 12.")[0]
        for excluded in ('app "', "->", "@variable", "/>", "#else if"):
            with self.subTest(excluded=excluded):
                self.assertIn(excluded, section)

    def test_patch_clarifications_present(self) -> None:
        # Non-breaking wording clarifications (§13: no version bump):
        # they pin choices a Phase 1 implementer would otherwise guess.
        for phrase in (
            "Whole-line `//` comments are trivia anywhere",
            "including newlines inside the import-clause braces",
            "requires at least one prop",  # §4 / §13 amendment entry
            "a bare `props` line is",
            "may begin immediately after the `>`",
            "including\nan interpolation-only line beginning with `{`",
            "is a parse error (no guessed directives)",
            "`ref` takes no `export`",
            "explicit `block`/`node` productions",
            "no version bump",
        ):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(phrase, self.text)

    def test_no_secrets_in_grammar(self) -> None:
        for pattern in SECRET_PATTERNS:
            with self.subTest(pattern=pattern.pattern):
                self.assertIsNone(pattern.search(self.text))


class CrossDocumentConsistencyTests(unittest.TestCase):
    def test_spec_points_at_frozen_grammar(self) -> None:
        spec = SPEC_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/GRAMMAR.md", spec)
        self.assertNotIn("No grammar is frozen yet", spec)

    def test_readme_example_uses_frozen_syntax(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/GRAMMAR.md", readme)
        self.assertIn("let count = state(0)", readme)
        self.assertNotIn('app "Counter"', readme)

    def test_design_agrees_sketch_is_frozen(self) -> None:
        # The design's pre-freeze status is about the *final* freeze
        # (§6/§9 gates); it must not contradict the checked roadmap item
        # by still calling the grammar sketch unchecked/unfrozen.
        design = DESIGN_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/GRAMMAR.md", design)
        self.assertIn("sole exception", design)
        self.assertNotIn("still unchecked", design)
        self.assertNotIn("## 5. Language surface (not frozen)", design)

    def test_spec_open_questions_marked_historical(self) -> None:
        spec = SPEC_PATH.read_text(encoding="utf-8")
        self.assertIn("historical questions as first posed", spec)

    def test_roadmap_item_checked(self) -> None:
        roadmap = ROADMAP_PATH.read_text(encoding="utf-8")
        self.assertRegex(
            roadmap, r"(?m)^- \[x\] Grammar sketch frozen enough to implement against"
        )


if __name__ == "__main__":
    unittest.main()
