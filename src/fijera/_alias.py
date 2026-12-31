"""NOT A TRANSCRIPTION — Live module-alias finder redirecting `fijera.*` to `pyfiji.*`.

Exposes ``fijera.api``, ``fijera.ext``, ``fijera.ij1``, ``fijera.ui``, ``fijera.plugins``,
``fijera.painter``, ``fijera.demo``, and ``fijera.bench_core`` as live proxy modules backed
by the canonical ``pyfiji.*`` modules without copying source files or importing ``PySide6``
eagerly.
"""
from __future__ import annotations

import importlib
import importlib.machinery
import importlib.util
import sys
import types
from collections.abc import MutableMapping

_ALLOWED_ROOTS = frozenset(
    {"api", "ext", "ij1", "ui", "plugins", "painter", "demo", "bench_core"}
)
_OWN_ATTRS = frozenset(
    {
        "__name__",
        "__loader__",
        "__package__",
        "__spec__",
        "__path__",
        "__file__",
        "__cached__",
        "__doc__",
        "__all__",
        "_target_name",
        "_target",
    }
)


class _AliasDict(MutableMapping):
    """Live mapping view merging an `_AliasModule`'s own metadata over its target's `__dict__`.

    Ensures tools that inspect `module.__dict__` directly (such as `pytest>=9`
    `monkeypatch.setattr`, which checks `target.__dict__.get(name, NOTSET)` to decide
    whether to restore or delete on undo) see canonical attributes on `pyfiji.*` rather
    than treating them as absent and calling `delattr` on teardown.
    """

    def __init__(self, own: dict, target: types.ModuleType | None) -> None:
        self._own = own
        self._target = target

    def _target_dict(self) -> dict:
        return self._target.__dict__ if self._target is not None else {}

    def __getitem__(self, key: str):
        if key in self._own:
            return self._own[key]
        tdict = self._target_dict()
        if key in tdict:
            return tdict[key]
        raise KeyError(key)

    def __setitem__(self, key: str, value) -> None:
        if key in _OWN_ATTRS or self._target is None or isinstance(value, _AliasModule):
            self._own[key] = value
        else:
            self._target.__dict__[key] = value

    def __delitem__(self, key: str) -> None:
        if key in _OWN_ATTRS or self._target is None:
            del self._own[key]
        else:
            del self._target.__dict__[key]

    def __iter__(self):
        seen = set(self._own)
        yield from self._own
        for k in self._target_dict():
            if k not in seen:
                yield k

    def __len__(self) -> int:
        return len(set(self._own) | set(self._target_dict()))


class _AliasModule(types.ModuleType):
    """Live proxy module forwarding attribute access and mutations to ``pyfiji.*``."""

    def __init__(self, alias_name: str, target_name: str) -> None:
        super().__init__(alias_name)
        object.__setattr__(self, "_target_name", target_name)
        object.__setattr__(self, "_target", None)

    @property
    def __dict__(self):  # type: ignore[override]
        own = types.ModuleType.__dict__.__get__(self)
        target = object.__getattribute__(self, "_target")
        return _AliasDict(own, target)

    def _load(self) -> types.ModuleType:
        target = object.__getattribute__(self, "_target")
        if target is None:
            target = importlib.import_module(object.__getattribute__(self, "_target_name"))
            object.__setattr__(self, "_target", target)
        return target

    def __getattr__(self, name: str):
        if name in _OWN_ATTRS:
            raise AttributeError(name)
        target = self._load()
        missing = object()
        value = getattr(target, name, missing)
        # A canonical attribute that is not a module (a function or class that happens
        # to share a submodule's name) is the answer, exactly as it is on `pyfiji.*`.
        if value is not missing and not isinstance(value, types.ModuleType):
            return value
        # Otherwise a real submodule must come back as the `fijera.*` alias — never the
        # raw `pyfiji.*` module that an earlier `import pyfiji.<root>.<child>` left bound
        # on the canonical package — so identity does not depend on import order.
        if object.__getattribute__(self, "__spec__").submodule_search_locations is not None:
            alias_name = object.__getattribute__(self, "__name__")
            sub_alias = f"{alias_name}.{name}"
            target_sub = f"{object.__getattribute__(self, '_target_name')}.{name}"
            if sub_alias in sys.modules or importlib.util.find_spec(target_sub) is not None:
                return importlib.import_module(sub_alias)
        if value is not missing:
            return value
        raise AttributeError(
            f"module {object.__getattribute__(self, '__name__')!r} has no attribute {name!r}"
        )

    def __setattr__(self, name: str, value) -> None:
        if name in _OWN_ATTRS or isinstance(value, _AliasModule):
            object.__setattr__(self, name, value)
            return
        setattr(self._load(), name, value)

    def __delattr__(self, name: str) -> None:
        if name in _OWN_ATTRS:
            object.__delattr__(self, name)
            return
        delattr(self._load(), name)

    def __dir__(self) -> list[str]:
        target = self._load()
        return sorted(set(object.__dir__(self)) | set(dir(target)))


class _AliasLoader:
    """Loader returning an `_AliasModule` bound to a canonical `pyfiji.*` module."""

    def __init__(self, target_name: str) -> None:
        self.target_name = target_name

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> types.ModuleType:
        mod = _AliasModule(spec.name, self.target_name)
        if spec.submodule_search_locations is not None:
            object.__setattr__(mod, "__path__", [])
        return mod

    def exec_module(self, module: types.ModuleType) -> None:
        target = module._load()
        doc = getattr(target, "__doc__", None)
        if doc is not None:
            object.__setattr__(module, "__doc__", doc)
        target_all = getattr(target, "__all__", None)
        if target_all is not None:
            exports = list(target_all)
        else:
            exports = [k for k in vars(target) if not k.startswith("_")]
        object.__setattr__(module, "__all__", exports)


class _FijeraAliasFinder:
    """`sys.meta_path` finder resolving `fijera.<root>(.*)` against `pyfiji.<root>(.*)`."""

    def find_spec(self, fullname: str, path=None, target=None):
        if not fullname.startswith("fijera."):
            return None
        rest = fullname[len("fijera.") :]
        root = rest.split(".", 1)[0]
        if root not in _ALLOWED_ROOTS:
            return None
        target_name = f"pyfiji.{rest}"
        target_spec = importlib.util.find_spec(target_name)
        if target_spec is None:
            return None
        is_pkg = target_spec.submodule_search_locations is not None
        spec = importlib.machinery.ModuleSpec(
            fullname,
            _AliasLoader(target_name),  # type: ignore[arg-type]
            is_package=is_pkg,
        )
        if is_pkg:
            spec.submodule_search_locations = []
        return spec


def install() -> None:
    """Idempotently register `_FijeraAliasFinder` on `sys.meta_path`."""
    for finder in sys.meta_path:
        if isinstance(finder, _FijeraAliasFinder):
            return
    sys.meta_path.insert(0, _FijeraAliasFinder())
