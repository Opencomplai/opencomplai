# Roadmap

What we plan to build next in the open-source project: the engine, the CLI, the SDK,
the framework packs, the integrations and the docs. It is a plain list with links to the
issues where the work is discussed.

An item moves when the work or the review takes longer than expected, and an item can be
dropped. The [CHANGELOG](CHANGELOG.md) is the record of what shipped.

To propose something, start a Discussion in the
[Ideas category](https://github.com/Opencomplai/opencomplai/discussions). Issues labelled
[`help wanted`](https://github.com/Opencomplai/opencomplai/labels/help%20wanted) are open
to contributors; see [CONTRIBUTING.md](CONTRIBUTING.md) for how to claim one.

## Now (0.22)

0.22.0 is the current release. What the last releases added, in short:

- **Framework packs.** 24 frameworks. The [frameworks page](docs/src/frameworks/index.md)
  gives the status and row count of each. Nine are beta, and every mapping is pending
  external review.
- **Fewer false gaps (0.20).** EU AI Act Articles 12 to 14 apply only where the recorded role
  and risk tier call for them, and a manifest that does not target the EU AI Act gets no
  EU AI Act output.
- **Controls without a vault (0.21).** `opencomplai check --with-gaps` writes the controls
  block for users who run no evidence vault.
- **NIST AI RMF checks of its own (0.22).** Thirteen subcategories have a native check, and four new
  evaluators cover validity, drift, field performance and representativeness.
- **OSCAL export (0.22).** `generate oscal` passes the official NIST schema for OSCAL 1.1.2.
- **Scanner.** Java and Go imports and call sites, direct REST calls to more AI providers,
  and MCP server configs in more places.
- **Platforms.** Python 3.11 to 3.13, with unit tests on Linux, macOS and Windows.

The [CHANGELOG](CHANGELOG.md) has the detail of every release.

## Next

Work that is planned, in no fixed order. None of it has a release date. The larger pieces that
suit a mentored project are on the [project ideas](docs/src/community/ideas.md) page.

- **Framework packs.** More native evaluators for the NIST AI RMF measures that do not come
  from EU AI Act evidence ([#154](https://github.com/Opencomplai/opencomplai/issues/154)).
- **AI-use scanner.** A labelled benchmark corpus, contributed as code samples
  ([#155](https://github.com/Opencomplai/opencomplai/issues/155)).
- **Install channels.** Homebrew: the tap is published, and a test on macOS is still
  missing ([#147](https://github.com/Opencomplai/opencomplai/issues/147)). Windows packaging
  with winget and Scoop: manifest templates exist, nothing is published yet
  ([#148](https://github.com/Opencomplai/opencomplai/issues/148),
  [#149](https://github.com/Opencomplai/opencomplai/issues/149)). The wider install
  story is [#86](https://github.com/Opencomplai/opencomplai/issues/86).
- **CI integrations.** A CircleCI connector
  ([#67](https://github.com/Opencomplai/opencomplai/issues/67)), a Buildkite recipe
  ([#143](https://github.com/Opencomplai/opencomplai/issues/143)) and the CI recipes checked on
  real systems ([#144](https://github.com/Opencomplai/opencomplai/issues/144),
  [#145](https://github.com/Opencomplai/opencomplai/issues/145),
  [#146](https://github.com/Opencomplai/opencomplai/issues/146)).
- **Contributor experience.** Tracking issues
  [#138](https://github.com/Opencomplai/opencomplai/issues/138) and
  [#158](https://github.com/Opencomplai/opencomplai/issues/158), including reports from clean
  machines ([#115](https://github.com/Opencomplai/opencomplai/issues/115)), a reviewer role
  and a "state of the project" note
  ([#157](https://github.com/Opencomplai/opencomplai/issues/157)).

## Later

Ideas that need a design first. None is scheduled.

- German and French quickstart translations, only with named maintainers
  ([#156](https://github.com/Opencomplai/opencomplai/issues/156)).
- Contributor experience, months 4 to 6
  ([#159](https://github.com/Opencomplai/opencomplai/issues/159)).
