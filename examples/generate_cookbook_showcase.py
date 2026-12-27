"""Display-free generator for the Fijera bioimaging cookbook showcase figure.

Runs four offline workflows from ``examples/workflows/`` inside a temporary
directory with zero Qt imports and composites their real PNG outputs into a
single publication-style four-panel showcase image for ``README.md`` and
``docs/cookbook.md``.

CLI usage::

    python examples/generate_cookbook_showcase.py --out docs/images/cookbook-showcase.png
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import pathlib
import sys
import tempfile
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
WORKFLOWS_DIR = REPO_ROOT / "examples" / "workflows"
if SRC_DIR.is_dir() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_BG_COLOR = (14, 26, 36)
_CARD_BG = (22, 36, 49)
_CARD_BORDER = (46, 70, 92)
_TITLE_COLOR = (238, 244, 249)
_SUBTITLE_COLOR = (155, 179, 200)
_ACCENT_COLOR = (242, 169, 0)
_BADGE_BG = (30, 50, 68)


def _load_font(size: int, *, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load a crisp sans-serif TrueType font across Windows, Linux, and macOS."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    )
    for font_path in candidates:
        if pathlib.Path(font_path).is_file():
            try:
                return ImageFont.truetype(font_path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _load_workflow(filename: str) -> Any:
    path = WORKFLOWS_DIR / filename
    spec = importlib.util.spec_from_file_location(f"_showcase_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load workflow script: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fit_panel_image(img: Image.Image, max_w: int, max_h: int) -> Image.Image:
    """Scale a microscopy panel cleanly into ``(max_w, max_h)`` preserving aspect ratio."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    scale = min(max_w / max(w, 1), max_h / max(h, 1))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    # Use nearest-neighbor for small synthetic pixel grids so fluorescence features stay crisp.
    resample = Image.Resampling.NEAREST if max(w, h) <= 64 else Image.Resampling.BICUBIC
    return rgb.resize((new_w, new_h), resample=resample)


def _compose_coloc_pair(composite_path: str, cyto_path: str, max_w: int, max_h: int) -> Image.Image:
    """Place the 2-channel colocalization composite beside its 2D cytofluorogram."""
    gap = 8
    half_w = (max_w - gap) // 2
    with Image.open(composite_path) as im1, Image.open(cyto_path) as im2:
        p1 = _fit_panel_image(im1, half_w, max_h)
        p2 = _fit_panel_image(im2, half_w, max_h)
    side = min(p1.width, p1.height, p2.width, p2.height)
    p1 = p1.resize((side, side), resample=Image.Resampling.NEAREST)
    p2 = p2.resize((side, side), resample=Image.Resampling.BICUBIC)
    canvas = Image.new("RGB", (side * 2 + gap, side), _CARD_BG)
    canvas.paste(p1, (0, 0))
    canvas.paste(p2, (side + gap, 0))
    return canvas


