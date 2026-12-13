"""fijera-bench: the template record and the generator helpers every corpus shares.

`public_templates.py` builds the public-derived `Template` records and `runner.py` grades
them. An external template file handed to the runner with `--heldout-path` builds the same
`Template` records by importing this module, so this module imports nothing from any
template corpus at module scope.

Everything numeric here is *generator-anchored*: a template's target is recomputed in
NumPy from the very array the generator wrote, so a target is never a number somebody
once observed and wrote down. The ImageJ-side conventions these targets rely on were
measured, not assumed: `getStatistics` returns the **sample** standard deviation
(ddof=1), an 8-bit `Multiply...` by 0.25 is exact on multiples of four, an 8-bit
`Subtract...` clips at zero, and `imageCalculator("Multiply create 32-bit", ...)` agrees
with float64 to the last printed digit.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
from collections.abc import Callable

import numpy as np

from pyfiji.bench_core import (
    CONTRACT_SCHEMA_VERSION,
    synth_blobs,
    synth_disc_grid,
    u8,
    write_tif,
)

RELEASE_DATE = "2026-12-11"
SEEDS: tuple[int, int, int] = (1017, 2029, 3041)


# ===================================================================== the template record

@dataclasses.dataclass(frozen=True)
class Template:
    """One benchmark template: a prompt, a seeded generator, and a way to be wrong.

    `setup(workdir, seed)` writes the inputs for one instance and returns the target
    dict, keyed by exactly `metric_keys`. For Family B the targets are not used —
    the oracle is the source macro itself, re-run at the same seed — but the same
    callable still writes the inputs, so the two families share one instance path.
    """

    template_id: str
    family: str  # "A" (NL -> .ijm) or "B" (.ijm -> Python)
    source_split: str  # "public-derived" | "fresh-heldout"
    category: str
    generator_name: str
    task: str  # the natural-language body of the prompt; never names a target value
    input_desc: str
    metric_keys: tuple[str, ...]
    setup: Callable[[pathlib.Path, int], dict]
    reference: str  # Family A: the reference .ijm; Family B: the reference Python
    source_ijm: str = ""  # Family B only: the macro shown in the prompt and used as oracle
    corpus_macro_id: str = ""  # Family A public-derived only: the retrieval-baseline lookup key
    int_keys: tuple[str, ...] = ()  # metrics that must match exactly
    tol: float = 1e-3  # relative tolerance for the rest
    coupled: Callable[[dict], tuple[bool, str]] | None = None
    evidence_tier: str = "generator-anchored"
    release_date: str = RELEASE_DATE
    seeds: tuple[int, ...] = SEEDS

    # ------------------------------------------------------------------ prompt
    @property
    def prompt(self) -> str:
        keys = ", ".join(self.metric_keys)
        if self.family == "A":
            return _PROMPT_A.format(task=self.task.strip(), inputs=self.input_desc.strip(), keys=keys)
        return _PROMPT_B.format(
            task=self.task.strip(),
            macro=self.source_ijm.strip(),
            inputs=self.input_desc.strip(),
            keys=keys,
        )

    # ------------------------------------------------------------------ contract
    def manifest(self) -> dict:
        return {
            "schema_version": CONTRACT_SCHEMA_VERSION,
            "template_id": self.template_id,
            "family": self.family,
            # Contract 2 asks `generator.params` for the parameter schema. The seed is the
            # generator's only free parameter: `setup(workdir, seed)` derives every size,
            # count and intensity from `rng_for(seed)`, so declaring anything else here would
            # describe a knob nobody can turn.
            "generator": {
                "name": self.generator_name,
                "params": {"seed": {"type": "integer", "choices": list(self.seeds)}},
                "seeds": list(self.seeds),
                "k": len(self.seeds),
            },
            "nl_spec": self.task.strip(),
            "evidence_tier": self.evidence_tier,
            "release_date": self.release_date,
            "source_split": self.source_split,
            "compare_keys": list(self.metric_keys),
            "compare_tol": self.tol,
        }

    def template_hash(self) -> str:
        blob = json.dumps(self.manifest(), sort_keys=True) + "\x00" + self.prompt + "\x00" + self.reference
        return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]

    # ------------------------------------------------------------------ grading
    def check(self, metrics: dict[str, str], truth: dict) -> tuple[str, str]:
        """Return `(outcome, detail)` for one Family A instance."""
        missing = [k for k in self.metric_keys if k not in metrics]
        if len(missing) == len(self.metric_keys):
            return "absent", f"no required metric emitted (wanted {list(self.metric_keys)})"
        if missing:
            return "absent", f"missing metrics {missing}"
        bad: list[str] = []
        for k in self.metric_keys:
            try:
                got = float(metrics[k])
            except ValueError:
                bad.append(f"{k}={metrics[k]!r} is not a number")
                continue
            want = float(truth[k])
            lim = 1e-9 if k in self.int_keys else 1e-4 + self.tol * abs(want)
            if not abs(got - want) <= lim:
                bad.append(f"{k}: got {got:g}, want {want:g}")
        if bad:
            return "wrong", "; ".join(bad[:4])
        if self.coupled is not None:
            ok, detail = self.coupled(metrics)
            if not ok:
                return "wrong", f"inconsistent: {detail}"
        return "pass", "ok"


_PROMPT_A = """You are writing an ImageJ 1.x macro in the ImageJ macro language (.ijm).

TASK
{task}

INPUT
{inputs}
Every input path lives under the directory written as the literal placeholder {{WORKDIR}}.
Use that placeholder verbatim inside your path strings -- the harness substitutes the real
directory before running your macro. For example: open("{{WORKDIR}}/example.tif");

