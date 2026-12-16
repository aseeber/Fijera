"""Reads back what Fiji recorded about the stack window, the icon and the two dialogs.

    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/stackwindow_reference.js
    python tools/stackwindow_survey.py --check

`tools/stackwindow_reference.js` measures the four surfaces milestone 2 puts on
screen and the live `Image > Stacks` menu. This parses what it wrote, and with
`--check` re-derives every claim that can be re-derived without Fiji. Findings in
`docs/wayfinder/stack-window.md` (#36).

Needs Fiji *once*. After that the four TSVs and ten PNGs are committed under
`docs/wayfinder/` and everything here runs anywhere.

WHAT `--check` IS FOR, AND WHAT IT IS NOT
----------------------------------------
It is not a `StackWindow` -- `src/pyfiji`'s image window still carries a
`SCROLLBAR_HEIGHT = 16` its own comment calls a guess, and replacing it is
[#38]'s work, not this tool's. What `--check` does is hold the reference to
account, because a reference that agrees only with itself is a copy:

1. **The band's arithmetic.** `sliderHeight` should be the sum of
   `preferredSize.height + ImageWindow.VGAP` over the selectors, and the frame's
   height should be insets + 2*VGAP + canvas + band. Both are recomputed from the
   *other* rows of the same file, for all three window cases, so a wrong number
   contradicts its own neighbours instead of standing unchallenged.

2. **The icon, twice over.** The committed PNGs are re-digested; then the 12x17
   box is checked to be the 12x14 paint plus three rows of the recorded
   background; then the *left 12x17 of the screen capture* is compared with the
   box, which re-runs off the committed files the cross-check the script did once
   in Fiji. A widget reference and a platform reference of the same pixels, each
   the other's witness.

3. **The menu subtraction.** A row of `Image > Stacks` with a props value is
   ij1's; a row without one is Fiji's, or ij1's own code's. Counting them is how
   "Fiji injects these" stops being a claim.

THE ONE NUMBER THAT MATTERS MOST
--------------------------------
The band is **22 px** for a plain stack: a 17-px selector (a native Win32
scrollbar's preferred height, not a constant anyone chose) plus VGAP. PyFiji
guesses 16 and puts nothing where the icon goes.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import re

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build" / "stackwin-reference"

#: `ImageWindow.HGAP`/`VGAP`, measured into the reference's `env` rows rather than
#: hardcoded here -- see `vgap()`.
CASES = ("real17", "small17", "hyper234")
SELECTORS = ("cSelector", "zSelector", "tSelector")

#: The two rows of `Image > Stacks` that are ij1's but are **not** in
#: `IJ_Props.txt`: `Menus.java:177-178` creates them in code as
#: `Image>Stacks>Animation_` and `Image>Stacks>Tools_`, and `:522-523` turns a
#: name's `_` into a space when the name has no space of its own -- which is why
#: the labels on screen carry a trailing one. Without this list the subtraction
#: would credit Fiji with two menus ij1 built.
IJ1_CODE_ROWS = ("Animation ", "Tools ")


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    """A TSV as dicts. Explicit UTF-8, matching the writer that made it."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    head = lines[0].split("\t")
    out = []
    for line in lines[1:]:
        if not line.strip():
            continue
        cells = line.split("\t")
        cells += [""] * (len(head) - len(cells))
        out.append(dict(zip(head, cells, strict=False)))
    return out


def _which(name: str) -> pathlib.Path:
    """Prefer the committed reference; fall back to a fresh build directory."""
    committed = WAYFINDER / name
    return committed if committed.exists() else BUILD / name


def geometry(path: pathlib.Path | None = None) -> dict[tuple[str, str], str]:
    """The geometry table, keyed by (case, what)."""
    rows = _rows(path or _which("stackwin-geometry.tsv"))
    return {(r["case"], r["what"]): r["value"] for r in rows}


def geo(case: str, what: str, table: dict | None = None) -> str:
    table = geometry() if table is None else table
    key = (case, what)
    assert key in table, f"no {case!r}/{what!r} row in stackwin-geometry.tsv"
    return table[key]


