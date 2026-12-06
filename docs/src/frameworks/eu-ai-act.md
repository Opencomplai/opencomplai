# EU AI Act

## What it is

Regulation (EU) 2024/1689 sets rules for AI systems placed on the EU market or put into
service there: practices that are prohibited, obligations for high-risk systems,
transparency duties, and duties for providers of general-purpose AI models. Opencomplai
carries it as the native target `EU_AI_ACT`, and it is the reference pack: the other
framework packs are built on the same outline as this page.

The pack has 24 rows, one per article the gap report speaks to. Its status is
`evaluated`: the rows are decided from evidence the tool reads, not only from what you
declare. No tool writes that status. The page describes evidence found. It does not
say that a system meets the law.

## Does it apply to you

Whether, and in which role, the Act reaches your system is decided by the applicability
checker, not by this page. Run it first: see the
[EU AI Act checker](../getting-started/eu-ai-act-checker.md). Its answers decide which
obligations are in play, and some rows below only apply for a given role or risk tier.
A row that does not apply to you is reported as not applicable, not as missing.

## How rows are decided

Each row names one or more sources: a rule result, an evaluator, a scan signal, a
manifest declaration, an artifact in the repository, or an attestation. A row takes the
worst status of the sources that apply, and reads `Met`, `Partial`, `Missing` or
`Unverified`. The reasoning behind the sources is in
[EU AI Act principles](../concepts/eu-ai-act-principles.md).

22 of the 24 rows have a source other than an attestation. An attestation can still sit
beside those sources, but it is not the only thing deciding the row. Percentages derived
from rows are a draft estimate.

## Requirements

The table lists the 24 rows with the kinds of source that decide each one. `pack_doc.py` cannot write it for this pack, so it is kept by hand from the pack's article map.

<!-- rows:start -->
| Article | Title | Source kinds |
| --- | --- | --- |
| Art. 4 | AI literacy | attestation |
| Art. 5 | Prohibited AI practices | obligation, rule |
| Art. 6 | Classification of high-risk systems | rule, scan |
| Art. 9 | Risk management system | artifact, obligation |
| Art. 10 | Data and data governance | evaluator, scan |
| Art. 11 | Technical documentation | artifact |
| Art. 12 | Record-keeping | artifact, manifest |
| Art. 13 | Transparency and information to deployers | artifact, manifest |
| Art. 14 | Human oversight | artifact, manifest, scan |
| Art. 15 | Accuracy, robustness and cybersecurity | evaluator, manifest, scan |
| Art. 16 | Obligations of providers of high-risk systems | artifact |
| Art. 17 | Quality management system | artifact |
| Art. 20 | Corrective actions and duty of information | attestation |
| Art. 24 | Obligations of distributors | artifact |
| Art. 25 | Responsibilities along the AI value chain | rule |
| Art. 26 | Obligations of deployers of high-risk systems | artifact, manifest |
| Art. 27 | Fundamental rights impact assessment | artifact, obligation |
| Art. 43 | Conformity assessment | artifact |
| Art. 49 | Registration | artifact, record |
| Art. 50 | Transparency obligations for certain systems | artifact, obligation |
| Art. 53 | Obligations of providers of general-purpose AI models | artifact, obligation |
| Art. 55 | Obligations for general-purpose models with systemic risk | artifact, obligation |
| Art. 72 | Post-market monitoring | artifact |
| Art. 73 | Reporting of serious incidents | artifact |
<!-- rows:end -->

## Scaffolds

Several rows ask for a document that you write and keep. The generator commands draft a
starting point from your manifest:

| Command | Drafts |
| --- | --- |
| `opencomplai docs generate` | The Annex IV technical documentation dossier (Art. 11) |
| `opencomplai qms generate` | The Art. 17 quality management system document |
| `opencomplai instructions generate` | Instructions for use (Art. 13) |
| `opencomplai fria generate` | A fundamental rights impact assessment (Art. 27) |

`opencomplai deployer-pack build` seals an instructions-for-use document so a deployer
can import it. A draft is a scaffold for a person to complete and review, not a finished
document. The [Annex IV coverage ledger](../concepts/annex-iv-coverage.md) states which
parts of the dossier are measured, which are declared by you and which stay placeholders.

## Timeline

Different parts of the Act apply from different points in time, and some of those points
have moved by amendment. The tool keeps them in one data file of dated entries, each with
the articles it covers and a confidence note. The file is for display only: the tool reads
it to show when each entry applies, and whether that date has passed, next to the results,
and to order the [backlog](../concepts/backlog.md) by deadline. It does not decide which
rows apply or what status a row gets. This page gives no dates:
take them from the tool's output and check them against the text of the Regulation as
published in the Official Journal.

