import http.client
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "actions/pr-impact"))
import impact

REPO = "imagine-art/CreativeWorkshop-for-Agents"


def file(name, lines):
    return {"filename": name, "status": "added", "patch": "\n".join("+" + s for s in lines)}


def pr():
    return {"number": 31, "state": "open", "title": "fix", "labels": [],
            "head": {"sha": "abc", "ref": "branch", "repo": {"id": 5}},
            "base": {"repo": {"full_name": REPO}}}


def event():
    return {"repository": {"full_name": REPO}, "workflow_run": {
        "event": "pull_request", "conclusion": "success", "path": impact.SIGNAL,
        "head_repository": {"id": 5, "owner": {"login": "fork"}},
        "head_branch": "branch", "head_sha": "abc", "pull_requests": []}}


class Classification(unittest.TestCase):
    def setUp(self):
        self.code = file("providers/tool/adapter.py", ["do_work()"] * 61)
        self.tests = file("providers/tool/tests/test_adapter.py", ["self.assertEqual(a, b)"] * 6)
        self.contract = file("spec/capabilities/color/generate/pattern.yaml",
                             ["capability: color.generate.pattern"])

    def score(self, *files):
        return impact.classify(REPO, "Feature", list(files))[0]

    def test_existing_provider_with_contract_or_recipe(self):
        recipe = file("recipes/color/generate/wallpaper.yaml", ["recipe: color.generate.wallpaper"])
        for manifest in (self.contract, recipe):
            self.assertEqual(self.score(self.code, self.tests, manifest), "impact:large")

    def test_tested_fix_and_unrelated_yaml(self):
        bad = file("recipes/a/b/c.yaml", ["recipe: other.id.here"])
        self.assertEqual(self.score(self.code, self.tests, bad), "impact:medium")
        self.assertEqual(self.score(self.code, self.tests), "impact:medium")
        self.assertEqual(self.score(self.contract), "impact:trivial")

    def test_fake_or_unavailable_tests_do_not_unlock_large(self):
        for tests in (file("tests/test_x.py", ["assert True"] * 20),
                      {"filename": "tests/test_y.py", "status": "added", "additions": 100}):
            self.assertEqual(self.score(self.code, self.contract, tests), "impact:small")

    def test_private_members_score_like_public_ones(self):
        lines = ["export class Queue {", *[f"  #slot{i} = {i};" for i in range(10)],
                 *[f"  #step{i}() {{ return this.#slot{i}; }}" for i in range(10)], "}"]
        tests = file("src/queue.test.ts", ["expect(queue.size).toBe(0);"] * 6)
        for ext in (".js", ".mjs", ".ts", ".tsx"):
            private = file("src/queue" + ext, lines)
            public = file("src/queue" + ext, [s.replace("#", "") for s in lines])
            self.assertEqual(impact.analyze_patch(private, False), impact.analyze_patch(public, False))
            self.assertEqual(self.score(private), "impact:small")
            self.assertEqual(self.score(private, tests), "impact:medium")

    def test_removed_private_members_count_as_churn(self):
        gone = {"filename": "src/queue.ts", "status": "modified", "patch": "\n".join(["-  #slot = 0;"] * 8)}
        self.assertEqual(impact.analyze_patch(gone, False), (0, 8, False))

    def test_hash_directives_and_attributes_are_code(self):
        for name, line in (("a.c", "#include <stdio.h>"), ("a.h", "#define SIZE 8"),
                           ("a.rs", "#[derive(Debug)]"), ("a.swift", "#if os(macOS)")):
            self.assertEqual(impact.analyze_patch(file(name, [line]), False)[0], 1)

    def test_comment_padding_still_scores_nothing(self):
        for name, line in (("a.py", "# note"), ("A.PY", "#note"), ("a.sh", "# note"), ("a.rb", "# note"),
                           ("a.ts", "// note"), ("a.mjs", "#!/usr/bin/env node"), ("a.py", "#!/usr/bin/env python3")):
            self.assertEqual(impact.analyze_patch(file(name, [line] * 80), False)[0], 0)
            self.assertEqual(self.score(file(name, [line] * 80)), "impact:trivial")


class Routing(unittest.TestCase):
    @patch.object(impact, "paged")
    def test_empty_association_on_fork(self, api):
        api.return_value = [pr()]
        self.assertEqual(impact.resolve(REPO, event())["number"], 31)
        self.assertIn("head=fork%3Abranch", api.call_args.args[0])

    @patch.object(impact, "paged")
    def test_stale_mismatched_and_ambiguous_heads(self, api):
        for key, value in (("sha", "stale"), ("ref", "another"), ("repo", {"id": 6})):
            item = pr()
            item["head"][key] = value
            api.return_value = [item]
            self.assertIsNone(impact.resolve(REPO, event()))
        api.return_value = [pr(), pr()]
        with self.assertRaises(ValueError):
            impact.resolve(REPO, event())

    @patch.object(impact, "call")
    def test_invalid_origin(self, api):
        for field, value in (("event", "push"), ("conclusion", "failure"), ("path", "unknown")):
            e = event()
            e["workflow_run"][field] = value
            self.assertIsNone(impact.resolve(REPO, e))
        api.assert_not_called()

    @patch.object(impact, "call")
    def test_manual_number_validation(self, api):
        with self.assertRaises(ValueError):
            impact.resolve(REPO, {"repository": {"full_name": REPO}, "inputs": {"number": "1/labels"}})
        api.assert_not_called()


