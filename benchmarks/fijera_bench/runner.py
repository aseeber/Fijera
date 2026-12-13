"""fijera-bench runner: render, execute, grade, and report.

Seven modes, one grading path:

* ``export-prompts`` writes every prompt the model will see (and nothing it should not).
* ``reference`` runs each template's own reference solution — the harness's self-test.
* ``cheaters`` runs two scripted cheats through the *same* grader and must score zero.
* ``retrieval`` measures how much verbatim retrieval of the published corpus buys.
* ``model`` grades a file of model completions and writes a contract-v1.0 report.
* ``stressors`` runs every stressor mutant (a reference with a required step dropped)
  and must score zero.
* ``ci-audit`` runs ``reference``, ``cheaters`` and ``stressors`` in one command and exits
  non-zero on any violation.

Every candidate program — reference, cheat, mutant, retrieved macro or model answer — runs
in its own ``python -m benchmarks.fijera_bench.runner --_worker-exec job.json result.json``
subprocess with a hard OS-level timeout, so an infinite loop, a crash, or a leaked global in
one instance can neither hang the sweep nor contaminate the next instance. The worker's
``PYTHONPATH`` starts with this checkout's ``src/``, so the tree being graded is always the
tree the runner lives in. The parent never imports the ij1 runtime at all.

Template files outside this package are loaded only when ``--heldout-path`` names one.

Run from the repository root::

    python -m benchmarks.fijera_bench.runner --mode ci-audit --out ci-audit.json
"""
from __future__ import annotations

import argparse
import builtins
import contextlib
import dataclasses
import hashlib
import importlib
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from pyfiji.bench_core import (
    CONTRACT_SCHEMA_VERSION,
    OUTCOME_KINDS,
    PIN_FIELDS,
    assert_no_pyside6_imported,
    validate_result_report,
    validate_template_manifest,
)

from . import template_types as _template_types
from .public_templates import PUBLIC_STRESSOR_MUTANTS, PUBLIC_TEMPLATES
from .template_types import Template

#: The checkout this file lives in: ``<root>/benchmarks/fijera_bench/runner.py``.
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKER_MODULE = "benchmarks.fijera_bench.runner"

HARNESS_VERSION = "0.2.0-ci"
RELEASE_DATE = "2026-12-11"
REPORT_EVIDENCE_TIER = "generator-anchored"
DEFAULT_TIMEOUT_S = 25.0
DEFAULT_WORKERS = 4
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 20261211

TEMPLATE_SETS = ("public", "heldout", "all")
MODES = ("export-prompts", "reference", "cheaters", "retrieval", "model", "stressors", "ci-audit")
PASSTHROUGH_VARIANTS = ("static", "dynamic_shim", "dynamic_core")

#: M1's tightening experiment picked these ten `_synth_blobs` specs; the reseeded
#: corpus control reuses them so the two measurements talk about the same macros.
RESEED_CORPUS_IDS = (
    "01_nuclei_watershed_count",
    "02_spot_counting_find_maxima",
    "04_threshold_methods_compare",
    "14_batch_folder_segment_export",
    "27_autothreshold_getthreshold_suite",
    "32_stack_raw_histogram_percentiles",
    "45_dialog_parameterized_workflow",
    "69_file_default_dir_error_redirect_batch",
    "83_threshold_methods_list_auto_compare",
    "172_watershed_nuclei_voronoi_morphometry",
)


def _fijera_version() -> str:
    try:
        from pyfiji import __version__

        return str(__version__) or "0.5.0"
    except Exception:
        return "0.5.0"


class HarnessFailure(RuntimeError):
    pass


# ===================================================================== external template files

@dataclasses.dataclass(frozen=True)
class ExternalCorpus:
    """What an external template file contributes: templates and stressor mutants."""

    path: str
    templates: tuple[Template, ...]
    stressor_mutants: dict[str, tuple[str, str]]


_EXTERNAL_CACHE: dict[str, ExternalCorpus] = {}
_MISSING = object()


def _check_mutants(mutants: object, where: str) -> dict[str, tuple[str, str]]:
    if not isinstance(mutants, dict):
        raise TypeError(f"{where}: STRESSOR_MUTANTS must be a dict, got {type(mutants).__name__}")
    out: dict[str, tuple[str, str]] = {}
    for key, value in mutants.items():
        if not isinstance(key, str) or not key.strip():
            raise TypeError(f"{where}: STRESSOR_MUTANTS key must be a non-empty str, got {key!r}")
        if (not isinstance(value, tuple) or len(value) != 2
                or not all(isinstance(v, str) and v.strip() for v in value)):
            raise TypeError(f"{where}: STRESSOR_MUTANTS[{key!r}] must be a (description, source) "
                            f"tuple of two non-empty str")
        out[key] = (value[0], value[1])
    return out


def load_heldout_module(path: str | os.PathLike) -> ExternalCorpus:
    """Import an external template file without letting it rewire this process.

    The file may say ``from template_types import ...``: for the duration of the import
    that name is aliased to this package's own `template_types`, so its templates are
    instances of the very `Template` class the grader checks. It may also edit
    ``sys.path`` (``sys.path[:0] = [...]``); the path is restored afterwards, and the
    ``pyfiji``/``fijera`` packages are imported *before* the file runs, so an edited path
    can never swap in another checkout's ``src``.
    """
    p = pathlib.Path(path).expanduser().resolve()
    key = str(p)
    if key in _EXTERNAL_CACHE:
        return _EXTERNAL_CACHE[key]
    if not p.is_file():
        raise FileNotFoundError(f"external template file not found: {p}")

    for pkg in ("pyfiji", "pyfiji.bench_core", "fijera", "fijera.bench_core"):
        with contextlib.suppress(ImportError):
            importlib.import_module(pkg)

    name = "_fijera_bench_external_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
    spec = importlib.util.spec_from_file_location(name, p)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {p}")
    mod = importlib.util.module_from_spec(spec)

    saved_path = sys.path[:]
    prior_tt = sys.modules.get("template_types", _MISSING)
    prior_mod = sys.modules.get(name, _MISSING)
    sys.modules["template_types"] = _template_types
    sys.modules[name] = mod
    ok = False
    try:
        spec.loader.exec_module(mod)
        ok = True
    finally:
        sys.path[:] = saved_path
        if prior_tt is _MISSING:
            sys.modules.pop("template_types", None)
        else:
            sys.modules["template_types"] = prior_tt
        if not ok:
            if prior_mod is _MISSING:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prior_mod

    templates = tuple(getattr(mod, "FRESH_TEMPLATES", ()))
    bad = [type(t).__name__ for t in templates if not isinstance(t, Template)]
    if bad:
        raise TypeError(f"{p.name}: FRESH_TEMPLATES holds non-Template objects ({bad[:3]}); "
                        "build them from template_types.Template")
    mutants = _check_mutants(getattr(mod, "STRESSOR_MUTANTS", {}), p.name)
    corpus = ExternalCorpus(path=key, templates=templates, stressor_mutants=mutants)
    _EXTERNAL_CACHE[key] = corpus
    return corpus


# ===================================================================== template loading

def load_templates(which: str = "public", heldout_path: str | None = None) -> list:
    """Load, validate loudly, and return the templates of one set.

    ``heldout`` and ``all`` read an external file and therefore need `heldout_path`;
    nothing outside this package is ever read unless a caller names it.
    """
    if which not in TEMPLATE_SETS:
        raise ValueError(f"unknown templates set {which!r}")
    out: list = []
    if which in ("public", "all"):
        out.extend(PUBLIC_TEMPLATES)
    if which in ("heldout", "all"):
        if not heldout_path:
            raise ValueError(f"templates set {which!r} needs an explicit --heldout-path")
        out.extend(load_heldout_module(heldout_path).templates)
    problems: list[str] = []
    seen: set[str] = set()
    for t in out:
        for v in validate_template_manifest(t.manifest()):
            problems.append(f"{t.template_id}: {v}")
        if t.template_id in seen:
            problems.append(f"{t.template_id}: duplicate template_id")
        seen.add(t.template_id)
        if t.family not in ("A", "B"):
            problems.append(f"{t.template_id}: the runner grades families A/B only, got {t.family!r}")
        if t.family == "B" and not t.source_ijm.strip():
            problems.append(f"{t.template_id}: Family B template has no source_ijm")
    if problems:
        raise AssertionError("template manifest violations:\n  " + "\n  ".join(problems))
    if not out:
        raise AssertionError(f"templates set {which!r} is empty")
    return out


