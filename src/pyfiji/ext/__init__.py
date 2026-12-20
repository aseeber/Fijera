"""NOT A TRANSCRIPTION — Layer-B Python-native extension loader (ADR 0023).

Layer B (`pyfiji.ext` + `pyfiji.api`) sits strictly above Layer A (`pyfiji.ij1`):
`src/pyfiji/ij1/` never imports this package. `install(menus=None)` is idempotent,
display-free when `menus is None`, and adds zero invented menu rows on a bare install
with no third-party `entry_points` plugins installed.
"""
from __future__ import annotations

import importlib

from pyfiji.ext import entry_points

_LAZY_EXPORTS: dict[str, str] = {
    "build_channel_montage": "pyfiji.ext.reporting",
    "format_citation": "pyfiji.ext.reproducibility",
    "generate_methods_text": "pyfiji.ext.reproducibility",
    "inspect_metadata": "pyfiji.ext.readers",
    "line_profile": "pyfiji.ext.profiling",
    "measure_rois": "pyfiji.ext.segmentation",
    "merge_channels": "pyfiji.ext.volumes",
    "project_hyperstack": "pyfiji.ext.volumes",
    "render_composite_rgb": "pyfiji.ext.reporting",
    "set_channel_display": "pyfiji.ext.writers",
    "slice_hyperstack": "pyfiji.ext.volumes",
    "split_channels": "pyfiji.ext.volumes",
}

__all__ = [
    "build_channel_montage",
    "entry_points",
    "format_citation",
    "generate_methods_text",
    "inspect_metadata",
    "install",
    "line_profile",
    "measure_rois",
    "merge_channels",
    "project_hyperstack",
    "render_composite_rgb",
    "set_channel_display",
    "slice_hyperstack",
    "split_channels",
]


def __getattr__(name: str):
    mod_name = _LAZY_EXPORTS.get(name)
    if mod_name is not None:
        mod = importlib.import_module(mod_name)
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module 'pyfiji.ext' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def install(menus=None, *, entry_points_provider=None) -> list[str]:
    """Install all Layer-B extensions (entry-point plugins and optional built-in modules).

    Safe to call headlessly (`menus=None`, without Qt) or during `MainWindow` menu
    construction (`menus=pyfiji.ij1.menus`, immediately after `plugins.install(menus)`
    and before `executer.register_menu_rows()`). Idempotent across repeated calls.

    Returns the list of command labels installed during this call.
    """
    installed: list[str] = []
    installed.extend(
        entry_points.install(menus=menus, entry_points_provider=entry_points_provider)
    )

    try:
        from . import auto_threshold
        res = auto_threshold.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        from . import readers
        res = readers.install()
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        from . import writers
        res = writers.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    return installed
