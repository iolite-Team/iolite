"""Acceptance tests for GitHub issue templates (issue #4).

Run with: /usr/bin/python3 -m unittest discover -s tests -v
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_TEMPLATE_DIR = REPO_ROOT / ".github" / "ISSUE_TEMPLATE"


class IssueTemplateTests(unittest.TestCase):
    def test_issue_template_dir_exists(self):
        self.assertTrue(ISSUE_TEMPLATE_DIR.is_dir(), ".github/ISSUE_TEMPLATE must exist")

    def test_config_yml_exists(self):
        config_path = ISSUE_TEMPLATE_DIR / "config.yml"
        self.assertTrue(config_path.is_file(), "config.yml must exist in ISSUE_TEMPLATE")
        content = config_path.read_text(encoding="utf-8")
        self.assertIn("blank_issues_enabled", content)

    def test_all_expected_templates_present(self):
        expected_templates = ["bug.md", "task.md", "docs.md", "refactor.md", "chore.md", "agent.md"]
        for tmpl in expected_templates:
            with self.subTest(template=tmpl):
                path = ISSUE_TEMPLATE_DIR / tmpl
                self.assertTrue(path.is_file(), f"Template {tmpl} must exist")
                content = path.read_text(encoding="utf-8")
                self.assertTrue(content.startswith("---"), f"Template {tmpl} must have YAML frontmatter")
                self.assertIn("name:", content)
                self.assertIn("about:", content)
                self.assertIn("title:", content)
                self.assertIn("labels:", content)


if __name__ == "__main__":
    unittest.main()
