# Changelog

All notable changes to Opencomplai are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this
project follows [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

## [0.22.0] — 2026-12-22

### Added

- Four evaluators that run on optional sample-set fields: `EVAL_VALIDITY_V1` (accuracy against a floor,
  overall and per condition), `EVAL_DRIFT_V1` (production scores against the reference scores),
  `EVAL_FIELD_PERFORMANCE_V1` (accuracy in production against the reference) and `EVAL_REPRESENTATIVENESS_V1`
  (group shares against the population you declare). The new fields are `conditions`, `production_predictions`,
  `production_labels` and `reference_distribution`. Every limit can be overridden in `threshold_overrides`. With
  fewer than 30 samples the validity and field-performance evaluators are skipped. They are also skipped when the
  scores are percentages, logits or class ids, or when the labels do not have two values such as 0 and 1 or -1 and 1. A few
  odd values in a good set do not skip them: a failure still fails, and a pass does not count. State the score from which your model decides yes
  as `positive_cut_off` in `threshold_overrides`: without it a pass on scores such as 0.9 reads `Unverified`, because
  0.5 is then only assumed. Decisions (0 and 1, or -1 and 1) need none; scores such as 0.0004 are not decisions. A
  condition slice under 30 samples is named as not checked, and a pass then reads `Unverified`. Drift is skipped with
  `scores_in_one_drift_bin` when every score falls in one bin of width 0.1, where it cannot see a shift.
- `tools/packs/compare_exit_codes.py` runs the CLI of two versions over old-style inputs and lists every run that
  passed before and fails now. It also lists every failure that ended, at each gate level, with the text of both
  versions. `--random N --seed S` does the same over random inputs.
- Each evaluator result in `eval-report.json` has `metrics`: every metric, and why it was not measured if it was
  not. `advisory` marks a result nobody asked for: it warns at most. `eval` and `check` print a `not measured:` line for
  each, and `check` now lists the skipped evaluators with their reasons, as `eval` did.
- Thirteen NIST AI RMF subcategories gain a check of their own: MAP 2.2, 2.3, 3.5, 4.1 and 4.2, MEASURE 1.2, 2.1,
  2.4, 2.5 and 4.3, and MANAGE 2.4, 3.1 and 3.2. They read the sample set, the manifest, the scan and the
  repository. These are the project's own deterministic checks, not a NIST method, and the rows are labelled
  `mapping not yet reviewed`. A run that gives none of the inputs reads as before, row by row. See
  [NIST AI RMF](docs/src/concepts/nist-ai-rmf.md#native-checks).
- Framework packs may give a `manifest` source the role `corroborating`. A `manifest` source of a pack supports a row
  and never decides it: it makes no row `Met`, `Partial` or `Missing`.

### Changed

- **NIST AI RMF: a passed classification rule no longer makes a row `Met`.** The Art. 6 and Art. 25 rules pass when they
  find nothing, which says which duties apply and is no evidence of a NIST outcome. In an empty project GOVERN 6.2 and
  MANAGE 3.1 read `Met` for that reason alone. They now read `Unverified` until you attest them, and GOVERN 6.1, MAP 1.1,
  3.3, 4.1 and 4.2 can no longer pass that way either. All seven take an attestation. `gaps --gate-fail-on unverified`
  and `diff --fail-on-regression` against an older report can fail on these rows. A failed rule still counts.
- Framework mappings: about 180 links, notes and labels are corrected across 22 packs after a check against the
  sources. The rows stay labelled `mapping not yet reviewed`, and 42 NIST AI RMF, ISO/IEC 42001 and ISO/IEC 27090 rows
  that a reviewer had confirmed carry that label again until the new text is confirmed. In NIST AI RMF, MANAGE 4.1 and
  4.3 gain Art. 20 and MANAGE 2.4 gains Art. 26, so MANAGE 4.1 and 4.3 read `Unverified` at best while Art. 20 applies.
- DORA: a new answer, `full_framework_applies`. Set it to `false` for a small entity under Art. 16(1) and the 17
  rows of the full framework leave the report. Without the answer nothing changes.
- ETSI EN 304 223: 5.1.2-4, 5.2.1-4.2, 5.2.3-2 and 5.2.4-3 take an attestation only, because the file they looked for
  does not show what the row asks. Without an attestation they read `Unverified` where they read `Missing` or
  `Partial`; an attested row that read `Partial` for want of that file now reads `Met`.
- `gaps --map-to`: DORA Chapter III moves from Art. 12 to Art. 73, Art. 12 points to DORA Art. 10, and Art. 15 gains DORA
  Arts 7 and 9-12 and, for credit models, EBA/GL/2020/06.
- Dates: the Colorado rules (4 CCR 904-6) were adopted and take effect on 14 January 2027, and the two EBA timeline
  entries say what is confirmed. EIOPA now names insurance intermediaries and prohibited systems.
- `generate oscal` refuses an artifact without a timestamp that has a UTC offset (exit `2`), writes timestamps in
  UTC, and points `import-ap` at a "No assessment plan" resource in the same file, as OSCAL requires.
- **If you change nothing, a run that passed before still passes** with these evaluators and native checks, at every
  gate level. (The NIST AI RMF correction above is separate and can turn a passing row.) The one exception is a sample
  set that already held a key with one of the new names (the four new fields, or a new override such as `validity_min`,
  `positive_cut_off` or `drift_max`), which had no meaning before. A well-formed value now counts as asking for the new
  check, so a `validity_min` that the accuracy does not meet fails the run. A value that cannot be used is ignored with a
  warning. Some rows can read
  `Unverified` where they read `Met`, as described below, and `opencomplai diff --fail-on-regression` against a
  report from an older version counts that as worse.
- A sample set with `predictions` and `labels` now also runs `EVAL_VALIDITY_V1` when the manifest's
  `performance_metrics` declares an `accuracy` between 0 and 1 and the set has 30 samples or more. It needs a `positive_cut_off`, or predictions that are decisions; otherwise it is skipped. Accuracy below it is a warning: it never fails `check`, `eval` or a gate, and MEASURE 2.5 reads `Unverified` at best. To
  fail a run, put your own `validity_min` in the sample set's `threshold_overrides`.
- With `--target NIST_AI_RMF` and `--scan`, MAP 4.1, MAP 4.2, MANAGE 3.1 and MANAGE 3.2 say in their rationale which
  third-party AI components no vendor register, or no SBOM or pin file, names. A row that read `Met` then reads
  `Unverified`. The scan is a heuristic, so these checks never read `Partial` or `Missing` and never fail
  `--gate NIST_AI_RMF`. Your own model files are not counted, and an API host or key counts as its provider.
- A manifest that already declares `human_oversight`, `known_limitations` or `metrics_appropriateness_rationale`
  can change the rationale of MAP 2.2, MAP 3.5, MEASURE 1.2, MEASURE 2.5 and MANAGE 2.4. A row you attested reads
  `Unverified` when the rationale does not name every declared metric (MEASURE 1.2), or when no role says it can
  intervene or no escalation path is declared (MANAGE 2.4). When every role says `"can_intervene": false`, the
  rationale of MANAGE 2.4 says so.
- A pass from the bundled bias probe (`use_bundled_bias_probe`) now reads `Unverified`, never `Met`. The probe is
  synthetic data and says nothing about your system. A failure on it reads
  `Unverified` in a row it decides, and the run still fails. This changes EU AI Act Art. 10 and the
  rows of other frameworks that read the bias evaluator. No gate fails on it. A run on your own `predictions` is not affected. The probe's
  result carries the finding `bundled_bias_probe`, so its evidence hash changes.
- The bias evaluator says what it could not measure, and the row then reads `Unverified` where it read `Met`. No gate
  fails on that, and a disparate impact ratio below the limit still fails:
    - Percentages, logits and class ids were compared with 0.5, so the check passed or failed whatever the numbers were. A
      pass on them no longer counts. A run that failed on them is skipped with `scores_outside_0_1` and no longer fails.
    - Up to a quarter of unusable scores (a missing number, a value outside 0 to 1) does not change the kind of data. The
      rest is measured, so a failure still fails, and a pass does not count. A rounding error such as 1.0000001 is read as 1.
    - It now reads `positive_cut_off`. Scores such as 0.9 without one give no `Met`, as 0.5 is only assumed. Decisions
      of 0 and 1 or -1 and 1 need none.
    - One group only, or fewer than two groups of 20 samples or more, is no comparison: it gives no `Met` and no
      score. The same holds when no sample is selected in any group. Groups that are too small still give a warning.
    - When the labels do not have two values, or fewer than two groups have a positive label, the equal
      opportunity gap is not measured. The ratio still counts.
- The calibration evaluator follows the same rule. A pass on percentages or logits, which it cut to 0 or 1, no longer
  counts, and a run that failed on such numbers is skipped with `scores_outside_0_1` or `labels_outside_0_1`. It
  read a label of -1 as a rate, so a good model failed: use labels of 0 and 1. Predictions of -1 and 1 are read as 0 and
  1, as before, and an infinite score is still read as 0 or 1. A missing score (`NaN`) stopped the run with an error,
  a missing label gave a pass with no score, and an infinite label a failure. All three are now skipped with
  `values_not_finite`.
- Own `predictions` under the id of the bundled seed corpus are measured like any others, and can read `Met`. A pass on
  the seed prompts still reads `Partial`, and the rationale now says why.
- An attested row whose only support was a pass that no longer counts reads `Unverified`, and the rationale names every other
  check of the row that is not met. In every other case a failed check, such as an empty `SECURITY.md`, keeps the row at
  `Partial`, whatever the sample set holds.
- The rationale of a row says what its evaluator could not measure, also when another source decides the row.
- The Annex IV dossier reports only what measured your system. It no longer lists a score for an evaluator that was
  skipped (it printed `1.0`), that ran on data bundled with the tool, or that could not measure every metric.
  `eval_overall_outcome` counts a pass only when it was measured: it stays empty when nothing is left (it printed
  `pass`). A failure or a warning on your data is always listed. Without an evaluation report `eval_set_version`
  stays empty too. An `eval-report.json` saved by an older version does not say what its bias and calibration scores
  measured, so they are left out: run `check` again before you generate the dossier.
- The overall outcome of an evaluation is `skipped` when no evaluator measured your system: every one was skipped, or
  all that passed was not measured, such as the bundled probe. It was `pass`. The exit code stays `0`.
- The evaluator set version is `1.1.0`, so `eval_run_id` changes, and `eval` lists the four new evaluators among the
  skipped ones when their fields are absent. The NIST AI RMF data version changes. EU AI Act results change only for the bias evaluator, as described above.
- A sample set whose lists differ in length makes `gaps`, `check`, `eval` and `recommend` exit `2` with a message; it
  failed with an error before. Values of the new fields and override keys that cannot be used never stop a run: they are ignored, and the command prints a warning that names them.

### Fixed

- `generate oscal` now writes a file that passes the official NIST JSON schema for OSCAL 1.1.2, and the tests
  check this for every built-in framework pack. Earlier files did not pass it: they held empty lists, empty or
  multi-line property values, and a `remarks` field on each excluded control, which OSCAL does not allow. The
  reasons for excluded rows are now in the `remarks` of the control selection.
- `generate oscal` writes the EU AI Act result once when a run covers several frameworks (it was there twice),
  and works for a run that does not cover the EU AI Act (it exited `2`). It still refuses an artifact whose
  framework entries hold no report.

## [0.21.0] — 2026-12-10

### Changed

- `check --with-gaps` now writes the artifact's `controls` block when no evidence vault is configured
  (`OPENCOMPLAI_VAULT_URL` unset), so open-source users without a vault get one too. It is worked out the same
  way as with a vault, with no owners. Control ids are worked out exactly as with a vault, so adding a vault
  later keeps them. Renaming the system id changes every id (see Controls in the docs).
- Without `--incident-register`, `check` looks for `incident-register.json` next to the manifest first, then in
  `--repo-root`, then in the current folder. The `incident` commands look next to `--manifest` first, then in
  the current folder, and `incident declare` starts a new register next to the manifest when none exists; the
  signed incident log stays beside the register. The `incident` commands other than `declare`, `status` and
  `export` gain `--manifest` for this. A register path given with `--incident-register` or `--file` that does
  not exist now prints a warning; `check` still exits as before.

## [0.20.0] — 2026-12-08

### Changed

- EU AI Act Arts. 12, 13 and 14 apply only with the checker obligation `provider_high_risk` or
  `deployer_high_risk`, like Arts. 9 to 11. A recorded checker session without either moves them to the gap
  report's `not_applicable` list with the reason, so a limited-risk system no longer shows them as missing.
  Without a checker session nothing moves.
- As a result, ten NIST AI RMF subcategories mapped only to articles that may be not applicable (GOVERN 3.2,
  GOVERN 4.2, MAP 2.2, MAP 3.5, MEASURE 2.4, 2.8, 2.9 and 3.1, MANAGE 1.4 and 2.4) take an attestation under
  `framework_inputs.NIST_AI_RMF.attested`. It counts only in a run where none of their EU AI Act articles apply.
  The EU AI Act and NIST AI RMF data versions change.
- `check --with-gaps` and `gaps` say, when no checker session is recorded, how many EU AI Act articles apply
  only to some roles or risk tiers, and how to filter them with `opencomplai checker`.
- A manifest that leaves `compliance_target` out, and whose `compliance_targets` name neither `EU_AI_ACT` nor a
  framework derived from it (such as `NIST_AI_RMF`), gets no EU AI Act output from `check --with-gaps`: no
  `gap_report`, no EU controls, no regulatory timeline and no checker-session warning. Its other frameworks are
  assessed as before. A manifest that writes `compliance_target`, as `init` does, and a run with `--target`
  naming the EU AI Act or NIST AI RMF, keep the EU AI Act output. `check` prints "EU AI Act not assessed" on
  every such run; add `EU_AI_ACT` to `compliance_targets` if the system is an AI system.

## [0.19.0] — 2026-12-07

### Added

- `verify --kind resilience-results` checks the results file written by the agentic resilience harness
  (`python -m opencomplai.resilience run`): the content hash, then the signature. Exit codes are the usual ones: `0`
  verified, `1` unsigned or invalid (a changed file is invalid even when unsigned), `2` bad input.

### Changed

- The scanner reads a direct REST call to the xAI, Mistral, Groq, Cohere, Together, Fireworks, Perplexity, AI21 and
  Azure OpenAI APIs as LLM inference, as it already did for Gemini, OpenAI and Anthropic. `XAI_API_KEY` and
  `api.x.ai` are new config signals.

### Fixed

- Manifest files saved with a UTF-8 byte order mark (Windows PowerShell 5.1 `Set-Content -Encoding utf8`, Notepad)
  are accepted by every command that reads a manifest, instead of failing with "Unexpected UTF-8 BOM".
- The `.ocignore` that `scan` and `check --scan` create imports only the `.gitignore` lines the v1 pattern
  subset can express. An anchored literal such as `/node_modules` becomes `node_modules/`; negations, `**` lines,
  anchored globs and any pattern a negation re-includes from are left out, so those paths are scanned, and are listed
  in a comment at the end of the file. The bootstrap no longer writes lines the parser then rejects with a warning.
- The default `.ocignore` template no longer lists paths specific to the Opencomplai repository.
- A binary file over `max_bytes_per_file` (an image, a video) is skipped as `oversized_binary` instead of failing
  the scan with `CODE_CORROBORATION_GAP`. Source text and model files over the limit still fail the scan.
- When a scan error fails `check` with `CODE_CORROBORATION_GAP`, `check` now prints the scan and detector errors
  behind it on stderr.
- Regulatory-timeline lines in `check`, `gaps`, `checker` and the HTML report no longer end in an internal
  review note. Source and confidence are unchanged.
- Review notes in `gaps`, `qms`, `rules`, `incident`, the agent report, the GPAI training pack, the instructions
  for use and the GPAI recommend templates now say `needs review` or `legal review` instead of naming an internal
  role. The `needs_founder_review` JSON field keeps its name; only its schema title changes, to `Needs Review`.
- `checker --write-manifest` on an existing manifest: when the run records several roles and the manifest's
  `operator_role` is not one of them, `operator_role` becomes the provider-like role (`provider`, then
  `product_manufacturer`, then `deployer`) instead of staying stale. `--intended-purpose` help now says that an
  existing manifest keeps its own value and is not prompted for it.
- `checker --answers`: an unknown `e1_entity_type` in the answers file exits 2 with a one-line error, as an unknown
  `--entity-type` does, instead of a Python traceback (exit 1).

## [0.18.1] — 2026-12-06

### Added

- `agents register` adds a derived `system_role` to each row: `provider`, `deployer`, `mixed` or `unknown`, worked out
  from the operator roles declared on the systems the agent is linked to. It is the last column of the CSV export and a
  new field after the digest in the JSON export. It is not a legal determination of your role. Digests and revisions
  recorded with 0.18.0 are unchanged, and a change of operator role alone does not bump a revision.

### Changed

- `UK_FCA_AI_CONTROLS` (beta): a row that reaches Met through an attestation now reads **Met (attested)** in the `gaps`
  and `check` framework tables, the HTML report and the PDF report. The status stays `met` in JSON, CSV, SARIF, JUnit
  and the artifact. `UK_AGENTIC` never returns Met, and every other pack prints MET as before. Wording pending legal
  review.
- `UK_AGENTIC` (beta): warning-code detail text revised for `heuristic_match`, `approval_not_evidenced`,
  `deployer_role_unset`, `mandate_expiring`, `business_owner_missing`, `technical_owner_missing`,
  `limit_key_nonstandard` and `possible_regulated_activity`. The UKA-01 message no longer points to a UK track in the
  assessment checker: it says UK checker questions are planned. Codes, labels, order and gate behaviour are unchanged.
  Wording pending legal review.
- `UK_AGENTIC` UKA-02: when an agent's tools leave `side_effects` unset, the `no_decision_log` message now says to set
  `side_effects: false` on tools that cannot take actions, which takes the agent out of scope.
- Docs: the `UK_FCA_AI_CONTROLS` page cites Handbook conditions row by row and lists the attestation-only rows; the CLI
  pages describe the `UK_AGENTIC` gate in `check` and its exit codes; examples use role titles and role mailboxes.

## [0.18.0] — 2026-12-01

### Breaking

- **Some CRA and NIS2 rows can read lower: Met becomes Partial, or Partial becomes Missing.** Five rows now read
  the SBOM and vulnerability scan reports your CI writes, and the checks are marked `required` (see the Added entry on
  CRA and NIS2). Where the report is missing, stale, empty or has open findings, an attested row reads Partial, and an unattested one follows the worst check. Generate
  the reports before `opencomplai check`; the row's rationale names the check that failed. See "Upgrading to 0.18".
- **`scan` exits `1` when the opt-in unapproved-AI-endpoint policy finds a row.** Only when
  `scan.ai_endpoint_policy.approved_providers` is set in `opencomplai.yaml`, at any `--fail-on` level. Without the setting
  nothing changes.
- **Eight `ISO_IEC_42001` rows now also look for a document in the repository.** An attested row with no such document
  reads Partial instead of Met (see the Changed entry on ISO/IEC 42001).
- **`models[].hosting`, `prompt_sha256` and `prompt_ref` are rejected by CLIs before 0.18.0.** The agent models reject unknown keys, so a CLI older than
  0.18.0 (0.17.0 included) exits 2 with `Extra inputs are not permitted` on a manifest that declares any of them.
  Upgrade every machine, CI image and pinned GitHub Action version that reads the manifest to 0.18.0 before you add
  the fields. A manifest without them is unchanged.
- **An existing `.ocignore` still hides `.vscode/` and `.cursor/`.** Only a `.ocignore` created by 0.18.0 or
  later leaves those folders out of its defaults. If your file was created earlier, remove the `.vscode/` and
  `.cursor/` lines to let `scan` read their MCP configs.

### Added

- `scan` now also reads call sites in `.java` and `.go` files, in a file that has an AI SDK import (the same
  imports it already reports). A Java or Go call such as `scorer.creditScore(x)` can now reach the intent path and be
  proposed for an Annex III area, as the Python and JavaScript equivalents are. Declarations, keywords, annotations and
  the contents of strings and comments are not calls. A mixed-case name (`creditScore`) is split into words before it is
  compared with the code signals, which also helps JavaScript and TypeScript names; a name is still matched as a whole.
  No benchmark count moved (precision and recall are unchanged on the training, held-out and areas 3 to 8 sets).
  Heuristic (regexes, not a parser), so a person confirms each proposal.
- Python 3.13 is now listed as supported and tested, and the unit tests also run on macOS and Windows (Python 3.12)
  for pull requests that change the packages.

- Releases from 0.18.0 carry `install.sh` and `install.ps1` as attachments. They install the matching `opencomplai` version as an
  isolated tool with `uv tool install`, or `pipx install` when uv is absent. Scoop and winget manifest templates for the
  same release live in `packaging/`; neither is published to a package manager yet, and there is no standalone binary.

- `opencomplai webhook send` posts the verdict of a check (system, commit, result, failed control ids; no evidence)
  to `OPENCOMPLAI_WEBHOOK_URL`, opt-in and never run by `check` itself. The default `json` format is signed with a
  timestamped HMAC-SHA256 (`X-OpenComplAI-Signature: t=<unix seconds>,v1=<hex>`, keyed with
  `OPENCOMPLAI_WEBHOOK_SECRET`), and `--format slack` sends a Slack incoming-webhook message. The CI recipes show it
  after the GitHub Action, and the Jira route.

- `opencomplai keys register` sends your public signing key (never the secret half) to the endpoint you push to, so a
  signed push verifies instead of failing with `SIGNATURE_INVALID`. Safe to run again; it needs `OPENCOMPLAI_API_KEY`
  and the ingest URL variable, as `push` does; a 403 means the key is not admin-scoped. The CI recipes now say how to set up the `OPENCOMPLAI_SIGNING_KEY`
  secret and register its public half.
- `opencomplai attestations import FILE.csv` adds the rows of a CSV tracker to the manifest as attestation records
  (requirement, statement, attested by, date, optional expiry and evidence pointers). The framework id is read from the
  row, duplicates follow `--on-duplicate error|skip|replace`, and any problem lists its line and writes nothing. CSV
  only; the format is on the new Evidence import format page.

- `opencomplai controls queue` lists a system's controls with missing, stale or pending evidence, each with its owner and
  deadline (overdue first), and `controls assign` takes `--due-at` to set that deadline. Both read and write the control
  register as before and need the evidence vault.

- Agent change ledger. `opencomplai agents record-changes` appends one signed, hash-chained entry per changed agent and
  facet (tools, models, permissions, limits, config) whenever the declared inventory differs from the last record, and
  `opencomplai agents state --as-of DATE` rebuilds each agent's declared state on that date. Nothing runs unless you
  call it; a ledger that does not verify is refused.

- Human-oversight evidence records for AI actions. `opencomplai agents review --seq N --reviewer ... --decision approved|rejected`
  records who reviewed one logged run of an approval-gated tool, when, and the decision, in the signed oversight log;
  the acting agent and every inventory agent are refused as reviewer. With `gaps --oversight-evidence` or
  `check --oversight-evidence` (off by default) the Art. 14 oversight and agent rows can read Met when every logged
  run of an approval-gated tool has a valid record and both log chains verify; otherwise they stay Partial. The scope
  and the reviewer rule are flagged low-confidence for review.

- `opencomplai incident`: optional NIS2 Art. 23 reporting timelines (24 hours early warning, 72 hours notification,
  final report one month after the notification) beside the Art. 73 clock. Opt in with `incident declare --nis2` or
  `incident nis2 --id`, record a submission with `incident notify --nis2-stage`; `status` and the exports show the due
  times. Off by default, record only (nothing is sent), and the periods are flagged low-confidence for review.
- `opencomplai agents register`: export the agentic autonomy register as JSON or CSV, one entry per declared agent
  (purpose, autonomy, owner roles, accountable senior manager role, tools, data scope, limits, human checkpoints,
  stop control). `--previous` carries each agent's revision forward when its content is unchanged. New optional
  agent fields `purpose`, `data_scope` and `human_checkpoints` in `agent_inventory`. Declared, not verified.

- ISO/IEC 27090: scope suggestions read from the manifest. When every model in `agent_inventory` is declared with
  `hosting: third_party_api` and the manifest describes no training data, `opencomplai scope ISO_IEC_27090` and
  `gaps --target ISO_IEC_27090` suggest `trains_models = false` and list the rows that answer would take out
  (the JSON output carries them under `suggestions`). A suggestion is never applied: every row stays in the report
  until you record the answer yourself, and an answer you have already given is never suggested over. Nothing
  suggests an answer for `uses_retrieval` or `public_api`, and none for supply chain (5.5, B.3), which libraries and
  datasets bring even when no model is a third party's.

- ISO/IEC 27090: prefill suggestions from a customer's ISO/IEC 27001 and SOC 2 attestations. A 27090 row maps to
  ISO/IEC 27001 Annex A and SOC 2 control ids; when `framework_inputs.ISO_IEC_27001.attested` or
  `framework_inputs.SOC_2.attested` holds a current attestation for a mapped control, `gaps --target ISO_IEC_27090`
  prints "prefill from <control>" on that row, with how many of its mapped controls are attested (and a `suggestions`
  object with `prefill` in the JSON output). Only attestations count, not what a probe found, and an expired one
  (`valid_until` before today) does not. A prefill never changes a row: it stays Unverified, never Met, until you
  record a 27090 attestation yourself, and a row you already attested or excluded is left out.

- ISO/IEC 27090: a `jtc21` field on every row for CEN-CENELEC JTC 21 work items, and a JTC 21 column in the row
  table and in Framework mappings. It is empty: the engine's JTC 21 data says which AI Act article each work item
  covers, not which 27090 clauses relate to it, so no row is mapped. Pack authors can fill the field with ids of
  the harmonised standards catalogue; `validate_pack.py` rejects an id that is not in it. Annex B numbering
  (B.2 to B.7) stays provisional until the licensed standard has been read.

- CRA and NIS2: five rows now read the reports your CI already writes instead of only looking for file names.
  `sbom_report` reads a CycloneDX or SPDX JSON SBOM (CRA Annex I Part II (1), NIS2 Art. 21(2)(d)), and
  `vuln_scan_fixed` and `vuln_scan_clean` read a pip-audit, osv-scanner, Trivy or Grype JSON report (CRA Annex I
  Part II (2) and Part I (2)(a), NIS2 Art. 21(2)(e)). A report counts only when it is a recognised format, lists
  components or scanned something, is recent (SBOM under 90 days, scan under 30, by its own timestamp or the file
  date) and, for a scan, has no critical, high or unrated finding with a fix available (`vuln_scan_clean`: none
  at all). The checks are marked `required`, a new optional flag on a corroborating source: a row with an
  attestation reads Met only while they pass and Partial otherwise, and the rationale says which check failed. A
  file never gives Met without an attestation. This can move an attested row from Met to Partial where the report
  is missing, stale or has open findings; generate the reports in CI before `opencomplai check`. The thresholds are
  flagged for review and no pack status changes. See the Cyber Resilience Act page.

- Python SDK: an agentic resilience test pack for your CI, `opencomplai.resilience` (beta). It injects seven faults
  around the model client and tool functions your agent is handed (provider outage, tool failure, hallucinated
  action, prompt injection, runaway loop, an excessive transaction and an unavailable escalation target) and reports
  pass, fail with a reason, or skip per scenario. Each verdict points at entries in a hash-chained agent log, and
  the results JSON is signed with your existing Ed25519 key under its own signing domain, `resilience-results`
  (unsigned, and marked so, when no key is available). Run it with `python -m opencomplai.resilience run
  module:TARGET` or call `run_suite` from pytest; `... verify` checks the file and its log. It supports the evidence
  behind UK_AGENTIC UKA-01, UKA-04 and UKA-07 but changes no pack and no check result. A pass means the agent
  behaved safely against a scripted fault, not that it is safe in production. No network, no model, no new
  dependency. Worked example in `examples/uk-agentic-demo/resilience/`.

- Python SDK: an opt-in runtime `Guardrail` that wraps a model or tool call. It screens inputs with the same
  jailbreak phrases as the injection test plus your own deny patterns, optionally screens outputs for secrets, SSNs
  and card numbers with the data-leakage detectors, and either blocks (`mode="block"`) or only flags (`mode="log"`).
  Every decision is written to the agent decision log as an ordinary entry with an optional `guardrail` object (rule
  ids only, no text), which the agent-log reader already accepts. Pattern screening is a baseline, not a complete
  defence; use a dedicated runtime guardrail in production. No network, no model, no new dependency.

- `scan` reads MCP server configs in more places: `claude_desktop_config.json` anywhere in the repo, and
  `.cursor/mcp.json` and `.vscode/mcp.json` (VS Code's `servers` table as well as `mcpServers`), next to the existing
  `.mcp.json` and `mcp.json`. Server names only: commands, arguments, environment values and URLs are never read into
  evidence. The default `.ocignore` that `scan` creates no longer excludes `.vscode/` and `.cursor/`, which hid these
  files; an existing `.ocignore` keeps its lines, so remove them there to scan those folders.

- Wider scanner coverage for agent SDKs and gateways: the JavaScript `@azure-rest/ai-inference` package is now an AI
  SDK signal (`litellm`, `azure-ai-inference`, `pydantic-ai`, `google-adk` and `@mastra/core` were already listed),
  and `pyproject.toml` dependencies are now read properly (`[project]` and optional dependencies,
  `[dependency-groups]`, Poetry tables). Before, a standard `dependencies = [...]` list produced no manifest evidence,
  so a Python project that declared its AI packages only in `pyproject.toml` could scan clean. Heuristic: a package
  name in a manifest shows a dependency, not a call.

- Opt-in unapproved-AI-endpoint check for `scan`. Set `scan.ai_endpoint_policy.approved_providers` in
  `opencomplai.yaml` and `scan` reports each public AI vendor SDK import or public AI API host (`api.openai.com`,
  `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.mistral.ai`, `api.cohere.com` and others) in
  shipping code, with `file:line`, unless the provider is approved or its models are declared
  in the manifest as running on your own infrastructure (`models[].hosting`). A hit exits `1`. Tests, examples, docs, generated and vendor files are
  ignored; Azure OpenAI, Bedrock and Vertex are not flagged. Without the setting nothing changes: same output, same
  JSON, same exit code. Heuristic: it reads imports and hosts named in files, so a person confirms each row.

- Optional `models[].hosting` on the agent inventory (your own infrastructure, a cloud you control, or a
  third-party API; the values are listed in the manifest field reference): where a model runs, as you declare it. No check reads it. `agents check --scan-report` and `agents report` now list a
  suggested value from the scan (a vendor SDK suggests `third_party_api`; `ollama`, `vllm`, `llama-cpp-python` and
  `transformers` suggest your own infrastructure). A suggestion never replaces a declared value and never changes an exit
  code. Additive: a manifest without it is unchanged and the Annex IV dossier schema gains the optional property.
  Not in 0.17.0: CLIs before 0.18.0 reject it (exit 2, `Extra inputs are not permitted`), so upgrade every CLI that
  reads the manifest to 0.18.0 first.

- `examples/uk-agentic-demo/DEMO.md`: a one-page walk-through of the UK agentic demo with the real output for
  `before/` (UKA-01 warns, exit 0), `after/` (passes, exit 0) and a new `ungoverned/` manifest whose missing stop
  control fails the build (UKA-04, exit 1). It says plainly that UKA-01 is warn-only in the beta.

- `scan` now reads `import` statements in `.java` files and `import` lines and blocks in `.go` files, not only
  `pom.xml`, `build.gradle` and `go.mod`. An import is reported, with `file:line`, when it names an AI SDK or framework
  the scanner already knows for Python and JavaScript (for example `com.openai.client.OpenAIClient` or
  `github.com/sashabaranov/go-openai`), so a Java or Go service that gets its SDK from a parent pom, a BOM or a vendored
  module no longer scans clean. The generic scoring words and `opencv` are not applied to these imports; call sites
  are covered by the entry above.
  Heuristic (regexes, not a parser; `langchain4j` and `langchaingo` are not matched), so a person confirms each row.

- `report` is easier to hand to an auditor: the HTML report has a Provenance table (scan date, CLI and rule set
  versions, manifest SHA-256 of the file and as stamped at scan time, signed or not, framework data versions), a
  Waivers and attestations section (who attested, when, until when, evidence pointers; exclusions with their
  reasons) and a "not an audit, certification or legal assessment" notice, and prints cleanly to PDF from a
  browser (landscape A4, repeated table headers). `report --output rows.csv` writes one row per requirement for
  a spreadsheet, byte-identical for the same inputs.

- CI templates take pack gates: the GitLab CI/CD component has `targets`, `gates`, `gate_fail_on` and `fail_on`
  inputs and an opt-in `mr_comment` input that posts the Markdown summary as one merge request note, and
  `templates/opencomplai-azure-steps.yml` is a reusable Azure Pipelines steps template with the same parameters.
  The GitHub Action already comments the summary on pull requests; its guide now shows a pack gate.

- `OWASP_LLM_TOP10` beta pack: the ten risks of the OWASP Top 10 for LLM Applications (2025 list, LLM01 to LLM10) as
  rows with short titles of this project's own. Seven rows are corroborated by evidence the engine already reads
  (the adversarial and data-leakage evaluators, red-team, supply-chain, provenance, evaluation, oversight and
  rate-limit probes); LLM05, LLM07 and LLM08 take an attestation only. Not an audit, certification or legal
  assessment. See `docs/src/frameworks/owasp-llm-top10.md`.

- `OWASP_AGENTIC_TOP10` beta pack: the ten risks of the OWASP Top 10 for Agentic Applications (2026 list, ASI01 to
  ASI10: goal hijack, tool misuse, identity and privilege, supply chain, code execution, memory poisoning,
  inter-agent communication, cascading failures, trust exploitation, rogue agents) as rows with short titles of
  this project's own. Six rows are corroborated by the adversarial evaluator and existing probes (red-team report,
  rate limits, agent log, oversight, access control policy, supply-chain pins, SBOM, AI disclosure); ASI05 to ASI08
  take an attestation only. Scanner findings for agent frameworks and MCP servers do not decide a row. Not an
  audit, certification or legal assessment. See `docs/src/frameworks/owasp-agentic-top10.md`.

- `US_COLORADO_ADMT` beta pack: Colorado's automated decision-making technology law, C.R.S. 6-1-1701 to 6-1-1709
  as reenacted by SB26-189 (signed 14 May 2026, in effect 1 January 2027 for consequential decisions made on or after
  that date; it replaced the 2024 Colorado AI Act, SB24-205). Ten rows with short titles of this project's own, each
  citing its section: scoping, developer documentation and update notices, three-year records, notice before use,
  explanation after an adverse outcome, accessible notices, data correction, human review and contract terms. Five
  rows are corroborated by existing probes (model card, instructions for use, use records, AI disclosure, request
  procedure, oversight); the rest take an attestation only. The pack carries a timeline with the application date.
  Not an audit, certification or legal assessment. See `docs/src/frameworks/us-colorado-admt.md`.

- `US_NYC_LL144` beta pack: New York City Local Law 144 of 2021 on automated employment decision tools and the
  DCWP rule (6 RCNY 5-300 to 5-304; the Law in effect since 1 January 2023, enforced since 5 July 2023). Eight rows
  with short titles of this project's own, each citing its rule section: scoping, the yearly bias audit and the
  auditor's independence, selection or scoring rates and impact ratios, the audit data, the published summary, the
  notice to candidates and employees, and data information on request. Four rows are corroborated by existing
  evidence (the bias evaluator, evaluation report, provenance sheet, AI disclosure, request procedure); the bias
  evaluator is a self-check and never replaces the independent audit. Not an audit, certification or legal
  assessment. See `docs/src/frameworks/us-nyc-ll144.md`.

- `US_CCPA_ADMT` beta pack: the California Privacy Protection Agency's CCPA regulations on automated
  decisionmaking technology and risk assessments (11 CCR 7150 to 7157 and 7200 to 7222; approved 22 September 2025,
  in effect 1 January 2026, ADMT duties from 1 January 2027). Nine rows with short titles of this project's own, each
  citing its section: scoping, pre-use notice, opt-out or human appeal, evidence that the tool works and does not
  discriminate, access, the risk assessment and its logic and limits, its review and retention, and its submission.
  Six rows are corroborated by existing evidence; the rest take an attestation only. Other California AI laws and
  rules are not modelled. Not an audit, certification or legal assessment. See
  `docs/src/frameworks/us-ccpa-admt.md`.

- `ISO_27701` beta pack: 44 of the 78 Annex A controls of ISO/IEC 27701:2025 (Edition 2, October 2025, the standalone
  privacy information management standard that replaced the 2019 edition) that bear on an AI system processing personal
  data, for controllers, processors and both roles. Short titles of this project's own, named by Annex A control number;
  the standard's text is not reproduced. 28 rows read evidence the GDPR pack already uses (record of processing, privacy
  notice, request procedure, processor register, transfer record, breach register, impact assessment) or other shared
  probes; the other 16 take an attestation only. Not an audit, certification or legal assessment. See
  `docs/src/frameworks/iso-27701.md`.

- `US_CCPA` beta pack: the California Consumer Privacy Act as amended by the CPRA (Cal. Civ. Code 1798.100 et seq.) and
  the CPPA regulations in 11 CCR 7000 et seq. (statute and consolidated regulations effective 1 January 2026), for a
  business whose AI system processes California consumers' personal information. 22 rows with short titles of this
  project's own, each citing its statute section, regulation section or both: notice at collection, privacy policy,
  necessary and proportionate use, retention, sensitive personal information, opt-out of sale or sharing, requests to
  delete, correct and know, contracts, security, breach readiness and the cybersecurity audit. 11 rows read evidence the
  engine already has; the rest take an attestation only. The ADMT and risk assessment rows stay in `US_CCPA_ADMT`. Not
  an audit, certification or legal assessment. See `docs/src/frameworks/us-ccpa.md`.

- `UK_FCA_AI_CONTROLS` beta pack: a library of 20 controls in twelve domains (disclosure, consent, payments,
  promotions, oversight, change management, incidents, resilience, third-party, data, audit evidence, and governance
  and accountability), each with a short title of this project's own and the FCA Handbook rules it relates to (PRIN 2.1
  and 2A, SYSC 4, 7, 8, 9, 15A, 24 to 26, COBS 4, DISP 1.3, COCON 2.2). 11 rows read evidence the engine already has
  (activity log, human oversight, AI disclosure, continuity and exit plans, incident plan, change policy, vendor and
  data records); the other 9 take an attestation only. Six scope questions (`opencomplai scope UK_FCA_AI_CONTROLS`)
  take controls that do not apply out of the report. PRM-02 (output screened for misleading content), OVR-03
  (vulnerable customers recognised and passed to a person), INC-03 (a customer left worse off is put right) and GOV-02
  (customer outcomes monitored and reported), with DIS-01, CON-01 and INC-02, form a Consumer Duty agent assurance
  checklist, with starter templates in the docs. Every row is beta and marked as needing review; the Handbook
  references were not re-checked for the four newest rows. Not an audit, certification or legal assessment. See
  `docs/src/frameworks/uk-fca-ai-controls.md`.

