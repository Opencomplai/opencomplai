"""
Java and Go import extraction.

``pom.xml``, ``build.gradle`` and ``go.mod`` were the only things read for these
two languages, so a service that imports an AI SDK in source but pins it somewhere
the manifest parsers do not see (a parent pom, a BOM, a vendored module, a
workspace) scanned clean. This reads the ``import`` statements of ``.java`` files
and the ``import`` lines and blocks of ``.go`` files and emits the same
``ImportRef`` the Python and JS/TS extractors do, so the existing detectors and
dictionary treat them alike.

Regexes, not parsers, for the reason given in ``javascript.py``: the input is
untrusted repository content.

An import is kept only when its name matches an SDK or framework token already in
``ai_signals.json`` (``ai_sdks``, ``ml_frameworks``, ``orchestration``,
``agent_frameworks``). The generic scoring words and ``opencv`` of the dictionary
are not applied here: a first-party Java package called ``com.acme.credit`` is far
more common than a first-party Python module of that name, and ``opencv`` alone
maps to biometrics whatever the program does with it.

Call sites follow the Python extractor (every call, by its last name segment: a
method, a function or a constructor), with one limit that Python does not need: a
file yields call sites only when it also holds at least one SDK import as defined
above. Without that, ``getScore()`` in a game and ``creditScore()`` in a ledger
would each become scoring evidence on the default scan path, since the scoring
words are common first-party names in Java and Go. Declarations (a method or
function being defined), keywords, annotations and the contents of strings and
comments are not calls. Beta, heuristic.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from pathlib import Path

from opencomplai_core.models import EvidenceScope
from opencomplai_core.scanner.detectors._signals import match_token_identifier
from opencomplai_core.scanner.feature_types import CallsiteRef, ImportRef

JAVA_GO_LANGUAGES = frozenset({"java", "go"})

_SDK_CATEGORIES = ("ai_sdks", "ml_frameworks", "orchestration", "agent_frameworks")

_JAVA_IMPORT = re.compile(
    r"^[ \t]*import[ \t]+(?:static[ \t]+)?"
    r"([A-Za-z_][\w$]*(?:\.[A-Za-z_][\w$]*)*)(?:\.\*)?[ \t]*;",
    re.MULTILINE,
)

#: `import "mod"`, `import alias "mod"`, `import _ "mod"`, and a line inside
#: `import ( ... )`.
_GO_SPEC = re.compile(r"""^[ \t]*(?:[\w.]+[ \t]+)?["`]([^"`\n]+)["`]""")
_GO_SINGLE = re.compile(r"""^[ \t]*import[ \t]+(?:[\w.]+[ \t]+)?["`]([^"`\n]+)["`]""")
_GO_BLOCK_OPEN = re.compile(r"^[ \t]*import[ \t]*\(")

_LINE_COMMENT = re.compile(r"//[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def _strip_comments(text: str) -> str:
    """Drop comments but keep every newline, so line numbers stay true."""
    text = _BLOCK_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return _LINE_COMMENT.sub("", text)


def _is_sdk(module: str) -> bool:
    return any(match_token_identifier(module, key) for key in _SDK_CATEGORIES)


def parse_java_source(
    text: str, rel_path: str, scope: EvidenceScope
) -> list[ImportRef]:
    cleaned = _strip_comments(text)
    imports: list[ImportRef] = []
    for match in _JAVA_IMPORT.finditer(cleaned):
        module = match.group(1)
        if _is_sdk(module):
            line = cleaned[: match.start()].count("\n") + 1
            imports.append(
                ImportRef(module=module, location=f"{rel_path}:{line}", scope=scope)
            )
    return imports


def parse_go_source(text: str, rel_path: str, scope: EvidenceScope) -> list[ImportRef]:
    imports: list[ImportRef] = []
    in_block = False
    for number, line in enumerate(_strip_comments(text).splitlines(), start=1):
        if in_block:
            if line.strip().startswith(")"):
                in_block = False
                continue
            found = _GO_SPEC.match(line)
        elif _GO_BLOCK_OPEN.match(line):
            in_block = True
            # `import ("a")` on one line has its first spec after the paren.
            found = _GO_SPEC.match(line.split("(", 1)[1])
        else:
            found = _GO_SINGLE.match(line)
        if found and _is_sdk(found.group(1)):
            imports.append(
                ImportRef(
                    module=found.group(1),
                    location=f"{rel_path}:{number}",
                    scope=scope,
                )
            )
    return imports


# Strings, char and rune literals, Go raw strings, Java text blocks and comments, in one
# pass, so a quote inside a comment and a slash pair inside a string cannot confuse each
# other. Every alternative ends at its terminator, at the end of its line (quoted
# literals) or at the end of input, so a run of unterminated openers stays linear.
_NOISE = re.compile(
    r'"""(?:[^"]|"(?!""))*(?:"""|\Z)'
    r'|"(?:\\.|[^"\\\n])*(?:"|$)'
    r"|'(?:\\.|[^'\\\n])*(?:'|$)"
    r"|`[^`]*(?:`|\Z)"
    r"|/\*(?:[^*]|\*(?!/))*(?:\*/|\Z)"
    r"|//[^\n]*",
    re.MULTILINE,
)

_CALL = re.compile(r"(?<![\w$])([A-Za-z_$][\w$]*)\s*\(")
_LAST_WORD = re.compile(r"([\w$]+)\s*$")
#: `func name(` and `func (recv T) name(`: a Go function being declared.
_GO_FUNC_DECL = re.compile(r"\bfunc\s*(?:\([^()\n]*\)\s*)?$")

_JAVA_NOT_CALLS = frozenset(
    "if for while switch catch synchronized return throw new super this try do "
    "else case assert instanceof".split()
)
#: A word before a name that leaves the name a call, not a declared type or modifier.
_JAVA_CALL_PREFIX = frozenset("return new throw else case yield await assert".split())
_GO_NOT_CALLS = frozenset(
    "if for switch select func go defer return range else case "
    "import var const type".split()
)

_WINDOW = 160


def _blank_noise(text: str) -> str:
    return _NOISE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _java_is_call(name: str, before: str) -> bool:
    if name in _JAVA_NOT_CALLS:
        return False
    stripped = before.rstrip()
    if not stripped:
        return True
    last = stripped[-1]
    if last == "@":
        return False  # an annotation
    if last == "]":
        return False  # `int[] name(`: a declaration
    if last == ">":
        return stripped.endswith(("->", ">="))  # `List<T> name(` is a declaration
    word = _LAST_WORD.search(stripped)
    return word.group(1) in _JAVA_CALL_PREFIX if word else True


def _go_is_call(name: str, before: str) -> bool:
    return name not in _GO_NOT_CALLS and not _GO_FUNC_DECL.search(before)


def _parse_calls(
    text: str, rel_path: str, scope: EvidenceScope, is_call
) -> list[CallsiteRef]:
    cleaned = _blank_noise(text)
    newlines = [i for i, ch in enumerate(cleaned) if ch == "\n"]
    calls: list[CallsiteRef] = []
    for match in _CALL.finditer(cleaned):
        name = match.group(1)
        before = cleaned[max(0, match.start() - _WINDOW) : match.start()]
        if is_call(name, before):
            line = bisect_right(newlines, match.start()) + 1
            calls.append(
                CallsiteRef(name=name, location=f"{rel_path}:{line}", scope=scope)
            )
    return calls


def parse_java_calls(
    text: str, rel_path: str, scope: EvidenceScope
) -> list[CallsiteRef]:
    """Method calls and constructor calls, by the last name segment."""
    return _parse_calls(text, rel_path, scope, _java_is_call)


def parse_go_calls(text: str, rel_path: str, scope: EvidenceScope) -> list[CallsiteRef]:
    """Function and method calls, by the last name segment."""
    return _parse_calls(text, rel_path, scope, _go_is_call)


def collect_java_go(entries) -> tuple[list[ImportRef], list[CallsiteRef]]:
    """Extract from every Java and Go entry in an inventory.

    Call sites are read only from a file that has an SDK import (see the module doc).
    """
    imports: list[ImportRef] = []
    callsites: list[CallsiteRef] = []
    for entry in entries:
        if entry.language not in JAVA_GO_LANGUAGES or entry.is_binary:
            continue
        try:
            text = Path(entry.path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        java = entry.language == "java"
        file_imports = (parse_java_source if java else parse_go_source)(
            text, entry.rel_path, entry.scope
        )
        imports.extend(file_imports)
        if file_imports:
            callsites.extend(
                (parse_java_calls if java else parse_go_calls)(
                    text, entry.rel_path, entry.scope
                )
            )
    return imports, callsites


__all__ = [
    "JAVA_GO_LANGUAGES",
    "collect_java_go",
    "parse_go_calls",
    "parse_go_source",
    "parse_java_calls",
    "parse_java_source",
]
