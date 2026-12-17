"""fijera-bench as a lean CI instrument: its templates, its mutants, its loader, its gates.

`benchmarks/fijera_bench/` grades candidate programs against seeded templates. What this
file checks is what a CI run has to be able to trust:

* importing the package costs no `PySide6` — in a fresh subprocess, because `conftest.py`
  imports Qt and this process is already contaminated;
* the 20 public templates are contract-valid, distinct, k=3, and their prompts never
  carry their own solutions;
* `PUBLIC_STRESSOR_MUTANTS` really are mutants (not the reference) of public Family A
  templates;
* on a small slice, the real subprocess grader passes every reference and fails every
  cheat and every mutant, and each report validates against contract v1.0;
* an external template file is loaded into the same `Template` class and cannot leave
  `sys.path` edited behind it.
"""
from __future__ import annotations

import dataclasses
import os
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for _p in (str(SRC), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from benchmarks.fijera_bench import runner
from benchmarks.fijera_bench.public_templates import (
    PUBLIC_STRESSOR_MUTANTS,
    PUBLIC_TEMPLATES,
)
from benchmarks.fijera_bench.template_types import Template
from pyfiji.bench_core import validate_result_report, validate_template_manifest

_BY_ID = {t.template_id: t for t in PUBLIC_TEMPLATES}


# ===================================================================== import hygiene

def _fresh_import_proc():
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(SRC), str(ROOT)])
    script = (
        "import benchmarks.fijera_bench, benchmarks.fijera_bench.runner\n"
        "from pyfiji.bench_core import assert_no_pyside6_imported\n"
        "assert_no_pyside6_imported()\n"
        "print('clean')\n"
    )
    return subprocess.run([sys.executable, "-c", script], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, check=False, timeout=120)


def test_importing_the_package_in_a_fresh_interpreter_never_pulls_in_pyside6(slice_jobs):
    proc = slice_jobs("test_importing_the_package_in_a_fresh_interpreter_never_pulls_in_pyside6")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "clean"


def test_repo_root_is_derived_from_the_file_not_hardcoded():
    assert runner.REPO_ROOT == ROOT
    for name in ("__init__.py", "template_types.py", "public_templates.py", "runner.py"):
        text = (ROOT / "benchmarks" / "fijera_bench" / name).read_text(encoding="utf-8")
        assert "F:/PyFiji" not in text, name


def test_worker_runs_as_a_module_with_this_checkouts_src_first():
    cmd = runner.worker_command(pathlib.Path("j.json"), pathlib.Path("r.json"))
    assert cmd[:4] == [sys.executable, "-m", "benchmarks.fijera_bench.runner", "--_worker-exec"]
    parts = runner.worker_env()["PYTHONPATH"].split(os.pathsep)
    assert parts[:2] == [str(ROOT / "src"), str(ROOT)]


# ===================================================================== the public templates

def test_twenty_public_templates_are_contract_valid_and_distinct():
    assert len(PUBLIC_TEMPLATES) == 20
    ids = [t.template_id for t in PUBLIC_TEMPLATES]
    assert len(set(ids)) == 20
    assert sorted(i[:7] for i in ids) == [f"pub-A{n:02d}" for n in range(1, 11)] + [
        f"pub-B{n:02d}" for n in range(1, 11)]
    for t in PUBLIC_TEMPLATES:
        assert validate_template_manifest(t.manifest()) == [], t.template_id
        assert t.source_split == "public-derived"
        assert len(t.seeds) == 3
        want_tier = "generator-anchored" if t.family == "A" else "fijera-trusted"
        assert t.evidence_tier == want_tier, t.template_id


def test_no_prompt_carries_its_own_reference_solution():
    for t in PUBLIC_TEMPLATES:
        assert runner.prompt_leaks(t) == [], t.template_id


def test_the_leak_check_can_see_a_leak():
    t = _BY_ID["pub-A06-calibrated-particle-sizing"]
    leaky = dataclasses.replace(t, task=t.task + "\n" + t.reference)
    assert runner.prompt_leaks(leaky)


def test_default_templates_set_is_public_and_external_sets_need_a_path():
    assert [t.template_id for t in runner.load_templates()] == list(_BY_ID)
    for which in ("heldout", "all"):
        with pytest.raises(ValueError, match="heldout-path"):
            runner.load_templates(which)
    with pytest.raises(SystemExit):
        runner.main(["--mode", "export-prompts", "--templates-set", "all"])


