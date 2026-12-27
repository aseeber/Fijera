"""Static call-graph reachability from corpus rows to IJ.isMacro() / IJ.macroRunning() (#207).

Reuses ``tools/menu_census.py``'s backing-file filter (71 files, 175 sites, 132 corpus rows)
and ``tools/mechanism_reach.py``'s call-graph tree to separate static file mentions from
guarded call-path reachability, call depth, own-class vs collaborator-only reach, watched-key
exposure, and #187 NonBlockingGenericDialog overlap.
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS_DIR = pathlib.Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import mechanism_reach as mr
import menu_census as mc

IJ_ROOT = mc.IJ_SRC

DECLINES = (
    "tree: no ij1 source tree at build/ij1src -- unpack build/ij1src/ij154p.tar.gz",
)

WATCHED_KEYS: tuple[str, ...] = (
    "NonBlockingGenericDialog",
    "ImageWindow",
    "ImagePlus",
    "GUI",
    "MacroInstaller",
)

ROWS_187: tuple[str, ...] = (
    "Select Next Lane",
    "Plot Lanes",
    "Re-plot Lanes",
    "Label Peaks",
    "Refresh Menus",
)

PINS: dict[str, object] = {
    "files": 71,
    "sites": (175, 174, 1),
    "corpus_rows": 132,
    "reachable": 132,
    "depth_hist": {0: 65, 1: 48, 2: 12, 3: 3, 4: 2, 5: 1, 6: 1},
    "own_class_split": (114, 18),
    "watched_keys": {
        "NonBlockingGenericDialog": 0,
        "ImageWindow": 131,
        "ImagePlus": 131,
        "GUI": 1,
        "MacroInstaller": 131,
    },
    "nbgd_187_overlap": (),
}


def scan_flag_readers(ij_root: pathlib.Path) -> tuple[set[str], int]:
    """Scan ``ij_root/ij`` for IJ.isMacro() or IJ.macroRunning(), excluding ij/IJ.java."""
    if ij_root.resolve() == mc.IJ_SRC.resolve():
        return mc.flag_readers()
    files: set[str] = set()
    sites = 0
    ij_dir = ij_root / "ij"
    if not ij_dir.is_dir():
        return files, sites
    for path in sorted(ij_dir.rglob("*.java")):
        rel = path.relative_to(ij_root).as_posix()
        if rel == "ij/IJ.java":
            continue
        raw = path.read_bytes()
        if b"isMacro()" not in raw and b"macroRunning()" not in raw:
            continue
        for line in raw.decode("utf-8", errors="replace").split("\n"):
            if "isMacro()" in line or "macroRunning()" in line:
                files.add(rel)
                sites += 1
    return files, sites


def collect_flag_nodes(
    files: set[str],
    tree: mr.Tree,
) -> tuple[dict[tuple[str, str], list[tuple[str, int, str]]], int, int]:
    """Partition flag-reader sites into code sites mapped to (klass, method) vs comments."""
    nodes: dict[tuple[str, str], list[tuple[str, int, str]]] = collections.defaultdict(list)
    code_sites = 0
    comment_sites = 0
    for rel in sorted(files):
        klass = rel[:-5].replace("/", ".")
        lines = tree.lines.get(klass, [])
        spans = tree.spans.get(klass, [])
        for ln_idx, line in enumerate(lines, start=1):
            if "isMacro()" not in line and "macroRunning()" not in line:
                continue
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("/*"):
                comment_sites += 1
                continue
            code_sites += 1
            enclosing = [sp for sp in spans if sp[2] <= ln_idx <= sp[3]]
            if enclosing:
                for sp in enclosing:
                    nodes[(klass, sp[0])].append((rel, ln_idx, stripped))
            else:
                nodes[(klass, "<class-or-init>")].append((rel, ln_idx, stripped))
    return dict(nodes), code_sites, comment_sites


def analyze(
    *,
    ij_root: pathlib.Path = IJ_ROOT,
    files: set[str] | None = None,
    sites: int | None = None,
    rows: list[dict[str, str]] | None = None,
    tree: mr.Tree | None = None,
    include_outside: bool = True,
) -> dict[str, object]:
    """Compute guarded reachability from corpus rows to IJ macro-flag reads."""
    if files is None or sites is None:
        scanned_files, scanned_sites = scan_flag_readers(ij_root)
        files = scanned_files if files is None else files
        sites = scanned_sites if sites is None else sites
    if rows is None:
        rows = mc.corpus_rows_backed_by(files)
    if tree is None:
        tree = mr.Tree(ij_root / "ij")

    flag_nodes, code_sites, comment_sites = collect_flag_nodes(files, tree)
    watched_node_sets = {
        wk: {n for n in flag_nodes if n[0].rsplit(".", 1)[-1] == wk}
        for wk in WATCHED_KEYS
    }

    reachable_rows: list[str] = []
    unreachable_rows: list[str] = []
    depth_hist: collections.Counter[int] = collections.Counter()
    own_class_rows: list[str] = []
    collaborator_only_rows: list[str] = []
    watched_counts: dict[str, int] = {wk: 0 for wk in WATCHED_KEYS}
    watched_rows: dict[str, list[dict[str, object]]] = {wk: [] for wk in WATCHED_KEYS}
    nbgd_labels: set[str] = set()
    per_row: list[dict[str, object]] = []

    for r in rows:
        label = r["label"]
        klass = r["klass"]
        arg = r["arg"]
        dist = tree.walk(klass, arg, guards=True)
        hits = [n for n in flag_nodes if n in dist]
        if not hits:
            unreachable_rows.append(label)
            per_row.append(
                {
                    "label": label,
                    "klass": klass,
                    "arg": arg,
                    "reachable": False,
                    "min_depth": None,
                    "own_class": False,
                }
            )
            continue

        reachable_rows.append(label)
        min_depth = min(dist[n][0] for n in hits)
        depth_hist[min_depth] += 1
        own_hits = [dist[n][0] for n in hits if n[0] == klass]
        if own_hits:
            own_class_rows.append(label)
        else:
            collaborator_only_rows.append(label)

        for wk in WATCHED_KEYS:
            wk_hits = [dist[n][0] for n in watched_node_sets[wk] if n in dist]
            if wk_hits:
                watched_counts[wk] += 1
                watched_rows[wk].append(
                    {"label": label, "klass": klass, "arg": arg, "min_depth": min(wk_hits)}
                )
                if wk == "NonBlockingGenericDialog":
                    nbgd_labels.add(label)

        per_row.append(
            {
                "label": label,
                "klass": klass,
                "arg": arg,
                "reachable": True,
                "min_depth": min_depth,
                "own_class": bool(own_hits),
                "own_min_depth": min(own_hits) if own_hits else None,
            }
        )

    nbgd_187_overlap = tuple(sorted(set(ROWS_187) & nbgd_labels))

    outside_total = 0
    outside_reachable = 0
    if include_outside:
        backed_labels = {r["label"] for r in rows}
        for r in mr.rows():
            if r["klass"] not in tree.paths or r["label"] in backed_labels:
                continue
            outside_total += 1
            dist = tree.walk(r["klass"], r["arg"], guards=True)
            if any(n in dist for n in flag_nodes):
                outside_reachable += 1

    return {
        "files": len(files),
        "sites": (sites, code_sites, comment_sites),
        "flag_code_nodes": len(flag_nodes),
        "corpus_rows": len(rows),
        "reachable": len(reachable_rows),
        "unreachable": unreachable_rows,
        "depth_hist": dict(sorted(depth_hist.items())),
        "own_class_split": (len(own_class_rows), len(collaborator_only_rows)),
        "collaborator_only_rows": collaborator_only_rows,
        "watched_keys": watched_counts,
        "watched_rows_detail": {
            wk: (watched_rows[wk] if len(watched_rows[wk]) <= 10 else f"{len(watched_rows[wk])} rows")
            for wk in WATCHED_KEYS
        },
        "nbgd_187_overlap": nbgd_187_overlap,
        "outside_132": {"eligible": outside_total, "reachable": outside_reachable},
        "rows": per_row,
    }


def findings(
    *,
    ij_root: pathlib.Path = IJ_ROOT,
    files: set[str] | None = None,
    sites: int | None = None,
    rows: list[dict[str, str]] | None = None,
    tree: mr.Tree | None = None,
    pins: dict[str, object] | None = None,
    report: dict[str, object] | None = None,
) -> list[str]:
    """Return tagged findings against expected #207 reachability invariants."""
    bad: list[str] = []
    exp = PINS if pins is None else pins
    data = (
        analyze(
            ij_root=ij_root,
            files=files,
            sites=sites,
            rows=rows,
            tree=tree,
            include_outside=False,
        )
        if report is None
        else report
    )

    if data["files"] != exp["files"]:
        bad.append(f"file_count: expected {exp['files']} backing files, got {data['files']}")
    if data["sites"] != exp["sites"]:
        bad.append(
            f"site_count: expected {exp['sites']} (total, code, comment) sites, got {data['sites']}"
        )
    if data["corpus_rows"] != exp["corpus_rows"]:
        bad.append(
            f"corpus_count: expected {exp['corpus_rows']} corpus rows backed by flag readers, "
            f"got {data['corpus_rows']}"
        )
    if data["unreachable"] or data["reachable"] != exp["reachable"]:
        bad.append(
            f"unreachable: reachable={data['reachable']}/{data['corpus_rows']} "
            f"(expected {exp['reachable']}), unreachable={data['unreachable']}"
        )
    if data["depth_hist"] != exp["depth_hist"]:
        bad.append(f"depth_hist: expected {exp['depth_hist']}, got {data['depth_hist']}")
    if data["own_class_split"] != exp["own_class_split"]:
        bad.append(
            f"own_class_split: expected {exp['own_class_split']} (own, collaborator-only), "
            f"got {data['own_class_split']}"
        )
    if data["watched_keys"] != exp["watched_keys"]:
        bad.append(f"watched_keys: expected {exp['watched_keys']}, got {data['watched_keys']}")
    if data["nbgd_187_overlap"] != exp["nbgd_187_overlap"]:
        bad.append(
            f"nbgd_187_overlap: expected {exp['nbgd_187_overlap']}, got {data['nbgd_187_overlap']}"
        )
    return bad