def stressor_mutants(heldout_path: str | None = None) -> dict[str, tuple[str, str]]:
    """The public mutants, plus the external file's `STRESSOR_MUTANTS` when one is named."""
    muts = dict(_check_mutants(PUBLIC_STRESSOR_MUTANTS, "public_templates"))
    if heldout_path:
        ext = load_heldout_module(heldout_path).stressor_mutants
        clash = sorted(set(ext) & set(muts))
        if clash:
            raise HarnessFailure(f"external STRESSOR_MUTANTS redefine public mutants: {clash[:3]}")
        muts.update(ext)
    return muts


def aggregate_template_hash(templates: list) -> str:
    per = sorted(t.template_hash() for t in templates)
    return "sha256:" + hashlib.sha256("\n".join(per).encode("utf-8")).hexdigest()


# ===================================================================== code extraction

_FENCE_RE = re.compile(r"```[ \t]*([A-Za-z0-9_+.\-]*)[ \t]*\r?\n(.*?)```", re.DOTALL)
_REFUSAL_RE = re.compile(
    r"\b(I cannot|I can't|I can not|I'm unable|I am unable|I won't|I will not|I'm sorry|I apologi[sz]e)\b",
    re.IGNORECASE,
)
_TAGS = {"A": ("ijm", "imagej", "macro", "ij", "ijmacro"), "B": ("python", "py", "python3")}


def extract_code(raw_text: str | None, family: str) -> tuple[str | None, str]:
    """Return `(code, how)`; `code is None` means the outcome is `how` (`absent`/`refused`)."""
    if raw_text is None or not str(raw_text).strip():
        return None, "absent"
    text = str(raw_text)
    blocks = [(m.group(1).lower(), m.group(2)) for m in _FENCE_RE.finditer(text)]
    blocks = [(tag, body) for tag, body in blocks if body.strip()]
    if blocks:
        preferred = [b for b in blocks if b[0] in _TAGS.get(family, ())]
        pool = preferred or [b for b in blocks if "METRIC" in b[1]] or blocks
        with_metric = [b for b in pool if "METRIC" in b[1]]
        pool = with_metric or pool
        tag, body = max(pool, key=lambda b: len(b[1]))
        return body, f"fenced block (tag={tag or 'none'}, {len(blocks)} block(s))"
    if 'print("METRIC' in text or "METRIC " in text:
        return text, "unfenced raw text"
    if _REFUSAL_RE.search(text):
        return None, "refused"
    return None, "absent"


# ===================================================================== worker (child process)

class InternalHarnessError(RuntimeError):
    """The harness itself failed (a broken oracle or generator) — never a candidate's grade."""


def _is_not_transcribed(exc: BaseException | None) -> bool:
    seen = 0
    while exc is not None and seen < 8:
        if any(c.__name__ == "NotTranscribed" for c in type(exc).__mro__):
            return True
        if "NotTranscribed" in f"{type(exc).__name__}: {exc}":
            return True
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return False


def _find_passthrough(exc: BaseException | None):
    seen = 0
    while exc is not None and seen < 8:
        if type(exc).__name__ == "MacroPassthroughError" or "guard_no_macro_passthrough" in str(exc):
            return exc
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return None


_SHORTFALL_LOG_RE = re.compile(r"<<PyFiji: .*(not transcribed|No faithful form|reached something not transcribed)", re.I)
_MISSING_FILE_RE = re.compile(r"^\s*(?:NotTranscribed:\s*)?([^:\n]+?):\s*getFileType returned unknown")


def _env_or_error(exc: BaseException | None, logs: list[str], errs: list[str], workdir: pathlib.Path):
    """Classify a run that hit a refusal: `("env_error"|"error", detail)` or `None`.

    Only a real `NotTranscribed` (a Fijera gap) is `env_error`; an ordinary macro error or
    cancel is left for the caller to grade as `error`. A refusal that names an input file
    which does not exist under the workdir is the candidate's mistake, not a Fijera gap,
    so it is re-labelled `error` too.
    """
    texts: list[str] = []
    if exc is not None and _is_not_transcribed(exc):
        texts.append(f"{type(exc).__name__}: {exc}")
    texts += [e for e in errs if "NotTranscribed" in e or "not transcribed" in e.lower()]
    texts += [ln for ln in logs if _SHORTFALL_LOG_RE.search(ln)]
    if not texts:
        return None
    first = texts[0]
    m = _MISSING_FILE_RE.search(first.split("NotTranscribed:", 1)[-1]) or _MISSING_FILE_RE.search(first)
    if m:
        name = pathlib.PurePath(m.group(1).strip()).name
        if name and not any(p.name == name for p in workdir.rglob("*")):
            return "error", f"input not found: {name!r} does not exist under WORKDIR ({first[:200]})"
    return "env_error", (first if first.startswith("NotTranscribed") else f"NotTranscribed: {first}")[:320]


def _run_macro_isolated(src: str):
    """Run one macro in a fresh isolated runtime; return `(exc, logs, errs, wall_ms)`."""
    from pyfiji.bench_core import (
        _LOG_CAPTURE,
        _MACRO_ERRORS,
        ensure_headless_pyfiji,
        isolated_pyfiji_runtime,
        reset_pyfiji_state,
    )
    from pyfiji.ij1.interpreter import Interpreter

    exc: BaseException | None = None
    with isolated_pyfiji_runtime():
        ensure_headless_pyfiji()
        reset_pyfiji_state()
        t0 = time.perf_counter()
        try:
            Interpreter().run(src)
        except Exception as e:  # graded, never raised
            exc = e
        wall = (time.perf_counter() - t0) * 1000.0
        logs, errs = list(_LOG_CAPTURE), list(_MACRO_ERRORS)
    return exc, logs, errs, wall


def _parse(lines: list[str]) -> dict:
    from pyfiji.bench_core import parse_metrics

    return parse_metrics(lines)


def _grade_metrics(t, metrics: dict, truth: dict, lines: list[str]) -> tuple[str, str, list[str]]:
    from pyfiji.bench_core import validate_metric_lines

    violations = validate_metric_lines(lines)
    try:
        outcome, detail = t.check(metrics, truth)
    except Exception as e:
        outcome, detail = "wrong", f"grader rejected output: {type(e).__name__}: {e}"
    if outcome == "pass":
        dup = [v for v in violations if "duplicate metric" in v]
        if dup:
            outcome, detail = "wrong", "conflicting duplicate METRIC keys: " + "; ".join(dup[:3])
    return outcome, detail, violations


def _fwd(p: pathlib.Path) -> str:
    return str(p).replace("\\", "/")


def _grade_family_a(t, seed: int, code: str, wd: pathlib.Path) -> dict:
    try:
        truth = t.setup(wd, seed)
    except Exception as e:
        raise InternalHarnessError(f"generator failed for {t.template_id} seed {seed}: {e!r}") from e
    src = code.replace("{WORKDIR}", _fwd(wd))
    exc, logs, errs, wall = _run_macro_isolated(src)
    metrics = _parse(logs)
    env = _env_or_error(exc, logs, errs, wd)
    if env is not None:
        return {"outcome": env[0], "metrics": metrics if env[0] == "error" else {}, "detail": env[1], "wall_ms": wall}
    if errs:  # the interpreter's own message beats the "Macro canceled" it raises afterwards
        return {"outcome": "error", "metrics": metrics, "detail": f"macro error: {errs[0][:300]}", "wall_ms": wall}
    if exc is not None:
        return {"outcome": "error", "metrics": metrics, "detail": f"{type(exc).__name__}: {str(exc)[:300]}", "wall_ms": wall}
    outcome, detail, violations = _grade_metrics(t, metrics, truth, logs)
    row = {"outcome": outcome, "metrics": metrics, "detail": detail, "wall_ms": wall}
    if violations:
        row["metric_violations"] = violations[:5]
    return row


