"""NOT A TRANSCRIPTION — Layer-B Python-native extension loader (ADR 0023).

Layer B (`pyfiji.ext` + `pyfiji.api`) sits strictly above Layer A (`pyfiji.ij1`):
`src/pyfiji/ij1/` never imports this package. `install(menus=None)` is idempotent,
display-free when `menus is None`, and adds zero invented menu rows on a bare install
with no third-party `entry_points` plugins installed.
"""
from __future__ import annotations

from pyfiji.ext import entry_points

__all__ = ["entry_points", "install"]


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
