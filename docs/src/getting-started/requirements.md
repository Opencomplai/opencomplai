# Requirements

## For CLI and SDK (local mode)

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | Check with `python3 --version` |
| pip | Latest | Bundled with Python |

Optional but recommended:

- **[uv](https://github.com/astral-sh/uv)** — faster Python package manager used by the monorepo toolchain. It also runs the CLI without installing it: `uvx --from opencomplai==0.20.0 opencomplai --version`.
- **[Git](https://git-scm.com/)** — `opencomplai check` records the current commit in the artifact. Outside a Git repository `commit_ref` reads `unresolved`; the check still runs. Pass `--commit-ref` to set it yourself.

## For the full Docker deployment

| Requirement | Version |
|---|---|
| Docker | 24+ |
| Docker Compose | v2 |
| RAM | 4 GB |
| Disk | 10 GB free |

## For contributors

| Requirement | Version |
|---|---|
| Python | 3.11+ |
| Node.js | 24 LTS |
| pnpm | 9+ |
| uv | Latest |
| Docker | 24+ |
| pre-commit | Latest |

Run `./sync/bootstrap.sh` (macOS/Linux) after cloning to install all dependencies automatically. Windows users should follow the manual steps in [Development Setup](../contributing/development-setup.md).

## Verify your Python version

=== "macOS / Linux"
    ```bash
    python3 --version
    # Python 3.11.x or higher
    ```

=== "Windows (PowerShell)"
    ```powershell
    python --version
    # Python 3.11.x or higher
    ```