#!/usr/bin/env sh
# Install the opencomplai CLI as an isolated tool, with uv or pipx.
#
#   sh install.sh                 # install the version this script was released with
#   OPENCOMPLAI_VERSION=0.18.1 sh install.sh
#   OPENCOMPLAI_VERSION=latest sh install.sh
#
# Uses `uv tool install` when uv is on PATH, otherwise `pipx install`. It does
# not install uv or pipx, edit shell rc files or need elevated rights. Only PyPI
# is contacted.
set -eu

# The release workflow replaces the placeholder with the released version. An
# unrendered copy (the placeholder still in place) installs the latest release.
DEFAULT_VERSION="@VERSION@"
case "$DEFAULT_VERSION" in @*) DEFAULT_VERSION="" ;; esac
VERSION="${OPENCOMPLAI_VERSION:-$DEFAULT_VERSION}"
[ "$VERSION" = "latest" ] && VERSION=""

SPEC="opencomplai"
[ -n "$VERSION" ] && SPEC="opencomplai==$VERSION"

if command -v uv >/dev/null 2>&1; then
  echo "Installing $SPEC with uv"
  uv tool install --force --python ">=3.11" "$SPEC"
  echo "If 'opencomplai' is not found, run: uv tool update-shell"
elif command -v pipx >/dev/null 2>&1; then
  echo "Installing $SPEC with pipx"
  pipx install --force "$SPEC"
  echo "If 'opencomplai' is not found, run: pipx ensurepath"
else
  echo "install.sh: neither uv nor pipx is installed." >&2
  echo "Install one first: https://docs.astral.sh/uv/ or https://pipx.pypa.io/" >&2
  exit 1
fi

echo "Done. Try: opencomplai --version"
