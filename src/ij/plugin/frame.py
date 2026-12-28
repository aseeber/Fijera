"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.plugin.frame``.

Exposes ``RoiManager`` delegating directly to ``pyfiji.ij1.roi_manager``.
"""
from __future__ import annotations

from typing import Any

from ij._wrap import _Wrapper, unwrap, wrap_results_table, wrap_roi, wrap_roi_manager
from pyfiji.ij1 import roi_manager as _ij1_rm, window_manager as _ij1_wm


class _StaticOrInstance:
    """Bind ``RoiManager.getName`` as static on the class and bound on an instance."""

    def __get__(self, obj: Any, owner: Any = None):
        if obj is None:
            return _ij1_rm.get_name
        return obj._inner.get_name


class RoiManager(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.roi_manager.RoiManager``."""

    getName = _StaticOrInstance()

    def __init__(self, show: bool = False) -> None:
        if isinstance(show, _ij1_rm.RoiManager):
            super().__init__(show)
        else:
            super().__init__(_ij1_rm.RoiManager(show=show))

    def __repr__(self) -> str:
        return f"ij.RoiManager(count={self._inner.get_count()})"

    @staticmethod
    def getInstance() -> RoiManager | None:
        return wrap_roi_manager(_ij1_rm.get_instance())

    @staticmethod
    def getInstance2() -> RoiManager | None:
        return wrap_roi_manager(_ij1_rm.get_instance2())

    @staticmethod
    def getRawInstance() -> RoiManager | None:
        return wrap_roi_manager(_ij1_rm.get_raw_instance())

    @staticmethod
    def getRoiManager() -> RoiManager:
        return wrap_roi_manager(_ij1_rm.get_roi_manager())

    def add(self, *args: Any) -> Any:
        if len(args) == 0:
            return self._inner.add(False, False)
        if len(args) == 2:
            a0, a1 = args
            if isinstance(a0, bool):
                return self._inner.add(a0, a1)
            return self._inner.add_at(None, unwrap(a0), a1)
        if len(args) == 3:
            imp, roi, n = args
            return self._inner.add_at(unwrap(imp), unwrap(roi), n)
        raise TypeError(f"RoiManager.add takes 0, 2, or 3 arguments, got {len(args)}")

    def addRoi(self, roi: Any) -> bool:
        return self._inner.add_roi(unwrap(roi))

    def setRoi(self, roi: Any, index: int) -> None:
        self._inner.set_roi(unwrap(roi), index)

    def getCount(self) -> int:
        return self._inner.get_count()

    def getRoi(self, index: int):
        return wrap_roi(self._inner.get_roi(index))

    def getRoisAsArray(self) -> list:
        return [wrap_roi(r) for r in self._inner.get_rois_as_array()]

    def getSelectedRoisAsArray(self) -> list:
        return [wrap_roi(r) for r in self._inner.get_selected_rois_as_array()]

    def getIndex(self, name: str) -> int:
        return self._inner.get_index(name)

    def getRoiIndex(self, roi: Any) -> int:
        return self._inner.get_roi_index(unwrap(roi))

    def getROIs(self) -> dict:
        return {k: wrap_roi(v) for k, v in self._inner.get_rois().items()}

    def selected(self) -> int:
        return self._inner.selected()

    def getSelectedIndex(self) -> int:
        return self._inner.get_selected_index()

    def getSelectedIndexes(self) -> list[int]:
        return self._inner.get_selected_indexes()

    def setSelectedIndexes(self, indexes: list[int] | tuple[int, ...]) -> None:
        self._inner.set_selected_indexes(indexes)

    def getIndexes(self) -> list[int]:
        return self._inner.get_indexes()

    def getAllIndexes(self) -> list[int]:
        return self._inner.get_all_indexes()

    def isSelected(self, index: int) -> bool:
        return self._inner.is_selected(index)

    def select(self, *args: Any) -> None:
        if len(args) == 1:
            self._inner.select(args[0])
        elif len(args) == 2:
            self._inner.select_on(unwrap(args[0]), args[1])
        elif len(args) == 3:
            self._inner.select(args[0], args[1], args[2])
        else:
            raise TypeError(f"RoiManager.select takes 1, 2, or 3 arguments, got {len(args)}")

    def deselect(self, *args: Any) -> None:
        if len(args) == 0:
            self._inner.deselect()
        elif len(args) == 1:
            self._inner.deselect_roi(unwrap(args[0]))
        else:
            raise TypeError(f"RoiManager.deselect takes 0 or 1 arguments, got {len(args)}")

    def rename(self, *args: Any) -> Any:
        if len(args) == 1:
            return self._inner.rename(args[0])
        if len(args) == 2:
            return self._inner.rename_at(args[0], args[1])
        raise TypeError(f"RoiManager.rename takes 1 or 2 arguments, got {len(args)}")

    def delete(self, replacing: bool = False) -> Any:
        return self._inner.delete(replacing)

    def reset(self) -> None:
        self._inner.reset()

    def runCommand(self, *args: Any) -> Any:
        if not args:
            raise TypeError("RoiManager.runCommand requires at least 1 argument")
        unwrapped = [unwrap(a) if i == 0 else a for i, a in enumerate(args)]
        return self._inner.run_command(*unwrapped)

    def open(self, path: str) -> bool:
        return self._inner.open(path)

    def save(self, path: str) -> bool:
        return self._inner.save(path)

    def measure(self, imp: Any = None) -> Any:
        target = _ij1_wm.WindowManager.current_image if imp is None else unwrap(imp)
        return self._inner.measure(target)

    def multiMeasure(self, imp_or_cmd: Any = "") -> Any:
        """``multiMeasure(ImagePlus)`` returning ``ResultsTable``, or ``multiMeasure(String)``."""
        if isinstance(imp_or_cmd, str):
            return self._inner.multi_measure(imp_or_cmd)
        return wrap_results_table(self._inner.multi_measure(unwrap(imp_or_cmd)))

    def close(self) -> None:
        self._inner.close()

    def __len__(self) -> int:
        return self._inner.get_count()

    def __iter__(self):
        return (wrap_roi(r) for r in self._inner)


__all__ = ["RoiManager"]
