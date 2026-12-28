---
agent: "agent"
model: GPT-5 mini (copilot)
tools: ["execute", "read", "search"]
description: "Generate a commit message based on staged changes."
---

# Commit Message

Your goal is to generate the most appropriate and effective commit message based on the staged changes in the repository. Follow the commit message format and guidelines strictly to ensure clarity and consistency in the project's commit history.

## Commit Message Format

Follow this format strictly:
`<type>(<scope>): <short message> (<optional issue references>) (<optional PR reference>)`

`<optional longer description>`

### Type (`<type>`)

- `feat`: A new feature or enhancement.
- `fix`: A bug fix.
- `docs`: Documentation updates.
- `style`: Formatting, missing semi colons, etc; no logic change.
- `refactor`: Refactoring code without changing external behavior.
- `perf`: Performance improvements.
- `test`: Adding or modifying tests.
- `ci`: GitHub Actions workflows.
- `chore`: Routine tasks, maintenance, or tooling changes.

### Scope (`<scope>`)

- Optional but recommended (`repo`, `config`, `deps`, `ingest`, `retrieval`, `chat`, `security`, `api`, `web`, `infra`, `docs`, `release`).

### Short Message (`<short message>`)

- Use imperative mood (e.g., "Add" not "Added").
- Capitalize first letter.
- No period at the end.
- Keep under 50 characters.

### References

- Issues: `(refs #7)` or `(fixes #7)`.
- PRs: `(#123)` at the end of the header.

## Instructions

- **Check the changes first**: Identify added, modified, or deleted files using `git diff --cached`.
- **Provide the final output as a Zsh-ready command**: You MUST wrap the `git commit` command in a Zsh code block so it can be copied and pasted directly into the terminal.
- **Example output format**:

  ```zsh
  git commit -m "feat(web): Add the source list (refs #14)" -m "Detailed description of changes..."
  ```

- **Current references**: Take the issue number from the branch name (`feat/14-chat-ui` works on #14). Use `(refs #14)`, or `(fixes #14)` when the change completes the issue.

## Examples

- `feat(retrieval): Drop chunks below the confidence threshold (fixes #7)`
- `fix(ingest): Read tables in DOCX files (refs #6)`
- `chore(deps): Update the backend dependencies (refs #4)`

Ensure the commit message is professional, concise, and follows these guidelines exactly.
