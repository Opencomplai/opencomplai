# validate-manifest

Validate a system manifest file against the required schema, including the framework
keys in `compliance_targets`.

## Synopsis

=== "macOS / Linux"
    ```bash
    opencomplai validate-manifest <manifest_file> [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai validate-manifest <manifest_file> [OPTIONS]
    ```

## Arguments

| Argument | Description |
|---|---|
| `manifest_file` | Path to a `system-manifest.json` file (positional). |

## Options

| Option | Default | Description |
|---|---|---|
| `--output` / `-o` | `human` | Output format: `human` or `json`. |

## Examples

=== "macOS / Linux"
    ```bash
    # Human-readable validation result
    opencomplai validate-manifest system-manifest.json

    # JSON output (returns the validated manifest)
    opencomplai validate-manifest system-manifest.json --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Human-readable validation result
    opencomplai validate-manifest system-manifest.json

    # JSON output (returns the validated manifest)
    opencomplai validate-manifest system-manifest.json --output json
    ```

## Output

**Human (`--output human`):**

```text
Manifest is valid.
  system_id:             my-model
  intended_purpose:      customer support chatbot
  compliance_target:     EU_AI_ACT
  high_risk_presumption: False
```

A manifest with `compliance_targets` adds a line after `compliance_target`:

```text
  compliance_targets:    EU_AI_ACT, NIST_AI_RMF
```

**JSON (`--output json`):**

```json
{
  "system_id": "my-model",
  "intended_purpose": "customer support chatbot",
  "compliance_target": "EU_AI_ACT",
  "high_risk_presumption": false,
  "commit_ref": "HEAD"
}
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Manifest is valid. |
| 2 | Manifest file not found or schema validation failed: for example an empty `compliance_targets` list, an unknown framework key in it, a malformed `framework_inputs` entry, or an invalid `agent_inventory` (every graph error is printed: dangling parent or delegate, a cycle, an unknown tool). |

A manifest that declares `agent_inventory` adds an `Agents declared:` line, and one that declares
`human_oversight` adds a `human_oversight:` line with the role count. Oversight warnings
(for example a role that cannot intervene) go to stderr as `Warning:` and do not change the exit code.
With `--output json` the whole validated manifest is printed; the example above shows the first fields only.

`validate-manifest` checks the shape of `framework_inputs`. Whether each key is a
known framework, and each excluded or attested id a requirement of it, is checked when
the targets are assessed, by [`gaps`](gaps.md) or `check --with-gaps`. See
[Frameworks](../frameworks/index.md).