def main(out_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run four offline cookbook workflows and write the four-panel showcase PNG."""
    target = (
        pathlib.Path(out_path)
        if out_path is not None
        else REPO_ROOT / "docs" / "images" / "cookbook-showcase.png"
    )
    target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="fijera_showcase_") as tmp:
        tmp_dir = pathlib.Path(tmp)
        ome_res = _load_workflow("multichannel_ome_figure_pipeline.py").main(out_dir=tmp_dir / "ome")
        coloc_res = _load_workflow("colocalization_costes_qc.py").main(out_dir=tmp_dir / "coloc")
        stitch_res = _load_workflow("stitching_flatfield_correction.py").main(
            out_dir=tmp_dir / "stitch"
        )
        track_res = _load_workflow("timelapse_tracking_msd.py").main(out_dir=tmp_dir / "track")

        width, height = 1280, 390
        canvas = Image.new("RGB", (width, height), _BG_COLOR)
        draw = ImageDraw.Draw(canvas)

        header_font = _load_font(20, bold=True)
        sub_font = _load_font(13, bold=False)
        card_title_font = _load_font(15, bold=True)
        metric_font = _load_font(12, bold=False)

        draw.text(
            (28, 18),
            "Fijera Layer-B Cookbook — Display-Free Pure-Python Bioimaging Outputs",
            fill=_TITLE_COLOR,
            font=header_font,
        )
        draw.text(
            (28, 46),
            "Generated offline via examples/workflows/ (NumPy + Fijera API, zero JVM, zero Qt)",
            fill=_SUBTITLE_COLOR,
            font=sub_font,
        )

        outer_pad = 28
        gap = 16
        card_top = 78
        card_h = height - card_top - 22
        card_w = (width - 2 * outer_pad - 3 * gap) // 4
        img_box_w = card_w - 24
        img_box_h = 186

        with Image.open(ome_res["montage_png"]) as ome_im:
            ome_panel = _fit_panel_image(ome_im, img_box_w, img_box_h)
        coloc_panel = _compose_coloc_pair(
            coloc_res["composite_png"], coloc_res["cytofluorogram_png"], img_box_w, img_box_h
        )
        with Image.open(stitch_res["mosaic_png"]) as stitch_im:
            stitch_panel = _fit_panel_image(stitch_im, img_box_w, img_box_h)
        with Image.open(track_res["maxproj_png"]) as track_im:
            track_panel = _fit_panel_image(track_im, img_box_w, img_box_h)

        panels = [
            (
                "1. 5D OME-Zarr Montage",
                ome_panel,
                f"OME-Zarr v0.5 + OME-TIFF  |  {len(ome_res['roi_rows'])} ROIs",
                "multichannel_ome_figure_pipeline.py",
            ),
            (
                "2. Colocalization & Costes",
                coloc_panel,
                f"r = {coloc_res['pearson_r']:.3f}  |  Costes p = {coloc_res['costes_p_value']:.2f}",
                "colocalization_costes_qc.py",
            ),
            (
                "3. Shading & 2D Stitching",
                stitch_panel,
                f"2x2 tiles  |  RMS = {stitch_res['rms_residual']:.2f} px",
                "stitching_flatfield_correction.py",
            ),
            (
                "4. LAP Tracking & MSD",
                track_panel,
                f"{track_res['n_tracks']} tracks  |  10 frames  |  TrackMate XML",
                "timelapse_tracking_msd.py",
            ),
        ]

        for idx, (title, panel_img, metric, script_name) in enumerate(panels):
            x0 = outer_pad + idx * (card_w + gap)
            y0 = card_top
            x1 = x0 + card_w
            y1 = y0 + card_h

            draw.rounded_rectangle(
                (x0, y0, x1, y1), radius=10, fill=_CARD_BG, outline=_CARD_BORDER, width=1
            )
            draw.text((x0 + 12, y0 + 11), title, fill=_TITLE_COLOR, font=card_title_font)

            # Image viewport frame
            vx0, vy0 = x0 + 12, y0 + 38
            vx1, vy1 = vx0 + img_box_w, vy0 + img_box_h
            draw.rectangle((vx0, vy0, vx1, vy1), fill=(10, 18, 25), outline=(36, 54, 72), width=1)
            px = vx0 + (img_box_w - panel_img.width) // 2
            py = vy0 + (img_box_h - panel_img.height) // 2
            canvas.paste(panel_img, (px, py))

            # Accent metric badge + script name footer
            draw.rounded_rectangle((x0 + 12, vy1 + 10, x1 - 12, vy1 + 34), radius=5, fill=_BADGE_BG)
            draw.text((x0 + 18, vy1 + 15), metric, fill=_ACCENT_COLOR, font=metric_font)
            draw.text((x0 + 14, vy1 + 42), script_name, fill=_SUBTITLE_COLOR, font=metric_font)

        # Ensure deterministic RGB array output without metadata timestamps
        out_arr = np.asarray(canvas, dtype=np.uint8)
        Image.fromarray(out_arr, mode="RGB").save(target, format="PNG", optimize=True)

    return {
        "out_path": str(target),
        "size": [width, height],
        "bytes": target.stat().st_size,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(REPO_ROOT / "docs" / "images" / "cookbook-showcase.png"),
        help="Destination PNG path.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    ns = _parse_args()
    summary = main(out_path=ns.out)
    print(f"Wrote {summary['out_path']} ({summary['size'][0]}x{summary['size'][1]}, {summary['bytes']} bytes)")
