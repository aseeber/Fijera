"""Offline triage helper for #205's 20 Discharged rows asking for an armed arm.

Joins the 20 #205 labels against ``tools/empty_cells.py``, ``tools/image_census.py``,
``tools/options_census.py``, and ``build/ij1src/ImageJ-1.54p/ij`` source using
``tools/mechanism_reach.py`` call-graph walks, partitioning the 20 rows into:

- ``already-answered-by-image-census`` (2 rows)
- ``options-string-only`` (12 rows)
- ``precondition-needed`` (6 rows)

Pure offline analysis helper (not a standing sweep instrument).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS_DIR = pathlib.Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import empty_cells as ec
import image_census as ic
import mechanism_reach as mr
import options_census as oc

IJ_SRC = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

ROWS_205: tuple[str, ...] = (
    "Calibrate...",
    "Colors...",
    "DICOM...",
    "FFT Options...",
    "Hyperstack to Stack",
    "Labels...",
    "Line Width...",
    "Measure Overlay",
    "Original Scale",
    "Paste",
    "Properties...",
    "Properties... ",
    "Rename...",
    "Reset",
    "Search...",
    "Set Scale...",
    "Set Slice...",
    "Stop Animation",
    "Translate... ",
    "View 100%",
)

BUCKETS: tuple[str, ...] = (
    "already-answered-by-image-census",
    "options-string-only",
    "precondition-needed",
)

_RUN_MACRO_FILE_RE = re.compile(r'IJ\.runMacroFile\(\s*"ij\.jar:([^"]+)"')
_MAX_DIRECT_DIALOG_DEPTH = 2


def _macro_uses_dialog(ij_src: pathlib.Path, java_rel: pathlib.Path) -> tuple[bool, str | None]:
    java_path = ij_src / java_rel
    if not java_path.is_file():
        return False, None
    text = java_path.read_text(encoding="utf-8", errors="replace")
    for match in _RUN_MACRO_FILE_RE.finditer(text):
        macro_name = match.group(1)
        for base in (ij_src.parent, ij_src):
            macro_file = base / "macros" / f"{macro_name}.txt"
            if macro_file.is_file():
                macro_text = macro_file.read_text(encoding="utf-8", errors="replace")
                if "Dialog.create" in macro_text:
                    return True, f"macros/{macro_name}.txt"
    return False, None


def classify_row(
    label: str,
    *,
    klass: str,
    arg: str,
    ruling: tuple[str, str, str, str, str],
    tree: mr.Tree | None,
    ij_src: pathlib.Path = IJ_SRC,
    image_census_labels: set[str] | None = None,
    options_census_labels: set[str] | None = None,
) -> dict[str, object]:
    """Classify a single #205 row from census membership and source call reachability."""
    ic_set = set(ic.NINE) if image_census_labels is None else set(image_census_labels)
    oc_set = set(oc.SEVEN) if options_census_labels is None else set(options_census_labels)
    kind, sub, citation, _discharge, _why = ruling

    if label in ic_set:
        return {
            "label": label,
            "klass": klass,
            "arg": arg,
            "kind": kind,
            "sub": sub,
            "bucket": "already-answered-by-image-census",
            "mechanism": "image_census.NINE",
            "in_options_census": label in oc_set,
            "citation": citation,
        }

    if tree is None:
        return {
            "label": label,
            "klass": klass,
            "arg": arg,
            "kind": kind,
            "sub": sub,
            "bucket": "source-unavailable",
            "mechanism": "missing ij1 source tree",
            "in_options_census": label in oc_set,
            "citation": citation,
        }

    dist = tree.walk(klass, arg, guards=True)
    gd_depths = sorted(
        depth
        for (target_klass, method), (depth, _, _) in dist.items()
        if target_klass == "ij.gui.GenericDialog"
        and method in ("<init>", "showDialog")
        and depth <= _MAX_DIRECT_DIALOG_DEPTH
    )
    if gd_depths:
        return {
            "label": label,
            "klass": klass,
            "arg": arg,
            "kind": kind,
            "sub": sub,
            "bucket": "options-string-only",
            "mechanism": f"GenericDialog at depth {gd_depths[0]}",
            "in_options_census": label in oc_set,
            "citation": citation,
        }

    macro_depths = sorted(
        depth
        for (target_klass, method), (depth, _, _) in dist.items()
        if target_klass == "ij.IJ"
        and method == "runMacroFile"
        and depth <= _MAX_DIRECT_DIALOG_DEPTH
    )
    if macro_depths:
        java_rel = pathlib.Path(*klass.split(".")).with_suffix(".java")
        if java_rel.parts and java_rel.parts[0] == "ij":
            java_rel = pathlib.Path(*java_rel.parts[1:])
        uses_dialog, macro_rel = _macro_uses_dialog(ij_src, java_rel)
        if uses_dialog:
            return {
                "label": label,
                "klass": klass,
                "arg": arg,
                "kind": kind,
                "sub": sub,
                "bucket": "options-string-only",
                "mechanism": f"{macro_rel} Dialog.create via IJ.runMacroFile at depth {macro_depths[0]}",
                "in_options_census": label in oc_set,
                "citation": citation,
            }

    return {
        "label": label,
        "klass": klass,
        "arg": arg,
        "kind": kind,
        "sub": sub,
        "bucket": "precondition-needed",
        "mechanism": f"no direct GenericDialog/Dialog.create (discharge cites {citation.split(';')[0]})",
        "in_options_census": label in oc_set,
        "citation": citation,
    }


