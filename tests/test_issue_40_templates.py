"""Acceptance tests for GitHub issue/PR templates (issue #40).

Covers the requested template content:
- bug report: summary, reproduction/inputs, expected vs actual, evidence
- feature request: problem, proposed change, acceptance criteria, test evidence expectations
- PR template: linked issue (Closes #...), what changed/why, test evidence,
  token impact (if applicable), checklist

Run with: /usr/bin/python3 -m pytest -q
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_TEMPLATE_DIR = REPO_ROOT / ".github" / "ISSUE_TEMPLATE"
PR_TEMPLATE = REPO_ROOT / ".github" / "pull_request_template.md"


def _read(path: Path) -> str:
    assert path.is_file(), f"expected file to exist: {path}"
    return path.read_text(encoding="utf-8")


class Issue40TemplateTests(unittest.TestCase):
    def test_bug_report_template_exists_with_required_sections(self):
        path = ISSUE_TEMPLATE_DIR / "bug_report.md"
        content = _read(path)
        self.assertTrue(content.startswith("---"), "bug_report.md must have YAML frontmatter")
        lower = content.lower()
        # summary
        self.assertIn("## summary", lower)
        # reproduction/inputs
        self.assertIn("reproduction", lower)
        self.assertIn("input", lower)
        # expected vs actual
        self.assertIn("expected", lower)
        self.assertIn("actual", lower)
        # evidence
        self.assertIn("evidence", lower)

    def test_feature_request_template_exists_with_required_sections(self):
        path = ISSUE_TEMPLATE_DIR / "feature_request.md"
        content = _read(path)
        self.assertTrue(content.startswith("---"), "feature_request.md must have YAML frontmatter")
        lower = content.lower()
        # problem
        self.assertIn("## problem", lower)
        # proposed change
        self.assertIn("proposed change", lower)
        # acceptance criteria
        self.assertIn("acceptance criteria", lower)
        # test evidence expectations
        self.assertIn("test evidence", lower)

    def test_pr_template_has_required_sections(self):
        content = _read(PR_TEMPLATE)
        lower = content.lower()
        # linked issue (Closes #...)
        self.assertIn("closes #", lower)
        # what changed/why
        self.assertIn("what changed", lower)
        self.assertIn("why", lower)
        # test evidence
        self.assertIn("test evidence", lower)
        # token impact (if applicable)
        self.assertIn("token impact", lower)
        # checklist
        self.assertIn("checklist", lower)
        self.assertIn("- [ ]", content)

    def test_templates_are_short_and_nonempty(self):
        # Guard against accidental empty/huge templates; keep them skimmable.
        for rel in [
            ".github/ISSUE_TEMPLATE/bug_report.md",
            ".github/ISSUE_TEMPLATE/feature_request.md",
            ".github/pull_request_template.md",
        ]:
            with self.subTest(template=rel):
                content = _read(REPO_ROOT / rel)
                lines = [ln for ln in content.splitlines() if ln.strip()]
                self.assertGreaterEqual(len(lines), 5, f"{rel} should not be empty")
                self.assertLessEqual(len(lines), 120, f"{rel} should stay short")

    def test_issue_templates_have_frontmatter_fields(self):
        for name in ["bug_report.md", "feature_request.md"]:
            with self.subTest(template=name):
                content = _read(ISSUE_TEMPLATE_DIR / name)
                self.assertTrue(content.startswith("---"))
                # minimal frontmatter fields used by existing templates
                self.assertIn("name:", content)
                self.assertIn("about:", content)
                self.assertIn("title:", content)
                self.assertIn("labels:", content)

    def test_no_secrets_in_new_templates(self):
        # Basic sanity: templates should not contain token-like assignments.
        suspicious_markers = [
            "ghp_",
            "github_pat_",
            "AKIA",  # AWS access key id prefix
            "BEGIN PRIVATE KEY",
            "api_key=",
            "apikey=",
        ]
        for rel in [
            ".github/ISSUE_TEMPLATE/bug_report.md",
            ".github/ISSUE_TEMPLATE/feature_request.md",
            ".github/pull_request_template.md",
        ]:
            with self.subTest(template=rel):
                content = _read(REPO_ROOT / rel)
                for marker in suspicious_markers:
                    self.assertNotIn(marker, content)


if __name__ == "__main__":
    unittest.main()
