# checker

Run the EU AI Act applicability checker (checker version `checker-2026-10-26`).

## Synopsis

=== "macOS / Linux"
    ```bash
    opencomplai checker [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai checker [OPTIONS]
    ```

## Options

| Option | Description |
|---|---|
| `--answers` | JSON file with checker answers (non-interactive / CI replay) |
| `--entity-type` | Operator role (`provider`, `deployer`, `distributor`, `importer`, `product_manufacturer`, `authorised_rep`); repeat the flag for each role. The entity question is skipped. An unknown value exits 2 |
| `-o` / `--output` | `human` (default) or `json` |
| `--export-json` | Write full result JSON to path |
| `--export-md` | Write Markdown report |
| `--export-pdf` | Write PDF report (requires `opencomplai-core[reports]`) |
| `--export-all` | Base path for `.json`, `.md`, and `.pdf` exports |
| `--write-manifest` | Write a manifest pre-filled from checker results |
| `--intended-purpose` | With `--write-manifest`: what the system does, written to `intended_purpose`. Prompted when omitted and the manifest does not exist yet; an existing manifest keeps its own value |
| `--web` | Open the interactive checker in your browser (hosted docs page) |
| `--local` | With `--web`: serve the bundled checker from a temporary HTTP server on `127.0.0.1` and open it instead of the hosted page; no internet required. Ignored without `--web`. Exits `1` when the bundled page is missing |

## Examples

=== "macOS / Linux"
    ```bash
    # Interactive wizard
    opencomplai checker

    # Open the browser-based checker on the docs site
    opencomplai checker --web

    # Serve the checker locally (fully offline)
    opencomplai checker --web --local

    # Replay golden answers
    opencomplai checker --answers answers.json -o json

    # Export all formats
    opencomplai checker --answers answers.json --export-all ./reports/eu-ai-act-result

    # Pre-fill a manifest from checker results
    opencomplai checker --answers answers.json --write-manifest system-manifest.json --intended-purpose "Screens job applicants"
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Interactive wizard
    opencomplai checker

    # Open the browser-based checker on the docs site
    opencomplai checker --web

    # Serve the checker locally (fully offline)
    opencomplai checker --web --local

    # Replay golden answers
    opencomplai checker --answers answers.json -o json

    # Export all formats
    opencomplai checker --answers answers.json --export-all ./reports/eu-ai-act-result

    # Pre-fill a manifest from checker results
    opencomplai checker --answers answers.json --write-manifest system-manifest.json --intended-purpose "Screens job applicants"
    ```

## Answer keys

`--answers` takes a JSON object of answers, either as `{"answers": {...}}` or as the
bare object. Every key is optional: a key you leave out takes the default in the
last column. Save the file as plain UTF-8 without a byte order mark. An unknown key is
ignored without a warning, so a typo changes nothing; check the spelling against this table.

