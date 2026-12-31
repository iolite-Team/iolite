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

# Directory trees allowed during the implementation phase (Phase 1/2).
# Any file under these prefixes is in scope.
ALLOWED_DIRS = {
    "src/",
    "tests/",
    "editors/",
    "examples/",
    "harness/",
    "docs/",
    ".github/",
}

# Expected root-level files (not under any allowed dir).
ALLOWED_ROOT_FILES = {
    ".gitignore",
    "Cargo.lock",
    "Cargo.toml",
    "CODEOWNERS",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "REPORT.md",
}


def _is_allowed(path: str) -> bool:
    """Return True if *path* is within an allowed directory tree or is an
    expected root-level file."""
    for prefix in ALLOWED_DIRS:
        if path.startswith(prefix):
            return True
    return path in ALLOWED_ROOT_FILES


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

    def test_only_allowed_files_changed(self):
        # Scope check against the COMMITTED diff from the base branch —
        # deterministic on any checkout, before or after commit. (The old
        # working-tree assertions only held in the author's transient
        # pre-commit tree and broke as soon as the change was committed.)
        base = self._base_ref()
        if base is None:
            self.skipTest("no base ref (origin/development) available to diff against")
        changed = git("diff", "--name-only", f"{base}...HEAD").splitlines()
        unexpected = [p for p in changed if not _is_allowed(p)]
        self.assertEqual(
            unexpected,
            [],
            f"files changed outside the issue scope: {sorted(unexpected)}",
        )

    @staticmethod
    def _base_ref():
        for ref in ("origin/development", "origin/main"):
            r = subprocess.run(
                ["git", "rev-parse", "--verify", "--quiet", ref],
                cwd=REPO_ROOT, capture_output=True, text=True,
            )
            if r.returncode == 0:
                return ref
        return None

    def test_package_json_keywords_count(self):
        import json
        pkg_path = REPO_ROOT / "harness" / "package.json"
        self.assertTrue(pkg_path.is_file())
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
        keywords = data.get("keywords", [])
        self.assertGreaterEqual(len(keywords), 20, "Package should have at least 20 discoverability keywords/tags")


if __name__ == "__main__":
    unittest.main()
