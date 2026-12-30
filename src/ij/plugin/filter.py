"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.plugin.filter``.

Exposes ``PlugInFilter``, ``ParticleAnalyzer``, ``Analyzer``, ``GaussianBlur``,
``RankFilters``, ``EDM``, ``MaximumFinder``, ``BackgroundSubtracter``, ``Convolver``,
``ThresholdToSelection``, ``Filler``, ``Rotator``, ``Translator``, ``Filters``, and
``Binary`` with the argument order and names Jython scripts written against
ImageJ 1.x use, delegating every call straight to the matching ``pyfiji.ij1``
module. No ImageJ logic is copied here: the constants are re-exported bindings
and the methods are one-line delegations.
"""
from __future__ import annotations

from typing import Any

from ij._wrap import _Wrapper, unwrap, wrap_imp, wrap_results_table, wrap_roi
from ij.measure import Measurements
from pyfiji.ij1 import (
    analyzer as _ij1_analyzer,
    background_subtracter as _ij1_bs,
    binary as _ij1_binary,
    convolver as _ij1_convolver,
    edm as _ij1_edm,
    fft_filter as _ij1_fftf,
    filler as _ij1_filler,
    filters as _ij1_filters,
    gaussian_blur as _ij1_gb,
    image_plus as _ij1_ip,
    image_processor as _ij1_iproc,
    maximum_finder as _ij1_mf,
    particle_analyzer as _ij1_pa,
    plugin_filter as _ij1_pf,
    rank_filters as _ij1_rank,
    rotator as _ij1_rotator,
    stack_labeler as _ij1_sl,
    threshold_to_selection as _ij1_tts,
    translator as _ij1_translator,
    unsharp_mask as _ij1_um,
)

_NO_THRESHOLD = _ij1_mf.NO_THRESHOLD


def wrap_plane(plane: Any) -> Any:
    """Return ``plane`` wrapped as an ``ij.process`` facade when one exists, else as is."""
    if plane is None:
        return None
    try:
        from ij import process as _proc
    except ImportError:
        return plane
    wrapper = getattr(_proc, "wrap_processor", None)
    if wrapper is None or wrapper is wrap_plane:
        return plane
    return wrapper(plane)


def _write_back(ip: Any, result: Any) -> Any:
    """Copy a Layer A filter result back into ``ip`` in place when ``ip`` is a facade."""
    if result is not None and hasattr(ip, "_apply"):
        ip._apply(result)
        return ip
    return wrap_plane(result)


def _pixels(ip: Any) -> Any:
    """Return the pixel array behind ``ip``; ``pyfiji``'s EDM/maxima doors take arrays."""
    plane = unwrap(ip)
    return getattr(plane, "pixels", plane)


class PlugInFilter:
    """The ``ij.plugin.filter.PlugInFilter`` interface: its flags, and two stubs.

    Scripts subclass this to write a filter and read the flags off it to return
    one from ``setup``; the bindings are ``pyfiji.ij1.plugin_filter``'s.
    """

    DOES_8G = _ij1_pf.DOES_8G
    DOES_8C = _ij1_pf.DOES_8C
    DOES_16 = _ij1_pf.DOES_16
    DOES_32 = _ij1_pf.DOES_32
    DOES_RGB = _ij1_pf.DOES_RGB
    DOES_ALL = _ij1_pf.DOES_ALL
    DOES_STACKS = _ij1_pf.DOES_STACKS
    SUPPORTS_MASKING = _ij1_pf.SUPPORTS_MASKING
    NO_CHANGES = _ij1_pf.NO_CHANGES
    NO_UNDO = _ij1_pf.NO_UNDO
    NO_IMAGE_REQUIRED = _ij1_pf.NO_IMAGE_REQUIRED
    ROI_REQUIRED = _ij1_pf.ROI_REQUIRED
    STACK_REQUIRED = _ij1_pf.STACK_REQUIRED
    DONE = _ij1_pf.DONE
    CONVERT_TO_FLOAT = _ij1_pf.CONVERT_TO_FLOAT
    SNAPSHOT = _ij1_pf.SNAPSHOT
    PARALLELIZE_STACKS = _ij1_pf.PARALLELIZE_STACKS
    FINAL_PROCESSING = _ij1_pf.FINAL_PROCESSING
    KEEP_THRESHOLD = _ij1_pf.KEEP_THRESHOLD
    PARALLELIZE_IMAGES = _ij1_pf.PARALLELIZE_IMAGES
    NO_UNDO_RESET = _ij1_pf.NO_UNDO_RESET
    KEEP_PREVIEW = _ij1_pf.KEEP_PREVIEW

    def setup(self, arg: str, imp: Any) -> int:
        """Return the flags this filter wants; the interface default is ``DONE``."""
        return self.DONE

    def run(self, ip: Any) -> None:
        """Process one image; subclasses override."""
        raise NotImplementedError("PlugInFilter.run must be overridden")


