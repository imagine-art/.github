# ImagineArt open-source scoring guide

[OSS Hub](https://oss.imagine.art/) credits the author of each eligible merged PR
in a public ImagineArt repository. The [GitHub workflow](.github/workflows/oss-pr-bot.yml)
proposes a tier. Maintainers review the label and can correct it after merge.
Commits, lines changed and co-author trailers do not earn separate points. A PR shipped
inside a combined commit earns points through its [`batch-merged` label](#impact-labels).
Preserve Git authorship for everyone whose work is included.

## Impact labels

| Label | Base points | Typical contribution |
| --- | --- | --- |
| `impact:bounty` | 2,000 | Designated bounty or qualifying security fix confirmed by a maintainer |
| `impact:large` | 1,000 | New capability with tests and documentation |
| `impact:medium` | 450 | Substantive tested fix or significant multi-file change |
| `impact:small` | 150, 150, 75, 75, then 25 each per UTC day | Focused improvement or a tested new standalone recipe |
| `impact:trivial` | 50, 50, 25, 25, then 10 each per UTC week | Typo, documentation, configuration or minor adjustment |
| `no-points` | 0 | Spam, duplicate, revert or redundant part of an artificially split change |
| `batch-merged` | By its impact label | Closed PR whose work shipped in a combined commit |

Count merges by author across all public ImagineArt repositories. The daily
counter resets at 00:00 UTC. The weekly counter resets Monday at 00:00 UTC.
Small and trivial counts are independent. The other three tiers have no volume
discount. Six trivial merges in the same week earn 170 points. A small or higher
merge qualifies for reward thresholds even when its points are reduced.

**Combined commits.** When a maintainer ships several PRs in one commit, GitHub shows
the originals as closed. Give each original its own impact label and `batch-merged`.
It then scores for its author by that label and its closing time, exactly like a
separate merge. There is no extra batch award. Mark the combined PR `no-points` so the
same work never counts twice. This covers PRs closed since the December 24 rollout.

**Earlier contributions.** Each eligible PR merged before the impact rollout on
December 24, 2026 at 08:39:58 UTC earns the higher of 500 points and its tier's
base award. Earlier PRs do not consume slots under the new schedule. An earlier
large PR keeps 1,000 points. An earlier small PR earns 500. The protection covers
PR points only. The explicit `no-points` exclusion takes priority at any date and
removes that PR from the scored merge count.

## Bonuses and referrals

- `impact:standout` adds 300 for exceptional work. A medium or large PR marked
  `priority`, `roadmap-bonus` or `bounty` adds 100 once. Only `impact:bounty`
  selects the 2,000-point tier.
- A medium or higher merge in three distinct UTC weeks earns 200 once.
- A `confirmed-bug` issue earns its reporter 150, or 50 when the reporter fixes
  it. Only the first three confirmed reports per person per week of creation
  earn points. `helpful-review` is reserved and currently earns no points.
- Verification earns 50. Eligible referrals earn 25 each up to 100 for signups
  and 150 each up to 1,500 for referrals with a qualifying merge. Activation
  replaces the signup award. An eligible invitee's 25 becomes 50 upon activation.

## Reviewing impact

1. Confirm the outcome and tests. For a label correction, replace the base tier
   and keep unrelated labels. The bot preserves human decisions. The scorer
   treats a missing tier as small until a label is set.
2. For CreativeWorkshop, review a new YAML recipe separately from a configuration
   change. Check that it combines existing operations into a distinct workflow.
   Run it on a fixture and verify the promised outputs. A working new recipe
   normally merits `impact:small`. A settings tweak can remain `impact:trivial`.
3. Assess each change on its merits. A high submission count alone does not
   justify `no-points`. For a deliberately split fix, credit the combined result
   once. Exclude spam, duplicates and redundant pieces.

## Changing a Label After Merge

Labels can be updated anytime, even after merge. [oss.imagine.art](https://oss.imagine.art) picks up label changes automatically on its next sync.

## Operating the impact workflow

The pull request workflow sends a signal with no token permissions. The default branch handles
the completed run. It matches the fork ID, branch and commit against GitHub's PR API, then
classifies the diff. Neither workflow checks out PR code or consumes PR artifacts. A fork may
need normal Actions approval before the signal can run. Resolve merge conflicts first if
GitHub cannot start the pull request workflow.

GitHub holds the signal of a first-time contributor until a maintainer approves it. An hourly
check on the default branch labels open PRs and recent merges that still have no tier. It reads
the diff through the API, so it needs no approval and never runs PR code. It leaves existing
labels and maintainer decisions alone, posts no comments and never adds `batch-merged`.

To label a PR sooner, open **Actions → PR impact & contributor check → Run workflow** on the
default branch. Enter the PR number and leave the preview enabled to check the proposed
label in the logs. Turn off the preview to fill a missing label. This also works after merge.
Manual runs do not post onboarding comments or replace existing labels. If a maintainer
removed a tier, set its replacement manually.

The bot proposes small for a new CreativeWorkshop recipe with a matching ID,
declared inputs and outputs and at least two distinct operations in a supported
layout. Maintainers still verify the outcome. They can correct a missed recipe.

In CreativeWorkshop, a new YAML capability or recipe with an ID matching its path counts as
a manifest when accompanied by at least 60 substantive code additions and regression tests.
A YAML file on its own does not qualify for a large label.

Run `python3 -B -m unittest discover -s tests` here before changing the bot. Pin the action in
`.github/workflows/oss-pr-bot.yml` to the tested commit containing `actions/pr-impact`.

The hourly check needs a `schedule` trigger in each repository's `pr-impact.yml`, an `if` that
allows it, and a pin to a revision of `oss-pr-bot.yml` that supports it.

### Adding a public project

After its first commit, copy the two workflow files from an enrolled repository such as
[CreativeWorkshop](https://github.com/imagine-art/CreativeWorkshop-for-Agents/tree/main/.github/workflows).
Keep the filenames `pr-impact-request.yml` and `pr-impact.yml`, the signal name and the
pinned reusable workflow revision. Copy the impact tiers, `no-points` and `batch-merged` from
the same project. Do not enable privileged PR triggers or inherit secrets.

Check the first PR in Actions. The request should complete before the contributor check
starts. Confirm the label on the PR itself. If a workflow was unavailable, use the
manual preview above. A green build alone does not confirm that labeling ran.
