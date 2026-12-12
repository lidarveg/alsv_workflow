# Contributing to JRSRP Projects

First off, thank you for contributing! By participating in this project,
you help advance remote sensing science and ensure our tools are robust, transparent, and reproducible.

## Intellectual Property & Licensing

This project is led by the University of Queensland, and all contributions are governed by the **MIT License** (see the [LICENSE](../LICENSE) file).

* **For  Government Employees:** When you contribute, the copyright of your specific changes remains with **The State in which they are employed**,
but you are licensing those changes to the project and the public under the MIT license.

* **Sign-off Required:** To ensure legal clarity, we require a "Sign-off" on every Pull Request (see below).

## Getting Started

### 1. Set Up Your Identity
Please use your professional email address for all commits to ensure proper attribution back to your organization.

```bash
git config user.name "Your Name"
git config user.email "your.name@department.qld.gov.au"
```

## Pre-commit Hooks

Before pushing code, you must install our pre-commit hooks. These automatically check for accidentally included secrets, credentials, or large data files.

Install `pre-commit` as a standalone tool (it is not a project dependency), then enable the hooks in your clone:

```bash
uv tool install pre-commit
pre-commit install
```

## AI-Assisted Coding
We encourage the use of AI tools (e.g., Claude, GitHub Copilot) to increase productivity,
provided the following rules are followed:

* No Sensitive Context: Never paste internal server URLs, credentials, or Protected PII into AI prompts.
* Human Review: You are responsible for the code you commit. All AI-generated logic must be reviewed and tested by you.
* Transparency: For significant AI-generated blocks, a brief note in the Pull Request description is appreciated.


## The Development Process

### Pull Requests (PRs)
Issue/Branch: Where possible, start from an issue and use "Create a branch" in its Development sidebar.
Otherwise create a feature branch (or a fork) for your work. Open the PR against `main`;
changes cannot be pushed to `main` directly once branch protection is enabled.

Small Commits: Keep commits focused and descriptive.

The Sign-off: When opening a PR, please use the provided template (`.github/pull_request_template.md`). You must complete the checklist, certifying that:

The code is your original work or properly attributed.

No sensitive government data is included.

You are authorized by your manager to contribute to this open project.

## Sign off

This project takes the
[Developer Certifiate of Origin](https://developercertificate.org/)
approach, which states:

```
Developer Certificate of Origin
Version 1.1

Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

Everyone is permitted to copy and distribute verbatim copies of this
license document, but changing it is not allowed.


Developer's Certificate of Origin 1.1

By making a contribution to this project, I certify that:

(a) The contribution was created in whole or in part by me and I
    have the right to submit it under the open source license
    indicated in the file; or

(b) The contribution is based upon previous work that, to the best
    of my knowledge, is covered under an appropriate open source
    license and I have the right under that license to submit that
    work with modifications, whether created in whole or in part
    by me, under the same open source license (unless I am
    permitted to submit under a different license), as indicated
    in the file; or

(c) The contribution was provided directly to me by some other
    person who certified (a), (b) or (c) and I have not modified
    it.

(d) I understand and agree that this project and the contribution
    are public and that a record of the contribution (including all
    personal information I submit with it, including my sign-off) is
    maintained indefinitely and may be redistributed consistent with
    this project or the open source license(s) involved.
```

Pull requests are blocked by CI unless the PR description includes a line
```
Signed-off-by: Name <email@address.com>
```

with the name and email replaced with the PR author's details. The sign-off
is given once, in the PR description, and is not required on every commit.
Since this project uses a PR template, authors just need to edit this value
in the PR description. Editing the description re-runs the check.
Dependabot PRs are exempt.

### Code Style
We use Ruff for Python formatting. Please run `ruff check .` before submitting your PR. Our CI/CD pipeline will also check this automatically.