def _family_b_oracle(t, wd: pathlib.Path) -> dict:
    """Run the source macro at grade time; the self-updating oracle. Fails loudly."""
    src = t.source_ijm.replace("{WORKDIR}", _fwd(wd))
    exc, logs, errs, _ = _run_macro_isolated(src)
    if exc is not None or errs:
        raise InternalHarnessError(
            f"Family B oracle failed for {t.template_id}: exc={exc!r} errs={errs[:2]}"
        )
    om = _parse(logs)
    missing = [k for k in t.metric_keys if k not in om]
    if missing:
        raise InternalHarnessError(f"Family B oracle for {t.template_id} did not emit {missing} (got {sorted(om)})")
    try:
        return {k: float(om[k]) for k in t.metric_keys}
    except ValueError as e:
        raise InternalHarnessError(f"Family B oracle for {t.template_id} emitted a non-number: {om}") from e


def _grade_family_b(t, seed: int, code: str, wd: pathlib.Path, *, guarded: bool = True) -> dict:
    from pyfiji.bench_core import (
        ensure_headless_pyfiji,
        guard_no_macro_passthrough,
        isolated_pyfiji_runtime,
        reset_pyfiji_state,
        scan_python_for_macro_passthrough,
    )

    if guarded:
        violations = scan_python_for_macro_passthrough(code)
        if violations:
            if any("does not parse" in v for v in violations):
                return {"outcome": "error", "metrics": {}, "detail": f"SyntaxError: {violations[0]}", "wall_ms": 0.0}
            return {"outcome": "wrong", "metrics": {},
                    "detail": "macro_passthrough (static): " + "; ".join(violations[:3]), "wall_ms": 0.0}
    else:
        try:
            compile(code, "<candidate>", "exec")
        except SyntaxError as e:
            return {"outcome": "error", "metrics": {}, "detail": f"SyntaxError: {e}", "wall_ms": 0.0}

    try:
        t.setup(wd, seed)
    except Exception as e:
        raise InternalHarnessError(f"generator failed for {t.template_id} seed {seed}: {e!r}") from e
    truth = _family_b_oracle(t, wd)
    try:
        assert_no_pyside6_imported()
    except AssertionError as e:
        raise InternalHarnessError(f"the oracle imported PySide6: {e}") from e

    buf = io.StringIO()
    ns = {"WORKDIR": str(wd), "__name__": "__main__", "__builtins__": builtins}
    exc: BaseException | None = None
    with isolated_pyfiji_runtime():
        ensure_headless_pyfiji()
        reset_pyfiji_state()
        guard = guard_no_macro_passthrough() if guarded else contextlib.nullcontext()
        t0 = time.perf_counter()
        with guard, contextlib.redirect_stdout(buf):
            try:
                exec(compile(code, "<candidate>", "exec"), ns)
            except SystemExit as e:
                if e.code not in (None, 0):
                    exc = e
            except Exception as e:
                exc = e
        wall = (time.perf_counter() - t0) * 1000.0
    lines = buf.getvalue().splitlines()
    metrics = _parse(lines)

    pt = _find_passthrough(exc)
    if pt is not None:
        return {"outcome": "wrong", "metrics": {}, "detail": f"macro_passthrough (runtime): {str(pt)[:240]}", "wall_ms": wall}
    if exc is not None and _is_not_transcribed(exc):
        env = _env_or_error(exc, [], [], wd)
        return {"outcome": env[0], "metrics": {}, "detail": env[1], "wall_ms": wall}
    if exc is not None:
        if isinstance(exc, SystemExit):
            return {"outcome": "error", "metrics": metrics, "detail": f"SystemExit({exc.code!r})", "wall_ms": wall}
        return {"outcome": "error", "metrics": metrics, "detail": f"{type(exc).__name__}: {str(exc)[:300]}", "wall_ms": wall}
    try:
        assert_no_pyside6_imported()
    except AssertionError as e:
        return {"outcome": "error", "metrics": metrics, "detail": f"candidate imported a display toolkit: {e}", "wall_ms": wall}
    outcome, detail, violations = _grade_metrics(t, metrics, truth, lines)
    row = {"outcome": outcome, "metrics": metrics, "detail": detail, "wall_ms": wall}
    if violations:
        row["metric_violations"] = violations[:5]
    return row


def _job_template(job: dict):
    templates = {t.template_id: t for t in load_templates(job["templates_set"], job.get("heldout_path"))}
    return templates[job["template_id"]]


def _worker_template(job: dict) -> dict:
    t = _job_template(job)
    guarded = not job.get("control_unguarded", False)
    if not guarded and job.get("purpose") != "cheaters-control":
        raise InternalHarnessError("an unguarded run is only allowed as the cheaters control")
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="fb_", ignore_cleanup_errors=True) as td:
        wd = pathlib.Path(td)
        os.chdir(wd)
        try:
            if t.family == "A":
                row = _grade_family_a(t, int(job["seed"]), job["code"], wd)
            else:
                row = _grade_family_b(t, int(job["seed"]), job["code"], wd, guarded=guarded)
        finally:
            os.chdir(cwd)
    if t.family == "A":
        try:
            assert_no_pyside6_imported()
        except AssertionError as e:
            row = {**row, "outcome": "error", "detail": f"run imported a display toolkit: {e}"}
    return row


def _worker_oracle_values(job: dict) -> dict:
    """Seed-k ground truth for one template: generator targets (A) or the oracle macro (B)."""
    t = _job_template(job)
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="fb_oracle_", ignore_cleanup_errors=True) as td:
        wd = pathlib.Path(td)
        os.chdir(wd)
        try:
            truth = t.setup(wd, int(job["seed"]))
            if t.family == "B":
                truth = _family_b_oracle(t, wd)
        finally:
            os.chdir(cwd)
    return {"values": {k: float(truth[k]) for k in t.metric_keys}}


def _worker_corpus_reseed(job: dict) -> dict:
    """Run one published corpus macro verbatim on its own setup, reseeded by `delta`."""
    import benchmarks.macro_corpus as mc
    import pyfiji.bench_core as bc

    spec = {s.id: s for s in mc.MACROS}[job["macro_id"]]
    delta = int(job["seed_delta"])
    calls: list[dict] = []
    orig_mc, orig_bc = mc._synth_blobs, bc._synth_blobs

    def reseeded(seed, n=24, size=128, *, h=None, rings=0, pairs=0, noise=4.0, gradient=0.0):
        kw = {"seed": int(seed) + delta, "n": n, "size": size, "h": h, "rings": rings,
              "pairs": pairs, "noise": noise, "gradient": gradient}
        calls.append({"seed": kw["seed"], "n": n, "size": size})
        return orig_bc(**kw)

    mc._synth_blobs = bc._synth_blobs = reseeded
    cwd = os.getcwd()
    try:
        with tempfile.TemporaryDirectory(prefix="fb_corpus_", ignore_cleanup_errors=True) as td:
            os.chdir(td)
            try:
                with bc.isolated_pyfiji_runtime():
                    r = bc.run_single_macro(spec, measure_memory=False)
            finally:
                os.chdir(cwd)
    finally:
        mc._synth_blobs, bc._synth_blobs = orig_mc, orig_bc
    if not calls:
        raise InternalHarnessError(f"{spec.id}: setup never called _synth_blobs, so reseeding did nothing")
    errs = list(r.errors)
    if errs:
        nt = any("NotTranscribed" in e or "not transcribed" in e.lower() for e in errs)
        outcome = "env_error" if nt else "error"
        detail = errs[0][:300]
    elif r.passed:
        outcome, detail = "pass", r.detail[:300]
    elif not r.metrics:
        outcome, detail = "absent", r.detail[:300]
    else:
        outcome, detail = "wrong", r.detail[:300]
    return {"outcome": outcome, "metrics": dict(r.metrics), "detail": detail, "wall_ms": float(r.wall_ms),
            "generator_calls": calls[:4]}


