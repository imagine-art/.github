# ImagineArt Open-Source Maintainer Scoring Guide (20 Seconds)

Every merged PR across `github.com/imagine-art` earns points on [oss.imagine.art](https://oss.imagine.art) from its `impact:*` label.
Our org-wide bot ([oss-pr-bot.yml](.github/workflows/oss-pr-bot.yml)) labels each PR automatically by substantive diff anatomy (ignoring blank lines, comments, and fake tests) and onboards first-time contributors. You only step in when an override is needed.

## Impact Labels

| Label | Points | Criteria |
| :--- | ---: | :--- |
| `impact:trivial` | 50 | Docs, typos, comments, config, tiny one-line tweaks (diminishing returns after 2/week) |
| `impact:small` | 150 | Narrow bug fix or small polish without full regression tests (diminishing returns after 2/day) |
| `impact:medium` | 450 | Real bug fix with substantive regression tests, or solid multi-file fix (uncapped) |
| `impact:large` | 1,000 | Net-new block, tool, or capability with tests and docs (uncapped) |
| `impact:bounty` | 2,000 | Closes a designated `bounty` issue or fixes a security vulnerability (uncapped) |
| `impact:standout` | +300 | Add on top for exceptional craft. Use rarely |
| `no-points` | 0 | Revert, duplicate, sniped PR, or one piece of a split PR |
| `confirmed-bug` | +150 | On an issue: reporter gave exact repro steps and it is confirmed on `main` (`+50` if self-fixed) |
| `helpful-review` | +100 | Reserved for peer reviews that caught a real bug or edge case |

Commits earn `0 pts`. Lines of code earn `0 pts`. Only the verified merged outcome counts.

## Your 3 One-Click Overrides

1. **Bot under-scored or over-scored it?** Remove the bot's `impact:*` label and add the right one. The bot never overwrites a label applied by a human maintainer.
2. **PR split into micro-PRs?** Several small PRs from one author fixing the same area within 7 days: keep one at the combined tier and label the rest `no-points`.
3. **Spam, dummy tests, or sniped PR?** Close it, or label `no-points` if already merged.

## Changing a Label After Merge

Labels can be updated anytime, even after merge. [oss.imagine.art](https://oss.imagine.art) picks up label changes automatically on its next sync.

## Operating the impact workflow

The pull request workflow sends a signal with no token permissions. The default branch handles
the completed run. It matches the fork ID, branch and commit against GitHub's PR API, then
classifies the diff. Neither workflow checks out PR code or consumes PR artifacts. A fork may
need normal Actions approval before the signal can run. Resolve merge conflicts first if
GitHub cannot start the pull request workflow.

For a missed PR, open **Actions → PR impact & contributor check → Run workflow** on the
default branch. Enter the PR number and leave the preview enabled to check the proposed
label in the logs. Turn off the preview to fill a missing label. This also works after merge.
Manual runs do not post onboarding comments or replace existing labels. If a maintainer
removed a tier, set its replacement manually.

In CreativeWorkshop, a new YAML capability or recipe with an ID matching its path counts as
a manifest when accompanied by at least 60 substantive code additions and regression tests.
A YAML file on its own does not qualify for a large label.

Run `python3 -B -m unittest discover -s tests` here before changing the bot. Pin the action in
`.github/workflows/oss-pr-bot.yml` to the tested commit containing `actions/pr-impact`.

### Adding a public project

After its first commit, copy the two workflow files from an enrolled repository such as
[CreativeWorkshop](https://github.com/imagine-art/CreativeWorkshop-for-Agents/tree/main/.github/workflows).
Keep the filenames `pr-impact-request.yml` and `pr-impact.yml`, the signal name and the
pinned reusable workflow revision. Copy the impact tiers and `no-points` from the same
project. Do not enable privileged PR triggers or inherit secrets.

Check the first PR in Actions. The request should complete before the contributor check
starts. Confirm the label on the PR itself. If a workflow was unavailable, use the
manual preview above. A green build alone does not confirm that labeling ran.
