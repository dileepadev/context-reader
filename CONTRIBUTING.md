# Contributing to context-reader

Thank you for your interest in contributing to [context-reader](https://github.com/dileepadev/context-reader)! We welcome contributions, including bug fixes, feature enhancements, documentation improvements, and other general improvements.

## Getting Started

1. **Find or open an issue**  
   Every task starts from a GitHub issue. Check the [plan for v0.1.0 (#1)](https://github.com/dileepadev/context-reader/issues/1) for open tasks, or open a new issue using one of the [issue templates](.github/ISSUE_TEMPLATE).

2. **Fork the repository**  
   Fork this repository to your GitHub account. This creates a copy of the repository in your account, allowing you to make changes without affecting the original repository.  
   To fork the repository, click the **Fork** button in the top right corner of this page or click [here to fork the repository](https://github.com/dileepadev/context-reader/fork).

3. **Clone your fork**  
   Clone your forked repository to your local machine using the following command:

   ```bash
   git clone https://github.com/<your-username>/context-reader.git
   ```

4. **Create a new branch**  
   Create a new branch for your changes. Follow the [branch naming guidelines](BRANCH_NAMING_GUIDELINES.md).

   ```bash
   git checkout -b feat/7-retrieval
   ```

5. **Make changes, test and commit**  
   Make your changes and commit them with a descriptive commit message. Follow the [commit message guidelines](COMMIT_MESSAGE_GUIDELINES.md).

   ```bash
   git commit -m "feat(retrieval): Drop weak chunks (refs #7)"
   ```

6. **Push your changes**  
   Push your changes to your forked repository.

   ```bash
   git push origin feat/7-retrieval
   ```

7. **Submit a pull request**  
   To submit a pull request:
   - Go to your forked repository.
   - Click the **Compare & pull request** button next to your branch.
   - Add a title and description for your pull request. Follow the [pull request guidelines](PULL_REQUEST_GUIDELINES.md).
   - Fill in the [pull request template](.github/PULL_REQUEST_TEMPLATE.md), then click **Create pull request**.

## Guidelines

- Follow the project's code style.
- Update documentation if necessary.
- Add tests if applicable.
- Ensure all tests pass before submitting your changes.
- Keep your pull request focused and avoid unrelated changes.
- Refer to the project structure below:

```text
context-reader/
├── .github/
│   ├── ISSUE_TEMPLATE/              # Issue templates
│   ├── PULL_REQUEST_TEMPLATE.md     # PR template
│   ├── agents/                      # Copilot agent definitions
│   ├── copilot-instructions.md      # Workspace instructions
│   ├── instructions/                # File-scoped coding standards
│   ├── prompts/                     # Reusable prompt templates
│   └── skills/                      # Domain-specific skill workflows
├── backend/                         # Python FastAPI backend
├── frontend/                        # Next.js TypeScript frontend
├── docs/
│   ├── ARCHITECTURE.md              # System design and decisions
│   ├── DEPLOYMENT.md                # Deployment and environment setup
│   └── PROJECT_PLAN.md              # Roadmap, milestones, dev checklist, and future improvements
├── AGENTS.md                        # Agent instructions
├── BRANCH_NAMING_GUIDELINES.md      # Branch naming rules
├── CHANGELOG.md                     # Record of project changes
├── CODE_OF_CONDUCT.md               # Contributor behavior guidelines
├── COMMIT_MESSAGE_GUIDELINES.md     # Commit message rules
├── CONTRIBUTING.md                  # How to contribute
├── LICENSE                          # MIT License
├── PULL_REQUEST_GUIDELINES.md       # PR submission guidelines
├── README.md                        # Project overview
├── SECURITY.md                      # Security policy
└── VERSIONING.md                    # Versioning strategy
```

## Code of Conduct

This project adheres to the **Contributor Covenant Code of Conduct**. By participating, you agree to abide by its terms.  
Read the full Contributor Covenant Code of Conduct in the [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) file.

## Contact

If you have any questions or suggestions regarding these community standards, feel free to open an issue or submit a pull request in this repository.

You can also reach me via email at: **<contact@dileepa.dev>**