The entries for Annex III and Annex I high-risk systems list Art. 43 (conformity
assessment). Art. 43 sits in Chapter III, Section 5, and Art. 113, third paragraph,
point (c), as amended by Regulation (EU) 2026/1744 names Sections 1, 2 and 3 only.
When Art. 43 applies to those systems is pending legal review.

## Run it

`EU_AI_ACT` is an `evaluated` pack and the default target, so no `--target` is needed. It is
also always computed, even when you target another framework, because other packs re-use its
evidence. The manifest needs only the system's identity and purpose:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "high_risk_presumption": false,
  "commit_ref": "HEAD"
}
```

```sh
opencomplai gaps --manifest system-manifest.json
```

`gaps` prints one row per article with its status, source, evidence and rationale, and exits `0`:
it reports and never fails the build. For the example above, Art. 6 reads `Missing` with the
rationale that the use case matches an Annex III category (`essential_services`). That is a
classification, not a missing file: the system is treated as high-risk, so the high-risk rows
below it apply. Add `--scan` to `check`, or pass a scan with `--scan-report`, for the rows that
read the code. Pass `--sample-set` for the rows that read an evaluation (Art. 10 and Art. 15 read
`Unverified` without it).

## What moves a row to Met

A row takes the worst status of its sources, so every source of the row has to be satisfied:

| Source | What satisfies it |
| --- | --- |
| rule | The manifest's intended purpose and answers pass the rule. |
| artifact | A file with real content is found at a conventional path. This is a heuristic: a filled risk register moves Art. 9 from `Missing` to `Partial`, because the tool cannot tell that the document is true. |
| evaluator | An evaluation sample set is supplied and the evaluator passes. |
| scan | The code scan finds the construct the row looks for. |
| manifest | The manifest declares what the row asks for. |
| obligation, record | A recorded checker session, or the signed Art. 6(3) exemption record. |
| attestation | You record a statement (Art. 4 and Art. 20 only). |

Worked example, Art. 4 (AI literacy). Record the attestation in the manifest:

```json
{
  "system_id": "loan-decision-model",
  "intended_purpose": "automated credit scoring for retail lending",
  "commit_ref": "HEAD",
  "framework_inputs": {
    "EU_AI_ACT": {
      "attested": {
        "Art. 4": {
          "statement": "All staff completed AI literacy training in Q4 2026.",
          "attested_by": "Head of Compliance",
          "attested_at": "2026-12-01"
        }
      }
    }
  }
}
```

Run `gaps` again: Art. 4 reads `Met` with source `attestation`. Without the attestation it reads
`Unverified`. The statement is recorded as you wrote it; nothing checks it. For the rows that read
documents, [`opencomplai recommend`](../cli/recommend.md) writes a template for each `Missing` or
`Partial` row.

## Gate in CI

`opencomplai check` can fail a build. Run it with the scan and the per-article report so the
failure comes with detail:

```sh
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan-mode` only sets the exit-code policy; it never scans. Then `opencomplai gaps` shows
each article and `opencomplai recommend` writes next steps. For this framework alone the gate
has risk tiers and two dedicated exit codes:

| Exit code | Meaning |
| --- | --- |
| `1` | A control fails, for example a high-risk classification |
| `3` | Policy block: a prohibited practice (Art. 5) was found |
| `4` | Modification trap: a declared change context trips the Art. 25 substantial-modification rule |

Every other framework pack fails a gate with exit code `1` and has no risk tiers.

## What stays attested and why

Two rows have no source other than an attestation:

- **Art. 4** (AI literacy): the measures concern your staff and the people who work with
  the system, and nothing in a repository shows them.
- **Art. 20** (corrective actions and the duty of information): whether you took
  corrective action when a system did not conform is a fact about your organisation, not
  about code.

An attestation names who vouches for the statement and when, and it expires. It reads
`Met`, labelled `attested`, only while it is current.

## Review status

The rows, source choices and applicability notes are draft content. Several carry low
confidence and are marked for review by a lawyer. Treat the table as a map of evidence to
look for, not as legal advice.

## Disclaimer

Opencomplai reports evidence it found against a list of requirements. It does not
assess a system for you, and nothing on this page or in its output is a legal opinion or
a statement that a system satisfies the Regulation. Take legal advice for your own case.
