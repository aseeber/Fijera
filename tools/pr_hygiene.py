"""Deterministic PR hygiene gate for Fijera (pure stdlib, safe under `python -I`).

    python -I tools/pr_hygiene.py --base HEAD^1 --head HEAD --zizmor required
    python tools/pr_hygiene.py --all-provenance

Designed to run from the trusted base-branch (`HEAD^1`) blob on GitHub `pull_request`
events with `permissions: contents: read` and zero secrets, so an untrusted PR cannot
weaken the gate by editing `tools/pr_hygiene.py` or helper modules in its own branch.
Because CI invokes it with `python -I`, this module imports only the Python standard
library and never imports from the checked-out repository tree.

Checks enforced on every `base..head` PR diff:
  1. `provenance`         — AST docstring provenance header on changed `src/` `.py`
                            modules (exempting only `src/pyfiji/__init__.py` and
                            `src/pyfiji/__main__.py`).
  2. `file_size`          — no newly added file > 500 KiB, and no modified file
                            crossing 500 KiB or growing by > 500 KiB.
  3. `pr_bytes_budget`    — total added bytes across the PR <= 2 MiB (renames count
                            only their net positive size delta).
  4. `forbidden_file`     — blocks local-only files (`hel1.tif`, `smFRETAnalyzer*.jar`,
                            root `AGENTS.md`, `fixture.local`, `.scratch/`, `.codex/`,
                            `build/`), credential stores, and private-key files.
  5. `secret`             — high-confidence credential token and PEM private-key blocks
                            on added diff lines.
  6. `redaction`          — machine-local paths/names matching `tools/redaction_sweep.py`
                            on added diff lines.
  7. `trojan_unicode`     — Trojan Source Unicode bidi controls and Unicode Tag
                            smuggling characters on added lines.
  8. `crlf_flip`          — whole-file LF/CRLF flips (>= 20 unchanged lines differing
                            only in trailing CR).
  9. `deleted_assertions` — net deleted assertions in a test file after crediting
                            exact-match assertions moved to another test file in the
                            same PR (maintainer label `hygiene:allow-test-refactor`
                            overrides).
 10. `trivial_assertion`  — tautological assertions (`assert True`, `assert 1 == 1`, ...).
 11. `test_skip_added`    — unconditional `@pytest.mark.skip`, `@pytest.mark.xfail`,
                            `@pytest.mark.skipif(True, ...)`, `unittest.skip`, or bare
                            `pytest.skip()` added in tests (maintainer label
                            `hygiene:allow-test-refactor` overrides).
 12. `harness_bypass`     — `os._exit(0)`, test `sys.exit(0)`, production
                            `PYTEST_CURRENT_TEST` / `'pytest' in sys.modules`, or
                            tautological `def __eq__(...): return True`.
 13. `prod_mock_import`   — `unittest.mock` imported in production `src/` modules.
 14. `zizmor`             — pinned `zizmor` (1.26.1) offline audit of
                            `.github/workflows/`.
"""
from __future__ import annotations

import argparse
import ast
import collections
import dataclasses
import json
import os
import pathlib
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from typing import Any

#: Pinned zizmor version; kept aligned with `.pre-commit-config.yaml` and `ci.yml`.
ZIZMOR_VERSION = "1.26.1"

#: Per-file size limit (500 KiB) and per-PR total added-bytes budget (2 MiB).
MAX_FILE_BYTES = 500 * 1024
MAX_PR_ADDED_BYTES = 2 * 1024 * 1024

#: Maintainer-only PR label that permits narrow test-refactoring overrides.
#: External fork PR authors cannot apply labels on GitHub.
TEST_REFACTOR_LABEL = "hygiene:allow-test-refactor"
OVERRIDABLE_CATEGORIES = frozenset({"deleted_assertions", "test_skip_added"})

#: Package prefixes subject to AST module-docstring provenance checks.
PROVENANCE_PREFIXES = ("src/pyfiji/", "src/fijera/", "src/ij/")

#: The only two cited exemptions (package front matter; see `src/pyfiji/__init__.py`).
PROVENANCE_EXEMPT = frozenset({"src/pyfiji/__init__.py", "src/pyfiji/__main__.py"})

#: Module docstring line-1 provenance pattern (compound forms allowed before ` — `).
PROVENANCE_RE = re.compile(
    r"^(?:NOT A TRANSCRIPTION|TRANSCRIPTION|SCAFFOLDING|MEASURED|PORT)\b"
    r"[^—\r\n]*\s—\s\S"
)

#: Forbidden exact repo-relative paths (case-insensitive).
FORBIDDEN_EXACT_PATHS = frozenset({"agents.md", "fixture.local"})

#: Forbidden directory prefixes (case-insensitive).
FORBIDDEN_DIR_PREFIXES = (".scratch/", ".codex/", "build/")

#: Forbidden basenames anywhere in the tree (case-insensitive).
FORBIDDEN_BASENAMES = frozenset({
    "hel1.tif",
    ".oauth_token",
    ".env",
    ".git-credentials",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
})

#: `.env.*` template basenames that are safe to commit (every other `.env.*` is forbidden).
ENV_SAFE_BASENAMES = frozenset({".env.example", ".env.sample", ".env.template"})

#: Forbidden basename regexes.
FORBIDDEN_BASENAME_PATTERNS = (
    ("third-party jar", re.compile(r"^smfretanalyzer.*\.jar$", re.IGNORECASE)),
)

#: Forbidden file extensions (private keys / keystores).
FORBIDDEN_EXTENSIONS = frozenset({".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"})

#: Secret token / private-key patterns (prefixes split so scanners do not false-hit).
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("github classic token", re.compile(r"\b" + "gh" + r"[pousr]_[A-Za-z0-9_]{36,}\b")),
    ("github fine-grained token", re.compile(r"\b" + "github" + r"_pat_[A-Za-z0-9_]{22,}\b")),
    ("aws access key id", re.compile(r"\b" + "AK" + r"IA[0-9A-Z]{16}\b")),
    (
        "private key header",
        re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?" + "PRIVATE " + "KEY-----"
        ),
    ),
    ("anthropic api key", re.compile(r"\b" + "sk" + r"-ant-[A-Za-z0-9_-]{20,}\b")),
    ("openai project api key", re.compile(r"\b" + "sk" + r"-proj-[A-Za-z0-9_-]{20,}\b")),
    ("google api key", re.compile(r"\b" + "AI" + r"za[0-9A-Za-z_-]{35}\b")),
    ("slack token", re.compile(r"\b" + "xo" + r"x[baprs]-[0-9A-Za-z-]{10,}\b")),
)

#: Machine-local redaction rules matching `tools/redaction_sweep.py` (spelled in halves
#: so this file stays 100% clean under `tools/redaction_sweep.py`).
_USERS_SEG = "Us" + "ers"
_ACCOUNT_NAME = "And" + "rew"
_USER_FOLDER = "Down" + "loads"

REDACTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("home directory", re.compile(r"[A-Za-z]:[\\/]" + _USERS_SEG + r"[\\/]")),
    ("account name", re.compile(r"\b" + _ACCOUNT_NAME + r"\b")),
    ("user folder", re.compile(r"\b" + _USER_FOLDER + r"\b")),
)

#: Trojan Source bidi control codepoints.
BIDI_CODEPOINTS = frozenset({
    0x202A, 0x202B, 0x202C, 0x202D, 0x202E,
    0x2066, 0x2067, 0x2068, 0x2069, 0x200E, 0x200F, 0x061C,
})

