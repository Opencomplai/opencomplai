# keys

Signing key management for the local Ed25519 keypair that signs artifacts,
dossiers and approval tokens.

The group has two subcommands, `keys rotate` and `keys register`. For where the
keys live and how to verify a signature, see [Key management](../security/key-management.md).

## `keys register`

Available from 0.18.0.

Register your public signing key with the endpoint you push to, so a signed push
verifies. A signed push whose key was never registered is refused with
`SIGNATURE_INVALID`.

=== "macOS / Linux"
    ```bash
    export OPENCOMPLAI_API_KEY=ock_...
    export OPENCOMPLAI_DASHBOARD_URL=https://...
    opencomplai keys register
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_API_KEY = "ock_..."
    $env:OPENCOMPLAI_DASHBOARD_URL = "https://..."
    opencomplai keys register
    ```

| Option | Default | Description |
|---|---|---|
| `--public-key` | the public half of `SIGNING_KEY_PRIVATE`, else `~/.opencomplai/signing.key` | PEM file holding the public key to register. |
| `--output` / `-o` | `human` | `human` or `json` (`registered` or `already_registered`, with the `key_id`). |

Only the public key is sent: it is derived from the private key on your machine, and a
file that holds a private key is refused before anything is sent. The `key_id` is
`sha256:` and the first 16 hex characters of the SHA-256 of the public key text with
surrounding whitespace removed, the id an agent attestation names. Running it again is safe. After a
[`keys rotate`](#keys-rotate) run it again to register the new key.

| Code | Meaning |
|---|---|
| 0 | Registered, or already registered. |
| 2 | `OPENCOMPLAI_API_KEY` or `OPENCOMPLAI_DASHBOARD_URL` is missing (or plain http to a remote host), or there is no usable key. |
| 3 | The endpoint refused the key (a `403` means the API key is not admin-scoped: ask an organisation admin to issue one with scope `admin`) or could not be reached. |

## `keys rotate`

Generate a new keypair, archive the old one and print the new public key
fingerprint.

=== "macOS / Linux"
    ```bash
    opencomplai keys rotate
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai keys rotate
    ```

| Option | Default | Description |
|---|---|---|
| `--output` / `-o` | `human` | `human` or `json`. |

What it does:

1. Copies `~/.opencomplai/signing.key` to `signing.key.prev` (mode `0600`) and
   `signing.pub` to `signing.pub.prev`. Only the most recent previous pair is
   kept; a second rotation overwrites it.
2. Writes a new `signing.key` and `signing.pub`.
3. Stores the new `install_id` in the local config.
4. Prints the new `install_id`, the public key fingerprint (`sha256:` and the
   first 16 hex characters of the SHA-256 of the public key file) and the path
   of the archived private key.

With `--output json` the same facts are one object with `status`
(`rotated`), `new_install_id`, `public_key_fingerprint` and `archived_to`.

The recommended cadence is every 90 days.

## What to do afterwards

- Artifacts signed before the rotation do not verify against the new public
  key. Keep `signing.pub.prev` if you need to verify older files, and pass it
  as the public key to [`verify`](verify.md).
- If this install is enrolled in the dashboard, update the enrolment with the
  new public key; see [dashboard](dashboard.md).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Rotated. |
| 1 | The `cryptography` package is not installed. |
| 2 | No signing key exists yet. Run [`init`](init.md) first. |
