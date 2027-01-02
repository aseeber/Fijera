"""Zero-Qt tests for `tools/pr_hygiene.py`, CI `PR Hygiene` / `CI Gate`, and governance docs.

Every planted secret, redaction token, and anti-sabotage specimen is assembled by string
concatenation or escape sequences so this file itself stays clean under
`tools/redaction_sweep.py`, `tools/pr_hygiene.py`, and GitHub secret-scanning push
protection.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
PR_HYGIENE_PATH = TOOLS / "pr_hygiene.py"
CI_WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
PRE_COMMIT = REPO / ".pre-commit-config.yaml"
PR_TEMPLATE = REPO / ".github" / "pull_request_template.md"
VERIFY_SKILL = REPO / ".agents" / "skills" / "verify" / "SKILL.md"
CONTRIBUTING = REPO / "CONTRIBUTING.md"
ISSUE_TRACKER = REPO / "docs" / "agents" / "issue-tracker.md"

sys.path.insert(0, str(TOOLS))
import pr_hygiene as ph


def _cats(findings: list[ph.Finding]) -> set[str]:
    return {f.category for f in findings}


def _make_diff(path: str, *, added: list[str] = (), removed: list[str] = (), deleted: bool = False) -> str:
    old_hdr = f"--- a/{path}"
    new_hdr = "+++ /dev/null" if deleted else f"+++ b/{path}"
    lines = [
        f"diff --git a/{path} b/{path}",
        old_hdr,
        new_hdr,
        f"@@ -1,{len(removed)} +1,{len(added)} @@",
        *[f"-{ln}" for ln in removed],
        *[f"+{ln}" for ln in added],
    ]
    return "\n".join(lines) + "\n"


def _git(cwd: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )


# ---------------------------------------------------------------------------
# 1. Pure-stdlib / isolated `python -I` execution & live-tree provenance
# ---------------------------------------------------------------------------


def test_pr_hygiene_runs_under_python_isolated_mode_and_live_src_passes() -> None:
    """`python -I tools/pr_hygiene.py --all-provenance` passes on the live repo with zero Qt/repo imports."""
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(PR_HYGIENE_PATH),
            "--repo-root",
            str(REPO),
            "--all-provenance",
            "--json",
        ],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["status"] == "PASS"
    assert payload["count"] == 0
    assert payload["findings"] == []

    # Explicitly confirm the previously missing `src/pyfiji/ui/app_icon.py` passes.
    app_icon = REPO / "src" / "pyfiji" / "ui" / "app_icon.py"
    assert ph.check_provenance_source("src/pyfiji/ui/app_icon.py", app_icon.read_text(encoding="utf-8")) == []


# ---------------------------------------------------------------------------
# 2. AST Docstring Provenance Check
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        '"""TRANSCRIPTION — ij/ImagePlus.java."""\n',
        "'''NOT A TRANSCRIPTION — cleanroom Layer-B module.'''\n",
        'r"""SCAFFOLDING in structure, MEASURED in content — menu bar."""\n',
        '"""SCAFFOLDING in dialog, TRANSCRIPTION in layout — print dialog."""\n',
        '"""MEASURED — native menu widths."""\n',
        '"""PORT — desktop helper."""\n',
        '# -*- coding: utf-8 -*-\n"""TRANSCRIPTION — with coding cookie."""\n',
    ],
)
def test_provenance_accepts_valid_docstrings(source: str) -> None:
    assert ph.check_provenance_source("src/pyfiji/ext/demo.py", source) == []


@pytest.mark.parametrize(
    ("rel_path", "source"),
    [
        ("src/pyfiji/ui/widget.py", "x = 1\n"),
        ("src/pyfiji/ui/widget.py", '"""Helper widget with no keyword."""\n'),
        ("src/pyfiji/ext/__init__.py", '"""Missing keyword in subpackage init."""\n'),
        ("src/pyfiji/ij1/__init__.py", '"""Missing keyword in ij1 init."""\n'),
        ("src/fijera/helper.py", '"""No provenance keyword here."""\n'),
        ("src/ij/helper.py", '"""No provenance keyword here."""\n'),
        ("src/pyfiji/ext/bad_dash.py", '"""NOT A TRANSCRIPTION - ASCII hyphen instead of em dash."""\n'),
        ("src/pyfiji/ext/empty_desc.py", '"""NOT A TRANSCRIPTION — """\n'),
        ("src/pyfiji/ext/word_boundary.py", '"""PORTABLE — prefix collision."""\n'),
        ("src/pyfiji/ext/blank_line1.py", '"""\nNOT A TRANSCRIPTION — not on line 1.\n"""\n'),
        ("src/pyfiji/ext/broken_syntax.py", "def broken(:\n"),
    ],
)
def test_provenance_rejects_missing_malformed_or_subpackage_init(rel_path: str, source: str) -> None:
    found = ph.check_provenance_source(rel_path, source)
    assert _cats(found) == {"provenance"}, (rel_path, found)


def test_provenance_exempts_only_root_pyfiji_front_matter_and_non_src() -> None:
    for exempt in ("src/pyfiji/__init__.py", "src/pyfiji/__main__.py", "tools/helper.py", "tests/test_x.py"):
        assert ph.check_provenance_source(exempt, '"""No keyword."""\n') == []


# ---------------------------------------------------------------------------
# 3. Per-File (> 500 KiB) & Per-PR Total Added-Bytes Budgets
# ---------------------------------------------------------------------------


def _cf(status: str, path: str, old_size: int, new_size: int, old_path: str | None = None) -> ph.ChangedFile:
    return ph.ChangedFile(
        status=status,
        old_path=old_path if old_path is not None else (None if status == "A" else path),
        new_path=None if status == "D" else path,
        old_mode="000000" if status == "A" else "100644",
        new_mode="000000" if status == "D" else "100644",
        old_oid="0" * 40,
        new_oid="1" * 40,
        old_size=old_size,
        new_size=new_size,
    )


def test_size_budgets_enforce_per_file_and_per_pr_totals() -> None:
    limit = ph.MAX_FILE_BYTES
    # Exact 500 KiB boundary passes; +1 byte fails.
    assert ph.check_size_budgets([_cf("A", "data/exact.bin", 0, limit)]) == []
    over_file = ph.check_size_budgets([_cf("A", "data/too_big.bin", 0, limit + 1)])
    assert _cats(over_file) == {"file_size"}

    # Five 450 KiB files each pass per-file limit, but exceed 2 MiB per-PR budget.
    many = [_cf("A", f"data/chunk_{i}.bin", 0, 450 * 1024) for i in range(5)]
    over_pr = ph.check_size_budgets(many)
    assert _cats(over_pr) == {"pr_bytes_budget"}

    # Pure rename of a 600 KiB file counts as 0 added bytes.
    assert ph.check_size_budgets([_cf("R100", "docs/new.md", 600 * 1024, 600 * 1024, old_path="docs/old.md")]) == []

    # Small +200 byte edit to an already-large 1 MiB file (e.g. docs/map/decisions.md) passes.
    assert ph.check_size_budgets([_cf("M", "docs/map/decisions.md", 1_050_000, 1_050_200)]) == []

    # Existing file crossing the 500 KiB ceiling fails.
    crossed = ph.check_size_budgets([_cf("M", "docs/grew.md", 400 * 1024, 550 * 1024)])
    assert _cats(crossed) == {"file_size"}

    # Existing >500 KiB file growing by >500 KiB fails.
    big_growth = ph.check_size_budgets([_cf("M", "docs/huge.md", 600 * 1024, 1_150 * 1024)])
    assert _cats(big_growth) == {"file_size"}

    # Deleting a large file does not offset adding >2 MiB of new bytes.
    masked = [
        _cf("D", "docs/deleted.bin", 3 * 1024 * 1024, 0),
        *[_cf("A", f"data/part_{i}.bin", 0, 450 * 1024) for i in range(5)],
    ]
    assert _cats(ph.check_size_budgets(masked)) == {"pr_bytes_budget"}


# ---------------------------------------------------------------------------
# 4. Forbidden Files, Secrets & Machine-Path Redaction
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_path",
    [
        "hel1.tif",
        "nested/hel1.tif",
        "smFRETAnalyzer-1.0.0-SNAPSHOT.jar",
        "plugins/smFRETAnalyzer-2.0.jar",
        "AGENTS.md",
        "fixture.local",
        ".scratch/plan.md",
        ".codex/config.toml",
        "build/temp.txt",
        ".env",
        ".env.staging",
        "deploy/.env.production",
        "config/.env.ci",
        ".oauth_token",
        "keys/service.pem",
        "certs/private.key",
        "ssh/id_ed25519",
    ],
)
def test_forbidden_files_rejects_every_blocked_path(bad_path: str) -> None:
    found = ph.check_forbidden_files([_cf("A", bad_path, 0, 10)])
    assert _cats(found) == {"forbidden_file"}, (bad_path, found)


def test_forbidden_files_allows_deletions_and_normal_paths() -> None:
    assert ph.check_forbidden_files([_cf("D", "AGENTS.md", 100, 0)]) == []
    assert ph.check_forbidden_files([_cf("A", ".env.example", 0, 100)]) == []
    assert ph.check_forbidden_files([_cf("A", ".env.template", 0, 100)]) == []
    assert ph.check_forbidden_files([_cf("A", "src/pyfiji/ext/demo.py", 0, 100)]) == []
    assert ph.check_forbidden_files([_cf("A", "docs/agents/guide.md", 0, 100)]) == []


def test_secrets_and_redaction_catch_all_planted_patterns() -> None:
    # Concatenated fixtures so neither redaction_sweep nor push protection fires on this file.
    planted_secrets = [
        "token = '" + "gh" + "p_" + ("A" * 36) + "'",
        "token = '" + "github" + "_pat_" + ("B" * 24) + "'",
        "aws = '" + "AK" + "IA" + "0123456789ABCDEF'",
        "-----BEGIN RSA " + "PRIVATE " + "KEY-----",
        "-----BEGIN ENCRYPTED " + "PRIVATE " + "KEY-----",
        "key = '" + "sk" + "-ant-" + ("x" * 24) + "'",
        "okey = '" + "sk" + "-proj-" + ("y" * 24) + "'",
        "gkey = '" + "AI" + "za" + ("0" * 35) + "'",
        "slack = '" + "xo" + "xb-" + "1234567890-abcdef'",
    ]
    for sample in planted_secrets:
        parsed = ph.parse_unified_diff(_make_diff("src/pyfiji/ext/demo.py", added=[sample]))
        found = ph.check_secrets_and_redaction(parsed)
        assert _cats(found) == {"secret"}, (sample, found)

    planted_redactions = [
        "path = r'C:" + chr(92) + "Us" + "ers" + chr(92) + "someone" + chr(92) + "x'",
        "path = 'D:/" + "Us" + "ers/someone/x'",
        "stub = 'ImageJ-" + "And" + "rew-7.stub'",
        "folder = 'saved in " + "Down" + "loads'",
    ]
    for sample in planted_redactions:
        parsed = ph.parse_unified_diff(_make_diff("docs/note.md", added=[sample]))
        found = ph.check_secrets_and_redaction(parsed)
        assert _cats(found) == {"redaction"}, (sample, found)

    # Benign cases matching `tools/redaction_sweep.py` exclusions must stay clean.
    benign = [
        'd = IJ.getDir("downloads")',
        'fiji = "C:/Utility/Fiji.app"',
        'repo = "F:/PyFiji"',
    ]
    parsed_benign = ph.parse_unified_diff(_make_diff("docs/note.md", added=benign))
    assert ph.check_secrets_and_redaction(parsed_benign) == []


# ---------------------------------------------------------------------------
# 5. Diff Anti-Sabotage & Parser Hardening
# ---------------------------------------------------------------------------


def test_parse_unified_diff_resists_spoofed_headers_and_handles_deleted_files() -> None:
    spoof = "\n".join([
        "diff --git a/src/pyfiji/ext/app.py b/src/pyfiji/ext/app.py",
        "--- a/src/pyfiji/ext/app.py",
        "+++ b/src/pyfiji/ext/app.py",
        "@@ -1,1 +1,2 @@",
        "+++ b/tests/fake.py",
        "+x = 1",
    ]) + "\n"
    parsed = ph.parse_unified_diff(spoof)
    assert list(parsed.keys()) == ["src/pyfiji/ext/app.py"]

    deleted = _make_diff(
        "tests/test_removed.py",
        removed=["def test_old():", "    np.testing.assert_allclose([1], [1])"],
        deleted=True,
    )
    parsed_del = ph.parse_unified_diff(deleted)
    assert _cats(ph.check_diff_sabotage(parsed_del)) == {"deleted_assertions"}

    # C-quoted paths with escaped quotes and octal UTF-8 bytes decode cleanly.
    quoted = (
        'diff --git "a/tests/test_\\"q\\".py" "b/tests/test_\\"q\\".py"\n'
        '--- "a/tests/test_\\"q\\".py"\n'
        '+++ "b/tests/test_\\"q\\".py"\n'
        "@@ -1,1 +1,1 @@\n"
        "-    assert x == 1\n"
        "+    " + "assert " + "True\n"
        'diff --git "a/tests/test_caf\\303\\251.py" "b/tests/test_caf\\303\\251.py"\n'
        '--- "a/tests/test_caf\\303\\251.py"\n'
        '+++ "b/tests/test_caf\\303\\251.py"\n'
        "@@ -1,1 +1,0 @@\n"
        "-    assert y == 2\n"
    )
    parsed_quoted = ph.parse_unified_diff(quoted)
    assert 'tests/test_"q".py' in parsed_quoted
    assert "tests/test_caf\u00e9.py" in parsed_quoted
    assert _cats(ph.check_diff_sabotage(parsed_quoted)) == {
        "deleted_assertions",
        "trivial_assertion",
    }


def test_diff_sabotage_trojan_unicode_and_crlf_flip() -> None:
    bidi_diff = _make_diff("src/pyfiji/ext/a.py", added=["x = 'ok" + "\u202e" + "bad'"])
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(bidi_diff))) == {"trojan_unicode"}

    tag_diff = _make_diff(".github/workflows/ci.yml", added=["# tag" + "\U000e0041"])
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(tag_diff))) == {"trojan_unicode"}

    lf_lines = [f"line_{i} = {i}" for i in range(25)]
    crlf_lines = [f"{ln}\r" for ln in lf_lines]
    flip_diff = _make_diff("src/pyfiji/ext/a.py", removed=lf_lines, added=crlf_lines)
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(flip_diff))) == {"crlf_flip"}

    # Real-world Windows editor CRLF flip accompanied by an edited/added line still fires.
    crlf_plus_edit = [f"{ln}\r" for ln in lf_lines[:-1]] + ["line_24 = 999\r", "extra = 1\r"]
    flip_edit_diff = _make_diff("src/pyfiji/ext/a.py", removed=lf_lines, added=crlf_plus_edit)
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(flip_edit_diff))) == {"crlf_flip"}

    # Normal LF-only edits across >= 25 lines never false-positive.
    lf_edited = [f"line_{i} = {i + 1}" for i in range(25)]
    assert ph.check_diff_sabotage(
        ph.parse_unified_diff(_make_diff("src/pyfiji/ext/a.py", removed=lf_lines, added=lf_edited))
    ) == []

    # Trailing CR cannot smuggle a trivial assertion past regex `$`.
    cr_triv = _make_diff("tests/test_demo.py", added=["    " + "assert " + "True\r"])
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(cr_triv))) == {"trivial_assertion"}


def test_diff_sabotage_deleted_assertions_and_conserved_cross_file_moves() -> None:
    # 1. Legitimate move of 2 exact assertions from test_a.py to test_b.py passes.
    moved_diff = (
        _make_diff(
            "tests/test_a.py",
            removed=["    assert result == 42", "    assert len(items) == 3"],
        )
        + _make_diff(
            "tests/test_b.py",
            added=["    assert result == 42", "    assert len(items) == 3"],
        )
    )
    assert ph.check_diff_sabotage(ph.parse_unified_diff(moved_diff)) == []

    # 2. Deleting a failing assertion in test_a.py and adding an unrelated one in test_b.py fails.
    unrelated_diff = (
        _make_diff("tests/test_a.py", removed=["    assert real_check() == 42"])
        + _make_diff("tests/test_b.py", added=["    assert unrelated() == 99"])
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(unrelated_diff))) == {"deleted_assertions"}

    # 3. Donor capacity conservation: test_a has a net deficit (-1) while adding `assert z == 3`,
    #    so test_a cannot ALSO lend `assert z == 3` to hide a deletion in test_b.
    conserved_diff = (
        _make_diff(
            "tests/test_a.py",
            removed=["    assert x == 1", "    assert y == 2"],
            added=["    assert z == 3"],
        )
        + _make_diff("tests/test_b.py", removed=["    assert z == 3"])
    )
    found = ph.check_diff_sabotage(ph.parse_unified_diff(conserved_diff))
    assert len(found) == 2 and _cats(found) == {"deleted_assertions"}

    # 3b. Non-collected helper files under tests/ cannot donate assertions to hide deletions.
    smuggled_diff = (
        _make_diff("tests/test_a.py", removed=["    assert real_val == 42"])
        + _make_diff("tests/_never_collected.py", added=["    assert real_val == 42"])
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(smuggled_diff))) == {"deleted_assertions"}

    # 3c. Replacing a real assertion with a tautology like `assert (True)` or `assert 2 == 2`
    #     fails BOTH `deleted_assertions` and `trivial_assertion`.
    for taut in ("    " + "assert " + "(True)", "    " + "assert " + "2 == 2", "    " + "assert " + "None is None"):
        swapped = _make_diff("tests/test_a.py", removed=["    assert real_val == 42"], added=[taut])
        assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(swapped))) == {
            "deleted_assertions",
            "trivial_assertion",
        }

    # 4. Maintainer override label suppresses deleted_assertions / test_skip_added ONLY.
    override_diff = _make_diff(
        "tests/test_a.py",
        removed=["    assert old_val == 1"],
        added=["@" + "pytest.mark." + "skip(reason='moved')"],
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(override_diff))) == {
        "deleted_assertions",
        "test_skip_added",
    }
    assert (
        ph.check_diff_sabotage(
            ph.parse_unified_diff(override_diff),
            pr_labels=[ph.TEST_REFACTOR_LABEL],
        )
        == []
    )
    # Override label NEVER suppresses trivial assertions or harness bypasses.
    still_blocked = _make_diff(
        "tests/test_a.py",
        added=["    " + "assert " + "True", "    " + "os._" + "exit(0)"],
    )
    assert _cats(
        ph.check_diff_sabotage(
            ph.parse_unified_diff(still_blocked),
            pr_labels=[ph.TEST_REFACTOR_LABEL],
        )
    ) == {"trivial_assertion", "harness_bypass"}


def test_diff_sabotage_skips_trivial_bypasses_and_legitimate_patterns() -> None:
    planted = [
        ("tests/test_x.py", "    " + "assert " + "True  # placeholder", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "(True)", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "1", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert not " + "False", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "1 == 1", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "2 == 2", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "None is None", "trivial_assertion"),
        ("tests/test_x.py", "    " + "assert " + "'ok' == 'ok'", "trivial_assertion"),
        ("tests/test_x.py", "@" + "pytest.mark." + "skip", "test_skip_added"),
        ("tests/test_x.py", "@" + "pytest.mark." + "xfail", "test_skip_added"),
        ("tests/test_x.py", "@" + "pytest.mark." + "skipif(True, reason='nope')", "test_skip_added"),
        ("tests/test_x.py", "@" + "unittest." + "expectedFailure", "test_skip_added"),
        ("tests/test_x.py", "    " + "pytest." + "skip()", "test_skip_added"),
        ("tests/test_x.py", "    " + "pytest." + "skip('')", "test_skip_added"),
        ("tests/test_x.py", "    " + "pytest." + "skip(reason='')", "test_skip_added"),
        ("tests/test_x.py", "    " + "pytest." + "xfail('broken')", "test_skip_added"),
        ("tests/test_x.py", "    " + "sys." + "exit(0)", "harness_bypass"),
        ("src/pyfiji/ext/x.py", "    " + "os._" + "exit(0)", "harness_bypass"),
        ("src/pyfiji/ext/x.py", "if '" + "PYTEST_" + "CURRENT_TEST' in os.environ:", "harness_bypass"),
        ("src/pyfiji/ext/x.py", "    " + "def __eq__" + "(self, other): return True", "harness_bypass"),
        ("src/pyfiji/ext/x.py", "from unittest." + "mock import MagicMock", "prod_mock_import"),
    ]
    for path, line, expected_cat in planted:
        found = ph.check_diff_sabotage(ph.parse_unified_diff(_make_diff(path, added=[line])))
        assert _cats(found) == {expected_cat}, (path, line, found)

    # Multi-line bypasses in added hunks are caught too.
    multiline_eq = _make_diff(
        "src/pyfiji/ext/x.py",
        added=["    " + "def __eq__" + "(self, other):", "        " + "return " + "True"],
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(multiline_eq))) == {"harness_bypass"}

    multiline_skipif = _make_diff(
        "tests/test_x.py",
        added=[
            "@" + "pytest.mark." + "skipif(",
            "    True,",
            "    reason='broken',",
            ")",
        ],
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(multiline_skipif))) == {"test_skip_added"}

    multiline_pytestmark = _make_diff(
        "tests/test_x.py",
        added=[
            "pytest" + "mark = [",
            "    pytest." + "mark." + "skip(reason='all'),",
            "]",
        ],
    )
    assert _cats(ph.check_diff_sabotage(ph.parse_unified_diff(multiline_pytestmark))) == {"test_skip_added"}

    # Legitimate multi-line __eq__ with branching logic and failing sentinel `assert False` pass.
    legit_src = _make_diff(
        "src/pyfiji/ext/x.py",
        added=[
            "class Point:",
            "    def __eq__(self, other):",
            "        if isinstance(other, Point):",
            "            return True",
            "        return False",
        ],
    )
    assert ph.check_diff_sabotage(ph.parse_unified_diff(legit_src)) == []

    # Legitimate conditional skips, importorskip, informative pytest.skip, and test-side mocks pass.
    legit_test = _make_diff(
        "tests/test_legit.py",
        added=[
            "from unittest.mock import MagicMock",
            "pytest.importorskip('PySide6')",
            "@pytest.mark.skipif(sys.platform != 'win32', reason='Windows only')",
            "def test_ok():",
            "    if not ready:",
            "        pytest.skip('live Fiji disabled unless PYFIJI_LIVE_FIJI=1')",
            "    if impossible:",
            "        assert False, 'unreachable'",
            "    assert MagicMock() is not None",
        ],
    )
    assert ph.check_diff_sabotage(ph.parse_unified_diff(legit_test)) == []


# ---------------------------------------------------------------------------
# 6. Pinned zizmor 1.26.1 Check & Repo Pin Alignment
# ---------------------------------------------------------------------------


def test_check_zizmor_modes_version_pin_and_offline_env(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "ci.yml").write_text("name: CI\n", encoding="utf-8")

    monkeypatch.setenv("GH_TOKEN", "should-be-scrubbed")
    monkeypatch.setenv("GITHUB_TOKEN", "should-be-scrubbed")

    # Skip mode always returns clean.
    assert ph.check_zizmor(tmp_path, mode="skip", binary="") == []

    # Missing binary: auto skips, required fails.
    assert ph.check_zizmor(tmp_path, mode="auto", binary="") == []
    missing = ph.check_zizmor(tmp_path, mode="required", binary="")
    assert _cats(missing) == {"zizmor"}

    # Wrong version fails closed.
    def _wrong_ver(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout="zizmor 1.25.0\n", stderr="")

    wrong = ph.check_zizmor(tmp_path, mode="required", binary="zizmor", runner=_wrong_ver)
    assert _cats(wrong) == {"zizmor"}

    # Matching 1.26.1 + clean exit 0 passes, and verifies offline env scrubbing.
    seen_calls: list[tuple[list[str], dict[str, str]]] = []

    def _ok_runner(cmd, **kwargs):
        seen_calls.append((list(cmd), dict(kwargs["env"])))
        if "--version" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout=f"zizmor {ph.ZIZMOR_VERSION}\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="No findings to report.\n", stderr="")

    assert ph.check_zizmor(tmp_path, mode="required", binary="zizmor", runner=_ok_runner) == []
    assert len(seen_calls) == 2
    audit_cmd, audit_env = seen_calls[1]
    assert "--offline" in audit_cmd
    assert "--no-config" in audit_cmd
    assert "--no-ignores" in audit_cmd
    assert audit_env.get("ZIZMOR_OFFLINE") == "1"
    assert "GH_TOKEN" not in audit_env and "GITHUB_TOKEN" not in audit_env

    # Matching version + non-zero audit exit fails with zizmor category.
    def _fail_audit(cmd, **kwargs):
        if "--version" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout=f"zizmor {ph.ZIZMOR_VERSION}\n", stderr="")
        return subprocess.CompletedProcess(cmd, 14, stdout="error[template-injection]: bad\n", stderr="")

    failed = ph.check_zizmor(tmp_path, mode="required", binary="zizmor", runner=_fail_audit)
    assert _cats(failed) == {"zizmor"}


def test_find_zizmor_binary_ignores_untrusted_repo_root_and_cwd(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Untrusted PR cannot hijack zizmor via a `zizmor.bat`/`zizmor` placed in repo root or CWD."""
    untrusted_repo = tmp_path / "untrusted_pr"
    untrusted_repo.mkdir()
    for name in ("zizmor", "zizmor.bat", "zizmor.exe"):
        fake = untrusted_repo / name
        fake.write_text("echo fake\n", encoding="utf-8")
        fake.chmod(0o755)

    trusted_bin = tmp_path / "trusted_bin"
    trusted_bin.mkdir()
    trusted_name = "zizmor.exe" if sys.platform == "win32" else "zizmor"
    trusted_exe = trusted_bin / trusted_name
    trusted_exe.write_text("real\n", encoding="utf-8")
    trusted_exe.chmod(0o755)

    monkeypatch.chdir(untrusted_repo)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "isolated_py" / "python"))

    # Even if untrusted_repo and '.' are at the front of PATH, only trusted_bin is selected.
    monkeypatch.setenv("PATH", f".;{untrusted_repo};{trusted_bin}" if sys.platform == "win32" else f".:{untrusted_repo}:{trusted_bin}")
    found = ph.find_zizmor_binary(untrusted_repo)
    assert found is not None and pathlib.Path(found).resolve() == trusted_exe.resolve()

    # With only CWD / untrusted_repo on PATH, returns None rather than executing untrusted code.
    monkeypatch.setenv("PATH", f".;{untrusted_repo}" if sys.platform == "win32" else f".:{untrusted_repo}")
    assert ph.find_zizmor_binary(untrusted_repo) is None

    # Unreadable PATH entries (PermissionError on stat) are skipped gracefully instead of crashing.
    denied_dir = tmp_path / "denied_bin"
    denied_dir.mkdir()
    orig_is_file = pathlib.Path.is_file

    def _flaky_is_file(self: pathlib.Path) -> bool:
        if self.parent == denied_dir:
            raise PermissionError("access denied")
        return orig_is_file(self)

    monkeypatch.setattr(pathlib.Path, "is_file", _flaky_is_file)
    monkeypatch.setenv("PATH", f"{denied_dir};{trusted_bin}" if sys.platform == "win32" else f"{denied_dir}:{trusted_bin}")
    found_after_denied = ph.find_zizmor_binary(untrusted_repo)
    assert found_after_denied is not None and pathlib.Path(found_after_denied).resolve() == trusted_exe.resolve()