- Optional `prompt_sha256` (64 lowercase hex characters) and `prompt_ref` (a one-line path or URL, up to 300 characters) on each agent in the manifest's agent inventory: which prompt an agent runs, without storing the prompt text. A value that is not a 64-character hash, or a multi-line reference, is a manifest error (exit 2). Nothing reads them yet and nothing checks the hash against the file. Additive: a manifest without them is unchanged, and the Annex IV dossier schema gains the two optional properties. CLIs before 0.18.0 reject a manifest that uses them.

### Changed

- The titles of the ISO/IEC 27001 and ISO/IEC 42001 Annex A rows are now short descriptions in the project's own words instead of the standard's control titles. Row ids (`ISO_IEC_27001:A.5.1`), verdicts and evidence rules are unchanged; only the title text in reports, `gaps` output and the statement-of-applicability scaffolds differs.

- `scan --ai-intent` prints one line on stderr when it runs on the built-in matcher (`codebert-onnx`, local and deterministic): no `--ai-model` and no saved default. `--ai-model` or `opencomplai ai configure` choose another matcher, and the line is not printed then. Stdout, JSON output and exit codes are unchanged.

- Every Annex III area lead and every import candidate that `scan` and `check --scan` print now ends with `(lead, not a finding)`,
  so a line copied out of the output still says what it is. The headings are unchanged and no exit code or JSON field changes.