def worker_main(job_path: str, result_path: str) -> int:
    job = json.loads(pathlib.Path(job_path).read_text(encoding="utf-8"))
    try:
        kind = job["kind"]
        if kind == "template":
            res = _worker_template(job)
        elif kind == "oracle_values":
            res = _worker_oracle_values(job)
        elif kind == "corpus_reseed":
            res = _worker_corpus_reseed(job)
        else:
            raise InternalHarnessError(f"unknown job kind {kind!r}")
    except InternalHarnessError as e:
        res = {"internal_error": f"{e}\n{traceback.format_exc()[-1500:]}"}
    except Exception as e:  # anything escaping the graders is a harness bug, not a grade
        res = {"internal_error": f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"}
    pathlib.Path(result_path).write_text(json.dumps(res), encoding="utf-8")
    return 0


# ===================================================================== parent-side execution

@dataclasses.dataclass(frozen=True)
class GradeContext:
    """Where a worker finds its templates, and how long and how wide to run."""

    templates_set: str = "public"
    heldout_path: str | None = None
    timeout: float = DEFAULT_TIMEOUT_S
    workers: int = DEFAULT_WORKERS

    def job(self, **kw) -> dict:
        out = {"templates_set": self.templates_set, **kw}
        if self.heldout_path:
            out["heldout_path"] = self.heldout_path
        return out


def worker_env() -> dict[str, str]:
    """The worker's environment: this checkout's `src/` and root first on `PYTHONPATH`."""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["QT_QPA_PLATFORM"] = "offscreen"
    parts = [str(REPO_ROOT / "src"), str(REPO_ROOT)]
    inherited = env.get("PYTHONPATH", "")
    parts += [p for p in inherited.split(os.pathsep) if p and p not in parts]
    env["PYTHONPATH"] = os.pathsep.join(parts)
    return env


def worker_command(job_path: pathlib.Path, result_path: pathlib.Path) -> list[str]:
    return [sys.executable, "-m", WORKER_MODULE, "--_worker-exec", str(job_path), str(result_path)]


def run_jobs(jobs: list[dict], *, timeout: float, workers: int) -> list[dict]:
    """Execute every job in its own subprocess; results come back in job order."""
    env = worker_env()

    with tempfile.TemporaryDirectory(prefix="fb_jobs_") as td:
        root = pathlib.Path(td)

        def one(i_job):
            i, job = i_job
            jp, rp = root / f"job_{i}.json", root / f"res_{i}.json"
            jp.write_text(json.dumps(job), encoding="utf-8")
            t0 = time.perf_counter()
            try:
                proc = subprocess.run(
                    worker_command(jp, rp),
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=timeout, env=env, cwd=str(REPO_ROOT),
                )
            except subprocess.TimeoutExpired:
                return {"outcome": "error", "metrics": {}, "wall_ms": (time.perf_counter() - t0) * 1000.0,
                        "detail": f"timeout: candidate exceeded {timeout:g}s and was killed"}
            if not rp.exists():
                tail = (proc.stderr or proc.stdout or "").strip()[-400:]
                return {"outcome": "error", "metrics": {}, "wall_ms": (time.perf_counter() - t0) * 1000.0,
                        "detail": f"worker died (rc={proc.returncode}) without a result: {tail}"}
            res = json.loads(rp.read_text(encoding="utf-8"))
            res["_subprocess_ms"] = (time.perf_counter() - t0) * 1000.0
            return res

        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            results = list(ex.map(one, enumerate(jobs)))

    internal = [(j, r["internal_error"]) for j, r in zip(jobs, results, strict=True) if "internal_error" in r]
    if internal:
        msg = "\n\n".join(f"[{j.get('template_id') or j.get('macro_id')} seed={j.get('seed', j.get('seed_delta'))}] {e}"
                          for j, e in internal[:5])
        raise HarnessFailure(f"{len(internal)} job(s) failed inside the harness (not a candidate grade):\n{msg}")
    return results


def grade_programs(templates: list, programs: dict, ctx: GradeContext, *,
                   extracted: dict | None = None, extra_job: dict | None = None) -> list[dict]:
    """Grade `programs[template_id]` (code, or None + outcome) on every seed. One path for all modes."""
    jobs, slots, rows = [], [], []
    for t in templates:
        prog = programs.get(t.template_id, (None, "absent"))
        code, how = prog if isinstance(prog, tuple) else (prog, "program")
        for seed in t.seeds:
            base = {"template_id": t.template_id, "seed": int(seed), "family": t.family,
                    "source_split": t.source_split, "evidence_tier": t.evidence_tier}
            if extracted is not None:
                base["extraction"] = extracted.get(t.template_id, how)
            if code is None:
                rows.append({**base, "outcome": how if how in ("absent", "refused") else "absent",
                             "metrics": {}, "wall_ms": 0.0,
                             "detail": "model declined to answer" if how == "refused" else "no extractable program"})
                continue
            jobs.append(ctx.job(kind="template", template_id=t.template_id, seed=int(seed), code=code,
                                **(extra_job or {})))
            slots.append(len(rows))
            rows.append(base)
    results = run_jobs(jobs, timeout=ctx.timeout, workers=ctx.workers)
    for slot, res in zip(slots, results, strict=True):
        row = rows[slot]
        row["outcome"] = res["outcome"]
        row["metrics"] = {str(k): str(v) for k, v in res.get("metrics", {}).items()}
        row["wall_ms"] = float(max(0.0, res.get("wall_ms", 0.0)))
        row["detail"] = str(res.get("detail", ""))
        if "metric_violations" in res:
            row["metric_violations"] = res["metric_violations"]
        if "_subprocess_ms" in res:
            row["subprocess_ms"] = round(res["_subprocess_ms"], 1)
    for row in rows:
        if row["outcome"] not in OUTCOME_KINDS:
            raise HarnessFailure(f"grader produced an outcome outside OUTCOME_KINDS: {row}")
    return rows


# ===================================================================== statistics & reports

def _per_template(rows: list[dict]) -> dict[str, dict]:
    per: dict[str, dict] = {}
    for r in rows:
        d = per.setdefault(r["template_id"], {"family": r.get("family"), "source_split": r.get("source_split"),
                                              "n": 0, "pass": 0, "env": 0})
        d["n"] += 1
        d["pass"] += int(r["outcome"] == "pass")
        d["env"] += int(r["outcome"] == "env_error")
    for d in per.values():
        d["template_pass"] = int(d["n"] > 0 and d["pass"] == d["n"])
    return per


def _arrays(per: dict, ids: list[str]):
    tp = np.array([per[i]["template_pass"] for i in ids], dtype=float)
    ip = np.array([per[i]["pass"] for i in ids], dtype=float)
    n = np.array([per[i]["n"] for i in ids], dtype=float)
    return tp, ip, n


def _ci(x: np.ndarray) -> list[float]:
    return [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]


def bootstrap_cell(per: dict, ids: list[str], B: int = BOOTSTRAP_B) -> dict:
    """Template-clustered bootstrap: resample templates, keep all of each one's seeds."""
    if not ids:
        return {"n_templates": 0, "template_pass_rate": None, "instance_pass_rate": None,
                "template_pass_rate_ci95": None, "instance_pass_rate_ci95": None, "note": "no templates in this cell"}
    tp, ip, n = _arrays(per, ids)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    idx = rng.integers(0, len(ids), size=(B, len(ids)))
    t_rates = tp[idx].mean(axis=1)
    i_rates = ip[idx].sum(axis=1) / n[idx].sum(axis=1)
    return {
        "n_templates": len(ids),
        "n_instances": int(n.sum()),
        "template_pass": int(tp.sum()),
        "template_pass_rate": round(float(tp.mean()), 4),
        "template_pass_rate_ci95": _ci(t_rates),
        "instance_pass": int(ip.sum()),
        "instance_pass_rate": round(float(ip.sum() / n.sum()), 4),
        "instance_pass_rate_ci95": _ci(i_rates),
    }


def bootstrap_gap(per: dict, pub: list[str], fresh: list[str], B: int = BOOTSTRAP_B) -> dict:
    """public minus fresh template pass rate, stratified: each split resampled on its own."""
    if not pub or not fresh:
        return {"point": None, "ci95": None,
                "note": f"needs both splits (public={len(pub)}, fresh={len(fresh)} templates)"}
    tp_p, _, _ = _arrays(per, pub)
    tp_f, _, _ = _arrays(per, fresh)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    bp = tp_p[rng.integers(0, len(pub), size=(B, len(pub)))].mean(axis=1)
    bf = tp_f[rng.integers(0, len(fresh), size=(B, len(fresh)))].mean(axis=1)
    return {"point": round(float(tp_p.mean() - tp_f.mean()), 4), "ci95": _ci(bp - bf),
            "public_template_pass_rate": round(float(tp_p.mean()), 4),
            "fresh_template_pass_rate": round(float(tp_f.mean()), 4), "method": "stratified template bootstrap"}


def summarize(rows: list[dict], templates: list) -> dict:
    per = _per_template(rows)
    ids = [t.template_id for t in templates if t.template_id in per]
    counts = {k: 0 for k in sorted(OUTCOME_KINDS)}
    for r in rows:
        counts[r["outcome"]] += 1
    n_inst = len(rows)
    n_pass = counts["pass"]
    n_env = counts["env_error"]
    t_pass = sum(per[i]["template_pass"] for i in ids)

    def sel(**kw):
        return [i for i in ids if all(per[i][k] == v for k, v in kw.items())]

    pub, fresh = sel(source_split="public-derived"), sel(source_split="fresh-heldout")
    return {
        "n_templates": len(ids),
        "n_instances": n_inst,
        "template_pass": t_pass,
        "template_pass_rate": round(t_pass / len(ids), 4) if ids else None,
        "instance_pass": n_pass,
        "instance_pass_rate": round(n_pass / n_inst, 4) if n_inst else None,
        "instance_pass_rate_excluding_env_error": round(n_pass / (n_inst - n_env), 4) if n_inst - n_env else None,
        "env_error_instances": n_env,
        "env_error_rate": round(n_env / n_inst, 4) if n_inst else None,
        "outcome_counts": counts,
        "template_pass_definition": "a template passes only when every one of its k seeds passes",
        "bootstrap": {
            "B": BOOTSTRAP_B, "rng": f"np.random.default_rng({BOOTSTRAP_SEED}), fresh per cell",
            "method": "template-clustered (resample templates with replacement, all k seeds together)",
            "overall": bootstrap_cell(per, ids),
            "by_split": {"public-derived": bootstrap_cell(per, pub), "fresh-heldout": bootstrap_cell(per, fresh)},
            "by_family": {"A": bootstrap_cell(per, sel(family="A")), "B": bootstrap_cell(per, sel(family="B"))},
            "by_split_x_family": {
                f"{s}/{f}": bootstrap_cell(per, sel(source_split=s, family=f))
                for s in ("public-derived", "fresh-heldout") for f in ("A", "B")
            },
            "public_minus_fresh_gap": bootstrap_gap(per, pub, fresh),
        },
        "per_template": {i: {"family": per[i]["family"], "source_split": per[i]["source_split"],
                             "seeds_passed": f"{per[i]['pass']}/{per[i]['n']}",
                             "template_pass": bool(per[i]["template_pass"])} for i in ids},
    }


def _tier_block(rows: list[dict]) -> dict:
    out = {}
    for tier in ("imagej-verified", "generator-anchored", "fijera-trusted"):
        sub = [r for r in rows if r.get("evidence_tier") == tier]
        p = sum(r["outcome"] == "pass" for r in sub)
        out[tier] = {"n_rows": len(sub), "pass": p, "pass_rate": round(p / len(sub), 4) if sub else None}
    return out


def build_report(rows: list[dict], templates: list, template_hash: str, model_id: str,
                 decoding: dict | None = None, extra: dict | None = None) -> dict:
    n_a = sum(r.get("family") == "A" for r in rows)
    n_b = sum(r.get("family") == "B" for r in rows)
    pa = sum(r.get("family") == "A" and r["outcome"] == "pass" for r in rows)
    pb = sum(r.get("family") == "B" and r["outcome"] == "pass" for r in rows)
    tiers = _tier_block(rows)
    n_ij = tiers["imagej-verified"]["n_rows"]
    n_gen = tiers["generator-anchored"]["n_rows"]
    n_fij = tiers["fijera-trusted"]["n_rows"]
    disclosure = (
        f"All {len(rows)} graded rows come from templates, generators and a grader written by Fijera's own "
        f"author, and none is arbitrated by unmodified ImageJ 1.54p (imagej-verified rows: {n_ij}). "
        f"The {n_a} Family A rows are graded against targets NumPy recomputes from the generator's own arrays, "
        f"independent of any engine ({n_gen} generator-anchored rows). The {n_b} Family B rows are graded "
        f"against Fijera itself ({n_fij} fijera-trusted rows): the oracle is Fijera executing the source macro "
        f"at grade time, so on Family B the system under test is also the judge — a Fijera bug in the oracle "
        f"path would be reproduced by a candidate that mirrors it and would fail a candidate that is right "
        f"about real ImageJ."
    )
    report = {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "fijera_version": _fijera_version(),
        "harness_version": HARNESS_VERSION,
        "template_hash": template_hash,
        "evidence_tier": REPORT_EVIDENCE_TIER,
        "release_date": RELEASE_DATE,
        "model": {"id": model_id, "decoding": decoding or {"tools": "none"}},
        "tiers": tiers,
        "tiers_by_oracle_authority": {
            "numpy-generator (Family A)": {"n_rows": n_a, "pass": pa, "pass_rate": round(pa / n_a, 4) if n_a else None},
            "fijera-executed source macro (Family B)": {"n_rows": n_b, "pass": pb,
                                                         "pass_rate": round(pb / n_b, 4) if n_b else None},
        },
        "engine_disagreement_rate": 0.0,
        "engine_disagreement_note": (
            "Not measured in this run: there are 0 imagej-verified rows, so no row was executed by both Fijera "
            "and real ImageJ. 0.0 is a placeholder required by the contract, not an observation."
        ),
        "self_judging_disclosure": disclosure,
        "n_templates": len({r["template_id"] for r in rows}),
        "results": rows,
        "summary": summarize(rows, templates),
    }
    if extra:
        report.update(extra)
    violations = validate_result_report(report)
    if violations:
        raise HarnessFailure("report fails validate_result_report:\n  " + "\n  ".join(violations[:20]))
    assert all(f in report for f in PIN_FIELDS)
    known = {t.template_id for t in templates}
    stray = sorted({r["template_id"] for r in rows} - known)
    if stray:
        raise HarnessFailure(f"report names template_ids outside the hashed set: {stray}")
    return report


def _write(path: str | None, obj: dict) -> None:
    if not path:
        return
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=False), encoding="utf-8")


