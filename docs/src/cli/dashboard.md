# dashboard

Manage enrollment in the Opencomplai Premium Dashboard.

For a **local** scan UI on your laptop (no SaaS), see [`opencomplai serve`](serve.md).

## Subcommands

| Subcommand | Description |
|---|---|
| `dashboard enroll` | Enroll this install in the Premium Dashboard. Hidden from `--help`; it needs a one-time bootstrap token, which most installs never have. |
| `dashboard withdraw` | Remove dashboard enrollment for this install. |

`dashboard enroll` does not appear in `opencomplai dashboard --help` (only `withdraw` does) but it
works when called by name. Publishing a signed artifact does not need it: set `OPENCOMPLAI_API_KEY` and
`OPENCOMPLAI_DASHBOARD_URL` and use [`push`](push.md).

---

## dashboard enroll

=== "macOS / Linux"
    ```bash
    opencomplai dashboard enroll --tenant <id> --token <token> [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai dashboard enroll --tenant <id> --token <token> [OPTIONS]
    ```

Opts an OSS install into the Premium Dashboard by:

1. Validating the one-time bootstrap token against the dashboard's enrollment API.
2. Registering the install's Ed25519 public signing key with the tenant.
3. Writing an `EgressConsent` (`consent_scope=dashboard_metadata`) to the local immutable ledger.
4. Adding the dashboard endpoint to `~/.opencomplai/egress_allowlist.json`.
5. Printing the dashboard URL and an audit-event hash the operator can independently verify.

**Prerequisites:** run `opencomplai init` first so `~/.opencomplai/signing.pub` exists.

### Options

| Option | Default | Description |
|---|---|---|
| `--tenant` | *(required)* | Tenant ID from the dashboard signup page. |
| `--token` | *(required)* | One-time bootstrap token generated in the dashboard. Tokens are single-use; a second use returns `TOKEN_CONSUMED`. |
| `--dashboard-url` | *(unset)* | Dashboard base URL. Defaults to `OPENCOMPLAI_DASHBOARD_URL` env var. |

### Environment variables

| Variable | Description |
|---|---|
| `OPENCOMPLAI_DASHBOARD_URL` | Dashboard base URL (e.g. `https://app.opencomplai.com`). Used when `--dashboard-url` is not passed. |

### Example

=== "macOS / Linux"
    ```bash
    opencomplai dashboard enroll \
      --tenant "t_abc123" \
      --token  "bt_xyz789" \
      --dashboard-url "https://app.opencomplai.com"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai dashboard enroll --tenant "t_abc123" --token "bt_xyz789" --dashboard-url "https://app.opencomplai.com"
    ```

**Output:**

```text
Enrollment successful.
  tenant_id:        t_abc123
  install_id:       a1b2c3d4-...
  audit_event_hash: sha256:7f3e...

Dashboard: https://app.opencomplai.com

Next step: run opencomplai check --sign to emit your first signed artifact.
```

### Idempotency

Re-running `enroll` with the same tenant and install returns the existing enrollment without emitting a new ledger event.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Enrolled successfully (or already enrolled). |
| 2 | `install_id` or `signing.pub` not found — run `opencomplai init` first. Dashboard URL not set. |
| 3 | Dashboard API unreachable, token already consumed (`TOKEN_CONSUMED`), or enrollment rejected. |

---

## dashboard withdraw

=== "macOS / Linux"
    ```bash
    opencomplai dashboard withdraw --tenant <id> [OPTIONS]
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai dashboard withdraw --tenant <id> [OPTIONS]
    ```

Withdraws this install. It always clears local state: it writes a `consent_revoked` ledger event and
removes the egress allowlist entry in the same run. It also tells the dashboard, but only when a bearer
token can be produced for the request (`OPENCOMPLAI_AUTH_TOKEN`, or the client credentials saved by
`enroll` plus `OPENCOMPLAI_TOKEN_ENDPOINT`) and `--local-only` is not given. Without a token the remote
call is skipped, and the remote consent must be revoked in the dashboard itself.

### Options

| Option | Default | Description |
|---|---|---|
| `--tenant` | *(required)* | Tenant ID to withdraw from. |
| `--dashboard-url` | *(unset)* | Dashboard base URL. Used to notify the dashboard of withdrawal (best-effort; failure is non-fatal). |
| `--local-only` | off | Clear local state only: never send the remote withdraw request, even when a token is available. The `consent_revoked` ledger event and the allowlist removal still run, and the remote consent must then be revoked from the dashboard |

### Example

=== "macOS / Linux"
    ```bash
    opencomplai dashboard withdraw \
      --tenant "t_abc123"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai dashboard withdraw --tenant "t_abc123"
    ```

**Output.** One of these, depending on what happened:

```text
Withdrawal complete. Egress allowlist entry removed for tenant t_abc123.
```

when the dashboard was notified;

```text
Local state cleared. Remote egress consent must be revoked from the dashboard (Projects → Archive project).
```

when the remote call was skipped (no token, `--local-only`, or no dashboard URL); and

```text
Local withdrawal complete — egress allowlist entry removed for tenant t_abc123, but the dashboard was not notified (see error above). Server-side egress consent likely remains active.
```

when a token was available but the dashboard rejected the request or could not be reached. In that
case an error or warning line is printed first.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Local state cleared, whether or not the dashboard was notified (a failed notification is non-fatal and is printed). |
| 2 | `install_id` not found — run `opencomplai init` first. |
