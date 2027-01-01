"""--explain: score a change set from a local file, with no GitHub call and no token."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "actions/pr-impact"))
import impact
from tests.test_impact import file, REPO

SCRIPT = Path(__file__).resolve().parents[1] / "actions/pr-impact/impact.py"


def added(name, lines=40):
    return {"filename": name, "status": "added", "patch": "\n".join("+" + s for s in lines)}


def body(count=40):
    return [f"value_{i} = compute({i})" for i in range(count)]


class ExplainFiles(unittest.TestCase):
    def test_a_tested_fix_reads_as_medium(self):
        payload = {"repo": REPO, "title": "fix: retry the upload",
                   "files": [{"filename": "providers/x/src/adapter.py", "status": "modified",
                              "patch": "\n".join("+out = retry(upload, 3)  # " + str(i) for i in range(18))},
                             added("providers/x/tests/test_adapter.py",
                                   [f"def test_{i}(self):\n    self.assertEqual(run({i}), {i})".replace("\n", "\n+") for i in range(8)])]}
        tier, why = impact.explain_files(payload)
        self.assertEqual(tier, "impact:medium", why)

    def test_three_new_files_with_real_tests_read_as_large(self):
        files = [added(f"src/modules/thing/part{i}.js", body()) for i in range(3)]
        files.append({"filename": "tests/thing.test.js", "status": "added",
                      "patch": "\n".join(f"+assert.equal(part({i}), {i})" for i in range(8))})
        tier, why = impact.explain_files({"repo": "imagine-art/AnimationFarm", "files": files})
        self.assertEqual(tier, "impact:large", why)

    def test_docs_only_read_as_trivial(self):
        tier, why = impact.explain_files([{"filename": "docs/README.md", "status": "modified",
                                           "patch": "+".join(["", "a line"])}])
        self.assertEqual(tier, "impact:trivial", why)

    def test_a_revert_is_worth_nothing(self):
        tier, _ = impact.explain_files({"title": 'Revert "add a thing"',
                                        "files": [added("src/a.js", body(80))]})
        self.assertEqual(tier, "no-points")

    def test_empty_or_malformed_input_is_refused(self):
        with self.assertRaises(ValueError):
            impact.explain_files([])
        with self.assertRaises(ValueError):
            impact.explain_files({"files": [{"status": "added"}]})
        with self.assertRaises(ValueError):
            impact.explain_files("not a change set")


class ExplainCommand(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_prints_the_tier_and_the_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "files.json"
            path.write_text(json.dumps({"repo": REPO, "files": [
                {"filename": "docs/x.md", "status": "modified", "patch": "+one line"}]}), encoding="utf-8")
            done = self.run_script("--explain", str(path))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.startswith("impact:trivial — "), done.stdout)

    def test_a_missing_file_exits_two_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = self.run_script("--explain", str(Path(tmp) / "absent.json"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("cannot explain", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_bad_json_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{not json", encoding="utf-8")
            done = self.run_script("--explain", str(path))
        self.assertEqual(done.returncode, 2)
        self.assertIn("cannot explain", done.stderr)


if __name__ == "__main__":
    unittest.main()
