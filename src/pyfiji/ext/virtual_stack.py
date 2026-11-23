"""NOT A TRANSCRIPTION — lazy slice-on-demand TIFF and OME-TIFF VirtualStack backed by tifffile.

Provides `TiffVirtualStack(VirtualStack)` and `open_virtual_tiff(path, *, cache_size=4)`
in Layer B (`pyfiji.ext`), enabling multi-GB TIFF and OME-TIFF stacks (8-bit, 16-bit,
32-bit float, and 24-bit RGB, uncompressed or compressed with Deflate, PackBits, or LZW)
to be opened and scrubbed in O(1) memory with a bounded LRU slice cache and deterministic
file-handle cleanup on Windows.
"""
from __future__ import annotations

import collections
import os
import pathlib
import threading
from typing import Any

import numpy as np
import tifffile

from pyfiji.ext import readers
from pyfiji.ij1 import composite_image, opener, roi_decoder
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.ij import add_separator
from pyfiji.ij1.image_plus import (
    BIT_DEPTH,
    COLOR_RGB,
    DTYPE,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
)
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.lut import Lut, grayscale, inverting
from pyfiji.ij1.virtual_stack import TYPE_FOR_BIT_DEPTH, VirtualStack

__all__ = [
    "TiffVirtualStack",
    "VirtualImagePlus",
    "open_virtual_tiff",
]


class _TiffHandleState:
    """Shared file handle and bounded LRU cache state across `reshaped()` shallow copies."""

    def __init__(
        self,
        path: pathlib.Path,
        tif: tifffile.TiffFile | None,
        cache_size: int,
    ) -> None:
        self.path = path
        self.tif = tif
        self.cache_size = max(0, int(cache_size))
        self.cache: collections.OrderedDict[int, np.ndarray] = collections.OrderedDict()
        self.cache_hits = 0
        self.cache_misses = 0
        self.closed = False
        self.lock = threading.RLock()

    def ensure_open(self) -> tifffile.TiffFile:
        with self.lock:
            if self.closed:
                raise ValueError(f"TiffVirtualStack for {self.path.name!r} is closed")
            if self.tif is None:
                self.tif = tifffile.TiffFile(str(self.path))
            return self.tif

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.cache.clear()
            if self.tif is not None:
                try:
                    self.tif.close()
                finally:
                    self.tif = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def _infer_page_geometry_and_type(page: Any) -> tuple[int, int, int, np.ndarray | None]:
    """Determine `(width, height, image_type, palette)` from a `TiffPage` without decoding pixels."""
    width = int(page.imagewidth)
    height = int(page.imagelength)
    bits = int(page.bitspersample) if page.bitspersample else 8
    spp = int(page.samplesperpixel) if page.samplesperpixel else 1
    fmt = int(page.sampleformat) if page.sampleformat else 1

    palette: np.ndarray | None = None
    if page.colormap is not None:
        cm = np.asarray(page.colormap)
        palette = (cm.T >> 8).astype(np.uint8)[:256]

    if spp in (3, 4) and bits == 8:
        return width, height, COLOR_RGB, None
    if bits == 8 and fmt == 1:
        return width, height, GRAY8, palette
    if bits == 1:
        return width, height, GRAY8, palette
    if bits == 16 and fmt == 1 and spp == 1:
        return width, height, GRAY16, None
    if bits == 32 and fmt == 3 and spp == 1:
        return width, height, GRAY32, None
    # Signed 16-bit, 32-bit int, 64-bit float, etc. -> coerced lazily to float32 (GRAY32).
    return width, height, GRAY32, None


def _coerce_page_to_plane_array(raw: np.ndarray, image_type: int, height: int, width: int) -> np.ndarray:
    """Coerce a decoded page array into the 2-D `(H, W)` array expected for `image_type`."""
    arr = np.asarray(raw)
    if image_type == COLOR_RGB:
        if arr.ndim == 3 and arr.shape[-1] in (3, 4):
            rgb = arr[..., :3]
        elif arr.ndim == 3 and arr.shape[0] in (3, 4) and arr.shape[1:] == (height, width):
            rgb = np.moveaxis(arr[:3], 0, -1)
        elif arr.ndim == 2 and arr.dtype == np.uint32:
            return np.ascontiguousarray(arr)
        else:
            rgb = np.repeat(arr.reshape(height, width, 1), 3, axis=-1)
        if rgb.dtype != np.uint8:
            rgb = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
        return pack_rgb(rgb)

    if arr.ndim > 2:
        arr = np.squeeze(arr)
        if arr.ndim > 2:
            arr = arr[0]
    if arr.shape != (height, width) and arr.size == height * width:
        arr = arr.reshape(height, width)

    if image_type == GRAY8:
        if arr.dtype == np.bool_:
            return np.where(arr, np.uint8(255), np.uint8(0))
        return np.ascontiguousarray(arr, dtype=np.uint8)
    if image_type == GRAY16:
        return np.ascontiguousarray(arr, dtype=np.uint16)
    return np.ascontiguousarray(arr, dtype=np.float32)


