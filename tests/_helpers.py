"""Zero-Qt shared helpers for PyFiji / Fijera tests.

This module deliberately uses only the Python standard library so any test —
including display-free zero-Qt suites running under ``--noconftest`` or bare
installs without ``PySide6`` — can import it without loading Qt or ``pytest``.
"""
from __future__ import annotations

import ast
import csv
import os
import pathlib
from collections.abc import Mapping

REPO_ROOT: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT: pathlib.Path = REPO_ROOT / "src"
WAYFINDER_DIR: pathlib.Path = REPO_ROOT / "docs" / "wayfinder"
IJ1_SRC_ROOT: pathlib.Path = REPO_ROOT / "build" / "ij1src" / "ImageJ-1.54p"

#: Module prefixes whose import implies a test touches Qt (`QApplication`,
#: `MainWindow`, `QClipboard`, native menu/font probes, or `pyfiji.ui`).
_QT_IMPORT_PREFIXES: tuple[str, ...] = (
    "PySide6",
    "shiboken6",
    "pyfiji.ui",
    "fiji_rows",
    "tests.fiji_rows",
    "clipboard_fidelity",
    "tools.clipboard_fidelity",
    "dialogpos_survey",
    "tools.dialogpos_survey",
    "hinting_sweep",
    "tools.hinting_sweep",
    "menuband",
    "tools.menuband",
    "menupopup",
    "tools.menupopup",
    "menutree",
    "tools.menutree",
    "native_menubar",
    "tools.native_menubar",
    "qt_origins",
    "tools.qt_origins",
    "text_diff",
    "tools.text_diff",
    "toolbar_diff",
    "tools.toolbar_diff",
)

#: Pytest fixture names that create or require a Qt `QApplication` / GUI font context.
_QT_FIXTURES: frozenset[str] = frozenset({"app", "qapp", "qtbot", "real_fonts"})

#: Helper symbols (e.g. `command_survey.pyfiji_rows` / `live_refusals`) that lazily instantiate Qt widgets.
_QT_HELPER_SYMBOLS: frozenset[str] = frozenset({
    "compare_trees",
    "live_refusals",
    "pane_backlog",
    "pane_keys",
    "pane_mechanism",
    "pane_pyfiji",
    "pane_tickets",
    "pyfiji_rows",
    "pyfiji_tree",
    "report_converse",
    "report_mechanism_queue",
    "_flush_leaked_qt_widgets",
})

__all__ = [
    "IJ1_SRC_ROOT",
    "REPO_ROOT",
    "SRC_ROOT",
    "WAYFINDER_DIR",
    "classify_test_file_uses_qt",
    "read_java_lines",
    "read_reference_tsv",
    "worktree_subprocess_env",
]


def read_reference_tsv(
    name_or_path: str | os.PathLike[str],
    *,
    wayfinder_dir: pathlib.Path | None = None,
    quoting: int = csv.QUOTE_NONE,
) -> list[dict[str, str]]:
    """Read a committed wayfinder reference TSV as a list of row dicts.

    Parameters
    ----------
    name_or_path:
        Either a filename relative to ``docs/wayfinder/`` (for example
        ``"open-samples-menu.tsv"``) or an explicit path to a TSV file.
    wayfinder_dir:
        Optional override for the reference directory (defaults to
        :data:`WAYFINDER_DIR`).
    quoting:
        CSV quoting mode forwarded to :class:`csv.DictReader`. Defaults to
        :data:`csv.QUOTE_NONE` because ImageJ command/macro rows frequently
        contain literal quotation marks.
    """
    candidate = pathlib.Path(name_or_path)
    if candidate.is_absolute() or candidate.is_file():
        path = candidate
    else:
        base = WAYFINDER_DIR if wayfinder_dir is None else pathlib.Path(wayfinder_dir)
        path = base / candidate
    if not path.is_file():
        raise FileNotFoundError(f"Reference TSV not found: {path}")
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=quoting))


def read_java_lines(
    rel_path: str | os.PathLike[str],
    start: int = 1,
    end: int | None = None,
    *,
    ij1_root: pathlib.Path | None = None,
) -> list[str]:
    """Read a 1-indexed inclusive line slice from vendored ImageJ 1.54p Java source.

    Parameters
    ----------
    rel_path:
        Path relative to ``build/ij1src/ImageJ-1.54p/`` (e.g. ``"ij/IJ.java"``),
        or an explicit absolute path to a ``.java`` file.
    start:
        First 1-indexed line number to include (default ``1``).
    end:
        Last 1-indexed line number to include, inclusive (default ``None``,
        meaning through the end of the file).
    ij1_root:
        Optional override for :data:`IJ1_SRC_ROOT`.
    """
    if start < 1:
        raise ValueError(f"start line must be >= 1, got {start}")
    if end is not None and end < start:
        raise ValueError(f"end line ({end}) must be >= start line ({start})")

    candidate = pathlib.Path(rel_path)
    if candidate.is_absolute():
        path = candidate
    else:
        base = IJ1_SRC_ROOT if ij1_root is None else pathlib.Path(ij1_root)
        path = base / candidate
    if not path.is_file():
        raise FileNotFoundError(
            f"ImageJ 1.54p Java source not found at {path} "
            f"(unpack build/ij1src/ImageJ-1.54p or pass ij1_root=...)"
        )
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[start - 1 : end]


