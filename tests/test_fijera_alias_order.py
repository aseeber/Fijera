"""`fijera.<root>.<child>` is one `_AliasModule` whatever order the imports ran in.

An earlier `import pyfiji.ext.readers` binds the raw canonical module on `pyfiji.ext`, and
`fijera.ext.__getattr__` used to hand that raw module back for `fijera.ext.readers`, so
`fijera.ext.readers is sys.modules["fijera.ext.readers"]` held or failed by import order.
Each order runs in a fresh subprocess because the property lives in `sys.modules`.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

_CHECK = """
import sys
alias = sys.modules["fijera.ext.readers"]
import pyfiji.ext.readers as canonical
assert type(alias).__name__ == "_AliasModule", type(alias)
assert object.__getattribute__(alias, "_target") is canonical
assert alias is not canonical
import fijera.ext
assert fijera.ext.readers is alias
assert getattr(fijera.ext, "readers") is alias
import fijera.ext.readers as imported
assert imported is alias
from fijera.ext import readers as from_import
assert from_import is alias
# Shared state: functions are the canonical objects and a write lands on the canonical module.
assert alias.inspect_metadata is canonical.inspect_metadata
marker = object()
alias._order_probe = marker
try:
    assert canonical._order_probe is marker
finally:
    del alias._order_probe
assert not hasattr(canonical, "_order_probe")
assert "PySide6" not in sys.modules, "PySide6 imported"
print("ok")
"""

_ORDERS = {
    "canonical-first-then-attribute": (
        "import pyfiji.ext.readers\nimport fijera\nfijera.ext.readers\n"
    ),
    "canonical-first-then-getattr": (
        "import pyfiji.ext.readers\nimport fijera\n"
        "import fijera.ext\ngetattr(fijera.ext, 'readers')\n"
    ),
    "canonical-first-then-from-import": (
        "import pyfiji.ext.readers\nfrom fijera import ext\next.readers\n"
    ),
    "canonical-first-then-import": (
        "import pyfiji.ext.readers\nimport fijera.ext.readers\n"
    ),
    "alias-first": "import fijera.ext.readers\nimport pyfiji.ext.readers\n",
    "alias-attribute-only": "import fijera\nfijera.ext.readers\n",
    "canonical-package-then-alias-attribute": (
        "import pyfiji.ext\nimport fijera\nfijera.ext.readers\n"
    ),
}


def _env() -> dict[str, str]:
    env = os.environ.copy()
    src = str(SRC_ROOT)
    existing = env.get("PYTHONPATH", "")
    parts = existing.split(os.pathsep) if existing else []
    if src not in parts:
        env["PYTHONPATH"] = src + (os.pathsep + existing if existing else "")
    return env


_NON_MODULE_CODE = (
    "import sys, types\n"
    "import fijera, fijera.ext\n"
    "import pyfiji.ext\n"
    "pyfiji.ext.readers_probe_fn = lambda: 1\n"
    "assert fijera.ext.readers_probe_fn is pyfiji.ext.readers_probe_fn\n"
    "assert not isinstance(fijera.ext.readers_probe_fn, types.ModuleType)\n"
    "try:\n"
    "    fijera.ext.no_such_child_xyz\n"
    "except AttributeError:\n"
    "    pass\n"
    "else:\n"
    "    raise SystemExit('missing attribute did not raise')\n"
    "print('ok')\n"
)

_POOLED: dict[str, object] = {}


def _code_for(item) -> str | None:
    if item.originalname == "test_child_alias_identity_is_import_order_independent":
        return _ORDERS[item.callspec.params["order"]] + _CHECK
    if item.originalname == "test_non_module_canonical_attribute_still_wins_over_submodule_name":
        return _NON_MODULE_CODE
    return None


def _run(code: str):
    try:
        return subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, env=_env(), timeout=120
        )
    except Exception as exc:  # re-raised in the owning test
        return exc


def _probe(request):
    """Run this module's *selected* probes concurrently, once; `-k one_test` runs only that one."""
    if not _POOLED:
        jobs = {
            it.nodeid: code
            for it in request.session.items
            if it.module is request.module and (code := _code_for(it)) is not None
        }
        with ThreadPoolExecutor(max_workers=4) as pool:
            _POOLED.update(zip(jobs, pool.map(_run, jobs.values()), strict=True))
    result = _POOLED[request.node.nodeid]
    if isinstance(result, Exception):
        raise result
    return result


@pytest.mark.parametrize("order", sorted(_ORDERS))
def test_child_alias_identity_is_import_order_independent(order, request):
    proc = _probe(request)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"


def test_non_module_canonical_attribute_still_wins_over_submodule_name(request):
    """A function sharing a submodule's name stays the function, as on `pyfiji.*`."""
    proc = _probe(request)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"
