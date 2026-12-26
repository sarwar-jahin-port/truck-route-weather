# Contributing

## Branches

| Branch | Purpose | Updated by |
| --- | --- | --- |
| `main` | Production. Always deployable. | Merges from `dev`, or an urgent `fix/` branch |
| `dev` | Staging. Finished work is tested together here. | Merges from working branches |
| `feature/<name>` | One area of the product, such as `feature/risk-engine` | Commits |
| `chore/<name>` | One area of supporting work, such as `chore/design-docs` | Commits |
| `fix/<name>` | An urgent production fix | Commits |

After the initial commit, nothing is committed directly to `main` or `dev`.

## Workflow

1. Use the branch for that area of work. If it exists, bring it up to date with `dev` and continue there. Create a new one only for a new area.
2. Make one focused change, with tests and an entry in [docs/DEVLOG.md](docs/DEVLOG.md).
3. Get it reviewed, then merge it into `dev` with a merge commit (`--no-ff`), so each feature stays visible in the history.
4. Keep the working branch after merging. Later improvements and fixes to the same area go on the same branch.
5. Check `dev` on staging. When it is confirmed, merge `dev` into `main` and tag the release.

An urgent production fix branches from `main` and is merged into both `main` and `dev`.

The branch for each phase is listed in the [implementation plan](docs/implementation-plan.md).

## Commits

Start with a short imperative summary, such as "Add wind risk thresholds". Use the body to explain why, when it is not obvious.
