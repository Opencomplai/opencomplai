# Air-gap Deployment

Run Opencomplai with zero outbound internet access: the command-line tool on its own, the optional AI plugin with models you copied in by hand, or the full Docker stack.

## What leaves the machine

With a default install and no service URL set, the CLI makes no network call. It has no telemetry and no update or version check. A CI test pins this: it runs `init`, `check`, `check --scan`, `scan --ai-intent`, `gaps` and `ai status` with every non-loopback connection and name lookup refused, and fails if any is attempted (see [The offline test](#the-offline-test)).

Every call that does leave the machine is opt-in. None happens unless you set the variable or pass the flag in the second column.

| Call | Switched on by | Default |
|---|---|---|
| Gateway calls from `check`, `gaps` and other commands | `OPENCOMPLAI_API_URL` | off |
| Control register sync to the evidence vault | `OPENCOMPLAI_VAULT_URL` | off |
| Control reassessment against the risk engine | `OPENCOMPLAI_RISK_ENGINE_URL` | off |
| [`push`](../cli/push.md), `docs generate --push`, the `dashboard` commands | the API key and ingest URL those commands require | off |
| Fetching an attestation bundle | `--attestations-remote` | off |
| OIDC token request | `OPENCOMPLAI_TOKEN_ENDPOINT` | off |
| Evals that call a model endpoint | an endpoint you configure for the eval | off |
| AI plugin `saas` model | `opencomplai ai configure --model saas` plus a recorded consent | off |
| AI plugin model download | first use of a GGUF model that is not in the cache | only when the file is missing |

Two things on that list are not governed by the CLI alone. `OPENCOMPLAI_OFFLINE=1` is read by the AI plugin only: it refuses the `saas` model and every model download. The CLI does not read it, so the CLI stays offline by leaving the URL variables unset, not by that switch. Set both anyway; the cost is nothing and it stops a later change from quietly turning the plugin networked.

The local checker (`opencomplai checker`) serves its page on `127.0.0.1` and needs no outside access.

## How it works

The `egress-proxy` service enforces an allowlist of outbound destinations for the services that call out through it. Setting `EGRESS_ALLOWED_DESTINATIONS=` (empty) blocks all of that traffic. Compliance checks run entirely within the internal Docker network.

!!! warning "The allowlist is not a network firewall"
    `docker-compose.yml` attaches `gateway-api`, `prometheus` and `grafana` to the `frontend` network, an ordinary bridge with its own route out (the comments at the top of the file say so). The proxy allowlist does not govern them. For a hard guarantee, run the host with no default route or block outbound traffic at the host firewall, and treat the proxy as a second layer. See [the Docker stack](#docker-stack-offline) for the Grafana settings that stop it phoning home.

## Configuration

In `infra/compose/.env`, set:

```bash
EGRESS_ALLOWED_DESTINATIONS=
```

This is the default for a freshly copied `.env.example`.

## Offline CLI

The CLI needs nothing at run time that a `pip install` does not give it. Download the wheels on a connected machine that matches the target's operating system, CPU architecture and Python minor version (3.11 or newer), carry the folder across, and install from it:

=== "macOS / Linux"
    ```bash
    # Connected machine
    pip download opencomplai opencomplai-ai -d wheels

    # Air-gapped machine
    pip install --no-index --find-links wheels opencomplai opencomplai-ai
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Connected machine
    pip download opencomplai opencomplai-ai -d wheels

    # Air-gapped machine
    pip install --no-index --find-links wheels opencomplai opencomplai-ai
    ```

Leave out `opencomplai-ai` if you do not use `scan --ai-intent`. The default intent backend is a deterministic matcher that needs no model, so the plugin works offline without any download; only the optional GGUF models need [staging by hand](#ai-plugin-pre-staged-models).

Then run the commands as usual, with no service URL set:

=== "macOS / Linux"
    ```bash
    export OPENCOMPLAI_OFFLINE=1
    unset OPENCOMPLAI_API_URL OPENCOMPLAI_VAULT_URL OPENCOMPLAI_RISK_ENGINE_URL
    opencomplai init --system-id my-system --intended-purpose "customer support chatbot"
    opencomplai check --manifest system-manifest.json --scan --repo-root .
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_OFFLINE = "1"
    Remove-Item Env:OPENCOMPLAI_API_URL, Env:OPENCOMPLAI_VAULT_URL, Env:OPENCOMPLAI_RISK_ENGINE_URL -ErrorAction SilentlyContinue
    opencomplai init --system-id my-system --intended-purpose "customer support chatbot"
    opencomplai check --manifest system-manifest.json --scan --repo-root .
    ```

With no `OPENCOMPLAI_API_URL`, `check` uses the local engine and writes `compliance-artifact.json` in the working directory. Signing keys are made and kept on the machine by `init`. Sending the artifact anywhere (`push`) is a separate step you do not run.

### The offline test

`packages/cli/tests/test_airgap_offline.py` is the check that keeps this section true. It runs the commands above in-process with `socket` patched: any connect or name lookup that is not loopback is recorded and refused, and each test asserts both that the command succeeded and that the record is empty. Two further tests prove the recorder is not vacuous, one against a public host name and one by setting `OPENCOMPLAI_API_URL`. CI runs it as its own step in the Python workflow. To run it yourself from a checkout:

=== "macOS / Linux"
    ```bash
    uv run pytest packages/cli/tests/test_airgap_offline.py
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/cli/tests/test_airgap_offline.py
    ```

It covers the CLI and the plugin's default backend. It does not start the Docker stack and it does not load a GGUF model: those are checked by hand with the steps on this page.

## CLI: air-gap scan mode

`--scan-mode airgap` is a label only: it does not block network access. It only sets the exit-code policy, which for
`airgap` is the same as `local` (a degraded result exits `0`; only `ci` exits `1`). Network isolation
comes from the `egress-proxy` allowlist described above.

The normal way to use the CLI offline is the default: with `OPENCOMPLAI_API_URL` unset, `opencomplai check`
runs the whole check on your machine and sends nothing anywhere:

=== "macOS / Linux"
    ```bash
    opencomplai check --scan --with-gaps --scan-mode airgap
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --scan --with-gaps --scan-mode airgap
    ```

`--scan` runs the code scan and `--with-gaps` adds the per-article gap report to the artifact. To
route the check through the stack instead, set `OPENCOMPLAI_API_URL` as shown in
[Deployment Quickstart](quickstart.md#run-a-compliance-check); that mode needs a gateway with
authentication switched off.

## Docker stack offline

The OpenComplAI services are built from source by `infra/compose/docker-compose.yml`; prebuilt GHCR images are not documented as available. On a connected machine, build the images, pull the third-party ones (PostgreSQL, Redis, Prometheus, Grafana, the OpenTelemetry collector and Falco) and save every image the compose file names, then transfer the tarball. `docker save` fails on an image that is not present locally, which is why the pull step is needed:

=== "macOS / Linux"
    ```bash
    # On connected machine: build, pull the third-party images, and save
    docker compose -f infra/compose/docker-compose.yml build
    docker compose -f infra/compose/docker-compose.yml pull --ignore-buildable
    docker save $(docker compose -f infra/compose/docker-compose.yml config --images) \
      | gzip > opencomplai-images.tar.gz

    # On air-gapped machine: load
    gunzip -c opencomplai-images.tar.gz | docker load
    ```

=== "Windows (PowerShell)"
    ```powershell
    # On connected machine: build, pull the third-party images, and save
    docker compose -f infra/compose/docker-compose.yml build
    docker compose -f infra/compose/docker-compose.yml pull --ignore-buildable
    $images = docker compose -f infra/compose/docker-compose.yml config --images
    docker save $images -o opencomplai-images.tar

    # On air-gapped machine: load
    docker load -i opencomplai-images.tar
    ```

Copy the repository, including `infra/compose/`, to the air-gapped machine as well. Create `infra/compose/.env` on both machines, as in the [quickstart](quickstart.md#clone-and-configure): Compose reads the required secrets even for `build`, and the stack will not start without `POSTGRES_PASSWORD` and `INTERNAL_SERVICE_TOKEN_SECRET`. Start it so that Compose can never reach for the network:

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml up --no-build --pull never -d
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml up --no-build --pull never -d
    ```

`--no-build` and `--pull never` make a missing image an error instead of a download or a build that needs the internet. Docker Compose uses the locally loaded images.

### Stop Grafana phoning home

Grafana sits on the `frontend` network, so the proxy does not cover it, and out of the box Grafana reports usage and checks for updates. These are Grafana's own settings, not Opencomplai's. Put them in a compose override file next to the main one, for example `infra/compose/docker-compose.airgap.yml`:

```yaml
services:
  grafana:
    environment:
      GF_ANALYTICS_REPORTING_ENABLED: "false"
      GF_ANALYTICS_CHECK_FOR_UPDATES: "false"
      GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES: "false"
```

and add `-f infra/compose/docker-compose.airgap.yml` after the main `-f` in the `up` command. The override has not been run against the stack in CI; the host firewall remains the real control.

## Verification

After starting in air-gap mode, check that the proxy refuses anything off the allowlist. Send a
field the proxy does not allow to the sync endpoint; it must answer `403`:

=== "macOS / Linux"
    ```bash
    curl -s -w "\n%{http_code}\n" -X POST http://localhost:8080/v1/sync/metadata \
      -H "x-api-key: $OPENCOMPLAI_API_KEY" -H "Content-Type: application/json" \
      -d '{"system_id": "my-model", "not_allowed": 1}'
    ```

=== "Windows (PowerShell)"
    ```powershell
    try {
      Invoke-RestMethod -Method Post -Uri "http://localhost:8080/v1/sync/metadata" `
        -Headers @{ "x-api-key" = $env:OPENCOMPLAI_API_KEY } -ContentType "application/json" `
        -Body '{"system_id": "my-model", "not_allowed": 1}'
    } catch { $_.Exception.Response.StatusCode.value__; $_.ErrorDetails.Message }
    ```

Expected: status `403` and a body with `"error_code": "EGRESS_BLOCKED"`. The same call with only
`{"system_id": "my-model"}` returns `200` with `"destination": null`: with no destination
configured, the proxy confirms the fields are allowed and sends nothing anywhere. If you set
`EGRESS_ALLOWED_DESTINATIONS`, only the listed URL prefixes can ever receive data, and only the
allowlisted fields. The list of fields is in [`POST /v1/sync/metadata`](../api/rest-api.md#post-v1syncmetadata).

## AI plugin: pre-staged models

The default intent backend, `codebert-onnx`, loads no model and downloads nothing, so `scan --ai-intent` works in an air gap with no preparation. Only the five local GGUF models (they need the `[deep]` extra, which installs `llama-cpp-python`) download a file, and they do it from Hugging Face on first use. An air-gapped site stages that file by hand.

### How the plugin finds a model

For a GGUF model the plugin looks for one file, named in the table below, in one directory: `~/.cache/opencomplai/models` (`%USERPROFILE%\.cache\opencomplai\models` on Windows). If the file is there it is used with no network call and no prompt. If it is not, the plugin tries to download it, which `OPENCOMPLAI_OFFLINE=1` turns into an error and a non-interactive run refuses on its own.

Every time the cached file is used, the plugin recomputes its SHA-256 and compares it with the value pinned in the model catalog. A mismatch raises an error and **deletes the file**, so keep your verified original and copy from it, never move it.

| Model id | Size | Hugging Face repo | File to stage |
|---|---|---|---|
| `qwen2.5-coder-0.5b` | ~400 MB | `Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF` | `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` |
| `qwen2.5-coder-1.5b` | ~1000 MB | `Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF` | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` |
| `smollm2-1.7b` | ~1100 MB | `HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF` | `smollm2-1.7b-instruct-q4_k_m.gguf` |
| `phi-3.5-mini` | ~2200 MB | `bartowski/Phi-3.5-mini-instruct-GGUF` | `Phi-3.5-mini-instruct-Q4_K_M.gguf` |
| `mistral-7b` | ~4100 MB | `MaziyarPanahi/Mistral-7B-Instruct-v0.3-GGUF` | `Mistral-7B-Instruct-v0.3.Q4_K_M.gguf` |

Each entry also pins a commit revision and a SHA-256. They change with releases, so read them from the version you installed rather than from this page (step 1 prints them).

### Settings the plugin reads

| Setting | Effect |
|---|---|
| `OPENCOMPLAI_OFFLINE=1` | Refuses every model download and the `saas` model. A staged file still loads. |
| `~/.opencomplai/ai-config.yaml` or `--ai-model` | Which model a scan uses. |
| The user's home directory (`HOME` on macOS and Linux, `USERPROFILE` on Windows) | The only way to move the cache: there is no setting for the cache directory itself. Run the scan as the user whose home holds the file. |

`HF_HOME` has no effect on where the plugin looks, because it downloads into its own cache directory. `TRANSFORMERS_OFFLINE` is not read either: the base plugin does not import `transformers`. `HF_HUB_OFFLINE=1` is read by the `huggingface_hub` library, not by Opencomplai; it does no harm as a second lock but the plugin never reaches that library when the file is staged.

### Stage a model

#### 1. Download on a connected machine

Install the same `opencomplai-ai` version as the target, then download the file at the revision the catalog pins. `huggingface-hub` is already a dependency of the plugin.

```python
# stage_model.py
import sys
from huggingface_hub import hf_hub_download
from opencomplai_ai.models import MODEL_CATALOG

spec = MODEL_CATALOG[sys.argv[1]]
path = hf_hub_download(
    spec.hf_repo, spec.filename, revision=spec.revision, local_dir="staging"
)
print(path)
print("expected sha256:", spec.sha256)
```

=== "macOS / Linux"
    ```bash
    python stage_model.py qwen2.5-coder-1.5b
    ```

=== "Windows (PowerShell)"
    ```powershell
    python stage_model.py qwen2.5-coder-1.5b
    ```

The `huggingface-cli download` command does the same job if you prefer it; give it the repo, the file, `--revision` set to the pinned commit and `--local-dir`. Either way, copy only the `.gguf` file onward, not the `.cache` folder that appears beside it.

#### 2. Check the hash

Compare the SHA-256 of the downloaded file with the `expected sha256` line:

=== "macOS / Linux"
    ```bash
    sha256sum staging/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf
    ```

=== "Windows (PowerShell)"
    ```powershell
    Get-FileHash -Algorithm SHA256 staging\qwen2.5-coder-1.5b-instruct-q4_k_m.gguf
    ```

#### 3. Carry the file across

Copy the `.gguf` file to the air-gapped machine and put it in the cache of the user who will run the scans:

=== "macOS / Linux"
    ```bash
    mkdir -p ~/.cache/opencomplai/models
    cp qwen2.5-coder-1.5b-instruct-q4_k_m.gguf ~/.cache/opencomplai/models/
    ```

=== "Windows (PowerShell)"
    ```powershell
    New-Item -ItemType Directory -Force "$env:USERPROFILE\.cache\opencomplai\models"
    Copy-Item qwen2.5-coder-1.5b-instruct-q4_k_m.gguf "$env:USERPROFILE\.cache\opencomplai\models\"
    ```

#### 4. Install llama.cpp support offline

Download `opencomplai-ai[deep]` with the other wheels as in [Offline CLI](#offline-cli). `llama-cpp-python` may come as source rather than a wheel for your platform; if so, build a wheel on the connected machine (`pip wheel "opencomplai-ai[deep]" -w wheels`), which needs a C++ compiler there but not on the target.

### Verify

Run this on the air-gapped machine. It prints the path when the file is present and its hash matches; it never touches the network:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_OFFLINE=1 python -c "from opencomplai_ai.downloader import ensure_model; print(ensure_model('qwen2.5-coder-1.5b'))"
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_OFFLINE = "1"
    python -c "from opencomplai_ai.downloader import ensure_model; print(ensure_model('qwen2.5-coder-1.5b'))"
    ```

| Result | Meaning |
|---|---|
| The cache path is printed | The file is in place and matches the pinned hash. |
| `OfflineModeError` | The file is not at that name in that directory. Check the spelling and the user's home. |
| `ModelNotInstalledError` | The file is not there, and `llama-cpp-python` is not installed either (step 4). |
| `ModelIntegrityError` | The copy differs from the pinned file. It has been deleted; copy it again from the verified original. |

Then check the whole path once with a real scan, and list the cache with `opencomplai ai status`:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_OFFLINE=1 opencomplai scan --manifest system-manifest.json --repo-root . \
      --ai-intent --ai-model qwen2.5-coder-1.5b
    opencomplai ai status
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_OFFLINE = "1"
    opencomplai scan --manifest system-manifest.json --repo-root . --ai-intent --ai-model qwen2.5-coder-1.5b
    opencomplai ai status
    ```

CI checks the cache lookup, the hash check and the refusal to download with a stand-in file (`packages/ai/tests/test_airgap_prestaged.py`). It does not load a real GGUF model through llama.cpp, so the last command above is the one to run yourself on the target.

The `saas` model cannot run with `OPENCOMPLAI_OFFLINE=1`. The optional CodeBERT ONNX export (a Python-API-only function behind the `[onnx]` extra) is not used by any scan and needs no staging.