class Writes(unittest.TestCase):
    def setUp(self):
        self.latest = pr()
        self.history = []
        self.writes = []

    def call(self, method, path, body=None):
        if method != "GET":
            self.writes.append((method, path, body))
        elif "/events?" in path:
            return self.history
        elif "/files?" in path:
            return [file("README.md", ["words"])]
        elif path.endswith("/contents"):
            return []
        else:
            return self.latest

    def run_label(self, **opts):
        with patch.object(impact, "call", self.call):
            impact.label(REPO, pr(), **opts)

    def test_manual_override_and_removal(self):
        for action in ("labeled", "unlabeled"):
            self.history = [{"event": action, "label": {"name": "impact:large"}, "actor": {"login": "person"}}]
            self.run_label()
        self.assertFalse(self.writes)

    def test_dry_run_and_head_change(self):
        self.run_label(dry_run=True)
        self.latest["head"]["sha"] = "new"
        with self.assertRaises(ValueError):
            self.run_label()
        self.assertFalse(self.writes)

    def test_backfill_only_adds_missing_tier(self):
        self.latest["labels"] = [{"name": "bug"}]
        self.run_label(missing_only=True)
        self.assertEqual([w[2] for w in self.writes], [{"labels": ["impact:trivial"]}])
        self.latest["labels"].append({"name": "impact:large"})
        self.history = [{"event": "labeled", "label": {"name": "impact:large"},
                         "actor": {"login": "github-actions[bot]"}}]
        self.run_label(missing_only=True)
        self.assertEqual(len(self.writes), 1)

    @patch.object(impact, "onboard")
    def test_manual_runs_never_message_contributors(self, onboard):
        e = {"repository": {"full_name": REPO}, "inputs": {"number": "31"}}
        with patch.dict(os.environ, GITHUB_REPOSITORY=REPO, GITHUB_EVENT_PATH="event.json"), \
             patch.object(impact, "call", self.call), \
             patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(e))):
            impact.main()
        self.assertFalse(self.writes)
        onboard.assert_not_called()

    def test_automatic_workflow_labels_verified_head_once(self):
        e = event()
        item = self.latest
        item["user"] = {"type": "User", "login": "builder"}

        def route(method, path, body=None):
            if "/pulls?" in path:
                return [item]
            return self.call(method, path, body)

        with patch.dict(os.environ, GITHUB_REPOSITORY=REPO, GITHUB_EVENT_PATH="event.json"), \
             patch.object(impact, "call", route), patch.object(impact, "onboard") as onboard, \
             patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(e))):
            impact.main()
            onboard.assert_called_once_with(REPO, item, "impact:trivial")
            item["labels"] = [{"name": "impact:trivial"}]
            self.history = [{"event": "labeled", "label": {"name": "impact:trivial"},
                             "actor": {"login": "github-actions[bot]"}}]
            impact.main()
        self.assertEqual(self.writes, [("POST", f"/repos/{REPO}/issues/31/labels",
                                        {"labels": ["impact:trivial"]})])

    def test_rescore_changes_only_the_previous_bot_tier(self):
        self.latest["labels"] = [{"name": "impact:small"}, {"name": "impact:standout"}, {"name": "bug"}]
        self.history = [{"event": "labeled", "label": {"name": "impact:small"},
                         "actor": {"login": "github-actions[bot]"}}]
        self.run_label()
        self.assertEqual([w[0] for w in self.writes], ["POST", "DELETE"])
        self.assertTrue(self.writes[1][1].endswith("/impact%3Asmall"))