def widgets(path: pathlib.Path | None = None) -> list[dict[str, str]]:
    """One row per component of each dialog, with its GridBagConstraints."""
    return _rows(path or _which("stackwin-widgets.tsv"))


def dialog(name: str, path: pathlib.Path | None = None) -> list[dict[str, str]]:
    return [r for r in widgets(path) if r["dialog"] == name]


def menu(path: pathlib.Path | None = None) -> list[dict[str, str]]:
    """The live `Image > Stacks` rows, with ij1's own props value beside each."""
    return _rows(path or _which("stacks-menu.tsv"))


def quirks(path: pathlib.Path | None = None) -> list[tuple[str, str, str]]:
    return [(r["what"], r["input"], r["result"])
            for r in _rows(path or _which("stackwin-quirks.tsv"))]


def quirk(what: str, inp: str = "", path: pathlib.Path | None = None) -> str:
    hits = [r for (w, i, r) in quirks(path) if w == what and i == inp]
    assert hits, f"no {what!r}/{inp!r} row in stackwin-quirks.tsv"
    return hits[0]


def vgap(table: dict | None = None) -> int:
    return int(geo("env", "ImageWindow.VGAP", table))


def dim(value: str) -> tuple[int, int]:
    """`"80x17"` -> `(80, 17)`."""
    w, h = value.split("x")
    return int(w), int(h)


def bounds(value: str) -> tuple[int, int, int, int]:
    """`"13,1006 1434x17"` -> `(13, 1006, 1434, 17)`."""
    origin, size = value.split(" ")
    x, y = origin.split(",")
    w, h = size.split("x")
    return int(x), int(y), int(w), int(h)


def insets(value: str) -> tuple[int, int, int, int]:
    """`"42,8,8,8"` -> `(top, left, bottom, right)`."""
    t, l, b, r = value.split(",")
    return int(t), int(l), int(b), int(r)


def awt_color(value: str) -> tuple[int, int, int] | None:
    """`"java.awt.Color[r=255,g=255,b=255]"` -> `(255, 255, 255)`.

    A `SystemColor` prints as `java.awt.SystemColor[i=17]` and carries no
    components, so it comes back `None` -- the dialogs' background is one of
    those, which is itself the finding: it is whatever Windows says
    `SystemColor.control` is, not a value ij1 chose.
    """
    m = re.search(r"r=(\d+),g=(\d+),b=(\d+)", value)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def band_terms(case: str, table: dict | None = None) -> list[tuple[str, int]]:
    """Each selector that exists in `case`, with its preferred height."""
    table = geometry() if table is None else table
    out = []
    for name in SELECTORS:
        key = (case, f"{name} preferredSize")
        if key in table:
            out.append((name, dim(table[key])[1]))
    return out


def recomputed_band(case: str, table: dict | None = None) -> int:
    """`addScrollbars`' own sum: preferred height + VGAP, per selector."""
    table = geometry() if table is None else table
    return sum(h + vgap(table) for _, h in band_terms(case, table))