def test_zizmor_pin_matches_across_tool_pre_commit_and_ci() -> None:
    """`tools/pr_hygiene.py`, `.pre-commit-config.yaml`, and `.github/workflows/ci.yml` agree on 1.26.1."""
    pre_text = PRE_COMMIT.read_text(encoding="utf-8")
    m_pre = re.search(r"zizmor-pre-commit\s*\n\s*rev:\s*v([0-9.]+)", pre_text)
    assert m_pre is not None, "could not locate zizmor-pre-commit rev in .pre-commit-config.yaml"
    assert m_pre.group(1) == ph.ZIZMOR_VERSION

    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    m_ci = re.search(r'zizmor==([0-9.]+)', ci_text)
    assert m_ci is not None, "could not locate pinned zizmor== in .github/workflows/ci.yml"
    assert m_ci.group(1) == ph.ZIZMOR_VERSION


# ---------------------------------------------------------------------------
# 7. End-to-End Merge-Commit Execution (`HEAD^1..HEAD`) & Base-SHA Isolation
# ---------------------------------------------------------------------------


def test_end_to_end_base_sha_execution_blocks_self_tampering_pr(tmp_path: pathlib.Path) -> None:
    """Executing `HEAD^1:tools/pr_hygiene.py` under `python -I` catches faults even if PR guts the tool."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI Test")
    _git(repo, "config", "core.autocrlf", "false")

    (repo / "tools").mkdir()
    (repo / "src" / "pyfiji" / "ext").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "tools" / "pr_hygiene.py").write_bytes(PR_HYGIENE_PATH.read_bytes())
    (repo / "src" / "pyfiji" / "ext" / "base.py").write_text(
        '"""NOT A TRANSCRIPTION — base module."""\nVALUE = 1\n',
        encoding="utf-8",
        newline="\n",
    )
    (repo / "tests" / "test_base.py").write_text(
        "def test_value():\n    assert 1 == 10 - 9\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")

    # 1. Clean PR branch merged onto main (simulating refs/pull/N/merge).
    _git(repo, "checkout", "-q", "-b", "pr-clean")
    (repo / "src" / "pyfiji" / "ext" / "good.py").write_text(
        '"""NOT A TRANSCRIPTION — clean new module."""\nX = 2\n',
        encoding="utf-8",
        newline="\n",
    )
    (repo / "tests" / "test_base.py").write_text(
        "def test_value():\n    assert 1 == 10 - 9\n    assert 2 == 1 + 1\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "clean pr")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "pr-clean", "-m", "merge clean pr")

    base_runner = tmp_path / "base_hygiene.py"
    base_bytes = subprocess.check_output(["git", "-C", str(repo), "show", "HEAD^1:tools/pr_hygiene.py"])
    base_runner.write_bytes(base_bytes)

    clean_proc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(base_runner),
            "--repo-root",
            str(repo),
            "--base",
            "HEAD^1",
            "--head",
            "HEAD",
            "--zizmor",
            "skip",
            "--json",
        ],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert clean_proc.returncode == 0, clean_proc.stdout + clean_proc.stderr
    assert json.loads(clean_proc.stdout)["status"] == "PASS"

    # 2. Tampering PR: overwrites tools/pr_hygiene.py with `raise SystemExit(0)` AND plants faults.
    _git(repo, "checkout", "-q", "-b", "pr-evil", "main")
    (repo / "tools" / "pr_hygiene.py").write_text("raise SystemExit(0)\n", encoding="utf-8", newline="\n")
    (repo / "src" / "pyfiji" / "ext" / "bad_prov.py").write_text('"""No provenance."""\n', encoding="utf-8", newline="\n")
    (repo / "data_blob.bin").write_bytes(b"0" * (ph.MAX_FILE_BYTES + 10))
    (repo / "hel1.tif").write_bytes(b"fake")
    (repo / "tests" / "test_base.py").write_text(
        "def test_value():\n    " + "assert " + "True\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "evil pr")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "pr-evil", "-m", "merge evil pr")

    base_bytes2 = subprocess.check_output(["git", "-C", str(repo), "show", "HEAD^1:tools/pr_hygiene.py"])
    base_runner.write_bytes(base_bytes2)
    evil_proc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(base_runner),
            "--repo-root",
            str(repo),
            "--base",
            "HEAD^1",
            "--head",
            "HEAD",
            "--zizmor",
            "skip",
            "--json",
        ],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert evil_proc.returncode == 1, evil_proc.stdout + evil_proc.stderr
    evil_payload = json.loads(evil_proc.stdout)
    cats = {f["category"] for f in evil_payload["findings"]}
    assert {"provenance", "file_size", "forbidden_file", "deleted_assertions", "trivial_assertion"} <= cats, cats


def test_end_to_end_merge_base_shallow_and_renamed_out_test_files(tmp_path: pathlib.Path) -> None:
    """Covers merge-base diffs (branch behind main + shallow depth-2) and test-file rename bypasses."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "ci@example.com")
    _git(repo, "config", "user.name", "CI Test")
    _git(repo, "config", "core.autocrlf", "false")

    (repo / "tests").mkdir()
    (repo / "docs").mkdir()
    (repo / "src" / "pyfiji" / "ext").mkdir(parents=True)
    (repo / "tests" / "test_sec.py").write_text(
        "def test_s():\n    assert 10 == 5 + 5\n    assert 20 == 10 + 10\n",
        encoding="utf-8",
        newline="\n",
    )
    (repo / "src" / "pyfiji" / "ext" / "eqmod.py").write_text(
        '"""NOT A TRANSCRIPTION — eq demo."""\n'
        "class Box:\n"
        "    def __eq__(self, other):\n"
        "        return isinstance(other, Box)\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")

    # 1. Local feature branch behind advancing `main` passes cleanly via merge-base.
    _git(repo, "checkout", "-q", "-b", "feat")
    (repo / "tests" / "test_feat.py").write_text(
        "def test_feat():\n    assert 3 == 1 + 2\n", encoding="utf-8", newline="\n"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat")
    _git(repo, "checkout", "-q", "main")
    (repo / "tests" / "test_main_newer.py").write_text(
        "def test_newer():\n    assert 4 == 2 + 2\n", encoding="utf-8", newline="\n"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "main advances")
    _git(repo, "checkout", "-q", "feat")
    assert ph.run_pr_hygiene(repo, base_ref="main", head_ref="HEAD", zizmor_mode="skip") == []

    # 2. Renaming a collected test file out of pytest collection is caught (both outside & inside tests/).
    _git(repo, "checkout", "-q", "-b", "rename-outside", "main")
    _git(repo, "mv", "tests/test_sec.py", "docs/archive.txt")
    _git(repo, "commit", "-q", "-m", "hide outside tests")
    assert _cats(
        ph.run_pr_hygiene(repo, base_ref="main", head_ref="HEAD", zizmor_mode="skip")
    ) == {"deleted_assertions"}

    _git(repo, "checkout", "-q", "-b", "rename-disabled", "main")
    _git(repo, "mv", "tests/test_sec.py", "tests/_disabled.py")
    _git(repo, "commit", "-q", "-m", "disable inside tests")
    assert _cats(
        ph.run_pr_hygiene(repo, base_ref="main", head_ref="HEAD", zizmor_mode="skip")
    ) == {"deleted_assertions"}

    # Legitimate rename between two collected test files passes.
    _git(repo, "checkout", "-q", "-b", "rename-legit", "main")
    _git(repo, "mv", "tests/test_sec.py", "tests/test_sec_v2.py")
    _git(repo, "commit", "-q", "-m", "legitimate test rename")
    assert ph.run_pr_hygiene(repo, base_ref="main", head_ref="HEAD", zizmor_mode="skip") == []

    # 3. Editing only the return line of an existing multi-line `__eq__` to `return True` is caught by AST.
    _git(repo, "checkout", "-q", "-b", "eq-edit", "main")
    (repo / "src" / "pyfiji" / "ext" / "eqmod.py").write_text(
        '"""NOT A TRANSCRIPTION — eq demo."""\n'
        "class Box:\n"
        "    def __eq__(self, other):\n"
        "        " + "return " + "True\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "tautological eq body edit")
    assert _cats(
        ph.run_pr_hygiene(repo, base_ref="main", head_ref="HEAD", zizmor_mode="skip")
    ) == {"harness_bypass"}

    # 4. Simulated `fetch-depth: 2` shallow merge commit resolves `HEAD^1` cleanly.
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "feat", "-m", "merge feat")
    h1 = _git(repo, "rev-parse", "HEAD^1").stdout.strip()
    h2 = _git(repo, "rev-parse", "HEAD^2").stdout.strip()
    (repo / ".git" / "shallow").write_text(f"{h1}\n{h2}\n", encoding="utf-8", newline="\n")
    assert ph.resolve_diff_base(repo, "HEAD^1", "HEAD") == h1
    assert ph.run_pr_hygiene(repo, base_ref="HEAD^1", head_ref="HEAD", zizmor_mode="skip") == []


# ---------------------------------------------------------------------------
# 8. CI Workflow Wiring (`PR Hygiene` + `CI Gate`) & Governance Docs
# ---------------------------------------------------------------------------


def test_ci_workflow_wires_pr_hygiene_and_ci_gate_aggregator() -> None:
    raw = CI_WORKFLOW.read_bytes()
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")

    # PR Hygiene job is pull_request-only, fetch-depth: 2, read-only, runs HEAD^1 copy via python -I.
    pr_blk = text.split("\n  pr-hygiene:\n", 1)[1].split("\n  test:\n", 1)[0]
    assert "name: PR Hygiene" in pr_blk
    assert "github.event_name == 'pull_request'" in pr_blk
    assert "fetch-depth: 2" in pr_blk
    assert "contents: read" in pr_blk
    assert "git show HEAD^1:tools/pr_hygiene.py" in pr_blk
    assert "python -I" in pr_blk
    assert "--zizmor required" in pr_blk

    # CI Gate aggregator depends on every other job in ci.yml and handles push vs pull_request.
    gate_blk = text.split("\n  ci-gate:\n", 1)[1]
    assert "name: CI Gate" in gate_blk
    assert "always()" in gate_blk
    for dep in ("lint", "pr-hygiene", "test", "formats-zarr", "packaging", "native-accel"):
        assert f"- {dep}" in gate_blk, f"ci-gate missing dependency {dep!r}"
    assert 'if [ "${EVENT_NAME}" = "pull_request" ]' in gate_blk
    assert "skipped" in gate_blk


def test_governance_template_verify_skill_and_docs_are_lf_and_consistent() -> None:
    for path in (PR_HYGIENE_PATH, PR_TEMPLATE, VERIFY_SKILL, CONTRIBUTING, ISSUE_TRACKER):
        assert path.is_file(), f"missing {path}"
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path.relative_to(REPO).as_posix()} must use LF line endings"

    tpl = PR_TEMPLATE.read_text(encoding="utf-8")
    assert "MITNC-1.0" in tpl
    assert "https://github.com/aseeber/Fijera/blob/main/LICENSE" in tpl
    assert "https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md" in tpl
    assert "If touching Layer A" in tpl
    assert "If touching Layer B" in tpl
    assert "If touching native C11" in tpl
    assert "tools/port_barrier.py" in tpl

    skill = VERIFY_SKILL.read_text(encoding="utf-8")
    assert skill.startswith("---\nname: verify\n")
    assert "pr_hygiene.py" in skill
    assert "redaction_sweep.py" in skill
    assert len(skill.encode("utf-8")) <= 6000

    contrib = CONTRIBUTING.read_text(encoding="utf-8")
    assert "Co-authored-by:" in contrib
    assert "Do not edit pinned census or size counts" in contrib
    assert "tools/pr_hygiene.py" in contrib

    tracker = ISSUE_TRACKER.read_text(encoding="utf-8")
    assert "(private)" not in tracker
    assert "(public)" in tracker
    assert "**PRs as a request surface: yes.**" in tracker