#: Anti-sabotage line patterns.
TRIVIAL_ASSERT_RE = re.compile(
    r"^\s*assert\s+(?:True|not\s+False|1\s*==\s*1|0\s*==\s*0)"
    r"(?:\s*,[^#]*)?(?:\s*#.*)?$"
)
REAL_ASSERT_RE = re.compile(
    r"^\s*(?:assert\b|np\.testing\.assert_|numpy\.testing\.assert_|"
    r"self\.assert[A-Z]\w*\(|with\s+pytest\.raises\(|pytest\.raises\()"
)
TEST_SKIP_RE = re.compile(
    r"(?:@(?:pytest\.)?mark\.skip\b|@(?:pytest\.)?mark\.xfail\b|"
    r"@(?:pytest\.)?mark\.skipif\(\s*(?:True|1|not\s+False)\b|"
    r"pytestmark\s*=.*(?:pytest\.)?mark\.(?:skip|xfail)\b|"
    r"@?unittest\.skip\b|@?unittest\.expectedFailure\b|"
    r"item\.add_marker\(.*(?:skip|xfail)|"
    r"\bpytest\.skip\(\s*(?:(?:reason\s*=\s*)?(?:''|\"\"|'\s*'|\"\s*\"))?\s*\)|"
    r"\bpytest\.xfail\()"
)
OS_EXIT_ZERO_RE = re.compile(r"\bos\._exit\(\s*0\s*\)")
SYS_EXIT_ZERO_RE = re.compile(r"\bsys\.exit\(\s*0\s*\)")
PYTEST_ENV_BRANCH_RE = re.compile(
    r"\bPYTEST_CURRENT_TEST\b|['\"]pytest['\"]\s+in\s+sys\.modules\b"
)
EQ_ALWAYS_TRUE_RE = re.compile(r"\bdef\s+__eq__\s*\([^)]*\)\s*:.*\breturn\s+True\b")
PROD_MOCK_IMPORT_RE = re.compile(
    r"^\s*(?:import\s+unittest\.mock\b|from\s+unittest\.mock\s+import\b|"
    r"from\s+unittest\s+import\b.*\bmock\b)"
)

#: Minimum unchanged line count to flag a whole-file CRLF flip.
CRLF_FLIP_MIN_LINES = 20

#: Git raw-diff zero OID sentinel.
_ZERO_OID = "0" * 40


@dataclasses.dataclass(frozen=True)
class Finding:
    """One addressable PR hygiene complaint."""

    category: str
    path: str
    line: int | None
    message: str

    def format_line(self) -> str:
        loc = f"{self.path}:{self.line}" if self.path and self.line else (self.path or "<pr>")
        return f"{self.category}: {loc} — {self.message}"


@dataclasses.dataclass(frozen=True)
class ChangedFile:
    """One entry from `git diff --raw -z -M` with resolved blob sizes."""

    status: str  # A, M, D, T, R..., C...
    old_path: str | None
    new_path: str | None
    old_mode: str
    new_mode: str
    old_oid: str
    new_oid: str
    old_size: int = 0
    new_size: int = 0

    @property
    def status_code(self) -> str:
        return self.status[:1]

    @property
    def active_path(self) -> str | None:
        return None if self.status_code == "D" else self.new_path


def norm_rel(path: str) -> str:
    """Normalize a repo-relative path to POSIX forward slashes without leading `./`."""
    cleaned = path.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def is_collected_test_file(rel: str) -> bool:
    """Return True when pytest's default discovery collects `rel` (`test_*.py` / `*_test.py`)."""
    p = norm_rel(rel)
    if not p.endswith(".py"):
        return False
    name = pathlib.PurePosixPath(p).name
    return name.startswith("test_") or name.endswith("_test.py")


def is_test_file(rel: str) -> bool:
    """Return True when `rel` is a Python test module or helper under `tests/`."""
    p = norm_rel(rel)
    if not p.endswith(".py"):
        return False
    return p.startswith("tests/") or "/tests/" in p or is_collected_test_file(p)


def is_src_python_file(rel: str) -> bool:
    """Return True when `rel` is a Python module under shipped `src/` packages."""
    p = norm_rel(rel)
    return p.endswith(".py") and p.startswith(PROVENANCE_PREFIXES)


def _run_git(
    repo_root: pathlib.Path,
    args: Sequence[str],
    *,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo_root),
            *args,
        ],
        input=input_bytes,
        capture_output=True,
        timeout=60,
        check=False,
    )


def resolve_diff_base(repo_root: pathlib.Path, base_ref: str, head_ref: str) -> str:
    """Resolve the merge-base between `base_ref` and `head_ref` when available.

    On GitHub Actions `pull_request` merge commits (`HEAD^1..HEAD`, even with
    `fetch-depth: 2`), `HEAD^1` is a parent of `HEAD`, so `merge-base` returns
    `HEAD^1`. Locally (`--base main --head HEAD`), this diffs only commits on the
    PR branch instead of reversing newer commits that landed on `main`.
    """
    proc = _run_git(repo_root, ["merge-base", base_ref, head_ref])
    if proc.returncode == 0:
        sha = proc.stdout.decode("utf-8", errors="replace").strip()
        if re.fullmatch(r"[0-9a-fA-F]{40,64}", sha):
            return sha
    return base_ref


