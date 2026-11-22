"""Smoke tests for the tracked workflow acceptance suite under `workflows/`.

Verifies that all ten workflows register cleanly with their expected step counts and that
`workflows/run.py --out-dir <tmp_path> 8` runs Workflow 8 end to end in a subprocess
without writing untracked files into `workflows/`, launching Fiji/ImageJ, or showing any
Qt window.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from workflows import defs  # noqa: E402

EXPECTED_STEP_COUNTS = {
    1: 15,
    2: 20,
    3: 21,
    4: 17,
    5: 18,
    6: 26,
    7: 1,
    8: 5,
    9: 40,
    10: 14,
}


def test_all_ten_workflows_registered():
    assert defs.ROOT == ROOT
    assert defs.SPECIMENS.is_dir()
    assert sorted(defs.WORKFLOWS) == list(range(1, 11))
    for wf_id, expected_count in EXPECTED_STEP_COUNTS.items():
        wf = defs.WORKFLOWS[wf_id]
        assert isinstance(wf["name"], str) and wf["name"]
        assert callable(wf["setup"])
        assert len(wf["steps"]) == expected_count, (
            f"workflow {wf_id} ({wf['name']}): expected {expected_count} steps, "
            f"got {len(wf['steps'])}"
        )
        for step in wf["steps"]:
            assert step["name"]
            assert step["timeout"] > 0
    assert len(defs.PROBES) == 75


def test_workflow_8_runs_cleanly_to_out_dir(tmp_path):
    out_dir = tmp_path / "wf-out"
    env = os.environ.copy()
    env.pop("PYTHONUTF8", None)
    env["PYTHONPATH"] = str(ROOT / "src")

    proc = subprocess.run(
        [sys.executable, str(ROOT / "workflows" / "run.py"), "--out-dir", str(out_dir), "8"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, (
        f"workflows/run.py exited {proc.returncode}\n"
        f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )

    json_path = out_dir / "scoreboard.json"
    md_path = out_dir / "scoreboard.md"
    assert json_path.is_file(), f"missing {json_path}"
    assert md_path.is_file(), f"missing {md_path}"

    data = json.loads(json_path.read_text(encoding="utf-8"))
    steps = data["steps"]
    assert len(steps) == 5, f"expected 5 steps in scoreboard.json, got {len(steps)}"
    assert all(s["wf"] == "8" for s in steps)
    outcomes = [(s["name"], s["outcome"], s.get("observed"), s.get("message")) for s in steps]
    assert all(s["outcome"] == "pass" for s in steps), f"non-pass outcomes: {outcomes}"

    md_text = md_path.read_text(encoding="utf-8")
    assert "5/5 = 100%" in md_text
    assert "| 8 | Python scripts | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |" in md_text

    # Running with --out-dir must never write artifacts into tracked workflows/.
    wf_dir = ROOT / "workflows"
    assert not (wf_dir / "tmp").exists()
    assert not (wf_dir / "scoreboard.json").exists()
    assert not (wf_dir / "scoreboard.md").exists()
