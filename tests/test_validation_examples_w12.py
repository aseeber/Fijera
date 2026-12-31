"""Run the documented Fijera quickstart and macro preflight headlessly."""

from __future__ import annotations

import ast
import inspect
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PYTHON_FENCE = re.compile(r"^```python[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)


def _run_headless(code: str, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    probe = f"""
import sys

sys.path.insert(0, {str(ROOT / 'src')!r})
qt_requests = []

class BlockQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PySide6' or fullname.startswith('PySide6.'):
            qt_requests.append(fullname)
            raise AssertionError(f'Unexpected PySide6 import: {{fullname}}')

sys.meta_path.insert(0, BlockQt())
try:
    exec({code!r})
finally:
    qt_modules = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]
    assert not qt_requests and not qt_modules, (qt_requests, qt_modules)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-X", "utf8", "-c", probe, *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    return result


@pytest.mark.parametrize("path", ["docs/getting-started.md", "docs/python-api.md"])
def test_python_doc_examples_bind_to_live_api(path):
    from fijera import api

    document = (ROOT / path).read_text(encoding="utf-8")
    examples = list(PYTHON_FENCE.finditer(document))
    assert examples, f"No Python examples found in {path}"
    for example in examples:
        first_line = document.count("\n", 0, example.start(1)) + 1
        tree = ast.parse("\n" * (first_line - 1) + example[1], filename=path)
        for call in ast.walk(tree):
            if not (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name)
                and call.func.value.id == "api"
            ):
                continue
            name = call.func.attr
            location = f"{path}:{call.lineno}: api.{name}"
            assert name in api.__all__, f"{location} is not a public export"
            function = getattr(api, name, None)
            assert callable(function), f"{location} is not callable"

            # Unpacking can supply an unknown number of arguments or keyword names.
            if any(isinstance(arg, ast.Starred) for arg in call.args) or any(
                keyword.arg is None for keyword in call.keywords
            ):
                continue

            keywords = {keyword.arg: keyword.value for keyword in call.keywords}
            assert len(keywords) == len(call.keywords), f"{location} repeats a keyword"
            try:
                inspect.signature(function).bind(*call.args, **keywords)
            except TypeError as exc:
                pytest.fail(f"{location}: {exc}")


def test_getting_started_methods_text_runs_headlessly(tmp_path):
    document = (ROOT / "docs/getting-started.md").read_text(encoding="utf-8")
    (example,) = (
        fence[1] for fence in PYTHON_FENCE.finditer(document)
        if "api.generate_methods_text(" in fence[1]
    )
    result = _run_headless(example, tmp_path)
    assert "Processing steps" in result.stdout
    assert "segment_nuclei" in result.stdout
    assert "otsu" in result.stdout


def test_readme_calibrated_headless_workflow(tmp_path):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### 3. Calibrated headless workflow", 1)[1]
    example = section.split("```python\n", 1)[1].split("\n```", 1)[0]
    checks = """
np.testing.assert_array_equal(plane, np.arange(12, dtype=np.uint16).reshape(3, 4))
assert plane.dtype == np.uint16
assert calibration['axes'] == 'ZYX'
assert calibration['scale'] == (1.5, 0.5, 0.25)
assert calibration['unit'] == 'µm'
"""
    _run_headless(example + checks, tmp_path)


def test_doctor_cli_scans_literals_without_opening_images(tmp_path):
    macro = tmp_path / "segment_nuclei.ijm"
    macro.write_text(
        '// open("comment.oir");\n'
        'open("nuclei.czi");\n'
        'run("Gaussian Blur...", "sigma=2");\n'
        'open(path);\n'
        'run("Bio-Formats Importer");\n',
        encoding="utf-8",
    )
    result = _run_headless(
        'import runpy\nrunpy.run_module("fijera", run_name="__main__", alter_sys=True)',
        tmp_path,
        "--doctor",
        macro.name,
        "--json",
    )
    report = json.loads(result.stdout)
    assert report["errors"] == []
    assert report["ok"] is False
    (file_report,) = report["files"]
    czi, blur, dynamic, bioformats = file_report["findings"]
    assert (czi["line"], czi["target"], czi["extension"]) == (2, "nuclei.czi", ".czi")
    assert czi["status"] in {"supported", "needs_extra"}
    assert (blur["status"], blur["options"]) == ("supported", "sigma=2")
    assert (dynamic["status"], dynamic["target"]) == ("dynamic", None)
    assert (bioformats["status"], bioformats["target"]) == (
        "bioformats_plugin",
        "Bio-Formats Importer",
    )


def test_info_json_is_headless_and_bench_readme_uses_public_templates(tmp_path):
    result = _run_headless(
        'import runpy\nrunpy.run_module("fijera", run_name="__main__", alter_sys=True)',
        tmp_path,
        "--info",
        "--json",
    )
    info = json.loads(result.stdout)
    assert {"fijera_version", "codecs", "optional_formats", "supported_extensions"} <= set(info)
    assert ".ome.zarr" in info["supported_extensions"]
    bench = (ROOT / "benchmarks" / "README.md").read_text(encoding="utf-8")
    assert "--mode ci-audit --templates-set public" in bench
