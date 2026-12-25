# Contributing

## Branches

| Branch | Purpose | Updated by |
| --- | --- | --- |
| `main` | Production. Always deployable. | Merges from `dev`, or an urgent `fix/` branch |
| `dev` | Staging. Finished work is tested together here. | Merges from working branches |
| `feature/<name>` | One feature | Commits |
| `fix/<name>` | One bug fix | Commits |
| `chore/<name>` | Tooling, setup or documentation | Commits |

After the initial commit, nothing is committed directly to `main` or `dev`.

## Workflow

1. Branch from an up-to-date `dev`.
2. Make one focused change, with tests and an entry in [docs/DEVLOG.md](docs/DEVLOG.md).
3. Get it reviewed, then merge it into `dev` with a merge commit (`--no-ff`), so each feature stays visible in the history.
4. Keep the working branch after merging, so each piece of work stays easy to find.
5. Check `dev` on staging. When it is confirmed, merge `dev` into `main` and tag the release.

An urgent production fix branches from `main` and is merged into both `main` and `dev`.

## Commits

Start with a short imperative summary, such as "Add wind risk thresholds". Use the body to explain why, when it is not obvious.
