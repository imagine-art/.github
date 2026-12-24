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