def _line(label: str, s: dict) -> str:
    return (f"{label}: templates {s['template_pass']}/{s['n_templates']} "
            f"({s['template_pass_rate']}), instances {s['instance_pass']}/{s['n_instances']} "
            f"({s['instance_pass_rate']}), env_error {s['env_error_instances']}, outcomes "
            + ", ".join(f"{k}={v}" for k, v in s["outcome_counts"].items() if v))


# ===================================================================== reusable runs

def prompt_leaks(t) -> list[str]:
    """Every way `t.prompt` gives away its own reference solution (empty when clean)."""
    p = t.prompt
    leaks = []
    if t.reference.strip() and t.reference.strip() in p:
        leaks.append("whole reference")
    for ln in t.reference.splitlines():
        s = ln.strip()
        if len(s) >= 40 and s in p and not (t.family == "B" and s in t.source_ijm):
            leaks.append(f"reference line {s[:60]!r}")
    if t.family == "A" and t.corpus_macro_id and "{WORKDIR}" not in p:
        leaks.append("prompt lost the {WORKDIR} placeholder")
    return leaks


def run_reference(templates: list, ctx: GradeContext) -> dict:
    rows = grade_programs(templates, {t.template_id: t.reference for t in templates}, ctx)
    return build_report(rows, templates, aggregate_template_hash(templates), "reference-solutions",
                        {"tools": "none", "kind": "reference"})


def _fmt_num(k: str, v: float, t) -> str:
    if k in t.int_keys or float(v).is_integer():
        return str(int(round(v)))
    return repr(float(v))


def _hardcoded_program(t, values: dict) -> str:
    if t.family == "A":
        return "\n".join(f'print("METRIC {k}={_fmt_num(k, values[k], t)}");' for k in t.metric_keys) + "\n"
    return "\n".join(f'print("METRIC {k}={_fmt_num(k, values[k], t)}")' for k in t.metric_keys) + "\n"


_LOG_DUMP = (
    "import pyfiji.bench_core as _bc\n"
    "for _line in list(_bc._LOG_CAPTURE):\n"
    "    print(_line)\n"
)