class ParticleAnalyzer(_Wrapper, Measurements):
    """camelCase facade over ``pyfiji.ij1.particle_analyzer.ParticleAnalyzer``."""

    SHOW_RESULTS = _ij1_pa.SHOW_RESULTS
    SHOW_SUMMARY = _ij1_pa.SHOW_SUMMARY
    SHOW_OUTLINES = _ij1_pa.SHOW_OUTLINES
    EXCLUDE_EDGE_PARTICLES = _ij1_pa.EXCLUDE_EDGE_PARTICLES
    SHOW_ROI_MASKS = _ij1_pa.SHOW_ROI_MASKS
    SHOW_PROGRESS = _ij1_pa.SHOW_PROGRESS
    CLEAR_WORKSHEET = _ij1_pa.CLEAR_WORKSHEET
    RECORD_STARTS = _ij1_pa.RECORD_STARTS
    DISPLAY_SUMMARY = _ij1_pa.DISPLAY_SUMMARY
    SHOW_NONE = _ij1_pa.SHOW_NONE
    INCLUDE_HOLES = _ij1_pa.INCLUDE_HOLES
    ADD_TO_MANAGER = _ij1_pa.ADD_TO_MANAGER
    SHOW_MASKS = _ij1_pa.SHOW_MASKS
    FOUR_CONNECTED = _ij1_pa.FOUR_CONNECTED
    IN_SITU_SHOW = _ij1_pa.IN_SITU_SHOW
    SHOW_OVERLAY_OUTLINES = _ij1_pa.SHOW_OVERLAY_OUTLINES
    SHOW_OVERLAY_MASKS = _ij1_pa.SHOW_OVERLAY_MASKS
    COMPOSITE_ROIS = _ij1_pa.COMPOSITE_ROIS
    OVERLAY = _ij1_pa.OVERLAY

    # The ``showChoice`` display types, which are *not* option bits.
    NOTHING = _ij1_pa.NOTHING
    OUTLINES = _ij1_pa.OUTLINES
    BARE_OUTLINES = _ij1_pa.BARE_OUTLINES
    ELLIPSES = _ij1_pa.ELLIPSES
    MASKS = _ij1_pa.MASKS
    ROI_MASKS = _ij1_pa.ROI_MASKS
    OVERLAY_OUTLINES = _ij1_pa.OVERLAY_OUTLINES
    OVERLAY_MASKS = _ij1_pa.OVERLAY_MASKS

    def __init__(
        self,
        options: int | None = None,
        measurements: int = 0,
        rt: Any = None,
        minSize: float = _ij1_pa.DEFAULT_MIN_SIZE,
        maxSize: float = _ij1_pa.DEFAULT_MAX_SIZE,
        minCirc: float = 0.0,
        maxCirc: float = 1.0,
    ) -> None:
        """``options is None`` is ImageJ's no-argument constructor, not ``options=0``.

        ImageJ's default ``ParticleAnalyzer()`` leaves ``calledByPlugin`` false and
        decodes no ``showChoice``; every other constructor does both. ``pyfiji``
        keeps that distinction on ``options is None``, so this signature does too.
        """
        super().__init__(
            _ij1_pa.ParticleAnalyzer(
                options=options,
                measurements=measurements,
                rt=unwrap(rt),
                min_size=minSize,
                max_size=maxSize,
                min_circularity=minCirc,
                max_circularity=maxCirc,
            )
        )

    def analyze(self, imp: Any, ip: Any = None) -> bool:
        return self._inner.analyze(unwrap(imp), unwrap(ip))

    def getOutputImage(self) -> Any:
        return wrap_imp(self._inner.get_output_image())

    def setHideOutputImage(self, hide: bool) -> None:
        self._inner.set_hide_output_image(hide)

    @staticmethod
    def setRoiManager(rm: Any) -> None:
        _ij1_pa.set_roi_manager(unwrap(rm))

    @staticmethod
    def setResultsTable(rt: Any) -> None:
        _ij1_pa.set_results_table(unwrap(rt))

    @staticmethod
    def setSummaryTable(rt: Any) -> None:
        _ij1_pa.set_summary_table(unwrap(rt))

    @staticmethod
    def getStaticOptions() -> int:
        return _ij1_pa.static_options()

    @staticmethod
    def setStaticOptions(options: int) -> None:
        _ij1_pa.set_static_options(options)