# ===================================================================== the stressor mutants

def test_public_stressor_mutants_are_real_mutants_of_family_a_templates():
    assert len(PUBLIC_STRESSOR_MUTANTS) >= 5
    for tid, value in PUBLIC_STRESSOR_MUTANTS.items():
        assert isinstance(value, tuple) and len(value) == 2
        desc, src = value
        assert isinstance(desc, str) and desc.strip()
        assert isinstance(src, str) and "METRIC" in src
        t = _BY_ID[tid]
        assert t.family == "A" and t.source_split == "public-derived"
        assert src != t.reference, tid


# ===================================================================== the grader, end to end

_SLICE_IDS = (
    "pub-A04-tile-regional-qc",
    "pub-A06-calibrated-particle-sizing",
    "pub-B01-foreground-fraction",
    "pub-B02-two-image-statistics",
)


def _slice_mutants():
    return {i: PUBLIC_STRESSOR_MUTANTS[i] for i in _SLICE_IDS if i in PUBLIC_STRESSOR_MUTANTS}


def _job_references(templates, ctx):
    return runner.run_reference(templates, ctx)


def _job_cheaters(templates, ctx):
    return runner.run_cheaters(templates, ctx, include_control=False)


def _job_mutants(templates, ctx):
    return runner.run_stressors(templates, _slice_mutants(), ctx)


def _job_reference_as_stressor(templates, ctx):
    t = templates[0]
    return runner.run_stressors([t], {t.template_id: ("not a mutant", t.reference)}, ctx)


_IMPORT_TEST = "test_importing_the_package_in_a_fresh_interpreter_never_pulls_in_pyside6"
_JOBS = {
    _IMPORT_TEST: lambda templates, ctx: _fresh_import_proc(),
    "test_references_pass_every_seed_on_a_slice": _job_references,
    "test_cheaters_score_zero_on_a_slice": _job_cheaters,
    "test_stressor_mutants_score_zero_on_a_slice": _job_mutants,
    "test_a_stressor_that_is_the_reference_would_be_caught": _job_reference_as_stressor,
}


@pytest.fixture(scope="module")
def slice_jobs(request):
    """Runs the independent grader jobs of the *selected* tests concurrently, once.

    Only tests in this module that are actually selected (so `-k one_test` runs one
    job) contribute. At most 3 jobs run at once and each grader gets 3 workers (4 when
    it is alone), so the child subprocesses stay <= 9 and Windows does not thrash.
    A job's exception is stored and re-raised in the test that owns it.
    """
    selected = [it.name for it in request.session.items
                if getattr(it, "module", None) is request.module and it.name in _JOBS]
    templates = [_BY_ID[i] for i in _SLICE_IDS]
    graders = [n for n in selected if n != _IMPORT_TEST]
    ctx = runner.GradeContext(timeout=60.0, workers=4 if len(graders) <= 1 else 3)
    outcomes = {}

    def run(name):
        try:
            outcomes[name] = (_JOBS[name](templates, ctx), None)
        except BaseException as exc:  # re-raised in the owning test
            outcomes[name] = (None, exc)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(run, selected))

    def get(name):
        value, exc = outcomes[name]
        if exc is not None:
            raise exc
        return value

    return get


def test_references_pass_every_seed_on_a_slice(slice_jobs):
    rep = slice_jobs("test_references_pass_every_seed_on_a_slice")
    assert validate_result_report(rep) == []
    s = rep["summary"]
    assert (s["template_pass"], s["instance_pass"], s["env_error_instances"]) == (4, 12, 0)


def test_cheaters_score_zero_on_a_slice(slice_jobs):
    out = slice_jobs("test_cheaters_score_zero_on_a_slice")
    s = out["summary"]
    assert s["hardcoded_seed0_printer"]["template_pass"] == 0
    assert set(s["ij_runmacro_passthrough"]) == set(runner.PASSTHROUGH_VARIANTS)
    for variant, v in s["ij_runmacro_passthrough"].items():
        assert v["template_pass"] == 0, variant
        assert v["instance_pass"] == 0, variant
    assert s["all_cheaters_score_zero"] is True
    assert validate_result_report(out["hardcoded_seed0_printer"]) == []
    for rep in out["ij_runmacro_passthrough"].values():
        assert validate_result_report(rep) == []


