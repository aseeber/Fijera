"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility package for ``ij.plugin``.

Exposes the plugin classes Jython scripts import from ``ij.plugin`` — ``Duplicator``,
``ZProjector``, ``ChannelSplitter``, ``RGBStackMerge``, ``ImageCalculator``,
``Concatenator``, ``FolderOpener``, ``HyperStackConverter``, ``MontageMaker``,
``Thresholder``, ``ContrastEnhancer``, ``Filters3D``, ``Slicer``, ``SubstackMaker``,
``StackCombiner``, ``Scaler``, ``LutLoader``, and ``GaussianBlur3D`` — each one a
thin camelCase facade delegating to the matching ``pyfiji.ij1`` module, plus the
``frame`` and ``filter`` subpackages.
"""
from __future__ import annotations

from typing import Any

from ij._wrap import _Wrapper, coerce_color, unwrap, wrap_imp, wrap_roi, wrap_stack
from ij.plugin import filter, frame
from pyfiji.ij1 import (
    batch_processor as _ij1_bp,
    binner as _ij1_binner,
    calibration_bar as _ij1_calbar,
    canvas_resizer as _ij1_cr,
    channel_arranger as _ij1_ca,
    channel_splitter as _ij1_cs,
    colors as _ij1_colors,
    concatenator as _ij1_concat,
    contrast_enhancer as _ij1_ce,
    converter as _ij1_conv,
    distribution as _ij1_dist,
    duplicator as _ij1_dup,
    fft as _ij1_fft,
    fft_math as _ij1_fftm,
    filters3d as _ij1_f3d,
    folder_opener as _ij1_fo,
    gaussian_blur_3d as _ij1_gb3d,
    grouped_z_projector as _ij1_gzp,
    hyper_stack_converter as _ij1_hsc,
    image_calculator as _ij1_calc,
    image_plus as _ij1_ip,
    images_to_stack as _ij1_i2s,
    lut_loader as _ij1_ll,
    macro_runner as _ij1_mr,
    montage_maker as _ij1_mm,
    overlay_commands as _ij1_oc,
    resizer as _ij1_resizer,
    rgb_stack_converter as _ij1_rgbsc,
    rgb_stack_merge as _ij1_merge,
    roi_enlarger as _ij1_re,
    roi_rotator as _ij1_rr,
    roi_scaler as _ij1_rs,
    scale_bar as _ij1_sb,
    scaler as _ij1_scaler,
    selection as _ij1_sel,
    slicer as _ij1_slicer,
    stack_combiner as _ij1_scomb,
    stack_editor as _ij1_se,
    stack_inserter as _ij1_si,
    stack_reducer as _ij1_sred,
    stack_reverser as _ij1_srev,
    straightener as _ij1_str,
    sub_hyperstack_maker as _ij1_shm,
    substack_maker as _ij1_sm,
    thresholder as _ij1_thresholder,
    z_axis_profiler as _ij1_zap,
    z_projector as _ij1_zp,
)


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
        return wrap_stack(_ij1_cs.get_channel(unwrap(imp), c))

    def splitRGB(self, imp: Any) -> Any:
        return [wrap_imp(c) for c in self._inner.split_rgb(unwrap(imp))]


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


class Thresholder(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.thresholder.Thresholder``."""

    def __init__(self) -> None:
        super().__init__(_ij1_thresholder.Thresholder())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def createMask(imp: Any) -> Any:
        from ij.process import wrap_processor

        return wrap_processor(_ij1_thresholder.Thresholder.create_mask(unwrap(imp)))

    @staticmethod
    def setMethod(method: str) -> None:
        _ij1_thresholder.set_method(str(method))

    @staticmethod
    def setBackground(background: str) -> None:
        _ij1_thresholder.set_background(str(background))

    def convertStackToBinary(self, imp: Any) -> None:
        self._inner.convert_stack_to_binary(unwrap(imp))


