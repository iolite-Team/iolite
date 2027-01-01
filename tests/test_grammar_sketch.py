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
DESIGN_PATH = REPO_ROOT / "docs" / "design.md"
README_PATH = REPO_ROOT / "README.md"
ROADMAP_PATH = REPO_ROOT / "docs" / "ROADMAP.md"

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
            "14. Grammar production index",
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

    def test_production_index_consolidates_all_productions(self) -> None:
        # §14: a Phase 1 implementer should find every core production
        # in one consolidated index, not scattered across sections.
        index = self.text.split("## 14. Grammar production index")[1]
        for production in (
            "module       ::= import_decl* props_decl? markup? style_facet? script_facet?",
            "import_decl   ::= \"import\" string [\";\"]",
            "import_clause ::= identifier",
            "import_spec   ::= identifier [\"as\" identifier]",
            "props_decl   ::= \"props\" prop (\",\" prop)*",
            "prop         ::= identifier [\"=\" js_expression]",
            "markup       ::= node+",
            "block        ::= node+",
            "node         ::= element | directive | text_line",
            "element      ::= \"<\" tag_name attribute* \">\" [inline_content] [block]",
            "attribute    ::= attr_name",
            "directive    ::= \"#if\" js_expression block [\"#else\" block]",
            "style_facet  ::= \"<style>\" raw_css \"</style>\"",
            "script_facet ::= \"<script>\" raw_js \"</script>\"",
        ):
            with self.subTest(production=production[:30]):
                self.assertIn(production, index)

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

    def test_facet_closer_whitespace_and_eof_defined(self) -> None:
        # §7/§8 delimiting must be implementable without guessing:
        # the closer tolerates trailing spaces like the opener, and a
        # missing closer is an error, not silent EOF-as-content.
        self.assertIn(
            "(optional leading indentation and\ntrailing spaces)", self.text
        )
        self.assertIn(
            "End of file before the closer is a\nparse error", self.text
        )

    def test_mixed_content_block_form_defined(self) -> None:
        # §5.4: text beside child elements is written in block form,
        # with a normative §9 example — a parser must not accept (or
        # invent) a one-line mixture.
        self.assertIn("Mixed content — text standing beside child elements", self.text)
        self.assertIn("stripped of its indentation and trailing spaces", self.text)
        self.assertIn("<p>\n  Hello\n  <b>world\n  !\n", self.text)

    def test_w8_host_rejections_listed(self) -> None:
        self.assertRegex(self.text, r"\*\*W8\*\* Script-facet host rejections")
        for rejected in ("top-level `await`", "dynamic `import()`", "`import.meta`"):
            with self.subTest(rejected=rejected):
                self.assertIn(rejected, self.text)

    def test_clarified_production_readings_pinned(self) -> None:
        # §5.2: the ASCII production, not the JS-identifier gloss, is
        # normative for component names.
        self.assertIn("ASCII identifier shape", self.text)
        self.assertIn("the\n                                                 production is normative", self.text)
        # §8: only the state/derived productions may carry `export`.
        self.assertIn("The `ref` and `effect` forms take no", self.text)
        # §4: a prop default ends at a depth-0 comma or the newline.
        self.assertIn(
            "A default expression runs to the next comma at bracket depth 0",
            self.text,
        )
        # §1: the worked examples live in §9, not §11.
        self.assertIn("AI-minimal profile (§9 examples)", self.text)

    def test_no_secrets_in_grammar(self) -> None:
        for pattern in SECRET_PATTERNS:
            with self.subTest(pattern=pattern.pattern):
                self.assertIsNone(pattern.search(self.text))


