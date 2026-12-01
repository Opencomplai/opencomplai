<#
.SYNOPSIS
Install the opencomplai CLI as an isolated tool, with uv or pipx.

.DESCRIPTION
Uses `uv tool install` when uv is on PATH, otherwise `pipx install`. It does not
install uv or pipx and does not edit PATH or the registry. Only PyPI is contacted.

.PARAMETER Version
Version to install. Defaults to $env:OPENCOMPLAI_VERSION, then to the version this
script was released with. Use "latest" for the newest release.
#>
[CmdletBinding()]
param(
    [string]$Version
)

$ErrorActionPreference = 'Stop'

# The release workflow replaces the placeholder with the released version. An
# unrendered copy (the placeholder still in place) installs the latest release.
$DefaultVersion = '@VERSION@'
if ($DefaultVersion.StartsWith('@')) { $DefaultVersion = '' }
if (-not $Version) { $Version = if ($env:OPENCOMPLAI_VERSION) { $env:OPENCOMPLAI_VERSION } else { $DefaultVersion } }
if ($Version -eq 'latest') { $Version = '' }

$Spec = if ($Version) { "opencomplai==$Version" } else { 'opencomplai' }

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host "Installing $Spec with uv"
    uv tool install --force --python '>=3.11' $Spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "If 'opencomplai' is not found, run: uv tool update-shell"
}
elseif (Get-Command pipx -ErrorAction SilentlyContinue) {
    Write-Host "Installing $Spec with pipx"
    pipx install --force $Spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "If 'opencomplai' is not found, run: pipx ensurepath"
}
else {
    Write-Error "install.ps1: neither uv nor pipx is installed. Install one first: https://docs.astral.sh/uv/ or https://pipx.pypa.io/"
    exit 1
}

Write-Host 'Done. Try: opencomplai --version'
