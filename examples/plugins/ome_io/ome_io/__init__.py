"""NOT A TRANSCRIPTION — cleanroom Virtual TIFF / OME-TIFF / OME-Zarr I/O GUI plugin for PyFiji.

Exposes three commands under `Plugins > PyFiji Examples`:
  * `Open Virtual TIFF / OME-TIFF...` — opens multi-page TIFF / OME-TIFF stacks lazily
    in O(1) RAM via `pyfiji.api.open_image(..., virtual=True)` with a configurable LRU
    `cache_size` (default 4) and logs dimensions + calibration to `IJ.log`.
  * `Save as OME-TIFF...` — writes the active 2D/3D/5D `ImagePlus` as a calibrated
    OME-TIFF via `pyfiji.api.save_ome_tiff(...)` with selectable compression (`None`,
    `deflate`, `lzw`) and logs the written file path and axes to `IJ.log`.
  * `Save as OME-Zarr...` — writes the active 2D/3D/5D `ImagePlus` as an OME-NGFF v0.4
    `.ome.zarr` store via `pyfiji.api.save_ome_zarr(...)` with configurable pyramid
    `levels` (default 1) and logs the written store path and axes to `IJ.log`.

Works identically from:
  * GUI menu click (`Plugins > PyFiji Examples > ...`)
  * `pyfiji.api.run(...)` / `IJ.run(...)` with macro option strings
  * Drop-in `<imagej>/plugins/ome_io/pyfiji.config` OR `pip install` entry points.
"""
from __future__ import annotations

import math
import pathlib

from pyfiji import api
from pyfiji.ij1 import image_plus, macro
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "COMPRESSION_CHOICES",
    "MENU_PATH",
    "OPEN_COMMAND_LABEL",
    "SAVE_COMMAND_LABEL",
    "SAVE_ZARR_COMMAND_LABEL",
    "OpenVirtualOmeTiff",
    "SaveOmeTiff",
    "SaveOmeZarr",
    "get_plugins",
    "register_pyfiji_plugin",
]

MENU_PATH = "Plugins>PyFiji Examples"
OPEN_COMMAND_LABEL = "Open Virtual TIFF / OME-TIFF..."
SAVE_COMMAND_LABEL = "Save as OME-TIFF..."
SAVE_ZARR_COMMAND_LABEL = "Save as OME-Zarr..."

COMPRESSION_CHOICES: tuple[str, ...] = ("None", "deflate", "lzw")


def _default_output_name(imp: ImagePlus) -> str:
    title = (imp.title or "Untitled").strip() or "Untitled"
    lower = title.lower()
    if lower.endswith((".ome.tif", ".ome.tiff")):
        return title
    for ext in (".tiff", ".tif", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"):
        if lower.endswith(ext):
            title = title[: -len(ext)]
            break
    return f"{title}.ome.tif"


def _infer_ome_axes(imp: ImagePlus) -> str:
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c = max(1, int(imp.n_channels))
    if imp.image_type == COLOR_RGB:
        if n_t == 1 and n_z == 1 and n_c == 1:
            return "YXS"
        if n_t == 1 and n_c == 1:
            return "ZYXS"
        if n_z == 1 and n_c == 1:
            return "TYXS"
        return "TZYXS"
    if n_t == 1 and n_z == 1 and n_c == 1:
        return "YX"
    if n_t == 1 and n_c == 1:
        return "ZYX"
    return "TZCYX"


def _format_calibration_summary(imp: ImagePlus) -> str:
    cal = imp.calibration
    if cal is None:
        return "uncalibrated"
    x_unit = cal.unit or "pixel"
    y_unit = cal.y_unit or x_unit
    z_unit = cal.z_unit or x_unit
    parts = [
        f"pixel_width={cal.pixel_width:g} {x_unit}",
        f"pixel_height={cal.pixel_height:g} {y_unit}",
        f"pixel_depth={cal.pixel_depth:g} {z_unit}",
    ]
    if getattr(cal, "frame_interval", 0.0) and cal.frame_interval > 0.0:
        parts.append(f"frame_interval={cal.frame_interval:g} {cal.time_unit or 'sec'}")
    return ", ".join(parts)


def _register_or_show_image(imp: ImagePlus) -> None:
    """Register or display `imp` safely in both GUI and headless/macro sessions."""
    if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
        imp.show()
    else:
        WindowManager.set_current_image(imp)


class OpenVirtualOmeTiff:
    """PyFiji PlugIn opening a TIFF / OME-TIFF lazily via `TiffVirtualStack`."""

    def run(self, arg: str = "") -> None:
        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"file_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Open Virtual TIFF / OME-TIFF")
            gd.add_file_field("File_path:", "", 32)
            gd.add_numeric_field("Cache_size:", 4, 0)
            gd.show_dialog()
            if gd.was_canceled:
                return

            file_path = (gd.get_next_string() or "").strip()
            raw_cache = gd.get_next_number()
            cache_size = (
                max(0, int(round(raw_cache))) if not math.isnan(raw_cache) else 4
            )
        finally:
            if injected_options:
                macro.set_options(None)

        if not file_path:
            IJ.error("Open Virtual TIFF / OME-TIFF", "No input file path specified.")
            return

        if not pathlib.Path(file_path).is_file():
            IJ.error("Open Virtual TIFF / OME-TIFF", f"File not found: {file_path}")
            return

        try:
            imp = api.open_image(file_path, virtual=True, cache_size=cache_size)
        except TypeError:
            imp = api.open_image(file_path, virtual=True)
            if hasattr(imp, "planes") and hasattr(imp.planes, "cache_size"):
                imp.planes.cache_size = cache_size

        _register_or_show_image(imp)

        cal_summary = _format_calibration_summary(imp)
        is_virt = bool(getattr(imp, "is_virtual", lambda: False)())
        IJ.log(
            f"Open Virtual TIFF / OME-TIFF: {imp.title} "
            f"(W={imp.width}, H={imp.height}, C={imp.n_channels}, "
            f"Z={imp.n_slices}, T={imp.n_frames}, virtual={is_virt}, "
            f"cache_size={cache_size}; {cal_summary})"
        )
        IJ.show_status(
            f"Opened virtual stack: {imp.title} "
            f"({imp.width}x{imp.height}, C={imp.n_channels} Z={imp.n_slices} T={imp.n_frames})"
        )


