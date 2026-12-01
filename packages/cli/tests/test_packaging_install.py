"""packaging/render.py fills every placeholder, and the install scripts are sound."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packaging"
RENDER = PKG / "render.py"

pytestmark = pytest.mark.skipif(not RENDER.is_file(), reason="no packaging/ tree")


def _render_module():
    spec = importlib.util.spec_from_file_location("pkg_render", RENDER)
    assert spec is not None
    assert spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def out(tmp_path: Path) -> Path:
    _render_module().render("9.8.7", tmp_path / "out")
    return tmp_path / "out"


def test_no_placeholder_left_and_hashes_match(out: Path) -> None:
    for path in out.rglob("*"):
        if path.is_file() and path.suffix != ".zip":
            assert not re.search(r"@[A-Z0-9_]+@", path.read_text("utf-8")), path
    ps1 = (out / "install.ps1").read_bytes()
    zbytes = (out / "opencomplai-9.8.7-windows.zip").read_bytes()
    scoop = json.loads((out / "scoop" / "opencomplai.json").read_text("utf-8"))
    assert scoop["version"] == "9.8.7"
    assert scoop["hash"] == hashlib.sha256(ps1).hexdigest().upper()
    wdir = out / "winget/manifests/o/Opencomplai/Opencomplai/9.8.7"
    installer = yaml.safe_load(
        (wdir / "Opencomplai.Opencomplai.installer.yaml").read_text("utf-8")
    )
    assert installer["Installers"][0]["InstallerSha256"] == (
        hashlib.sha256(zbytes).hexdigest().upper()
    )
    assert installer["PackageVersion"] == "9.8.7"
    assert len(list(wdir.glob("*.yaml"))) == 3


def test_launcher_zip_pins_the_version_and_is_reproducible(tmp_path: Path) -> None:
    mod = _render_module()
    assert mod.launcher_zip("9.8.7") == mod.launcher_zip("9.8.7")
    import io

    with zipfile.ZipFile(io.BytesIO(mod.launcher_zip("9.8.7"))) as zf:
        assert zf.namelist() == ["opencomplai.cmd"]
        assert b"opencomplai==9.8.7" in zf.read("opencomplai.cmd")


def test_render_rejects_a_bad_version(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        _render_module().render("v1.2", tmp_path / "x")


def test_install_scripts_make_no_other_network_calls_and_use_no_sudo() -> None:
    for name in ("install.sh", "install.ps1"):
        text = (PKG / "install" / name).read_text("utf-8")
        assert not re.search(r"curl|wget|Invoke-WebRequest|iwr|sudo", text), name


@pytest.mark.skipif(shutil.which("sh") is None, reason="needs sh")
def test_install_sh_parses_and_fails_clearly_without_uv_or_pipx(out: Path) -> None:
    script = out / "install.sh"
    sh = shutil.which("sh") or "sh"
    assert subprocess.run([sh, "-n", str(script)]).returncode == 0
    # An empty PATH holds neither uv nor pipx (and no `command` lookup succeeds).
    res = subprocess.run(
        [sh, str(script)],
        env={"PATH": str(out / "nowhere")},
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "neither uv nor pipx" in res.stderr
