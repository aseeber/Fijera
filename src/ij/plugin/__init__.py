"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility package for ``ij.plugin``.

Exposes the plugin classes Jython scripts import from ``ij.plugin`` — ``Duplicator``,
``ZProjector``, ``ChannelSplitter``, ``RGBStackMerge``, ``ImageCalculator``,
``Concatenator``, ``FolderOpener``, ``HyperStackConverter`` and ``MontageMaker`` —
each one a thin camelCase facade delegating to the matching ``pyfiji.ij1`` module,
plus the ``frame`` and ``filter`` subpackages.
"""
from __future__ import annotations

from typing import Any

from pyfiji.ij1 import channel_splitter as _ij1_cs
from pyfiji.ij1 import concatenator as _ij1_concat
from pyfiji.ij1 import duplicator as _ij1_dup
from pyfiji.ij1 import folder_opener as _ij1_fo
from pyfiji.ij1 import hyper_stack_converter as _ij1_hsc
from pyfiji.ij1 import image_calculator as _ij1_calc
from pyfiji.ij1 import montage_maker as _ij1_mm
from pyfiji.ij1 import rgb_stack_merge as _ij1_merge
from pyfiji.ij1 import z_projector as _ij1_zp

from ij._wrap import _Wrapper, unwrap, wrap_imp
from ij.plugin import filter, frame


class PlugIn:
    """The ``ij.plugin.PlugIn`` interface: one method, which subclasses override."""

    def run(self, arg: str) -> None:
        raise NotImplementedError("PlugIn.run must be overridden")


class Duplicator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.duplicator.Duplicator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_dup.Duplicator())

    def run(self, imp: Any, *args: Any) -> Any:
        """``run(imp)``, ``run(imp, first, last)``, ``run(imp, fC, lC, fZ, lZ, fT, lT)``."""
        return wrap_imp(self._inner.run(unwrap(imp), *args))

    def crop(self, imp: Any) -> Any:
        return wrap_imp(self._inner.crop(unwrap(imp)))


class ZProjector(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.z_projector.ZProjector``."""

    AVG_METHOD = _ij1_zp.AVG_METHOD
    MAX_METHOD = _ij1_zp.MAX_METHOD
    MIN_METHOD = _ij1_zp.MIN_METHOD
    SUM_METHOD = _ij1_zp.SUM_METHOD
    SD_METHOD = _ij1_zp.SD_METHOD
    MEDIAN_METHOD = _ij1_zp.MEDIAN_METHOD
    METHODS = _ij1_zp.METHODS

    #: ``run``'s prefix table, ZProjector.java:87-92.
    _METHOD_PREFIXES = (
        ("av", AVG_METHOD),
        ("max", MAX_METHOD),
        ("min", MIN_METHOD),
        ("sum", SUM_METHOD),
        ("sd", SD_METHOD),
        ("median", MEDIAN_METHOD),
    )

    def __init__(self, imp: Any = None) -> None:
        super().__init__(_ij1_zp.ZProjector(unwrap(imp)))

    @classmethod
    def run(cls, imp: Any, method: str, startSlice: int | None = None,
            stopSlice: int | None = None) -> Any:
        """The static projection door, ZProjector.java:68-99.

        ``method`` is ``"avg"``, ``"min"``, ``"max"``, ``"sum"``, ``"sd"`` or
        ``"median"``, matched by prefix after lowercasing; add ``" all"`` to project
        all hyperstack time points.
        """
        inner = unwrap(imp)
        if startSlice is None:
            startSlice = 1                                    # ZProjector.java:69
        if stopSlice is None:
            stopSlice = inner.stack_size()                    # ZProjector.java:69
        zp = _ij1_zp.ZProjector(inner)                        # :78
        zp.set_start_slice(startSlice)                        # :79
        zp.set_stop_slice(stopSlice)                          # :80
        zp.is_hyperstack = inner.is_hyperstack()              # :81
        if zp.is_hyperstack and startSlice == 1 and stopSlice == inner.stack_size():
            zp.set_default_bounds()                           # :82-83
        if method is None:                                    # :84
            return None
        method = method.lower()                               # :85
        m = -1                                                # :86
        for prefix, value in cls._METHOD_PREFIXES:            # :87-92
            if method.startswith(prefix):
                m = value
                break
        if m < 0:                                             # :93-94
            raise ValueError(f"Invalid projection method: {method}")
        zp.all_time_frames = "all" in method                  # :95
        zp.set_method(m)                                      # :96
        zp.do_projection(True)                                # :97
        return wrap_imp(zp.get_projection())                  # :98

    def setImage(self, imp: Any) -> None:
        self._inner.set_image(unwrap(imp))

    def setMethod(self, projMethod: int) -> None:
        self._inner.set_method(projMethod)

    def setStartSlice(self, n: int) -> None:
        self._inner.set_start_slice(n)

    def setStopSlice(self, n: int) -> None:
        self._inner.set_stop_slice(n)

    def doProjection(self, handleOverlay: bool = False) -> None:
        self._inner.do_projection(handleOverlay)

    def doHyperStackProjection(self, allTimeFrames: bool = True) -> None:
        self._inner.do_hyper_stack_projection(allTimeFrames)

    def doRGBProjection(self) -> None:
        self._inner.do_rgb_projection()

    def getProjection(self) -> Any:
        return wrap_imp(self._inner.get_projection())


