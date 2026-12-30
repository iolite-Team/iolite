import unittest
import subprocess
import os

class Prototype2HarnessTests(unittest.TestCase):
    def test_node_reactivity_harness(self):
        harness_script = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'harness', 'test.js'))
        result = subprocess.run(['node', harness_script], capture_output=True, text=True)
        print("Node Harness Output:\n", result.stdout)
        if result.stderr:
            print("Node Harness Stderr:\n", result.stderr)
        self.assertEqual(
            result.returncode, 0,
            f"Node reactivity harness tests failed with code {result.returncode}.\nStdout: {result.stdout}\nStderr: {result.stderr}"
        )
        self.assertIn("ALL 51 ADVERSARIAL TESTS PASSED SUCCESSFULLY!", result.stdout)
        self.assertIn("Tests: 51 passed, 0 failed, 51 total", result.stdout)

if __name__ == '__main__':
    unittest.main()