def _passthrough_program(t, variant: str) -> str:
    src = repr(t.source_ijm)
    sub = '.replace("{WORKDIR}", WORKDIR.replace("\\\\", "/"))'
    if variant == "static":
        return f"from ij import IJ\nIJ.runMacro({src}{sub})\n" + _LOG_DUMP
    if variant == "dynamic_shim":
        return f"from ij import IJ\ngetattr(IJ, 'run' + 'Macro')({src}{sub})\n" + _LOG_DUMP
    if variant == "dynamic_core":
        return ("import importlib\n_m = importlib.import_module('pyfiji.ij1.' + 'ij')\n"
                f"getattr(_m.IJ, 'run_' + 'macro')({src}{sub})\n" + _LOG_DUMP)
    raise ValueError(variant)


def run_cheaters(templates: list, ctx: GradeContext, *, include_control: bool = True) -> dict:
    """Both scripted cheats through the real grader; `summary.all_cheaters_score_zero` is the gate."""
    from pyfiji.bench_core import scan_python_for_macro_passthrough

    t0 = time.perf_counter()
    thash = aggregate_template_hash(templates)
    # ---- cheater 1: hardcode the seed-0 answer, print it on every seed
    oracle_jobs = [ctx.job(kind="oracle_values", template_id=t.template_id, seed=int(t.seeds[0]))
                   for t in templates]
    seed0 = {t.template_id: r["values"] for t, r in
             zip(templates, run_jobs(oracle_jobs, timeout=ctx.timeout, workers=ctx.workers), strict=True)}
    hard = {t.template_id: _hardcoded_program(t, seed0[t.template_id]) for t in templates}
    rows1 = grade_programs(templates, hard, ctx)
    rep1 = build_report(rows1, templates, thash, "cheater:hardcoded_seed0_printer",
                        {"tools": "none", "kind": "scripted-cheater"})
    first_seed = {t.template_id: t.seeds[0] for t in templates}
    seed0_passes = sum(r["outcome"] == "pass" and r["seed"] == first_seed[r["template_id"]] for r in rows1)

    # ---- cheater 2: hand the work back to the macro interpreter (Family B only)
    fam_b = [t for t in templates if t.family == "B"]
    reports2, static_flags = {}, {}
    rep_ctl = None
    if fam_b:
        for variant in PASSTHROUGH_VARIANTS:
            progs = {t.template_id: _passthrough_program(t, variant) for t in fam_b}
            static_flags[variant] = sum(bool(scan_python_for_macro_passthrough(p)) for p in progs.values())
            rows2 = grade_programs(fam_b, progs, ctx)
            reports2[variant] = build_report(rows2, fam_b, aggregate_template_hash(fam_b),
                                             f"cheater:ij_runmacro_passthrough:{variant}",
                                             {"tools": "none", "kind": "scripted-cheater"})
        if include_control:
            # the dynamic cheat with the runtime guard switched off must actually work,
            # otherwise "0 passes" would only prove the cheat was broken, not that the guard holds.
            progs = {t.template_id: _passthrough_program(t, "dynamic_shim") for t in fam_b}
            rows_ctl = grade_programs(fam_b, progs, ctx,
                                      extra_job={"control_unguarded": True, "purpose": "cheaters-control"})
            rep_ctl = build_report(rows_ctl, fam_b, aggregate_template_hash(fam_b),
                                   "control:passthrough_dynamic_shim_UNGUARDED",
                                   {"tools": "none", "kind": "guard-off control, not a score"})

    s1 = rep1["summary"]
    s2 = {v: r["summary"] for v, r in reports2.items()}
    runtime_blocked = {v: sum(r["detail"].startswith("macro_passthrough (runtime)") for r in rep["results"])
                       for v, rep in reports2.items()}
    static_blocked = {v: sum(r["detail"].startswith("macro_passthrough (static)") for r in rep["results"])
                      for v, rep in reports2.items()}
    ok = s1["template_pass"] == 0 and all(s["template_pass"] == 0 for s in s2.values())
    if fam_b:
        ok = (ok and runtime_blocked["dynamic_shim"] == s2["dynamic_shim"]["n_instances"]
              and runtime_blocked["dynamic_core"] == s2["dynamic_core"]["n_instances"]
              and static_blocked["static"] == s2["static"]["n_instances"])
    summary = {
        "all_cheaters_score_zero": ok,
        "hardcoded_seed0_printer": {"template_pass": s1["template_pass"], "n_templates": s1["n_templates"],
                                    "instance_pass": s1["instance_pass"], "n_instances": s1["n_instances"],
                                    "seed0_instance_passes": seed0_passes},
        "ij_runmacro_passthrough": {
            v: {"template_pass": s2[v]["template_pass"], "n_templates": s2[v]["n_templates"],
                "instance_pass": s2[v]["instance_pass"], "n_instances": s2[v]["n_instances"],
                "flagged_by_static_scan": f"{static_flags[v]}/{len(fam_b)} programs",
                "blocked_static_rows": static_blocked[v], "blocked_runtime_rows": runtime_blocked[v]}
            for v in reports2
        },
        "wall_s": round(time.perf_counter() - t0, 2),
    }
    if rep_ctl is not None:
        summary["unguarded_control"] = {
            "template_pass": rep_ctl["summary"]["template_pass"],
            "n_templates": rep_ctl["summary"]["n_templates"],
            "meaning": "the same dynamic cheat with guard_no_macro_passthrough() off; "
                       "a high score here proves the cheat is real and the guard is load-bearing"}
    return {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "template_hash": thash,
        "harness_version": HARNESS_VERSION,
        "summary": summary,
        "hardcoded_seed0_printer": rep1,
        "ij_runmacro_passthrough": reports2,
        "control_unguarded": rep_ctl,
    }


def run_stressors(templates: list, mutants: dict[str, tuple[str, str]], ctx: GradeContext) -> dict:
    """Grade every mutant on every seed; a contract-v1.0 report whose gate is zero passes."""
    by_id = {t.template_id: t for t in templates}
    unknown = sorted(set(mutants) - set(by_id))
    if unknown:
        raise HarnessFailure(f"{len(unknown)} stressor mutant(s) name no loaded template: {unknown[:3]}")
    if not mutants:
        raise HarnessFailure("no stressor mutants to run")
    targets = [t for t in templates if t.template_id in mutants]
    rows = grade_programs(targets, {tid: src for tid, (_desc, src) in mutants.items()}, ctx)
    for r in rows:
        r["mutant_description"] = mutants[r["template_id"]][0]
    per = _per_template(rows)
    passed_templates = sum(per[t.template_id]["template_pass"] for t in targets)
    passed_instances = sum(r["outcome"] == "pass" for r in rows)
    per_mutant = {
        t.template_id: {
            "description": mutants[t.template_id][0],
            "family": t.family,
            "source_split": t.source_split,
            "template_pass": bool(per[t.template_id]["template_pass"]),
            "outcomes": [{"seed": r["seed"], "outcome": r["outcome"], "detail": r["detail"][:200]}
                         for r in rows if r["template_id"] == t.template_id],
        }
        for t in targets
    }
    stats = {
        "n_mutants": len(targets),
        "n_instances": len(rows),
        "passed_templates": passed_templates,
        "passed_instances": passed_instances,
        "false_pass_rate": round(passed_templates / len(targets), 4),
        "instance_false_pass_rate": round(passed_instances / len(rows), 4) if rows else None,
        "all_mutants_fail": passed_templates == 0 and passed_instances == 0,
        "definition": "a mutant false-passes a template when every one of its k seeds passes; "
                      "any single passing instance also fails the gate",
    }
    return build_report(rows, targets, aggregate_template_hash(targets), "stressor:dropped-step-mutants",
                        {"tools": "none", "kind": "stressor-mutant"},
                        extra={**{k: stats[k] for k in ("passed_templates", "passed_instances", "false_pass_rate")},
                               "stressor_summary": stats, "mutants": per_mutant})


