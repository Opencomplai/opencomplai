"""Public-only CHANGELOG [Unreleased] entries survive an OSS sync.

Unit tests call scripts/merge_public_changelog.py directly; one test runs a copy
of assemble.sh against a throwaway source repo and public clone.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"
HELPER = SCRIPTS / "merge_public_changelog.py"
BASH = shutil.which("bash") or "bash"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]

pytestmark = pytest.mark.skipif(
    not HELPER.exists(),
    reason="needs scripts/merge_public_changelog.py (private tooling)",
)

ENT = """# Changelog

---

## [Unreleased]

### Added

- Enterprise feature.

## [1.0.0] - 2026-01-01

- Old thing.
"""

PUBLIC = """# Changelog

---

## [Unreleased]

### Added

- Enterprise feature.
- Public-only addition,
  wrapped over two lines.

### Fixed

- CodeQL bullet.

## [1.0.0] - 2026-01-01

- Old thing.
- Released bullet.
"""


def _merge(projected: str, public: str) -> tuple[str, int]:
    spec = importlib.util.spec_from_file_location("merge_public_changelog", HELPER)
    assert spec is not None
    assert spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.merge(projected, public)


def test_public_only_entries_are_kept_under_their_heading() -> None:
    text, added = _merge(ENT, PUBLIC)
    assert added == 2
    assert text == (
        ENT.replace(
            "- Enterprise feature.\n",
            "- Enterprise feature.\n- Public-only addition,\n  wrapped over two lines.\n"
            "\n### Fixed\n\n- CodeQL bullet.\n",
        )
    )


def test_released_section_bullets_are_not_taken() -> None:
    text, _ = _merge(ENT, PUBLIC)
    assert "Released bullet" not in text


def test_entry_already_in_enterprise_is_not_duplicated() -> None:
    # Enterprise ported the bullet into a release section: not public-only anymore.
    ent = ENT.replace("- Old thing.", "- Old thing.\n- CodeQL bullet.")
    text, added = _merge(ent, PUBLIC)
    assert added == 1
    assert text.count("CodeQL bullet.") == 1


def test_merge_is_idempotent_and_keeps_crlf() -> None:
    first, _ = _merge(ENT.replace("\n", "\r\n"), PUBLIC)
    assert "\r\n" in first
    assert "\n" not in first.replace("\r\n", "")
    again, added = _merge(first, PUBLIC)
    assert added == 0
    assert again == first


def test_empty_enterprise_unreleased_gets_a_new_heading() -> None:
    ent = "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n"
    text, added = _merge(ent, PUBLIC)
    assert added == 3
    assert text.startswith(
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Enterprise"
    )
    assert "\n\n## [1.0.0]" in text


@pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("git") is None,
    reason="needs bash and git",
)
def test_assemble_keeps_public_only_changelog_entries(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "scripts").mkdir(parents=True)
    for name in ("assemble.sh", "oss-config.sh", "merge_public_changelog.py"):
        shutil.copyfile(SCRIPTS / name, src / "scripts" / name)
    (src / "CHANGELOG.md").write_text(ENT, encoding="utf-8")
    (src / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    out = tmp_path / "out"
    for repo, text in ((src, None), (out, PUBLIC)):
        repo.mkdir(exist_ok=True)
        subprocess.run([*GIT, "init", "-q", str(repo)], check=True, capture_output=True)
        if text is not None:
            (repo / "CHANGELOG.md").write_text(text, encoding="utf-8")
            (repo / ".gitattributes").write_text("* -text\n", encoding="utf-8")
        subprocess.run([*GIT, "add", "."], cwd=repo, check=True, capture_output=True)
        subprocess.run(
            [*GIT, "commit", "-q", "-m", "x"], cwd=repo, check=True, capture_output=True
        )
    res = subprocess.run(
        [BASH, "scripts/assemble.sh", src.as_posix(), out.as_posix()],
        cwd=src,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHON": sys.executable},
    )
    assert res.returncode == 0, res.stdout + res.stderr
    got = (out / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "- CodeQL bullet." in got
    assert "- Public-only addition," in got
    assert got.count("- Enterprise feature.") == 1
