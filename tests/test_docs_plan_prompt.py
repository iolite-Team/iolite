"""Acceptance tests for docs/plan.md and docs/prompt.md (issue #5).

Run with: python3 -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_PATH = REPO_ROOT / "docs" / "plan.md"
PROMPT_PATH = REPO_ROOT / "docs" / "prompt.md"

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
]


def numbered_section(text: str, number: int) -> str:
    """Return the body of top-level section `## <number>.` up to the next `## `."""
    match = re.search(rf"^## {number}\.[^\n]*\n", text, re.MULTILINE)
    if not match:
        raise AssertionError(f"Missing section heading ## {number}.")
    next_match = re.search(r"^## ", text[match.end() :], re.MULTILINE)
    end = match.end() + next_match.start() if next_match else len(text)
    return text[match.start() : end]


def subsection(text: str, label: str) -> str:
    """Return the body of a `### <label>` subsection (`D1.` or `8.1` prefix)."""
    match = re.search(
        rf"^### {re.escape(label)}(?:\.|\s)[^\n]*\n", text, re.MULTILINE
    )
    if not match:
        raise AssertionError(f"Missing subsection heading ### {label}")
    next_match = re.search(r"^#{2,3} ", text[match.end() :], re.MULTILINE)
    end = match.end() + next_match.start() if next_match else len(text)
    return text[match.start() : end]


class PlanDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = PLAN_PATH.read_text(encoding="utf-8")

    def test_plan_present_and_nonempty(self) -> None:
        self.assertTrue(PLAN_PATH.is_file(), "docs/plan.md must exist")
        self.assertGreater(len(self.plan.splitlines()), 100)
        self.assertTrue(self.plan.endswith("\n"))

    def test_status_records_four_reviews_d1_confirmation_and_unfrozen_scope(self) -> None:
        header = self.plan.split("## 0.", maxsplit=1)[0].lower()
        self.assertIn("fourth independent review", header)
        self.assertIn("d1 frontend-only", header)
        self.assertIn("confirmed by the user", header)
        self.assertIn("design-and-prototype prompt", header)
        self.assertRegex(header, r"not ready to freeze grammar, runtime or implementation")

    def test_decisions_d1_through_d16_present(self) -> None:
        for i in range(1, 17):
            with self.subTest(decision=f"D{i}"):
                self.assertEqual(
                    len(re.findall(rf"^### D{i}\. ", self.plan, re.MULTILINE)),
                    1,
                    f"Expected exactly one heading for D{i}",
                )

    def test_d1_frontend_only_confirmed(self) -> None:
        d1 = subsection(self.plan, "D1")
        self.assertIn("frontend", d1.lower())
        self.assertIn("Confirmed by the user", d1)
        self.assertIn("Request-time SSR", d1)
        self.assertIn("outside the guaranteed project", d1)

    def test_invariants_section_present(self) -> None:
        invariants = numbered_section(self.plan, 3)
        self.assertIn("Non-negotiable invariants", invariants)
        self.assertIn("one canonical stored AI-minimal source form", invariants)
        self.assertIn("Rust-first", invariants)

    def test_section_6_includes_prototype_gates(self) -> None:
        s6 = numbered_section(self.plan, 6)
        self.assertIn("gated prototypes", s6)
        for area in (
            "JS parser/host contract",
            "reactivity/async/keys/shared stores",
            "scoping and per-instance IDs",
            "prerender/hydration",
            "expanded view",
            "test-runner engines",
        ):
            with self.subTest(prototype=area):
                self.assertIn(area, s6)
        self.assertRegex(
            s6, r"(?s)pass/fail results.*before freezing grammar/AST profiles"
        )

    def test_section_8_decision_rights(self) -> None:
        s8 = numbered_section(self.plan, 8)
        self.assertIn("not the design agent's unilateral choices", s8)
        self.assertIn("must specify before implementation freezes", s8)
        self.assertIn("Choices the design agent may make or improve", s8)

        s81 = subsection(self.plan, "8.1")
        for item in (
            "Language name",
            "licensing/open-source intent",
            "package-registry/package-manager",
            "editable expanded views",
            "type metadata",
            "SPA/client-router/dynamic-route",
        ):
            with self.subTest(user_decision=item):
                self.assertIn(item, s81)
        # D1 is settled in §8.1, not left open for the design agent.
        self.assertIn("confirmed by the user", s81)

    def test_section_9_validation_gates_present(self) -> None:
        s9 = numbered_section(self.plan, 9)
        self.assertIn("Validation gates", s9)
        self.assertIn("Decision rule", s9)
        self.assertIn("10%", s9)
        self.assertIn("Pareto", s9)


class PromptDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.prompt = PROMPT_PATH.read_text(encoding="utf-8")

    def test_prompt_present_and_nonempty(self) -> None:
        self.assertTrue(PROMPT_PATH.is_file(), "docs/prompt.md must exist")
        self.assertGreater(len(self.prompt.splitlines()), 20)
        self.assertTrue(self.prompt.endswith("\n"))

    def test_references_attached_plan_as_source_of_truth(self) -> None:
        self.assertIn("`plan.md`", self.prompt)
        self.assertIn("attached plan", self.prompt)
        self.assertIn("source of truth", self.prompt)
        self.assertIn("If the plan content is not available to you", self.prompt)

    def test_requires_one_markdown_document_back(self) -> None:
        self.assertIn("one single Markdown document", self.prompt)
        self.assertIn("Do not split it into separate documents per topic", self.prompt)
        self.assertIn("Do not write the production implementation", self.prompt)

    def test_hard_constraints_match_plan_boundaries(self) -> None:
        self.assertIn("D1 is settled", self.prompt)
        self.assertIn("frontend-only, confirmed by the user", self.prompt)
        self.assertIn("Do not reopen D1", self.prompt)
        self.assertIn("§8.1 items other than D1 remain user/product decisions", self.prompt)
        self.assertIn("Do not freeze grammar, runtime or implementation", self.prompt)
        self.assertIn("§6 prototype gates", self.prompt)
        self.assertIn("Rust-first", self.prompt)

    def test_prototype_and_decision_log_requirements(self) -> None:
        self.assertIn("Never fabricate benchmark or prototype results", self.prompt)
        self.assertIn("§9 decision rule", self.prompt)
        self.assertIn("10%", self.prompt)
        self.assertIn("Pareto improvement", self.prompt)
        self.assertIn("user-decision", self.prompt)
        self.assertIn("Do not ask the user questions inside the design document", self.prompt)


class CrossReferenceAndHygieneTests(unittest.TestCase):
    def test_section_references_resolve(self) -> None:
        plan = PLAN_PATH.read_text(encoding="utf-8")
        prompt = PROMPT_PATH.read_text(encoding="utf-8")

        top_levels = {int(m) for m in re.findall(r"^## (\d+)\.", plan, re.MULTILINE)}
        sublevels = set(re.findall(r"^### (\d+\.\d+)\b", plan, re.MULTILINE))

        for text_name, text in (("plan.md", plan), ("prompt.md", prompt)):
            refs = re.findall(r"§(\d+(?:\.\d+)?)", text)
            refs += re.findall(r"\bsection (\d+)\b", text, re.IGNORECASE)
            for ref in refs:
                with self.subTest(doc=text_name, ref=ref):
                    if "." in ref:
                        self.assertIn(ref, sublevels)
                    else:
                        self.assertIn(int(ref), top_levels)

    def test_no_secrets_in_docs(self) -> None:
        for path in (PLAN_PATH, PROMPT_PATH):
            text = path.read_text(encoding="utf-8")
            for pattern in SECRET_PATTERNS:
                with self.subTest(file=path.name, pattern=pattern.pattern):
                    self.assertIsNone(pattern.search(text), f"Possible secret in {path}")


if __name__ == "__main__":
    unittest.main()
