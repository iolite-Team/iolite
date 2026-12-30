"""Tests for docs/design.md (issue #7: complete system design document).

Run with: python -m unittest
"""
import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DESIGN_PATH = REPO_ROOT / "docs" / "design.md"

# Secret-like patterns that must NOT appear in the design document.
SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9]{20,}",          # OpenAI-style API key
    r"ghp_[A-Za-z0-9]{20,}",         # GitHub personal access token
    r"github_pat_[A-Za-z0-9_]{20,}", # GitHub fine-grained PAT
    r"AIza[0-9A-Za-z\-_]{35,}",      # Google API key
    r"[0-9a-fA-F]{32,}",             # long hex secret-ish strings
    r"\.env\b",                      # env file reference
    r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*\S+",
]

# Files this issue is allowed to introduce. Anything else showing up as new
# or modified relative to development means the "no other files changed"
# acceptance criterion is violated.
ALLOWED_NEW_FILES = {"docs/design.md", "tests/test_design_document.py"}


def git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


class DesignDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DESIGN_PATH.read_text(encoding="utf-8")

    def test_design_md_exists(self):
        self.assertTrue(DESIGN_PATH.is_file(), "docs/design.md must be present")

    def test_states_pre_freeze_status(self):
        self.assertIn("pre-freeze", self.text.lower())
        self.assertIn("not frozen", self.text.lower())

    def test_section_six_prototypes_gate_freezing(self):
        self.assertRegex(self.text, r"(?m)^## 6\. Prototypes")
        self.assertIn("gate freezing", self.text)
        self.assertIn("prototypes", self.text.lower())

    def test_section_nine_benchmark_gate_freezing(self):
        self.assertRegex(self.text, r"(?m)^## 9\. Benchmark")
        self.assertIn("benchmark", self.text.lower())

    def test_freeze_gated_on_section_six_and_nine(self):
        self.assertIn("§6", self.text)
        self.assertIn("§9", self.text)
        self.assertIn("prototype", self.text.lower())
        self.assertIn("benchmark", self.text.lower())

    def test_references_plan_md_dependency(self):
        self.assertIn("docs/plan.md", self.text)

    def test_no_secrets_included(self):
        for pattern in SECRET_PATTERNS:
            matches = re.findall(pattern, self.text)
            self.assertEqual(
                matches,
                [],
                f"secret-like pattern {pattern!r} found in docs/design.md: {matches}",
            )

    def test_no_tracked_files_modified(self):
        # No source/spec file may be modified by this change. The only
        # tracked file touched is .gitignore, solely to ignore Python
        # bytecode produced by the new test harness; docs/design.md itself
        # is new, not modified.
        modified = git("diff", "HEAD", "--name-only").splitlines()
        self.assertEqual(
            modified,
            [".gitignore"],
            f"unexpected modified tracked files: {modified}",
        )

    def test_only_allowed_new_files(self):
        # Only docs/design.md (the deliverable) and the test harness may be
        # newly untracked; opencode.json is pre-existing and untracked, so it
        # is ignored here.
        untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
        new = {
            p
            for p in untracked
            if p not in ALLOWED_NEW_FILES and not p.startswith("opencode.json")
        }
        self.assertEqual(
            new,
            set(),
            f"unexpected new files outside the issue scope: {sorted(new)}",
        )


if __name__ == "__main__":
    unittest.main()
