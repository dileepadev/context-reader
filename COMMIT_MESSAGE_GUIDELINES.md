# Commit Message Guidelines

A good commit message should be descriptive and provide context about the changes made. This helps improve code review, debugging, and long-term maintainability.

Table of Contents:

- [Commit Message Guidelines](#commit-message-guidelines)
  - [Commit Message Format](#commit-message-format)
    - [`<type>`](#type)
    - [`<scope>`](#scope)
    - [`<short message>`](#short-message)
    - [`<optional issue references>`](#optional-issue-references)
    - [`<optional PR reference>`](#optional-pr-reference)
    - [`<optional longer description>`](#optional-longer-description)
  - [Issue and PR References](#issue-and-pr-references)
    - [Best Practices](#best-practices)
    - [Examples for Issue and PR References](#examples-for-issue-and-pr-references)
    - [Summary Table for Issue and PR Linking (with Scope)](#summary-table-for-issue-and-pr-linking-with-scope)
  - [Squash Merges](#squash-merges)
  - [✅ Summary Examples with All Fields](#-summary-examples-with-all-fields)

## Commit Message Format

Use the following format for commit messages:

```md
<type>(<scope>): <short message> (<optional issue references>) (<optional PR reference>)

<optional longer description>
```

### `<type>`

The `<type>` field indicates the nature of the changes made in the commit. Use one of the following values:

| Type     | Description                                                   |
|----------|---------------------------------------------------------------|
| feat     | A new feature or enhancement to existing functionality.       |
| fix      | A bug fix or correction of an issue.                          |
| docs     | Documentation updates (e.g., README, code comments).          |
| style    | Code style changes (e.g., formatting, indentation, no logic). |
| refactor | Code refactoring without changing external behavior.          |
| perf     | Performance improvements.                                     |
| test     | Adding or modifying tests.                                    |
| ci       | GitHub Actions workflows.                                     |
| chore    | Routine tasks, maintenance, dependencies or release commits.  |

### `<scope>`

The `<scope>` is optional, but recommended. It names the part of ContextReader the commit affects:

| Scope     | Description                                                        |
|-----------|--------------------------------------------------------------------|
| repo      | Project-wide configuration, templates and guidelines               |
| config    | Settings and environment variables                                 |
| deps      | Dependency updates (`backend/requirements*`, `frontend/package*`)  |
| ingest    | Parsing, chunking, embedding and storing documents                 |
| retrieval | Similarity search and the confidence guardrail                     |
| chat      | Prompts, streaming, citations, token and cost tracking             |
| security  | Input checks, prompt injection, security scans                     |
| api       | FastAPI app, routes, logging, health checks, model client          |
| web       | Next.js web app                                                    |
| infra     | Docker, Docker Compose, GitHub Actions                             |
| docs      | Documentation that covers more than one part                       |
| release   | Version bumps and release commits                                  |

### `<short message>`

A concise summary of what the commit does.

Writing Tips:

- Use the imperative mood (e.g., “Add” not “Added”)
- Capitalize the first letter
- Don’t end with a period
- Keep under 50 characters if possible
- Be specific (e.g., “Add the distance guardrail” > “Update retrieval”)
- Avoid "I", "this commit", or "fix" as vague verbs

### `<optional issue references>`

Optionally link the commit to relevant issues using GitHub keywords such as `fixes`, `closes`, `resolves`, or `refs`. Multiple issues can be referenced by separating them with commas.

### `<optional PR reference>`

Optionally link the commit to a pull request using the format `(#<number>)`. This should be placed at the end of the commit message.

### `<optional longer description>`

An optional detailed description of the changes made in the commit. This can include the reasoning behind the changes, implementation details, or any other relevant information. Separate this section from the header with a blank line.

## Issue and PR References

Use GitHub keywords to link commits to issues, and standard notation for PRs.

### Best Practices

- **Pull Requests**: Use `(#<number>)` at the very end of the header. This is automatically recognized by GitHub.
  - ✅ `(#5)`
  - 🚫 `(pr #5)` or `refs #5` for the PR itself.
- **Issues**: Use standard GitHub keywords (`fixes`, `refs`, `closes`, `resolves`) in parentheses before the PR number.

### Examples for Issue and PR References

**Straightforward PR reference:**

```md
chore(deps): Bump fastapi to 0.169 (#31)
```

**Issue + PR:**

```md
feat(retrieval): Drop chunks below the threshold (fixes #7) (#25)
```

**Multiple Issues + PR:**

```md
docs(docs): Describe the streaming contract (refs #11, #13) (#33)
```

### Summary Table for Issue and PR Linking (with Scope)

| Purpose                | Example Commit Message                                              | Result                              |
| ---------------------- | ------------------------------------------------------------------- | ----------------------------------- |
| Close single issue     | `feat(retrieval): Drop weak chunks (fixes #7) (#25)`                | Closes #7, links PR #25             |
| Reference single issue | `docs(docs): Clarify setup instructions (refs #18) (#33)`           | Links issue #18, PR #33             |
| Reference PR Only      | `chore(deps): Bump fastapi to 0.169 (#31)`                          | Links PR #31                        |
| Close multiple issues  | `fix(ingest): Read odd encodings (fixes #40, #41) (#42)`            | Closes #40, #41, links PR #42       |
| Mixed References       | `fix(api): Handle edge case (fixes #43, refs #11) (#44)`            | Closes #43, refs #11, links PR #44  |
| Multiple PRs (rare)    | `chore(repo): Sync templates (#45, #46)`                            | Links PR #45 and #46                |

## Squash Merges

Pull requests are squash-merged into `main`. GitHub uses the PR title as the commit header and appends `(#<PR number>)` automatically, so write the PR title as `<type>(<scope>): <short message> (<issue references>)` and the final commit matches this guide. See [PULL_REQUEST_GUIDELINES.md](PULL_REQUEST_GUIDELINES.md).

## ✅ Summary Examples with All Fields

```md
feat(retrieval): Drop chunks below the threshold (fixes #7) (#25)

- Keep only chunks within SIMILARITY_THRESHOLD of the question
- Say so when nothing is left, so the chat can answer without a model call
```

```md
fix(ingest): Read tables in DOCX files (refs #6) (#24)
```

```md
chore(deps): Bump fastapi to 0.169 (#31)
```