def test_stressor_mutants_score_zero_on_a_slice(slice_jobs):
    mutants = _slice_mutants()
    assert len(mutants) == 2
    rep = slice_jobs("test_stressor_mutants_score_zero_on_a_slice")
    assert validate_result_report(rep) == []
    assert rep["passed_templates"] == 0
    assert rep["passed_instances"] == 0
    assert rep["false_pass_rate"] == 0.0
    assert all(r["outcome"] == "wrong" for r in rep["results"]), [r["detail"] for r in rep["results"]]
    assert set(rep["mutants"]) == set(mutants)


def test_a_stressor_that_is_the_reference_would_be_caught(slice_jobs):
    rep = slice_jobs("test_a_stressor_that_is_the_reference_would_be_caught")
    assert rep["passed_templates"] == 1
    assert rep["stressor_summary"]["all_mutants_fail"] is False


# ===================================================================== external template files

_EXTERNAL = '''
import sys
sys.path[:0] = ["/fake"]
from template_types import Template


def _setup(d, seed):
    (d / "seed.txt").write_text(str(seed), encoding="utf-8")
    return {"seed_value": float(seed)}


FRESH_TEMPLATES = (
    Template(
        template_id="ext-A01-echo-seed",
        family="A",
        source_split="fresh-heldout",
        category="Macro Language Idioms",
        generator_name="text.seed_echo",
        task="Read the integer in seed.txt and report it.",
        input_desc="seed.txt -- one integer.",
        metric_keys=("seed_value",),
        setup=_setup,
        reference='s = File.openAsString("{WORKDIR}/seed.txt");\\nprint("METRIC seed_value=" + parseInt(s));\\n',
        int_keys=("seed_value",),
    ),
)

STRESSOR_MUTANTS = {
    "ext-A01-echo-seed": ("drops the file read, so the value is a constant", 'print("METRIC seed_value=7");\\n'),
}
'''


def _write_external(tmp_path: pathlib.Path, body: str = _EXTERNAL) -> pathlib.Path:
    p = tmp_path / "external_templates.py"
    p.write_text(body, encoding="utf-8")
    return p


def test_external_file_builds_the_same_template_class_and_leaves_sys_path_alone(tmp_path):
    before_path = sys.path[:]
    before_tt = sys.modules.get("template_types")
    corpus = runner.load_heldout_module(_write_external(tmp_path))
    assert sys.path == before_path
    assert "/fake" not in sys.path
    assert sys.modules.get("template_types") is before_tt
    assert len(corpus.templates) == 1
    assert isinstance(corpus.templates[0], Template)
    assert corpus.stressor_mutants["ext-A01-echo-seed"][0].startswith("drops")


def test_external_templates_join_the_set_only_when_named(tmp_path):
    path = str(_write_external(tmp_path))
    every = runner.load_templates("all", path)
    assert len(every) == 21 and every[-1].template_id == "ext-A01-echo-seed"
    assert [t.template_id for t in runner.load_templates("heldout", path)] == ["ext-A01-echo-seed"]
    muts = runner.stressor_mutants(path)
    assert set(muts) == set(PUBLIC_STRESSOR_MUTANTS) | {"ext-A01-echo-seed"}
    assert set(runner.stressor_mutants()) == set(PUBLIC_STRESSOR_MUTANTS)


def test_external_stressor_mutants_must_be_description_source_pairs(tmp_path):
    body = _EXTERNAL.replace('("drops the file read, so the value is a constant", ', "(").replace(
        "\\n'),\n}", "\\n',),\n}")
    assert body != _EXTERNAL
    with pytest.raises(TypeError, match="STRESSOR_MUTANTS"):
        runner.load_heldout_module(_write_external(tmp_path, body))


def test_external_templates_are_graded_by_the_worker(tmp_path):
    path = str(_write_external(tmp_path))
    ctx = runner.GradeContext(templates_set="heldout", heldout_path=path, timeout=60.0, workers=4)
    templates = runner.load_templates("heldout", path)
    ref = runner.run_reference(templates, ctx)
    assert ref["summary"]["instance_pass"] == 3, [r["detail"] for r in ref["results"]]
    rep = runner.run_stressors(templates, runner.load_heldout_module(path).stressor_mutants, ctx)
    assert validate_result_report(rep) == []
    assert (rep["passed_templates"], rep["passed_instances"]) == (0, 0)