| Key | Value | Asked when | What it decides | Default if absent |
|---|---|---|---|---|
| `gate_is_ai_system` | `true` / `false` | Always | Is the system an AI system under Art. 3(1)? `false` ends the run: out of scope. | `true` |
| `e1_entity_type` | `provider`, `deployer`, `distributor`, `importer`, `product_manufacturer`, `authorised_rep` | Always, unless `--entity-type` is given | Your role. `authorised_rep` ends the run with the authorised representative's obligation. Any other value exits `2` with a one-line error, as an unknown `--entity-type` does (0.17.0 to 0.18.1 stopped with a Python traceback, exit `1`). With `--entity-type`, the file's value is not used. | `provider` |
| `e2_modifications` | `true` / `false` | Every role except `product_manufacturer` | Do you or a downstream operator substantially modify the system (Art. 25)? A provider gets the handover notice; any other role becomes the provider. | `false` |
| `e3_product_integration` | `integrated` / `none` | `product_manufacturer` only | Does your product place an AI system on the market under your name? `none` ends the run: out of scope. | `none` |
| `hr1_annex_i` | `true` / `false` | Always | The system is an AI safety component of a product under Annex I harmonisation law. | `false` |
| `hr8_conformity_assessment` | `true` / `false` | When `hr1_annex_i` is `true` | That Annex I product needs a third-party (notified body) conformity assessment. Art. 6(1) makes a system high-risk only when `hr1_annex_i` **and** this are both `true`. | `false` |
| `hr2_annex_iii` | `true` / `false` | Always | Does the system fall within **any** Annex III high-risk use case? See [below](#hr2_annex_iii-is-not-about-employment). | `false` |
| `hr7_profiling` | `true` / `false` | When `hr2_annex_iii` is `true` | Does the system profile natural persons (automated processing of personal data to evaluate, analyse or predict behaviour, preferences, location or performance)? With `hr2_annex_iii` also `true` the system is always high-risk and the four derogation answers below are ignored. | `false` |
| `hr3_art_6_3` | `true` / `false` | Annex III, no profiling, no Annex I trigger | Art. 6(3)(b): the system only improves the result of a human activity already completed. | `false` |
| `hr4_narrow_task` | `true` / `false` | Same | Art. 6(3)(a): the system only does a narrow procedural task. | `false` |
| `hr5_no_significant_risk` | `true` / `false` | Same | Art. 6(3)(c): the system only detects patterns or deviations from earlier decisions, without replacing or influencing the human assessment. | `false` |
| `hr6_accessory` | `true` / `false` | Same | Art. 6(3)(d): the system only does a preparatory task for an Annex III assessment. | `false` |
| `s1_in_scope` | `true` / `false` | Always | Are you placing, deploying or using the output in the EU? `false` ends the run: out of scope. | `true` |
| `s1_scope_region` | `eu` / `third_country` | When `s1_in_scope` is `true` | Where you are established. Only used for the deployer high-risk exception notice. | `eu` |
| `s1_gpai` | `true` / `false` | When `s1_in_scope` is `true` | Are you placing a general-purpose AI model on the EU market? Adds the GPAI provider obligations. | `false` |
| `s1_gpai_systemic_risk` | `true` / `false` | When `s1_gpai` is `true` | Does the model have systemic risk (high-impact capabilities)? Adds the systemic-risk obligations. | `false` |
| `r2_excluded` | `true` / `false` | When in scope | Excluded from the Act (military, research only, open source not yet placed, personal use). `true` ends the run: out of scope. | `false` |
| `r3_prohibited` | `true` / `false` | When not excluded | An Art. 5 prohibited practice. `true` gives the `prohibited_practice` verdict. | `false` |
| `r4_transparency` | `true` / `false` | When not prohibited | Does the system carry Art. 50 transparency duties (chatbot, deepfake, synthetic content)? | `false` |
| `r4_transparency_items` | list of `interaction`, `synthetic_content`, `emotion_biometric`, `deepfake`, `public_interest_text` | When `r4_transparency` is `true` | Which Art. 50 duties. A list is more exact than `r4_transparency`: interaction and synthetic content fall on a provider, the other three on a deployer. | `r4_transparency` alone is read |
| `r5_fria` | `true` / `false` | `deployer` only | Are you a public body, a private entity providing public services, or a deployer of an Annex III 5(b) or 5(c) system (credit scoring, life and health insurance pricing)? Adds the Art. 27 FRIA obligation when the system is also high-risk through Annex III. | `false` |

The interactive wizard asks the same questions in this order and skips the ones the
"Asked when" column rules out. Booleans can also be the strings `true`, `yes` or `1`.

### `hr2_annex_iii` is not about employment

The key name comes from the Act: Annex III is the list of high-risk use cases, and
`hr2` is the second step of the checker's flowchart ("is it high-risk through Annex III?").
It is one yes or no for all eight Annex III areas: biometrics, critical infrastructure,
education, **employment**, **essential services** (which includes credit scoring and
insurance pricing, area 5), law enforcement, migration and border control, and justice
and democratic processes. The hiring examples in these docs use it because employment
is the best-known area; a credit-scoring system answers `true` for the same reason.
The checker does not ask which area, so it does not record one: the area comes from
your `intended_purpose` and from [`scan --ai-intent`](scan.md#leads-from-the-default-scan).

The answers a credit-scoring provider replays are in the
[credit scoring walkthrough](../getting-started/credit-scoring-example.md#say-who-you-are).

## Notes in the result

Two notes were corrected in 0.18.0:

- **Art. 25(2), cooperation with a new provider.** The note says the duty falls on the original provider, who
  must cooperate with the operator that substantially modifies a high-risk system. It appears only when the
  system is high-risk.
- **General-purpose AI model (`s1_gpai`).** The note says the risk tier covers the AI system only, and that the
  model has its own Chapter V obligations: Art. 53, and Art. 55 if it has systemic risk. With several
  `--entity-type` roles, the Art. 53 and 55 model duties are listed under the provider only.

The checker catalogue no longer contains en or em dashes in its titles and text (for example "Art. 16-21").
The checker version string is unchanged.

## Several roles

A system can have more than one Article 3 role (a provider that also deploys
it). Repeat `--entity-type`: the checker runs once per role and the results are
merged (obligations are the union, listed once each). Each role also gets one
line of rationale, written from the checker's own result, in the Markdown and
JSON exports and in `checker_session.rationale`.

```bash
# First run creates the manifest (operator_roles and obligation_ids are recorded)
opencomplai checker --answers answers.json --entity-type provider --entity-type deployer   --write-manifest system-manifest.json --intended-purpose "Screens job applicants"

# Later run on the same file appends another role; nothing else is overwritten
opencomplai checker --answers answers.json --entity-type importer --write-manifest system-manifest.json
```

When the manifest already exists, `--write-manifest` appends: `system_id`,
`intended_purpose` (unless `--intended-purpose` is given), other fields and key
order stay as they were, `operator_roles` and `checker_session.obligation_ids`
grow, and `checker_session.verdict` keeps the more severe of the old and new
tier. When the run records several roles and the existing `operator_role` is not
one of them, `operator_role` becomes the first of `provider`,
`product_manufacturer` and `deployer` among them (else the first role listed). A
manifest that is not valid JSON, or not an object, exits 2 and is left
untouched. Without `--entity-type`, no `operator_roles` is written.

`checker_session.derogation_grounds` lists the Art. 6(3) answers the run relied
on to find an Annex III system not high-risk. It is omitted otherwise, and an
append replaces it with the latest run's value.

## Manifest fields

`--write-manifest` records the checker's tier label (`prohibited_practice`,
`high_risk_ai_system`, `limited_risk_transparency`, `general_purpose_ai_model`,
`in_scope_ai_system` or `out_of_scope`) as `checker_session.verdict`, and
writes your `--intended-purpose` text to `intended_purpose`, which the EU rules
classify. `opencomplai check` fails a `prohibited_practice` or
`high_risk_ai_system` verdict even when the purpose text matches no rule; see
[check](check.md).

## Regulatory timeline

From 0.16.0, the regulatory timeline table that `checker` prints shows
only the high-risk date that matches the answers given: the Annex III date for
an Annex III system, the Annex I date for an Annex I product, or both when the
answers point to both. When the answers do not say, both dates are listed.

## Init integration

=== "macOS / Linux"
    ```bash
    opencomplai init --interactive          # runs the checker wizard first
    opencomplai init --interactive --skip-checker
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai init --interactive          # runs the checker wizard first
    opencomplai init --interactive --skip-checker
    ```

## Browser-based checker

`--web` opens the [interactive checker page](../getting-started/eu-ai-act-checker.md)
on the docs site. The page runs entirely in your browser — your answers are never
transmitted to any server.

`--web --local` serves the same checker from a temporary local HTTP server and
opens it — useful in air-gapped environments or when you want to verify the
hosted and local behaviour are identical.

The URL opened by `--web` can be overridden with the `OPENCOMPLAI_DOCS_URL`
environment variable.

## Disclaimer

Opencomplai is not affiliated with the European Union. Results are informational
only — not legal advice. Seek professional legal counsel for formal compliance
decisions.
