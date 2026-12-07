# Detect AI in your code — the corroboration scanner

The `opencomplai scan` command cross-checks your manifest's declared
`intended_purpose` against the AI capability signals actually present in the
repository — dependencies, imports, model artifacts, API endpoints.

AI-SDK detection recognizes 25 signatures in 0.18.0 (24 in 0.17.0), including `openai`, `anthropic`,
`google-genai`, `google-generativeai`, `litellm`, `azure-ai-inference` (Python) and `@azure-rest/ai-inference`
(JavaScript, new in 0.18.0), `cohere`,
`mistralai`, `groq`, `together`, `replicate`, `huggingface_hub`, `transformers`,
`sentence-transformers`, `fireworks-ai`, `perplexityai`, `ai21`, `stability-sdk`,
`elevenlabs`, `deepgram`, `assemblyai`, `google-cloud-aiplatform`, `ibm-watsonx-ai`
and `vertexai` — this list is pure signature data
(`scanner/data/ai_signals.json`) and grows independently of CLI flags or behavior.

Agent frameworks are a separate category: `langgraph`, `openai-agents`, `pydantic-ai`
(`pydantic_ai`), `smolagents`, `google-adk` (`google.adk`), `@mastra/core`, `crewai` and
`autogen`. LiteLLM is listed as an SDK, not an agent framework, because it routes model
calls and does not run agents.

Each of these is found in three places: import statements (Python, JavaScript and
TypeScript), and the dependency manifests `requirements*.txt`, `pyproject.toml`
(`[project]` dependencies and optional dependencies, `[dependency-groups]`, and Poetry
tables; read properly from 0.18.0, before which a standard `dependencies = [...]` list
produced no evidence) and `package.json`. A package name found only in a manifest says it is a
dependency, not that the code calls it.

From 0.18.0 the scan also reads `.java` and `.go` files. An `import` in a `.java` file, or an
import line or block in a `.go` file, is reported with `file:line` when it names an AI SDK
or framework known for Python and JavaScript (for example `com.openai.client.OpenAIClient`
or `github.com/sashabaranov/go-openai`), so a service that gets its SDK from a parent pom, a
BOM or a vendored module no longer scans clean. Before 0.18.0 only `pom.xml`, `build.gradle`
and `go.mod` were read. With `--ai-intent`, a call such as `scorer.creditScore(x)` in a Java
or Go file that has such an import can also be proposed for an Annex III area, as the Python and
JavaScript equivalents are; a mixed-case name is split into words before it is compared with
the code signals. Declarations, keywords, annotations and the contents of strings and comments
are not calls. This is pattern matching, not a parser (`langchain4j` and `langchaingo` are not
matched), so a person confirms each row.

## Two honesty rules

!!! warning "Read these before using the scanner"
    1. **The declaration stays authoritative.** The scanner never auto-classifies
       risk or edits your manifest. It surfaces discrepancies for a human to reconcile.
    2. **"No local AI signals detected" is not a compliance verdict.** It means
       the scanner found nothing locally — not that the system is compliant.

## Quick start

=== "macOS / Linux"
    ```bash
    opencomplai scan --manifest system-manifest.json --repo-root .
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai scan --manifest system-manifest.json --repo-root .
    ```

Point `--repo-root` at the directory that actually contains your model code,
inference imports, and dependencies.