class SaveOmeTiff:
    """PyFiji PlugIn saving the active `ImagePlus` as a calibrated OME-TIFF."""

    def run(self, arg: str = "") -> None:
        imp = api.active_image()
        if imp is None:
            IJ.error("Save as OME-TIFF", "No image open.")
            return

        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"output_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Save as OME-TIFF")
            gd.add_file_field("Output_path:", _default_output_name(imp), 32)
            gd.add_choice("Compression:", COMPRESSION_CHOICES, COMPRESSION_CHOICES[0])
            gd.show_dialog()
            if gd.was_canceled:
                return

            output_path = (gd.get_next_string() or "").strip()
            compression_choice = (
                gd.get_next_choice() or COMPRESSION_CHOICES[0]
            ).strip()
        finally:
            if injected_options:
                macro.set_options(None)

        if not output_path:
            IJ.error("Save as OME-TIFF", "No output file path specified.")
            return

        compression_arg = (
            None
            if compression_choice.lower() in ("", "none", "uncompressed")
            else compression_choice
        )
        written = api.save_ome_tiff(imp, output_path, compression=compression_arg)
        axes = _infer_ome_axes(imp)
        IJ.log(
            f"Save as OME-TIFF: wrote {written} "
            f"(axes={axes}, C={imp.n_channels}, Z={imp.n_slices}, "
            f"T={imp.n_frames}, compression={compression_choice})"
        )
        IJ.show_status(f"Saved OME-TIFF: {written.name} ({axes})")


def _default_zarr_output_name(imp: ImagePlus) -> str:
    title = (imp.title or "Untitled").strip() or "Untitled"
    lower = title.lower()
    if lower.endswith(".ome.zarr"):
        return title
    for ext in (".zarr", ".ome.tiff", ".ome.tif", ".tiff", ".tif", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"):
        if lower.endswith(ext):
            title = title[: -len(ext)]
            break
    return f"{title}.ome.zarr"


def _infer_zarr_axes(imp: ImagePlus) -> str:
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c_raw = max(1, int(imp.n_channels))
    n_c = n_c_raw * 3 if imp.image_type == COLOR_RGB else n_c_raw
    sizes = {
        "T": n_t,
        "C": n_c,
        "Z": n_z,
        "Y": max(1, int(imp.height)),
        "X": max(1, int(imp.width)),
    }
    return "".join(ax for ax in ("T", "C", "Z", "Y", "X") if ax in ("Y", "X") or sizes[ax] > 1)


class SaveOmeZarr:
    """PyFiji PlugIn saving the active `ImagePlus` as an OME-NGFF v0.4 `.ome.zarr` store."""

    def run(self, arg: str = "") -> None:
        imp = api.active_image()
        if imp is None:
            IJ.error("Save as OME-Zarr", "No image open.")
            return

        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"output_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Save as OME-Zarr")
            gd.add_file_field("Output_path:", _default_zarr_output_name(imp), 32)
            gd.add_numeric_field("Levels:", 1, 0)
            gd.show_dialog()
            if gd.was_canceled:
                return

            output_path = (gd.get_next_string() or "").strip()
            raw_levels = gd.get_next_number()
            levels = max(1, int(round(raw_levels))) if not math.isnan(raw_levels) else 1
        finally:
            if injected_options:
                macro.set_options(None)

        if not output_path:
            IJ.error("Save as OME-Zarr", "No output file path specified.")
            return

        try:
            written = api.save_ome_zarr(imp, output_path, levels=levels)
        except ImportError as exc:
            IJ.error("Save as OME-Zarr", str(exc))
            return
        axes = _infer_zarr_axes(imp)
        IJ.log(
            f"Save as OME-Zarr: wrote {written} "
            f"(axes={axes}, levels={levels}, C={imp.n_channels}, "
            f"Z={imp.n_slices}, T={imp.n_frames})"
        )
        IJ.show_status(f"Saved OME-Zarr: {written.name} ({axes}, levels={levels})")


def get_plugins() -> list[dict[str, object]]:
    """Return `pyfiji.plugins` entry-point descriptors for the `ome_io` commands."""
    return [
        {
            "menu": MENU_PATH,
            "label": OPEN_COMMAND_LABEL,
            "command": OpenVirtualOmeTiff,
            "arg": "",
        },
        {
            "menu": MENU_PATH,
            "label": SAVE_COMMAND_LABEL,
            "command": SaveOmeTiff,
            "arg": "",
        },
        {
            "menu": MENU_PATH,
            "label": SAVE_ZARR_COMMAND_LABEL,
            "command": SaveOmeZarr,
            "arg": "",
        },
    ]


def register_pyfiji_plugin(menus) -> list[dict[str, object]]:
    """Entry-point hook compatible with `pyfiji.ext.entry_points`."""
    return get_plugins()
