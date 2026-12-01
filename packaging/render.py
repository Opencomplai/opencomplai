#!/usr/bin/env python3
"""Fill the version and hash placeholders in the packaging templates.

    python packaging/render.py 0.18.0 out-dir

Writes into out-dir the files to attach to the GitHub Release (install.sh,
install.ps1, opencomplai-<version>-windows.zip) and the Scoop and winget
manifests that point at them. Nothing is uploaded or submitted anywhere.
Standard library only.
"""

from __future__ import annotations

import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION_RE = re.compile(r"\d+\.\d+\.\d+")
WINGET_ID = "Opencomplai.Opencomplai"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def fill(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    left = re.findall(r"@[A-Z0-9_]+@", text)
    if left:
        raise SystemExit(f"unfilled placeholders: {sorted(set(left))}")
    return text


def launcher_zip(version: str) -> bytes:
    """A zip holding only opencomplai.cmd; fixed timestamps keep it reproducible."""
    cmd = fill(
        (HERE / "launcher" / "opencomplai.cmd").read_text("utf-8"), {"VERSION": version}
    )
    info = zipfile.ZipInfo("opencomplai.cmd", date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(info, cmd.replace("\r\n", "\n").replace("\n", "\r\n"))
    return buf.getvalue()


def render(version: str, out: Path) -> None:
    if not VERSION_RE.fullmatch(version):
        raise SystemExit(f"version must look like 1.2.3, got {version!r}")
    out.mkdir(parents=True, exist_ok=True)

    sh = fill(
        (HERE / "install" / "install.sh").read_text("utf-8"), {"VERSION": version}
    )
    ps1 = fill(
        (HERE / "install" / "install.ps1").read_text("utf-8"), {"VERSION": version}
    )
    zbytes = launcher_zip(version)
    (out / "install.sh").write_bytes(sh.encode("utf-8"))
    ps1_bytes = ps1.encode("utf-8")
    (out / "install.ps1").write_bytes(ps1_bytes)
    (out / f"opencomplai-{version}-windows.zip").write_bytes(zbytes)

    values = {
        "VERSION": version,
        "INSTALL_PS1_SHA256": sha256(ps1_bytes),
        "LAUNCHER_ZIP_SHA256": sha256(zbytes),
    }
    scoop = fill((HERE / "scoop" / "opencomplai.json.tmpl").read_text("utf-8"), values)
    (out / "scoop").mkdir(exist_ok=True)
    (out / "scoop" / "opencomplai.json").write_text(scoop, "utf-8", newline="\n")

    wdir = out / "winget" / "manifests" / "o" / "Opencomplai" / "Opencomplai" / version
    wdir.mkdir(parents=True, exist_ok=True)
    for tmpl in sorted((HERE / "winget").glob("*.yaml.tmpl")):
        name = tmpl.name.removesuffix(".tmpl")
        (wdir / name).write_text(
            fill(tmpl.read_text("utf-8"), values), "utf-8", newline="\n"
        )


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    render(argv[1], Path(argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