!!! tip "Add or review `.ocignore` before your first scan"
    The CLI creates a default [`.ocignore`](#ocignore) in your repo root the
    first time you run `opencomplai scan` (disable with
    `--no-ocignore-bootstrap`). The default excludes common noise like
    `node_modules/` and `.git/`, but what it includes or excludes changes what
    the scanner actually sees — review and customize it for your repo layout
    before relying on the results. See [`.ocignore` scan configuration](#ocignore)
    below.

## What the default scan covers

Without `--ai-intent` or `--propose`, the scan reads package and import signals and maps them to an Annex III area through a fixed token dictionary. On the labelled programs of the [Annex III detection benchmark](../concepts/annex-iii-benchmark.md), that path reads area 1 (biometrics) and reads areas 2 to 8 poorly or not at all; the measured counts are in the default-scan table of the benchmark page. A quiet default scan is therefore not evidence that no Annex III area applies. For the other areas, run `opencomplai scan --ai-intent`, or run `opencomplai scan --propose` to get a proposal that a person confirms (see [suggesting a classification](../cli/scan.md#suggesting-a-classification-propose)). The declared purpose stays the source of the classification.

When the optional `opencomplai-ai` plugin is installed (`pip install opencomplai-ai`), the default scan also lists Annex III area leads, and so does the quick scan (`opencomplai scan --quick`). A lead is a pointer for a person to review, not a finding: it never changes a verdict, and no exit code moves because of it. The leads are listed under `eu_ai_scan.proposal_leads` in `scan-report.json`, and the [leads section](../cli/scan.md#leads-from-the-default-scan) says which areas show them. A quiet default scan is still not evidence that no Annex III area applies, with or without leads.

## `.ocignore` scan configuration {#ocignore}

The scanner reads a repo-root [`.ocignore`](https://github.com/opencomplai/opencomplai/blob/main/.ocignore)
file for **exclusion patterns** and **inventory limits**. It does **not** read
`.gitignore` at scan time — on first `opencomplai scan`, the CLI can create a
default `.ocignore` and optionally merge non-comment lines from `.gitignore` once.
An anchored literal such as `/node_modules` is imported as `node_modules/`. Lines
v1 cannot express (negations, `**`, anchored globs, and any pattern a negation
re-includes from) are not imported, so those paths are scanned; the new file lists
them in a comment at the end.

### Pattern subset (v1)

| Supported | Not supported (v1) |
|-----------|-------------------|
| `fnmatch` globs (`*.pem`, `dist/`) | Negation (`!pattern`) |
| Trailing `/` for directories (`node_modules/`) | `**` recursive globs |
| Basename match (`Makefile` matches any depth) | Anchored paths (`/abs/path`) |

Examples:

| Pattern | Matches |
|---------|---------|
| `node_modules/` | `node_modules/pkg/index.js` |
| `*.pem` | `certs/server.pem` |
| `build` | `build` or `out/build` (basename) |

### Limits (`[limits]` block)

`0` means **no cap** for numeric limits. Template defaults are unlimited.

| Key | `0` / `false` | Non-zero |
|-----|---------------|----------|
| `max_files` | No file-count cap | Stop walk |
| `max_bytes_per_file` | No per-file cap | Skip oversized files; an oversized text or model file fails the scan, other binaries (images, video) are only skipped |
| `max_total_bytes` | No cumulative cap | Stop walk |
| `skip_binary` | Include binaries | Skip non-model binaries |
| `max_symlink_depth` | Unlimited resolution | Block deeper symlinks |
| `max_notebook_cells` | Parse all cells | Truncate notebook parsing |

CI-safe preset (paste into `.ocignore` — not the default):

```gitignore
[limits]
max_files = 10000
max_bytes_per_file = 2097152
max_total_bytes = 104857600
skip_binary = true
```

Use `--no-ocignore-bootstrap` in CI when `.ocignore` is committed. Use
`--ocignore PATH` for a custom config file (must live inside `--repo-root`).

Progress output summarizes skips, e.g. `673 files inventoried (18 ignored, 5 over limit)`.

## The under-declared fixtures

The repository (clone it to use them) ships three deliberately under-declared example
systems under `examples/sample-system/`. Each has a manifest that understates the actual
AI capability in the code:

| Fixture | Declares | Scanner detects | Why |
|---|---|---|---|
| `under-declared-chatbot` | `customer support chatbot` | `biometric` | imports `face_recognition` |
| `under-declared-scoring` | `rule-based scoring` | an Annex III area only when `--ai-intent` resolves one | pickled classifier + `rank_applicants()` |
| `under-declared-analytics` | `analytics dashboard` | an Annex III area only when `--ai-intent` resolves one | `chromadb` + `sentence-transformers` + applicant-ranking imports |

Run the chatbot fixture:

=== "macOS / Linux"
    ```bash
    opencomplai scan \
      --manifest examples/sample-system/under-declared-chatbot/system-manifest.json \
      --repo-root examples/sample-system/under-declared-chatbot \
      --no-emit-evidence
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai scan --manifest examples/sample-system/under-declared-chatbot/system-manifest.json --repo-root examples/sample-system/under-declared-chatbot --no-emit-evidence
    ```

Expected output (shortened; the real output also lists the matched line under each
evidence entry and ends with the default-scan coverage note):

```
Code Corroboration Scan
  severity:     major
  declared:     (none)
  detected:     biometric
  discrepancies: biometric
  evidence:
    - requirements.txt:1  token: "face_recognition"  category: biometric  confidence: 0.70
    - requirements.txt:2  token: "openai"  category: ai_sdk  confidence: 0.70
    - src/face.py:1  token: "face_recognition"  category: biometric  confidence: 0.75
    ...

  Declaration is authoritative; confirm or update intended_purpose.
```

A folder with no AI signals stays honest:

```
Code Corroboration Scan
  severity:     none
  declared:     (none)
  detected:     (none)
  discrepancies: (none)
  No local AI signals detected — not a compliance verdict.
```

An AI SDK on its own (for example `openai`) shows up as an `ai_sdk` evidence line but
is not an Annex III area, so `detected` can read `(none)` for a repo that plainly calls
a model. Read the evidence list, not only the `detected` line.

## Local AI intent analysis (`--ai-intent`)

The `--ai-intent` flag runs an **EU AI Act-focused scan** on top of signature detection. Instead of classifying every callsite in the repository, the scanner applies a **callsite-level AI usage gate** first, then classifies only provably AI-related sites (LLM calls, ML inference, embeddings, model loading, scoring with ML context).

### What you see

Human output is organized as a six-section **EU AI Act Scan** workflow:

1. **AI usage map** — files and functions where AI is actually used, grouped by usage type (`llm_inference`, `ml_inference`, `scoring`, etc.)
2. **Prohibited (Art. 5)** — practices that cannot be lawfully deployed
3. **High-risk (Annex III)** — findings grouped by Annex III area (1–8)
4. **Limited-risk (Art. 50)** — transparency obligations only
5. **Declaration cross-check** — declared vs detected categories and discrepancies
6. **Flag rationale** — one plain-language **WHY** sentence per flagged line, citing the matched signal, regulation article, and gate reason

Framework glue (`APIRouter`, `ASGITransport`, `Depends`, `TestClient`) and other non-AI callsites are **excluded** from this output.

### Scan scope

For production assessments, point `--repo-root` at your deployed service (for example `services/api/`) rather than the entire monorepo. Add demo paths such as `examples/` to [`.ocignore`](#ocignore) so sample fixtures do not affect your system's results. Set `intended_purpose` in `system-manifest.json` to describe **your** system — not a sample credit-scoring manifest.

A file's scope is decided by whole tokens of its path, split on `/`, `_`, `-` and `.`. A path
with a token such as `tests`, `test`, `docs`, `dev`, `vendor` or `generated` is non-production, so
`tests/test_scan.py` and `docs/guide.md` are non-production, and so is `dev/x.py`. A path such as
`src/devices/` or `documents/` is production, because `devices` and `documents` are not whole tokens
that match those words. Non-production scope lowers a finding's confidence. The scope classifier is at version 1.1.0, so
findings for the same input can differ from earlier versions.

### Flags

| Flag | Effect |
|---|---|
| `--ai-intent` | Gated EU AI Act scan (off unless passed; from 0.16.0 uses `codebert-onnx` unless `--ai-model` or a saved default says otherwise) |
| `--ai-verbose` | Show detailed per-callsite appendix in Section 1 |
| `--ai-deep` | Skip file-level pre-filter; callsite gate still applies |
| `--ai-legacy` | Restore pre-v2 behavior: all callsites + old `AI Intent Analysis` block |

### JSON output

With `--output json`, the report includes an `eu_ai_scan` block:

```json
{
  "eu_ai_scan": {
    "capabilities": [{"location": "src/app.py:1", "function": "openai", "usage_type": "llm_inference", "file": "src/app.py"}],
    "prohibited": [],
    "high_risk": [{"location": "src/score.py:42", "function": "predict_proba", "risk_tier": "high_risk", "rationale": {"summary": "Matched Annex III area 5...", "matched_signals": ["predict_proba"], "regulation_ref": "Art. 6(2), Annex III pt.5(b)"}}],
    "limited_risk": [],
    "candidates": [],
    "gated_callsite_count": 3,
    "regulatory_finding_count": 0
  },
  "evidence": []
}
```

`candidates` are leads for a person, not findings, and appear only with `--ai-intent`.

In `--ai-intent` mode (without `--ai-legacy`), `evidence` contains **regulatory intent findings only** — not lexical framework noise. Minimal-tier AI usage appears in `eu_ai_scan.capabilities` but not in `evidence`.

### Three classification dimensions

For each gated callsite, the intent classifier evaluates three dimensions directly relevant to the EU AI Act:

| Dimension | Labels | EU AI Act relevance |
|---|---|---|
| `decision_autonomy` | `autonomous` / `advisory` / `human_in_loop` / `display_only` | Article 14 — oversight obligations scale with how much the AI output drives the final decision |
| `subject_type` | `natural_person` / `legal_entity` / `system` | Determines whether Articles 13–15 apply |
| `consequential` | `yes` / `no` | Whether the AI output causes a real-world effect on rights, access, or benefits |

These three dimensions are combined into a per-callsite `eu_obligation` list. For example, `autonomous` + `natural_person` + `yes` maps to `["Art.6(2)+Annex III", "Art.9 risk mgmt", "Art.13 transparency", "Art.14 human oversight", "Art.43 conformity assessment", "Art.49 EU DB registration"]`. `display_only` + `legal_entity` + `yes` maps to `["Art.50 transparency disclosure if user-facing"]`.

### Prerequisites

**Deterministic matcher (`codebert-onnx`) — base install, no download, no C compiler:**

=== "macOS / Linux"
    ```bash
    pip install opencomplai-ai
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install opencomplai-ai
    ```

**GGUF path — optional, local LLM inference with larger models:**

=== "macOS / Linux"
    ```bash
    pip install 'opencomplai-ai[deep]'   # adds llama-cpp-python
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install "opencomplai-ai[deep]"   # adds llama-cpp-python
    ```

### Available models

| Model ID | Size | License | Runtime | Install extra |
|---|---|---|---|---|
| `codebert-onnx` | no download | AGPL-3.0-only | deterministic matcher | base install |
| `qwen2.5-coder-0.5b` | 400 MB | Apache-2.0 | llama-cpp | `[deep]` |
| `qwen2.5-coder-1.5b` | 1 GB | Apache-2.0 | llama-cpp | `[deep]` |
| `smollm2-1.7b` | 1.1 GB | Apache-2.0 | llama-cpp | `[deep]` |
| `phi-3.5-mini` | 2.2 GB | MIT | llama-cpp | `[deep]` |
| `mistral-7b` | 4.1 GB | Apache-2.0 | llama-cpp | `[deep]` |
| `saas` | — | — | http | — |

From 0.16.0 the default model is `codebert-onnx` (0.15.0 and earlier default to `qwen2.5-coder-1.5b`). It is a deterministic code-signal matcher, not a neural model: it classifies callsites by matching them against the built-in Annex III, prohibited-practice and limited-risk signal lists, so it runs on any CPU with the base install, no llama-cpp, no download and no ONNX Runtime. The `codebert-onnx` id is kept for compatibility with existing configs and annotations; no CodeBERT model is loaded. The GGUF models, such as `qwen2.5-coder-1.5b`, are opt-in through `--ai-model` or `opencomplai ai configure`; they need `[deep]` and a one-time model download, and without `[deep]` those scans print `AI intent skipped` and continue without the intent analysis. A model you saved with `opencomplai ai configure` still wins over the default. To save the deterministic matcher as your default on any release:

=== "macOS / Linux"
    ```bash
    opencomplai ai configure --model codebert-onnx --set-default
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai ai configure --model codebert-onnx --set-default
    ```

### Running the under-declared fixtures with `--ai-intent`

=== "macOS / Linux"
    ```bash
    # Chatbot fixture
    opencomplai scan \
      --manifest examples/sample-system/under-declared-chatbot/system-manifest.json \
      --repo-root examples/sample-system/under-declared-chatbot \
      --ai-intent --no-emit-evidence

    # Scoring fixture
    opencomplai scan \
      --manifest examples/sample-system/under-declared-scoring/system-manifest.json \
      --repo-root examples/sample-system/under-declared-scoring \
      --ai-intent --no-emit-evidence

    # Analytics fixture
    opencomplai scan \
      --manifest examples/sample-system/under-declared-analytics/system-manifest.json \
      --repo-root examples/sample-system/under-declared-analytics \
      --ai-intent --no-emit-evidence
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Chatbot fixture
    opencomplai scan --manifest examples/sample-system/under-declared-chatbot/system-manifest.json --repo-root examples/sample-system/under-declared-chatbot --ai-intent --no-emit-evidence

    # Scoring fixture
    opencomplai scan --manifest examples/sample-system/under-declared-scoring/system-manifest.json --repo-root examples/sample-system/under-declared-scoring --ai-intent --no-emit-evidence

    # Analytics fixture
    opencomplai scan --manifest examples/sample-system/under-declared-analytics/system-manifest.json --repo-root examples/sample-system/under-declared-analytics --ai-intent --no-emit-evidence
    ```

The `EU AI Act Scan` block appears at the end of the human-readable output when `--ai-intent` is set (without `--ai-legacy`). Example:

```
EU AI Act Scan
────────────────────────────────────────
1. AI usage map (3 sites in 1 files)
     llm_inference      1 files   openai, chat

2. Prohibited (Art. 5) — 0 findings

3. High-risk (Annex III) — 1 findings
     5 Essential services           1
     src/app.py:18  predict_proba  5 Essential services

4. Limited-risk (Art. 50) — 0 findings

5. Declaration cross-check
     declared:      essential_services
     detected:      essential_services
     discrepancies: (none)

6. Flag rationale — 1 flagged lines
     src/app.py:18  predict_proba
       WHY: Matched Annex III area 5 code signal "predict_proba" (Creditworthiness assessment and credit scoring); high-risk obligations apply under Art. 6(2), Annex III pt.5(b). Gate: inference_verb_with_file_context.
```

Use `--ai-legacy` to restore the previous `AI Intent Analysis` block that listed every annotated callsite.

Expected annotation counts across the three fixtures:

| Fixture | Callsites annotated | `confidence` |
|---|---|---|
| `under-declared-chatbot` | 2 | 0.80 |
| `under-declared-scoring` | 10 | 0.50 |
| `under-declared-analytics` | 6 | 0.50 |

Counts and confidence values above are from `--ai-intent --ai-model codebert-onnx --ai-legacy` runs.

The scoring fixture produces the highest annotation count: its 10 annotations are `pickle`, `pathlib`, `Path`, `loads`, `read_bytes`, `load_classifier`, `predict`, `values`, `list` and `float` in `src/score.py`. The analytics fixture's 6 annotations are the `chromadb` and `sentence_transformers` imports plus the `SentenceTransformer`, `Client`, `encode` and `tolist` callsites in `src/search.py`; the chatbot fixture's 2 are `face_recognition` and `face_locations` in `src/face.py`.

### Confidence scores

`confidence` is not a similarity score or a calibrated probability. The deterministic matcher assigns a fixed value by match type (`0.5` to `0.8`), and the GGUF models report a fixed `0.75`. It tells you how the callsite was matched, not how reliable the classification is, so review the `eu_obligation` output before acting on it whatever the value.

### "no callsites annotated"

```
AI Intent Analysis:
  no callsites annotated
```

This is the expected output for repositories that contain no AI-related code — the feature extractor found no callsites or imports the intent detector could classify. It is not an error.

## Opt-in on `init` and `check`

The scanner is **opt-in** and never changes exit codes unless you set `--fail-on`:

=== "macOS / Linux"
    ```bash
    # Run scanner after writing the manifest
    opencomplai init --system-id my-sys --intended-purpose "..." --scan

    # Corroborate during the compliance gate
    opencomplai check --scan

    # CI: fail the gate only when NEW major discrepancies appear
    opencomplai check --scan --fail-on new-major
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Run scanner after writing the manifest
    opencomplai init --system-id my-sys --intended-purpose "..." --scan

    # Corroborate during the compliance gate
    opencomplai check --scan

    # CI: fail the gate only when NEW major discrepancies appear
    opencomplai check --scan --fail-on new-major
    ```

`--scan` is what makes `check` look at your code. `--scan-mode ci` does not: it only
sets the exit-code policy. The CI command is therefore
`opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci`;
see the [Quick Start](quick-start.md#use-in-ci) for the GitHub Action form.

## Severity levels

| Severity | Meaning |
|---|---|
| `none` | No discrepancy between declared and detected |
| `minor` | Detected capability plausibly covered by declaration |
| `major` | Clear gap — declaration likely needs updating |
| `critical` | High-confidence undeclared high-risk capability |

## `--fail-on` CI gating

| Value | Effect |
|---|---|
| `none` (default) | Always exits `0` — advisory only |
| `new-major` | Exits `1` only when a **new** major/critical gap appears vs. baseline |
| `major` | Exits `1` on any major or critical gap |
| `critical` | Exits `1` on critical gaps only |

Use a baseline file to suppress already-accepted gaps:

=== "macOS / Linux"
    ```bash
    # Accept current gaps into a baseline
    echo '{"accepted_categories": ["biometric"]}' > scan-baseline.json

    # Future runs only fail on NEW gaps not in the baseline
    opencomplai check --scan --fail-on new-major --baseline scan-baseline.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Accept current gaps into a baseline
    '{"accepted_categories": ["biometric"]}' | Set-Content scan-baseline.json

    # Future runs only fail on NEW gaps not in the baseline
    opencomplai check --scan --fail-on new-major --baseline scan-baseline.json
    ```

## MCP / agent signals

**What:** the scanner can flag MCP server imports/config and multi-agent patterns
(`DET_AGENTS_MCP_V1` → `mcp_server` / `agent_framework`).
MCP servers declared in `.mcp.json`, `mcp.json` (including `.cursor/mcp.json` and
`.vscode/mcp.json`) or `claude_desktop_config.json` are inventoried by name only
(commands, arguments, environment values and URLs are never read into evidence). The
key read is `mcpServers`, or `servers` in `.vscode/mcp.json`. Other client config files
are not read. A `.ocignore` that lists `.vscode/` or `.cursor/` hides these files; the
default `.ocignore` written by `scan` no longer lists them, so remove those two lines
from an older one. The agent-framework
package list lives in `ai_signals.json`; a package listed in two categories reports both.

**When:** repos that use Model Context Protocol tools or multi-agent frameworks.

**Don't:** treat a detection as “high-risk under the Act.” It is a corroboration
signal for Art. 14-style oversight discussions — not a legal classification.
These signals appear in `opencomplai gaps` as `UNVERIFIED` rows for Art. 14 and
Art. 15 ("detected, no compliance verdict"): a corroboration signal, not a verdict.

## Service-backed mode (Docker stack)

When `OPENCOMPLAI_API_URL` is set, `scan` writes a `code_corroboration`
ledger event to the evidence vault and can route major/critical gaps to the
HITL review queue:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_API_URL=http://localhost:8080 \
      opencomplai scan --manifest system-manifest.json --repo-root . --enqueue-review
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_URL = "http://localhost:8080"
    opencomplai scan --manifest system-manifest.json --repo-root . --enqueue-review
    ```

## Further reading

- [scan CLI reference](../cli/scan.md) — all flags
- [Customer workflow §2b](../guides/customer-workflow.md) — where scan fits in the full compliance lifecycle
- **EU AI Act regulatory workflow** — `opencomplai scan --ai-intent` implements Steps 3–4 of the compliance workflow (prohibited practices screen and Annex III risk tier determination) as a static code approximation.