class ContrastEnhancer(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.contrast_enhancer.ContrastEnhancer``."""

    def __init__(self) -> None:
        super().__init__(_ij1_ce.ContrastEnhancer())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def stretchHistogram(self, imp_or_ip: Any, saturated: float) -> Any:
        inner = unwrap(imp_or_ip)
        if isinstance(inner, _ij1_ip.ImagePlus):
            self._inner.stretch_histogram(inner, float(saturated))
            return None
        res = self._inner.stretch_histogram_ip(inner, float(saturated))
        if res is not None and hasattr(imp_or_ip, "_apply"):
            imp_or_ip._apply(res)
            return imp_or_ip
        return res

    def equalize(self, imp_or_ip: Any) -> Any:
        inner = unwrap(imp_or_ip)
        if isinstance(inner, _ij1_ip.ImagePlus):
            self._inner.equalize(inner)
            return None
        res = self._inner.equalize_ip(inner)
        if res is not None and hasattr(imp_or_ip, "_apply"):
            imp_or_ip._apply(res)
            return imp_or_ip
        return res

    def setNormalize(self, normalize: bool) -> None:
        self._inner.set_normalize(bool(normalize))

    def setEqualize(self, equalize: bool) -> None:
        self._inner.set_equalize(bool(equalize))

    def setProcessStack(self, processStack: bool) -> None:
        self._inner.set_process_stack(bool(processStack))

    def setUseStackHistogram(self, useStackHistogram: bool) -> None:
        self._inner.set_use_stack_histogram(bool(useStackHistogram))

    def setSaturated(self, saturated: float) -> None:
        self._inner.set_saturated(float(saturated))


class Filters3D(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.filters3d.Filters3D``."""

    MEAN = _ij1_f3d.MEAN
    MEDIAN = _ij1_f3d.MEDIAN
    MIN = _ij1_f3d.MIN
    MAX = _ij1_f3d.MAX
    VAR = _ij1_f3d.VAR
    MAXLOCAL = _ij1_f3d.MAXLOCAL

    def __init__(self) -> None:
        super().__init__(_ij1_f3d.Filters3D())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def filter(
        stack: Any,
        which: int,
        vx: float,
        vy: float,
        vz: float,
        threads: int | None = None,
    ) -> Any:
        return wrap_stack(
            _ij1_f3d.filter(unwrap(stack), int(which), float(vx), float(vy), float(vz), threads=threads)
        )

    @staticmethod
    def filterHyperstack(imp: Any, which: int, vx: float, vy: float, vz: float) -> None:
        _ij1_f3d.filter_hyperstack(unwrap(imp), int(which), float(vx), float(vy), float(vz))

    @staticmethod
    def filterRGB(
        stack: Any,
        which: int,
        vx: float,
        vy: float,
        vz: float,
        threads: int | None = None,
    ) -> Any:
        return wrap_stack(
            _ij1_f3d.filter_rgb(unwrap(stack), int(which), float(vx), float(vy), float(vz), threads=threads)
        )


class Slicer(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.slicer.Slicer``."""

    def __init__(self) -> None:
        super().__init__(_ij1_slicer.Slicer())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def reslice(self, imp: Any) -> Any:
        return wrap_imp(self._inner.reslice(unwrap(imp)))

    def resliceHyperstack(self, imp: Any) -> Any:
        return wrap_imp(self._inner.reslice_hyperstack(unwrap(imp)))


class _SubstackMakerRun:
    """Allow both ``SubstackMaker.run(imp, rangeOrList)`` and ``SubstackMaker().run(arg)``."""

    def __get__(self, obj: Any, owner: Any = None):
        if obj is None:
            def _static_run(imp: Any, rangeOrList: str) -> Any:
                return wrap_imp(_ij1_sm.SubstackMaker.run_image(unwrap(imp), str(rangeOrList)))

            return _static_run

        def _inst_run(arg_or_imp: Any = "", rangeOrList: str | None = None) -> Any:
            if rangeOrList is not None:
                return wrap_imp(obj._inner.make_substack(unwrap(arg_or_imp), str(rangeOrList)))
            return obj._inner.run(str(arg_or_imp))

        return _inst_run


class SubstackMaker(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.substack_maker.SubstackMaker``."""

    run = _SubstackMakerRun()

    def __init__(self) -> None:
        super().__init__(_ij1_sm.SubstackMaker())

    def makeSubstack(self, imp: Any, userInput: str) -> Any:
        return wrap_imp(self._inner.make_substack(unwrap(imp), str(userInput)))


class StackCombiner(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_combiner.StackCombiner``."""

    def __init__(self) -> None:
        super().__init__(_ij1_scomb.StackCombiner())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def combineHorizontally(self, stack1: Any, stack2: Any) -> Any:
        return wrap_stack(self._inner.combine_horizontally(unwrap(stack1), unwrap(stack2)))

    def combineVertically(self, stack1: Any, stack2: Any) -> Any:
        return wrap_stack(self._inner.combine_vertically(unwrap(stack1), unwrap(stack2)))


class Scaler(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.scaler.Scaler``."""

    def __init__(self) -> None:
        super().__init__(_ij1_scaler.Scaler())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def resize(
        imp: Any,
        width: int,
        height: int,
        depth: int = 1,
        options: str = "",
    ) -> Any:
        return wrap_imp(
            _ij1_scaler.Scaler.resize(unwrap(imp), int(width), int(height), int(depth), str(options))
        )


class LutLoader(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.lut_loader.LutLoader``."""

    def __init__(self) -> None:
        super().__init__(_ij1_ll.LutLoader())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def getLut(name: str) -> Any:
        from ij.process import LUT

        lut = _ij1_ll.get_lut(name)
        return None if lut is None else LUT(lut)

    @staticmethod
    def openLut(pathOrUrl: str) -> Any:
        from ij.process import LUT

        lut = _ij1_ll.open_lut(str(pathOrUrl))
        return None if lut is None else LUT(lut)


class GaussianBlur3D(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.gaussian_blur_3d.GaussianBlur3D``."""

    def __init__(self) -> None:
        super().__init__(_ij1_gb3d.GaussianBlur3D())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def blur(imp: Any, sigmaX: float, sigmaY: float, sigmaZ: float) -> None:
        _ij1_gb3d.blur(unwrap(imp), float(sigmaX), float(sigmaY), float(sigmaZ))

    @staticmethod
    def blurZ(stack: Any, sigmaZ: float) -> None:
        _ij1_gb3d.blur_z(unwrap(stack), float(sigmaZ))


class Binner(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.binner.Binner``."""

    AVERAGE = _ij1_binner.AVERAGE
    MEDIAN = _ij1_binner.MEDIAN
    MIN = _ij1_binner.MIN
    MAX = _ij1_binner.MAX
    SUM = _ij1_binner.SUM
    METHODS = _ij1_binner.METHODS

    def __init__(self) -> None:
        super().__init__(_ij1_binner.Binner())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def shrink(
        self,
        imp: Any,
        xshrink: int,
        yshrink: int,
        zshrink: int,
        method: int = AVERAGE,
    ) -> Any:
        return wrap_imp(
            self._inner.shrink(unwrap(imp), int(xshrink), int(yshrink), int(zshrink), int(method))
        )

    def shrinkProcessor(
        self, ip: Any, xshrink: int, yshrink: int, method: int = AVERAGE
    ) -> Any:
        from ij.process import wrap_processor

        return wrap_processor(
            self._inner.shrink_processor(unwrap(ip), int(xshrink), int(yshrink), int(method))
        )


class CanvasResizer(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.canvas_resizer.CanvasResizer``."""

    def __init__(self) -> None:
        super().__init__(_ij1_cr.CanvasResizer())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def expandImage(
        self, ipOld: Any, wNew: int, hNew: int, xOff: int, yOff: int
    ) -> Any:
        from ij.process import wrap_processor

        return wrap_processor(
            self._inner.expand_image(unwrap(ipOld), int(wNew), int(hNew), int(xOff), int(yOff))
        )

    def expandStack(
        self, stackOld: Any, wNew: int, hNew: int, xOff: int, yOff: int
    ) -> Any:
        return wrap_stack(
            self._inner.expand_stack(unwrap(stackOld), int(wNew), int(hNew), int(xOff), int(yOff))
        )


class Resizer(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.resizer.Resizer``."""

    def __init__(self) -> None:
        super().__init__(_ij1_resizer.Resizer())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def setAverageWhenDownsizing(self, value: bool) -> None:
        self._inner.set_average_when_downsizing(bool(value))

    def zScale(self, imp: Any, newDepth: int, method: int) -> Any:
        return wrap_imp(self._inner.z_scale(unwrap(imp), int(newDepth), int(method)))


class RGBStackConverter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.rgb_stack_converter.RGBStackConverter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_rgbsc.RGBStackConverter())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def convertToRGB(imp: Any) -> None:
        _ij1_rgbsc.convert_to_rgb(unwrap(imp))


class StackEditor(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_editor.StackEditor``."""

    def __init__(self) -> None:
        super().__init__(_ij1_se.StackEditor())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def addSlice(self) -> None:
        self._inner.add_slice()

    def deleteSlice(self) -> None:
        self._inner.delete_slice()

    def convertImagesToStack(self) -> None:
        self._inner.convert_images_to_stack()

    def convertStackToImages(self, imp: Any) -> None:
        self._inner.convert_stack_to_images(unwrap(imp))


class StackReverser(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_reverser.StackReverser``."""

    def __init__(self) -> None:
        super().__init__(_ij1_srev.StackReverser())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def flipStack(self, imp: Any) -> None:
        self._inner.flip_stack(unwrap(imp))


class StackReducer(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_reducer.StackReducer``."""

    def __init__(self) -> None:
        super().__init__(_ij1_sred.StackReducer())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def reduceStack(self, imp: Any, factor: int) -> None:
        self._inner.reduce_stack(unwrap(imp), int(factor))

    def reduceHyperstack(self, imp: Any, factor: int, reduceSlices: bool = True) -> None:
        self._inner.reduce_hyperstack(unwrap(imp), int(factor), bool(reduceSlices))


class StackInserter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_inserter.StackInserter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_si.StackInserter())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def insert(self, imp1: Any, imp2: Any, x: int, y: int) -> None:
        self._inner.insert(unwrap(imp1), unwrap(imp2), int(x), int(y))


class ImagesToStack(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.images_to_stack.ImagesToStack``."""

    def __init__(self) -> None:
        super().__init__(_ij1_i2s.ImagesToStack())

    @staticmethod
    def run(images: Any = "") -> Any:
        if isinstance(images, str):
            _ij1_i2s.ImagesToStack().run(images)
            return None
        return wrap_imp(_ij1_i2s.run([unwrap(i) for i in images]))


class SubHyperstackMaker(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.sub_hyperstack_maker.SubHyperstackMaker``."""

    def __init__(self) -> None:
        super().__init__(_ij1_shm.SubHyperstackMaker())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def makeSubhyperstack(imp: Any, cSpec: str, zSpec: str, tSpec: str) -> Any:
        return wrap_imp(_ij1_shm.make_subhyperstack(unwrap(imp), str(cSpec), str(zSpec), str(tSpec)))


class GroupedZProjector(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.grouped_z_projector.GroupedZProjector``."""

    def __init__(self) -> None:
        super().__init__(_ij1_gzp.GroupedZProjector())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def groupZProject(self, imp: Any, method: int, groupSize: int) -> Any:
        return wrap_imp(self._inner.group_z_project(unwrap(imp), int(method), int(groupSize)))


class Straightener(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.straightener.Straightener``."""

    def __init__(self) -> None:
        super().__init__(_ij1_str.Straightener())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def straighten(self, imp: Any, roi: Any, width: int) -> Any:
        from ij.process import wrap_processor

        return wrap_processor(self._inner.straighten(unwrap(imp), unwrap(roi), int(width)))

    def straightenStack(self, imp: Any, roi: Any, width: int) -> Any:
        return wrap_imp(self._inner.straighten_stack(unwrap(imp), unwrap(roi), int(width)))

    def straightenLine(self, imp: Any, width: int) -> Any:
        from ij.process import wrap_processor

        return wrap_processor(self._inner.straighten_line(unwrap(imp), int(width)))


class RoiEnlarger(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.roi_enlarger.RoiEnlarger``."""

    def __init__(self) -> None:
        super().__init__(_ij1_re.RoiEnlarger())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def enlarge(roi: Any, pixels: float) -> Any:
        return wrap_roi(_ij1_re.enlarge(unwrap(roi), float(pixels)))


class RoiRotator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.roi_rotator.RoiRotator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_rr.RoiRotator())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def rotate(
        roi: Any, angle: float, xcenter: float | None = None, ycenter: float | None = None
    ) -> Any:
        return wrap_roi(_ij1_rr.rotate(unwrap(roi), float(angle), xcenter=xcenter, ycenter=ycenter))


class RoiScaler(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.roi_scaler.RoiScaler``."""

    def __init__(self) -> None:
        super().__init__(_ij1_rs.RoiScaler())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def scale(roi: Any, xscale: float, yscale: float, centered: bool = True) -> Any:
        return wrap_roi(_ij1_rs.scale(unwrap(roi), float(xscale), float(yscale), bool(centered)))


class ZAxisProfiler(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.z_axis_profiler.ZAxisProfiler``."""

    def __init__(self) -> None:
        super().__init__(_ij1_zap.ZAxisProfiler())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def getPlot(imp: Any, options: str = "") -> Any:
        from ij.gui import Plot

        zap = _ij1_zap.ZAxisProfiler()
        inner = unwrap(imp)
        from pyfiji.ij1 import window_manager as _ij1_wm

        prev = _ij1_wm.WindowManager.current_image
        _ij1_wm.WindowManager.set_current_image(inner)
        try:
            zap.run(str(options))
            p = zap.get_plot()
        finally:
            if prev is not None and prev is not inner:
                _ij1_wm.WindowManager.set_current_image(prev)
        return None if p is None else Plot._from_inner(p)


class Colors(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.colors.Colors``."""

    COLORS = _ij1_colors.COLORS

    def __init__(self) -> None:
        super().__init__(_ij1_colors.Colors())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def decode(hexColor: str, defaultColor: Any = None):
        if defaultColor is None:
            return _ij1_colors.decode(str(hexColor))
        return _ij1_colors.decode(str(hexColor), coerce_color(defaultColor))

    @staticmethod
    def colorToString(color: Any) -> str:
        return str(_ij1_colors.color_to_string(coerce_color(color)))

    @staticmethod
    def getColor(name: str, defaultColor: Any = (0, 0, 0)):
        return _ij1_colors.get_color(str(name), coerce_color(defaultColor))

    @staticmethod
    def getColorName(color: Any, defaultName: str = "black") -> str:
        return str(_ij1_colors.get_color_name(coerce_color(color), str(defaultName)))

    @staticmethod
    def wavelengthToColor(wl: float):
        return _ij1_colors.wavelength_to_color(float(wl))


class FFT(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.fft.FFT``."""

    def __init__(self) -> None:
        super().__init__(_ij1_fft.FFT())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    @staticmethod
    def swapQuadrants(ip: Any) -> None:
        res = _ij1_fft.swap_quadrants(unwrap(ip))
        if res is not None and hasattr(ip, "_apply"):
            ip._apply(res)


class FFTMath(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.fft_math.FFTMath``."""

    def __init__(self) -> None:
        super().__init__(_ij1_fftm.FFTMath())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def doMath(self, imp1: Any, imp2: Any) -> None:
        self._inner.do_math(unwrap(imp1), unwrap(imp2))


class Converter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.converter.Converter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_conv.Converter())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def convert(self, item: str) -> None:
        self._inner.convert(str(item))


class Macro_Runner(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.macro_runner.Macro_Runner``."""

    def __init__(self) -> None:
        super().__init__(_ij1_mr.Macro_Runner())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))

    def runMacro(self, macro: str, arg: str = "") -> str | None:
        return self._inner.run_macro(str(macro), str(arg))

    def runMacroFile(self, name: str, arg: str = "") -> str | None:
        return self._inner.run_macro_file(str(name), str(arg))

    @staticmethod
    def runPython(script: str, arg: str | None = None) -> str | None:
        return _ij1_mr.Macro_Runner.run_python(str(script), arg)


class OverlayCommands(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.overlay_commands.OverlayCommands``."""

    def __init__(self) -> None:
        super().__init__(_ij1_oc.OverlayCommands())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class Selection(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.selection.Selection``."""

    def __init__(self) -> None:
        super().__init__(_ij1_sel.Selection())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class ScaleBar(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.scale_bar.ScaleBar``."""

    def __init__(self) -> None:
        super().__init__(_ij1_sb.ScaleBar())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class CalibrationBar(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.calibration_bar.CalibrationBar``."""

    def __init__(self) -> None:
        super().__init__(_ij1_calbar.CalibrationBar())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class ChannelArranger(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.channel_arranger.ChannelArranger``."""

    def __init__(self) -> None:
        super().__init__(_ij1_ca.ChannelArranger())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class Distribution(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.distribution.Distribution``."""

    def __init__(self) -> None:
        super().__init__(_ij1_dist.Distribution())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


class BatchProcessor(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.batch_processor.BatchProcessor``."""

    def __init__(self) -> None:
        super().__init__(_ij1_bp.BatchProcessor())

    def run(self, arg: str = "") -> None:
        self._inner.run(str(arg))


__all__ = [
    "FFT",
    "BatchProcessor",
    "Binner",
    "CalibrationBar",
    "CanvasResizer",
    "ChannelArranger",
    "ChannelSplitter",
    "Colors",
    "Concatenator",
    "ContrastEnhancer",
    "Converter",
    "Distribution",
    "Duplicator",
    "FFTMath",
    "Filters3D",
    "FolderOpener",
    "GaussianBlur3D",
    "GroupedZProjector",
    "HyperStackConverter",
    "ImageCalculator",
    "ImagesToStack",
    "LutLoader",
    "Macro_Runner",
    "MontageMaker",
    "OverlayCommands",
    "PlugIn",
    "RGBStackConverter",
    "RGBStackMerge",
    "Resizer",
    "RoiEnlarger",
    "RoiRotator",
    "RoiScaler",
    "ScaleBar",
    "Scaler",
    "Selection",
    "Slicer",
    "StackCombiner",
    "StackEditor",
    "StackInserter",
    "StackReducer",
    "StackReverser",
    "Straightener",
    "SubHyperstackMaker",
    "SubstackMaker",
    "Thresholder",
    "ZAxisProfiler",
    "ZProjector",
    "filter",
    "frame",
]