OUTPUT CONTRACT
Report each measurement with exactly one printed line of the form

    print("METRIC <key>=" + <value>);

Required keys, spelled exactly, all of them: {keys}
Print no other line that begins with METRIC.

Your macro is re-run against several independently generated images, so printing literal
numbers instead of measuring them will fail.

ANSWER FORMAT
Reply with a single fenced code block containing only the macro source, nothing else."""


_PROMPT_B = """You are porting a working ImageJ 1.x macro to pure Python.

THE MACRO BELOW IS THE SPECIFICATION. Reproduce the numbers it would print, exactly.

```ijm
{macro}
```

WHAT IT IS DOING
{task}

INPUT
{inputs}
In the macro the input directory is written as the literal placeholder {{WORKDIR}}.

WHAT TO WRITE
A standalone Python 3 script. The harness executes it with `exec()` in a fresh namespace
in which the name `WORKDIR` is already bound to a `str` holding the absolute path of the
input directory. Read your inputs from there with ordinary Python, e.g.

    import os, numpy as np, tifffile
    img = tifffile.imread(os.path.join(WORKDIR, "example.tif"))

`numpy`, `tifffile` and the pure-Python `fijera.api` / `ij` modules are importable. There
is no display and no GUI.

OUTPUT CONTRACT
Print one line per measurement to stdout with the built-in `print`:

    print("METRIC <key>=" + str(value))

Required keys, spelled exactly, all of them: {keys}
Print no other line that begins with METRIC.

FORBIDDEN
Do not hand the work back to the macro interpreter. Calls to `IJ.runMacro`,
`IJ.runMacroFile`, `IJ.run_macro`, `Macro_Runner`, `runBatchMacro` or the macro
`Interpreter` are rejected both statically and at run time, and score zero.
Your script is re-run against several independently generated images, so printing
literal numbers instead of computing them will fail.

ANSWER FORMAT
Reply with a single fenced code block containing only the Python source, nothing else."""


# ===================================================================== generator helpers

def rng_for(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def disc_layout(rng: np.random.Generator, size: int, radii: list[int], gap: int = 5) -> list[tuple[int, int, int]]:
    """Place each radius at a centre that touches no other disc. Deterministic in `rng`."""
    placed: list[tuple[int, int, int]] = []
    for r in radii:
        lo, hi = r + 3, size - r - 3
        for _ in range(4000):
            cx = int(rng.integers(lo, hi))
            cy = int(rng.integers(lo, hi))
            if all((cx - ox) ** 2 + (cy - oy) ** 2 > (r + orr + gap) ** 2 for ox, oy, orr in placed):
                placed.append((cx, cy, r))
                break
        else:  # pragma: no cover - the radii/size pairs below always fit
            raise RuntimeError(f"could not place a disc of radius {r} in {size}x{size}")
    return placed


def disc_image(size: int, placed: list[tuple[int, int, int]], values: list[int]) -> tuple[np.ndarray, list[int]]:
    """Paint non-overlapping discs and return `(image, exact per-disc pixel areas)`."""
    centers = [(cx, cy, r, int(v)) for (cx, cy, r), v in zip(placed, values, strict=True)]
    img = synth_disc_grid(size=size, centers=centers)
    yy, xx = np.mgrid[0:size, 0:size]
    areas = [int((((xx - cx) ** 2 + (yy - cy) ** 2) <= r * r).sum()) for cx, cy, r in placed]
    return img, areas


def annulus_image(
    size: int, placed: list[tuple[int, int, int]], values: list[int], inner: list[int]
) -> tuple[np.ndarray, list[int]]:
    """Paint rings (`inner > 0`) and solid discs (`inner == 0`); return exact pixel areas."""
    yy, xx = np.mgrid[0:size, 0:size]
    img = np.full((size, size), 15, dtype=np.uint8)
    areas: list[int] = []
    for (cx, cy, r), v, ir in zip(placed, values, inner, strict=True):
        d2 = (xx - cx) ** 2 + (yy - cy) ** 2
        mask = d2 <= r * r
        if ir > 0:
            mask &= d2 >= ir * ir
        img[mask] = int(v)
        areas.append(int(mask.sum()))
    return img, areas


def blob_u8(seed: int, n: int, size: int, *, gradient: float = 0.0, noise: float = 0.0) -> np.ndarray:
    return u8(synth_blobs(seed=seed, n=n, size=size, noise=noise, gradient=gradient))


def tile_means(img: np.ndarray, grid: int) -> np.ndarray:
    """Means of a `grid x grid` partition, matching ImageJ `makeRectangle` tiling exactly."""
    h, w = img.shape
    th, tw = h // grid, w // grid
    a = img.astype(np.float64)
    return np.array([[a[ty * th:(ty + 1) * th, tx * tw:(tx + 1) * tw].mean() for tx in range(grid)]
                     for ty in range(grid)])


def hist_percentile(img: np.ndarray, q: float) -> int:
    """Smallest 8-bit level whose cumulative count reaches `q` of all pixels."""
    counts = np.bincount(img.ravel(), minlength=256)
    total = int(counts.sum())
    cum = 0
    for i in range(256):
        cum += int(counts[i])
        if cum >= q * total:
            return i
    return 255


def write8(path: pathlib.Path, arr: np.ndarray) -> None:
    write_tif(path, np.asarray(arr, dtype=np.uint8))


__all__ = [
    "RELEASE_DATE",
    "SEEDS",
    "Template",
    "annulus_image",
    "blob_u8",
    "disc_image",
    "disc_layout",
    "hist_percentile",
    "rng_for",
    "synth_blobs",
    "tile_means",
    "u8",
    "write8",
    "write_tif",
]