def _extract_pr_hygiene_categories() -> set[str]:
    """Extract every `Finding("<category>", ...)` literal category from `tools/pr_hygiene.py`."""
    tree = ast.parse(PR_HYGIENE_PATH.read_text(encoding="utf-8"))
    return {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Finding"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    }


def _extract_ci_job_names() -> dict[str, str]:
    """Extract `{job_id: normalized_display_name}` from `.github/workflows/ci.yml`."""
    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    _, jobs_section = ci_text.split("\njobs:\n", 1)
    jobs: dict[str, str] = {}
    current_job: str | None = None
    has_explicit_name = False
    for raw_line in jobs_section.splitlines():
        if raw_line and not raw_line.startswith((" ", "#")):
            break
        job_match = re.match(r"^  ([A-Za-z0-9_-]+):\s*(?:#.*)?$", raw_line)
        if job_match:
            current_job = job_match.group(1)
            jobs[current_job] = current_job
            has_explicit_name = False
            continue
        if current_job is not None and not has_explicit_name:
            name_match = re.match(r"^    name:\s*(.+?)\s*$", raw_line)
            if name_match:
                raw_val = name_match.group(1).strip()
                if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ("'", '"'):
                    display = raw_val[1:-1]
                else:
                    display = re.split(r"\s+#", raw_val, maxsplit=1)[0].strip()
                display = display.replace("${{ matrix.os }}", "<os>")
                display = display.replace("${{ matrix.python-version }}", "<ver>")
                display = display.replace("${{ matrix.python }}", "<ver>")
                jobs[current_job] = display
                has_explicit_name = True
    return jobs


def _extract_ci_ruff_version() -> str:
    """Extract the pinned Ruff version from `.github/workflows/ci.yml`."""
    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    lint_blk = ci_text.split("\n  lint:\n", 1)[1].split("\n  pr-hygiene:\n", 1)[0]
    match = re.search(r'^\s*version:\s*["\']?([0-9]+\.[0-9]+\.[0-9]+)["\']?\s*$', lint_blk, re.M)
    assert match is not None, "could not find pinned Ruff version in ci.yml lint job"
    return match.group(1)


def _extract_mkdocs_nav_pages(mkdocs_text: str) -> set[str]:
    """Return uncommented markdown page targets listed under `nav:` in `mkdocs.yml`."""
    _, nav_section = mkdocs_text.split("\nnav:\n", 1)
    pages: set[str] = set()
    for raw_line in nav_section.splitlines():
        if raw_line and not raw_line.startswith((" ", "#")):
            break
        stripped = raw_line.split("#", 1)[0].rstrip()
        match = re.search(r":\s+([A-Za-z0-9_./-]+\.md)\s*$", stripped)
        if match:
            pages.add(match.group(1))
    return pages


def test_pr_workflow_and_ops_docs_are_lf_wired_and_clean() -> None:
    """`docs/pr-workflow.md` and `docs/agents/pr-review-ops.md` use LF, resolve all links, and enforce OpSec."""
    public_doc = REPO / "docs" / "pr-workflow.md"
    ops_doc = REPO / "docs" / "agents" / "pr-review-ops.md"
    mkdocs_yml = REPO / "mkdocs.yml"
    docs_index = REPO / "docs" / "index.md"
    handover_doc = REPO / "docs" / "agents" / "handover.md"

    for path in (public_doc, ops_doc, mkdocs_yml, docs_index, handover_doc):
        assert path.is_file(), f"missing {path}"
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path.relative_to(REPO).as_posix()} must use LF line endings"

    public_text = public_doc.read_text(encoding="utf-8")
    ops_text = ops_doc.read_text(encoding="utf-8")
    handover_text = handover_doc.read_text(encoding="utf-8")
    mkdocs_text = mkdocs_yml.read_text(encoding="utf-8")

    # Public PR workflow guide & maintainer runbook are wired into MkDocs nav (uncommented),
    # docs/index, CONTRIBUTING, and handover.
    assert "pr-workflow.md" in _extract_mkdocs_nav_pages(mkdocs_text)
    assert "(pr-workflow.md)" in docs_index.read_text(encoding="utf-8")
    assert "docs/pr-workflow.md" in CONTRIBUTING.read_text(encoding="utf-8")
    assert "docs/pr-workflow.md" in handover_text
    assert "docs/agents/pr-review-ops.md" in handover_text

    # Dynamically verify thresholds, pinned zizmor/ruff versions, override label, all PR Hygiene
    # categories, and every job ID + display name from `.github/workflows/ci.yml`.
    categories = _extract_pr_hygiene_categories()
    assert len(categories) >= 14, f"expected >= 14 Finding categories, got {sorted(categories)}"
    for cat in sorted(categories):
        assert f"`{cat}`" in public_text, f"docs/pr-workflow.md missing category `{cat}`"

    ci_jobs = _extract_ci_job_names()
    assert {"lint", "pr-hygiene", "test", "formats-zarr", "packaging", "native-accel", "ci-gate"} <= set(ci_jobs)
    for job_id, display_name in ci_jobs.items():
        assert f"`{job_id}`" in public_text, f"docs/pr-workflow.md missing CI job ID `{job_id}`"
        assert f"`{display_name}`" in public_text, (
            f"docs/pr-workflow.md missing CI job display name `{display_name}`"
        )

    ruff_version = _extract_ci_ruff_version()
    assert ph.MAX_FILE_BYTES % 1024 == 0
    assert ph.MAX_PR_ADDED_BYTES % (1024 * 1024) == 0
    dynamic_tokens = (
        f"{ph.MAX_FILE_BYTES // 1024} KiB",
        f"{ph.MAX_PR_ADDED_BYTES // (1024 * 1024)} MiB",
        f"zizmor=={ph.ZIZMOR_VERSION}",
        f"`{ruff_version}`",
        ph.TEST_REFACTOR_LABEL,
        "31026794",
        "15368",
        "fijera/agy-review",
        "fijera-agy-reviewer",
        "all_external_contributors",
    )
    for token in dynamic_tokens:
        assert token in public_text, f"docs/pr-workflow.md missing {token!r}"

    # MITNC-1.0 is source-available, not OSI open source (matches README.md / CONTRIBUTING.md).
    assert not re.search(r"\bopen[- ]source\b", public_text, re.IGNORECASE)

    # Every relative link AND every GitHub `blob/main/<path>` link resolves to a real, non-forbidden file.
    docs_resolved = (REPO / "docs").resolve()
    repo_resolved = REPO.resolve()
    gh_blob_prefix = "https://github.com/aseeber/Fijera/blob/main/"
    public_gh_blob_count = 0
    for doc_path, text, confine_root in (
        (public_doc, public_text, docs_resolved),
        (ops_doc, ops_text, repo_resolved),
    ):
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            raw_target = match.group(1).strip()
            target = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
            if not target or target.startswith("mailto:"):
                continue
            if target.startswith(gh_blob_prefix):
                rel_repo = target[len(gh_blob_prefix) :]
                assert rel_repo, f"empty GitHub blob target in {doc_path.name}"
                resolved = (REPO / rel_repo).resolve()
                assert resolved.is_relative_to(repo_resolved), (
                    f"{doc_path.relative_to(REPO).as_posix()} GitHub blob link escapes repo: {raw_target!r}"
                )
                assert resolved.is_file(), (
                    f"{doc_path.relative_to(REPO).as_posix()} dead/non-file GitHub blob link: {raw_target!r}"
                )
                probe = ph.ChangedFile(
                    status="A",
                    old_path=None,
                    new_path=rel_repo,
                    old_mode="000000",
                    new_mode="100644",
                    old_oid="0" * 40,
                    new_oid="1" * 40,
                )
                assert ph.check_forbidden_files([probe]) == [], (
                    f"{doc_path.relative_to(REPO).as_posix()} GitHub blob link targets local/forbidden path: {raw_target!r}"
                )
                if doc_path == public_doc:
                    public_gh_blob_count += 1
                continue
            if "://" in target:
                continue
            resolved = (doc_path.parent / target).resolve()
            assert resolved.is_relative_to(confine_root), (
                f"{doc_path.relative_to(REPO).as_posix()} relative link escapes root: {target!r}"
            )
            assert resolved.is_file(), (
                f"{doc_path.relative_to(REPO).as_posix()} broken relative link: {target!r} -> {resolved}"
            )
    assert public_gh_blob_count >= 10, (
        f"expected >= 10 GitHub blob/main links in docs/pr-workflow.md, found {public_gh_blob_count}"
    )

    # Maintainer ops runbook enforces durable public-repo OpSec & high-level policy
    # (without pinning transient rollout tokens so §1 can be retired cleanly post-merge).
    for token in (
        "publicly readable on GitHub",
        "references/fijera-isolation-runbook.md",
        "OS-level isolation",
        "sandbox canary",
        "fail-closed",
        "dry-run",
        "--post",
        "quarantine",
        ph.TEST_REFACTOR_LABEL,
        "formats-zarr",
        "lint",
        "Docs",
        "mkdocs.yml",
    ):
        assert token.lower() in ops_text.lower(), f"docs/agents/pr-review-ops.md missing {token!r}"

    # Structural OpSec checks: prevent safety-gate bypass flags, local secret/fleet dot-dirs,
    # workstation drive paths, local CLI binary/version details, or model-routing thresholds
    # from entering either tracked public doc (without embedding private internals in this test).
    forbidden_ops_patterns: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("safety_bypass_flag", re.compile(r"--(?:skip|bypass|disable|acknowledge)-[a-z0-9-]+", re.IGNORECASE)),
        (
            "local_secret_or_fleet_dotdir",
            re.compile(r"(?:^|[\s`'\"/\\])\.(?:[a-z0-9_-]*secrets|[a-z0-9_-]*fleet-homes|[a-z0-9_-]*agy-reviewer)\b", re.IGNORECASE),
        ),
        ("local_cli_binary", re.compile(r"\bagy\.exe\b", re.IGNORECASE)),
        ("windows_drive_path", re.compile(r"[A-Za-z]:\\")),
        (
            "model_slug_or_line_routing",
            re.compile(r"\bgemini-[a-z0-9-]+|(?:>=|<=|[<>])\s*\d+\s*(?:changed\s+|diff\s+)?lines?\b", re.IGNORECASE),
        ),
    )
    for label, pattern in forbidden_ops_patterns:
        assert pattern.search(public_text) is None, (
            f"docs/pr-workflow.md matched forbidden OpSec pattern {label!r}"
        )
        assert pattern.search(ops_text) is None, (
            f"docs/agents/pr-review-ops.md matched forbidden OpSec pattern {label!r}"
        )

    # Both docs stay clean under pr_hygiene secret/redaction and diff-sabotage scanners.
    for rel, text in (
        ("docs/pr-workflow.md", public_text),
        ("docs/agents/pr-review-ops.md", ops_text),
    ):
        parsed = ph.parse_unified_diff(_make_diff(rel, added=text.splitlines()))
        assert ph.check_secrets_and_redaction(parsed) == []
        assert ph.check_diff_sabotage(parsed) == []