def worktree_subprocess_env(
    extra: Mapping[str, str] | None = None,
    *,
    repo_root: pathlib.Path | None = None,
    offscreen: bool = True,
    drop_pythonutf8: bool = True,
    inherit: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build an isolated subprocess environment pinned to this worktree's ``src/``.

    The shared ``.venv`` holds an editable install pointing at the main checkout,
    so a subprocess without ``PYTHONPATH=<worktree>/src`` would silently import
    the wrong tree. This helper mirrors ``scripts/exec/py`` by replacing
    ``PYTHONPATH`` with the current worktree's ``src`` directory, defaulting
    ``QT_QPA_PLATFORM=offscreen`` so subprocesses never open a visible window,
    and dropping ``PYTHONUTF8`` unless explicitly supplied in ``extra``.
    """
    base_root = REPO_ROOT if repo_root is None else pathlib.Path(repo_root)
    src_dir = base_root / "src"
    env = dict(os.environ if inherit is None else inherit)
    env["PYTHONPATH"] = str(src_dir)
    if offscreen:
        env["QT_QPA_PLATFORM"] = "offscreen"
    if drop_pythonutf8:
        env.pop("PYTHONUTF8", None)
    if extra:
        env.update(extra)
    return env


def _matches_qt_module(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(prefix + ".")
        for prefix in _QT_IMPORT_PREFIXES
    )


def _is_fixture_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Name):
        return dec.id == "fixture"
    if isinstance(dec, ast.Attribute):
        return dec.attr == "fixture"
    if isinstance(dec, ast.Call):
        return _is_fixture_decorator(dec.func)
    return False


def classify_test_file_uses_qt(
    path: str | os.PathLike[str] | None = None,
    *,
    source: str | None = None,
) -> bool:
    """Statically classify whether a pytest file touches Qt / ``QApplication``.

    Uses pure :mod:`ast` inspection without importing or executing the file so
    zero-Qt tests that assert ``"PySide6" not in sys.modules`` (string literals
    or comments) are NOT misclassified as Qt tests.

    Returns ``True`` when the file imports ``PySide6`` / ``shiboken6`` /
    ``pyfiji.ui`` / Qt-touching test or tool helpers, requests a Qt fixture
    (``app``, ``qapp``, ``qtbot``, ``real_fonts``), carries ``@pytest.mark.qt``,
    or references ``pyfiji_rows`` / ``_flush_leaked_qt_widgets``. Files that
    fail to parse conservatively return ``True`` so sharded runners route them
    to the serial shard where pytest reports the syntax error normally.
    """
    if source is None:
        if path is None:
            raise ValueError("Provide either path or source")
        file_path = pathlib.Path(path)
        filename = str(file_path)
        text = file_path.read_text(encoding="utf-8", errors="replace")
    else:
        filename = "<source>" if path is None else str(path)
        text = source

    try:
        tree = ast.parse(text, filename=filename)
    except SyntaxError:
        return True

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _matches_qt_module(alias.name):
                    return True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if _matches_qt_module(mod):
                return True
            if mod == "pyfiji" and any(alias.name == "ui" for alias in node.names):
                return True
            if mod in ("", "tests", "tools") and any(
                _matches_qt_module(alias.name) for alias in node.names
            ):
                return True
        elif isinstance(node, ast.Call):
            func = node.func
            fn_name = (
                func.attr
                if isinstance(func, ast.Attribute)
                else (func.id if isinstance(func, ast.Name) else "")
            )
            if fn_name in ("importorskip", "import_module", "__import__"):
                if (
                    node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                    and _matches_qt_module(node.args[0].value)
                ):
                    return True
            elif fn_name == "usefixtures":
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and arg.value in _QT_FIXTURES:
                        return True
        elif isinstance(node, ast.Attribute):
            if node.attr in _QT_HELPER_SYMBOLS:
                return True
            if (
                node.attr == "qt"
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "mark"
            ):
                return True
        elif isinstance(node, ast.Name):
            if node.id in _QT_HELPER_SYMBOLS:
                return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_") or any(
                _is_fixture_decorator(d) for d in node.decorator_list
            ):
                for arg in node.args.args + node.args.kwonlyargs:
                    if arg.arg in _QT_FIXTURES:
                        return True

    return False
