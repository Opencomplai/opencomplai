# Project ideas

Larger pieces of work that need a few weeks to a few months. They suit a student in a mentorship
programme or a contributor who wants one project to own. Whether the project applies to a programme
is a separate decision for the maintainers.

For something you can finish in a day, use the
[good first issues](https://github.com/Opencomplai/opencomplai/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).
For what is planned and in which order, see the
[roadmap](https://github.com/Opencomplai/opencomplai/blob/main/ROADMAP.md).

## How to take one

1. Read the first issue or file that the idea names.
2. Comment on its issue, or start a [Discussion](https://github.com/Opencomplai/opencomplai/discussions)
   when the issue is not written yet. Say what you would do first and how much time you have.
3. Wait for a reply before you write code. A maintainer agrees the scope and says who can mentor.
4. Follow [Contributing](../contributing/index.md) for setup, sign-off and review.

Sizes are rough: **small** is two to three weeks, **medium** is one to two months, **large** is three
months or more, all part time. "Mentor" names the area a mentor must know, not a person.

## Framework packs and engine

### Native checks for NIST AI RMF

Most NIST AI RMF rows are read from EU AI Act evidence, and 16 of the 72 are decided by an attestation
alone. The outcome is a table of which rows could be checked from evidence of their own, an agreed
design note, and one row built end to end.

- **Skills:** Python, reading a framework closely, clear writing
- **Size:** large
- **Start with:** [#154](https://github.com/Opencomplai/opencomplai/issues/154) and [NIST AI RMF](../concepts/nist-ai-rmf.md)
- **Mentor:** framework packs and the assessment engine

### More evidence checks for the ISO/IEC 27001 and SOC 2 packs

Both packs ship, but many rows take only an attestation: 43 of 118 ISO/IEC 27001 rows and 32 of 61
SOC 2 rows are checked from evidence. The outcome is a set of new file checks, each with tests, for rows
where a document in the repository is real evidence.

- **Skills:** Python, some experience of security audits. Use your own words only: the text of the
  standards must not be copied into the repository
- **Size:** medium
- **Start with:** [Adding Framework Packs](../contributing/adding-framework-packs.md) and the status table in
  [Frameworks](../frameworks/index.md). The issue will be written when someone wants to start
- **Mentor:** framework packs and information security

## AI-use scanner

### A broader benchmark for the scanner

The scanner is measured on small labelled programs written for the purpose, so the numbers say little
about real repositories. The outcome is a gap list per language and category, a guide to adding a sample,
and new samples with their source and licence.

- **Skills:** reading code in several languages, careful labelling, basic Python
- **Size:** medium
- **Start with:** [#155](https://github.com/Opencomplai/opencomplai/issues/155) and [Annex III detection benchmark](../concepts/annex-iii-benchmark.md)
- **Mentor:** scanner and evaluation

### A real parser for JavaScript and TypeScript

The scanner reads JavaScript and TypeScript with regular expressions, so it misses computed imports. The
outcome is a first version of the parser described in the design spike, compared with the current extractor
on the benchmark.

- **Skills:** Python, JavaScript or TypeScript, parsers
- **Size:** large
- **Start with:** `docs/design/js-ts-scanning-spike.md` in the repository. The issue will be written once a
  maintainer has agreed the scope
- **Mentor:** scanner

## Integrations and install

### A CircleCI connector

The CLI has connectors for GitHub Actions and GitLab CI only. The outcome is a CircleCI connector with the
same public interface, tests and documentation.

- **Skills:** Python, CircleCI
- **Size:** small to medium
- **Start with:** [#67](https://github.com/Opencomplai/opencomplai/issues/67) and `packages/cli/src/opencomplai_cli/connectors/`. Running the
  CircleCI recipe first ([#146](https://github.com/Opencomplai/opencomplai/issues/146)) shows what the connector has to produce
- **Mentor:** CLI and CI systems

### CI recipes that are proven to work

The Jenkins, Bitbucket Pipelines and CircleCI recipes have no recorded run on the real systems, and
Buildkite has no recipe. The outcome is four recipes that ran unchanged on a clean project, with the
versions written down.

- **Skills:** CI systems, shell, clear writing
- **Size:** small
- **Start with:** [#144](https://github.com/Opencomplai/opencomplai/issues/144), [#145](https://github.com/Opencomplai/opencomplai/issues/145), [#146](https://github.com/Opencomplai/opencomplai/issues/146), [#143](https://github.com/Opencomplai/opencomplai/issues/143) and
  [CI recipes](../guides/ci-recipes.md)
- **Mentor:** CI systems

### Simple install on every system

Install scripts ship with each release, the Homebrew formula is untested on macOS, and nothing is published
to winget or Scoop. The outcome is one tested install path per operating system, with an update step that is
part of each release.

- **Skills:** packaging on macOS or Windows, shell or PowerShell
- **Size:** medium
- **Start with:** [#86](https://github.com/Opencomplai/opencomplai/issues/86), [#147](https://github.com/Opencomplai/opencomplai/issues/147) for Homebrew, and `packaging/README.md`. The Windows
  decision ([#148](https://github.com/Opencomplai/opencomplai/issues/148)) is already claimed, so ask there before you start on Windows
- **Mentor:** packaging and releases

## Quality and documentation

### A coverage floor that only goes up

CI prints test coverage for the engine and the CLI, but a pull request that lowers it still passes. The
outcome is a recorded floor per package, a check that fails below it, and tests for the weakest modules.

- **Skills:** Python, pytest, GitHub Actions
- **Size:** small
- **Start with:** `.github/workflows/ci-python.yml` and [Testing](../contributing/testing.md). The issue will be written
  when someone wants to start
- **Mentor:** engine and CI

### German and French quickstart

The outcome is the quick start in both languages and a check that flags a translated page when the English
page changes. This starts only when two people per language agree to review each release.

- **Skills:** German or French as a first language, EU AI Act terms in that language, basic Python
- **Size:** small to start, then a short review at each release
- **Start with:** [#156](https://github.com/Opencomplai/opencomplai/issues/156)
- **Mentor:** documentation

## Add an idea

Propose it in the [Ideas category](https://github.com/Opencomplai/opencomplai/discussions) first. An idea is
listed here once a maintainer agrees that the project would accept the result.