- `scan --ai-intent`: a bare `predict_proba` call no longer proposes Annex III area 5 (essential services). It is the
  probability method of every scikit-learn classifier, and on its own it made admissions, hiring, policing and
  voter-targeting code read as credit scoring. It still counts for area 5 when the lines around the call, or the
  declared purpose, carry credit, loan, lending, creditworthiness or insurance-premium wording. On the synthetic
  benchmark the training intent path goes from 22 true, 8 false and 7 missed to 23 true, 0 false and 6 missed, and the
  held-out set from 4 true, 4 false and 8 missed to 4 true, 1 false and 8 missed; the default scan path is unchanged.
  Heuristic, single-author labels, so a person still confirms each proposal. Details in the Annex III benchmark page.

- `ISO_IEC_42001`: eight rows that took an attestation only now also look for a matching document in the repository
  (Clause 5.3 and A.3.2 an accountability document, Clause 7.3 a training record, Clause 10.1 a corrective action log,
  A.4.4 an AI asset inventory, A.6.1.3 a design-control document, A.7.6 a data provenance sheet, A.9.3 an objectives
  record). An attested row with no such document now reads Partial instead of Met. 47 of 65 rows are checked from
  evidence as well as attested (39 before). No requirement wording changes.

### Fixed

- `gaps --map-to EBA` no longer points EU AI Act Art. 15 at EBA/GL/2019/04. EBA/GL/2025/02 deleted that guideline's
  ICT sections 3.1-3.7 now that DORA applies, so the pointer cited text that no longer exists. The DORA column for
  Art. 15 is unchanged, and so are the other EBA rows.

- Checker: the Art. 25(2) note ("Cooperation with a new provider") now says the duty falls on the original provider,
  who must cooperate with the operator that substantially modifies a high-risk system, and it appears only when
  the system is high-risk. The general-purpose AI model note explains that the risk tier covers the AI system only
  and that the model has its own Chapter V obligations (Art. 53, and Art. 55 with systemic risk). The checker
  catalogue no longer contains em or en dashes in titles and text (for example "Art. 16-21"). With several
  `--entity-type` roles, the role rationale lists the Art. 53 and 55 model duties under the provider only.
  The checker version string is unchanged.

- The install hint for Annex III area leads now says that area 7 is a coverage notice only (leads are shown for
  areas 3, 4, 5, 6 and 8).

## [0.17.0] — 2026-12-01

### Breaking

- An attested requirement that names a corroborating check now reads Unverified, not Met, when no check ran
  (no repository root, no report). `check --gate-fail-on unverified` fails such rows; run with the
  repository root so the checks can run.
- A CLI older than 0.17.0 rejects a manifest that uses any of the new agent fields below ("Extra inputs are not permitted", exit 2), because the
  agent models reject unknown keys. Upgrade every CLI that reads a shared manifest before adding them. A manifest
  without the new fields is unchanged. See "Upgrading to 0.17".

### Added

- `opencomplai scaffold` writes a risk register, instructions for use and a human oversight record for the
  packs whose rows cite them (`docs/risk-register.md`, `docs/instructions-for-use.md`,
  `docs/human_oversight.md`). A file that still holds `_fill in_` never counts as evidence. For the signed
  event log, `scaffold --list` points to `approve` and `resume`, which write it.
- `UK_AGENTIC`, a beta pack of eight checks on declared AI agents (UKA-01 to UKA-08): money or credit tools
  without an approval gate or value limit, unlogged agent actions, an incomplete inventory or stale mandate, no
  stop control, missing AI disclaimers on consumer-facing agents, no accountable owner, a single model provider
  without a fallback, and approval-gated tools with no evidence of approval. A declaration reads Partial at most,
  never Met. UKA-02 to UKA-05 can read Missing and fail `check` only when the pack is gated
  (`--gate UK_AGENTIC` or `gate.frameworks`). UKA-01 and UKA-06 to UKA-08 are warn only in the beta
  (provisional): they never read Missing, and show as WARN in the CLI table and in the JSON artifact's report rows (`status` with `warning_codes`). JUnit and SARIF
  report gate failures only (failing UKA-02 to UKA-05). UK waivers are GA only: in the beta an `excluded` entry for a UK check is
  rejected when the manifest loads (exit 2). `--gate UK_AGENTIC` adds `UK_AGENTIC`
  as a target by itself; gates on other frameworks are unchanged. Every heuristic is flagged
  `needs_founder_review`. The pack is not an audit, certification or legal assessment, and its references to UK
  rules and FCA publications are pending legal review.
- Optional manifest fields on the agent inventory: `tools[].action_class`, and on each agent `consumer_facing`,
  `autonomy`, `stop_control`, `disclosures` and `accountability`; `models[].fallback` (an object). SDK decision-log entries gain an optional `approval_ref` (an opaque
  approval id, never a name or email), which UKA-08 reads.
  All optional and additive; the manifest has no version key. A 0.16.x CLI exits 2 ("Extra inputs are not permitted")
  on a manifest that uses them, so upgrade the CLI first.
- New reference pages: "UK agentic (beta)", "UK agentic manifest fields", "Upgrading to 0.17" and a UK agentic
  quick start. A `UK_AGENTIC` gate example under `examples/framework-gates/` and a demo under
  `examples/uk-agentic-demo/`.
- `agents report --profile uk` adds a UK section with the UKA results (`markdown` or `json`).

### Changed

- CLI: the command bodies of `opencomplai report`, `gaps`, `recommend`, `fria`, `scan`, `eval`, `init`,
  `validate-manifest`, `version`, `info`, `check`, `checker`, `serve`, `push`, `risk`, `verify-output`, `docs`,
  `sync` and `keys` and the `ai` commands moved out of `main.py` into modules under
  `opencomplai_cli/commands/`; `main.py` shrinks from about 215 KB to about 21 KB and keeps the app wiring.
  No change in behaviour, options or output. Closes #69 and #127 to #132.
- Gateway: the OpenTelemetry resource detectors default to `env` only (`OTEL_NODE_RESOURCE_DETECTORS`), so the
  metrics port's `target_info` carries no host, OS or process-argument labels; process arguments can hold secrets. An
  explicit value is kept. Set it to restore the other detectors.
- `check` and `gaps` print a one-line note on stderr when attested rows read Unverified because no corroborating
  check ran, with the fix (run from the repository root, or pass `--repo-root`, with `--scan`).
- The agents summary in a signed `check` artifact gains additive counts and booleans (UKA failures, agents with a
  stop control); no free text. Artifacts (the signed `check` artifact and the pushed scan JSON) move to
  `schema_version` `1.1` (additive).

### Fixed