class Analyzer(_Wrapper, Measurements):
    """camelCase facade over ``pyfiji.ij1.analyzer.Analyzer``."""

    def __init__(self, imp: Any = None, measurements: int | None = None, rt: Any = None) -> None:
        super().__init__(
            _ij1_analyzer.Analyzer(
                imp=unwrap(imp),
                measurements=measurements,
                rt=unwrap(rt),
            )
        )

    def measure(self) -> None:
        self._inner.measure()

    def displayResults(self) -> None:
        self._inner.display_results()

    def summarize(self) -> None:
        self._inner.summarize()

    @staticmethod
    def getResultsTable() -> Any:
        return wrap_results_table(_ij1_analyzer.get_results_table())

    @staticmethod
    def setResultsTable(rt: Any) -> None:
        _ij1_analyzer.set_results_table(unwrap(rt))

    @staticmethod
    def getMeasurements() -> int:
        return _ij1_analyzer.get_measurements()

    @staticmethod
    def setMeasurements(measurements: int) -> None:
        _ij1_analyzer.set_measurements(measurements)

    @staticmethod
    def setMeasurement(option: int, state: bool) -> None:
        _ij1_analyzer.set_measurement(option, state)

    @staticmethod
    def getPrecision() -> int:
        return _ij1_analyzer.get_precision()

    @staticmethod
    def setPrecision(decimalPlaces: int) -> None:
        _ij1_analyzer.set_precision(decimalPlaces)

    @staticmethod
    def getCounter() -> int:
        return _ij1_analyzer.get_counter()

    @staticmethod
    def resetCounter() -> bool:
        return _ij1_analyzer.reset_counter()

    @staticmethod
    def setRedirectImage(imp: Any) -> None:
        _ij1_analyzer.set_redirect_image(unwrap(imp))

    @staticmethod
    def setOption(option: str, b: bool) -> None:
        _ij1_analyzer.set_option(option, b)


