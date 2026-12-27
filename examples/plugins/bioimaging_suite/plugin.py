"""NOT A TRANSCRIPTION — backward-compatible shim delegating to ``fijera_bioimaging_suite``."""
from __future__ import annotations

import importlib
import importlib.util
import pathlib
import sys

if __package__:
    _impl = importlib.import_module(f"{__package__}.fijera_bioimaging_suite")
else:
    _pkg_init = pathlib.Path(__file__).resolve().parent / "fijera_bioimaging_suite" / "__init__.py"
    if _pkg_init.is_file():
        _existing = sys.modules.get("fijera_bioimaging_suite")
        if _existing is not None and getattr(_existing, "__file__", None) == str(_pkg_init):
            _impl = _existing
        else:
            _spec = importlib.util.spec_from_file_location(
                "fijera_bioimaging_suite",
                _pkg_init,
                submodule_search_locations=[str(_pkg_init.parent)],
            )
            assert _spec is not None and _spec.loader is not None
            _impl = importlib.util.module_from_spec(_spec)
            sys.modules["fijera_bioimaging_suite"] = _impl
            _spec.loader.exec_module(_impl)
    else:
        _impl = importlib.import_module("fijera_bioimaging_suite")

for _name, _val in vars(_impl).items():
    if not _name.startswith("__"):
        globals()[_name] = _val

__doc__ = _impl.__doc__