def _effect_for_label(effects_rows: list[dict[str, str]], label: str) -> dict[str, str]:
    """Find the unique command-effects row matching *label* without silent dict overwrites."""
    matches = [r for r in effects_rows if r["label"] == label]
    if not matches:
        raise KeyError(f"no command-effects row for label {label!r}")
    if len(matches) > 1:
        raise ValueError(f"ambiguous command-effects rows for label {label!r}: {len(matches)}")
    return matches[0]


def analyze(
    *,
    labels: tuple[str, ...] = ROWS_205,
    ij_src: pathlib.Path = IJ_SRC,
    tree: mr.Tree | None = None,
    rulings: dict[str, tuple[str, str, str, str, str]] | None = None,
    effects_rows: list[dict[str, str]] | None = None,
    image_census_labels: set[str] | None = None,
    options_census_labels: set[str] | None = None,
) -> dict[str, object]:
    """Run full #205 join and return partitioned rows, counts, and 5 design answers."""
    rulings_map = ec.RULINGS if rulings is None else rulings
    eff_list = ec.effects() if effects_rows is None else effects_rows
    if tree is None and ij_src.is_dir():
        tree = mr.Tree(ij_src)

    rows_out: list[dict[str, object]] = []
    by_bucket: dict[str, list[str]] = {b: [] for b in BUCKETS}
    source_unavailable: list[str] = []

    for label in labels:
        ruling = rulings_map[label]
        eff = _effect_for_label(eff_list, label)
        entry = classify_row(
            label,
            klass=eff["klass"],
            arg=eff["arg"],
            ruling=ruling,
            tree=tree,
            ij_src=ij_src,
            image_census_labels=image_census_labels,
            options_census_labels=options_census_labels,
        )
        rows_out.append(entry)
        bucket = str(entry["bucket"])
        if bucket in by_bucket:
            by_bucket[bucket].append(label)
        else:
            source_unavailable.append(label)

    counts = {b: len(by_bucket[b]) for b in BUCKETS}
    if source_unavailable:
        counts["source-unavailable"] = len(source_unavailable)

    return {
        "total": len(rows_out),
        "counts": counts,
        "buckets": by_bucket,
        "source_unavailable": source_unavailable,
        "rows": rows_out,
        "design_answers": design_answers(counts, by_bucket, rows_out),
    }


def design_answers(
    counts: dict[str, int],
    buckets: dict[str, list[str]],
    rows: list[dict[str, object]],
) -> dict[str, object]:
    """Answer #205's five design questions quantitatively from the analyzed partition."""
    options_census_overlap = sorted(
        str(r["label"]) for r in rows if r["bucket"] == "options-string-only" and r["in_options_census"]
    )
    return {
        "q1_separate_instrument_vs_third_column": (
            "Separate census instrument (image_census/options_census pattern), not a 3rd "
            "command-effects.tsv column: armed cells carry armed_how provenance so they cannot be "
            "misread as pristine click cells, and only "
            f"{counts['precondition-needed']} of {sum(counts.values())} rows require a JVM/image precondition."
        ),
        "q2_where_precondition_lives": (
            "Small declarative precondition vocabulary opted into by the "
            f"{counts['precondition-needed']} precondition-needed rows "
            f"({', '.join(buckets['precondition-needed'])}), leaving the 424-row corpus data-driven."
        ),
        "q3_cheapest_instance_first": (
            f"{counts['options-string-only']} rows are options-string-only (requiring no new "
            "precondition mechanism; "
            f"{len(options_census_overlap)} already covered in options_census.SEVEN: "
            f"{', '.join(options_census_overlap)}), and Overlay Options... (in image_census.NINE) "
            "is settled by driving `apply path=...`."
        ),
        "q4_partition_counts": {
            "already-answered-by-image-census": counts["already-answered-by-image-census"],
            "options-string-only": counts["options-string-only"],
            "precondition-needed": counts["precondition-needed"],
        },
        "q5_armed_cell_contract": (
            "An armed cell asserts only the guarded arm's post-precondition delta; it must not "
            "replace a pristine reference cell or stand in for default-state click evidence."
        ),
    }


def format_report(summary: dict[str, object]) -> str:
    counts = summary["counts"]
    buckets = summary["buckets"]
    lines = [
        f"#205 Armed-Arm Triage ({summary['total']} Discharged rows)",
        f"  already-answered-by-image-census ({counts['already-answered-by-image-census']}): "
        + ", ".join(buckets["already-answered-by-image-census"]),
        f"  options-string-only ({counts['options-string-only']}): "
        + ", ".join(buckets["options-string-only"]),
        f"  precondition-needed ({counts['precondition-needed']}): "
        + ", ".join(buckets["precondition-needed"]),
    ]
    if summary["source_unavailable"]:
        lines.append(
            f"  source-unavailable ({len(summary['source_unavailable'])}): "
            + ", ".join(summary["source_unavailable"])
        )
    lines.append("Design answers:")
    for key, val in summary["design_answers"].items():
        lines.append(f"  {key}: {val}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline triage for #205's 20 armed-arm rows.")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON summary.")
    args = parser.parse_args(argv)
    summary = analyze()
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(format_report(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
