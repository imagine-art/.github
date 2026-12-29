# Contributing to ImagineArt Open Source

[Verify your GitHub account](https://oss.imagine.art/verify) to appear on the
[Top 300 leaderboard](https://oss.imagine.art/) and earn 50 verification points.
OSS Hub tracks merged PRs across public ImagineArt repositories. Additional
contributors can keep earning points even when all 300 places are filled.

## How scoring works

The bot proposes an impact label from the changes in your PR. Maintainers can
correct it after review. Points go to the PR author when the PR merges. If we ship
your PR inside a combined commit, GitHub shows it as closed. We label it
`batch-merged` and it earns the same points as a separate merge.

| Impact | Base points |
| --- | --- |
| Bounty | 2,000 |
| Large | 1,000 |
| Medium | 450 |
| Small | 150 each for the first two in a day, 75 each for the next two, then 25 each |
| Trivial | 50 each for the first two in a week, 25 each for the next two, then 10 each |

Daily and weekly counts are separate. They apply per contributor across all
public ImagineArt repositories. Days start at midnight UTC and weeks start on
Monday UTC. For example, six small PRs merged in one day earn 500 points.

Each eligible PR merged before December 24, 2026 at 08:39:58 UTC keeps at least
500 base points under the previous policy. Higher awards stand. See the
[scoring guide](MAINTAINERS.md) for bonuses, exclusions and examples.

## Quality standards

- Keep related changes together. Include tests and describe what the change enables.
- Spam, duplicates and artificial splits can receive `no-points`.
- AI coding assistants are welcome if you test, understand and stand behind every line you submit.
- For bug reports, share exact steps, expected results and actual results.
- If a label looks wrong, share the PR link, a short explanation and any test results with the maintainers.