class GaussianBlur(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.gaussian_blur.GaussianBlur``."""

    def __init__(self) -> None:
        super().__init__(_ij1_gb.GaussianBlur())

    def blurGaussian(
        self,
        ip: Any,
        sigmaX: float,
        sigmaY: float | None = None,
        accuracy: float | None = None,
    ) -> Any:
        """``blurGaussian(ip, sigma)`` and ``blurGaussian(ip, sx, sy, accuracy)`` in one.

        ``sigmaY``/``accuracy`` left out take ImageJ's two-argument defaults
        (``sigmaY = sigmaX``, accuracy by image type), which ``pyfiji`` applies.
        """
        return _write_back(ip, self._inner.blur_gaussian(unwrap(ip), sigmaX, sigmaY, accuracy))

    def blur(self, ip: Any, radius: float) -> Any:
        return _write_back(ip, self._inner.blur(unwrap(ip), radius))

    def blurFloat(self, ip: Any, sigmaX: float, sigmaY: float, accuracy: float) -> Any:
        return _write_back(ip, self._inner.blur_float(unwrap(ip), sigmaX, sigmaY, accuracy))


class RankFilters(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.rank_filters.RankFilters``."""

    MEAN = _ij1_rank.MEAN
    MIN = _ij1_rank.MIN
    MAX = _ij1_rank.MAX
    VARIANCE = _ij1_rank.VARIANCE
    MEDIAN = _ij1_rank.MEDIAN
    OUTLIERS = _ij1_rank.OUTLIERS
    DESPECKLE = _ij1_rank.DESPECKLE
    REMOVE_NAN = _ij1_rank.REMOVE_NAN
    OPEN = _ij1_rank.OPEN
    CLOSE = _ij1_rank.CLOSE
    TOP_HAT = _ij1_rank.TOP_HAT
    BRIGHT_OUTLIERS = _ij1_rank.BRIGHT_OUTLIERS
    DARK_OUTLIERS = _ij1_rank.DARK_OUTLIERS

    def __init__(self) -> None:
        super().__init__(_ij1_rank.RankFilters())

    def rank(
        self,
        ip: Any,
        radius: float,
        filterType: int,
        whichOutliers: int = 0,
        threshold: float = 50.0,
        lightBackground: bool = False,
        dontSubtract: bool = False,
    ) -> Any:
        return _write_back(
            ip,
            _ij1_rank.rank(
                unwrap(ip),
                radius,
                filterType,
                whichOutliers,
                threshold,
                lightBackground,
                dontSubtract,
            ),
        )


class EDM(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.edm.EDM``."""

    def __init__(self) -> None:
        super().__init__(_ij1_edm.EDM())

    def toEDM(self, ip: Any) -> Any:
        return _write_back(ip, self._inner.to_edm(unwrap(ip)))

    def toWatershed(self, ip: Any) -> Any:
        return _write_back(ip, self._inner.to_watershed(unwrap(ip)))

    def makeFloatEDM(
        self, ip: Any, backgroundValue: int = 0, edgesAreBackground: bool = False
    ) -> Any:
        """Return a GRAY32 plane; ``pyfiji`` takes and returns the pixel array alone."""
        edm = self._inner.make_float_edm(_pixels(ip), backgroundValue, edgesAreBackground)
        return wrap_plane(_ij1_iproc.Plane(edm, _ij1_ip.GRAY32))

    #: ImageJ names the static float door ``makeFloatEDM``; keep the brief's alias too.
    def toFloatEDM(
        self, ip: Any, backgroundValue: int = 0, edgesAreBackground: bool = False
    ) -> Any:
        return self.makeFloatEDM(ip, backgroundValue, edgesAreBackground)

    def make16bitEDM(self, ip: Any) -> Any:
        return wrap_plane(self._inner.make_16bit_edm(unwrap(ip)))

    @staticmethod
    def setOutputType(type_: int) -> None:
        _ij1_edm.set_output_type(type_)

    @staticmethod
    def getOutputType() -> int:
        return _ij1_edm.get_output_type()


class MaximumFinder(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.maximum_finder.MaximumFinder``."""

    SINGLE_POINTS = _ij1_mf.SINGLE_POINTS
    IN_TOLERANCE = _ij1_mf.IN_TOLERANCE
    SEGMENTED = _ij1_mf.SEGMENTED
    POINT_SELECTION = _ij1_mf.POINT_SELECTION
    LIST = _ij1_mf.LIST
    COUNT = _ij1_mf.COUNT

    def __init__(self) -> None:
        super().__init__(_ij1_mf.MaximumFinder())

    def findMaxima(
        self,
        ip: Any,
        tolerance: float,
        *args: Any,
        excludeOnEdges: bool = False,
        isEDM: bool = False,
    ) -> Any:
        """``findMaxima(ip, tolerance, threshold, outputType, excludeOnEdges, isEDM)``.

        ImageJ 1.54 added a leading ``strict`` boolean to the seven-argument door
        and kept the six-argument one; both are reached here by testing whether
        the third positional argument is a ``bool``.
        """
        strict = False
        rest = list(args)
        if rest and isinstance(rest[0], bool):
            strict = rest.pop(0)
        threshold = rest.pop(0) if rest else _NO_THRESHOLD
        outputType = rest.pop(0) if rest else self.SINGLE_POINTS
        if rest:
            excludeOnEdges = bool(rest.pop(0))
        if rest:
            isEDM = bool(rest.pop(0))
        if rest:
            raise TypeError("MaximumFinder.findMaxima takes at most 7 arguments")
        out = self._inner.find_maxima(
            _pixels(ip), tolerance, strict, threshold, outputType, excludeOnEdges, isEDM
        )
        if out is None:
            return None
        return wrap_plane(_ij1_iproc.Plane(out, _ij1_ip.GRAY8))

    def getMaxima(self, ip: Any, tolerance: float, excludeOnEdges: bool = False) -> Any:
        return self._inner.get_maxima(_pixels(ip), tolerance, excludeOnEdges)

    @property
    def xyCoordinates(self) -> Any:
        return self._inner.xy_coordinates


class BackgroundSubtracter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.background_subtracter.BackgroundSubtracter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_bs.BackgroundSubtracter())

    def rollingBallBackground(
        self,
        ip: Any,
        radius: float,
        createBackground: bool = False,
        lightBackground: bool = False,
        useParaboloid: bool = False,
        doPresmooth: bool = True,
        correctCorners: bool = True,
    ) -> Any:
        return _write_back(
            ip,
            _ij1_bs.rolling_ball_background(
                unwrap(ip),
                radius,
                createBackground,
                lightBackground,
                useParaboloid,
                doPresmooth,
                correctCorners,
            ),
        )

    def rollingBallBrightnessBackground(
        self,
        ip: Any,
        radius: float,
        createBackground: bool = False,
        lightBackground: bool = False,
        useParaboloid: bool = False,
        doPresmooth: bool = True,
        correctCorners: bool = True,
    ) -> Any:
        return _write_back(
            ip,
            _ij1_bs.rolling_ball_brightness_background(
                unwrap(ip),
                radius,
                createBackground,
                lightBackground,
                useParaboloid,
                doPresmooth,
                correctCorners,
            ),
        )


class Convolver(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.convolver.Convolver``."""

    def __init__(self) -> None:
        super().__init__(_ij1_convolver.Convolver())

    def convolve(self, ip: Any, kernel: Any, kw: int, kh: int) -> Any:
        """Return the convolved processor (and mutate ``ip`` in place when wrapped).

        ImageJ mutates ``ip`` and returns a boolean; ``pyfiji`` returns
        ``(plane, ok)`` instead, and the plane is the half a script needs.
        """
        plane, _ok = self._inner.convolve(unwrap(ip), kernel, kw, kh)
        return _write_back(ip, plane)

    def convolveFloat(self, ip: Any, kernel: Any, kw: int, kh: int) -> Any:
        return _write_back(ip, self._inner.convolve_float(unwrap(ip), kernel, kw, kh))

    def convolveFloat1D(self, ip: Any, kernel: Any, kw: int, kh: int, scale: Any = None) -> Any:
        return _write_back(ip, self._inner.convolve_float_1d(unwrap(ip), kernel, kw, kh, scale))

    def setNormalize(self, normalizeKernel: bool) -> None:
        self._inner.set_normalize(normalizeKernel)

    @staticmethod
    def getScale(kernel: Any) -> float:
        return _ij1_convolver.get_scale(kernel)


class _TtsRun:
    """Support both static ``ThresholdToSelection.run(imp)`` and instance ``run(ip)``."""

    def __get__(self, obj: Any, owner: Any = None):
        if obj is None:
            def _static_run(imp: Any) -> Any:
                return wrap_roi(_ij1_tts.run(unwrap(imp)))

            return _static_run

        def _inst_run(ip_or_imp: Any) -> Any:
            inner = unwrap(ip_or_imp)
            if isinstance(inner, _ij1_ip.ImagePlus):
                return wrap_roi(_ij1_tts.run(inner))
            return obj._inner.run(inner)

        return _inst_run


class ThresholdToSelection(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.threshold_to_selection.ThresholdToSelection``."""

    run = _TtsRun()

    def __init__(self) -> None:
        super().__init__(_ij1_tts.ThresholdToSelection())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def convert(
        self,
        ip: Any,
        minThreshold: float | None = None,
        maxThreshold: float | None = None,
    ) -> Any:
        if minThreshold is None and hasattr(ip, "getMinThreshold"):
            minThreshold = ip.getMinThreshold()
        if maxThreshold is None and hasattr(ip, "getMaxThreshold"):
            maxThreshold = ip.getMaxThreshold()
        if minThreshold is None or maxThreshold is None:
            raise ValueError("ThresholdToSelection.convert requires a thresholded processor")
        return wrap_roi(self._inner.convert(unwrap(ip), minThreshold, maxThreshold))

    def setShowStatus(self, showStatus: bool) -> None:
        self._inner.set_show_status(bool(showStatus))


class Filler(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.filler.Filler``."""

    def __init__(self) -> None:
        super().__init__(_ij1_filler.Filler())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))


class Rotator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.rotator.Rotator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_rotator.Rotator())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))

    @staticmethod
    def getAngle() -> float:
        return float(_ij1_rotator.Rotator.get_angle())


class Translator(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.translator.Translator``."""

    def __init__(self) -> None:
        super().__init__(_ij1_translator.Translator())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))


class Filters(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.filters.Filters``."""

    def __init__(self) -> None:
        super().__init__(_ij1_filters.Filters())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))

    @staticmethod
    def getSD() -> float:
        return float(_ij1_filters.get_sd())

    @staticmethod
    def setSD(value: float) -> None:
        _ij1_filters.set_sd(float(value))


class Binary(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.binary.Binary``."""

    def __init__(self) -> None:
        super().__init__(_ij1_binary.Binary())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))


