"""Acceptance tests for issue #37: stop tracking Rust target/ build artifacts.

Run with: /usr/bin/python3 -m pytest -q
"""

import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GITIGNORE_PATH = REPO_ROOT / ".gitignore"


def gitignore_lines() -> list[str]:
    return GITIGNORE_PATH.read_text(encoding="utf-8").splitlines()


def tracked_target_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--", "target"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line.strip()]


class GitignoreTargetTests(unittest.TestCase):
    def test_gitignore_ignores_rust_target_dir(self) -> None:
        self.assertTrue(GITIGNORE_PATH.is_file(), ".gitignore must exist")
        lines = gitignore_lines()
        self.assertIn(
            "target/",
            lines,
            ".gitignore must contain a 'target/' entry so Rust build artifacts are not tracked",
        )

    def test_no_target_files_are_tracked(self) -> None:
        tracked = tracked_target_files()
        self.assertEqual(
            tracked,
            [],
            "No files under target/ should be tracked by git (run `git rm -r --cached target`)",
        )

    def test_target_directory_still_exists_locally_and_is_ignored(self) -> None:
        # Untracking must not delete the local target/ directory (local builds unaffected).
        self.assertTrue(
            (REPO_ROOT / "target").is_dir(),
            "local target/ directory should remain on disk after untracking",
        )
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "target/"],
            cwd=REPO_ROOT,
        )
        self.assertEqual(
            ignored.returncode,
            0,
            "git must ignore the target/ directory",
        )


if __name__ == "__main__":
    unittest.main()