class ChannelSplitter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.channel_splitter.ChannelSplitter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_cs.ChannelSplitter())

    @staticmethod
    def split(imp: Any) -> list:
        return [wrap_imp(c) for c in _ij1_cs.split(unwrap(imp))]

    @staticmethod
    def getChannel(imp: Any, c: int) -> Any:
        """Return channel ``c`` as a stack — ImageJ's ``getChannel`` returns an
        ``ImageStack``, not an ``ImagePlus`` (ChannelSplitter.java:100)."""
        return _ij1_cs.get_channel(unwrap(imp), c)

    def splitRGB(self, imp: Any) -> Any:
        return self._inner.split_rgb(unwrap(imp))


class RGBStackMerge(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.rgb_stack_merge.RGBStackMerge``."""

    def __init__(self) -> None:
        super().__init__(_ij1_merge.RGBStackMerge())

    @staticmethod
    def mergeChannels(images: Any, keepSourceImages: bool = False) -> Any:
        return wrap_imp(
            _ij1_merge.merge_channels([unwrap(i) for i in images], keepSourceImages)
        )

    def mergeHyperstacks(self, images: Any, keep: bool = False) -> Any:
        return wrap_imp(self._inner.merge_hyperstacks([unwrap(i) for i in images], keep))


class ImageCalculator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.image_calculator.ImageCalculator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_calc.ImageCalculator())

    @staticmethod
    def run(*args: Any) -> Any:
        """``run(imp1, imp2, operation)`` — the operation string last, as ImageJ 1.53+ has it.

        ImageJ also accepts the pre-1.53 order ``run(operation, imp1, imp2)``; a
        leading string is taken as that form.
        """
        if len(args) != 3:
            raise TypeError(f"ImageCalculator.run takes 3 arguments, got {len(args)}")
        if isinstance(args[0], str):
            operation, img1, img2 = args
        else:
            img1, img2, operation = args
        return wrap_imp(_ij1_calc.run(unwrap(img1), unwrap(img2), operation))

    @staticmethod
    def calculate(img1: Any, img2: Any, operation: str) -> Any:
        return wrap_imp(_ij1_calc.run(unwrap(img1), unwrap(img2), operation))


class Concatenator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.concatenator.Concatenator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_concat.Concatenator())

    @staticmethod
    def run(*imps: Any) -> Any:
        return wrap_imp(_ij1_concat.run(*[unwrap(i) for i in imps]))

    def concatenate(self, imps: Any, keepSourceImages: bool = False) -> Any:
        return wrap_imp(
            self._inner.concatenate([unwrap(i) for i in imps], keepSourceImages)
        )


class FolderOpener(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.folder_opener.FolderOpener``."""

    def __init__(self) -> None:
        super().__init__(_ij1_fo.FolderOpener())

    @staticmethod
    def open(path: str, options: str | None = None) -> Any:
        """``FolderOpener.open(path[, options])``, FolderOpener.java:51-71."""
        fo = _ij1_fo.FolderOpener()                           # :66
        if options is not None:                               # :90-93
            fo.open_as_virtual_stack = "virtual" in options or "use" in options
        fo.run(path)                                          # :69
        return wrap_imp(fo.image)                             # :70

    def run(self, arg: str = "") -> Any:
        return wrap_imp(self._inner.run(arg))


class HyperStackConverter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.hyper_stack_converter.HyperStackConverter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_hsc.HyperStackConverter())

    @staticmethod
    def toHyperStack(imp: Any, c: int, z: int, t: int,
                     order: str | None = "xyczt", mode: str | None = "composite") -> Any:
        return wrap_imp(_ij1_hsc.to_hyper_stack(unwrap(imp), c, z, t, order, mode))

    @staticmethod
    def toStack(imp: Any) -> None:
        _ij1_hsc.to_stack(unwrap(imp))


class MontageMaker(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.montage_maker.MontageMaker``."""

    def __init__(self) -> None:
        super().__init__(_ij1_mm.MontageMaker())

    def makeMontage(self, imp: Any, *args: Any) -> Any:
        """``makeMontage(imp)`` (the dialog's defaults) or the nine-argument form."""
        if args:
            return self.makeMontage2(imp, *args)
        return wrap_imp(self._inner.make_montage(unwrap(imp)))

    def makeMontage2(self, imp: Any, columns: int, rows: int, scale: float,
                     first: int, last: int, inc: int, borderWidth: int,
                     labels: bool) -> Any:
        return wrap_imp(
            self._inner.make_montage2(
                unwrap(imp), columns, rows, scale, first, last, inc, borderWidth, labels
            )
        )

    def makeHyperstackMontage(self, imp: Any, columns: int, rows: int, scale: float,
                              inc: int, borderWidth: int, labels: bool) -> Any:
        return wrap_imp(
            self._inner.make_hyperstack_montage(
                unwrap(imp), columns, rows, scale, inc, borderWidth, labels
            )
        )

    def setFontSize(self, fontSize: int) -> None:
        self._inner.set_font_size(fontSize)


__all__ = [
    "ChannelSplitter",
    "Concatenator",
    "Duplicator",
    "FolderOpener",
    "HyperStackConverter",
    "ImageCalculator",
    "MontageMaker",
    "PlugIn",
    "RGBStackMerge",
    "ZProjector",
    "filter",
    "frame",
]