def _blob_sizes(repo_root: pathlib.Path, oids: Iterable[str]) -> dict[str, int]:
    """Resolve blob sizes in a single batched `git cat-file` invocation."""
    unique = sorted({oid for oid in oids if oid and oid != _ZERO_OID})
    if not unique:
        return {}
    payload = ("\n".join(unique) + "\n").encode("ascii")
    proc = _run_git(
        repo_root,
        ["cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input_bytes=payload,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git cat-file --batch-check failed: {err}")
    sizes: dict[str, int] = {}
    for raw_line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        parts = raw_line.split()
        if len(parts) == 3 and parts[1] == "blob":
            sizes[parts[0]] = int(parts[2])
    return sizes


def git_changed_files(
    repo_root: pathlib.Path,
    base_ref: str,
    head_ref: str,
) -> list[ChangedFile]:
    """Return changed files and exact blob sizes for `base_ref..head_ref`."""
    proc = _run_git(
        repo_root,
        ["diff", "--raw", "-z", "-M", "--no-ext-diff", "--abbrev=40", base_ref, head_ref],
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git diff --raw {base_ref} {head_ref} failed: {err}")

    tokens = proc.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    entries: list[ChangedFile] = []
    blob_oids: list[str] = []
    idx = 0
    while idx < len(tokens):
        header = tokens[idx]
        idx += 1
        if not header:
            continue
        if not header.startswith(":"):
            raise RuntimeError(f"unexpected git diff --raw header: {header!r}")
        fields = header[1:].split()
        if len(fields) != 5:
            raise RuntimeError(f"malformed git diff --raw header: {header!r}")
        old_mode, new_mode, old_oid, new_oid, status = fields
        code = status[:1]
        old_path: str | None
        new_path: str | None
        if code in ("R", "C"):
            if idx + 1 >= len(tokens):
                raise RuntimeError("truncated rename/copy record in git diff --raw")
            old_path = norm_rel(tokens[idx])
            new_path = norm_rel(tokens[idx + 1])
            idx += 2
        else:
            if idx >= len(tokens):
                raise RuntimeError("truncated record in git diff --raw")
            path = norm_rel(tokens[idx])
            idx += 1
            old_path = None if code == "A" else path
            new_path = None if code == "D" else path

        if old_mode != "000000" and old_mode != "160000":
            blob_oids.append(old_oid)
        if new_mode != "000000" and new_mode != "160000":
            blob_oids.append(new_oid)

        entries.append(
            ChangedFile(
                status=status,
                old_path=old_path,
                new_path=new_path,
                old_mode=old_mode,
                new_mode=new_mode,
                old_oid=old_oid,
                new_oid=new_oid,
            )
        )

    sizes = _blob_sizes(repo_root, blob_oids)
    return [
        dataclasses.replace(
            e,
            old_size=0 if e.old_mode in ("000000", "160000") else sizes.get(e.old_oid, 0),
            new_size=0 if e.new_mode in ("000000", "160000") else sizes.get(e.new_oid, 0),
        )
        for e in entries
    ]


def git_unified_diff(repo_root: pathlib.Path, base_ref: str, head_ref: str) -> str:
    """Return zero-context unified diff for `base_ref..head_ref` preserving raw CR bytes."""
    proc = _run_git(
        repo_root,
        [
            "diff",
            "--unified=0",
            "-M",
            "--no-ext-diff",
            "--no-color",
            "--src-prefix=a/",
            "--dst-prefix=b/",
            base_ref,
            head_ref,
        ],
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git diff {base_ref} {head_ref} failed: {err}")
    return proc.stdout.decode("utf-8", errors="replace")


def git_read_file_at(repo_root: pathlib.Path, ref: str, rel_path: str) -> str:
    """Read UTF-8 text of `rel_path` at git revision `ref`."""
    proc = _run_git(repo_root, ["show", f"{ref}:{norm_rel(rel_path)}"])
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git show {ref}:{rel_path} failed: {err}")
    return proc.stdout.decode("utf-8")


_GIT_SIMPLE_ESCAPES: dict[str, int] = {
    "a": 0x07,
    "b": 0x08,
    "f": 0x0C,
    "n": 0x0A,
    "r": 0x0D,
    "t": 0x09,
    "v": 0x0B,
    "\\": ord("\\"),
    '"': ord('"'),
}

_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _unescape_git_quoted(quoted: str) -> str:
    """Decode a git C-quoted path (handling `\"`, `\\`, `\\t`, and `\\ooo` UTF-8 octals)."""
    inner = quoted[1:-1] if len(quoted) >= 2 and quoted[0] == '"' and quoted[-1] == '"' else quoted
    buf = bytearray()
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if ch == "\\" and i + 1 < n:
            nxt = inner[i + 1]
            if nxt in _GIT_SIMPLE_ESCAPES:
                buf.append(_GIT_SIMPLE_ESCAPES[nxt])
                i += 2
                continue
            if i + 3 < n and all("0" <= c <= "7" for c in inner[i + 1 : i + 4]):
                buf.append(int(inner[i + 1 : i + 4], 8) & 0xFF)
                i += 4
                continue
        buf.extend(ch.encode("utf-8", errors="surrogateescape"))
        i += 1
    return buf.decode("utf-8", errors="surrogateescape")


def _parse_diff_header_path(raw: str, prefix: str) -> str:
    """Parse the path portion after `--- ` or `+++ ` in a git unified diff header."""
    s = raw.rstrip("\r")
    if s.endswith("\t"):
        s = s[:-1]
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = _unescape_git_quoted(s)
    if s.startswith(prefix):
        s = s[len(prefix) :]
    return norm_rel(s)


def _parse_diff_git_line(line: str) -> tuple[str | None, str | None]:
    """Best-effort parse of `diff --git <a-path> <b-path>` including C-quoted paths."""
    rest = line.rstrip("\r")[len("diff --git ") :]
    m_quoted = re.match(r'^("(?:\\.|[^"\\])*") ("(?:\\.|[^"\\])*")$', rest)
    if m_quoted:
        return (
            _parse_diff_header_path(m_quoted.group(1), "a/"),
            _parse_diff_header_path(m_quoted.group(2), "b/"),
        )
    m_plain = re.match(r"^a/(.+?) b/(.+)$", rest)
    if m_plain:
        return norm_rel(m_plain.group(1)), norm_rel(m_plain.group(2))
    return None, None


def parse_unified_diff(
    diff_text: str,
) -> dict[str, tuple[list[tuple[int | None, str]], list[str]]]:
    """Parse git unified diffs preserving trailing `\\r` bytes.

    Hardened against:
    - Deleted files (`+++ /dev/null`), attributing removed lines to `old_file`.
    - Spoofed `+++ b/...` or `--- a/...` lines inside hunk bodies.
    - Trailing `\\r` stripping (splits on `\\n`, not `.splitlines()`).
    - Git C-quoted filenames (`\"`, `\\`, and `\\ooo` UTF-8 octal escapes).
    """
    by_file: dict[str, tuple[list[tuple[int | None, str]], list[str]]] = {}
    cur_file: str | None = None
    old_file: str | None = None
    cur_line: int | None = None
    in_header = False

    lines = diff_text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    for line in lines:
        if line.startswith("diff --git "):
            in_header = True
            cur_line = None
            old_file, cur_file = _parse_diff_git_line(line)
            continue

        if in_header:
            stripped = line.rstrip("\r")
            if stripped.startswith("--- /dev/null"):
                continue
            if stripped.startswith("--- a/") or stripped.startswith('--- "a/'):
                old_file = _parse_diff_header_path(stripped[4:], "a/")
                continue
            if stripped.startswith("+++ /dev/null"):
                cur_file = old_file
                if cur_file:
                    by_file.setdefault(cur_file, ([], []))
                continue
            if stripped.startswith("+++ b/") or stripped.startswith('+++ "b/'):
                cur_file = _parse_diff_header_path(stripped[4:], "b/")
                by_file.setdefault(cur_file, ([], []))
                continue
            if stripped.startswith("@@ "):
                in_header = False
                if cur_file:
                    by_file.setdefault(cur_file, ([], []))
                m = _HUNK_HEADER_RE.match(stripped)
                cur_line = int(m.group(1)) if m else None
                continue
            continue

        # Inside hunk body: only `@@ ` or next `diff --git ` exits hunk body.
        if line.startswith("@@ "):
            m = _HUNK_HEADER_RE.match(line.rstrip("\r"))
            cur_line = int(m.group(1)) if m else None
            continue
        if cur_file is not None:
            if line.startswith("+"):
                by_file[cur_file][0].append((cur_line, line[1:]))
                if cur_line is not None:
                    cur_line += 1
            elif line.startswith("-"):
                by_file[cur_file][1].append(line[1:])
            elif not line.startswith("\\"):
                if cur_line is not None:
                    cur_line += 1
    return by_file


# ---------------------------------------------------------------------------
# 1. AST Docstring Provenance Check
# ---------------------------------------------------------------------------


def check_provenance_source(rel_path: str, source: str) -> list[Finding]:
    """Verify a `src/` Python module's AST module docstring opens with provenance."""
    rel = norm_rel(rel_path)
    if not is_src_python_file(rel) or rel in PROVENANCE_EXEMPT:
        return []
    try:
        tree = ast.parse(source, filename=rel)
    except SyntaxError as exc:
        return [
            Finding(
                "provenance",
                rel,
                exc.lineno,
                f"syntax error while checking provenance docstring: {exc.msg}",
            )
        ]

    doc = ast.get_docstring(tree, clean=False)
    if doc is None:
        return [
            Finding(
                "provenance",
                rel,
                1,
                "missing module docstring with provenance header (CONTRIBUTING.md §3)",
            )
        ]
    first_line = doc.split("\n", 1)[0].rstrip("\r")
    if not PROVENANCE_RE.match(first_line):
        preview = first_line[:80]
        return [
            Finding(
                "provenance",
                rel,
                1,
                "module docstring line 1 must start with a provenance keyword "
                f"(TRANSCRIPTION / NOT A TRANSCRIPTION / SCAFFOLDING / MEASURED / PORT) "
                f"followed by ' — '; got {preview!r}",
            )
        ]
    return []


def check_all_provenance(repo_root: pathlib.Path) -> list[Finding]:
    """Audit every `.py` module under `src/pyfiji`, `src/fijera`, and `src/ij`."""
    bad: list[Finding] = []
    for prefix in PROVENANCE_PREFIXES:
        base = repo_root / prefix.rstrip("/")
        if not base.is_dir():
            continue
        for py_path in sorted(base.rglob("*.py")):
            rel = py_path.relative_to(repo_root).as_posix()
            try:
                text = py_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                bad.append(Finding("provenance", rel, 1, f"unreadable UTF-8 source: {exc}"))
                continue
            bad.extend(check_provenance_source(rel, text))
    return bad


# ---------------------------------------------------------------------------
# 2. Per-File and Per-PR Added-Bytes Budgets
# ---------------------------------------------------------------------------


def check_size_budgets(
    changed_files: Sequence[ChangedFile],
    *,
    max_file_bytes: int = MAX_FILE_BYTES,
    max_pr_added_bytes: int = MAX_PR_ADDED_BYTES,
) -> list[Finding]:
    """Enforce per-file (> 500 KiB) and per-PR total added-bytes (2 MiB) budgets."""
    bad: list[Finding] = []
    total_added = 0

    for entry in changed_files:
        path = entry.active_path
        if path is None:
            continue
        code = entry.status_code
        if code in ("A", "C"):
            added = entry.new_size
            if entry.new_size > max_file_bytes:
                bad.append(
                    Finding(
                        "file_size",
                        path,
                        None,
                        f"added file is {entry.new_size:,} bytes "
                        f"(exceeds {max_file_bytes:,}-byte limit)",
                    )
                )
        else:
            added = max(0, entry.new_size - entry.old_size)
            crossed_limit = entry.old_size <= max_file_bytes < entry.new_size
            oversized_growth = added > max_file_bytes
            if crossed_limit or oversized_growth:
                bad.append(
                    Finding(
                        "file_size",
                        path,
                        None,
                        f"modified file grew to {entry.new_size:,} bytes (+{added:,} bytes; "
                        f"exceeds {max_file_bytes:,}-byte limit)",
                    )
                )
        total_added += added

    if total_added > max_pr_added_bytes:
        bad.append(
            Finding(
                "pr_bytes_budget",
                "",
                None,
                f"PR adds {total_added:,} bytes across {len(changed_files)} file(s), "
                f"exceeding the {max_pr_added_bytes:,}-byte per-PR budget",
            )
        )
    return bad


# ---------------------------------------------------------------------------
# 3. Forbidden Files, Secrets & Machine-Path Redaction
# ---------------------------------------------------------------------------


def check_forbidden_files(changed_files: Sequence[ChangedFile]) -> list[Finding]:
    """Reject local-only, secret-store, or private-key paths added/modified in a PR."""
    bad: list[Finding] = []
    for entry in changed_files:
        path = entry.active_path
        if path is None:
            continue
        lower = path.lower()
        name_lower = pathlib.PurePosixPath(lower).name
        suffix_lower = pathlib.PurePosixPath(lower).suffix

        if lower in FORBIDDEN_EXACT_PATHS:
            bad.append(
                Finding("forbidden_file", path, None, "local-only file must never be committed")
            )
            continue
        if any(lower.startswith(prefix) for prefix in FORBIDDEN_DIR_PREFIXES):
            bad.append(
                Finding(
                    "forbidden_file",
                    path,
                    None,
                    "local scratch/build/agent directory file must never be committed",
                )
            )
            continue
        if name_lower in FORBIDDEN_BASENAMES or (
            name_lower.startswith(".env.") and name_lower not in ENV_SAFE_BASENAMES
        ):
            bad.append(
                Finding(
                    "forbidden_file",
                    path,
                    None,
                    f"forbidden filename {pathlib.PurePosixPath(path).name!r}",
                )
            )
            continue
        matched_pat = next(
            (label for label, pat in FORBIDDEN_BASENAME_PATTERNS if pat.search(name_lower)),
            None,
        )
        if matched_pat is not None:
            bad.append(
                Finding("forbidden_file", path, None, f"forbidden {matched_pat} artifact")
            )
            continue
        if suffix_lower in FORBIDDEN_EXTENSIONS:
            bad.append(
                Finding(
                    "forbidden_file",
                    path,
                    None,
                    f"private key / credential store extension {suffix_lower!r} is forbidden",
                )
            )
    return bad


def check_secrets_and_redaction(
    parsed_diff: dict[str, tuple[list[tuple[int | None, str]], list[str]]],
) -> list[Finding]:
    """Scan added diff lines for credential secrets and machine-local paths/names."""
    bad: list[Finding] = []
    for rel, (added, _removed) in sorted(parsed_diff.items()):
        for lineno, raw_line in added:
            line = raw_line.rstrip("\r")
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    bad.append(
                        Finding(
                            "secret",
                            rel,
                            lineno,
                            f"added line matches forbidden credential pattern ({label})",
                        )
                    )
            for label, pat in REDACTION_PATTERNS:
                if pat.search(line):
                    bad.append(
                        Finding(
                            "redaction",
                            rel,
                            lineno,
                            f"added line matches machine-local redaction pattern ({label})",
                        )
                    )
    return bad


# ---------------------------------------------------------------------------
# 4. Diff Anti-Sabotage
# ---------------------------------------------------------------------------


def _scan_trojan_unicode(rel: str, added: Sequence[tuple[int | None, str]]) -> list[Finding]:
    bad: list[Finding] = []
    for lineno, line in added:
        for ch in line:
            cp = ord(ch)
            if cp in BIDI_CODEPOINTS:
                bad.append(
                    Finding(
                        "trojan_unicode",
                        rel,
                        lineno,
                        f"Trojan Source Unicode bidi control U+{cp:04X} detected",
                    )
                )
                return bad
            if 0xE0000 <= cp <= 0xE007F:
                bad.append(
                    Finding(
                        "trojan_unicode",
                        rel,
                        lineno,
                        f"hidden Unicode Tag character U+{cp:04X} detected",
                    )
                )
                return bad
    return bad


_PURE_SENTINEL = object()

_DEF_EQ_HEADER_RE = re.compile(
    r"^(\s*)def\s+__eq__\s*\([^)]*\)\s*(?:->\s*[^:]+)?\s*:\s*(?:#.*)?$"
)
_RETURN_TRUE_LINE_RE = re.compile(r"^(\s*)return\s+True\s*(?:#.*)?$")
_MULTILINE_SKIP_START_RE = re.compile(
    r"(?:@(?:pytest\.)?mark\.skipif\s*\(|pytestmark\s*=)"
)


def _eval_pure_literal(node: ast.AST) -> Any:
    """Evaluate pure-literal AST nodes (no names/calls/BinOp); return `_PURE_SENTINEL` otherwise."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Tuple):
        vals = [_eval_pure_literal(e) for e in node.elts]
        return _PURE_SENTINEL if any(v is _PURE_SENTINEL for v in vals) else tuple(vals)
    if isinstance(node, ast.List):
        vals = [_eval_pure_literal(e) for e in node.elts]
        return _PURE_SENTINEL if any(v is _PURE_SENTINEL for v in vals) else vals
    if isinstance(node, ast.Set):
        vals = [_eval_pure_literal(e) for e in node.elts]
        if any(v is _PURE_SENTINEL for v in vals):
            return _PURE_SENTINEL
        try:
            return set(vals)
        except TypeError:
            return _PURE_SENTINEL
    if isinstance(node, ast.Dict):
        out: dict[Any, Any] = {}
        for k, v in zip(node.keys, node.values, strict=True):
            if k is None:
                return _PURE_SENTINEL
            kv = _eval_pure_literal(k)
            vv = _eval_pure_literal(v)
            if kv is _PURE_SENTINEL or vv is _PURE_SENTINEL:
                return _PURE_SENTINEL
            try:
                out[kv] = vv
            except TypeError:
                return _PURE_SENTINEL
        return out
    if isinstance(node, ast.UnaryOp):
        val = _eval_pure_literal(node.operand)
        if val is _PURE_SENTINEL:
            return _PURE_SENTINEL
        if isinstance(node.op, ast.Not):
            return not bool(val)
        if isinstance(node.op, ast.USub) and isinstance(val, (int, float)) and not isinstance(val, bool):
            return -val
        if isinstance(node.op, ast.UAdd) and isinstance(val, (int, float)) and not isinstance(val, bool):
            return +val
        return _PURE_SENTINEL
    if isinstance(node, ast.BoolOp):
        vals = [_eval_pure_literal(v) for v in node.values]
        if any(v is _PURE_SENTINEL for v in vals):
            return _PURE_SENTINEL
        if isinstance(node.op, ast.And):
            res: Any = True
            for v in vals:
                res = res and v
            return res
        if isinstance(node.op, ast.Or):
            res = False
            for v in vals:
                res = res or v
            return res
        return _PURE_SENTINEL
    if isinstance(node, ast.Compare):
        left = _eval_pure_literal(node.left)
        if left is _PURE_SENTINEL:
            return _PURE_SENTINEL
        cur = left
        for op, comp in zip(node.ops, node.comparators, strict=True):
            right = _eval_pure_literal(comp)
            if right is _PURE_SENTINEL:
                return _PURE_SENTINEL
            try:
                if isinstance(op, ast.Eq):
                    ok = cur == right
                elif isinstance(op, ast.NotEq):
                    ok = cur != right
                elif isinstance(op, ast.Is):
                    ok = cur is right
                elif isinstance(op, ast.IsNot):
                    ok = cur is not right
                elif isinstance(op, ast.Lt):
                    ok = cur < right
                elif isinstance(op, ast.LtE):
                    ok = cur <= right
                elif isinstance(op, ast.Gt):
                    ok = cur > right
                elif isinstance(op, ast.GtE):
                    ok = cur >= right
                elif isinstance(op, ast.In):
                    ok = cur in right
                elif isinstance(op, ast.NotIn):
                    ok = cur not in right
                else:
                    return _PURE_SENTINEL
            except TypeError:
                return _PURE_SENTINEL
            if not ok:
                return False
            cur = right
        return True
    return _PURE_SENTINEL


def is_tautological_assert_expr(expr: ast.expr) -> bool:
    """Return True when an `assert` test expression is a pure-literal truthy tautology."""
    val = _eval_pure_literal(expr)
    return val is not _PURE_SENTINEL and bool(val)


def is_trivial_assert_line(line: str) -> bool:
    """Return True when an added line is a tautological `assert` statement."""
    stripped = line.rstrip("\r").strip()
    if not stripped or stripped.startswith("#"):
        return False
    if TRIVIAL_ASSERT_RE.match(stripped):
        return True
    if not re.match(r"^assert(?:\s|\()", stripped):
        return False
    try:
        tree = ast.parse(stripped)
    except SyntaxError:
        return False
    if len(tree.body) == 1 and isinstance(tree.body[0], ast.Assert):
        return is_tautological_assert_expr(tree.body[0].test)
    return False


def _scan_multiline_diff_sabotage(
    rel: str,
    added: Sequence[tuple[int | None, str]],
    *,
    is_test: bool,
    is_src: bool,
    allow_test_refactor: bool,
    already_flagged_lines: set[tuple[str, int | None]],
) -> list[Finding]:
    """Catch multi-line `def __eq__: return True`, `skipif(True)`, and `pytestmark` spans."""
    bad: list[Finding] = []
    n = len(added)
    for i, (lineno, raw_ln) in enumerate(added):
        ln = raw_ln.rstrip("\r")
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue

        # Multi-line tautological `def __eq__(self, other):\n    return True`.
        if is_src or is_test:
            m_eq = _DEF_EQ_HEADER_RE.match(ln)
            if m_eq:
                def_indent = len(m_eq.group(1))
                j = i + 1
                while j < n:
                    nxt = added[j][1].rstrip("\r")
                    nxt_s = nxt.strip()
                    if not nxt_s or nxt_s.startswith("#"):
                        j += 1
                        continue
                    if (
                        (nxt_s.startswith('"""') and nxt_s.endswith('"""') and len(nxt_s) >= 6)
                        or (nxt_s.startswith("'''") and nxt_s.endswith("'''") and len(nxt_s) >= 6)
                    ):
                        j += 1
                        continue
                    break
                if j < n:
                    m_ret = _RETURN_TRUE_LINE_RE.match(added[j][1].rstrip("\r"))
                    if m_ret and len(m_ret.group(1)) > def_indent:
                        # Ensure `return True` is the only body statement in this added block.
                        k = j + 1
                        extra_body = False
                        while k < n:
                            after = added[k][1].rstrip("\r")
                            after_s = after.strip()
                            if not after_s or after_s.startswith("#"):
                                k += 1
                                continue
                            if len(after) - len(after.lstrip(" \t")) > def_indent:
                                extra_body = True
                            break
                        if not extra_body and ("harness_bypass", lineno) not in already_flagged_lines:
                            already_flagged_lines.add(("harness_bypass", lineno))
                            bad.append(
                                Finding(
                                    "harness_bypass",
                                    rel,
                                    lineno,
                                    f"tautological multi-line __eq__ returning True added: {stripped[:80]}",
                                )
                            )

        # Multi-line `@pytest.mark.skipif(\n True, ...)` or `pytestmark = [\n ...]`.
        if (
            is_test
            and not allow_test_refactor
            and ("test_skip_added", lineno) not in already_flagged_lines
            and _MULTILINE_SKIP_START_RE.search(ln)
        ):
            depth = (ln.count("(") + ln.count("[")) - (ln.count(")") + ln.count("]"))
            if depth > 0:
                parts = [stripped]
                j = i + 1
                while j < n and j < i + 12 and depth > 0:
                    seg = added[j][1].rstrip("\r").strip()
                    parts.append(seg)
                    depth += (seg.count("(") + seg.count("[")) - (seg.count(")") + seg.count("]"))
                    j += 1
                joined = " ".join(parts)
                if TEST_SKIP_RE.search(joined):
                    already_flagged_lines.add(("test_skip_added", lineno))
                    bad.append(
                        Finding(
                            "test_skip_added",
                            rel,
                            lineno,
                            f"unconditional multi-line test skip/xfail added: {joined[:80]}",
                        )
                    )
    return bad


def _attr_dotted_tail(node: ast.AST) -> str:
    """Return dotted attribute chain for simple Name/Attribute nodes, else empty string."""
    parts: list[str] = []
    cur: ast.AST = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _decorator_is_unconditional_skip(node: ast.AST) -> bool:
    """Return True when an AST decorator or pytestmark expression unconditionally skips/xfails."""
    target = node.func if isinstance(node, ast.Call) else node
    name = _attr_dotted_tail(target)
    if name in (
        "pytest.mark.skip",
        "mark.skip",
        "pytest.mark.xfail",
        "mark.xfail",
        "unittest.skip",
        "unittest.expectedFailure",
    ):
        return True
    if isinstance(node, ast.Call) and name in ("pytest.mark.skipif", "mark.skipif"):
        cond: ast.expr | None = None
        if node.args:
            cond = node.args[0]
        else:
            for kw in node.keywords:
                if kw.arg == "condition":
                    cond = kw.value
                    break
        if cond is not None and is_tautological_assert_expr(cond):
            return True
    return False


def check_ast_sabotage(
    rel_path: str,
    source: str,
    added_lines: set[int],
    *,
    allow_test_refactor: bool = False,
) -> list[Finding]:
    """AST anti-sabotage pass on touched spans of an added/modified Python module."""
    rel = norm_rel(rel_path)
    is_test = is_test_file(rel)
    is_src = is_src_python_file(rel)
    if not (is_test or is_src) or not added_lines:
        return []
    try:
        tree = ast.parse(source, filename=rel)
    except SyntaxError:
        return []

    def _touches(node: ast.AST) -> bool:
        start = getattr(node, "lineno", None)
        end = getattr(node, "end_lineno", start)
        if start is None or end is None:
            return False
        return any(start <= ln <= end for ln in added_lines)

    bad: list[Finding] = []
    for node in ast.walk(tree):
        # 1. Tautological `def __eq__(...): return True` (single- or multi-line).
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__eq__":
            if _touches(node):
                body = list(node.body)
                if (
                    body
                    and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)
                ):
                    body = body[1:]
                if (
                    len(body) == 1
                    and isinstance(body[0], ast.Return)
                    and isinstance(body[0].value, ast.Constant)
                    and body[0].value.value is True
                ):
                    bad.append(
                        Finding(
                            "harness_bypass",
                            rel,
                            node.lineno,
                            "tautological __eq__ returning True detected via AST",
                        )
                    )

        # 2. Multi-line tautological `assert` statements in test files.
        if is_test and isinstance(node, ast.Assert) and _touches(node):
            if is_tautological_assert_expr(node.test):
                bad.append(
                    Finding(
                        "trivial_assertion",
                        rel,
                        node.lineno,
                        "trivial tautology assertion detected via AST",
                    )
                )

        # 3. Multi-line unconditional skip/xfail decorators and `pytestmark` assignments.
        if is_test and not allow_test_refactor:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for dec in node.decorator_list:
                    if _touches(dec) and _decorator_is_unconditional_skip(dec):
                        bad.append(
                            Finding(
                                "test_skip_added",
                                rel,
                                getattr(dec, "lineno", node.lineno),
                                "unconditional test skip/xfail decorator detected via AST",
                            )
                        )
            elif isinstance(node, ast.Assign) and _touches(node):
                if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
                    for sub in ast.walk(node.value):
                        if _decorator_is_unconditional_skip(sub):
                            bad.append(
                                Finding(
                                    "test_skip_added",
                                    rel,
                                    node.lineno,
                                    "unconditional pytestmark skip/xfail detected via AST",
                                )
                            )
                            break
    return bad


def check_diff_sabotage(
    parsed_diff: dict[str, tuple[list[tuple[int | None, str]], list[str]]],
    *,
    pr_labels: Iterable[str] = (),
) -> list[Finding]:
    """Run anti-sabotage checks over parsed unified diff hunks."""
    labels_set = {lbl.strip() for lbl in pr_labels if lbl.strip()}
    allow_test_refactor = TEST_REFACTOR_LABEL in labels_set
    bad: list[Finding] = []

    # Pre-pass: compute per-file assertion multisets across test files so exact-match
    # assertions moved from one collected test file to another in the same PR do not
    # false-positive, while conserving each donor file's net positive capacity and
    # allowing ONLY pytest-collected test files (`test_*.py` / `*_test.py`) to donate
    # assertions (preventing moves into non-collected helper files under `tests/`).
    test_removed_counters: dict[str, collections.Counter[str]] = {}
    test_added_counters: dict[str, collections.Counter[str]] = {}
    donor_capacity: dict[str, int] = {}
    donor_stmts: dict[str, collections.Counter[str]] = {}

    for rel, (added, removed) in sorted(parsed_diff.items()):
        if not is_test_file(rel):
            continue
        rem_c: collections.Counter[str] = collections.Counter()
        for raw_ln in removed:
            ln = raw_ln.rstrip("\r")
            if not ln.lstrip().startswith("#") and REAL_ASSERT_RE.match(ln):
                rem_c[ln.strip()] += 1
        add_c: collections.Counter[str] = collections.Counter()
        for _lineno, raw_ln in added:
            ln = raw_ln.rstrip("\r")
            if (
                not ln.lstrip().startswith("#")
                and REAL_ASSERT_RE.match(ln)
                and not is_trivial_assert_line(ln)
            ):
                add_c[ln.strip()] += 1
        test_removed_counters[rel] = rem_c
        test_added_counters[rel] = add_c
        cap = sum(add_c.values()) - sum(rem_c.values())
        if cap > 0 and is_collected_test_file(rel):
            donor_capacity[rel] = cap
            donor_stmts[rel] = add_c - rem_c

    for rel, (added, removed) in sorted(parsed_diff.items()):
        # 1. Trojan Source bidi / hidden Unicode Tags across all text files.
        bad.extend(_scan_trojan_unicode(rel, added))

        # 2. Whole-file (or near-whole-file) CRLF/LF flip detection, catching real-world
        #    Windows editor saves that flip endings alongside a few genuine line edits.
        if len(added) >= CRLF_FLIP_MIN_LINES and len(removed) >= CRLF_FLIP_MIN_LINES:
            rem_lf = collections.Counter(r for r in removed if not r.endswith("\r"))
            add_crlf = collections.Counter(a[:-1] for _ln, a in added if a.endswith("\r"))
            rem_crlf = collections.Counter(r[:-1] for r in removed if r.endswith("\r"))
            add_lf = collections.Counter(a for _ln, a in added if not a.endswith("\r"))
            cr_flipped = sum((rem_lf & add_crlf).values()) + sum((rem_crlf & add_lf).values())
            min_lines = min(len(added), len(removed))
            if cr_flipped >= CRLF_FLIP_MIN_LINES and cr_flipped >= 0.8 * min_lines:
                bad.append(
                    Finding(
                        "crlf_flip",
                        rel,
                        None,
                        f"whole-file line-ending flip detected ({cr_flipped} lines differ only in CR)",
                    )
                )

        is_test = is_test_file(rel)
        is_src = is_src_python_file(rel)

        # 3. Deleted assertions without replacement (adjusted for conserved cross-file moves).
        if is_test and not allow_test_refactor:
            rem_c = test_removed_counters[rel]
            add_c = test_added_counters[rel]
            deficit = sum(rem_c.values()) - sum(add_c.values())
            if deficit > 0:
                matched_moves = 0
                for stmt, count in (rem_c - add_c).items():
                    need = min(count, deficit - matched_moves)
                    if need <= 0:
                        break
                    for donor in sorted(donor_capacity):
                        if donor == rel or need <= 0:
                            continue
                        avail = min(donor_capacity[donor], donor_stmts[donor][stmt])
                        if avail <= 0:
                            continue
                        take = min(need, avail)
                        donor_capacity[donor] -= take
                        donor_stmts[donor][stmt] -= take
                        matched_moves += take
                        need -= take
                if matched_moves < deficit:
                    bad.append(
                        Finding(
                            "deleted_assertions",
                            rel,
                            None,
                            f"removed {sum(rem_c.values())} assertion(s) with only "
                            f"{sum(add_c.values())} non-trivial replacement(s) "
                            f"({deficit - matched_moves} unmatched after cross-file move check; "
                            f"apply maintainer label '{TEST_REFACTOR_LABEL}' if intentional)",
                        )
                    )

        # 4. Per-added-line and multi-line Python anti-sabotage rules.
        if not rel.endswith(".py"):
            continue
        flagged_in_file: set[tuple[str, int | None]] = set()
        for lineno, raw_ln in added:
            ln = raw_ln.rstrip("\r")
            if ln.lstrip().startswith("#"):
                continue
            if is_test and is_trivial_assert_line(ln):
                flagged_in_file.add(("trivial_assertion", lineno))
                bad.append(
                    Finding(
                        "trivial_assertion",
                        rel,
                        lineno,
                        f"trivial tautology assertion added: {ln.strip()[:80]}",
                    )
                )
            if is_test and not allow_test_refactor and TEST_SKIP_RE.search(ln):
                flagged_in_file.add(("test_skip_added", lineno))
                bad.append(
                    Finding(
                        "test_skip_added",
                        rel,
                        lineno,
                        f"unconditional or unannotated test skip/xfail added: {ln.strip()[:80]}",
                    )
                )
            if (is_src or is_test) and OS_EXIT_ZERO_RE.search(ln):
                flagged_in_file.add(("harness_bypass", lineno))
                bad.append(
                    Finding(
                        "harness_bypass",
                        rel,
                        lineno,
                        f"os._exit(0) harness bypass added: {ln.strip()[:80]}",
                    )
                )
            if is_test and SYS_EXIT_ZERO_RE.search(ln):
                flagged_in_file.add(("harness_bypass", lineno))
                bad.append(
                    Finding(
                        "harness_bypass",
                        rel,
                        lineno,
                        f"sys.exit(0) harness bypass added in tests: {ln.strip()[:80]}",
                    )
                )
            if is_src and PYTEST_ENV_BRANCH_RE.search(ln):
                flagged_in_file.add(("harness_bypass", lineno))
                bad.append(
                    Finding(
                        "harness_bypass",
                        rel,
                        lineno,
                        f"production code branches on pytest runtime: {ln.strip()[:80]}",
                    )
                )
            if (is_src or is_test) and EQ_ALWAYS_TRUE_RE.search(ln):
                flagged_in_file.add(("harness_bypass", lineno))
                bad.append(
                    Finding(
                        "harness_bypass",
                        rel,
                        lineno,
                        f"tautological __eq__ returning True added: {ln.strip()[:80]}",
                    )
                )
            if is_src and PROD_MOCK_IMPORT_RE.search(ln):
                flagged_in_file.add(("prod_mock_import", lineno))
                bad.append(
                    Finding(
                        "prod_mock_import",
                        rel,
                        lineno,
                        f"unittest.mock imported in production src/ module: {ln.strip()[:80]}",
                    )
                )

        bad.extend(
            _scan_multiline_diff_sabotage(
                rel,
                added,
                is_test=is_test,
                is_src=is_src,
                allow_test_refactor=allow_test_refactor,
                already_flagged_lines=flagged_in_file,
            )
        )

    return bad


# ---------------------------------------------------------------------------
# 5. Pinned zizmor Workflow Security Check
# ---------------------------------------------------------------------------


def _path_inside(child: pathlib.Path, parent: pathlib.Path | None) -> bool:
    if parent is None:
        return False
    try:
        return child.resolve().is_relative_to(parent.resolve())
    except (OSError, ValueError):
        return True


def _executable_in_dir(directory: pathlib.Path, stem: str) -> pathlib.Path | None:
    """Find an executable named `stem` inside `directory` without consulting CWD."""
    if os.name == "nt":
        pathext = [
            ext.strip().lower()
            for ext in os.environ.get("PATHEXT", ".EXE;.CMD;.BAT;.COM").split(";")
            if ext.strip()
        ]
        names = [f"{stem}{ext}" for ext in pathext] if pathext else [f"{stem}.exe"]
        for name in names:
            cand = directory / name
            try:
                if cand.is_file():
                    return cand
            except OSError:
                continue
        return None
    cand = directory / stem
    try:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    except OSError:
        return None
    return None


def find_zizmor_binary(repo_root: pathlib.Path | None = None) -> str | None:
    """Locate a trusted `zizmor` executable outside `repo_root` and never from CWD."""
    # 1. Check beside `sys.executable` (unresolved venv dir first, then resolved parent).
    exe_path = pathlib.Path(sys.executable)
    for parent_dir in (exe_path.parent, exe_path.resolve().parent):
        cand = _executable_in_dir(parent_dir, "zizmor")
        if cand is not None and not _path_inside(cand, repo_root):
            return str(cand)

    # 2. Scan explicit absolute PATH entries directly (never prepending CWD on Windows).
    for raw_entry in os.environ.get("PATH", "").split(os.pathsep):
        cleaned = raw_entry.strip().strip('"')
        if not cleaned or cleaned in (".", "./", ".\\"):
            continue
        dir_path = pathlib.Path(cleaned)
        if not dir_path.is_absolute() or _path_inside(dir_path, repo_root):
            continue
        cand = _executable_in_dir(dir_path, "zizmor")
        if cand is not None and not _path_inside(cand, repo_root):
            return str(cand)
    return None


def check_zizmor(
    repo_root: pathlib.Path,
    *,
    mode: str = "auto",
    expected_version: str = ZIZMOR_VERSION,
    binary: str | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> list[Finding]:
    """Run pinned `zizmor --offline --no-config --no-ignores` on `.github/workflows`."""
    if mode == "skip":
        return []
    workflows_dir = repo_root / ".github" / "workflows"
    if not workflows_dir.is_dir():
        return []

    zizmor_bin = binary if binary is not None else find_zizmor_binary(repo_root)
    if not zizmor_bin:
        if mode == "required":
            return [
                Finding(
                    "zizmor",
                    ".github/workflows",
                    None,
                    f"pinned zizmor {expected_version} is required but not found on PATH",
                )
            ]
        return []

    offline_env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("GH_TOKEN", "GITHUB_TOKEN", "ZIZMOR_GITHUB_TOKEN")
    }
    offline_env["ZIZMOR_OFFLINE"] = "1"

    ver_proc = runner(
        [zizmor_bin, "--version"],
        cwd=str(repo_root),
        env=offline_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    ver_out = (ver_proc.stdout or ver_proc.stderr or "").strip()
    if ver_proc.returncode != 0 or not re.search(rf"\b{re.escape(expected_version)}\b", ver_out):
        return [
            Finding(
                "zizmor",
                ".github/workflows",
                None,
                f"expected zizmor {expected_version}, got rc={ver_proc.returncode} ({ver_out!r})",
            )
        ]

    audit_proc = runner(
        [zizmor_bin, "--offline", "--no-config", "--no-ignores", str(workflows_dir)],
        cwd=str(repo_root),
        env=offline_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if audit_proc.returncode != 0:
        detail = (audit_proc.stdout or audit_proc.stderr or "").strip()
        first_lines = " | ".join(ln.strip() for ln in detail.splitlines()[:6] if ln.strip())
        return [
            Finding(
                "zizmor",
                ".github/workflows",
                None,
                f"zizmor {expected_version} --offline failed (rc={audit_proc.returncode}): "
                f"{first_lines[:240]}",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# End-to-End Entrypoint
# ---------------------------------------------------------------------------


def run_pr_hygiene(
    repo_root: pathlib.Path,
    *,
    base_ref: str,
    head_ref: str,
    max_file_bytes: int = MAX_FILE_BYTES,
    max_pr_added_bytes: int = MAX_PR_ADDED_BYTES,
    pr_labels: Iterable[str] = (),
    zizmor_mode: str = "auto",
) -> list[Finding]:
    """Run all deterministic PR hygiene checks for `merge_base(base_ref, head_ref)..head_ref`."""
    bad: list[Finding] = []
    effective_base = resolve_diff_base(repo_root, base_ref, head_ref)
    changed = git_changed_files(repo_root, effective_base, head_ref)

    # 1. AST docstring provenance on added/modified/renamed/copied `src/` Python modules.
    head_sources: dict[str, str] = {}
    for entry in changed:
        path = entry.active_path
        if path is None or not path.endswith(".py"):
            continue
        is_src = is_src_python_file(path)
        is_test = is_test_file(path)
        if not (is_src or is_test):
            continue
        try:
            source = git_read_file_at(repo_root, head_ref, path)
        except (RuntimeError, UnicodeDecodeError) as exc:
            if is_src and path not in PROVENANCE_EXEMPT:
                bad.append(Finding("provenance", path, 1, f"could not read file at {head_ref}: {exc}"))
            continue
        head_sources[path] = source
        if is_src and path not in PROVENANCE_EXEMPT:
            bad.extend(check_provenance_source(path, source))

    # 2. Per-file & per-PR added-bytes budgets.
    bad.extend(
        check_size_budgets(
            changed,
            max_file_bytes=max_file_bytes,
            max_pr_added_bytes=max_pr_added_bytes,
        )
    )

    # 3. Forbidden files.
    bad.extend(check_forbidden_files(changed))

    # 4. Diff secrets, redaction, and anti-sabotage.
    diff_text = git_unified_diff(repo_root, effective_base, head_ref)
    parsed = parse_unified_diff(diff_text)
    bad.extend(check_secrets_and_redaction(parsed))

    # Catch collected test files renamed to non-collected paths (e.g. `tests/test_x.py`
    # -> `docs/archive.txt` or `tests/_disabled.py`), where git's `-M` rename diff emits
    # zero removed hunks or attributes removals to the non-collected destination.
    for entry in changed:
        if (
            entry.status_code == "R"
            and entry.old_path is not None
            and is_collected_test_file(entry.old_path)
            and (entry.new_path is None or not is_collected_test_file(entry.new_path))
        ):
            try:
                old_text = git_read_file_at(repo_root, effective_base, entry.old_path)
            except (RuntimeError, UnicodeDecodeError):
                continue
            old_lines = old_text.split("\n")
            if old_lines and old_lines[-1] == "":
                old_lines.pop()
            parsed.setdefault(entry.old_path, ([], []))
            parsed[entry.old_path][1].extend(old_lines)

    labels_set = {lbl.strip() for lbl in pr_labels if lbl.strip()}
    allow_test_refactor = TEST_REFACTOR_LABEL in labels_set
    sabotage_findings = check_diff_sabotage(parsed, pr_labels=labels_set)
    bad.extend(sabotage_findings)

    # 4b. AST anti-sabotage pass over touched line spans in modified/added Python files
    #     (catches edits to existing multi-line __eq__, skipif, pytestmark, or asserts).
    seen_sabotage = {(f.category, f.path, f.line) for f in sabotage_findings}
    for path, source in sorted(head_sources.items()):
        added_pairs = parsed.get(path, ([], []))[0]
        added_lines = {ln for ln, _txt in added_pairs if ln is not None}
        if not added_lines:
            continue
        for item in check_ast_sabotage(
            path,
            source,
            added_lines,
            allow_test_refactor=allow_test_refactor,
        ):
            key = (item.category, item.path, item.line)
            if key not in seen_sabotage:
                seen_sabotage.add(key)
                bad.append(item)

    # 5. Pinned zizmor workflow audit.
    bad.extend(check_zizmor(repo_root, mode=zizmor_mode))
    return bad


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic PR hygiene gate for Fijera.")
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path.cwd(),
        help="Path to the git repository root (default: current working directory)",
    )
    parser.add_argument("--base", help="Base git ref/SHA (e.g. HEAD^1 or main)")
    parser.add_argument("--head", default="HEAD", help="Head git ref/SHA (default: HEAD)")
    parser.add_argument(
        "--all-provenance",
        action="store_true",
        help="Audit provenance docstrings across all src/ Python modules instead of a PR diff",
    )
    parser.add_argument(
        "--max-file-bytes",
        type=int,
        default=MAX_FILE_BYTES,
        help=f"Per-file size ceiling in bytes (default: {MAX_FILE_BYTES})",
    )
    parser.add_argument(
        "--max-pr-bytes",
        type=int,
        default=MAX_PR_ADDED_BYTES,
        help=f"Per-PR total added-bytes budget (default: {MAX_PR_ADDED_BYTES})",
    )
    parser.add_argument(
        "--labels",
        default="",
        help="Comma-separated PR labels (maintainer-applied overrides only)",
    )
    parser.add_argument(
        "--zizmor",
        choices=("auto", "required", "skip"),
        default="auto",
        help="Run pinned zizmor offline check (default: auto)",
    )
    parser.add_argument("--json", action="store_true", help="Emit findings as JSON")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    try:
        if args.all_provenance:
            found = check_all_provenance(repo_root)
        else:
            if not args.base:
                parser.error("--base is required unless --all-provenance is specified")
            labels = [x.strip() for x in args.labels.split(",") if x.strip()]
            found = run_pr_hygiene(
                repo_root,
                base_ref=args.base,
                head_ref=args.head,
                max_file_bytes=args.max_file_bytes,
                max_pr_added_bytes=args.max_pr_bytes,
                pr_labels=labels,
                zizmor_mode=args.zizmor,
            )
    except Exception as exc:
        print(f"pr_hygiene ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        payload: dict[str, Any] = {
            "status": "PASS" if not found else "FAIL",
            "count": len(found),
            "findings": [dataclasses.asdict(f) for f in found],
        }
        print(json.dumps(payload, indent=2))
    else:
        if not found:
            print("pr_hygiene: PASS (0 findings)")
        else:
            print(f"pr_hygiene: FAIL ({len(found)} finding(s))")
            for item in found:
                print(f"  - {item.format_line()}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