def png_argb(path: pathlib.Path) -> np.ndarray:
    """A PNG as a row-major ARGB `uint32` array -- the reference's digest shape."""
    from PIL import Image
    rgb = np.array(Image.open(path).convert("RGB")).astype(np.uint32)
    return (0xFF000000 | (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
            ).astype("<u4")


def png_md5(path: pathlib.Path) -> str:
    return hashlib.md5(png_argb(path).tobytes()).hexdigest()


# --------------------------------------------------------------------------- check
def findings(table: dict | None = None, which=None, menu_rows=None,
             dialogs=None) -> list[str]:
    """Every complaint, each tagged. `which`, `menu_rows` and `dialogs` inject the files.

    `which(name)` -> a PNG path (default `_which`); `menu_rows` is the `Image > Stacks`
    rows (default `menu()`); `dialogs` maps a dialog name to its widget rows (default
    `dialog(name)`).
    """
    table = geometry() if table is None else table
    which = _which if which is None else which
    menu_rows = menu() if menu_rows is None else menu_rows
    bad: list[str] = []

    print("the band's own arithmetic")
    for case in CASES:
        stored = int(geo(case, "sliderHeight field", table))
        again = recomputed_band(case, table)
        terms = " + ".join(f"({h}+{vgap(table)})" for _, h in band_terms(case, table))
        if stored != again:
            bad.append(f"band: {case}: sliderHeight={stored} but {terms} = {again}")
        else:
            print(f"  {case:<9} band {stored:>3} = {terms}")

        top, left, bot, _right = insets(geo(case, "window insets", table))
        _, _, _, canvas_h = bounds(geo(case, "canvas bounds", table))
        predicted = top + bot + 2 * vgap(table) + canvas_h + again
        actual = bounds(geo(case, "window bounds", table))[3]
        if predicted != actual:
            bad.append(f"frame: {case}: frame height {actual} but insets+2*VGAP+canvas+band = {predicted}")
        else:
            print(f"  {case:<9} frame {actual:>4} = {top}+{bot} + {2 * vgap(table)}"
                  f" + {canvas_h} + {again}")

    print("the icon's pixels")
    pairs = [("icon idle", "playpause-fiji-12x14.png"),
             ("icon idle box", "playpause-box-fiji-12x17.png"),
             ("icon animating", "playpause-animating-fiji-12x14.png"),
             ("icon animating box", "playpause-animating-box-fiji-12x17.png"),
             ("icon letter", "sliderletter-z-fiji-12x14.png"),
             ("icon letter c", "sliderletter-c-fiji-12x14.png")]
    for case, name in pairs:
        path = which(name)
        if not path.exists():
            bad.append(f"icon-missing: {name} is missing")
            continue
        want = geo(case, "argb md5", table)
        got = png_md5(path)
        if got != want:
            bad.append(f"icon-md5: {name}: md5 {got} but the reference says {want}")
        else:
            ink = int(geo(case, "non-white pixels", table))
            print(f"  {name:<38} {got[:12]}...  ink {ink:>3}")

    # The box is the paint plus the rows BorderLayout.WEST stretched it into. That
    # those rows are invisible today is a *coincidence* of the background being
    # white, so it is asserted as an equality of colours and not left implied.
    paint = png_argb(which("playpause-fiji-12x14.png"))
    box = png_argb(which("playpause-box-fiji-12x17.png"))
    bg = awt_color(geo("real17", "zSelector icon background", table))
    if bg is None:
        bad.append("icon-bg: the icon's background is not an rgb Color")
    else:
        packed = np.uint32(0xFF000000 | (bg[0] << 16) | (bg[1] << 8) | bg[2])
        rebuilt = np.vstack([paint, np.full((box.shape[0] - paint.shape[0],
                                            paint.shape[1]), packed, dtype="<u4")])
        if not np.array_equal(rebuilt, box):
            bad.append("icon-box: the 12x17 box is not the 12x14 paint plus background rows")
        else:
            extra = box.shape[0] - paint.shape[0]
            print(f"  the box is the paint plus {extra} rows of rgb{bg}"
                  f" -- and rgb{bg} is white, which is the only reason it does not show")

    print("the capture, against the widget it should contain")
    band_png = which(geo("band", "png", table))
    strip = None
    if not band_png.exists():
        bad.append(f"capture-missing: {band_png.name} is missing")
    else:
        strip = png_argb(band_png)
        h, w = box.shape
        left = strip[:h, :w]
        differing = int((left != box).sum())
        if differing:
            bad.append(f"capture: the capture's left {w}x{h} differs from the widget in {differing} px")
        else:
            print(f"  the screen's left {w}x{h} is the widget's {w}x{h}, exactly"
                  f" -- {band_png.name} is of the band, and the widget is what reaches it")

    disabled = which("stackband-disabled-fiji-1434x17.png")
    if not disabled.exists():
        bad.append("disabled-missing: the disabled band capture is missing")
    else:
        d = 0 if strip is None else int((png_argb(disabled) != strip).sum())
        if strip is None:
            pass
        elif d == 0:
            bad.append("disabled-same: the disabled band is pixel-identical to the enabled one,"
                 " so it is not evidence of anything")
        else:
            print(f"  enabled vs disabled: {d} px differ, so the greyed state is measured")

    print("what is in Image > Stacks, and whose it is")
    rows = menu_rows
    ij1 = [r for r in rows if r["props_value"]]
    code = [r for r in rows if not r["props_value"] and r["label"] in IJ1_CODE_ROWS]
    others = [r for r in rows if not r["props_value"] and r["label"] not in IJ1_CODE_ROWS]
    print(f"  {len(rows)} rows on screen: {len(ij1)} from IJ_Props.txt,"
          f" {len(code)} added by ij1 in code, {len(others)} left over")
    for r in code:
        print(f"    row {r['idx']:>2}  {r['kind']:<9} {r['label']!r}"
              f"   ij1, Menus.java:177-178 (the trailing space is the '_')")
    for r in others:
        print(f"    row {r['idx']:>2}  {r['kind']:<9} {r['label']!r}   Fiji's")
    # ij1's rows should be a prefix: stacks01..stacks17 in order, then everything
    # else. A props row appearing *after* a non-props row would mean Fiji had
    # inserted into the middle, which is a different problem from appending.
    first_other = min((int(r["idx"]) for r in others), default = len(rows) + 1)
    late = [r["idx"] for r in ij1 if int(r["idx"]) > first_other]
    if late:
        bad.append(f"menu-order: IJ_Props rows appear after row {first_other}: {late}")
    else:
        print(f"  ij1's rows are rows 1-{len(ij1)}, unbroken, so the rest are appended")

    print("the two dialogs")
    for name in ("zprojection", "importsequence"):
        rows = dialog(name) if dialogs is None else dialogs.get(name, [])
        if not rows:
            bad.append(f"dialog-empty: no widget rows for {name}")
            continue
        kinds = {}
        for r in rows:
            kinds[r["class"]] = kinds.get(r["class"], 0) + 1
        print(f"  {name:<15} {len(rows):>2} components, {len(kinds)} classes: " +
              ", ".join(f"{k.split('.')[-1]}x{v}" for k, v in sorted(kinds.items())))
        # Every label sits east of its field and every field west of its label:
        # that is GenericDialog's whole two-column shape, and it is one assertion.
        for r in rows:
            if not r["gbc"]:
                continue
            anchor = int(re.search(r"anchor=(\d+)", r["gbc"]).group(1))
            is_label = r["class"].endswith("Label")
            drawn = "message" in r["text"] or "regex" in r["text"] or "drag" in r["text"]
            if is_label and not drawn and anchor not in (13, 17):
                bad.append(f"anchor: {name} row {r['idx']}: label anchored {anchor}")
    return bad


def check() -> bool:
    bad = findings()
    for msg in bad:
        print(f"  FAIL {msg}")
    return not bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="re-derive every claim the committed files can re-derive")
    args = ap.parse_args()

    table = geometry()
    print(f"Fiji {geo('env', 'IJ.getVersion', table)}"
          f"  guiScale {geo('env', 'Prefs.getGuiScale', table)}"
          f"  VGAP {vgap(table)}")
    print()
    print(f"{'case':<9} {'image':<22} {'sel':>3} {'band':>5} {'frame':>12}  subtitle")
    for case in CASES:
        _x, _y, w, h = bounds(geo(case, "window bounds", table))
        print(f"{case:<9} {geo(case, 'image', table):<22}"
              f" {geo(case, 'selector count', table):>3}"
              f" {geo(case, 'sliderHeight field', table):>5}"
              f" {f'{w}x{h}':>12}  {geo(case, 'subtitle', table)}")
    print()
    for name in ("zprojection", "importsequence"):
        print(f"{name}: {geo(name, 'dialog bounds', table)}"
              f"  client {geo(name, 'client size', table)}")

    if not args.check:
        return 0
    print()
    return 0 if check() else 1


if __name__ == "__main__":
    raise SystemExit(main())
