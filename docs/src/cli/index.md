# CLI reference

The `opencomplai` command comes from the `opencomplai-cli` package; each command has its own page below, and `opencomplai <command> --help` prints the same options.

**Typical order.** [`init`](init.md) writes the manifest, then
`opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci` gives the verdict, the
code scan and the per-article gap report in one run. After a failed check, `opencomplai gaps` prints the
per-article Met / Partial / Missing table and `opencomplai recommend` writes the next steps. `--scan-mode`
only sets the exit-code policy and never scans; see
[check: three flags that look alike](check.md#three-flags-that-look-alike) and
[Reading a failed result](check.md#reading-a-failed-result).

- [init](init.md): create a system manifest and set up the local signing keypair.
- [checker](checker.md): run the EU AI Act applicability checker.
- [validate-manifest](validate-manifest.md): validate a system manifest file against the required schema.
- [check](check.md): run a full compliance check against EU AI Act rules. Start with the table of `--scan-mode`, `--scan` and `--with-gaps`.
- [accept](accept.md): record that a person has accepted a system's high-risk classification.
- [scan](scan.md): cross-check the declared intended purpose against AI capability signals in the repository.
- [gaps](gaps.md): print a gap report for every target framework.
- [scope](scope.md): answer a framework pack's scope questions and see which requirements they take out.
- [scaffold](scaffold.md): write a framework pack's fill-in documents.
- [diff](diff.md): compare two compliance artifacts or gap reports.
- [rules changelog](rules.md): show the rule-set history.
- [controls](controls.md): operate the persistent control register.
- [incident](incident.md): record Art. 73 serious incidents locally and watch their deadlines.
- [agents](agents.md): offline view of the agent inventory declared in the system manifest.
- [recommend](recommend.md): write one remediation file per Missing or Partial requirement.
- [qms](qms.md): write a filled Art. 17 quality-management-system document.
- [fria](fria.md): draft an Art. 27 fundamental rights impact assessment.
- [report](report.md): render a single shareable HTML or PDF document.
- [risk classify](risk-classify.md): classify the risk level for an intended purpose.
- [verify-output](verify-output.md): verify an AI output claim against ground-truth sources.
- [verify](verify.md): check that a signed file is intact.
- [export](export.md): write one neutral evidence package, as JSON or CSV, for a governance tool to read.
- [generate](generate.md): write a model card, an impact assessment draft, an OSCAL document or a common-controls list.
- [docs generate](docs-generate.md): generate an Annex IV technical documentation dossier.
- [instructions generate](instructions-generate.md): draft the Art. 13(3) instructions for use.
- [sync metadata](sync-metadata.md): sync allowlisted compliance metadata to the Premium Dashboard.
- [dashboard](dashboard.md): manage enrollment in the Premium Dashboard (`withdraw`; `enroll` is hidden from `--help`).
- [serve](serve.md): start a tiny localhost dashboard.
- [eval](eval.md): run the pipeline evaluators.
- [push](push.md): publish a signed artifact to the Premium Dashboard.
- [attestations](attestations.md): download the attestation bundle `check` can merge into `framework_inputs`.
- [approve / resume](approve-resume.md): the human-in-the-loop hold.
- [keys](keys.md): manage the local Ed25519 signing keypair, and register its public key.
- [webhook](webhook.md): send the check result to a webhook, signed or as a Slack message.
- [ai](ai.md): choose and inspect the backend used by the AI intent scan.
- [info and version](info.md): show what is installed.
- [deployer-pack](deployer-pack.md): seal an instructions-for-use document into one portable file, or import a provider's pack as upstream evidence.
- [portfolio](portfolio.md): check several systems in one command.
- [Exit codes](exit-codes.md): the fixed, contractual exit codes for CI gating.