class ExampleConformanceTests(unittest.TestCase):
    """The examples/ .iol fixtures are the worked programs for the frozen
    sketch (issue #19; design §9 benchmarks). A Phase 1 lexer/parser must
    accept them as written, so they are locked to the frozen grammar here:
    if a fixture stops conforming, the grammar and examples are out of sync
    and the v0.1.0 freeze is broken."""

    @classmethod
    def setUpClass(cls):
        cls.examples = sorted((REPO_ROOT / "examples").rglob("*.iol"))

    def test_examples_exist(self) -> None:
        self.assertGreater(len(self.examples), 0, "examples/ must ship .iol fixtures")

    def test_every_example_decodes_as_utf8(self) -> None:
        # §2: UTF-8 (one optional leading BOM is stripped).
        for path in self.examples:
            with self.subTest(path=path):
                path.read_text(encoding="utf-8")

    def test_no_tabs_in_leading_indentation(self) -> None:
        # §2: leading whitespace of a markup line is spaces only.
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                with self.subTest(path=path, line=lineno):
                    leading = re.match(r"[ \t]*", line).group(0)
                    self.assertNotIn("\t", leading)

    def test_element_tag_names_conform(self) -> None:
        # §5.2: html_name = [a-z][A-Za-z0-9_.:-]*, component_name =
        # [A-Z][A-Za-z0-9_$]*. Closing tags exist only for facets (§11),
        # and </...> never opens a match here because "/" is not a letter.
        html = re.compile(r"[a-z][A-Za-z0-9_.:-]*")
        component = re.compile(r"[A-Z][A-Za-z0-9_$]*")
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                for match in re.finditer(r"<([A-Za-z][A-Za-z0-9_$.:-]*)\b", line):
                    with self.subTest(path=path, line=lineno, tag=match.group(1)):
                        self.assertTrue(
                            html.fullmatch(match.group(1))
                            or component.fullmatch(match.group(1)),
                            f"non-conforming tag name {match.group(1)!r}",
                        )

    def test_attribute_names_conform(self) -> None:
        # §5.3: attr_name = [A-Za-z_][A-Za-z0-9_.:-]*
        attr = re.compile(r"([^\s=]+)\s*=")
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                stripped = line.lstrip(" ")
                if not stripped.startswith("<"):
                    continue
                lt = line.index("<")
                gt = line.find(">", lt)
                if gt == -1:
                    continue
                tag_part = line[lt : gt + 1]
                # Attribute names live before the first {expr} value; the
                # host expression inside {…} is not attribute syntax.
                head = tag_part.split("{", 1)[0]
                for match in re.finditer(attr, head):
                    with self.subTest(path=path, line=lineno, attr=match.group(1)):
                        self.assertTrue(
                            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", match.group(1)),
                            f"non-conforming attribute name {match.group(1)!r}",
                        )

    def test_directives_are_only_four_forms(self) -> None:
        # §5.5: a block line beginning with # that is none of #if/#else/
        # #for/#html is a parse error (no guessed directives).
        directive = re.compile(r"#(if|else|for|html)\b")
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                stripped = line.lstrip(" ")
                if not stripped.startswith("#"):
                    continue
                with self.subTest(path=path, line=lineno):
                    self.assertIsNotNone(
                        directive.match(stripped),
                        f"unknown directive {stripped.split()[0]!r}",
                    )

    def test_if_else_and_for_have_indented_blocks(self) -> None:
        # §5.1/§5.5: #if/#else/#for require a non-empty child block, i.e.
        # the next non-blank, non-comment line is indented deeper.
        for path in self.examples:
            lines = path.read_text(encoding="utf-8").splitlines()
            for lineno, line in enumerate(lines, 1):
                stripped = line.lstrip(" ")
                if not re.match(r"#(if|else|for)\b", stripped):
                    continue
                depth = len(line) - len(stripped)
                found = False
                for later in lines[lineno:]:
                    later_stripped = later.lstrip(" ")
                    if not later_stripped or later_stripped.startswith("//"):
                        continue
                    found = (len(later) - len(later_stripped)) > depth
                    break
                with self.subTest(path=path, line=lineno):
                    self.assertTrue(
                        found,
                        f"{stripped.split()[0]} at {path}:{lineno} has no indented block",
                    )

    def test_props_declares_at_least_one_prop(self) -> None:
        # §4 / §13: a bare `props` line is a parse error; at least one
        # prop is required — omit the declaration instead.
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                stripped = line.lstrip(" ")
                if stripped.startswith("props") and (
                    stripped == "props" or stripped.startswith("props ")
                ):
                    with self.subTest(path=path, line=lineno):
                        self.assertNotEqual(stripped, "props")

    def test_no_excluded_superseded_constructs(self) -> None:
        # §11: parsers must reject these and the formatter never emits them.
        excluded = ("/>", 'app "', "@", "->", "#else if", "import *")
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                for token in excluded:
                    with self.subTest(path=path, line=lineno, token=token):
                        self.assertNotIn(token, line)
        # Markup closing tags exist only for the style/script facets (§11).
        closer = re.compile(r"<\s*/\s*([A-Za-z][A-Za-z0-9_$.:-]*)\s*>")
        for path in self.examples:
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                for match in closer.finditer(line):
                    with self.subTest(path=path, line=lineno, tag=match.group(1)):
                        self.assertIn(match.group(1), ("style", "script"))

    def test_facet_order_is_frozen(self) -> None:
        # §1 / §D8: imports, props?, markup, style?, script?
        for path in self.examples:
            lines = path.read_text(encoding="utf-8").splitlines()
            flat = [ln.strip() for ln in lines]
            import_lines = [i for i, ln in enumerate(flat) if ln.startswith("import ")]
            props_line = next(
                (i for i, ln in enumerate(flat) if ln.startswith("props ")), None
            )
            style_open = next(
                (i for i, ln in enumerate(flat) if ln == "<style>"), None
            )
            script_open = next(
                (i for i, ln in enumerate(flat) if ln == "<script>"), None
            )
            markup_start = next(
                i
                for i, ln in enumerate(flat)
                if ln.startswith("<")
                and ln not in ("<style>", "</style>", "<script>", "</script>")
            )
            with self.subTest(path=path):
                for i in import_lines:
                    if props_line is not None:
                        self.assertLess(i, props_line)
                    self.assertLess(i, markup_start)
                if props_line is not None:
                    self.assertLess(props_line, markup_start)
                    if style_open is not None:
                        self.assertLess(props_line, style_open)
                    if script_open is not None:
                        self.assertLess(props_line, script_open)
                if style_open is not None:
                    self.assertLess(markup_start, style_open)
                if script_open is not None:
                    self.assertLess(markup_start, script_open)
                if style_open is not None and script_open is not None:
                    self.assertLess(style_open, script_open)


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
        # design.md distinguishes the frozen v0.1.0 sketch (the sole
        # exception, issue #19) from the still-pending final freeze
        # (§6/§9 gates); it must not contradict the checked roadmap item
        # by still calling the grammar sketch unchecked/unfrozen, or by
        # listing superseded spellings (`app`, undecided delimiter) as
        # current surface.
        design = DESIGN_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/GRAMMAR.md", design)
        self.assertIn("sketch* is frozen at v0.1.0", design)
        self.assertIn("the roadmap item is checked", design)
        self.assertIn("sole exception", design)
        self.assertNotIn("still unchecked", design)
        self.assertNotIn("is still unchecked", design)
        self.assertNotIn("## 5. Language surface (not frozen)", design)
        self.assertNotIn("(not-yet-frozen) grammar sketch", design)
        self.assertNotIn("delimiter to be decided", design)
        self.assertNotIn("`fn`, `state`, `app`, `style`", design)

    def test_spec_open_questions_marked_historical(self) -> None:
        spec = SPEC_PATH.read_text(encoding="utf-8")
        self.assertIn("historical questions as first posed", spec)

    def test_roadmap_item_checked(self) -> None:
        roadmap = ROADMAP_PATH.read_text(encoding="utf-8")
        self.assertRegex(
            roadmap, r"(?m)^- \[x\] Grammar sketch frozen enough to implement against"
        )


