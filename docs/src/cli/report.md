# `opencomplai report`

Render a single shareable HTML or PDF document combining the manifest, rule results, a
gap report, and eval/scan summaries — a human-readable snapshot to hand to a
stakeholder who doesn't want to read raw JSON. When the run assessed several
[frameworks](../frameworks/index.md), the report adds one section per framework other
than the EU AI Act.

!!! tip "Read-only, no network, no second CI gate"
    `report` only reads already-local files (`--manifest`, `--artifact`,
    `--gap-report`) and makes no network calls. It is **not** a replacement for the
    Annex IV dossier (`opencomplai docs generate`) and does **not** carry its own exit
    code contract — the CI gate stays exclusively with `opencomplai check`.

## Usage

=== "macOS / Linux"
    ```bash
    opencomplai report --manifest system-manifest.json --output report.html
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai report --manifest system-manifest.json --output report.html
    ```

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--manifest` / `-m` | `system-manifest.json` | System manifest path |
| `--artifact` | `compliance-artifact.json` | Path to a `ScanStatusArtifact` (from `opencomplai check`) — optional; supplies rule results and, if present, embedded `gap_report`/`eval_summary`/`scan_summary`/`framework_reports` |
| `--gap-report` | *(none)* | Path to the output of `opencomplai gaps --output json` (or a bare `GapReport` JSON); UTF-8, UTF-16 or the system code page, so a `>` redirect from any Windows shell works — overrides any `gap_report` embedded in `--artifact`. A multi-framework file (with a `frameworks` block) adds one section per framework other than the EU AI Act, as does an artifact carrying `framework_reports`. Each of `gap_report` and `framework_reports` falls back to the artifact separately, so a file holding only a `gap_report` renders next to the artifact's framework sections, which may come from a different run |
| `--output` / `-o` | `report.html` | Output path — format is inferred from the file extension: `.pdf`, `.csv`, anything else is HTML |
| `--sort` | `article` | `article` or `priority`, the order of [`gaps --sort`](gaps.md), applied to the gap table, the framework tables and the PDF rows |

## HTML, PDF and CSV

The output format is inferred purely from `--output`'s file extension — there is no
separate `--format` flag:

=== "macOS / Linux"
    ```bash
    # HTML (self-contained, styled)
    opencomplai report --manifest system-manifest.json --output report.html

    # PDF (requires the optional 'reports' extra — fpdf2 >= 2.7)
    opencomplai report --manifest system-manifest.json --output report.pdf
    ```

=== "Windows (PowerShell)"
    ```powershell
    # HTML (self-contained, styled)
    opencomplai report --manifest system-manifest.json --output report.html

    # PDF (requires the optional 'reports' extra — fpdf2 >= 2.7)
    opencomplai report --manifest system-manifest.json --output report.pdf
    ```

The PDF path reuses the same `fpdf2`-based renderer already used elsewhere in the
product for PDF export — there is no second PDF toolchain to install or maintain.
That PDF is a plain list of rows. For a laid-out document to give an auditor, open
the HTML in a browser and use **Print to PDF**: the page is set to landscape A4,
table headers repeat on every page, and the filter box is hidden.

=== "macOS / Linux"
    ```bash
    # CSV: one row per requirement, for a spreadsheet
    opencomplai report --manifest system-manifest.json --output rows.csv
    ```

=== "Windows (PowerShell)"
    ```powershell
    # CSV: one row per requirement, for a spreadsheet
    opencomplai report --manifest system-manifest.json --output rows.csv
    ```

The CSV has the columns `framework`, `requirement`, `title`, `status`
(`met`, `partial`, `unverified`, `missing`, plus `not_applicable` and `excluded` rows
with their reason in `rationale`), `evidence_class`, `source`, `evidence_ref`,
`rationale`, `sources` and `data_version`. Rows follow `--sort`. It is UTF-8 with a
byte order mark so Excel reads it, uses CRLF row ends, holds no timestamp (the same
inputs give the same bytes), and a cell that would start with `=`, `+`, `-` or `@`
gets a leading `'` so a spreadsheet shows it as text.

## What an auditor gets

From 0.18.0 the HTML report has the notice, the Provenance table and the Waivers and attestations section described here, and prints cleanly to PDF from a browser; `--output rows.csv` is also new in 0.18.0.

The HTML report starts with a notice that it is not an audit, certification or legal
assessment, then a **Provenance** table: system, commit, scan date, the report engine
version, the CLI and rule set versions that produced the scan, the SHA-256 of the
manifest file (CRLF counted as LF, as `check` does) next to the digest `check` stamped
at scan time, whether the artifact is signed, the attestation bundle if one was used,
and each framework's data version. A field the inputs do not carry reads *not
recorded*. A different digest for the file and at scan time means the manifest was
edited after the scan.

Each framework table lists every requirement with its status, evidence class, source
and the evidence behind the status. The **Waivers and attestations** section at the
end lists the manifest's exclusions with their reasons (the manifest records no
author or date for an exclusion; use its version history) and each attestation with
who made it, when, until when and its evidence pointers. Attestations are statements
by the people named; they are recorded, not verified. All values are HTML-escaped.

## Getting the richest report

`report` fills in whatever sections it has data for and prints an explanatory
placeholder for anything missing (e.g. *"No gap report supplied — run `opencomplai
gaps` first."*). For the fullest document, generate the gap report and the
compliance artifact first:

=== "macOS / Linux"
    ```bash
    opencomplai check --with-gaps --scan
    opencomplai report --manifest system-manifest.json --artifact compliance-artifact.json --output report.html
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --with-gaps --scan
    opencomplai report --manifest system-manifest.json --artifact compliance-artifact.json --output report.html
    ```

`check --with-gaps` attaches a `gap_report` directly to `compliance-artifact.json`
(additive, informational only — it does not change `check`'s exit code), so a single
artifact file is enough input for `report` to render every section: rule results, gap
report, eval summary, and scan summary.

If the artifact came from a bare `check` (without `--with-gaps` and `--scan`), the gap and scan
sections show the placeholders in the table below. Re-run `check` with both flags, or pass
`--gap-report` from `opencomplai gaps --output json`.

## Exit codes

`report` never reflects the compliance verdict. It exits `0` after writing the file and `2` when the
manifest is missing or invalid, or when `--gap-report` names a file that does not exist. An `--artifact`
file that exists but is not a valid artifact stops with a validation error and exit `1`.

## Report sections

| Section | Populated from | If missing |
|---|---|---|
| Rule results | `risk_result` (always computed from `--manifest`) | n/a — always present |
| Gap report table | `--gap-report`, or `--artifact`'s embedded `gap_report` | *"No gap report supplied — run `opencomplai gaps` first."* |
| Eval summary | `--artifact`'s embedded `eval_summary` | *"No eval summary supplied — run with `--sample-set`."* |
| Scan summary | `--artifact`'s embedded `scan_summary` | *"No scan summary supplied — run with `--scan`."* |

See [gaps](gaps.md) and [recommend](recommend.md) for the commands that produce the gap
report this feeds from.
