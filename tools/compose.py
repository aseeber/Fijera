"""Assemble captures into side-by-side comparison sheets.

ADR 0001 sets a *perceptual* fidelity bar, which rules screenshot diffing out as
the acceptance test and leaves human side-by-side review. This builds what a human
reviews. Two sheets:

  compare-main.png    the main windows at 1:1, stacked and labelled
  compare-toolbar.png the first eight toolbar buttons at 4x, where the
                      antialiasing and bevel differences actually live

Written for the four-way toolkit bake-off, so LABELS still names its four
captures. Retarget LABELS for a PyFiji-versus-Fiji comparison; the sheet-building
and the toolbar-locating heuristic are what is worth keeping.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Repo-root shots/, matching tools/capture.py's output directory.
SHOTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "shots")
LABELS = [
    ("qt-main", "PySide6 / Qt 6 - menu bar DRAWN by Qt at 15pt, window tuned to 609 px"),
    ("tk-main", "Tkinter / Tk 8.6 - NATIVE Win32 menu bar, window 625 px"),
    ("wx-main", "wxPython 4.2.5 - NATIVE Win32 menu bar, window 625 px"),
    ("dpg-main", "Dear PyGui 2.3.1 - one OS window, both ij1 windows are panels"),
]


def _font(size):
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def find_toolbar(img, face=(228, 228, 228), tol=8, width=609):
    """Locate the toolbar by its raised button faces. Dear PyGui blends, so the
    match needs a tolerance rather than an exact colour."""
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    hit = np.abs(a - np.array(face, dtype=np.int16)).max(axis=-1) <= tol
    rows = np.nonzero(hit.sum(axis=1) > width * 0.4)[0]
    cols = np.nonzero(hit.sum(axis=0) > 15)[0]
    if rows.size == 0 or cols.size == 0:
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


def compose_main():
    rows, pad, lab_h = [], 12, 26
    for name, label in LABELS:
        p = os.path.join(SHOTS, name + ".png")
        if not os.path.exists(p):
            print(f"missing {p}")
            continue
        img = Image.open(p).convert("RGB")
        if name == "dpg-main":           # crop to the interesting top strip
            img = img.crop((0, 0, img.width, min(img.height, 210)))
        rows.append((img, label))
    if not rows:
        return
    w = max(i.width for i, _ in rows) + 2 * pad
    h = sum(i.height + lab_h + pad for i, _ in rows) + pad
    sheet = Image.new("RGB", (w, h), (250, 250, 250))
    d = ImageDraw.Draw(sheet)
    f = _font(14)
    y = pad
    for img, label in rows:
        d.text((pad, y), label, fill=(20, 20, 20), font=f)
        y += lab_h
        sheet.paste(img, (pad, y))
        d.rectangle([pad - 1, y - 1, pad + img.width, y + img.height],
                    outline=(170, 170, 170))
        y += img.height + pad
    out = os.path.join(SHOTS, "compare-main.png")
    sheet.save(out)
    print("wrote", out, sheet.size)


def compose_toolbar(scale=4, buttons=8):
    """The toolbar at 4x is where fidelity is decided: 1 px bevels, the
    asymmetric fill3DRect edges, and whether icon strokes are antialiased."""
    tiles, pad, lab_h = [], 10, 22
    for name, label in LABELS:
        p = os.path.join(SHOTS, name + ".png")
        if not os.path.exists(p):
            continue
        img = Image.open(p).convert("RGB")
        box = find_toolbar(img)
        if box is None:
            print(f"no toolbar found in {name}")
            continue
        x0, y0, x1, y1 = box
        crop = img.crop((x0 - 1, y0 - 1, min(x1, x0 + 30 * buttons), y1 + 1))
        crop = crop.resize((crop.width * scale, crop.height * scale),
                          Image.NEAREST)
        tiles.append((crop, label.split(" - ")[0], f"toolbar at {x0},{y0}"))
    if not tiles:
        return
    w = max(t.width for t, _, _ in tiles) + 2 * pad
    h = sum(t.height + lab_h + pad for t, _, _ in tiles) + pad
    sheet = Image.new("RGB", (w, h), (250, 250, 250))
    d = ImageDraw.Draw(sheet)
    f = _font(14)
    y = pad
    for tile, label, where in tiles:
        d.text((pad, y), f"{label}   ({where}, {scale}x nearest)",
               fill=(20, 20, 20), font=f)
        y += lab_h
        sheet.paste(tile, (pad, y))
        y += tile.height + pad
    out = os.path.join(SHOTS, "compare-toolbar.png")
    sheet.save(out)
    print("wrote", out, sheet.size)


if __name__ == "__main__":
    compose_main()
    compose_toolbar()
