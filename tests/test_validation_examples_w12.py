"""Run the documented Fijera quickstart and macro preflight headlessly."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
        [sys.executable, "-I", "-X", "utf8", "-c", probe, *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    return result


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


def test_validation_docs_agree_with_portable_manifest_and_wave45_snapshot():
    manifest = json.loads((ROOT / "benchmarks" / "ij_portable.json").read_text(encoding="utf-8"))
    active = manifest["expected_counts"]["active_total"]
    paths = {
        "validation": ROOT / "docs" / "validation.md",
        "bench": ROOT / "benchmarks" / "README.md",
        "readme": ROOT / "README.md",
        "inventory": ROOT / "docs" / "unbuilt-inventory.md",
    }
    raw = {name: path.read_bytes() for name, path in paths.items()}
    assert all(b"\r" not in data for data in raw.values())
    text = {name: data.decode("utf-8") for name, data in raw.items()}
    assert f"all {active} portable specs" in text["validation"]
    assert f"**{active} active portable specs**" in text["bench"]
    assert f"**{active} / {active} `MATCH_EXACT`**" in text["bench"]
    assert f"{active}/{active} portable 3-jar CI specs" in text["readme"]
    for name in ("validation", "bench", "inventory"):
        assert "33095388" in text[name]
    assert "153/240" in text["validation"]
    assert "153 exact matches" in text["readme"]
    assert "Opener.java:871" in text["bench"]
    assert "Macro.java:99-100" in text["bench"]
    assert "Editor.java:523-547" in text["bench"]
    assert "Opener.java:168" in text["bench"]
    assert "Interpreter.java:103-104" in text["bench"]
    assert "RoiManager.java:1380-1421" in text["bench"]
    assert "Functions.java:7300-7313" in text["bench"]
    assert "Analyzer.java:449-450" in text["bench"]
    assert "LUT_Editor.java:44" in text["bench"]