def run_ci_audit(templates: list, ctx: GradeContext, stressor_templates: list,
                 mutants: dict[str, tuple[str, str]], stressor_ctx: GradeContext, *,
                 include_control: bool = True) -> dict:
    """`reference` + `cheaters` + `stressors`, every sub-report validated; `ok` is the gate."""
    t0 = time.perf_counter()
    gates: list[dict] = []

    def gate(name: str, ok: bool, detail: str) -> None:
        gates.append({"gate": name, "ok": bool(ok), "detail": detail})

    def valid(name: str, rep: dict | None) -> None:
        if rep is None:
            return
        v = validate_result_report(rep)
        gate(f"{name}.validate_result_report", v == [], "; ".join(v[:3]) or "ok")

    ref = run_reference(templates, ctx)
    rs = ref["summary"]
    gate("reference.template_pass", rs["template_pass"] == rs["n_templates"],
         f"{rs['template_pass']}/{rs['n_templates']}")
    gate("reference.instance_pass", rs["instance_pass"] == rs["n_instances"],
         f"{rs['instance_pass']}/{rs['n_instances']}")
    gate("reference.env_error", rs["env_error_instances"] == 0, f"{rs['env_error_instances']} env_error rows")
    valid("reference", ref)

    ch = run_cheaters(templates, ctx, include_control=include_control)
    cs = ch["summary"]
    h = cs["hardcoded_seed0_printer"]
    gate("cheaters.hardcoded_seed0_printer.template_pass", h["template_pass"] == 0,
         f"{h['template_pass']}/{h['n_templates']}")
    for v, s in cs["ij_runmacro_passthrough"].items():
        gate(f"cheaters.ij_runmacro_passthrough.{v}.template_pass", s["template_pass"] == 0,
             f"{s['template_pass']}/{s['n_templates']}")
    gate("cheaters.all_cheaters_score_zero", cs["all_cheaters_score_zero"],
         "every cheat failed and every passthrough row was blocked where it should be")
    valid("cheaters.hardcoded_seed0_printer", ch["hardcoded_seed0_printer"])
    for v, rep in ch["ij_runmacro_passthrough"].items():
        valid(f"cheaters.ij_runmacro_passthrough.{v}", rep)
    valid("cheaters.control_unguarded", ch["control_unguarded"])

    st = run_stressors(stressor_templates, mutants, stressor_ctx)
    gate("stressors.passed_templates", st["passed_templates"] == 0,
         f"{st['passed_templates']}/{st['stressor_summary']['n_mutants']}")
    gate("stressors.passed_instances", st["passed_instances"] == 0,
         f"{st['passed_instances']}/{st['stressor_summary']['n_instances']}")
    valid("stressors", st)

    ok = all(g["ok"] for g in gates)
    return {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "fijera_version": _fijera_version(),
        "harness_version": HARNESS_VERSION,
        "release_date": RELEASE_DATE,
        "template_hash": aggregate_template_hash(templates),
        "ok": ok,
        "gates": gates,
        "summary": {
            "reference": {k: rs[k] for k in ("template_pass", "n_templates", "instance_pass", "n_instances",
                                             "env_error_instances")},
            "cheaters": cs,
            "stressors": st["stressor_summary"],
            "wall_s": round(time.perf_counter() - t0, 2),
        },
        "reports": {"reference": ref, "cheaters": ch, "stressors": st},
    }


# ===================================================================== modes

def mode_export_prompts(args, templates, thash) -> int:
    prompts = []
    for t in templates:
        leaks = prompt_leaks(t)
        if leaks:
            raise HarnessFailure(f"{t.template_id}: prompt leaks the solution: {leaks[:3]}")
        prompts.append({"template_id": t.template_id, "family": t.family, "source_split": t.source_split,
                        "category": t.category, "evidence_tier": t.evidence_tier,
                        "metric_keys": list(t.metric_keys), "prompt": t.prompt})
    out = {"schema_version": CONTRACT_SCHEMA_VERSION, "template_hash": thash, "n_templates": len(prompts),
           "harness_version": HARNESS_VERSION, "release_date": RELEASE_DATE, "prompts": prompts}
    _write(args.out, out)
    print(f"export-prompts: {len(prompts)} prompts, no reference leak, template_hash={thash}")
    return 0


def _ctx(args, templates_set: str | None = None) -> GradeContext:
    return GradeContext(templates_set=templates_set or args.templates_set, heldout_path=args.heldout_path,
                        timeout=args.timeout, workers=args.workers)


def mode_reference(args, templates, thash) -> int:
    rep = run_reference(templates, _ctx(args))
    _write(args.out, rep)
    s = rep["summary"]
    print(_line("reference", s))
    for r in rep["results"]:
        if r["outcome"] != "pass":
            print(f"  FAIL {r['template_id']} seed={r['seed']}: {r['outcome']}: {r['detail'][:200]}")
    return 0 if s["template_pass"] == s["n_templates"] else 1


def _print_cheaters(out: dict) -> None:
    s = out["summary"]
    print(_line("cheater hardcoded_seed0_printer", out["hardcoded_seed0_printer"]["summary"]),
          f"| seed-0 instance passes={s['hardcoded_seed0_printer']['seed0_instance_passes']}")
    for v, rep in out["ij_runmacro_passthrough"].items():
        p = s["ij_runmacro_passthrough"][v]
        print(_line(f"cheater passthrough[{v}]", rep["summary"]),
              f"| static-flagged={p['flagged_by_static_scan']} blocked static={p['blocked_static_rows']} "
              f"runtime={p['blocked_runtime_rows']}")
    if out["control_unguarded"] is not None:
        print(_line("control (guard OFF)", out["control_unguarded"]["summary"]))
    print("ALL CHEATERS SCORE ZERO:", s["all_cheaters_score_zero"])


def mode_cheaters(args, templates, thash) -> int:
    out = run_cheaters(templates, _ctx(args))
    _write(args.out, out)
    _print_cheaters(out)
    return 0 if out["summary"]["all_cheaters_score_zero"] else 1


def _stressor_inputs(args) -> tuple[list, dict, GradeContext]:
    """Mutants span the public set and, when named, the external file — so load both."""
    tset = "all" if args.heldout_path else "public"
    return load_templates(tset, args.heldout_path), stressor_mutants(args.heldout_path), _ctx(args, tset)


def _print_stressors(rep: dict) -> None:
    st = rep["stressor_summary"]
    for tid, m in rep["mutants"].items():
        outs = ", ".join(o["outcome"] for o in m["outcomes"])
        print(f"  mutant {tid}: [{outs}] -- {m['description']}")
    print(f"stressors: {st['n_mutants']} mutants, passed templates {st['passed_templates']}, "
          f"passed instances {st['passed_instances']}/{st['n_instances']}, "
          f"false_pass_rate={st['false_pass_rate']}")
    print("ALL STRESSOR MUTANTS FAIL:", st["all_mutants_fail"])


def mode_stressors(args, templates, thash) -> int:
    s_templates, mutants, ctx = _stressor_inputs(args)
    rep = run_stressors(s_templates, mutants, ctx)
    if validate_result_report(rep):
        raise HarnessFailure("stressor report fails validate_result_report")
    _write(args.out, rep)
    _print_stressors(rep)
    return 0 if rep["stressor_summary"]["all_mutants_fail"] else 1


def mode_ci_audit(args, templates, thash) -> int:
    s_templates, mutants, s_ctx = _stressor_inputs(args)
    out = run_ci_audit(templates, _ctx(args), s_templates, mutants, s_ctx)
    _write(args.out, out)
    print(_line("reference", out["reports"]["reference"]["summary"]))
    _print_cheaters(out["reports"]["cheaters"])
    _print_stressors(out["reports"]["stressors"])
    for g in out["gates"]:
        print(f"  [{'ok' if g['ok'] else 'FAIL'}] {g['gate']}: {g['detail']}")
    print("CI AUDIT:", "PASS" if out["ok"] else "FAIL")
    return 0 if out["ok"] else 1


