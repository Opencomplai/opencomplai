# Guides

Step-by-step tutorials and how-to guides for OpenComplAI. Each one can be followed end to end on 0.17.0.

## Start here

- [Customer workflow](customer-workflow.md) - From manifest to check to dossier, and what you owe as the provider
- [Fix a failed check](fix-a-failed-check.md) - From `control_fail` to a per-article gap list, templates and a re-run
- [Handle a modification halt](handle-a-modification-halt.md) - Exit 4: approve, resume and record the change
- [Share evidence with an auditor](share-evidence.md) - Sign, verify, report, export and compare results offline

## CI and automation

- [CI integration](ci-integration.md) - The recommended CI step, GitHub Actions and GitLab CI
- [GitHub Action](github-action.md) - The packaged Action, its inputs and the strict preset
- [CI for GitLab and Azure](ci-gitlab-azure.md) - The GitLab component and the Azure Pipelines template
- [CI recipes for other systems](ci-recipes.md) - Jenkins, Bitbucket, CircleCI, scheduled re-runs and more
- [Framework gates](framework-gates.md) - Gate a pull request on one framework
- [Pre-commit integration](pre-commit.md) - Run a scan or the check before each commit
- [Project configuration](configuration.md) - `opencomplai.yaml` defaults
- [CI code scanning (SARIF)](sarif-integration.md) - Show findings in GitHub code scanning
- [Performance](performance.md) - How long a check takes and how to keep it quick

## Running the service stack

- [Authentication](authentication.md) - How to authenticate and manage API keys
- [API Basics](api-basics.md) - Understanding requests, responses, and pagination
- [Error Handling](error-handling.md) - Exit codes, failed controls and API errors
- [Deployment](deployment.md) - Deploy OpenComplAI to production
- [Security](security.md) - Security best practices

## Alongside other tools

- [Works alongside other tools](works-alongside.md) - Promptfoo, agent governance and GRC platforms: what each does and what OpenComplAI adds

## Quick Links

- [API Reference](../api/index.md) - Complete API documentation
- [Code Examples](../examples/index.md) - Working code samples
- [Troubleshooting](../troubleshooting/index.md) - Common issues and solutions

## Getting Help

If you can't find what you're looking for, see [Troubleshooting](../troubleshooting/index.md). If a check failed and
shows no details, start with
[My check failed but shows no details](../troubleshooting/common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null).
