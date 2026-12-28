# Branch Naming Guidelines

When creating a new branch, please follow this naming convention to maintain consistency and clarity in communication regarding the nature of changes.

## Format

```md
<type>/<issue-number>-<short-slug>
```

- `<type>`: one of the types below (the same types as the [Commit Message Guidelines](COMMIT_MESSAGE_GUIDELINES.md)).
- `<issue-number>`: the GitHub issue the branch works on. Every task in ContextReader starts from an issue.
- `<short-slug>`: two to four lowercase words separated by hyphens.

## Protected Branches

These branches are only updated through pull requests. As a contributor, do **not** commit directly to these branches.

| Branch Name | Description                                                                        |
| ----------- | ---------------------------------------------------------------------------------- |
| `main`      | The stable branch. CI must pass before merging. Releases are tagged from `main`.   |

## Contributing Branches

These branches are open for contributions from all contributors. Follow these naming conventions when creating a new branch:

| Branch Name      | Description                                                                         |
| ---------------- | ----------------------------------------------------------------------------------- |
| `feat/<n>-x`     | New features (ingestion, retrieval, chat, API, web app).                            |
| `fix/<n>-x`      | Bug fixes. Replace `x` with a description of the issue being addressed.             |
| `docs/<n>-x`     | Documentation updates.                                                              |
| `style/<n>-x`    | Code style changes (formatting, spacing, etc.).                                     |
| `refactor/<n>-x` | Code refactoring that doesn’t change functionality.                                 |
| `perf/<n>-x`     | Performance improvements.                                                           |
| `test/<n>-x`     | Adding or modifying tests.                                                          |
| `ci/<n>-x`       | GitHub Actions workflows.                                                           |
| `chore/<n>-x`    | Routine tasks or maintenance (e.g., tooling, release preparation).                  |

Branches created by Dependabot (`dependabot/...`) keep their generated names.

## Examples

Here are a few examples of valid branch names:

- `chore/4-backend-scaffold` - Scaffold the backend and its checks.
- `feat/7-retrieval` - Add retrieval with the confidence guardrail.
- `test/17-end-to-end` - Test the whole app in a browser.
- `docs/18-v0-1-0-docs` - Finish the documentation for v0.1.0.