def check(*, ij_root: pathlib.Path = IJ_ROOT) -> int:
    if not (ij_root / "ij").is_dir():
        print("DECLINED tree: no ij1 source tree at build/ij1src -- unpack build/ij1src/ij154p.tar.gz")
        return 0
    bad = findings(ij_root=ij_root)
    if bad:
        print(f"{len(bad)} finding(s)")
        for item in bad:
            print(f"  {item}")
        return 1
    print("0 finding(s)")
    print(
        f"macro_flag_reach: {PINS['corpus_rows']}/{PINS['corpus_rows']} rows reach "
        f"{PINS['sites'][1]} code flag-read sites across {PINS['files']} files "
        f"(own={PINS['own_class_split'][0]}, collaborator-only={PINS['own_class_split'][1]}, "
        f"nbgd_187_overlap={len(PINS['nbgd_187_overlap'])})"
    )
    return 0


def format_report(data: dict[str, object]) -> str:
    lines = [
        f"#207 Macro-flag reachability ({data['corpus_rows']} corpus rows / {data['files']} files / {data['sites']} sites)",
        f"  reachable: {data['reachable']}/{data['corpus_rows']} (unreachable={len(data['unreachable'])})",
        f"  min_depth_hist: {data['depth_hist']}",
        f"  own_class_split (own, collaborator-only): {data['own_class_split']} | collaborator-only={data['collaborator_only_rows']}",
        f"  watched_keys: {data['watched_keys']}",
        f"  nbgd_187_overlap: {data['nbgd_187_overlap']}",
        f"  outside_132_transitive: {data['outside_132']}",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze guarded reachability from corpus rows to IJ.isMacro()/macroRunning()."
    )
    parser.add_argument("--check", action="store_true", help="Verify #207 pins.")
    parser.add_argument("--json", action="store_true", help="Emit JSON analysis output.")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    if not (IJ_ROOT / "ij").is_dir():
        print("DECLINED tree: no ij1 source tree at build/ij1src -- unpack build/ij1src/ij154p.tar.gz")
        return 0
    data = analyze()
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(format_report(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
