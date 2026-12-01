# Packaging

Files attached to a release so people can install `opencomplai` without
knowing PyPI details. Nothing here is submitted to a package manager.

| Path | What it is |
|---|---|
| `install/install.sh` | macOS and Linux. `uv tool install`, or `pipx install` when uv is absent. |
| `install/install.ps1` | Windows. Same logic. |
| `launcher/opencomplai.cmd` | One-line launcher (`uv tool run`) that the winget zip wraps. |
| `scoop/opencomplai.json.tmpl` | Scoop manifest template. |
| `winget/*.yaml.tmpl` | winget manifest templates (version, installer, locale). |
| `homebrew/` | Homebrew formula template, see its own README. |

The templates hold `@VERSION@` and hash placeholders. `python packaging/render.py
X.Y.Z out-dir` fills them and writes the attachable files plus the rendered
manifests. The release workflow runs it and keeps the result as the
`release-install-files` artifact; a maintainer attaches the three files to the
GitHub Release.

The scripts pin the released version when rendered. An unrendered copy installs the
latest release, and `OPENCOMPLAI_VERSION=<x.y.z|latest>` overrides either.

## Not done

- No standalone binaries (PyInstaller, Nuitka or similar). Both package-manager
  routes above depend on uv and install the PyPI release, so a machine without uv
  needs it first.
- The Scoop and winget manifests are not submitted or tested against a real
  bucket or the winget-pkgs validator.