class TiffVirtualStack(VirtualStack):
    """Lazy slice-on-demand `VirtualStack` backed by `tifffile.TiffFile` with a bounded LRU cache."""

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        cache_size: int = 4,
        tif: tifffile.TiffFile | None = None,
        width: int = 0,
        height: int = 0,
        n_images: int = 0,
        image_type: int | None = None,
        palette: np.ndarray | None = None,
        slice_labels: list[str | None] | None = None,
    ) -> None:
        resolved = pathlib.Path(path).resolve()
        if not resolved.exists() or resolved.is_dir():
            raise FileNotFoundError(f"TIFF file not found: {path}")

        own_tif = tif
        if own_tif is None:
            own_tif = tifffile.TiffFile(str(resolved))

        try:
            pages = own_tif.pages
            total_pages = len(pages)
            if total_pages == 0:
                raise ValueError(f"{resolved.name}: TIFF contains no pages")
            first_page = pages[0]
            p_width, p_height, p_type, p_palette = _infer_page_geometry_and_type(first_page)
        except Exception:
            if tif is None:
                own_tif.close()
            raise

        final_w = int(width or p_width)
        final_h = int(height or p_height)
        final_n = int(n_images or total_pages)
        final_type = p_type if image_type is None else int(image_type)

        super().__init__(final_w, final_h)
        self.path = str(resolved.parent)
        self._file_name = resolved.name
        self.n_slices = final_n
        self.n_images = final_n
        self.image_type = final_type
        self._derived_type = final_type
        self._palette = p_palette if palette is None else palette
        self._page_indices: list[int] = list(range(final_n))
        self._slice_labels: list[str | None] = (
            list(slice_labels)
            if slice_labels is not None and len(slice_labels) == final_n
            else [None] * final_n
        )
        self._state = _TiffHandleState(resolved, own_tif, cache_size=cache_size)

    @property
    def cache_size(self) -> int:
        return self._state.cache_size

    @cache_size.setter
    def cache_size(self, value: int) -> None:
        with self._state.lock:
            self._state.cache_size = max(0, int(value))
            while len(self._state.cache) > self._state.cache_size:
                self._state.cache.popitem(last=False)

    @property
    def _cache(self) -> collections.OrderedDict[int, np.ndarray]:
        return self._state.cache

    @property
    def cache_hits(self) -> int:
        return self._state.cache_hits

    @property
    def cache_misses(self) -> int:
        return self._state.cache_misses

    @property
    def closed(self) -> bool:
        return self._state.closed

    def cached_slices(self) -> tuple[int, ...]:
        """Return currently cached physical page indices (1-based) in LRU-to-MRU order."""
        with self._state.lock:
            return tuple(self._state.cache.keys())

    def clear_cache(self) -> None:
        """Evict all cached slices from memory."""
        with self._state.lock:
            self._state.cache.clear()

    def close(self) -> None:
        """Close the underlying `tifffile.TiffFile` handle and clear cached planes."""
        self._state.close()

    def __enter__(self) -> "TiffVirtualStack":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    # -- VirtualStack / ImageStack interface --------------------------------

    def get_width(self) -> int:
        return self.width

    def get_height(self) -> int:
        return self.height

    def size(self) -> int:
        return self.get_size()

    def get_size(self) -> int:
        return len(self._page_indices)

    def get_directory(self) -> str:
        return add_separator(self.path)

    def get_file_name(self, n: int) -> str | None:
        if 1 <= n <= self.get_size():
            return self._file_name
        return None

    def get_slice_label(self, n: int) -> str | None:
        if n < 1 or n > self.get_size():
            raise ValueError(f"Argument out of range: {n}")
        if self._slice_labels and len(self._slice_labels) == self.get_size():
            return self._slice_labels[n - 1]
        return None

    def set_slice_label(self, label: str | None, n: int) -> None:
        if 1 <= n <= self.get_size():
            if len(self._slice_labels) != self.get_size():
                self._slice_labels = [None] * self.get_size()
            self._slice_labels[n - 1] = label

    def delete_slice(self, n: int) -> None:
        size = self.get_size()
        if n < 1 or n > size:
            raise ValueError(f"Argument out of range: {n}")
        removed_page = self._page_indices.pop(n - 1) + 1
        if len(self._slice_labels) == size:
            self._slice_labels.pop(n - 1)
        self.n_slices = len(self._page_indices)
        self.n_images = self.n_slices
        with self._state.lock:
            self._state.cache.pop(removed_page, None)

    def _read_physical_page(self, page_index_0: int) -> np.ndarray:
        """Decode a single physical 0-based page from the TIFF file (with LRU caching)."""
        cache_key = page_index_0 + 1
        with self._state.lock:
            if self._state.cache_size > 0 and cache_key in self._state.cache:
                self._state.cache.move_to_end(cache_key)
                self._state.cache_hits += 1
                return self._state.cache[cache_key]

            self._state.cache_misses += 1
            tf = self._state.ensure_open()
            page = tf.pages[page_index_0]
            comp = int(page.compression)
            opener.refuse_compression(comp, page_index_0 + 1)
            try:
                raw = page.asarray()
            except ValueError:
                if comp != opener.TIFF_LZW:
                    raise
                try:
                    raw = opener._decode_lzw_page(str(self._state.path), page_index_0)
                except Exception as exc:
                    raise opener.CompressionNotAvailable(
                        f"page {page_index_0 + 1} is LZW-compressed (TIFF compression {comp}) and "
                        "could not be decoded without `imagecodecs`: run "
                        '`pip install "pyfiji[codecs]"` to install LZW codec support. '
                        f"ADR 0012 ({exc})"
                    ) from exc

            target_type = self.image_type_tag
            plane_arr = _coerce_page_to_plane_array(raw, target_type, self.height, self.width)

            if self._state.cache_size > 0:
                self._state.cache[cache_key] = plane_arr
                self._state.cache.move_to_end(cache_key)
                while len(self._state.cache) > self._state.cache_size:
                    self._state.cache.popitem(last=False)
            return plane_arr

    def get_processor(self, n: int) -> Plane:
        """Return 1-based slice `n` as a `Plane`, decoding at most one TIFF page on demand."""
        n_translated = self.translate(int(n))
        size = self.get_size()
        if n_translated < 1 or n_translated > size:
            raise ValueError(f"Argument out of range: {n_translated}")
        page_index_0 = self._page_indices[n_translated - 1]
        pixels = self._read_physical_page(page_index_0)
        target_type = self.image_type_tag
        palette = None if target_type == COLOR_RGB else self._palette
        return Plane(pixels, target_type, palette=palette, c_table=self.c_table)

    def get_pixels(self, n: int) -> np.ndarray:
        """Return the 2-D NumPy array for 1-based slice `n`."""
        return self.get_processor(n).pixels