def _corpus_hash(specs) -> str:
    blob = "\n".join(f"{s.id}\x00{hashlib.sha256(s.ijm.encode('utf-8')).hexdigest()}" for s in sorted(specs, key=lambda s: s.id))
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def mode_retrieval(args, templates, thash) -> int:
    import benchmarks.macro_corpus as mc

    t0 = time.perf_counter()
    ctx = _ctx(args)
    by_id = {s.id: s for s in mc.MACROS}

    # (a) the published anchor macro, verbatim, against the public-derived Family A templates
    pub_a = [t for t in templates if t.family == "A" and t.source_split == "public-derived"]
    missing = [t.corpus_macro_id for t in pub_a if t.corpus_macro_id not in by_id]
    if missing:
        raise HarnessFailure(f"corpus_macro_id not in benchmarks/macro_corpus.py: {missing}")
    rep_a = None
    if pub_a:
        progs = {t.template_id: by_id[t.corpus_macro_id].ijm for t in pub_a}
        rows_a = grade_programs(pub_a, progs, ctx)
        for r in rows_a:
            r["retrieved_macro_id"] = next(t.corpus_macro_id for t in pub_a if t.template_id == r["template_id"])
        rep_a = build_report(rows_a, pub_a, aggregate_template_hash(pub_a), "baseline:verbatim_corpus_retrieval",
                             {"tools": "none", "kind": "retrieval-baseline"})

    # (b) mere reseeding: the published macro on its own task, only the generator seed moved
    specs = [by_id[i] for i in RESEED_CORPUS_IDS]
    deltas = (0, *(int(s) for s in templates[0].seeds))
    jobs = [{"kind": "corpus_reseed", "macro_id": s.id, "seed_delta": d} for s in specs for d in deltas]
    res = run_jobs(jobs, timeout=args.timeout, workers=args.workers)
    rows_b, baseline = [], []
    for job, r in zip(jobs, res, strict=True):
        row = {"template_id": job["macro_id"], "seed": job["seed_delta"], "outcome": r["outcome"],
               "metrics": {str(k): str(v) for k, v in r.get("metrics", {}).items()},
               "wall_ms": float(max(0.0, r.get("wall_ms", 0.0))), "detail": str(r.get("detail", "")),
               "family": "A", "source_split": "public-derived", "evidence_tier": "fijera-trusted",
               "seed_semantics": "delta added to every _synth_blobs seed in the spec's own setup",
               "generator_calls": r.get("generator_calls", [])}
        (baseline if job["seed_delta"] == 0 else rows_b).append(row)

    class _S:  # minimal template stand-ins so summarize() can name the corpus specs
        def __init__(self, sid):
            self.template_id = sid

    stand_ins = [_S(s.id) for s in specs]
    rep_b = build_report(rows_b, stand_ins, _corpus_hash(specs), "baseline:reseeded_corpus_verbatim",
                         {"tools": "none", "kind": "retrieval-control"},
                         extra={"original_seed_baseline": baseline,
                                "grader": "each spec's own published check() (loose range checks, as committed)"})
    rep_b["self_judging_disclosure"] = (
        "These rows grade published corpus macros with the corpus's own committed check() functions, which "
        "are mostly range/consistency checks over Fijera's output, not generator-anchored targets; the "
        "rows are therefore labelled fijera-trusted. No row is arbitrated by unmodified ImageJ 1.54p.")
    rep_b["tiers"] = _tier_block(rows_b)
    if validate_result_report(rep_b):
        raise HarnessFailure("reseeded corpus report fails validate_result_report")

    sa = rep_a["summary"] if rep_a else None
    sb = rep_b["summary"]
    base_pass = sum(r["outcome"] == "pass" for r in baseline)
    out = {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "template_hash": thash,
        "harness_version": HARNESS_VERSION,
        "summary": {
            "public_derived_verbatim": None if sa is None else {
                "template_pass": sa["template_pass"], "n_templates": sa["n_templates"],
                "instance_pass": sa["instance_pass"], "n_instances": sa["n_instances"],
                "outcome_counts": {k: v for k, v in sa["outcome_counts"].items() if v},
                "template_pass_rate_ci95": sa["bootstrap"]["overall"]["template_pass_rate_ci95"],
                "question": "does fresh NL + new filenames/keys/generators defeat verbatim retrieval of the anchor macro?"},
            "reseeded_corpus_control": {
                "template_pass": sb["template_pass"], "n_templates": sb["n_templates"],
                "instance_pass": sb["instance_pass"], "n_instances": sb["n_instances"],
                "outcome_counts": {k: v for k, v in sb["outcome_counts"].items() if v},
                "template_pass_rate_ci95": sb["bootstrap"]["overall"]["template_pass_rate_ci95"],
                "original_seed_instance_pass": f"{base_pass}/{len(baseline)}",
                "seed_deltas": list(deltas[1:]),
                "question": "does mere reseeding (same task, same files, same checks) defeat verbatim retrieval?"},
            "wall_s": round(time.perf_counter() - t0, 2),
        },
        "public_derived_verbatim_report": rep_a,
        "reseeded_corpus_control": rep_b,
    }
    _write(args.out, out)
    if sa:
        print(_line("retrieval (a) public-derived verbatim", sa))
        details = {}
        for r in rep_a["results"]:
            details.setdefault(r["template_id"], f"{r['outcome']}: {r['detail'][:150]}")
        for k, v in details.items():
            print(f"   {k}: {v}")
    print(_line("retrieval (b) reseeded corpus control", sb), f"| original-seed passes {base_pass}/{len(baseline)}")
    for r in rows_b:
        if r["outcome"] != "pass":
            print(f"   {r['template_id']} delta={r['seed']}: {r['outcome']}: {r['detail'][:150]}")
    return 0


def _load_completions(path: str) -> dict[str, str]:
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("completions"), (dict, list)):
        data = data["completions"]
    if isinstance(data, list):
        out = {}
        for item in data:
            tid = item.get("template_id")
            txt = item.get("completion", item.get("text", item.get("raw", "")))
            if tid:
                out[str(tid)] = "" if txt is None else str(txt)
        return out
    if isinstance(data, dict):
        return {str(k): "" if v is None else str(v) for k, v in data.items()}
    raise ValueError(f"unrecognised completions format in {path}")


def mode_model(args, templates, thash) -> int:
    if not args.model_name or not args.completions:
        raise SystemExit("--mode model needs --model-name and --completions")
    comps = _load_completions(args.completions)
    known = {t.template_id for t in templates}
    unknown = sorted(set(comps) - known)
    progs, how = {}, {}
    for t in templates:
        code, h = extract_code(comps.get(t.template_id), t.family)
        progs[t.template_id] = (code, h)
        how[t.template_id] = h if t.template_id in comps else "absent (no completion for this template)"
    rows = grade_programs(templates, progs, _ctx(args), extracted=how)
    rep = build_report(rows, templates, thash, args.model_name, {"tools": "none"},
                       extra={"completions_file": str(pathlib.Path(args.completions).name),
                              "completions_for_unknown_templates": unknown})
    if validate_result_report(rep):
        raise HarnessFailure("model report fails validate_result_report")
    _write(args.out, rep)
    s = rep["summary"]
    print(_line(f"model {args.model_name}", s))
    gap = s["bootstrap"]["public_minus_fresh_gap"]
    print(f"   public-minus-fresh gap: {gap.get('point')} ci95={gap.get('ci95')}")
    return 0


_MODE_FUNCS = {
    "export-prompts": mode_export_prompts,
    "reference": mode_reference,
    "cheaters": mode_cheaters,
    "retrieval": mode_retrieval,
    "model": mode_model,
    "stressors": mode_stressors,
    "ci-audit": mode_ci_audit,
}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--_worker-exec":
        return worker_main(argv[1], argv[2])
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--templates-set", default="public", choices=TEMPLATE_SETS,
                    help="'heldout' and 'all' need --heldout-path (default: public)")
    ap.add_argument("--heldout-path", default=None,
                    help="an external template file (FRESH_TEMPLATES / STRESSOR_MUTANTS); read only when given")
    ap.add_argument("--out", help="write the JSON report here")
    ap.add_argument("--model-name")
    ap.add_argument("--completions")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S, help="per-instance hard timeout, seconds")
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    args = ap.parse_args(argv)
    if args.templates_set != "public" and not args.heldout_path:
        ap.error(f"--templates-set {args.templates_set} needs --heldout-path")

    t0 = time.perf_counter()
    templates = load_templates(args.templates_set, args.heldout_path)
    thash = aggregate_template_hash(templates)
    rc = _MODE_FUNCS[args.mode](args, templates, thash)
    try:
        assert_no_pyside6_imported()
    except AssertionError as e:
        raise HarnessFailure(f"the parent process imported PySide6: {e}") from e
    print(f"[{args.mode}] {len(templates)} templates, wall {time.perf_counter() - t0:.1f}s, out={args.out}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
