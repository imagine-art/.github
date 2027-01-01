"""Label PRs from the GitHub API only. Never download a PR tree, cache or artifact."""
import datetime
import http.client
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com"
SIGNAL = ".github/workflows/pr-impact-request.yml"
# Impact scoring began here. Earlier merges keep their flat award, so they stay unlabeled.
IMPACT_START = "2026-12-24T08:39:58Z"


def call(method, path, body=None):
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
               "Accept": "application/vnd.github+json", "User-Agent": "imagineart-oss-pr-bot/3"}
    req = urllib.request.Request(API + path, headers=headers, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=30) as response:
        raw = response.read()
        return json.loads(raw) if raw else None


def paged(path):
    pages = []
    for page in range(1, 31):
        chunk = call("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        pages.extend(chunk)
        if len(chunk) < 100:
            return pages
    raise ValueError("Incomplete GitHub results, refusing to write")


def resolve(repo, event):
    """For forks, workflow_run.pull_requests can be empty. Verify against live PRs."""
    if event["repository"]["full_name"] != repo:
        raise ValueError("Unexpected repository")
    if "workflow_run" not in event:
        number = str(event["inputs"]["number"])
        if not re.fullmatch("[1-9][0-9]*", number):
            raise ValueError("Expected a PR number")
        return call("GET", f"/repos/{repo}/pulls/{number}")
    run = event["workflow_run"]
    if (run["event"] != "pull_request" or run["conclusion"] != "success"
            or run["path"] != SIGNAL or not run.get("head_repository")):
        return None
    head = run["head_repository"]
    query = urllib.parse.urlencode({"state": "all", "head": head["owner"]["login"] + ":" + run["head_branch"]})
    matches = []
    for pr in paged(f"/repos/{repo}/pulls?{query}"):
        src = pr["head"]
        if (src["sha"] == run["head_sha"] and src["ref"] == run["head_branch"]
                and (src.get("repo") or {}).get("id") == head["id"]
                and pr["base"]["repo"]["full_name"] == repo
                and (pr["state"] == "open" or pr["merged_at"])):
            matches.append(pr)
    if len(matches) > 1:
        raise ValueError("Ambiguous PR, use the manual workflow with the PR number")
    return matches[0] if matches else None


TIERS = ["impact:bounty", "impact:large", "impact:medium", "impact:small", "impact:trivial", "no-points"]
TIER_PTS = {
    "impact:bounty": "2,000 pts",
    "impact:large": "1,000 pts",
    "impact:medium": "450 pts",
    "impact:small": "25 to 150 points per PR, based on daily merges",
    "impact:trivial": "10 to 50 points per PR, based on weekly merges",
    "no-points": "0 pts",
}

TAUTOLOGY_RE = re.compile(
    r"^(?:assert\s+(?:True|1\s*==\s*1|0\s*==\s*0|'[^']*'\s*==\s*'[^']*'|\"[^\"]*\"\s*==\s*\"[^\"]*\")\s*$|"
    r"pass\s*$|"
    r"expect\s*\(\s*(?:true|1)\s*\)\s*\.toBe\s*\(\s*(?:true|1)\s*\)\s*;?\s*$)",
    re.IGNORECASE,
)
REAL_ASSERT_RE = re.compile(
    r"\b(?:assert\b|assertEqual|assertRaises|pytest\.raises|expect\s*\(|should\.|self\.assert)",
    re.IGNORECASE,
)

def is_substantive_line(line):
    s = line.strip()
    if not s:
        return False
    if s.startswith(("#", "//", "/*", "*/", "*")) or s in ('"""', "'''", "{", "}", "(", ")", "[", "]"):
        return False
    return True

def analyze_patch(file_obj, is_test_file):
    patch = file_obj.get("patch")
    if not patch:
        return int(file_obj.get("additions", 0)), int(file_obj.get("additions", 0)) + int(file_obj.get("deletions", 0)), False
    real_add = 0
    real_del = 0
    has_real_assert = False
    for raw in patch.splitlines():
        if raw.startswith(("+++", "---", "@@")):
            continue
        if raw.startswith("+"):
            content = raw[1:]
            if not is_substantive_line(content):
                continue
            if is_test_file:
                if TAUTOLOGY_RE.match(content.strip()):
                    continue
                if REAL_ASSERT_RE.search(content):
                    has_real_assert = True
            real_add += 1
        elif raw.startswith("-"):
            if is_substantive_line(raw[1:]):
                real_del += 1
    return real_add, real_add + real_del, has_real_assert


def workshop_manifest(files):
    # Contracts and recipes live in separate trees. Require the declared ID to
    # match the path so unrelated YAML files cannot inflate the score.
    for f in files:
        path = f["filename"]
        if f["status"] != "added" or not path.endswith((".yaml", ".yml")):
            continue
        for prefix, key in (("spec/capabilities/", "capability"), ("recipes/", "recipe")):
            if path.startswith(prefix):
                name = path[len(prefix):].rsplit(".", 1)[0].replace("/", ".")
                if name.count(".") >= 2 and f"+{key}: {name}" in (f.get("patch") or "").splitlines():
                    return True
    return False


def standalone_recipe(files):
    """Recognize multi-operation recipe candidates from the diff. Maintainers check outputs."""
    for f in files:
        if not f["filename"].startswith("recipes/") or not workshop_manifest([f]):
            continue
        lines = [line[1:] for line in f["patch"].splitlines() if line.startswith("+")]
        fields = {line.split(":", 1)[0] for line in lines if ":" in line and not line.startswith(" ")}
        if not (fields & {"input", "inputs"} and fields & {"output", "outputs"} and "steps" in fields):
            continue
        operations = set()
        in_steps = False
        for line in lines:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" "):
                in_steps = line.split("#", 1)[0].strip() == "steps:"
                continue
            if not in_steps:
                continue
            # Both supported layouts are plain text. Never load or execute PR content here.
            linear = re.match(r"^  - +([\w-]+(?:\.[\w-]+)+)(?:@\d+)?\s*(?::|#|$)", line)
            named = re.match(r"^  [\w-]+:\s*\{\s*use:\s*([\w-]+(?:\.[\w-]+)+)(?:@\d+)?\s*[,}]", line)
            if linear or named:
                operations.add((linear or named).group(1))
        if len(operations) >= 2:
            return True
    return False