class HourlyCheck(unittest.TestCase):
    """GitHub holds the signal of a first-time contributor until a maintainer approves it."""

    def item(self, number, **over):
        return dict(pr(), number=number, merged_at=None, user={"type": "User", "login": "builder"}, **over)

    def run_check(self, opened=(), closed=(), broken=(), dropped=()):
        items = {i["number"]: i for i in [*opened, *closed]}
        writes = []

        def call(method, path, body=None):
            if method != "GET":
                writes.append((path.split("/issues/")[1], body))
            elif "/pulls?state=open" in path:
                return list(opened)
            elif "/pulls?state=closed" in path:
                return list(closed)
            elif "/files?" in path:
                return [file("README.md", ["words"])]
            elif "/events?" in path or path.endswith("/contents"):
                return []
            else:
                number = int(path.rsplit("/", 1)[1])
                if number in dropped:
                    raise http.client.IncompleteRead(b"")
                return dict(items[number], head={"sha": "moved"}) if number in broken else items[number]

        # The payload of a scheduled run is only documented to name its schedule.
        with patch.dict(os.environ, GITHUB_REPOSITORY=REPO, GITHUB_EVENT_PATH="event.json"), \
             patch.object(impact, "call", call), patch.object(impact, "onboard") as onboard, \
             patch("builtins.open", unittest.mock.mock_open(read_data='{"schedule": "17 * * * *"}')):
            impact.main()
        onboard.assert_not_called()
        return writes

    def test_labels_only_prs_without_a_tier(self):
        labelled = dict(self.item(2), labels=[{"name": "impact:large"}])
        excluded = dict(self.item(3), labels=[{"name": "no-points"}])
        other = dict(self.item(4), labels=[{"name": "bug"}])
        bot = dict(self.item(5), user={"type": "Bot", "login": "dependabot[bot]"})
        writes = self.run_check(opened=[self.item(1), labelled, excluded, other, bot])
        self.assertEqual(writes, [("1/labels", {"labels": ["impact:trivial"]}), ("4/labels", {"labels": ["impact:trivial"]})])

    def test_fills_merged_prs_but_not_closed_or_earlier_ones(self):
        merged, closed, earlier = (dict(self.item(n), state="closed", merged_at=at) for n, at in
                                   ((6, "2026-12-24T08:39:58Z"), (7, None), (8, "2026-12-24T08:39:57Z")))
        self.assertEqual([w[0] for w in self.run_check(closed=[merged, closed, earlier])], ["6/labels"])

    def test_one_failing_pr_does_not_stop_the_rest(self):
        for problem in ("broken", "dropped"):
            with self.subTest(problem):
                writes = self.run_check(opened=[self.item(9), self.item(10)], **{problem: [9]})
                self.assertEqual([w[0] for w in writes], ["10/labels"])


class RecipeReview(unittest.TestCase):
    path = "recipes/video/review/summary.yaml"
    prefix = ["recipe: video.review.summary", "version: 1.0.0", "summary: Check the clip."]

    def test_linear_and_named_recipes_are_small(self):
        linear = ["input: Video", "output: Image", "steps:",
                  "  - video.frames.thumbnail: {}", "  - image.format.convert: { format: webp }"]
        named = ["inputs: { clip: Video }", "outputs:", "  report: { type: Data, from: $check }",
                 "steps:", "  frame: { use: video.frames.thumbnail@1, in: $inputs.clip }",
                 "  check: { use: image.analyze.properties, in: $frame }"]
        simple = ["input: Video", "output: Image", "steps:",
                  "  - video.frames.thumbnail@1", "  - image.format.convert"]
        for body in (linear, named, simple):
            recipe = file(self.path, self.prefix + body)
            self.assertEqual(impact.classify(REPO, "Workflow", [recipe])[0], "impact:small")
            self.assertEqual(impact.classify("imagine-art/other", "Workflow", [recipe])[0], "impact:trivial")
            self.assertEqual(impact.classify(REPO, "Revert workflow", [recipe])[0], "no-points")
            self.assertEqual(impact.classify(REPO, "Workflow", [dict(recipe, status="modified")])[0], "impact:trivial")
            self.assertEqual(impact.classify(REPO, "Workflow", [dict(recipe, filename="recipes/x/y/z.yaml")])[0],
                             "impact:trivial")

    def test_partial_or_unrelated_files_do_not_qualify(self):
        one = ["input: Video", "output: Image", "steps:", "  - video.frames.thumbnail: {}"]
        for body in [[], one, one + ["  # - image.format.convert: {}"], one + [one[-1]],
                     one + ["  - unrelated: {}"], one + ["metadata:", "  - image.format.convert: {}"]]:
            candidate = file(self.path, self.prefix + body)
            self.assertEqual(impact.classify(REPO, "Workflow", [candidate])[0], "impact:trivial")
        other = file("spec/capabilities/video/review/summary.yaml", ["capability: video.review.summary"])
        self.assertEqual(impact.classify(REPO, "Other", [other, file(self.path, one)])[0], "impact:trivial")

    def test_onboarding_displays_ranges_and_exclusions(self):
        with patch.object(impact.urllib.request, "urlopen") as response, patch.object(impact, "paged", return_value=[]), \
                patch.object(impact, "call", return_value={}) as api:
            response.return_value.__enter__.return_value.read.return_value = b"{}"
            for label, hint in [("impact:small", "25 to 150"), ("impact:trivial", "10 to 50"),
                                ("impact:medium", "450"), ("no-points", "no-points")]:
                impact.onboard(REPO, {"user": {"type": "User", "login": "builder"}, "number": 17}, label)
                body = api.call_args.args[2]["body"]
                self.assertIn(hint, body)
                self.assertNotIn("Top 100", body)
                self.assertNotIn("+150 pts", body)