class InlineExampleConformanceTests(unittest.TestCase):
    """The inline ``iolite`` code blocks in docs/GRAMMAR.md §9 are normative
    for the frozen syntax (§1: "This document supersedes every earlier
    illustrative syntax sketch"). A Phase 1 lexer/parser must accept them
    as written, so they are locked to the frozen grammar here: if an inline
    example stops conforming, the grammar and its own examples are out of
    sync and the v0.1.0 freeze is broken."""

    @classmethod
    def setUpClass(cls):
        cls.text = GRAMMAR_PATH.read_text(encoding="utf-8")
        cls.blocks = cls._extract_iolite_blocks(cls.text)

    @staticmethod
    def _extract_iolite_blocks(text: str) -> list[str]:
        """Return the contents of every ```iolite ... ``` code block."""
        blocks: list[str] = []
        pattern = re.compile(r"```iolite\n(.*?)\n```", re.DOTALL)
        for m in pattern.finditer(text):
            blocks.append(m.group(1))
        return blocks

    def test_inline_examples_exist(self) -> None:
        self.assertGreater(len(self.blocks), 0, "GRAMMAR.md §9 must ship iolite examples")

    def test_every_inline_example_decodes_as_utf8(self) -> None:
        # §2: UTF-8 (one optional leading BOM is stripped).
        for i, block in enumerate(self.blocks):
            with self.subTest(example=i):
                block.encode("utf-8").decode("utf-8")

    def test_no_tabs_in_leading_indentation(self) -> None:
        # §2: leading whitespace of a markup line is spaces only.
        for i, block in enumerate(self.blocks):
            for lineno, line in enumerate(block.splitlines(), 1):
                with self.subTest(example=i, line=lineno):
                    leading = re.match(r"[ \t]*", line).group(0)
                    self.assertNotIn("\t", leading)

    def test_no_excluded_superseded_constructs(self) -> None:
        # §11: parsers must reject these and the formatter never emits them.
        excluded = ("/>", "#else if", 'app "', "->", "import *")
        for i, block in enumerate(self.blocks):
            for lineno, line in enumerate(block.splitlines(), 1):
                for token in excluded:
                    with self.subTest(example=i, line=lineno, token=token):
                        self.assertNotIn(token, line)

    def test_element_tag_names_conform(self) -> None:
        # §5.2: html_name = [a-z][A-Za-z0-9_.:-]*,
        # component_name = [A-Z][A-Za-z0-9_$]*.
        html = re.compile(r"[a-z][A-Za-z0-9_.:-]*")
        component = re.compile(r"[A-Z][A-Za-z0-9_$]*")
        for i, block in enumerate(self.blocks):
            for lineno, line in enumerate(block.splitlines(), 1):
                for match in re.finditer(r"<([A-Za-z][A-Za-z0-9_$.:-]*)\b", line):
                    with self.subTest(example=i, line=lineno, tag=match.group(1)):
                        self.assertTrue(
                            html.fullmatch(match.group(1))
                            or component.fullmatch(match.group(1)),
                            f"non-conforming tag name {match.group(1)!r}",
                        )

    def test_directives_are_only_four_forms(self) -> None:
        # §5.5: a block line beginning with # that is none of #if/#else/
        # #for/#html is a parse error (no guessed directives).
        directive = re.compile(r"#(if|else|for|html)\b")
        for i, block in enumerate(self.blocks):
            for lineno, line in enumerate(block.splitlines(), 1):
                stripped = line.lstrip(" ")
                if not stripped.startswith("#"):
                    continue
                with self.subTest(example=i, line=lineno):
                    self.assertIsNotNone(
                        directive.match(stripped),
                        f"unknown directive {stripped.split()[0]!r}",
                    )

    def test_if_else_and_for_have_indented_blocks(self) -> None:
        # §5.1/§5.5: #if/#else/#for require a non-empty child block, i.e.
        # the next non-blank, non-comment line is indented deeper.
        for i, block in enumerate(self.blocks):
            lines = block.splitlines()
            for lineno, line in enumerate(lines, 1):
                stripped = line.lstrip(" ")
                if not re.match(r"#(if|else|for)\b", stripped):
                    continue
                depth = len(line) - len(stripped)
                found = False
                for later in lines[lineno:]:
                    later_stripped = later.lstrip(" ")
                    if not later_stripped or later_stripped.startswith("//"):
                        continue
                    found = (len(later) - len(later_stripped)) > depth
                    break
                with self.subTest(example=i, line=lineno):
                    self.assertTrue(
                        found,
                        f"{stripped.split()[0]} at inline example {i}:{lineno} "
                        f"has no indented block",
                    )

    def test_props_declares_at_least_one_prop(self) -> None:
        # §4 / §13: a bare `props` line is a parse error; at least one
        # prop is required — omit the declaration instead.
        for i, block in enumerate(self.blocks):
            for lineno, line in enumerate(block.splitlines(), 1):
                stripped = line.lstrip(" ")
                if stripped.startswith("props") and (
                    stripped == "props" or stripped.startswith("props ")
                ):
                    with self.subTest(example=i, line=lineno):
                        self.assertNotEqual(stripped, "props")

    def test_facet_order_is_frozen(self) -> None:
        # §1 / §D8: imports, props?, markup, style?, script?
        for i, block in enumerate(self.blocks):
            lines = block.splitlines()
            flat = [ln.strip() for ln in lines]
            import_lines = [j for j, ln in enumerate(flat) if ln.startswith("import ")]
            props_line = next(
                (j for j, ln in enumerate(flat) if ln.startswith("props ")), None
            )
            style_open = next(
                (j for j, ln in enumerate(flat) if ln == "<style>"), None
            )
            script_open = next(
                (j for j, ln in enumerate(flat) if ln == "<script>"), None
            )
            markup_start = next(
                (
                    j
                    for j, ln in enumerate(flat)
                    if ln.startswith("<")
                    and ln not in ("<style>", "</style>", "<script>", "</script>")
                ),
                None,
            )
            with self.subTest(example=i):
                for j in import_lines:
                    if props_line is not None:
                        self.assertLess(j, props_line)
                    if markup_start is not None:
                        self.assertLess(j, markup_start)
                if props_line is not None:
                    if markup_start is not None:
                        self.assertLess(props_line, markup_start)
                    if style_open is not None:
                        self.assertLess(props_line, style_open)
                    if script_open is not None:
                        self.assertLess(props_line, script_open)
                if markup_start is not None:
                    if style_open is not None:
                        self.assertLess(markup_start, style_open)
                    if script_open is not None:
                        self.assertLess(markup_start, script_open)
                if style_open is not None and script_open is not None:
                    self.assertLess(style_open, script_open)


if __name__ == "__main__":
    unittest.main()