def classify(repo, title, files, repo_has_tests=True):
    CODE = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs", ".sh", ".swift", ".c", ".cc", ".cpp", ".h", ".rb", ".java", ".kt")
    def is_test(p):
        p = p.lower()
        return "/tests/" in "/" + p or "/test/" in "/" + p or re.search(r"(^|/)test_[^/]+$|_test\.[a-z]+$|\.test\.[a-z]+$|\.spec\.[a-z]+$", p) is not None
    def is_code(p):
        return p.lower().endswith(CODE)

    code = [f for f in files if is_code(f["filename"]) and not is_test(f["filename"])]
    tests = [f for f in files if is_code(f["filename"]) and is_test(f["filename"])]

    code_add = code_churn = 0
    for f in code:
        a, ch, _ = analyze_patch(f, False)
        code_add += a
        code_churn += ch

    repo_has_tests = repo_has_tests or bool(tests)
    test_add = 0
    has_real_assert = False
    for f in tests:
        a, _, ra = analyze_patch(f, True)
        test_add += a
        has_real_assert = has_real_assert or ra

    new_code = [f for f in code if f["status"] == "added"]
    new_manifest = any(f["status"] == "added" and re.search(r"(^|/)(block\.json|recipe\.json|SKILL\.md)$", f["filename"]) for f in files)
    real_tests = bool(tests and test_add >= 5 and has_real_assert)

    workshop = repo == "imagine-art/CreativeWorkshop-for-Agents" and workshop_manifest(files)
    manifest_ready = new_manifest and (real_tests or not repo_has_tests)
    if title.strip().lower().startswith(("revert ", 'revert "')):
        tier, why = "no-points", "revert"
    elif not code and workshop and standalone_recipe(files):
        tier, why = "impact:small", "new multi-step recipe, verify outputs before merge"
    elif not code or code_churn == 0:
        tier, why = "impact:trivial", "docs, comments, or config only"
    elif code_churn <= 6 and not real_tests:
        tier, why = "impact:trivial", f"tiny substantive code change ({code_churn} lines)"
    elif (code_add >= 60 and (manifest_ready or (workshop and real_tests))
          or (len(new_code) >= 3 and code_add >= 120 and real_tests)):
        tier, why = "impact:large", f"new capability ({len(new_code)} new files, +{code_add} code, +{test_add} real test lines)"
    elif code_churn >= 15 and real_tests:
        tier, why = "impact:medium", f"substantive fix with real tests (+{code_add}/{code_churn} code, +{test_add} test lines)"
    elif not repo_has_tests and code_add >= 80 and len(code) >= 2:
        tier, why = "impact:medium", f"multi-file substantive change in repo without test suite (+{code_add} code)"
    else:
        tier, why = "impact:small", f"code change (+{code_add}/{code_churn} code, +{test_add} real test lines, asserts={has_real_assert})"

    return tier, why