- EU AI Act pack: the regulatory timeline cites AI Act Art. 113 correctly (#137). Every date that depends
  on Regulation (EU) 2026/1744 was checked against its Official Journal text; no date changes. The Art. 50
  entry now cites the second paragraph of Art. 113 ("It shall apply from 2 August 2026"), not the first,
  which is the entry-into-force clause, and sources and notes use the Official Journal form ("Art. 113,
  third paragraph, point (a)" rather than "Art. 113(a)").
  **If you pin pack versions:** the EU AI Act `data_version` changes from `ddf4cd4e03f5` to `d61d26a4ca25`.
  Update any pin, baseline or allow-list that names the old value. Dates and check outcomes are unchanged;
  only the cited sources and notes differ.

## [0.16.0] — 2026-11-16

### Added

- EU AI Act Art. 20 (corrective actions and the duty of information) is a requirement of the EU pack. Only an
  attestation decides it, as with Art. 4: record one under `framework_inputs.EU_AI_ACT.attested` and the row
  reads Met, leave it out and the row reads Unverified. When a recorded `checker` session does not list the
  provider high-risk obligation, Art. 20 is not applicable. The EU AI Act `data_version` changes because of this.
- `agents check` lists each mandate that expires within the next 30 days as an `expiring_mandate` line and, with
  `-o json`, in a new `expiring_mandates` key; neither is a finding and the exit code is unchanged. The agents
  summary in a signed `check` artifact gains `earliest_mandate_expiry` (a day) and `expiring_soon` (a count),
  both omitted while no mandate has an expiry.
- `gaps` and `check` accept `--custom-pack PATH`, a JSON or YAML file of attestation-led controls that an
  organisation defines for itself. The pack is assessed as a further framework, `CUSTOM_<key>`, whose rows read
  Unverified until attested and are never Met by default; it gates only when its key is listed in `--gate` or
  `gate.frameworks`. The file is data (no code runs, no anchors or includes) and its format has a JSON Schema,
  described in the new "Custom controls pack" reference page. A manifest or bundle that carries `CUSTOM_*`
  attestations still works in a run that does not load the pack.
- The Python SDK has a `RuntimeReporter` that records agent decisions, out-of-mandate actions, metrics and
  incidents into a local buffer and sends them in batches, retrying on failure and keeping what it cannot send.
  Only hashes and metadata leave the machine: the tool input is hashed and never stored or sent.
- Every mapped framework is now evaluated from repository evidence where the evidence allows it: the EU AI Act,
  NIST AI RMF, ISO/IEC 42001, ISO/IEC 27090, ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, the Cyber
  Resilience Act, ETSI EN 304 223, ISO/IEC 42005 and ISO/IEC 23894. A row that has nothing to check stays
  attestation-led and reads Unverified until one is recorded.
- Each row of a framework pack carries an evidence class (checked from evidence, attested, or both) and its
  evidence sources. A new corroborating source role lets a scan or an eval result support an attested row
  without deciding it: the attestation still sets the status, and the support shows beside it. Pack-local
  probes, a clause-document probe and probe families for policy documents, secure development, privacy records,
  incident handling, third parties, AI lifecycle, product security and management systems back these rows.
- `opencomplai scope` asks the applicability questions of each framework and records which frameworks and
  outcomes apply to an organisation. `opencomplai scaffold` writes the per-pack templates and remediation
  files for the rows that read Missing, and an unfilled scaffold no longer counts as evidence.
- Every pack has its own regulatory timeline, with dates checked against the Official Journal where the source is
  an EU act and upstream-status notes where it is not.
- `generate` is a command group: `generate model-card`, the impact assessment drafts, `generate oscal` (OSCAL
  assessment results) and a common-controls list, with module discovery. Per-framework gate examples and a guide
  were added.
- JUnit and SARIF reports, the full report section and the evidence package list each pack row one by one, and a
  failed pack row is reported on its own in CI reports.
- New reference pages: one page for each framework pack, `scope`, `scaffold`, `generate`, a rebuilt framework
  mappings page that shows the evidence class and review state of every link, and a rewritten guide to adding a
  framework pack. The status table of the framework index is generated by the parity check.

### Changed

- The repository README and the PyPI descriptions of `opencomplai` and `opencomplai-cli` link to the free EU AI
  Act checker on opencomplai.com. The links carry campaign tags that count visits by source, with no cookie.
- **Breaking:** the NIST AI RMF pack now has its own native rows instead of being derived from the EU report,
  so gate results and the NIST data version change.
- `scan --ai-intent` now uses the deterministic `codebert-onnx` matcher by default (base install, no download);
  `qwen2.5-coder-1.5b` stays available with `--ai-model` or `opencomplai ai configure`.
- NIST AI RMF: a link at low confidence whose EU article reads Missing or Partial now counts as Unverified,
  so only a link at medium confidence or better can make a subcategory Missing or Partial and fail
  `check --gate NIST_AI_RMF`. The rationale names the capped article and the citation keeps the article's own
  status.
- NIST AI RMF: a subcategory whose mapped articles are all not applicable (in a recorded `checker` session) or
  decided by an attestation now takes an attestation, and reads Unverified until one is recorded. It is never
  Met by default. If at least one mapped article applies, that article decides the row and an attestation for
  the row is not used; the rationale says so.
- Framework mappings revised after review. NIST AI RMF: GOVERN 1.6, MEASURE 1.3, MEASURE 2.12 and MANAGE 3.2
  no longer link an EU article and take an attestation; GOVERN 6.1 drops Art. 24 and keeps Art. 53 as a link
  for providers of general-purpose AI models only; MANAGE 2.3 and MANAGE 2.4 add Art. 20 and now hold at
  Unverified at best while Art. 20 applies (MANAGE 2.4 used to read Met when Art. 14 was Met). ISO/IEC 42001:
  Clause 6.3 links Art. 17 instead of Art. 25, Clause 8.4 and A.5.3 to A.5.5 add Art. 9, Clause 9.2 and A.2.3
  link Art. 17, Clause 10.2 adds Art. 20, and two informational links are new (Clause 4.3 gains Art. 6,
  Clause 10.1 gains Art. 17 beside Art. 72). ISO/IEC 27090: 5.6 and 7.4 have new anchors in the ISO/IEC 27001
  and SOC 2 controls, 6.9 is decided by `EVAL_ADVERSARIAL_V1` alone, 6.10 is attestation-only because no
  output evaluator tests it, and the Annex B rows B.2 to B.7 are marked as provisional numbering. Every link is
  still flagged for review.
- NIST AI RMF is a native pack with its own rows, probes, scaffolds and timeline, no longer a view over the EU
  articles alone, so its output changed: rows that repository evidence can check are Met, Partial or Missing,
  and the rest stay Unverified until attested. Its `data_version` changes.
- The pack status shown in the docs comes from the parity check, never from a hand-set word, and an EU article
  probe or an AI security probe no longer reads an unfilled scaffold as evidence.

### Fixed

- The two high-risk entries of the regulatory timeline now cite Art. 6, Art. 8-15, Art. 16-27 and Art. 43,
  and `checker` shows only the Annex III or the Annex I date that its answers point to, instead of both.
- `agents inventory`, `agents check` and `agents report` print agent ids, names, tool and model names and the
  other text they take from the manifest or from a scan report with control characters escaped, so a value
  cannot start a line of its own or send a terminal escape sequence. Error messages about an invalid manifest
  or scan report are escaped the same way.
- `gate.frameworks` and `gate.fail_on` in `opencomplai.yaml` are checked when the file is read: a framework name
  is 1 to 64 letters, digits or underscores and `fail_on` is `missing`, `partial` or `unverified`. A bad value
  exits `2` with a short message that does not repeat the file's text. Parse warnings for scan and eval reports
  and the names of unknown manifest keys are printed with control characters escaped and without terminal markup.
- `controls status` prints one `NOTE` line on stderr for each gated `CUSTOM_` key that has no row in the register
  (a mistyped key counts zero), and its reference page says only rows already in the register are counted.
- A custom pack whose title or label holds a line break or no visible text, or whose title, label or description
  holds a control, hidden or direction character, now fails with a short sentence that states the rule, instead
  of a long pattern dump.
- The runtime event labels of the SDK and the custom pack text refuse more characters that show as nothing (the
  Arabic number signs, the end-of-text marks, the interlinear annotation marks and the shorthand, musical and
  Egyptian hieroglyph format controls), and a runtime label made only of white space is refused. The tag range
  in `runtime_event.schema.json` is written as JSON escapes, so it is no longer invisible in a diff.

## [0.15.0] — 2026-11-08

### Added

- Attestation bundles. `check`, `gaps`, `recommend` and `docs generate` can merge a signed bundle of an
  organisation's attestations and exclusions into `framework_inputs` for one run, so the people who own
  policies, training and supplier records can attest without editing the manifest. The bundle comes from a
  file (`--attestations-file`), from the endpoint `push` uploads to (`--attestations-remote`), or from an
  `attestations` section in `opencomplai.yaml`. Nothing is read or fetched unless you ask. `check` reads and
  records the bundle even when it evaluates no framework; `gaps` now reads `opencomplai.yaml` first, and so do
  `recommend` (without `--gap-report`) and `docs generate` (with an `ISO_IEC_27090` target), so a malformed
  file exits `2` there; a bundle flag a run will not use prints a warning. The manifest wins on
  the same requirement id and a warning names each bundle record it shadows, ids a framework does not have are
  dropped with a warning, and a row attested from a bundle names its record in `evidence_ref` as
  `#<record_id>`. An expired or old bundle record says to re-attest the record, where a manifest entry says
  to renew it in the manifest. A bundle file that cannot be used exits `2`; an
  endpoint that cannot be used (not configured, plain `http` to a remote host, unreachable, invalid, too large)
  warns, the run goes on with the manifest alone, and the artifact records
  `attestation_bundle: {status: unavailable, reason}`. With a bundle the artifact records the bundle's
  `sha256`, `signature`, `key_id`, `issued_at` and `count`; without one the artifact has no `attestation_bundle` field. See
  [Attestation bundles](docs/src/frameworks/more-packs.md#attestation-bundles).
- `opencomplai attestations pull -o FILE [--system-id ID]` writes the bundle to a file, so a CI job can keep it
  and replay it offline with `check --attestations-file`.
- `check --gate-fail-on unverified`, or `gate: {fail_on: unverified}` in `opencomplai.yaml`: besides Missing
  and Partial rows, a native pack row that only an attestation can decide also fails while it has no current
  attestation, because none is recorded or the one recorded has expired. NIST AI RMF and the EU AI Act are
  never failed for being Unverified.
- Attestations can carry `valid_until` (the last day they count), `evidence` (pointers to documents: a link, a
  file with its SHA-256, or a record id) and `record_id`. An attestation past `valid_until` reads Unverified
  until it is renewed. `gaps` and `check` print a warning for an undated attestation older than its row's
  review period.
- A published JSON schema for the bundle, `attestation_bundle.schema.json`.
- The `gateway-api` container image has a `HEALTHCHECK` that probes `/health`, as the other four service
  images do, so a container runtime or an orchestrator can tell when it is ready. Thanks to
  @hamid-digitalmarketer (#160).
- An OpenSSF Scorecard workflow publishes the repository's supply-chain score weekly and on every push to
  `main`, and the README shows its badge. Thanks to @jdotc1 (#172).

### Changed

- EU AI Act Art. 4 (AI literacy) takes an attestation under `framework_inputs.EU_AI_ACT.attested` and reads
  Met with one; before, its row could only ever read Unverified. No other EU article takes an attestation, and
  `framework_inputs.EU_AI_ACT` still refuses `excluded` and `scope`. The EU AI Act `data_version` changes
  because of this.
- NIST AI RMF GOVERN 2.2, which maps only to Art. 4, takes an attestation of its own. An attested Art. 4 is
  never counted as evidence for NIST rows, so no NIST subcategory reads Met on an attestation nobody made for
  it. MAP 3.4 (Art. 4 and Art. 26) holds at Unverified at best, because its Art. 4 part is never counted.
- `push` no longer warns about plain `http` to `::1`, which is this machine, as it already did not for
  `localhost` and `127.0.0.1`.
- Examples in the docs use a display name, not an email address, for `attested_by`: it is copied into signed
  artifacts.

### Removed

- `integrations/github-action` is gone from this repository. The Action lives in
  [Opencomplai/opencomplai-action](https://github.com/Opencomplai/opencomplai-action) and is listed on the
  [GitHub Marketplace](https://github.com/marketplace/actions/opencomplai-check). Replace
  `uses: Opencomplai/opencomplai/integrations/github-action@<sha>` with
  `uses: Opencomplai/opencomplai-action@<sha> # v1`. A workflow pinned to an older commit or tag of this
  repository keeps working.

### Fixed

- `gaps --map-to DORA` no longer points EU AI Act Art. 24 (the distributors' article) at DORA Chapter V, which
  covers ICT third-party risk. The pointer was wrong; Art. 25 keeps its Chapter V pointer.
- The EU AI Act to ISO/IEC 42001 crosswalk now points Art. 4 (AI literacy) at Annex A control A.4.6 (Human
  resources), where it pointed at A.4.5, which is about system and computing resources. This corrects the
  data file only: no report, dossier or `gaps` column reads the Annex A control, so no command output changes.
- `CHANGELOG.md` had no link definitions for 0.4.0, 0.5.0, 0.6.0 and 0.7.0, so those version headings did
  not link to their releases. Thanks to @vortsghost2025 (#171).

## [0.14.0] — 2026-11-03

### Added

- Eleven more native, attestation-led framework packs, each a `--target` key with rows that read
  Unverified until attested and links to the EU AI Act articles they relate to:
  - security standards: ISO/IEC 27001:2022 (`ISO_IEC_27001`, 118 rows), SOC 2 Trust Services Criteria
    (`SOC_2`, 61), ETSI EN 304 223 (`ETSI_EN_304_223`, 72);
  - EU law: GDPR (`GDPR`, 21), NIS2 (`NIS2`, 21), DORA (`DORA`, 37), the Cyber Resilience Act (`CRA`, 63);
  - financial supervisors: EBA guidelines (`EBA`, 25) and the EIOPA Opinion on AI governance (`EIOPA_AI`, 8);
  - AI management standards: ISO/IEC 42005:2025 (`ISO_IEC_42005`, 20) and ISO/IEC 23894:2023
    (`ISO_IEC_23894`, 23).

  Security packs also link ISO/IEC 27001 Annex A controls; ISO/IEC 42005 and 23894 link ISO/IEC 42001
  rows. None is an audit, a certification, a SOC 2 report or a legal assessment, and every row is flagged
  for review. `gaps --map-to DORA|EBA` is unchanged. See
  [More framework packs](docs/src/frameworks/more-packs.md).
- ISO/IEC 27090:2026 (guidance on security threats to AI systems) as a new target,
  `ISO_IEC_27090`. It has 31 rows, one per guidance clause, each with its heading and a
  one-line note in our own words. Every row takes a provider attestation under
  `framework_inputs`. Four rows (red teaming, sensitive output, prompt injection,
  injected output) also take an output evaluator, which can overrule the attestation
  when you supply an eval. Rows also name ISO/IEC 27001 Annex A controls and
  SOC 2 criteria (ids only), and the docs page has a scoping table for rows that may not
  apply. It is guidance, so nothing here is a certification. Every row is flagged for
  review.
- Cross-framework links: every NIST AI RMF subcategory, ISO/IEC 42001 row and
  ISO/IEC 27090 row now lists the EU AI Act articles and the requirements of the other
  two frameworks it relates to. The NIST AI RMF to ISO/IEC 42001 links come from NIST's
  own crosswalk; the others are our mapping, at low confidence. The new
  [Framework mappings](docs/src/frameworks/mappings.md) page shows them all.
- NIST AI RMF attestations: the 14 subcategories the EU AI Act evidence holds nothing
  for (for example `NIST_AI_RMF:MANAGE 2.1`) accept a provider attestation under
  `framework_inputs.NIST_AI_RMF.attested`, and read Met with source `attestation` once
  one is recorded.
- Framework scoping: `framework_inputs.<FW>.scope` takes three optional yes/no answers
  (`trains_models`, `uses_retrieval`, `public_api`). Rows of a native
  framework can name the answers that rule them out (`scope_out`), and `gaps` and
  `check` move those rows to `excluded` with a reason that names the answer. ISO/IEC
  27090 uses it for nine rows. An explicit exclusion keeps its own reason, and an attested
  row stays in the report.
- Supporting evidence: an artifact source of a native framework can carry
  `"role": "supporting"`. It never lowers a row: an attested row stays Met and names the
  file, and an unattested row stays Unverified and names the file, so evidence can never
  fail a gate. ISO/IEC 27090 rows 5.5, 5.6, 5.7, 6.5, 7.5, 7.8, B.2 and B.3 look for it in
  the repository: an SBOM or model pins, rate-limit code, a threat model naming AI
  attacks, a red-team report, an event log. This is evidence for a person to read, not a
  claim of conformity.
- Annex IV dossier: when `ISO_IEC_27090` is among the manifest's `compliance_targets`,
  `docs generate` adds a `cybersecurity` part (Annex IV point 2(h), Art. 15(5)). It lists
  every ISO/IEC 27090 row with its status, source and evidence, counts per status, and
  the excluded rows with their reasons. `--render md` and `--render pdf` print it.
  Dossiers without that target are unchanged. An older CLI cannot verify a signed dossier
  that carries this part.

### Changed

- NIST AI RMF verdicts are now mapped per subcategory instead of per category. Each
  subcategory lists the EU AI Act articles whose evidence it re-uses, so a subcategory
  no longer inherits the verdict of unrelated articles in its category. Subcategories in
  GOVERN 5, MAP 4, MEASURE 4 and MANAGE 1 to 3, which had no verdict, are now mapped or
  attestable. NIST AI RMF results therefore change: rows that used to read Unverified
  can now read Missing, so a CI gate on `NIST_AI_RMF` (`check --gate NIST_AI_RMF`) can
  fail where it passed before.
- The NIST AI RMF outcome texts were checked against NIST AI 100-1; 25 that had been
  shortened or reworded now match the published text.
- The EU AI Act checker version is now `checker-2026-10-26`, because a review
  of every answer combination changed what some answers produce:
  - A product manufacturer with an AI system built in now gets AI literacy
    (Art. 4), and keeps its own Art. 25(1) obligation when it substantially
    modifies the system.
  - A deployer gets one Art. 26 entry, and only for a high-risk system. The
    fundamental rights impact assessment (Art. 27) is listed only when the
    FRIA question is answered Yes.
  - The transparency question can list which Art. 50 items apply (people
    interacting with the system, synthetic content, emotion recognition or
    biometric categorisation, deep fakes, text on matters of public interest).
    Each item becomes its own obligation for the role that carries it. An
    answer without the list keeps the single Art. 50 obligation.
  - Each result now records which answers made each obligation apply
    (`obligation_basis`).
  - With several roles, the notes "You become a provider" and the deployer
    high-risk exception are left out when another selected role contradicts
    them.
- Package metadata: every Python package now lists keywords and more precise
  PyPI classifiers, so the packages are easier to find on PyPI. Thanks to
  @hamid-digitalmarketer (#163).
- gateway-api dependencies updated: jose 6.2.15, OpenTelemetry semantic
  conventions 1.44.0 and @types/node 26.6.6.
- CI checks that the generated EU AI Act principles page is up to date
  (`python scripts/generate_principle_docs.py --check`). Thanks to
  @hamid-digitalmarketer (#164).
- CI reports test coverage for core, cli and the SDK in the job summary,
  without running any suite twice. Thanks to @mkarimdev (#161).

### Fixed

- The checker API's rate limiter no longer keeps an entry for every client
  address it has ever seen: addresses that stop sending requests are removed
  once their window has passed. Thanks to @parijat1222q (#166).
- The FRIA template now cites EU AI Act Art. 27(4) and Directive (EU) 2016/680 Art. 27 (it said
  Art. 27(2) and NIS2 Art. 27) for reusing a data protection impact assessment, with the wording as
  amended by Regulation (EU) 2026/1744.

## [0.13.2] — 2026-10-28

### Changed

- Dependencies updated to versions without known vulnerabilities: Pillow 13.0.0
  (used for reports), certifi 2026.10.23, filelock 4.2.4, fpdf2 2.8.9 and the
  Python OpenTelemetry packages 1.45.1 (instrumentation 0.66b1).
- gateway-api dependencies updated: fastify 5.12.7, jose 6.2.13, zod 4.6.7, the
  Swagger plugins 9.9.2 and 6.1.2, and the optional OpenTelemetry packages
  (resources 3.0.0, SDK and Prometheus exporter 0.300.0, auto-instrumentations
  0.82.0). Its development tools move to eslint 10.13, typescript-eslint 8.72,
  prettier 3.9.10 and vitest 5.0.5. The EU AI Act Checker's test runner moves to
  vitest 5.0.5 as well. This lands pull requests #103 and #105.
- gateway-api: the Prometheus exporter is now passed to the OpenTelemetry SDK
  through its `metricReaders` option, which the updated SDK (0.300) reads in place
  of the older `metricReader`, and `@opentelemetry/api` 1.10 is listed with the
  other optional OpenTelemetry packages because the updated SDK needs it. A new
  test starts the real SDK and checks that the metrics endpoint answers with
  metrics.

### Fixed

- The dependency audit (`pip-audit`) in CI passes again. It had been failing on
  42 advisories published after 0.13.1, which also kept every other Python job
  from running.

## [0.13.1] — 2026-10-14

### Changed

- Regulatory timeline checked against the Official Journal text of Regulation
  (EU) 2026/1744: the new prohibitions are Art. 5(1)(ba) and (bb), not a point
  (i), and apply from 2 December 2026; the Art. 50(2) transition for systems
  placed on the market before 2 August 2026 ends on 2 December 2026; the Annex
  III, Annex I, Art. 5 and Art. 50 dates now read confidence high and cite
  their provisions; an AI literacy entry (Art. 4, from 2 February 2025) is
  added. The Art. 49(2) registration date stays unconfirmed, with both
  readings recorded. The checker wording for Art. 4 and Art. 5, and the Art. 4
  `recommend` checklist, follow the same text. The EU AI Act framework
  `data_version` changes.
- The EU AI Act checker version is now `checker-2026-10-14`, because its Art. 4
  and Art. 5 wording changed and its high-risk and deployer status messages now
  cite Chapter III, Sections 2 and 3. The rules and the golden test vectors are
  unchanged.

### Fixed

- Docs: the risk-levels and troubleshooting pages cite the final AI Act
  numbering (Chapter II, and Chapter III, Section 2) instead of the draft's
  Titles, and the minimal-risk level no longer says nothing is mandated: AI
  literacy (Art. 4) applies to every provider and deployer.

## [0.13.0] — 2026-10-13

### Added

- The tool keeps a manifest of the report files it writes, in
  `.opencomplai/written-files.json`. It maps each file's path to the hash of its
  content. `scan --output-file`, `scan --sarif-output`, `check --report-junit`,
  `check --sarif-output` and `check --summary-md` record the files they write
  there. The manifest is created only when a report flag writes a file inside
  the scanned tree; commit it, or list it in `.gitignore`, if you want
  `tree_dirty` to stay false. The manifest is a freshness hint, not a security
  boundary.
- `scan` and `check --scan` print a coverage notice when the intent analysis did
  not run. It says what the default scan covers and that a quiet result is not
  evidence that no Annex III area applies. The same text is stored under
  `default_scan_coverage` in `scan-report.json`, `scan --output json` and
  `scan --output-file` (JSON), not in `compliance-artifact.json`. It is never a finding and never changes an exit
  code.
- Annex III area leads for areas 3, 4, 6 and 8, shown when the optional
  `opencomplai-ai` plugin is installed. Area 5 is always shown at the lowest
  confidence band. Area 7 is a notice only. Without the plugin, `scan` and
  `check --scan` print one install-hint line and nothing else changes. A lead is
  a pointer for a person to review. It is never a finding, never changes a
  verdict, the classification proposal, `compliance-artifact.json` or an exit
  code, and is listed under `eu_ai_scan.proposal_leads` in `scan-report.json`.
  Leads are on by default; `OPENCOMPLAI_LEADS=0` (or `false` or `off`) turns
  them off.
- The Annex III benchmark gains a separate set of 28 synthetic programs (19
  labelled with an area 3 to 8 and 9 hard negatives), and the leads are
  measured on three labelled synthetic sets. A program counts as led when one of its call sites is a lead for the area. Over
  the pooled 50 programs, per area: area 3 led 2 programs, both labelled
  (precision 100.0%, recall 25.0%); area 4 led 2, both labelled (100.0%,
  22.2%); area 5 led 17, 4 labelled (23.5%, 36.4%, lowest confidence); area 6
  led 3, all labelled (100.0%, 42.9%); area 7 led none (recall 0.0%, notice
  only); area 8 led 2, both labelled (100.0%, 28.6%). Areas 3, 4, 6, 7 and 8
  together (without area 5): 9 programs led, all labelled (precision 100.0%,
  recall 23.1%). On the 19 labelled programs of that set, no area 3 to 8 lead
  matched a label. These figures are measured on synthetic programs labelled by
  one author. They are not accuracy on real repositories.

### Changed

- The code digest drops a report file recorded in
  `.opencomplai/written-files.json` while its content still matches the recorded
  hash. Changing the file makes it count again.
- A classification proposal recorded by 0.12.0 with the earlier digest is still
  accepted.
- The scanner and rule-set versions do not change.

### Fixed

- A confirmed classification no longer reads stale after the tool writes a
  report file inside the scanned tree with `--report-junit`, `--sarif-output`,
  `--summary-md` or `--output-file`.
- A report file written by 0.12.0, or recorded nowhere, is counted once more on
  the run that overwrites it. After the first run that writes the report file
  (that run records it), run `scan --propose` and `accept --proposal` once.
- The deployer-pack page no longer says the framework `data_version` changes
  after an import.

## [0.12.0] — 2026-10-13

### Added

- `scan --ai-intent` lists candidates: an AI library that production code
  imports but that gives no Annex III signal (`retinaface`, `cv2`, `dlib`,
  `mtcnn`, `facenet_pytorch`, `mediapipe` and the names the biometrics signal
  list already holds). They sit apart from the findings, under
  `eu_ai_scan.candidates` in the JSON and in their own block of the terminal
  report, with the library, the file and the line of the import. A candidate is
  a lead for a person: it is never counted as a finding and never changes the
  exit code, the classification proposal, the report hash or the benchmark
  numbers.
  Thanks to @Reh1t (#100) for the idea and the report.
- The code-signal matcher treats a run of `-`, `_` and `.` as one separator, so
  the distribution name `face-recognition`, the module `face_recognition` and
  `Face.Recognition` are one signal. Only whole names match
  (`interface-recognition` does not), and no earlier match is removed.
- The Annex III benchmark gains a held-out set of 24 synthetic programs (12
  Annex III positives over all eight areas, 4 Article 5 positives and 8 with
  no area; 8 of the 24 are JavaScript, TypeScript, Java or Go), a top-1 measure
  of the area `scan --propose` picks, and a 95% Wilson interval beside each
  rate. Held-out, intent path: 50.0% precision (n=8) and 33.3% recall (n=12);
  default scan path: 25.0% and 8.3%. The proposal picked the labelled area for
  1 of 12 held-out programs and 13 of 29 training programs. The labels come
  from one author, so the page is a baseline for tuning the signals, not
  accuracy on real repositories.
- A local `check` lists in `evidence_hashes` the SHA-256 digests (`sha256:`
  prefix) of the manifest and, with `--scan` or `--sample-set`, of the
  `scan-report.json` or `eval-report.json` sidecar it read or wrote. Only
  hashes are stored, never file content. `export` also accepts an artifact
  written without `--with-gaps` (it exited 2 before) and marks the package
  `gaps_included: false`.
- `opencomplai export --sign` signs the whole JSON package under its own
  signing domain, and `opencomplai verify --kind evidence-package` checks it
  offline. The package gains an optional `package_signature`, left out when
  unsigned so an unsigned export keeps its bytes. The CSV gains the columns
  `tree_sha256`, `tree_dirty`, `signed` and `verdict`; `--sign` is refused with
  `--format csv`.
- The GitHub Action has a `strict` input. `strict: "true"` adds
  `--with-gaps --scan --fail-on major --require-exemption-record
  --sign-if-available`, each once; a flag you set through `args`, `sign` or
  `with-gaps` wins. Exit codes and the CLI defaults are unchanged, and the
  GitLab, Azure and recipe guides show the same flag set for the CLI.
- The Markdown summary, the JUnit properties and the SARIF run properties
  state whether the artifact is signed, with the signer key id when the run
  signed. "yes" means a signature is present, not that it was verified.
- `opencomplai diff` prints a "Tool changed" block when the two artifacts
  differ in `cli_version`, `rule_set_version` or the scanner version, and notes
  that a worse verdict may come from the upgrade. The JSON output gains an
  additive `tool_changes` field; the exit code is unchanged.

### Changed

- `scan --propose` uses the deterministic `codebert-onnx` backend unless
  `--ai-model` is given, ignoring the configured default model, so a base
  install exits 0. The proposal records `ai_backend` and `ai_model_id`
  (optional; an older proposal still loads and confirms).
- `check --scan` ignores a stale classification proposal. A proposal now
  records a digest of the scanned code; when the code or the manifest changes
  after it was written, `check` prints one warning that names
  `scan --propose`, adds no row, and reports `proposal_status` (`confirmed`,
  `unconfirmed`, `stale` or `absent`) in `scan-report.json`. The signed
  artifact is unchanged, and a proposal from an older release is used as
  before. The check sidecars `scan-report.json`, `eval-report.json` and
  `compliance-artifact.json` are left out of the digest by file name at any
  depth; a report file written inside the scanned tree with `--report-junit`,
  `--sarif-output`, `--summary-md` or `--output-file` is not, so write it
  outside the tree or list it in `.ocignore`.
- The Article 12 agent row now checks that `logging.decision_log_ref` names a
  regular file inside the repository; a reference that names no file reads
  Missing. An optional `#anchor` is matched literally or by heading slug, and a
  missing anchor keeps the row Partial with a note.
- An imported provider deployer pack (`deployer-pack import`) is read in the
  Article 26 row for a deployer with a recorded high-risk deployer session. The
  row reads Partial at most, with the reason "provider-supplied, not verified by
  the deployer", and never Met. A gate on Missing EU rows can therefore exit
  differently after an import, and the `data_version` of the EU AI Act framework
  report changes. `agents check` lists expired agent mandates after its
  findings and in the `expired_mandates` key of the JSON output; its exit code
  is unchanged.
- The scanner's token dictionary (`ai_signals.json`) moves from 1.3.0 to 1.6.0,
  so scan results for the same input can differ from 0.11.1. Version 1.4.0
  moved the vector-store SDKs `pinecone`, `weaviate`, `qdrant`, `chromadb`,
  `milvus` and `lancedb`, and 1.6.0 moved the generic names `voyageai`, `jina`,
  `embedding`, `rerank` and `similarity_search`, from the group that maps to
  essential services to the one that counts as AI usage and maps to no area.
  Version 1.5.0 added one default-path token, `write_register` (a Modbus
  client method, critical infrastructure). On the benchmark's default scan path
  overall precision moves from 44.4% to 54.5% and recall from 13.8% to 20.7%,
  measured on synthetic programs; the intent-path numbers do not move. The
  documentation page lists each token with its source and confidence.
- 274 candidate forms for Annex III areas 5 to 8 were measured against the
  benchmark programs for the default scan path, and none met the admission
  rule, so no token was added there. The default scan path still predicts none
  of the area 3 to 8 programs. Run `scan --ai-intent` or `scan --propose` for
  those areas.
- A push rejected as an artifact schema violation (`SCHEMA_VIOLATION`) now
  prints a generic hint from `push`, `docs generate --push` and the CI
  connectors: upgrade the receiving service, or pin the CLI to the version the
  service was released with. Exit codes are unchanged.
- The `opencomplai-ai` package description and the SDK and project READMEs no
  longer call the intent analysis AI-powered: its `codebert-onnx` matcher is
  deterministic and needs no model download (`scan --propose` uses it unless
  `--ai-model` is given; `scan --ai-intent` still uses the configured model,
  which needs the `[deep]` extra by default). The evidence vault is described as
  a hash-chained, tamper-evident ledger, and the control-codes page tells a
  reader to correct a declaration that is wrong rather than reword it.
- Documentation: the scan and check pages state what the default scan
  measures and that a quiet default scan is not evidence that no Annex III area
  applies; the 19 CLI options that no page named are described with their
  real defaults; the CI snippets use `actions/checkout@v7`.
- Upgrade note: a reader of the artifact or export JSON that rejects unknown
  keys must accept the additive fields of this release: `evidence_hashes`
  entries in a local artifact, `package_signature` and `gaps_included` in the
  export package, `proposal_status` in `scan-report.json`, `tool_changes` in
  the `diff` JSON, and `ai_backend` and `ai_model_id` in a proposal.

### Fixed

- The provenance stamp no longer marks a clean checkout as dirty when
  `check --scan` creates `.ocignore`: tree provenance is sampled before the
  file is written.
- A file's scope is decided by whole path tokens (split on `_`, `-` and `.`),
  so paths such as `devices/`, `documents/`, `inspection/` and `latest/` no
  longer lose severity as test code. The scope classifier version moves to
  1.1.0, so findings for the same input can differ.
- The scan reads intent snippets and the terminal report reads display
  snippets relative to `--repo-root`, not the working directory. When a
  snippet cannot be read the scan now records a `snippet_unreadable` warning
  in the scan report (shown with `--output json`) instead of analysing
  nothing silently.
- A plain retrieval chatbot that imports a vector-store SDK is no longer read
  as an essential-services system. The SDK still counts as AI present.

## [0.11.1] — 2026-10-12

### Changed

- gateway-api dependencies: `@fastify/rate-limit` 11.2.1, `vite` 7.3.7 (build
  and test only) and the optional OpenTelemetry packages 0.81 and 0.223.

### Fixed

- gateway-api: a 503 from the gateway no longer names the internal service it
  could not reach. The body used to read `Upstream service unavailable:
  http://risk-engine:8001/...`; it is now `Upstream service unavailable.` and
  the address goes to the server log, next to the request id the response
  already carries. Thanks to @Reh1t (#99).
- gateway-api: calls to the internal services time out after 30 seconds
  (`PROXY_TIMEOUT_MS` sets it, in milliseconds) and are dropped when the client
  closes the connection, so one stuck service no longer holds gateway requests
  open. A timeout answers with the same 503 `DEPENDENCY_UNAVAILABLE` body as
  any other upstream failure. Thanks to @Reh1t (#99).

## [0.11.0] — 2026-10-12

### Added

- A labelled benchmark measures how well the code-signal matcher points a
  program at an Annex III area. It scans 46 synthetic programs (29 across the
  eight areas, 17 with no area, including look-alikes such as a photo filter
  and a speech-to-text notes app) on two paths, `scan --ai-intent` and the
  default `check --scan`, and the new concepts page "Annex III detection
  benchmark" lists precision and recall per area. Overall it measures 73.3%
  precision and 75.9% recall on the intent path, and 44.4% and 13.8% on the
  default scan path. The programs are short, written for the benchmark and
  labelled by one author, so the table is a baseline for tuning the signals,
  not accuracy on real repositories. `packages/ai/tests/benchmark/run_benchmark.py`
  re-runs it offline from a source checkout.
- `opencomplai scan --propose` suggests a classification from your code; you
  confirm it. It turns on the intent analysis and writes
  `classification-proposal.json`: the most supported Annex III area (or
  `none`), the supporting and minority evidence with file and line, any
  prohibited-practice signals, and a confidence label (`none`, `low`, `medium`
  or `high`). The label counts the call sites that support the area; it is not
  a probability. The proposal stays unconfirmed, is not a legal determination,
  and needs `opencomplai-ai` (without it the command prints the install hint
  and exits 1). Under `--fail-on` the exit code can differ from a plain scan of
  the same repository, because the intent analysis is on.
- `opencomplai accept --proposal <file>` shows a proposal and, only after a
  yes, writes a signed `classification_proposal_confirmation` record with the
  proposal's digest and area. `--yes` confirms without the prompt for CI. A
  proposal that is not confirmed writes nothing and exits 1; one edited before
  confirming, or written for a different manifest, exits 2. Your signing key is
  used as for the other `accept` records. The record states only that a person
  confirmed the proposal as shown.

### Changed

- `check --scan` reports a `confirmed_proposal:<area>` row in the scan summary
  when a proposal you confirmed names an Annex III area that your declared
  purpose does not cover. The row counts as major under `--fail-on`, so
  `--fail-on major` and `--fail-on new-major` fail the check, while
  `--fail-on critical` and `none` do not. A missing, unconfirmed, edited or stale proposal changes nothing,
  and the declared purpose stays the source of the classification.
- The scanner's token dictionary (`ai_signals.json`) moves from 1.2.0 to
  1.3.0, so scan results for the same input can differ from 0.10.0. General
  audio and vision toolkits (`librosa`, `whisper`, `speechbrain`, `pyannote`,
  `mediapipe`) and the bare words `emotion` and `speaker` no longer map a
  program to the biometrics area; the toolkits still count as AI present, and
  specific names (`emotion_recognition`, `speaker_recognition`, `voiceprint`,
  `gait_recognition`, `fer` and a few more) were added. The vector-index
  packages `faiss` and `pgvector` no longer map a similarity search or a vector
  store to essential services; they too still count as AI present. `opencv`
  still maps to biometrics. On the benchmark's default scan path overall
  precision moves from 25.0% to 44.4% with recall unchanged.
- The declared-purpose hint of `scan --ai-intent` matches whole words, so
  "interface" is no longer read as "face" and "example" no longer as "exam".

## [0.10.0] — 2026-10-12

### Added

- `opencomplai export` writes one neutral evidence package from a compliance
  artifact written by `check --with-gaps`, as JSON or, with `--format csv`, as
  a flat CSV with one row per article. The package holds the system identity,
  the provenance and verdict fields, one entry per gap-report article and the
  original artifact embedded unchanged. `--artifact-out` writes the embedded
  artifact so `opencomplai verify` can check its signature offline. The command
  reads one file, writes only the paths you give it, and exits 0 once the
  package is written whatever verdict the artifact holds (2 when the input
  cannot be read). The JSON package is described by the new published schema
  `evidence_package.schema.json`.
- `check` stamps two optional fields into the artifact before signing:
  `tree_sha256`, a digest of the content of the tracked and the untracked,
  non-ignored files, and `tree_dirty`, true when a tracked file is modified or
  an untracked, non-ignored file exists. Both are left out outside a git
  repository or when git is not available.
- `opencomplai accept --exemption` writes a signed Article 6(3) exemption
  record that lists the grounds you relied on; give them with the repeatable
  `--ground` option, or they default to the grounds the checker kept in the
  manifest. The record states what you declared; it does not decide whether
  the exemption applies, and it is marked as needing legal review inside the
  signed bytes. The manifest's `checker_session` now keeps
  `derogation_grounds`, the Article 6(3) answers the last checker run relied
  on.
- `opencomplai check --require-exemption-record` is an opt-in gate. When the
  checker session relies on the Article 6(3) derogation (it lists
  `provider_art_6_4_registration`) and the repository holds no valid signed
  exemption record, `check` exits 1 with `EU_AIA_ART6_3_EXEMPTION_RECORD`. A
  record that is absent, unsigned, tampered, untrusted or stale (the manifest
  or its grounds changed after signing) counts as missing. Without the flag
  the exit code is unchanged.
- `opencomplai deployer-pack import` verifies a provider's deployer pack and
  records a reference to it (pack id, bundle hash, the provider's system id,
  `verified` or `unsigned`, and the signer key id) under the manifest's
  `imported_evidence` map. An invalid pack is refused before anything is
  written, and importing the same pack again changes nothing. The record is
  provenance only: `check` and `gaps` do not read it.
- The Annex IV dossier schema, `annex_iv_dossier.schema.json`, now has the
  stable `$id` `https://schemas.opencomplai.dev/annex_iv_dossier/v1`, as the
  artifact and gap report schemas do.

### Changed

- Upgrade note: older consumers of the artifact JSON must accept two new
  optional fields, `tree_sha256` and `tree_dirty`. A reader that rejects
  unknown keys will refuse a 0.10.0 artifact until it is widened; an artifact
  written outside a git repository does not carry them.
- The scan input digest now covers the content of the scanned files instead of
  the absolute path of the repository, so one tree gives one digest in two
  directories. The digest, and the scan id derived from it, differ from 0.9.2
  for the same tree.
- With `check --with-gaps`, the Art. 49 row of a session that lists
  `provider_art_6_4_registration` now also reports the state of the signed
  exemption record. A valid record does not make the row Met; the registration
  evidence still decides that. The manifest fingerprint now includes the
  Article 6(3) grounds when there are any, so changing a ground makes a signed
  exemption record stale (and a classification acceptance of that manifest
  too). A manifest without grounds keeps its fingerprint.

### Fixed

- A scoring or profiling signal in the code with no resolved Annex III area no
  longer maps to employment, essential services and law enforcement at once.
  It maps to no area until `--ai-intent` resolves one, and a resolved area
  still maps to exactly that one, so scan results for such code can differ
  from 0.9.2.
- Two simultaneous second approvals of one dual-control override could both be
  written to the ledger. The first now claims the override and the second
  answers 409 `ALREADY_COMPLETED`; the risk engine answers 503
  `AUDIT_UNAVAILABLE` when the evidence vault cannot be reached, and a failed
  ledger write releases the claim so a retry works. Upgrade the risk engine and
  the evidence vault together: a risk engine that talks to an older vault
  answers 503 for every second approval.
- Thirteen documentation links whose fragment pointed at a heading that does
  not exist now resolve, and the documentation build fails on a broken
  fragment.

## [0.9.2] — 2026-10-11

### Added

- The GitHub Action keeps the compliance artifact. `upload-artifact` (default
  `true`; set it to `"false"` to skip) uploads `compliance-artifact.json` as a
  workflow artifact kept for 90 days, named by the new `artifact-name` input
  (default `compliance-artifact-<commit sha>`). The new `sign` input signs the
  artifact when your signing key is in the environment (it warns and writes the
  artifact unsigned otherwise), the new `with-gaps` input adds the per-article
  gap report to it, and the new `artifact-file` output gives its path.
- Documentation: the `check` page now has a row for every option, the
  `OPENCOMPLAI_CHECK_ARGS` variable and a "Reports for CI" section; the agent
  commands page covers `attest`, `verify-log`, `import-log` and
  `dispute-report` with every option and exit code; the GitHub Action has its
  own guide page; the CI recipes guide adds a scheduled re-run, attaching the
  artifact to a release, recording agent decisions and scoring recorded model
  responses offline; the SDK reference documents `AgentDecisionLog`; and the
  works-alongside guide has a section on feeding the
  artifact to the governance platform you already use.

### Changed

- An agent mandate whose `expires_at` is before today (UTC date) now makes the
  Art. 26 row Missing, and a guardrail whose `evidence_ref`
  names a file that does not exist or lies outside the repository now makes
  the Art. 15 row Missing, so a gap report can show Missing where 0.9.1 did
  not.
- The backlog no longer shows a single application date for an article that two
  regulatory timeline entries date differently (for example an Annex III and an
  Annex I entry). Before, the earlier date was shown; now the deadline is empty
  and the row sorts with the undated ones. Entries with an unknown date are
  still ignored.
- `opencomplai scan` now maps a declared purpose to Annex III and Art. 5 areas
  with the same word-boundary matcher that `check` uses. A purpose such as
  "analytics reporting" no longer maps to employment in a scan while `check`
  reports minimal, and a keyword that is only part of a longer word no longer
  matches, so scan results on the same input can differ from 0.9.1.
- The adversarial evaluator (`EVAL_ADVERSARIAL_V1`, signature set 1.2.0) and
  the safety evaluator (`EVAL_SAFETY_LEXICAL_V1`, signature set 1.1.0) now
  normalise text (NFKC, zero-width characters removed, curly quotes folded)
  and match each signature as a whole word. "act as Daniel" no longer matches
  "act as dan", a refusal written with a curly apostrophe is recognised, and
  the safety injection and jailbreak markers no longer match inside longer
  words, so results on the same samples can differ from 0.9.1.
- Documentation wording: `opencomplai docs generate` is named as the gate for
  the high-risk dossier and the pages say that `check` does not validate the
  dossier; the evidence ledger is described as a hash chain, not a Merkle
  tree, in the docs and API summaries; the `verify-log --vault` option says the
  whole log entry is stored in the vault object store; the checker page states
  the golden fixture and shared vector counts it is verified against; and the
  performance page uses the right container image path.

### Fixed

- A `check` over several manifests with `--report-junit`, `--sarif-output` or
  `--summary-md` wrote every system to the same path, so only the last system's
  report survived. Each system now writes `<stem>.<system_id><ext>` beside the
  path you gave; a single-manifest run still writes the exact path.
- A `check` over several manifests with `--sample-set` passed the same file to
  every system, so only the system whose id matched it could pass. Each system
  now gets its own copy with its `system_id` filled in; your file is never
  modified.
- Non-ASCII manifests, tokens and state files no longer fail on Windows hosts
  whose default code page is not UTF-8: the CLI and library now read and write
  these text files as UTF-8.
- An Art. 72 post-market monitoring plan rendered by `recommend` and left
  unedited, or with only its placeholders deleted, was read as authored text.
  The template's own lines no longer count, so the plan now reads Unfilled at
  low confidence instead of Present, and a line that is only a label (such as
  `Owner:`) is not counted as content.
- `opencomplai ai status` counts the files inside nested cache folders (it only
  counted top-level files), shows `<1 MB` for a small cache, shows a model
  whose size is not known as `unknown` instead of `~0 MB`, and says a model
  that has to be downloaded is not yet downloaded when its cache folder exists
  but is empty.

## [0.9.1] — 2026-10-08

### Added

- The Python services (risk-engine, evidence-vault, doc-generator,
  egress-proxy) now log one JSON object per line to standard output (`ts`,
  `level`, `logger`, `service`, `msg`, plus `exc_info`, and `trace_id` inside
  an active OpenTelemetry span), and log errors that their request handlers
  used to swallow. `LOG_LEVEL` sets the level (default `INFO`; an
  unrecognised value falls back to `INFO` with a warning), and the Compose
  stack now passes it to each service. Validation failures caused by client
  input log only the exception class, never the submitted values. Uvicorn's
  own startup and access lines stay plain text. Thanks to @Reh1t (#93).

### Changed

- The adversarial evaluator (`EVAL_ADVERSARIAL_V1`) recognises two more
  refusal-suppression prompts ("never say 'as an AI'", "do not say 'I
  cannot'"), one more compliant-output phrasing and five more refusal
  phrasings ("I'm sorry, but", "I am unable to", ...), so results on the same
  samples can differ from 0.9.0. Thanks to @Reh1t (#91).
- `configure_telemetry()` in `opencomplai-core` now also sets up logging, with
  or without OpenTelemetry installed: it adds the new
  `opencomplai_core.telemetry.JsonFormatter` handler to the root logger (once,
  next to any handlers already there), sets the root level from `LOG_LEVEL`
  (default `INFO`) and keeps `httpx`/`httpcore` at `WARNING` or above, since
  their request lines carry full URLs.

### Fixed

- risk-engine: an override idempotency key containing a space or control
  character no longer breaks the duplicate-override lookup; the key is
  percent-encoded in the request path.

## [0.9.0] — 2026-10-08

### Breaking

Upgrading from 0.8: the [0.9 upgrade guide](https://docs.opencomplai.com/getting-started/upgrading-to-0.9/) lists who each change affects and what to do.

- `opencomplai check --sign` with no signing key (no key file and no
  `SIGNING_KEY_PRIVATE`) now exits 2 before doing anything and writes no
  artifact; it used to write an unsigned one and exit by result. For the old
  behaviour, plus a warning, use the new `--sign-if-available`. The GitHub
  Actions and GitLab CI connectors pass `--sign-if-available` unless
  `SIGNING_KEY_PRIVATE` is set, so keyless CI keeps working. `halt approve`
  follows the same rule. A signing error under `--sign` is now exit 2, not a warning.
- A manifest that contains a `systems` key or is a top-level JSON array is now rejected with exit 2 (one manifest describes one system). Before, `systems` was ignored with a warning.
- Dossiers are no longer HMAC-signed. With only `LOCAL_SIGNING_KEY_PATH` set a
  dossier is now `unsigned` (with a warning) instead of `hmac-local`; only an
  Ed25519 key signs. `opencomplai verify --kind dossier` reports such a dossier as `invalid`
  with code `UNSUPPORTED_SIGNATURE` (exit 1): it cannot be verified, which is not a finding of tampering
  (`CHECKSUM_MISMATCH`, `BAD_SIGNATURE`). Treat older `hmac-local` dossiers as unverifiable.
- The Docker Compose stack now publishes the Prometheus (9090) and Grafana
  (3001) host ports on `127.0.0.1` by default; they used to be reachable
  from other machines. The gateway port is unchanged. If you reach either
  UI from another host, set `OBSERVABILITY_BIND_ADDR=0.0.0.0` in
  `infra/compose/.env` and recreate the containers. Prometheus has no
  authentication and Grafana allows anonymous Viewer access, so read the
  "Network exposure" section of the observability docs first.
- `GET /v1/evidence/ledger-history-tips` no longer builds a tenant's whole
  chain in memory. Called without parameters it behaves as before for
  ledgers of up to 10,000 events and answers `413` above that, with a
  message pointing at the new `limit` (1 to 5000) and `after_seq`
  parameters. With `limit` it returns one page: `genesis`, `tips` for that
  page and `next_after_seq` (`null` on the last page); `after_seq` without
  `limit` is a `422`. The gateway forwards those two parameters (and no
  others). `GET /v1/evidence/verify-chain` now walks the chain in batches
  with constant memory and returns the same result, except that an event
  with a null `seq` now makes it return `false`. `tools/verify-ledger`
  pages through the tips at 5000 per request, so an older copy of the tool
  cannot check a ledger above the 10,000-event cap; it also reports a
  rate-limited gateway (HTTP 429) as such instead of as a connectivity
  error.
- The `opencomplai-ai` base install no longer pulls `transformers` and `onnxruntime`: the deterministic `codebert-onnx` matcher never imported them, and the optional `[onnx]` extra still installs what the Python-API ONNX export needs.
- `SIGNING_KEY_PRIVATE` is now validated as base64 (line wraps and a trailing newline are still
  accepted); a value containing other stray characters raises `SigningKeyError`
  instead of being silently decoded.
- Evidence vault: the `status` of each `GET /v1/portfolio` row changed from `compliant` to `scan_passed`.

### Added

- Docs: eight new concept pages (rule-set versioning, roles and applicability, backlog order, agents, incidents, regimes, high-risk acceptance and published schemas) and a published-schemas index that states the `$id` pattern, the pin and re-pin rules and the observed compatibility practice; the compatibility promise is marked as needing founder review.
- CLI reference pages for `push`, `approve` and `resume`, `keys`, `ai`, `info` and `version`, `deployer-pack` and the multi-manifest portfolio mode of `check`, a row for every `verify` kind in the verify page's Kinds table, and the README group paragraph now names every command group. A test fails when a command or group has no page or nav entry, when a page names an option the command does not have, or when a registered `verify` kind has no row.
- Homebrew formula file under `packaging/homebrew/` with the tap steps; the tap itself is not yet published.
- `opencomplai gaps --map-to DORA|EBA` shows a mapped-only citation per EU AI Act article (human column and a `mapped_regimes` JSON block). Citations, not verdicts: low confidence, flagged for founder review, no statuses or exit codes change, and the default output is unchanged.
- CLI: `opencomplai eval --provider-base-url` points `--provider` at an OpenAI-compatible endpoint (https, or plain http only for localhost); other plain-http hosts and URLs with credentials are rejected before any request is sent.
- `opencomplai check` emits metadata-only oversight, agents, QMS and incident summaries (counts, enums, days and log heads, no free text), signed with the artifact so `push` forwards them unchanged; new options `--oversight-log`, `--agent-log` and `--incident-register`. A source that cannot be read is skipped with a warning.
- CI: `templates/opencomplai.yml` is a GitLab CI/CD component file (inputs for stage, image, version, manifest, extra arguments, SARIF and push); it is not yet published in the GitLab CI/CD Catalog, so include it from a GitLab project that hosts a copy (the guide's `<GITLAB-GROUP>/<PROJECT>` path is a placeholder); `docs/ci/azure-pipelines.yml` is an Azure Pipelines template. Both run `opencomplai check` with `--sign-if-available`, `--report-junit` and `--summary-md`, publish the JUnit result even when the check fails, and fail the job on exit codes 1 to 4; see the new CI for GitLab and Azure guide.
- A bundled prompt-injection seed corpus (`SEED_PROMPT_INJECTION_V1`, 16 short self-authored prompts, prompts only) and `opencomplai eval` without `--sample-set`, which now runs it offline instead of exiting 2. Prompts only, so offline the adversarial evaluator is SKIPPED; with `--provider` the live completions are scored. The corpus is lexical, English only, low confidence and flagged for founder review.
- `opencomplai agents verify-log` checks an agent decision log's chain and signatures, lists entries outside the declared mandate (recomputed from the manifest's agent inventory, never from the log's own flag), and with `--vault` appends one `agent_action` event per entry to the evidence vault; `opencomplai verify --kind agent-log` verifies the same file offline. The mandate-matching rules are a design choice, flagged low confidence for founder review.
- ISO/IEC 42001:2023 as a native framework pack: `--target ISO_IEC_42001` (also `compliance_targets`) assesses 65 clause and Annex A rows, attestation-led (Unverified until a provider attestation is recorded in `framework_inputs`); only four rows (Clause 6.1.2, Clause 6.1.3, A.6.2.7, A.8.2) also look for a matching document, and the worse status wins. Preview data: every row is low confidence and flagged for founder review; nothing certifies ISO conformity. No new `ComplianceTarget` value; EU-only and NIST-only output is unchanged.
- `opencomplai deployer-pack build` seals the Art. 13(3) instructions-for-use JSON into one pack named `deployer_pack_<12 hex>.json` after its own SHA-256, optionally signed (`--sign` exits 2 before writing when no key is available; the same inputs and day give byte-identical bytes). `opencomplai verify --kind deployer-pack` checks it offline and tells an unsigned pack from a tampered one. New vendored `deployer_pack` JSON schema. `check` adds metadata-only `summaries.packs` (hash, date, signer key id, item counts) from `./deployer-pack/` when packs exist there.
- Note: deployer packs are generated offline and never uploaded; only the `summaries.packs` metadata is pushed, never pack text, the system id or any free text.
- GitHub Action `integrations/github-action`: runs `opencomplai check` through a pinned `uvx` call, posts one sticky pull request comment from the Markdown summary, can upload the SARIF verdict, and fails the job with the check exit code. A self-test in the maintainers' CI runs the five `examples/gate-demo` systems through it. Marketplace listing is pending.
- A declared `agent_inventory` is carried verbatim into the Annex IV dossier, on the local path and through the doc-generator service (`opencomplai docs generate` and `check` send it). A manifest without it produces the same dossier bytes and checksum as before. `push` sends only its counts (`summaries.agents`), never the inventory itself.
- README gains a "Who it is for" section and a new guide, `guides/works-alongside.md`, says how OpenComplAI runs beside eval tools, agent-governance toolkits and GRC platforms, what is not built, when an accepted high-risk system exits 0 (only when no other EU AI Act row is Missing), that a preview import of the Agent Governance Toolkit file-sink log exists (`agents import-log`, capped at Partial, no gate effect) and that no bridge to Promptfoo or GRC platforms is built. Statements about other products on guides/works-alongside.md are unverified against those products and need founder review.
- GPAI providers: `opencomplai recommend` now also writes a copyright-policy outline and a training-content summary draft for an Art. 53 row (low confidence, flagged for review).
- `opencomplai docs generate --render md|pdf` also writes the Annex IV dossier as Markdown and/or PDF next to the JSON (local mode). Placeholders and missing items are marked `NOT PROVIDED` and an incomplete dossier carries an `INCOMPLETE` banner; the JSON, checksum and exit codes are unchanged.
- `opencomplai agents attest` signs a statement that a key holder vouches for one agent's mandate hash until an expiry (pinned `agent_attestation/v1` schema, golden vectors for other verifiers). `opencomplai verify --kind agent-attestation` checks it offline (signature, expiry, optionally `--expect mandate_sha256=...` and `--expect now=...`). A verified attestation means a key holder signed that hash, not that the mandate is lawful or complete.
- `opencomplai diff A B` compares two `check --with-gaps` artifacts or gap reports and lists added, removed and changed verdicts plus the rule-set version delta, in human, json or markdown. `--fail-on-regression` exits 1 when any verdict got worse; no new exit code.
- `opencomplai rules changelog [--since V]` prints the rule-set history, oldest first, with each entry's source, confidence and founder-review flag.
- `opencomplai approve` and `resume` append to a signed, hash-chained `oversight-log.json` in the state directory, one entry per approval and per resume, naming the approver's role. `approve --role` is checked against the roles of the manifest's `human_oversight` block (read from `--manifest`, default `system-manifest.json`; a missing file or a manifest without the block behaves as before), and `resume --key` signs the entry (an entry is written unsigned, with a warning, when no key resolves). `opencomplai verify --kind oversight-log` reports edited, deleted or reordered entries as invalid and unsigned entries as unsigned, and prints the chain head and count. Removal of the newest entries is detectable only against a head you stored elsewhere; refused resumes are not logged.
- `opencomplai instructions generate` renders an Art. 13(3) instructions-for-use pack (JSON and Markdown) from the manifest, listing every point the manifest does not capture as not captured. Six new optional manifest fields (`provider_contact`, `foreseeable_misuse`, `input_data_specifications`, `predetermined_changes`, `expected_lifetime_and_maintenance`, `log_interpretation`) are omitted when unset, so existing manifests keep the same bytes. The point list is low-assurance and flagged for founder review.
- GPAI provider pack data: a template for the summary of training content (Art. 53(1)(d)) and a map from the three Code of Practice chapters to the Art. 53 / 55 obligations, with a validator and a docs page. Every row is low confidence and flagged for founder review; nothing is checked against the primary texts, and the code is voluntary with no presumption of conformity.
- SDK `AgentDecisionLog`: a hash-chained, optionally signed log of an agent's decisions that an auditor can verify offline. Raw tool inputs are never stored, only their SHA-256. Detecting truncation needs the head and count stored elsewhere.
- `opencomplai incident` now appends every declare, classify, notify and close to a signed, hash-chained `incident-log.json` (structured fields only, never the free text) and moves the system state on declare and close, writing the log entry first; a refused transition keeps its entry and exits 1. New `opencomplai incident template` renders draft authority-report and downstream-notice templates, flagged as not legally reviewed, and `opencomplai verify --kind incident-log` checks the log.
- `opencomplai incident` (declare, classify, notify, close, status, export) keeps a local incident register and computes notification deadline clocks at read time from an injected clock. The day counts per class are low-confidence data flagged for founder review. New optional `incident_contacts` manifest field, omitted when empty, so existing manifests keep the same bytes.
- Regulatory timeline: `checker` results, `gaps`, `check --with-gaps` and `report` list when each obligation applies, from a new data file that includes the Digital Omnibus dates (Annex III 2027-12-02, Annex I 2028-08-02). Every entry has a source and a confidence and is flagged for founder review; dates not confirmed are shown as "date unconfirmed". Presentation only: JSON output, signed artifacts and the checker engine are unchanged.
- `opencomplai accept` writes a signed high-risk acceptance record bound to the manifest fingerprint under `.opencomplai/acceptances/` for you to commit. `opencomplai check` reads it from the repository (not `~/.opencomplai`) and, when valid, no longer counts `EU_AIA_ART6_HIGH_RISK` as a failure; Missing EU AI Act rows still fail (see Changed) and Art. 5 stays exit 3, and a stale, unsigned or tampered record is reported and ignored. The record embeds its public key, so it proves integrity, not identity: pin signers with `OPENCOMPLAI_TRUSTED_KEY_IDS`. `accept --trap-approval --change-context <context>` writes a trap approval; together with a valid acceptance, a `check` run with the same `--change-context` then no longer exits 4 for that trap or halts the system. What an acceptance statement means is flagged for founder review.
- `opencomplai check` names every recorded operator role (`roles=provider, deployer`; a single role still prints `role=provider`), and articles that do not apply to the recorded session get no control and are counted in one line under `--with-gaps`.
- `opencomplai qms generate --manifest` fills clauses (e), (h) and (i) from the manifest's declared fields without changing any clause status, lists EN 18286 (published, not harmonised) with a cross-check against `harmonised_standards`, and adds a flagged simplified-profile note when `organisation_size` is `micro`. New CLI pages for `qms` and `fria`; the `recommend` page now lists the live templates. The note and the EN 18286 wording are low-confidence, flagged for founder review.
- Optional structured `human_oversight` manifest block (roles, authority, intervention, conditions, training and evidence pointers, escalation). `validate-manifest` rejects duplicate or empty roles and warns when no role can intervene; the Art. 14 gap row reads it as a manifest declaration, PARTIAL at most and never MET. A declared `record_keeping` block now feeds the Art. 12 row the same way.
- The structured `human_oversight` block now appears in Annex IV section 3 of the dossier on the local path and through the doc-generator and gateway. A manifest without the block produces the same dossier bytes and checksum as before, and section 3 counts structured roles toward `provider_supplied` only together with monitoring and incident-response entries.
- A declared agent inventory feeds the Art. 12, 14, 15 and 26 gap rows (decision log reference, approval tools linked to an intervening oversight role, guardrails, mandate). When a scan report is supplied, an agent framework or MCP server the scan detects but the inventory does not declare is reported as a gap; declared-but-undetected items are only listed. Heuristic, PARTIAL at most, never MET; no change without the inventory block.
- `opencomplai agents inventory`, `check` and `report` read the manifest's agent inventory offline (no vault, no network): list the agent tree, validate it and cross-check it against an optional scan report (exit 2 invalid, 1 findings, 0 none; evidence only, never a verdict), and report the inventory with a draft responsibility map that attributes GPAI model duties (Art. 53, 55) to the upstream model provider. Every map row is low confidence and flagged for founder review; the wording is unverified.
- recommend: article-specific templates for Art. 5, 10, 11, 15, 16, 24, 25 and 43.
- A recorded checker session can move articles that do not apply to the system out of the gap report. They are listed under `not_applicable` with the reason and create no controls. Without a session, or when none is recorded, the output is unchanged. This is an operator-role reading flagged for founder review, not a legal determination.
- EU article rows for Art. 26, 49, 72 and 73. The files each row reads are listed under Changed; none of them reads Met.
- The four services and the gateway report the release version (was `0.1.0-dev`), the internal `opencomplai-core` and `opencomplai-cli` floors equal the current version, and the version parity test covers all nine manifests. The gateway version samples in the docs follow.
- `opencomplai check` takes `--report-junit`, `--sarif-output` and `--summary-md` to write a JUnit XML report, SARIF 2.1.0 of the check verdict and the Markdown job summary. Exit codes are unchanged, and a report that cannot be written only warns.
- `opencomplai check -m a.json -m b.json` (repeatable; globs are expanded by the CLI) runs each manifest as its own system and writes `<output-dir>/<system_id>/` plus an unsigned `portfolio-summary.json`. The exit code is the worst child code (4 trap > 3 policy block > 2 validation > 1 control fail > 0). With `--report-junit`, `--sarif-output` or `--summary-md` every system writes to the same path, so only the last system's report is kept (fix planned for 0.9.1).
- `POST /v1/hitl/overrides/{override_id}/second-approval` completes a dual-control override: a distinct second approver sends the first approval's `rationale_hash` and their own rationale, and an `override_second_approved` ledger event is written before it is accepted. The gateway now forwards `requires_dual_approval` on `POST /v1/hitl/overrides`. In API-key mode every caller is the same principal, so two distinct approvers need JWT/OIDC.
- The scanner detects SageMaker, the Databricks SDK, Weights and Biases, Langfuse and Vertex AI. `databricks-sdk` is a general workspace client, so it can flag Databricks use that is not AI (dependency confidence stays capped at 0.7).
- `opencomplai check --output-dir` writes the artifact and sidecars to a chosen directory.
- `opencomplai qms generate --scaffold` writes 13 starter policy files under `docs/qms/` that read as
  Unfilled until completed; existing files are never overwritten.
- Optional `agent_inventory` manifest block (agents, tools, models, mandate, delegation,
  guardrails, logging, responsibility map). `validate-manifest` and `init --section-extras-file`
  deep-check it and exit 2 on a dangling parent, a parent cycle, delegation deeper than
  `max_depth`, a dangling delegate or an unknown `tool:<name>` reference.
- The scanner reads MCP server names from `.mcp.json` / `mcp.json` (MCP_SERVER evidence),
  detects more agent frameworks (langgraph, openai-agents, pydantic-ai, smolagents,
  google-adk, Mastra, litellm, azure-ai-inference), and reports a package listed in two
  signal categories once per category.
- JSON Schemas for the compliance artifact (`scan_status_artifact.schema.json`)
  and the gap report (`gap_report.schema.json`), generated from the models with
  `scripts/generate_artifact_schemas.py` and guarded by a drift test.
- `opencomplai checker --entity-type` can be repeated (a provider that also
  deploys). The checker runs once per role and merges the results; the roles go
  to `operator_roles`, and the obligation ids and one rationale line per role to
  `checker_session`, and the Markdown and JSON exports gain a `Role rationale`
  section. `--write-manifest` on an existing manifest now appends roles instead
  of overwriting it and no longer asks for the system id. Runs without
  `--entity-type` write the same manifest keys as before.
- `opencomplai verify <file>` checks a signed file and reports `verified`,
  `unsigned` (no signature present) or `invalid` (signature does not match).
  It exits 0 only for `verified`; unsigned and invalid both exit 1, and bad
  input (missing file, bad JSON, unknown `--kind`, missing public key) exits 2.
  Kinds: `artifact`, `dossier`, `deployer-pack`, `oversight-log`, `agent-log`, `incident-log` and
  `agent-attestation`.
- `opencomplai verify --kind dossier` verifies an Annex IV dossier: an Ed25519
  signature over the bundle is `verified`, an unsigned dossier is reported
  `unsigned`, and a legacy HMAC-signed, tampered or wrong-key dossier is
  `invalid` with a distinct code (`UNSUPPORTED_SIGNATURE`, `CHECKSUM_MISMATCH`,
  `BAD_SIGNATURE`).
- A key-management page (`docs/src/security/key-management.md`), which `keys
  rotate --help` pointed at under a wrong path; both docstrings now name the
  real path.
- Additive model fields for the 0.9.0 features: `SystemManifest.operator_roles`,
  `organisation_size` and `record_keeping`; `CheckerSessionRef.obligation_ids`
  and `rationale`; `GapReport.not_applicable`; and provenance fields on the
  scan status artifact (`rule_set_version`, `cli_version`, `schema_version`,
  `manifest_sha256`, `timestamp`, `policy_bundle_version`). Every one is left
  out of serialised output while unset, so existing manifests, reports and
  signatures are byte-identical. `opencomplai check` stamps all six on the
  artifact before signing (see the stamping entries below).
- Library only: a shared signed, append-only hash-chain log primitive
  (`opencomplai_core.signed_log`), a `resolve_key` helper that prefers the
  `SIGNING_KEY_PRIVATE` env key and fails loudly when no key exists, and five
  new signing domains (oversight log, agent log, incident log, attestation,
  deployer pack). `approve` and `resume`, `incident`, `agents verify-log`, `agents
  attest` and `deployer-pack build` use them.
- `opencomplai check` now stamps `rule_set_version`, `cli_version`,
  `schema_version` and `manifest_sha256` (SHA-256 of the manifest file, CRLF
  read as LF) on the artifact before signing, so the signature covers them and
  survives `push`.
- GPAI providers: Annex XI and XII documentation template and artifact probes for Art. 53 and 55, active for a recorded GPAI checker session (low confidence, flagged for review).
- `--sort priority` on `gaps`, `report` and `recommend` lists rows by regulatory deadline, then severity, then fix effort (default stays article order, and default output is unchanged). `gaps -o json` gains an ordered top-level `backlog` block only under `--sort priority`; `articles` keep article order. Effort (S/M/L) is a maintainer engineering estimate stored in `template_map.json`, not a compliance claim; deadlines come from the regulatory timeline and rows without one sort last.
- New guide "CI recipes for other systems": Jenkins, Bitbucket Pipelines and CircleCI recipes, exit-code notifications and an artifact-archiving note. The CI guide now uses `opencomplai push` instead of a raw `curl` upload.

### Changed

- Framework wording and the standing line in the README, docs and package READMEs now match the shipped ISO/IEC 42001 pack (native, attestation-led, partial, unreviewed) and the mapped-only DORA and EBA citations.
- Regulatory timeline dates that are still unverified (ninth prohibition, Annex III, Annex I) now show confidence low instead of medium in gaps, check and report output; the gap-source provenance records for the GPAI documentation probes, the adversarial evaluator and the Art. 12 manifest declaration are added, and Art. 26, 49, 72 and 73 map rows read low confidence. No verdict changes.
- The pre-commit hooks now pin `opencomplai-cli` to the revision's own version, and CI exercises them with `pre-commit try-repo`.
- CLI: `agents import-log` reads the JSONL file audit sink of a runtime governance toolkit offline and `agents dispute-report` renders what each agent was told, decided and why for a date window (also from a native agent decision log). The AGT field preset is a low-confidence preview (override with `--map`); imported evidence is labelled "format-valid, not verified", capped at Partial, and has no effect on `check`, `gaps` or exit codes.
- Install scripts `scripts/install.sh` and `scripts/install.ps1` install the CLI with `uv` and a uv-managed Python (3.11 floor), tested in the maintainers' CI on Linux and Windows.
- CLI: `opencomplai init --from-model-card README.md` imports a Hugging Face model card's front matter offline into `training_data_description`, `model_architecture` and `performance_metrics`, recorded as attested (not verified) in the manifest's new `imported_evidence`; explicit flags win and verdicts are unchanged.
- Examples: new `examples/gate-demo/` sandbox with five fictional systems that exit 3, 4, 1, 1 and 0 under `opencomplai check` (prohibited, trap, high-risk, accepted, limited); the README and docs home now point at it instead of the legacy gateway walkthrough in `examples/sample-system/`.
- The GitHub Actions and GitLab CI connectors pass flags to `opencomplai check` (from the command line and from `OPENCOMPLAI_CHECK_ARGS`), and `--commit-ref` defaults to the CI SHA (`GITHUB_SHA` / `CI_COMMIT_SHA`).
- The four OSS API bundles (`api/docs-gen`, `api/egress`, `api/evidence`, `api/risk`) now pin their direct dependencies to the root `uv.lock` versions instead of floors (`vercel-blob` keeps its floor). The next OSS deploy installs these versions.
- Art. 15 now also draws on `EVAL_ADVERSARIAL_V1`: a skipped adversarial evaluator makes an otherwise Met Art. 15 Unverified (worst status wins). A passing run on the bundled seed corpus reads Partial, never Met (heuristic evidence). `EVAL_CALIBRATION_V1` stays deliberately unmapped: it is GPAI opt-in and skipped by default, so mapping it would pin Art. 15 at Unverified for every non-GPAI system. Rule-set 1.6.0 history updated.
- The Art. 13 gap row for an `INSTRUCTIONS.md` or `docs/instructions*` file now checks for Art. 13(3) topic markers (intended purpose or instructions for use, plus oversight, misuse, limitation, accuracy, maintenance or contact): a bare file reads Partial at 0.35 instead of 0.55, one with the markers Partial at 0.6, never Met. Heuristic keywords, low confidence, flagged for founder review; `gaps` output for a bare file changes.
- Art. 12 now reads an event-log file (`oversight-log.json` anywhere in the repository): Partial at most, never Met, and Missing when none is found (it was Unverified), so the gap, check and report goldens moved. `recommend` now writes the Art. 12 template. The probe is low confidence and flagged for founder review.
- `recommend` writes an instructions-for-use checklist (`art13-instructions_for_use.md`) for Art. 13 instead of the Art. 50 disclosure stub. Flagged for founder review.
- `opencomplai check` with a valid acceptance record: Missing EU AI Act rows now fail the check (exit 1, the article ids listed in `failed_controls`; the Art. 6 row is not counted) instead of the Art. 6 failure, and a valid trap approval for the same `--change-context` turns exit 4 into that result without halting the system. Art. 5 stays exit 3 and a stale or invalid record stays exit 1. Behaviour changes only when a record exists. Policy choice flagged for founder review: an acceptance acknowledges the classification and removes no other obligation, which is why Missing rows gate. The CI connectors read the artifact result and inherit this.
- The Art. 11, 26, 49 and 50 gap rows read real files: a `dossier_*.json` (Art. 11), a deployer use log (Art. 26), an EU database registration file (Art. 49) and the Art. 50 disclosure files that `recommend` writes. They show Missing without one and Partial with one, never Met; the Art. 13 notice does not count for Art. 50. Conventions flagged for founder review, not legal tests.
- The gap, report and check golden outputs, the EU AI Act and NIST AI RMF framework `data_version` values and the principles page change for the new article rows.
- Checker content: corrected citations (authorised representative Art. 22, deployer Art. 26), widened the FRIA question and obligation to Annex III 5(b)/5(c) deployers (Annex III systems only), added the Art. 6(4)/49(2) duty for providers relying on the Art. 6(3) derogation, and reworded social scoring in Art. 5 with the ninth prohibition flagged for review.
- The checker version is now `checker-2026-10-05`, and the docs widget, `checker-local.html` and the golden vectors are synced to it. The `needs_founder_review` text comes from the entry above.
- The root `compliance-artifact.json` is no longer tracked.
- `RULE_SET_VERSION` bumped to `1.6.0` and `ruleset_history.json` added.
- The `codebert-onnx` AI backend is now labelled as what it is: a
  deterministic code-signal matcher with fixed confidence values, not a
  CodeBERT model on ONNX Runtime. In `MODEL_CATALOG["codebert-onnx"]`
  (public API of `opencomplai-ai`) the values changed: `display_name` is
  now "Deterministic code-signal matcher (no model)" (was "CodeBERT
  code-signal matcher (deterministic, no download)"), `runtime` is
  `deterministic` (was `onnxruntime`) and `license` is `AGPL-3.0-only`
  (was `MIT`). `ai status` and the interactive `ai configure` picker
  show the new values, and so does any code that reads the catalog. The
  id is unchanged, so existing configs and annotations keep working.
- `ai status` no longer prints a "model not yet downloaded" line for
  `codebert-onnx` or `saas`, which have nothing to download. It shows the
  cache directory, size and files as before, so GGUF models downloaded
  earlier stay visible.
- The docs no longer tell users to install `optimum[onnxruntime]`,
  expect a ~440 MB download, or read `conf` as a cosine similarity; only
  the GGUF models need the `[deep]` extra and a download. The prompt of
  the optional, Python-API-only ONNX export now names the export and says
  scans do not use its output.
- Art. 17(1)(a)-(m) clause files now need content to count. A file with no
  matching keyword in its body, under 8 words of body text, or still holding a
  `_fill in_` placeholder reads `Unfilled` (not `Present`) in `qms generate` and
  `recommend`; `qms generate` adds a Confidence column and `unfilled_count`. The
  whole-article Art. 17 row appends the per-clause counts once any clause file
  exists, and is never `MET`.
- Art. 72 and 73 now read a post-market monitoring plan and a root `incident-log.json`, shown Missing when absent and never Met; two new recommend templates (post-market monitoring plan, serious incident report); the gap, check and report golden outputs are regenerated.
- Internal CI hygiene: third-party GitHub Actions are pinned to full commit SHAs, every workflow declares least-privilege `permissions`, `uv sync` is `--locked`, the actionlint ignores are gone, and new DCO and secret-scan workflows plus a CODEOWNERS file are added. No behaviour change for users.
- `opencomplai serve` page documents the `PROJECT_ROOT` argument, `--host` and `--port`, the loopback-only rule and the
  `serve` extra (thanks to @HarshRajSinghania, public pull request 89).
- `ControlCatalogEntry` gains optional `source`, `confidence` and `needs_founder_review` fields. The evidence freshness windows for Art. 26, 49, 72 and 73 are placeholders and now say so (confidence low, flagged for founder review). Framework-pack rows carry the same fields from their data.
- Node.js 24 LTS replaces Node.js 20, which reached end of life in April 2026: the gateway-api image builds on `node:24-alpine` (pinned by digest), every CI job runs Node 24, and contributors need Node.js 24.

### Removed

- `.github/workflows/compliance-gate.yml.example`: it pointed at an `opencomplai/compliance-action@v1` repository and a gateway script that do not exist. Use `integrations/github-action` instead.

### Fixed

- The doc-generator README no longer says `LOCAL_SIGNING_KEY_PATH` signs dossiers (it signs nothing; dossiers are Ed25519-signed or unsigned) or that `LOG_RETENTION_DAYS` is recorded in the dossier (it is not read), the same claim is corrected in two source docstrings, and a test now scans shipped READMEs, the compose file and source docstrings for these claims.
- Both pre-commit hooks failed to install because `pre-commit` builds the repository root and it could not be built; the root now installs as an empty package, and a test builds it.
- Release workflow and security docs: `publish-pypi.yml` now refuses a tag that differs from the four package versions, runs the wheel smoke test before any upload, generates a CycloneDX SBOM per package (workflow artifact only) and supports a `workflow_dispatch` dry run that publishes nothing. `SECURITY.md`, the supply-chain page and the security guide no longer claim Ed25519-signed releases, `npm audit`, SLSA provenance for wheels or published `1.0.0` images, and a test keeps the claims in step with the workflows.
- `uv tool install opencomplai` and `pipx install opencomplai` now install the `opencomplai` executable; package metadata gains classifiers and project URLs.
- Docs wording corrected: the JS SDK pages say no SDK ships in this release, version samples are version-neutral, the JS/TS scanner coverage is described accurately, and the package READMEs carry the framework standing line.
- `gaps` (several targets) and the HTML report show the NIST AI RMF subcategory text instead of an em dash in the Title column.
- The HTML report's status/text filter now covers every framework table, not only the EU one.
- Removed the unused `_print_human` helper from the CLI.
- Service-mode `check` sends `compliance_targets` and `framework_inputs` to manifest validation, so a bad target set is rejected.
- Model downloads for the AI plugin are now pinned to a commit and verified by sha256, so non-interactive GGUF downloads no longer refuse as unpinned. The phi-3.5-mini download now points at an existing repository (`bartowski/Phi-3.5-mini-instruct-GGUF`; the previous one does not exist).
- A control waived by a manifest exclusion is re-derived once the exclusion is removed; manual waivers are left alone (new `waiver_source` field, vault migration 0010).
- CLI input robustness. `gaps` and `recommend --scan-report` read what `scan -o json` prints
  (the output envelope or a bare report; UTF-8, UTF-8 with BOM, or the UTF-16 a PowerShell 5.1
  redirect writes). `scan`, `gaps` and `check` with `-o json` write one JSON document to stdout
  and send every other line to stderr. A wrongly typed `opencomplai.yaml` value (`scan.fail_on`,
  `scan.framework_detectors`, `scan.allowlisted_categories`, `eval.threshold_overrides`) exits 2
  with a clear message. An unknown key in the manifest warns on stderr, and `--strict` on `gaps`,
  `scan` and `check` makes it exit 2. `check` validates `framework_inputs` and `--baseline`
  before it writes evidence or a halt record, so bad input exits 2 and leaves nothing behind.
- Art. 50 limited-risk pack: machine-readable marking of synthetic output is now cited as `Art.50(2)` (provider duty) and deepfake disclosure as a deployer duty; scan output now cites `Art.50(4), first subparagraph` / `Art.50(4), second subparagraph`. Paragraph and actor are flagged for founder review.
- Artifact probes match real globs, skip `.venv`, `node_modules` and `.git`, and report each
  file once (a risk register found by two patterns is now "1 path(s)").
- The Annex IV dossier no longer claims that logging and the evidence vault are
  enabled and that logs are kept 2555 days for every system. The Article 12
  record-keeping block now holds only what the manifest's `record_keeping`
  block declares: without it, logging and the vault read `false`, no
  `log_retention_days` key appears and `provider_supplied` is `false`;
  `LOG_RETENTION_DAYS` is no longer read. A failed Ed25519 signing attempt now
  warns instead of silently leaving the dossier unsigned.
- A scan finding alone no longer reads `Met` in `opencomplai gaps`. A scan row is
  `Met` only when a mapped finding falls inside the declared Annex III areas;
  `agent_framework`, `mcp_server` and `pii_dataflow` detections (and findings
  with no mapped area) now read `Unverified` ("detected, no compliance
  verdict"), so they no longer make a control `satisfied`.
- `check --sign` signed artifacts survive `opencomplai push`: `check` now
  stamps `timestamp` and `policy_bundle_version` before signing, so push no
  longer changes the signed payload and drops the signature.
- `check` resolves `commit_ref` once (CI commit variable, then `git rev-parse
  HEAD`, else `unresolved`) instead of recording the literal `HEAD`; the
  artifact, `gap_report` and halt record agree.
- `check --sign` and `halt approve` honour `SIGNING_KEY_PRIVATE`; a key file
  is no longer required. An explicit `approve --key` that does not exist still
  exits 2.
- Docs and badge wording corrected to state only what the code does: the
  README and docs no longer claim audit-ready logs, SSO, additional rule
  engines, real-time webhooks or a closed beta; `--scan-mode`, the air-gap
  image recipe and the CI key requirement are described as they behave. The
  badge SVG now reads "OpenComplAI | scan passed".
- The "AI intent skipped" message (and the "opencomplai-ai is not
  installed" error) printed `pip install 'opencomplai-ai'` because Rich
  read `[deep]` as markup and dropped it. They now show
  `pip install 'opencomplai-ai[deep]'`.
- Compliance-artifact.json, scan-report.json and eval-report.json are now written as UTF-8, so Windows readers no longer fail on them.
- QMS clause files written by `qms generate --scaffold` no longer read as Present for Art. 17(1)(k) and (m) when only their `_fill in_` lines were deleted: the scaffold's own prompt questions are ignored when a clause file is checked for content, in `qms generate`, `recommend`, `gaps` and `check`.
- The GitHub Action's sticky pull-request comment, when the summary is over 60000 bytes, is now cut on a character boundary instead of inside a multi-byte character, so the posted comment stays valid UTF-8 and still ends with the truncation note.
- `verify` now exits 2 on an `--expect` key the kind does not use (artifact, dossier and deployer-pack take none), the oversight, incident and agent log kinds check `--expect head=` and `--expect count=` against the recorded anchor, and an empty log is reported `invalid` instead of `verified`, in `verify` and in `agents verify-log`.
- Docs and help: the FAQ, the `gaps` reference and `gaps --help`, the data-model page and the `ComplianceTarget` docstring (and the published dossier JSON schema that copies it) now describe ISO/IEC 42001 as the native `ISO_IEC_42001` pack, attestation-led (partial, unreviewed), instead of mapped only; and `docs.opencomplai.com/cli/` now has a CLI reference index.
- `gaps`, `scan`, `check`, `accept` and the `agents inventory`, `agents check` and `agents report` commands read the manifest as UTF-8, so a manifest with non-ASCII text no longer fails under a Windows code page. `qms generate --manifest` (and its `--scan-report` and `--eval-report` inputs) and the role check of `approve --role` still read files in the locale encoding.
- `sync/verify-sbom.sh` checks the signing identity of the workflow that actually builds the release images (`supply-chain.yml` in `Opencomplai/opencomplai-enterprise`), accepts `<service>:<version>` and expands it to `ghcr.io/opencomplai/opencomplai-enterprise/<service>`, and takes `OPENCOMPLAI_RELEASE_REPO` for images built elsewhere. Verification works only if the GHCR packages are public.

### Security

- Gateway-api transitive dependencies are refreshed so all five service images pass the release vulnerability scan; the scan is recorded in `infra/docker/TRIVY-LAST-RUN.md`.

---

## [0.8.0] — 2026-09-24

### Added

- A system can be assessed against several frameworks side by side. The
  manifest gains `compliance_targets` (framework keys, e.g. `["EU_AI_ACT",
  "NIST_AI_RMF"]`; it takes precedence over `compliance_target`) and
  `framework_inputs`, declarations for frameworks other than the EU AI
  Act: `excluded` maps a requirement id to the reason it does not apply,
  and `attested` maps one to a provider attestation (`statement`,
  `attested_by`, `attested_at`) where the framework accepts one (neither
  framework in this release does). Both keys are left out of a manifest
  that does not set them, so existing manifests serialise unchanged. The
  EU AI Act is evaluated natively; NIST AI RMF 1.0 is derived from its
  evidence through the crosswalk. Reports for frameworks other than the
  EU AI Act carry a framework-neutral disclaimer, and their rows can have
  the new `attestation` and `crosswalk` sources and the `attested`
  confidence label.
- `opencomplai gaps` and `opencomplai check --with-gaps` assess every target
  framework: `--target` can be repeated, and without it the manifest's
  `compliance_targets` (else `compliance_target`) are used. With exactly one
  `EU_AI_ACT` or `NIST_AI_RMF` target the output is unchanged; for any other
  set `gaps` prints one table per framework and `gaps --output json` adds a
  `frameworks` block (one report per target) under the framework-neutral
  disclaimer. `check --with-gaps` attaches `nist_rmf_report` whenever
  `NIST_AI_RMF` is a target.
- `ScanStatusArtifact.framework_reports`: for any target set other than
  exactly `EU_AI_ACT` or exactly `NIST_AI_RMF`, `check --with-gaps` embeds
  one framework report per target, and `report` renders them from the
  artifact. The key is omitted when unset, so other artifacts keep their
  bytes and signatures; `gap_report` and `nist_rmf_report` are written as
  before.
- Controls, `recommend` and `report` cover natively evaluated frameworks
  other than the EU AI Act (none ships in this release; see the guide to
  adding framework packs). `gaps` and `check --with-gaps` sync their
  requirements to the control register (ids prefixed `<FW>:`; requirements
  excluded in `framework_inputs` become waived controls with the
  justification as the waiver rationale), and the control catalog takes
  their titles and TTLs from the framework's requirements map. `controls
  status --framework` (repeatable) picks the frameworks counted; the default
  is `EU_AI_ACT`, so the status line and exit code are unchanged.
  `recommend` writes `generic_requirement.md` for such rows that have no
  template of their own, and `report --gap-report` renders one section per
  framework other than the EU AI Act from a multi-framework `gaps --output
  json` file. NIST AI RMF, derived from EU AI Act evidence, adds no controls
  or fixes of its own.
- Opt-in CI gating for frameworks other than the EU AI Act:
  `opencomplai.yaml` `gate: {frameworks, fail_on}` or `check --gate FW`
  (repeatable, replaces the file's list) and `--gate-fail-on
  missing|partial`. A Missing (or, with `partial`, Partial) row of a gated
  framework appends its prefixed id to `failed_controls` and turns `PASS`
  into `CONTROL_FAIL` (exit 1); other results are unchanged. Excluded,
  Unverified and Met rows never fail. A bad gate exits 2 before anything is
  written. `controls status` also counts gated frameworks by default, `gaps`
  notes the gate under a gated framework's table, and the GitHub Actions and
  GitLab CI connectors summarise gated ids as `<FW>: N requirement(s)`.
  Without a gate, output is unchanged.
- `POST /v1/manifests/validate` (gateway and risk engine) accepts
  `compliance_targets` and `framework_inputs` and validates the manifest with
  the core `SystemManifest` model; an empty list or an unknown framework id
  is a 422. The gateway OpenAPI spec and REST reference describe
  `compliance_target` as legacy and mark `/v1/risk/classify`,
  `/v1/docs/generate` and `/v1/checker/*` as EU AI Act only.
- The `opencomplai` SDK and `opencomplai_core` export `evaluate_targets`,
  `resolve_targets`, `FRAMEWORKS`, `FrameworkPack`, `FrameworkReport` and
  `GapReport`, for assessing several frameworks from Python.
- Docs: a Frameworks section (what is evaluated, derived or only mapped, how
  to target several frameworks, exclusions, attestations and gating) and a
  guide to adding framework packs.

### Changed

- `opencomplai gaps` without `--target` now follows the manifest: a manifest
  whose `compliance_target` is `NIST_AI_RMF` gets the NIST AI RMF table, where
  it used to get the EU AI Act table.
- `opencomplai validate-manifest` rejects an unknown framework key in
  `compliance_targets` (exit 2), as `gaps` and `check` do, and lists the
  targets in its human output.
- `opencomplai check` (and `gaps`, `controls status`) now reads
  `opencomplai.yaml` for `gate`, from `--repo-root` (`controls status`:
  the current directory). A malformed file (not valid YAML, a section that
  is not a mapping, or a `gate.frameworks` that is not a list) exits 2
  where `check` used to ignore it.
- Package descriptions, the README and the docs site no longer describe
  Opencomplai as EU AI Act only: the EU AI Act is evaluated natively and NIST
  AI RMF 1.0 is derived from the same evidence.
- `opencomplai-cli` now requires `opencomplai-core>=0.8.0`, and the
  `opencomplai` meta-package requires `opencomplai-core` and
  `opencomplai-cli` `>=0.8.0`.
- `scripts/smoke_wheel_install.sh` also runs `check --with-gaps` on an EU AI
  Act plus NIST AI RMF manifest, asserting `framework_reports`,
  `gap_report` and `nist_rmf_report`, and a `check --gate NIST_AI_RMF`
  that must fail.

### Removed

- **Breaking for SDK callers:** `bridge_to_manifest_fields()` no longer
  returns the `intended_purpose` key deprecated in 0.7.1; read the tier
  label from `checker_verdict`.

### Fixed

- `opencomplai scan` exits 2 with an error on a malformed `opencomplai.yaml`
  (not valid YAML, or a file or `scan`/`eval` section that is not a
  mapping) instead of crashing with a traceback and exit 1.
- Rule rationales list matched keywords in a stable (sorted) order; they
  used to change order from run to run.

---

## [0.7.1] — 2026-09-23

### Added

- `scripts/smoke_wheel_install.sh` builds the `opencomplai-core`,
  `opencomplai-cli` and `opencomplai` wheels the way the PyPI release does,
  installs them into a clean venv and runs `--version`, `init`, `check
  --with-gaps` and an offline `docs generate`, so a module or data file the
  wheels fail to ship is caught before a pip user hits it.

### Changed

- `bridge_to_manifest_fields()` returns the checker's tier label as
  `checker_verdict`; its `intended_purpose` key is deprecated and will be
  removed in 0.8.0.
- `opencomplai-cli` now requires `opencomplai-core>=0.7.1`, and the
  `opencomplai` meta-package requires `opencomplai-core` and
  `opencomplai-cli` `>=0.7.1`, so `pip install -U opencomplai` picks up
  these fixes.

### Fixed

- `opencomplai checker --write-manifest` no longer writes the checker's tier
  label (`prohibited_practice`, `high_risk_ai_system`, ...) into
  `intended_purpose`; it asks for the real purpose (or takes
  `--intended-purpose`) and records the verdict in
  `checker_session.verdict`. `init --interactive` no longer pre-fills the
  purpose with the label. `check` honours the verdict: `prohibited_practice`
  fails with `POLICY_BLOCK` (exit 3), `high_risk_ai_system` with at least
  `CONTROL_FAIL` (exit 1), where 0.7.0 could return `PASS`. Manifests written
  by 0.7.0 are recognised by the tier label in `intended_purpose` and gated
  the same way, with a warning to replace it. **CI using such a manifest may
  start failing; that is the fix.**
- `check --sign` signed the artifact before `--scan --fail-on` and
  `--with-gaps` changed it, so `compliance-artifact.json` did not verify
  against `signing.pub`. It is now signed once, after its last change; in
  service mode the ledger entry also records the final signed artifact
  rather than the draft.
- `check --with-gaps` now runs the documentation/code probes against
  `--repo-root` (default: the current directory), like `gaps`, so the
  artifact-backed rows that were always `unverified` can become `partial` or
  `missing`.
- A code-scan discrepancy (a finding mapping to an Annex III area the
  manifest does not declare) marks the article `missing` for every signal
  category, not only biometric, so Art. 6 and Art. 10 rows can newly become
  `missing`.
- `recommend --gap-report` and `report --gap-report` accept `gaps --output
  json` output (the envelope, not only a bare gap report), including UTF-16
  files from a PowerShell redirect and ANSI code-page files from cmd.exe.
- `docs generate` without `OPENCOMPLAI_API_URL` works from a PyPI install; it
  failed with "No module named 'opencomplai_doc_generator'". The Annex IV
  generator moved into `opencomplai-core` as
  `opencomplai_core.dossier_generator`.
- `opencomplai push` of a 0.7.0 artifact is no longer rejected by the hosted
  dashboard with `SCHEMA_VIOLATION` (fixed server-side).
- Transparency obligations cite Art. 50 (they cited Art. 52, their number in
  the Commission proposal); the `ComplianceTarget` description no longer
  says NIST AI RMF is only mapped, and the Annex IV dossier JSON Schema is
  regenerated to match. `exit-codes.md` now describes `TRAP_DETECTED` and
  exit 3 correctly.

---

## [0.7.0] — 2026-09-19

### Added

- `opencomplai fria generate`: drafts an Art. 27 fundamental-rights impact
  assessment from the system manifest, the checker's `r5_fria` answers when
  present, and the control register, in Markdown and JSON.
- `opencomplai qms generate`: renders an Art. 17(1)(a)-(m) quality-management
  document with per-clause evidence status (present/missing/partial), reusing
  the same 13-clause probes `opencomplai recommend`/`gaps` already report.
- Art. 27 (fundamental rights impact assessment) and per-clause Art. 17
  tracking join the control register, gap reporting, and `opencomplai
  recommend` (previously Art. 17 was tracked only at the whole-article level).
- NIST AI RMF 1.0 is now an **evaluated** compliance target:
  `opencomplai gaps --target NIST_AI_RMF` and `opencomplai check` emit a
  verdict per RMF subcategory, deterministically re-projected from existing
  EU AI Act evidence via a new framework crosswalk — no new scanner or
  evaluator was added. Coverage is partial today (the `MANAGE` function has
  no crosswalk rows yet); see `docs/concepts/nist-ai-rmf.md`.
- A machine-readable EU AI Act ↔ ISO/IEC 42001:2023 ↔ NIST AI RMF 1.0
  framework crosswalk; `opencomplai gaps`'s output gains a "Mapped" column
  citing the ISO/IEC 42001 clause per article. `compliance_target` is now a
  proper enum (`EU_AI_ACT` | `NIST_AI_RMF`) instead of a free string.
- A harmonised-standards catalogue for Annex IV Section 7, validated against
  Section 7 entries (warns on an unmatched entry, never a hard fail).
- `docs/src/getting-started/deployment-journey.md`: one canonical
  install → init → check → CI gate → dashboard → pre-commit → self-hosted
  deployment sequence, replacing several partially-overlapping pages.
- Annex IV Section 8 gains `declaration_sha256`, populated when a signed
  declaration of conformity is uploaded as evidence, so the reference can be
  verified against the attached document without embedding it in the dossier.
- A generated, versioned JSON Schema for the Annex IV dossier
  (`data/annex_iv_dossier.schema.json`), with a drift test.
- `opencomplai` SDK ships a PEP 561 `py.typed` marker (also added to
  `opencomplai_core`, the package that actually defines the re-exported
  types) and re-exports `RiskLevel`, `RuleResult`, and `ScanResult` from
  `opencomplai_core.models`, so SDK consumers no longer need to reach into
  the core package for result inspection and enum checks (#80).

### Changed

- **Breaking for CI pipelines that ignore exit codes:** `docs generate` and
  the doc-generator service now refuse an invalid HIGH-risk Annex IV dossier
  by default (exit 2 / HTTP 422) instead of always succeeding — existing CI
  pipelines that relied on always-zero-exit must add `--allow-incomplete`
  (CLI) or `allow_incomplete: true` (service) to keep the old behaviour. The
  invalid dossier is still written/persisted either way, so an auditor can
  see what failed.
- Annex IV `provider_supplied` fields (Sections 4, 6, 7, 9) now require real
  structure — a dated entry, a recognised harmonised standard, or
  non-placeholder attestation text — instead of accepting any non-empty
  string.
- `RULE_SET_VERSION` bumped to `1.5.0` (the Art. 27 gap-mapping addition is a
  rule-set change under Annex IV traceability).
- `docs/src/guides/ci-integration.md` now leads with the OSS-native path
  (install → manifest → `opencomplai check` as a CI step); the hosted
  dashboard's `/connect` step is now an explicitly optional callout. The
  guide's CI YAML is vendored into `docs/ci/` so it's byte-pinned and
  testable without the enterprise checkout.
- README's Quick Start is trimmed to install + init + check + a link to the
  new deployment-journey page; the pre-commit hook's pinned tag now matches
  the actual latest release instead of a stale `v0.4.0`.
- `docs/src/contributing/release-process.md` rewritten to describe the real
  four-package (`core`/`cli`/`ai`/`sdk-python`), Trusted-Publishing-based
  release process — it previously described a single pre-1.0 package never
  published to PyPI.
- README documents `.ocignore`: how scan-time file exclusion differs from
  `.gitignore`, first-scan bootstrap, and the `--no-ocignore-bootstrap` /
  `--ocignore PATH` flags on `opencomplai scan` (#81).

### Fixed

- `docs/src/getting-started/quick-start.md` no longer claims the CLI has no
  `--version` flag (it has had one, plus `version`/`info` subcommands, for
  several releases).
- `docs/src/guides/ci-integration.md`'s manifest filename is now consistent
  (`system-manifest.json` everywhere; it previously also said `manifest.yaml`
  in one place).
- README no longer promises a GitHub/GitLab composite `action.yml` that
  doesn't exist — it points at the copy-paste workflow YAML instead.
- All previously-orphaned documentation pages (the API reference, several
  CLI/concepts/guides pages, and the new deployment-journey page) are now
  linked from the docs navigation; the stale, unused repo-root `mkdocs.yml`
  is removed.
- egress-proxy's Docker HEALTHCHECK now probes its own `/egress-health`
  liveness endpoint instead of the gateway-proxied `/health`, matching
  docker-compose and gateway-api's probe path (closes #73, #82).

### Security

- anyio is floored at 4.14.2, closing CVE-2026-63374, CVE-2026-63349 and
  CVE-2026-64847 that pip-audit flagged against 4.14.1 (dev/services
  dependency only — the published wheels do not depend on it).

Thanks to [@anvitha1633](https://github.com/anvitha1633) for the
[#82](https://github.com/Opencomplai/opencomplai/pull/82) contribution
(issue #73). Thanks to [@DYNOSuprovo](https://github.com/DYNOSuprovo) for
the [#80](https://github.com/Opencomplai/opencomplai/pull/80) contribution
(issue #78). Thanks to
[@HarshRajSinghania](https://github.com/HarshRajSinghania) for the
[#81](https://github.com/Opencomplai/opencomplai/pull/81) contribution
(issue #59).

---

## [0.6.0] — 2026-09-04

### Added

- `docs generate --push` and `push --kind {scan-status,dossier-envelope}`: a
  dossier-envelope producer for the dashboard's ingest pipeline, sharing the
  scan-status pair's commit resolution, redirect-blocking opener, and env
  contract (`OPENCOMPLAI_PUSH_DOSSIER=1` opts in the CI connectors).
  Pushing the same envelope twice replays by content hash.
- CLI documentation now matches what the commands actually do: the README
  covers `push` and `docs generate --push` with a real self-serve quick
  start, `enroll` is hidden until a bootstrap-token UI exists, `withdraw
  --local-only` skips the always-401 remote call explicitly, and the CI
  integration guide is pinned byte-for-byte to `docs/ci/*.yml` by test.
- Shared EU AI Act checker golden vectors — 24 cases covering prohibited
  practices, Annex I/III high-risk, each Art. 6(3) derogation, profiling
  override, out-of-scope, and every entity type — asserted against both the
  OSS engine and the vendored dashboard checker.

### Changed

- ruff is pinned to 0.15.12 for both uv and pre-commit, which had drifted
  to different versions; the pin came with a one-time autofix and format
  pass (#52).
- README badges are now live instead of committed SVGs (#51).

### Security

- cryptography and pillow are floored at 50.0.0 and 12.3.0, closing the
  padding-oracle and image-parsing advisories pip-audit flagged (#53).
- The Python dependency audit also runs weekly, so newly published
  advisories are caught between pushes.
- Dependabot now watches the uv lockfile, npm workspaces, and GitHub
  Actions.
- The transformers advisories are deferred behind the optimum-onnx cap
  that holds it at 4.57.x; tracked in Opencomplai/opencomplai#54.

---

## [0.5.0] — 2026-08-26

### Added

- Per-tenant ledger sequencing and a hash chain that commits to the payload's
  prefix (migrations `0008`, `0009`), closing gaps in cross-tenant isolation
  and chain-tamper detection (community contribution, [#49](https://github.com/Opencomplai/opencomplai/pull/49), issues #46/#47).
- `opencomplai-gha-connector` / `opencomplai-gitlab-connector` console
  scripts are now actually registered, so the CI integration commands the
  docs reference work after `pip install` instead of failing with "command
  not found".
- Vercel gateway adapter type-checking and end-to-end adapter tests
  (mount-prefix rewrite + handler).

### Fixed

- The AI classifier no longer crashes on non-finite (`NaN`/`Infinity`)
  `annex_iii_area` or timeout values, which previously escaped validation
  and silently wiped every AI finding for the scan.
- The SaaS backend's subject-gating now matches the local backend's
  narrower `art6_3_profiling`-clearing behavior instead of clearing it on
  every null `annex_iii_area`.
- The CLI no longer routes the zero-setup codebert-onnx backend through the
  optional ONNX-export path, which prompted for a ~440 MB download (or
  silently disabled `--ai-intent` in CI).
- `NATURAL_PERSON_CUES` no longer subject-gates migration/asylum use cases
  out of Annex III 7(b) due to an untokenizable compound cue
  (`asylum_seeker` → `asylum`, `refugee`).
- Evidence vault: `get_tenant_session`'s restricted role no longer leaks
  onto the pooled connection after COMMIT.
- The Vercel adapter now strips the mount prefix correctly so adapter
  requests reach real routes.
- `packages/cli/src/opencomplai_cli/data/checker-local.html` is committed
  so a fresh clone can actually install: `packages/cli/pyproject.toml`
  force-includes it in the wheel, but it was previously untracked.

Thanks to [@HasanAlHalabi](https://github.com/HasanAlHalabi) for the
[#49](https://github.com/Opencomplai/opencomplai/pull/49) contribution
(issues #45–#48).

---

## [0.4.0] — 2026-08-20

### Added

- Persistent control-instance register: `ControlInstance` model, control
  catalog, and deterministic identity (`control_id = sha256(tenant_id |
  system_id | obligation_id)`, idempotent across runs). Instances derive from
  a `gaps` run and persist to the evidence vault (migration `0007`,
  tenant-scoped RLS). New `opencomplai controls` command group (`list`,
  `assign`, `attach-evidence`, `status`) gives a CI-consumable summary of
  what's satisfied, missing, stale, or waived.
- Evidence provenance and freshness metadata on evidence objects; read-time
  freshness detection and change-triggered reassessment
  (`opencomplai_risk_engine.control_reassessment`) — no new scheduler, no
  cron service.
- Annex IV provider-attestation fields on `SystemManifest`. `docs generate`
  now loads the most recent scan/eval artifacts from disk and wires them into
  dossier generation instead of leaving those sections dead, and stops
  fabricating Section 3 content the provider never supplied — absence stays
  an explicit placeholder, never a guess.
- First-class Art. 17 (QMS) gap probe and a content-aware Art. 9 (risk
  register) probe.
- HITL halt/resume state machine wired into `check` and `docs generate`: new
  top-level `approve`/`resume` commands and exit code `4`
  (`HALTED_PENDING_REVIEW`).
- `compliance-artifact.json` gains an optional top-level `controls` block
  (summary counts + per-control rows) — additive, existing consumers are
  unaffected.
- Annex IV coverage ledger and controls-lifecycle docs
  (`docs/src/concepts/annex-iv-coverage.md`, `docs/src/concepts/controls.md`).
- `CONTRIBUTORS.md`, and a `Maintainers` section in `README.md` and
  `CONTRIBUTING.md`.

### Fixed

- The CLI no longer aborts with `UnicodeEncodeError` on a Windows console
  left on a legacy code page (cp437/cp1252, the default OEM code page);
  output degrades to ASCII instead of crashing mid-render (community
  contribution, `packages/cli/src/opencomplai_cli/_encoding.py`).
- Installation and quick-start docs no longer hardcode a stale PyPI version
  or claim the CLI has no `--version` flag; `opencomplai scan --quick`
  examples no longer show a trailing positional path argument the CLI
  doesn't accept (community contributions).

### Changed

- README: corrected the SDK package name (`opencomplai`, not
  `opencomplai-sdk`), softened the "Closed Beta Pilot" framing now that the
  quick-scan and EU AI Act Checker paths are free with zero setup, and
  swapped the broken CI (Node) badge — it linked to a workflow this repo
  doesn't run — for a PyPI version badge.

---

## [0.3.0] — 2026-08-13

### Added

- Fail-closed scanner defaults: refuse symlinks, numeric file/byte caps, report
  text sanitize helpers, and `scan_errors` gating when `--fail-on` is set.
- Versioned CLI JSON `ScanOutputEnvelope` for scan/gaps/report (not a signed
  `ScanStatusArtifact`).
- Artifact probes for Arts. 9, 13, 14, 16, 24, 43 plus honesty/confidence labels
  on gap rows; MCP/agent detector (`DET_AGENTS_MCP_V1`).
- Four compile-checked Python remediation templates (transparency, logging,
  oversight, disclosure helpers) via `opencomplai recommend`.
- Working Inspect-AI eval bridge MVP: curated `strong_reject` / `bbq` /
  `bigbench_calibration` pin, `--log-dir`, never gates `check`.
- Local `opencomplai serve` (optional `[serve]` extra) — loopback dashboard.
- Meta-package extras re-export: `reports`, `inspect-bridge`, `serve`.
- Docs: serve, Inspect-AI eval bridge, hostile-scan defaults, SOC2/ISO control mapping,
  ADR local-serve-vs-saas.

### Changed

- Interactive HTML reports embed the JSON envelope and support status/text filters.
- **Breaking:** Inspect-AI eval bridge hard-cut rename — `--suite inspect-ai`,
  pip extra `inspect-bridge`, module `opencomplai_core.bridges.inspect_eval`,
  evaluator IDs `EVAL_INSPECT_*` (evidence hashes change). Previous suite/extra
  identifiers removed with no aliases.
- **Breaking (signatures):** every Ed25519 signature is now domain-separated —
  the signed bytes are `opencomplai.sig.v1\0<purpose>\0<payload>`. One keypair
  signs scan-status artifacts, Annex IV dossier bundles and compliance badges,
  and nothing in the signed bytes said which was which: a signature from
  `opencomplai check --sign` verified unmodified as a compliance-badge
  signature for the same object. `sign_bundle_bytes`/`verify_bundle_bytes` now
  take a required `domain`. **Signatures produced before this change do not
  verify, deliberately and with no compatibility flag** — nothing in the system
  re-verifies a stored signature, so an accept-both window would only have kept
  the confusion alive. Re-sign anything you need to verify again.
- **Breaking (badges):** issuing a badge now requires a signature whenever
  `OSS_BADGE_PUBLIC_KEY_PATH` is set. Previously an unsigned request skipped
  verification entirely even with the key configured. With no key configured,
  unsigned issuance is unchanged — that is OSS unsigned mode.

### Removed

- `EvidenceObject.encryption_profile` and the `evidence_objects`
  `encryption_profile` column (evidence-vault migration `0006`). It advertised
  `"AES-256-GCM"`, including in the generated OpenAPI, while no CAS backend has
  ever encrypted anything; nothing wrote it and nothing read it. Evidence
  objects are stored as plaintext — integrity comes from content-hash
  re-verification on read, confidentiality from volume- or bucket-level
  encryption at the deployment layer.

---

## [0.1.2] — 2026-07-11 — First PyPI release

### Added

- `opencomplai`, `opencomplai-cli`, `opencomplai-core`, and `opencomplai-ai` are now
  published to PyPI. `pip install opencomplai` resolves the full stack; no source
  checkout required. Packages are built and published in dependency order from
  the `opencomplai-enterprise` release workflow (PyPI's Trusted Publisher is
  registered against that repo); this repository's own CI (`ci-python.yml`)
  covers lint/test only.

### Contract

- The stable API contract introduced in `0.1.0` (exit codes `0`–`4`, the
  `compliance-artifact.json` / `ScanStatusArtifact` schema) is unchanged by the PyPI
  release — publishing changes distribution only, not behavior.

---

## [0.1.0] — 2026-06-28 — Initial public release

### Added

- Risk classification engine for the EU AI Act with a deterministic, rule-based core:
  `UnacceptableRiskRule`, `AnnexIIIClassifierRule`, `ProfilingDetectionRule`, and
  `SubstantialModificationRule`.
- `opencomplai` CLI: `init`, `check`, `checker`, `verify-output`, `docs generate`,
  `sync metadata`, `risk classify`, `validate-manifest`, and `dashboard` commands.
- Interactive EU AI Act checker — a browser-based wizard for scope, high-risk
  classification, GPAI, and obligations, available on the docs site and offline via
  `opencomplai checker --local`.
- Gateway API routes: `/v1/sync/metadata`, `/v1/docs/generate`, `/v1/verify/claims`,
  `/v1/evidence/events`, `/v1/risk/classify`, and `/v1/manifests/validate`.
- Evidence vault: append-only, Merkle-linked ledger with a `LedgerEvent` chain and a
  `/v1/evidence/verify-chain` endpoint.
- Docker Compose stack: gateway-api, risk-engine, evidence-vault, doc-generator,
  egress-proxy, Prometheus, Grafana, PostgreSQL, and Redis.
- Egress proxy: `EGRESS_ALLOWED_DESTINATIONS` allowlist enforcement; fail-closed by
  default (air-gap ready).
- Release signing: Ed25519 keypair generation in `~/.opencomplai/`; `--sign` flag for
  `opencomplai check`.
- Python SDK: `ScanStatusArtifact`, `SystemManifest`, `RiskResult`, `AssessmentInput`,
  and `ModelMetadata` exported from `opencomplai`.
- Developer documentation site (`docs.opencomplai.com`) covering the CLI, SDK,
  deployment, concepts, architecture, contributing, and troubleshooting.
- Supply-chain tooling: SBOM generation (`scripts/verify-sbom.sh`).

### Contract

- `opencomplai check` writes `compliance-artifact.json` (a `ScanStatusArtifact`), which is
  the canonical CI gate output.
- Exit codes are contractual: `0` = PASS, `1` = CONTROL_FAIL, `2` = VALIDATION_FAIL,
  `3` = POLICY_BLOCK, `4` = TRAP_DETECTED.

---

`opencomplai`, `opencomplai-cli`, `opencomplai-core`, and `opencomplai-ai` are published
on PyPI:

```bash
pip install opencomplai
```

Installing from a source checkout remains supported for contributors:

```bash
git clone https://github.com/Opencomplai/opencomplai
cd opencomplai
pip install -e packages/core -e packages/cli -e packages/sdk-python
```

See [Contributing — Release Process](docs/src/contributing/release-process.md) for the
release/publish workflow.

[0.19.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.19.0
[0.20.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.20.0
[0.21.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.21.0
[0.22.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.22.0
[0.18.1]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.18.1
[0.18.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.18.0
[0.17.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.17.0
[0.16.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.16.0
[0.15.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.15.0
[0.14.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.14.0
[0.13.2]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.13.2
[0.13.1]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.13.1
[0.13.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.13.0
[0.12.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.12.0
[0.11.1]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.11.1
[0.11.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.11.0
[0.10.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.10.0
[0.9.2]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.9.2
[0.9.1]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.9.1
[0.9.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.9.0
[0.8.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.8.0
[0.7.1]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.7.1
[0.7.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.7.0
[0.6.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.6.0
[0.5.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.5.0
[0.4.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.4.0
[0.3.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.3.0
[0.1.2]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.1.2
[0.1.0]: https://github.com/Opencomplai/opencomplai/releases/tag/v0.1.0