class VirtualImagePlus(ImagePlus):
    """`ImagePlus` subclass wrapping a `TiffVirtualStack` with `is_virtual()` and handle cleanup."""

    def is_virtual(self) -> bool:
        return bool(self.planes.is_virtual())

    def close(self) -> None:
        try:
            super().close()
        finally:
            close_fn = getattr(self.planes, "close", None)
            if callable(close_fn):
                close_fn()

    def __enter__(self) -> "VirtualImagePlus":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


def _attach_virtual_methods(imp: ImagePlus, stack: TiffVirtualStack) -> ImagePlus:
    """Ensure `imp.is_virtual()` and `imp.close()` clean up the virtual stack even if wrapped."""
    if not isinstance(imp, VirtualImagePlus):
        orig_close = imp.close

        def _close_with_stack() -> None:
            try:
                orig_close()
            finally:
                stack.close()

        imp.close = _close_with_stack  # type: ignore[method-assign]
        imp.is_virtual = lambda: bool(imp.planes.is_virtual())  # type: ignore[attr-defined]
    return imp


def open_virtual_tiff(
    path: str | os.PathLike[str],
    *,
    cache_size: int = 4,
) -> ImagePlus:
    """Open a single- or multi-page TIFF or OME-TIFF lazily as a `TiffVirtualStack`-backed `ImagePlus`.

    Inspects only the TIFF IFD metadata and slice 1 via `tifffile.TiffFile` without reading
    the rest of the pixel cube into memory. Populates `(C, Z, T)` dimensions, physical
    calibration (from ImageJ header tags and/or OME-XML), display range from slice 1, slice
    labels, ROIs/overlays, and attaches a `TiffVirtualStack` with a bounded LRU slice cache.
    """
    resolved = pathlib.Path(path).resolve()
    if not resolved.exists() or resolved.is_dir():
        raise FileNotFoundError(f"TIFF file not found: {path}")

    tf = tifffile.TiffFile(str(resolved))
    try:
        pages = tf.pages
        n_pages = len(pages)
        if n_pages == 0:
            raise ValueError(f"{resolved.name}: TIFF contains no pages")

        first_page = pages[0]
        header = opener.read_header(tf, first_page)
        width, height, image_type, palette = _infer_page_geometry_and_type(first_page)

        stack = TiffVirtualStack(
            resolved,
            cache_size=cache_size,
            tif=tf,
            width=width,
            height=height,
            n_images=n_pages,
            image_type=image_type,
            palette=header.colormap if header.colormap is not None else palette,
            slice_labels=list(header.slice_labels) if header.slice_labels else None,
        )
    except Exception:
        tf.close()
        raise

    stack.set_bit_depth(BIT_DEPTH[image_type])

    if image_type == COLOR_RGB:
        luts = [grayscale()]
    elif header.colormap is not None:
        luts = [Lut(header.colormap)]
    elif header.white_is_zero and image_type != GRAY32:
        luts = [inverting()]
    else:
        luts = [grayscale()]

    imp: ImagePlus = VirtualImagePlus(
        resolved.name,
        stack,
        image_type=image_type,
        luts=luts,
    )

    # Set display range from slice 1 (reads only slice 1, which also warms the LRU cache).
    if image_type in (GRAY16, GRAY32):
        opener.set_open_display_range(imp)

    # Apply ImageJ header calibration, dimensions, and saved min/max if present.
    opener.set_calibration(imp, header)

    # Apply slice labels, Info, ROI, and overlays from header metadata.
    opener.apply_slice_labels(imp, header, n_pages)
    if header.slice_labels and len(header.slice_labels) == n_pages:
        stack._slice_labels = list(header.slice_labels)
    if header.info is not None:
        imp.info = header.info
    if header.roi is not None:
        imp.roi = roi_decoder.decode(header.roi)
    if header.overlay:
        imp.overlay = [roi_decoder.decode(b) for b in header.overlay]

    # Attach FileInfo so ImagePlus metadata & OME postprocessor guards work identically to Opener.
    fi = FileInfo(
        directory=add_separator(str(resolved.parent)),
        file_name=resolved.name,
        file_format=opener.FORMAT_TIFF,
        file_type=header.file_type,
        description=header.description,
        channel_luts=header.channel_luts,
        display_ranges=header.display_ranges,
        samples_per_pixel=header.samples_per_pixel,
        width=width,
        height=height,
        n_images=n_pages,
        pixel_width=header.pixel_width,
        pixel_height=header.pixel_height,
        pixel_depth=header.pixel_depth,
        unit=header.unit,
        white_is_zero=header.white_is_zero,
        lut_size=0 if header.colormap is None else len(header.colormap),
        palette=header.colormap,
        slice_labels=header.slice_labels or None,
        info=header.info,
        roi=header.roi,
        overlay=header.overlay or None,
    )
    imp.file_info = fi

    # Enrich with OME-XML calibration, hyperstack dimensions, and channel names when present.
    ome_xml = header.ome_xml
    if not ome_xml and isinstance(header.description, str) and not header.created_by_imagej and "<" in header.description:
        ome_xml = header.description
    if ome_xml:
        readers.enrich_ome_tiff(imp, resolved, ome_xml)
    if imp.slice_labels and len(imp.slice_labels) == stack.get_size():
        stack._slice_labels = list(imp.slice_labels)

    # Wrap multi-channel ImageJ hyperstacks into CompositeImage when appropriate.
    imp = opener.make_composite(imp, fi, rgb48=False)
    return _attach_virtual_methods(imp, stack)