def label(repo, pr, dry_run=False, missing_only=False):
    number = pr["number"]
    path = f"/repos/{repo}"
    issue = f"{path}/issues/{number}"
    files = paged(f"{path}/pulls/{number}/files")
    # The previous classifier allowed a multi-file fix in a repo without tests.
    tests = any(re.search(r"(^|/)(tests?|__tests__)/|[._]test[.]|[.]spec[.]", f["filename"]) for f in files)
    if not tests:
        tests = any(e["name"].lower() in ("tests", "test", "__tests__", "spec")
                    for e in call("GET", f"{path}/contents"))
    tier, why = classify(repo, pr["title"], files, tests)
    latest = call("GET", f"{path}/pulls/{number}")
    if latest["head"]["sha"] != pr["head"]["sha"] or latest["state"] != pr["state"]:
        raise ValueError("PR changed while scoring, skipping writes")
    current = {item["name"] for item in latest["labels"]} & set(TIERS)
    history = paged(f"{issue}/events")
    human = any(ev["event"] in ("labeled", "unlabeled")
                and (ev.get("label") or {}).get("name") in TIERS
                and (ev.get("actor") or {}).get("login") != "github-actions[bot]"
                for ev in history)
    owned = {ev["label"]["name"] for ev in history if ev["event"] == "labeled"
             and (ev.get("actor") or {}).get("login") == "github-actions[bot]"}
    if human or len(current) > 1 or (current and (missing_only or not current <= owned)):
        print(f"#{number} keeping existing decision: {sorted(current)}")
        return None
    print(f"#{number} {tier}: {why} (dry run: {dry_run})")
    if not dry_run and tier not in current:
        call("POST", f"{issue}/labels", {"labels": [tier]})
        for old in current:
            call("DELETE", f"{issue}/labels/{urllib.parse.quote(old, safe='')}")
    return tier


def sweep(repo):
    """Label what the signal missed. GitHub holds it for first-time contributors until a maintainer approves."""
    closed = call("GET", f"/repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100")
    merged = [pr for pr in closed if (pr["merged_at"] or "") >= IMPACT_START]
    for pr in paged(f"/repos/{repo}/pulls?state=open") + merged:
        if pr["user"]["type"] == "Bot" or {item["name"] for item in pr["labels"]} & set(TIERS):
            continue
        try:
            label(repo, pr, missing_only=True)
        except (ValueError, OSError, http.client.HTTPException) as exc:
            print(f"#{pr['number']} skipped until the next check: {exc}")


