"""sync-oss.sh forwards --force-clean to assemble.sh.

Runs a copy of sync-oss.sh against stub assemble/verify/report scripts that
record their arguments, so nothing real is projected.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SYNC = REPO / "scripts" / "sync-oss.sh"
# Resolve bash once: a bare "bash" can hit the WSL launcher on Windows.
BASH = shutil.which("bash") or "bash"

pytestmark = pytest.mark.skipif(
    not SYNC.exists() or shutil.which("bash") is None or shutil.which("git") is None,
    reason="needs scripts/sync-oss.sh (absent in the public tree), bash and git",
)


def _run(tmp_path: Path, *args: str) -> tuple[subprocess.CompletedProcess[str], str]:
    src = tmp_path / "src"
    (src / "scripts").mkdir(parents=True)
    for name in ("sync-oss.sh", "oss-config.sh"):
        shutil.copyfile(REPO / "scripts" / name, src / "scripts" / name)
    log = tmp_path / "assemble-args.txt"
    stubs = {
        "assemble.sh": f'printf "%s\\n" "$@" > "{log.as_posix()}"\n',
        "verify-oss.sh": "exit 0\n",
        "sync-report.sh": "exit 0\n",
    }
    for name, body in stubs.items():
        (src / "scripts" / name).write_text(
            "#!/usr/bin/env bash\n" + body, encoding="utf-8"
        )
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q", str(src)], check=True, capture_output=True)
    subprocess.run([*git, "add", "."], cwd=src, check=True, capture_output=True)
    subprocess.run(
        [*git, "commit", "-q", "-m", "x"], cwd=src, check=True, capture_output=True
    )
    res = subprocess.run(
        [BASH, "scripts/sync-oss.sh", *args],
        cwd=src,
        capture_output=True,
        text=True,
    )
    return res, log.read_text(encoding="utf-8") if log.exists() else ""


def test_force_clean_is_forwarded_to_assemble(tmp_path: Path) -> None:
    res, seen = _run(tmp_path, "--force-clean", "out", ".")
    assert res.returncode == 0, res.stdout + res.stderr
    assert seen.split() == ["--force-clean", ".", "out"]


def test_no_flag_passes_none(tmp_path: Path) -> None:
    res, seen = _run(tmp_path, "out")
    assert res.returncode == 0, res.stdout + res.stderr
    assert seen.split() == [".", "out"]


def test_flag_alone_is_a_usage_error(tmp_path: Path) -> None:
    res, _ = _run(tmp_path, "--force-clean")
    assert res.returncode == 2
    assert "--force-clean" in res.stderr
