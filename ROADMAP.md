# Roadmap

What we plan to build next in the open-source project: the engine, the CLI, the SDK,
the framework packs, the integrations and the docs. It is a plain list with links to the
issues where the work is discussed.

Dates are targets, not promises. An item moves when the work or the review takes longer
than expected, and an item can be dropped. The [CHANGELOG](CHANGELOG.md) is the record of
what shipped.

To propose something, start a Discussion in the
[Ideas category](https://github.com/Opencomplai/opencomplai/discussions). Issues labelled
[`help wanted`](https://github.com/Opencomplai/opencomplai/labels/help%20wanted) are open
to contributors; see [CONTRIBUTING.md](CONTRIBUTING.md) for how to claim one.

## Now (0.17)

- **UK agentic pack (`UK_AGENTIC`, beta).** Eight checks on declared AI agents, new optional
  agent fields in the manifest, `opencomplai scaffold` and `agents report --profile uk`.
  A beta: the wording and the references to UK rules are pending legal review. See the
  [pack page](docs/src/frameworks/uk-agentic.md) and the 0.17.0 entry in the
  [CHANGELOG](CHANGELOG.md).
- **CLI command split.** The command bodies move out of `main.py` into
  `opencomplai_cli/commands/`, with no change in behaviour ([#69](https://github.com/Opencomplai/opencomplai/issues/69)).
- **Contributor experience, weeks 1 to 6.** Tracking issue
  [#138](https://github.com/Opencomplai/opencomplai/issues/138); this roadmap is
  [#112](https://github.com/Opencomplai/opencomplai/issues/112), the contributors page is
  [#114](https://github.com/Opencomplai/opencomplai/issues/114) and the project ideas page
  is [#153](https://github.com/Opencomplai/opencomplai/issues/153).

## Next

- **Framework packs.** Native evaluators for the NIST AI RMF measures that do not come
  from EU AI Act evidence ([#154](https://github.com/Opencomplai/opencomplai/issues/154)).
  The [frameworks page](docs/src/frameworks/index.md) lists the status and row count of
  each pack.
- **AI-use scanner.** A labelled benchmark corpus, contributed as code samples
  ([#155](https://github.com/Opencomplai/opencomplai/issues/155)).
- **Install channels.** Homebrew ([#147](https://github.com/Opencomplai/opencomplai/issues/147)),
  Windows packaging with winget and Scoop
  ([#148](https://github.com/Opencomplai/opencomplai/issues/148),
  [#149](https://github.com/Opencomplai/opencomplai/issues/149)) and the wider install
  story ([#86](https://github.com/Opencomplai/opencomplai/issues/86)).
- **CI integrations.** A CircleCI connector
  ([#67](https://github.com/Opencomplai/opencomplai/issues/67)), the CI recipes checked on
  real systems ([#144](https://github.com/Opencomplai/opencomplai/issues/144),
  [#145](https://github.com/Opencomplai/opencomplai/issues/145),
  [#146](https://github.com/Opencomplai/opencomplai/issues/146)), Python tests on macOS and
  Windows ([#150](https://github.com/Opencomplai/opencomplai/issues/150)) and a docs
  build on every pull request ([#120](https://github.com/Opencomplai/opencomplai/issues/120)).
- **Contributor experience, weeks 7 to 12.** Tracking issue
  [#158](https://github.com/Opencomplai/opencomplai/issues/158), including a reviewer role
  and a "state of the project" note
  ([#157](https://github.com/Opencomplai/opencomplai/issues/157)).

## Later

Ideas that need a design first. None is scheduled.

- German and French quickstart translations, only with named maintainers
  ([#156](https://github.com/Opencomplai/opencomplai/issues/156)).
- Contributor experience, months 4 to 6
  ([#159](https://github.com/Opencomplai/opencomplai/issues/159)).