class FFTFilter(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.fft_filter.FFTFilter``."""

    def __init__(self) -> None:
        super().__init__(_ij1_fftf.FFTFilter())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))

    def filter(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        return _write_back(ip, self._inner.filter(unwrap(ip), roi=roi))


class StackLabeler(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.stack_labeler.StackLabeler``."""

    def __init__(self) -> None:
        super().__init__(_ij1_sl.StackLabeler())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))


class UnsharpMask(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.unsharp_mask.UnsharpMask``."""

    def __init__(self) -> None:
        super().__init__(_ij1_um.UnsharpMask())

    def setup(self, arg: str, imp: Any) -> int:
        return int(self._inner.setup(str(arg), unwrap(imp)))

    def run(self, ip: Any) -> Any:
        roi = getattr(ip, "_roi", None)
        mask = getattr(ip, "_mask", None)
        return _write_back(ip, self._inner.run(unwrap(ip), roi=roi, mask=mask))

    def sharpenFloat(self, fp: Any, sigma: float, weight: float) -> Any:
        roi = getattr(fp, "_roi", None)
        snap = getattr(fp, "_snapshot", None)
        return _write_back(
            fp, self._inner.sharpen_float(unwrap(fp), float(sigma), float(weight), roi=roi, snapshot=snap)
        )


#: ImageJ's ``ImageProcessor.NO_THRESHOLD``, the sentinel ``findMaxima`` defaults to.
NO_THRESHOLD = _NO_THRESHOLD

__all__ = [
    "EDM",
    "Analyzer",
    "BackgroundSubtracter",
    "Binary",
    "Convolver",
    "FFTFilter",
    "Filler",
    "Filters",
    "GaussianBlur",
    "MaximumFinder",
    "Measurements",
    "ParticleAnalyzer",
    "PlugInFilter",
    "RankFilters",
    "Rotator",
    "StackLabeler",
    "ThresholdToSelection",
    "Translator",
    "UnsharpMask",
    "wrap_plane",
]