def onboard(repo, pr, active_tier):
    repo_short = repo.rsplit("/", 1)[-1]
    author = pr["user"]["login"]
    author_type = pr["user"]["type"]
    pr = pr["number"]
    # Skip onboarding for bots, the core team and verified builders.
    if not author or author_type == "Bot" or author.endswith("[bot]"):
        return

    try:
        status_url = f"https://oss.imagine.art/api/builder-status/{urllib.parse.quote(author)}"
        req = urllib.request.Request(status_url, headers={"User-Agent": "imagineart-oss-pr-bot/2.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            st = json.loads(r.read().decode("utf-8"))
    except Exception as exc:
        print(f"Builder status lookup skipped (fail-open): {exc}")
        return

    if st.get("is_internal"):
        print(f"Internal team member @{author}; skipping onboarding comment.")
        return

    # Maintainer summary note if author opened >= 3 PRs in last 7 days (salami-slicing check).
    try:
        since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
        sq = urllib.parse.quote(f"repo:{repo} is:pr author:{author} created:>={since}")
        recent = call("GET", f"/search/issues?q={sq}&per_page=10") or {}
        recent_n = int(recent.get("total_count", 0))
        if recent_n >= 3 and os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as sf:
                sf.write(f"Note for maintainers: @{author} opened {recent_n} PRs in the last 7 days. Check for split PRs before merge (https://github.com/imagine-art/.github/blob/main/MAINTAINERS.md).\n")
    except Exception:
        pass

    MARKER = "<!-- imagineart-oss-verify -->"
    comments = paged(f"/repos/{repo}/issues/{pr}/comments")
    existing = next((c for c in comments if (c.get("user") or {}).get("login") == "github-actions[bot]" and MARKER in (c.get("body") or "")), None)

    if active_tier and active_tier != "no-points":
        tier_str = f"`{active_tier}` ({TIER_PTS[active_tier]})"
    else:
        tier_str = "`no-points`" if active_tier else "pending review"
    author_q = urllib.parse.quote(author)
    verify_link = f"https://oss.imagine.art/verify?from=pr&repo={urllib.parse.quote(repo_short)}&pr={urllib.parse.quote(str(pr))}"
    live_badge = f"[![ImagineArt Builder Status](https://oss.imagine.art/badge/{author_q}.svg?mode=pr)]({verify_link})"
    rules_link = "https://github.com/imagine-art/.github/blob/main/MAINTAINERS.md"

    if st.get("verified") and st.get("profile_complete"):
        if not existing:
            print(f"@{author} is already fully verified; staying silent.")
            return
        body = (
            f"{MARKER}\n"
            f"{live_badge}\n\n"
            f"Thanks for verifying, @{author}! Current impact for this PR is {tier_str}. [See how scoring works]({rules_link})."
        )
    elif st.get("verified"):
        body = (
            f"{MARKER}\n"
            f"{live_badge}\n\n"
            f"Thanks for the PR, @{author}! This PR is currently labeled {tier_str} ([scoring rules]({rules_link})).\n\n"
            "Finish your setup at **https://oss.imagine.art/profile** to see your rank and rewards."
        )
    else:
        body = (
            f"{MARKER}\n"
            f"{live_badge}\n\n"
            f"Thanks for contributing to ImagineArt, @{author}! This PR is currently labeled {tier_str} ([scoring rules]({rules_link})).\n\n"
            f"Verify your GitHub account at **{verify_link}** to join the ImagineArt Top 300 leaderboard. Eligible merges across ImagineArt repositories count toward your score."
        )

    if existing:
        if (existing.get("body") or "").strip() != body.strip():
            call("PATCH", f"/repos/{repo}/issues/comments/{existing['id']}", {"body": body})
            print(f"Updated onboarding comment {existing['id']} for @{author}.")
        else:
            print(f"Onboarding comment {existing['id']} already up to date.")
    else:
        call("POST", f"/repos/{repo}/issues/{pr}/comments", {"body": body})
        print(f"Posted onboarding comment for @{author}.")


def explain_files(payload):
    """Score a change set from a local file. Uses the same rules as label(), no API, no token."""
    if isinstance(payload, list):
        files, repo, title, has_tests = payload, "", "", True
    elif isinstance(payload, dict):
        files = payload.get("files")
        repo = str(payload.get("repo") or "")
        title = str(payload.get("title") or "")
        has_tests = bool(payload.get("repo_has_tests", True))
    else:
        raise ValueError("expected a list of files or an object with a files list")
    if not isinstance(files, list) or not files:
        raise ValueError("nothing to score: the change set is empty")
    for f in files:
        if not isinstance(f, dict) or not f.get("filename"):
            raise ValueError("every file needs a filename")
    return classify(repo, title, files, repo_has_tests=has_tests)


def explain(argv):
    """--explain <path>: print the tier this change set would get, and why."""
    try:
        path = argv[argv.index("--explain") + 1]
    except (ValueError, IndexError):
        print("usage: impact.py --explain <changed-files.json>", file=sys.stderr)
        return 2
    try:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        tier, why = explain_files(payload)
    except (OSError, ValueError, json.JSONDecodeError) as err:
        print(f"cannot explain {path}: {err}", file=sys.stderr)
        return 2
    print(f"{tier} — {why}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--explain" in argv:
        return explain(argv)
    repo = os.environ["GITHUB_REPOSITORY"]
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    if "schedule" in event:
        sweep(repo)
        return
    pr = resolve(repo, event)
    if not pr or (pr["state"] != "open" and not pr["merged_at"]):
        print("No current open or merged PR matches this run.")
        return
    manual = "workflow_run" not in event
    dry = manual and str(event["inputs"].get("dry_run", True)).lower() != "false"
    tier = label(repo, pr, dry, missing_only=manual)
    if tier and not manual and pr["state"] == "open":
        onboard(repo, pr, tier)
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
