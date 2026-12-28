# Pull Request Guidelines

Pull requests are squash-merged into `main`, so the PR title becomes the commit header. Write it using the [Commit Message Guidelines](COMMIT_MESSAGE_GUIDELINES.md) convention. GitHub appends the PR number when it squash-merges.

## PR Title Format

The pull request title should follow the format:

```md
<type>(<scope>): <message> (<issue references>)
```

- `<type>`: Type of the change: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `ci` or `chore`. The [Commit Message Guidelines](COMMIT_MESSAGE_GUIDELINES.md#type) describe each one.

- `<scope>`: The part of ContextReader the change affects (e.g., `ingest`, `retrieval`, `chat`, `api`, `web`). The full list is in the [Commit Message Guidelines](COMMIT_MESSAGE_GUIDELINES.md#scope).

- `<message>`: A short, clear, and concise description of the changes, in the imperative mood with a capital first letter.

- `<issue references>`: The issue the PR works on, using a GitHub keyword (`fixes #7`, `refs #7`).

## Examples

- `feat(retrieval): Drop chunks below the threshold (fixes #7)`
- `fix(ingest): Read tables in DOCX files (refs #6)`
- `docs(docs): Update installation instructions (refs #18)`

## Rules

- **One issue per PR** where possible. Put `Closes #<issue>` in the PR body.
- **Small PRs.** Split large changes into reviewable steps. A PR may be based on the branch of the PR before it; say so in the description.
- **CI must pass** before merging.
- **New behavior needs a test.**
- **Tick the finished items** in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) in the same PR as the code.
- **Coding agents are welcome**, but you must be able to explain every line you submit.

Please adhere to this convention to maintain consistency and clarity.