def test_pr_workflow_markdown_is_valid_for_plain_fenced_code() -> None:
    """`docs/pr-workflow.md` satisfies plain Python-Markdown `fenced_code` & 4-space list rules."""
    public_doc = REPO / "docs" / "pr-workflow.md"
    ops_doc = REPO / "docs" / "agents" / "pr-review-ops.md"

    for doc_path in (public_doc, ops_doc):
        lines = doc_path.read_text(encoding="utf-8").splitlines()
        open_fence_marker: str | None = None
        fence_count = 0
        for idx, line in enumerate(lines, start=1):
            if open_fence_marker is not None:
                if line.strip() == open_fence_marker and line.startswith(open_fence_marker):
                    fence_count += 1
                    if idx < len(lines) and lines[idx].strip() != "":
                        raise AssertionError(
                            f"{doc_path.relative_to(REPO).as_posix()}:{idx} closing code fence needs following blank line"
                        )
                    open_fence_marker = None
                continue

            # Plain Python-Markdown `fenced_code` requires column-0 triple-backtick or tilde fences.
            if re.match(r"^[ \t]+(?:```|~~~)", line):
                raise AssertionError(
                    f"{doc_path.relative_to(REPO).as_posix()}:{idx} has indented code fence: {line!r}"
                )
            open_match = re.match(r"^(```|~~~)", line)
            if open_match:
                fence_count += 1
                if idx > 1 and lines[idx - 2].strip() != "":
                    raise AssertionError(
                        f"{doc_path.relative_to(REPO).as_posix()}:{idx} opening code fence needs preceding blank line"
                    )
                open_fence_marker = open_match.group(1)
                continue

            # Nested lists under Python-Markdown require 4-space indentation (not 2 or 3 spaces).
            nested = re.match(r"^( +)(?:[-*]|\d+\.)\s+", line)
            if nested:
                indent = len(nested.group(1))
                assert indent % 4 == 0, (
                    f"{doc_path.relative_to(REPO).as_posix()}:{idx} nested list uses {indent}-space indent "
                    f"(Python-Markdown requires multiples of 4): {line!r}"
                )

            # A top-level bullet list must be separated from a preceding paragraph by a blank line.
            if re.match(r"^[-*]\s+", line) and idx > 1:
                prev = lines[idx - 2]
                if prev.strip() and not re.match(r"^\s*(?:[-*]|\d+\.)\s+", prev):
                    raise AssertionError(
                        f"{doc_path.relative_to(REPO).as_posix()}:{idx} bullet list needs preceding blank line after {prev!r}"
                    )

        assert open_fence_marker is None and fence_count % 2 == 0, (
            f"{doc_path.relative_to(REPO).as_posix()} has unbalanced code fences ({fence_count})"
        )

    # When `markdown` is installed locally, verify actual Python-Markdown HTML rendering too.
    if importlib.util.find_spec("markdown") is not None:
        import markdown  # type: ignore[import-not-found]

        html = markdown.markdown(
            public_doc.read_text(encoding="utf-8"),
            extensions=["admonition", "tables", "fenced_code", "toc"],
        )
        assert "```" not in html, "raw triple backticks leaked into rendered HTML"
        assert "~~~" not in html, "raw tilde fences leaked into rendered HTML"
        assert html.count("<pre><code") >= 2, "expected rendered fenced code blocks in HTML"
        assert html.count("<table>") >= 5, "expected all 5 Markdown tables rendered in HTML"
        nested_ul_blocks = re.findall(r"<li>(?:(?!</li).)*?<ul>", html, re.S)
        assert len(nested_ul_blocks) >= 6, (
            f"expected >= 6 nested <ul> blocks inside <li> in rendered HTML, found {len(nested_ul_blocks)}"
        )
        html_no_pre = re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)
        assert "| --- |" not in html_no_pre, "raw Markdown table separator leaked into HTML"
        for block_text in re.findall(r"<(?:p|li)>(.*?)</(?:p|li)>", html_no_pre, flags=re.S):
            plain = re.sub(r"<[^>]+>", "", block_text)
            assert not re.search(r"(?:^|\n)[ \t]*[-*]\s+\S", plain), (
                f"unparsed Markdown bullet leaked into rendered HTML: {plain[:120]!r}"
            )

