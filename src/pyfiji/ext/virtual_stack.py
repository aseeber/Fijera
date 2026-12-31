"""NOT A TRANSCRIPTION — lazy slice-on-demand TIFF, OME-TIFF, and Zarr/OME-Zarr VirtualStacks.

Provides `TiffVirtualStack(VirtualStack)`, `open_virtual_tiff(path, *, cache_size=4)`,
`ZarrVirtualStack(VirtualStack)`, and `open_virtual_zarr(path, *, level=0, cache_size=16)`
in Layer B (`pyfiji.ext`), enabling multi-GB TIFF/OME-TIFF stacks and Zarr v2/v3
(OME-NGFF v0.4/v0.5) stores to be opened and scrubbed in O(1) memory with bounded
LRU caches and deterministic resource cleanup.
"""
from __future__ import annotations

import atexit
import collections
import concurrent.futures
import itertools
import math
import os
import pathlib
import threading
import urllib.parse
from typing import Any

import numpy as np
import tifffile

from pyfiji.ext import readers
from pyfiji.ij1 import opener, roi_decoder
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.ij import add_separator
from pyfiji.ij1.image_plus import (
    BIT_DEPTH,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
)
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.lut import Lut, grayscale, inverting
from pyfiji.ij1.virtual_stack import VirtualStack

_ZARR_IO_POOL_LOCK = threading.Lock()
_ZARR_IO_POOL: concurrent.futures.ThreadPoolExecutor | None = None


def _shutdown_zarr_io_pool() -> None:
    global _ZARR_IO_POOL
    pool = _ZARR_IO_POOL
    _ZARR_IO_POOL = None
    if pool is not None:
        pool.shutdown(wait=False)


def _get_zarr_io_pool() -> concurrent.futures.ThreadPoolExecutor:
    global _ZARR_IO_POOL
    pool = _ZARR_IO_POOL
    if pool is not None:
        return pool
    with _ZARR_IO_POOL_LOCK:
        if _ZARR_IO_POOL is None:
            workers = min(8, os.cpu_count() or 1)
            _ZARR_IO_POOL = concurrent.futures.ThreadPoolExecutor(
                max_workers=workers, thread_name_prefix="fijera-zarr-io"
            )
            atexit.register(_shutdown_zarr_io_pool)
        return _ZARR_IO_POOL

__all__ = [
    "H5VirtualStack",
    "TiffVirtualStack",
    "VirtualImagePlus",
    "ZarrVirtualStack",
    "open_virtual_hdf5",
    "open_virtual_tiff",
    "open_virtual_zarr",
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
    page = getattr(page, "keyframe", page)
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
    if bits == 16 and fmt == 1:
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
        pages: list[Any] | None = None,
        page_indices: list[int] | None = None,
    ) -> None:
        resolved = pathlib.Path(path).resolve()
        if not resolved.exists() or resolved.is_dir():
            raise FileNotFoundError(f"TIFF file not found: {path}")

        own_tif = tif
        if own_tif is None:
            own_tif = tifffile.TiffFile(str(resolved))

        try:
            page_source = list(pages) if pages is not None else own_tif.pages
            total_pages = len(page_source)
            if total_pages == 0:
                raise ValueError(f"{resolved.name}: TIFF contains no pages")
            first_page = page_source[page_indices[0] if page_indices else 0]
            first_page = getattr(first_page, "keyframe", first_page)
            p_width, p_height, p_type, p_palette = _infer_page_geometry_and_type(first_page)
            self._imagej_series = None
            if total_pages == 1 and getattr(own_tif, "is_imagej", False) and len(own_tif.pages) == 1:
                header = opener.read_header(own_tif, own_tif.pages[0])
                self._imagej_series = opener._imagej_stack_series(own_tif, header)
                if self._imagej_series is not None:
                    total_pages = opener._imagej_series_n_planes(self._imagej_series, own_tif.pages[0])
                    page_indices = None
                    n_images = total_pages
        except Exception:
            if tif is None:
                own_tif.close()
            raise

        final_w = int(width or p_width)
        final_h = int(height or p_height)
        # Flatten (physical IFD, sample) into a stable integer so cache keys
        # and slice deletion distinguish samples even after a TZC permutation.
        self._samples_per_page = int(first_page.samplesperpixel) if p_type == GRAY16 else 1
        physical_pages = page_indices if page_indices is not None else range(n_images or total_pages)
        final_n = len(physical_pages) * self._samples_per_page
        final_type = p_type if image_type is None else int(image_type)

        super().__init__(final_w, final_h)
        self.path = str(resolved.parent)
        self._file_name = resolved.name
        self.n_slices = final_n
        self.n_images = final_n
        self.image_type: int | None = final_type
        self._derived_type: int | None = final_type
        self._dims: tuple[int, int, int] | None = None
        self._palette = p_palette if palette is None else palette
        self._pages: list[Any] | None = list(pages) if pages is not None else None
        self._page_indices = [
            page * self._samples_per_page + sample
            for page in physical_pages for sample in range(self._samples_per_page)
        ]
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
        """Return cached physical plane indices (1-based, samples fastest) in LRU-to-MRU order."""
        with self._state.lock:
            return tuple(self._state.cache.keys())

    def clear_cache(self) -> None:
        """Evict all cached slices from memory."""
        with self._state.lock:
            self._state.cache.clear()

    def close(self) -> None:
        """Close the underlying `tifffile.TiffFile` handle and clear cached planes."""
        self._state.close()

    def __enter__(self) -> TiffVirtualStack:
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
            page_idx, sample = divmod(page_index_0, self._samples_per_page)
            if self._imagej_series is not None:
                page = tf.pages[0]
            else:
                page = self._pages[page_idx] if self._pages is not None else tf.pages[page_idx]
            kf = getattr(page, "keyframe", page)
            comp = int(kf.compression)
            phys_idx = getattr(page, "index", page_idx)
            opener.refuse_compression(comp, phys_idx + 1)
            try:
                if self._imagej_series is not None:
                    raw = opener._imagej_plane(tf, page, self._imagej_series, page_idx)
                else:
                    raw = page.asarray()
            except ValueError:
                if comp != opener.TIFF_LZW:
                    raise
                try:
                    raw = opener._decode_lzw_page(str(self._state.path), phys_idx)
                except Exception as exc:
                    raise opener.CompressionNotAvailable(
                        f"page {phys_idx + 1} is LZW-compressed (TIFF compression {comp}) and "
                        "could not be decoded without `imagecodecs`: run "
                        '`pip install "fijera[codecs]"` to install LZW codec support. '
                        f"ADR 0012 ({exc})"
                    ) from exc

            if self._samples_per_page > 1:
                # Series may contain lightweight TiffFrames sharing the keyframe's tags.
                raw = raw[sample] if kf.planarconfig == 2 else raw[..., sample]
            target_type = self.image_type_tag
            plane_arr = _coerce_page_to_plane_array(raw, target_type, self.height, self.width)
            if plane_arr.shape != (self.height, self.width):
                raise ValueError(f"TIFF page {phys_idx + 1} has incompatible dimensions")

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
    """`ImagePlus` subclass wrapping a virtual stack with `is_virtual()` and handle cleanup."""

    def is_virtual(self) -> bool:
        return bool(self.planes.is_virtual())

    def close(self) -> None:
        try:
            super().close()
        finally:
            close_fn = getattr(self.planes, "close", None)
            if callable(close_fn):
                close_fn()

    def __enter__(self) -> VirtualImagePlus:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


def _attach_virtual_methods(imp: ImagePlus, stack: VirtualStack) -> ImagePlus:
    """Ensure `imp.is_virtual()` and `imp.close()` clean up the virtual stack even if wrapped."""
    if not isinstance(imp, VirtualImagePlus):
        orig_close = imp.close

        def _close_with_stack() -> None:
            try:
                orig_close()
            finally:
                close_fn = getattr(stack, "close", None)
                if callable(close_fn):
                    close_fn()

        imp.close = _close_with_stack  # type: ignore[method-assign]
        imp.is_virtual = lambda: bool(imp.planes.is_virtual())  # type: ignore[attr-defined]
    return imp


class _ZarrStoreState:
    """Shared Zarr store descriptor and bounded chunk-aligned LRU cache across shallow copies."""

    def __init__(
        self,
        *,
        store_ref: pathlib.Path | str,
        zarr_store: readers._ZarrStore | None,
        arr_prefix: str,
        zarr_format: int,
        shape: tuple[int, ...],
        chunk_shape: tuple[int, ...],
        raw_dtype: np.dtype,
        native_dtype: np.dtype,
        fill_value: Any,
        order: str,
        sep: str,
        enc_name: str,
        codec_id: str | None,
        v3_codecs: list[dict[str, Any]] | None,
        zarr_arr: Any | None,
        cache_size: int,
    ) -> None:
        self.store_ref = store_ref
        self.zarr_store = zarr_store
        self.arr_prefix = arr_prefix
        self.zarr_format = zarr_format
        self.shape = shape
        self.chunk_shape = chunk_shape
        self.raw_dtype = raw_dtype
        self.native_dtype = native_dtype
        self.fill_value = fill_value
        self.order = order
        self.sep = sep
        self.enc_name = enc_name
        self.codec_id = codec_id
        self.v3_codecs = v3_codecs
        self.zarr_arr = zarr_arr
        self.cache_size = max(0, int(cache_size))
        self.cache: collections.OrderedDict[tuple[int, ...], np.ndarray] = collections.OrderedDict()
        self.cache_hits = 0
        self.cache_misses = 0
        self.closed = False
        self.lock = threading.RLock()

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.cache.clear()
            self.zarr_arr = None
            self.zarr_store = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def _resolve_zarr_axis_layout(
    shape: tuple[int, ...],
    raw_dtype: np.dtype,
    axes_names: list[str] | None,
) -> tuple[tuple[str, ...], int, int, int, int, int, bool]:
    """Map Zarr raw dimensions and NGFF axes to `(raw_roles, nT, nZ, nC, H, W, is_rgb)`."""
    ndim = len(shape)
    if ndim == 0:
        raise ValueError("Unsupported array dimensionality 0 for scalar Zarr array")
    if any(int(d) <= 0 for d in shape):
        raise ValueError(f"Zarr array shape must be positive; got {shape}")

    if axes_names is None:
        default_axes = {
            1: ("X",),
            2: ("Y", "X"),
            3: ("Z", "Y", "X"),
            4: ("Z", "C", "Y", "X"),
            5: ("T", "Z", "C", "Y", "X"),
        }
        if ndim not in default_axes:
            raise ValueError(f"Unsupported array dimensionality {ndim} for shape {shape}")
        labels = default_axes[ndim]
    else:
        if len(axes_names) != ndim:
            raise ValueError(
                f"Expected one label per dimension, got axes {axes_names!r} for shape {shape}"
            )
        labels = tuple("S" if str(lbl) == "0" else str(lbl).upper() for lbl in axes_names)

    roles: list[str] = []
    sizes: dict[str, int] = {}
    for label, size in zip(labels, shape, strict=True):
        if label in ("Y", "X"):
            if label in sizes:
                raise ValueError(
                    f"Found duplicate spatial axis {label!r} in {labels!r} for shape {shape}."
                )
            sizes[label] = size
            roles.append(label)
            continue
        if size == 1:
            roles.append("FIXED")
            continue
        if label in sizes:
            raise ValueError(
                f"Found duplicate non-singleton axis {label!r} in {labels!r} for shape {shape}. "
                "Specify a unique label for each dimension."
            )
        if label == "S":
            if size != 3 or raw_dtype != np.uint8:
                raise ValueError(
                    f"Sample axis {label!r} has size {size} and dtype {raw_dtype}. "
                    "RGB requires three uint8 samples per pixel."
                )
            sizes[label] = size
            roles.append("S")
        elif label in ("T", "Z", "C"):
            sizes[label] = size
            roles.append(label)
        else:
            raise ValueError(
                f"Unsupported axis {label!r} of size {size} in {labels!r} for shape {shape}. "
                "Select a single position on this axis before opening."
            )

    is_rgb = "S" in sizes
    n_t = sizes.get("T", 1)
    n_z = sizes.get("Z", 1)
    n_c = sizes.get("C", 1)
    height = sizes.get("Y", 1)
    width = sizes.get("X", 1)
    return tuple(roles), n_t, n_z, n_c, height, width, is_rgb


def _inspect_zarr_array_descriptor(
    path_or_url: str | os.PathLike[str],
    level: int,
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> tuple[_ZarrStoreState, readers._NgffMeta, dict[str, Any] | None, str, str, str | None]:
    """Inspect local or remote Zarr v2/v3 metadata (no chunks read).

    Returns `(state, ngff_meta, omero_meta, store_name, directory_str, plate_well)`.
    """
    raw_str = os.fspath(path_or_url)
    is_remote = readers._is_remote_url(raw_str)
    selected = readers._resolve_scene_arg(scene, position)

    if is_remote:
        parsed = urllib.parse.urlparse(raw_str)
        scheme = parsed.scheme.lower()
        store_name = readers._zarr_store_name(raw_str)
        directory_str = raw_str
        store_ref: pathlib.Path | str = raw_str
        zarr_store: readers._ZarrStore | None = (
            readers._HttpZarrStore(raw_str) if scheme in ("http", "https") else None
        )
    else:
        resolved = pathlib.Path(raw_str).resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise FileNotFoundError(f"Zarr store not found: {path_or_url}")
        store_name = resolved.name
        directory_str = add_separator(str(resolved.parent))
        store_ref = resolved
        zarr_store = readers._LocalZarrStore(resolved)

    prefix = ""
    plate_well: str | None = None
    if selected is not None:
        plate_entries = readers._zarr_plate_entries(store_ref)
        if plate_entries:
            scenes = [
                {"index": idx, "id": e["rel_path"], "name": e["rel_path"]}
                for idx, e in enumerate(plate_entries)
            ]
            idx = readers._select_scene_index(scenes, selected)
            prefix = plate_entries[idx]["rel_path"]
            plate_well = prefix
        else:
            scenes = readers.list_scenes(store_ref)
            readers._select_scene_index(scenes, selected)
    elif zarr_store is not None:
        _, root_attrs = readers._extract_zarr_group_attrs_from_store(zarr_store, "")
        if readers._extract_plate_dict(root_attrs) is not None:
            raise ValueError(
                f"{store_name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
            )

    if zarr_store is None:
        root = readers._open_external_zarr_root(store_ref)
        grp = root[prefix] if prefix else root
        attrs = dict(getattr(grp, "attrs", {}) or {})
        if plate_well is None and readers._extract_plate_dict(attrs) is not None:
            raise ValueError(
                f"{store_name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
            )
        ngff_meta = readers._ngff_image_metadata(attrs, level=level)
        omero_meta = readers._extract_ngff_omero_metadata(attrs)
        zarr_arr = _select_external_zarr_array(grp, store_name, None, ngff_meta.path, level)
        z_dtype = np.dtype(zarr_arr.dtype)
        z_native = z_dtype.newbyteorder("=")
        z_shape = tuple(int(d) for d in zarr_arr.shape)
        raw_chunks = getattr(zarr_arr, "chunks", None) or z_shape
        z_chunks = tuple(int(c) for c in raw_chunks)
        z_fill = readers._decode_zarr_fill_value(getattr(zarr_arr, "fill_value", 0), z_native)
        return (
            _ZarrStoreState(
                store_ref=store_ref,
                zarr_store=None,
                arr_prefix=prefix,
                zarr_format=2,
                shape=z_shape,
                chunk_shape=z_chunks,
                raw_dtype=z_dtype,
                native_dtype=z_native,
                fill_value=z_fill,
                order="C",
                sep="/",
                enc_name="default",
                codec_id=None,
                v3_codecs=None,
                zarr_arr=zarr_arr,
                cache_size=16,
            ),
            ngff_meta,
            omero_meta,
            store_name,
            directory_str,
            plate_well,
        )

    zarr_json = zarr_store.read_json(readers._join_store_path(prefix, "zarr.json"))
    if zarr_json is not None:
        if not isinstance(zarr_json, dict):
            raise ValueError(
                f"{store_name}: Zarr v3 zarr.json must be a JSON object, got {type(zarr_json).__name__}"
            )
        raw_attrs = zarr_json.get("attributes")
        if raw_attrs is None:
            attrs = {}
        elif isinstance(raw_attrs, dict):
            attrs = raw_attrs
        else:
            raise ValueError(
                f"{store_name}: Zarr v3 attributes must be a JSON object, got {type(raw_attrs).__name__}"
            )
        arr_meta: Any
        if zarr_json.get("node_type") == "array":
            if level != 0:
                raise ValueError(f"Requested level {level} on single Zarr array {store_name}")
            ngff_meta = readers._ngff_image_metadata(attrs, level=0)
            arr_prefix = prefix
            arr_meta = zarr_json
        else:
            ngff_meta = readers._ngff_image_metadata(attrs, level=level)
            ds_path = ngff_meta.path
            if ds_path is not None:
                safe_ds = readers._validate_ngff_dataset_path(ds_path, zarr_store.root_path)
                arr_prefix = readers._join_store_path(prefix, safe_ds)
            else:
                children = zarr_store.list_level_prefixes(prefix, 3)
                if not children:
                    raise ValueError(f"{store_name}: Zarr v3 group contains no arrays")
                if level >= len(children):
                    raise ValueError(
                        f"Requested OME-Zarr pyramid level {level} is out of range (0..{len(children) - 1})"
                    )
                arr_prefix = children[level]
            arr_meta = zarr_store.read_json(readers._join_store_path(arr_prefix, "zarr.json"))
            if not isinstance(arr_meta, dict) or arr_meta.get("node_type") != "array":
                got = arr_meta.get("node_type") if isinstance(arr_meta, dict) else type(arr_meta).__name__
                raise ValueError(f"{store_name}/{arr_prefix}: expected Zarr v3 array node, got {got!r}")

        omero_meta = readers._extract_ngff_omero_metadata(attrs)
        raw_shape = arr_meta.get("shape")
        if not isinstance(raw_shape, list) or "data_type" not in arr_meta:
            raise ValueError(f"{store_name}: Zarr v3 array zarr.json must declare list shape and data_type")
        try:
            shape = tuple(int(d) for d in raw_shape)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{store_name}: malformed Zarr v3 shape {raw_shape!r}") from exc

        try:
            raw_dtype = readers._zarr_v3_dtype(arr_meta["data_type"])
            native_dtype = raw_dtype.newbyteorder("=")
            raw_grid = arr_meta.get("chunk_grid")
            if raw_grid is None:
                grid: dict[str, Any] = {}
            elif isinstance(raw_grid, dict):
                grid = raw_grid
            else:
                raise ValueError(
                    f"{store_name}: Zarr v3 chunk_grid must be a JSON object, got {type(raw_grid).__name__}"
                )
            if str(grid.get("name", "regular")).lower() != "regular":
                raise readers._UnsupportedPureZarrCodec(
                    f"Zarr v3 chunk grid {grid.get('name')!r} is not read by the pure-Python reader"
                )
            if arr_meta.get("storage_transformers"):
                raise readers._UnsupportedPureZarrCodec(
                    "Zarr v3 storage transformers are not applied by the pure-Python reader"
                )
            grid_cfg = grid.get("configuration")
            if not isinstance(grid_cfg, dict):
                raise ValueError(f"{store_name}: Zarr v3 chunk_grid.configuration must be a JSON object")
            raw_chunk_shape = grid_cfg.get("chunk_shape")
            if not isinstance(raw_chunk_shape, list) or any(isinstance(c, bool) for c in raw_chunk_shape):
                raise ValueError(f"{store_name}: Zarr v3 chunk_grid.configuration.chunk_shape must be a JSON array")
            try:
                chunk_shape = tuple(int(c) for c in raw_chunk_shape)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{store_name}: malformed Zarr v3 chunk_shape {raw_chunk_shape!r}") from exc
            if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
                raise ValueError(f"{store_name}: Zarr v3 chunk shape {chunk_shape} does not fit shape {shape}")
            raw_encoding = arr_meta.get("chunk_key_encoding")
            if raw_encoding is None:
                encoding: dict[str, Any] = {"name": "default", "configuration": {"separator": "/"}}
            elif isinstance(raw_encoding, dict):
                encoding = raw_encoding
            else:
                raise ValueError(
                    f"{store_name}: Zarr v3 chunk_key_encoding must be a JSON object, got {type(raw_encoding).__name__}"
                )
            enc_name = str(encoding.get("name", "default")).lower()
            if enc_name not in ("default", "v2"):
                raise readers._UnsupportedPureZarrCodec(
                    f"Zarr v3 chunk key encoding {enc_name!r} is not read by the pure-Python reader"
                )
            raw_enc_cfg = encoding.get("configuration")
            if raw_enc_cfg is None:
                enc_cfg: dict[str, Any] = {}
            elif isinstance(raw_enc_cfg, dict):
                enc_cfg = raw_enc_cfg
            else:
                raise ValueError(
                    f"{store_name}: Zarr v3 chunk_key_encoding.configuration must be a JSON object"
                )
            sep = str(enc_cfg.get("separator", "/" if enc_name == "default" else "."))
            fill_val = readers._decode_zarr_fill_value(arr_meta.get("fill_value", 0), raw_dtype)
            codecs = arr_meta.get("codecs") or [{"name": "bytes", "configuration": {"endian": "little"}}]
            readers._validate_v3_codec_chain(codecs, len(shape), chunk_shape=chunk_shape)
        except (TypeError, readers._UnsupportedPureZarrCodec) as exc:
            unsupported_exc = (
                exc
                if isinstance(exc, readers._UnsupportedPureZarrCodec)
                else readers._UnsupportedPureZarrCodec(
                    f"Zarr v3 data_type {arr_meta['data_type']!r} is not decoded by the pure-Python reader"
                )
            )
            zarr_arr = _open_external_zarr_array(
                store_ref, store_name, zarr_store.root_path, prefix, ngff_meta.path, level, unsupported_exc
            )
            z_dtype = np.dtype(zarr_arr.dtype)
            z_native = z_dtype.newbyteorder("=")
            z_shape = tuple(int(d) for d in zarr_arr.shape)
            raw_chunks = getattr(zarr_arr, "chunks", None) or z_shape
            z_chunks = tuple(int(c) for c in raw_chunks)
            z_fill = readers._decode_zarr_fill_value(getattr(zarr_arr, "fill_value", 0), z_native)
            return (
                _ZarrStoreState(
                    store_ref=store_ref,
                    zarr_store=None,
                    arr_prefix=arr_prefix,
                    zarr_format=3,
                    shape=z_shape,
                    chunk_shape=z_chunks,
                    raw_dtype=z_dtype,
                    native_dtype=z_native,
                    fill_value=z_fill,
                    order="C",
                    sep="/",
                    enc_name="default",
                    codec_id=None,
                    v3_codecs=None,
                    zarr_arr=zarr_arr,
                    cache_size=16,
                ),
                ngff_meta,
                omero_meta,
                store_name,
                directory_str,
                plate_well,
            )

        return (
            _ZarrStoreState(
                store_ref=store_ref,
                zarr_store=zarr_store,
                arr_prefix=arr_prefix,
                zarr_format=3,
                shape=shape,
                chunk_shape=chunk_shape,
                raw_dtype=raw_dtype,
                native_dtype=native_dtype,
                fill_value=fill_val,
                order="C",
                sep=sep,
                enc_name=enc_name,
                codec_id=None,
                v3_codecs=codecs,
                zarr_arr=None,
                cache_size=16,
            ),
            ngff_meta,
            omero_meta,
            store_name,
            directory_str,
            plate_well,
        )

    # Zarr v2
    zgroup_doc = zarr_store.read_json(readers._join_store_path(prefix, ".zgroup"))
    zarray_doc = zarr_store.read_json(readers._join_store_path(prefix, ".zarray"))
    if zgroup_doc is None and zarray_doc is None:
        raise ValueError(f"{store_name}: not a Zarr v2 or v3 store")

    raw_attrs_v2 = zarr_store.read_json(readers._join_store_path(prefix, ".zattrs"))
    attrs = raw_attrs_v2 if raw_attrs_v2 is not None else {}
    if not isinstance(attrs, dict):
        raise ValueError(
            f"{store_name}: Zarr v2 .zattrs must be a JSON object, got {type(attrs).__name__}"
        )
    omero_meta = readers._extract_ngff_omero_metadata(attrs)

    if zarray_doc is not None:
        if level != 0:
            raise ValueError(f"Requested level {level} on single Zarr array {store_name}")
        ngff_meta = readers._ngff_image_metadata(attrs, level=0)
        arr_prefix = prefix
        meta = zarray_doc
    else:
        ngff_meta = readers._ngff_image_metadata(attrs, level=level)
        ds_path = ngff_meta.path
        arr_prefix = ""
        meta = None
        if ds_path is not None:
            safe_ds = readers._validate_ngff_dataset_path(ds_path, zarr_store.root_path)
            cand_prefix = readers._join_store_path(prefix, safe_ds)
            cand_doc = zarr_store.read_json(readers._join_store_path(cand_prefix, ".zarray"))
            if cand_doc is not None:
                arr_prefix = cand_prefix
                meta = cand_doc
        if meta is None:
            children = zarr_store.list_level_prefixes(prefix, 2)
            if not children:
                raise ValueError(f"{store_name}: Zarr v2 group contains no arrays")
            if level >= len(children):
                raise ValueError(
                    f"Requested OME-Zarr pyramid level {level} is out of range (0..{len(children) - 1})"
                )
            arr_prefix = children[level]
            meta = zarr_store.read_json(readers._join_store_path(arr_prefix, ".zarray"))

    if not isinstance(meta, dict):
        raise ValueError(f"{store_name}: Zarr v2 .zarray must be a JSON object, got {type(meta).__name__}")
    raw_shape = meta.get("shape")
    raw_chunks = meta.get("chunks")
    if not isinstance(raw_shape, list) or not isinstance(raw_chunks, list) or "dtype" not in meta:
        raise ValueError(f"{store_name}: Zarr v2 .zarray must declare list shape, list chunks, and dtype")
    try:
        shape = tuple(int(d) for d in raw_shape)
        chunk_shape = tuple(int(c) for c in raw_chunks)
        raw_dtype = np.dtype(meta["dtype"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{store_name}: malformed Zarr v2 .zarray metadata: {exc}") from exc

    order = str(meta.get("order", "C"))
    sep = str(meta.get("dimension_separator", "."))
    fill_val = readers._decode_zarr_fill_value(meta.get("fill_value", 0), raw_dtype)
    if order not in ("C", "F"):
        raise ValueError(f"{store_name}: Zarr v2 order must be 'C' or 'F', got {order!r}")
    if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
        raise ValueError(f"{store_name}: Zarr v2 chunks {chunk_shape} do not fit shape {shape}")

    try:
        if raw_dtype.hasobject or raw_dtype.fields is not None or raw_dtype.kind == "V":
            raise readers._UnsupportedPureZarrCodec(
                f"Zarr v2 dtype {meta['dtype']!r} is not decoded by the pure-Python reader"
            )
        codec_id = readers._preflight_v2_codecs(meta)
    except readers._UnsupportedPureZarrCodec as exc:
        zarr_arr = _open_external_zarr_array(
            store_ref, store_name, zarr_store.root_path, prefix, ngff_meta.path, level, exc
        )
        z_dtype = np.dtype(zarr_arr.dtype)
        z_native = z_dtype.newbyteorder("=")
        z_shape = tuple(int(d) for d in zarr_arr.shape)
        z_raw_chunks = getattr(zarr_arr, "chunks", None) or z_shape
        z_chunks = tuple(int(c) for c in z_raw_chunks)
        z_fill = readers._decode_zarr_fill_value(getattr(zarr_arr, "fill_value", 0), z_native)
        return (
            _ZarrStoreState(
                store_ref=store_ref,
                zarr_store=None,
                arr_prefix=arr_prefix,
                zarr_format=2,
                shape=z_shape,
                chunk_shape=z_chunks,
                raw_dtype=z_dtype,
                native_dtype=z_native,
                fill_value=z_fill,
                order="C",
                sep=sep,
                enc_name="v2",
                codec_id=None,
                v3_codecs=None,
                zarr_arr=zarr_arr,
                cache_size=16,
            ),
            ngff_meta,
            omero_meta,
            store_name,
            directory_str,
            plate_well,
        )

    return (
        _ZarrStoreState(
            store_ref=store_ref,
            zarr_store=zarr_store,
            arr_prefix=arr_prefix,
            zarr_format=2,
            shape=shape,
            chunk_shape=chunk_shape,
            raw_dtype=raw_dtype,
            native_dtype=raw_dtype.newbyteorder("="),
            fill_value=fill_val,
            order=order,
            sep=sep,
            enc_name="v2",
            codec_id=codec_id,
            v3_codecs=None,
            zarr_arr=None,
            cache_size=16,
        ),
        ngff_meta,
        omero_meta,
        store_name,
        directory_str,
        plate_well,
    )


def _select_external_zarr_array(
    group_or_arr: Any,
    store_name: str,
    root_path: pathlib.Path | None,
    ds_path: str | None,
    level: int,
) -> Any:
    if ds_path is not None:
        safe_ds = readers._validate_ngff_dataset_path(ds_path, root_path)
        return group_or_arr[safe_ds]
    if hasattr(group_or_arr, "shape") and hasattr(group_or_arr, "dtype"):
        if level != 0:
            raise ValueError(f"Requested level {level} on single Zarr array {store_name}")
        return group_or_arr
    if hasattr(group_or_arr, "keys"):
        keys = sorted(list(group_or_arr.keys()))
        if not keys:
            raise ValueError(f"{store_name}: Zarr group contains no arrays")
        if level >= len(keys):
            raise ValueError(
                f"Requested OME-Zarr pyramid level {level} is out of range (0..{len(keys) - 1})"
            )
        selected_key = str(level) if str(level) in keys else keys[level]
        return group_or_arr[selected_key]
    return group_or_arr


def _open_external_zarr_array(
    store_ref: pathlib.Path | str,
    store_name: str,
    root_path: pathlib.Path | None,
    prefix: str,
    ds_path: str | None,
    level: int,
    unsupported: readers._UnsupportedPureZarrCodec,
) -> Any:
    """Fall back to external `zarr` lazily (returning a `zarr.Array` handle without reading)."""
    try:
        root = readers._open_external_zarr_root(store_ref)
    except ImportError as exc:
        raise readers._UnsupportedPureZarrCodec(
            f"{store_name}: {unsupported}. Install the `zarr` package (pip install zarr) to open it."
        ) from exc

    grp = root[prefix] if prefix else root
    return _select_external_zarr_array(grp, store_name, root_path, ds_path, level)


class ZarrVirtualStack(VirtualStack):
    """Lazy chunk-on-demand `VirtualStack` for Zarr v2/v3 & OME-NGFF stores with bounded LRU cache."""

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        level: int = 0,
        cache_size: int = 16,
        scene: int | str | None = None,
        position: int | str | None = None,
    ) -> None:
        level_int = int(level)
        if level_int < 0:
            raise ValueError(f"level must be >= 0; got {level!r}")

        state, ngff_meta, omero_meta, store_name, directory_str, plate_well = (
            _inspect_zarr_array_descriptor(
                path, level_int, scene=scene, position=position
            )
        )
        state.cache_size = max(0, int(cache_size))

        axes_names = ngff_meta.axes
        raw_roles, n_t, n_z, n_c, height, width, is_rgb = _resolve_zarr_axis_layout(
            state.shape, state.native_dtype, axes_names
        )

        if is_rgb:
            image_type = COLOR_RGB
        elif state.native_dtype in (np.uint8, np.bool_):
            image_type = GRAY8
        elif state.native_dtype == np.uint16:
            image_type = GRAY16
        else:
            image_type = GRAY32

        n_total = n_t * n_z * n_c
        super().__init__(width, height)
        self.path = directory_str
        self._file_name = store_name
        self._plate_well = plate_well
        self.n_slices = n_total
        self.n_images = n_total
        self.image_type: int | None = image_type
        self._derived_type: int | None = image_type
        self._dims: tuple[int, int, int] | None = (n_t, n_z, n_c)
        self._raw_dims = (n_t, n_z, n_c)
        self._raw_roles = raw_roles
        self._is_rgb = is_rgb
        self._level = level_int
        self._ngff_meta = ngff_meta
        self._omero_meta = omero_meta
        self._slice_labels: list[str | None] = [None] * n_total
        self._state = state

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
    def _cache(self) -> collections.OrderedDict[tuple[int, ...], np.ndarray]:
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

    @property
    def chunk_shape(self) -> tuple[int, ...]:
        return self._state.chunk_shape

    @property
    def array_shape(self) -> tuple[int, ...]:
        return self._state.shape

    def cached_chunks(self) -> tuple[tuple[int, ...], ...]:
        """Return currently cached chunk index tuples in LRU-to-MRU order."""
        with self._state.lock:
            return tuple(self._state.cache.keys())

    def clear_cache(self) -> None:
        """Evict all cached chunks from memory."""
        with self._state.lock:
            self._state.cache.clear()

    def close(self) -> None:
        """Release cached chunks and close any external Zarr store handle."""
        self._state.close()

    def __enter__(self) -> ZarrVirtualStack:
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
        return self.n_slices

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

    def _read_chunk(self, chunk_idx: tuple[int, ...]) -> np.ndarray:
        """Read a single Zarr chunk by index tuple, using the bounded LRU cache."""
        st = self._state
        with st.lock:
            if st.closed:
                raise ValueError(f"ZarrVirtualStack for {self._file_name!r} is closed")
            if st.cache_size > 0 and chunk_idx in st.cache:
                st.cache.move_to_end(chunk_idx)
                st.cache_hits += 1
                return st.cache[chunk_idx]

            if st.zarr_arr is not None:
                st.cache_misses += 1
                slices = tuple(
                    slice(k * c, min((k + 1) * c, s))
                    for k, c, s in zip(chunk_idx, st.chunk_shape, st.shape, strict=False)
                )
                chunk_arr = np.asarray(st.zarr_arr[slices], dtype=st.native_dtype)
                if st.cache_size > 0:
                    st.cache[chunk_idx] = chunk_arr
                    st.cache.move_to_end(chunk_idx)
                    while len(st.cache) > st.cache_size:
                        st.cache.popitem(last=False)
                return chunk_arr

            # Capture immutable read parameters and release `st.lock` during disk I/O + decode.
            zarr_store = st.zarr_store
            zarr_format = st.zarr_format
            enc_name = st.enc_name
            sep = st.sep
            arr_prefix = st.arr_prefix
            chunk_shape = st.chunk_shape
            fill_value = st.fill_value
            native_dtype = st.native_dtype
            raw_dtype = st.raw_dtype
            v3_codecs = st.v3_codecs
            codec_id = st.codec_id
            order = st.order

        assert zarr_store is not None
        if zarr_format == 3:
            if enc_name == "default":
                parts = ["c"] + [str(k) for k in chunk_idx]
                rel = sep.join(parts)
            else:
                rel = sep.join(str(k) for k in chunk_idx)
            raw_chunk = zarr_store.read_bytes(readers._join_store_path(arr_prefix, rel))
            if raw_chunk is None:
                chunk_arr = np.full(chunk_shape, fill_value, dtype=native_dtype)
            else:
                assert v3_codecs is not None
                decoded = readers._decode_v3_chunk(
                    raw_chunk,
                    v3_codecs,
                    chunk_shape,
                    raw_dtype,
                    where=rel,
                    fill_value=fill_value,
                )
                chunk_arr = np.asarray(decoded, dtype=native_dtype)
        else:
            rel = sep.join(str(k) for k in chunk_idx)
            raw_chunk = zarr_store.read_bytes(readers._join_store_path(arr_prefix, rel))
            if raw_chunk is None:
                chunk_arr = np.full(chunk_shape, fill_value, dtype=native_dtype)
            else:
                raw = readers._decompress_bytes(raw_chunk, codec_id)
                decoded = readers._zarr_chunk_array(
                    raw,
                    raw_dtype,
                    chunk_shape,
                    order=order,
                    where=rel,
                )
                if decoded.dtype != native_dtype:
                    chunk_arr = np.ascontiguousarray(decoded, dtype=native_dtype)
                else:
                    chunk_arr = np.ascontiguousarray(decoded)

        with st.lock:
            st.cache_misses += 1
            if st.cache_size > 0 and not st.closed:
                st.cache[chunk_idx] = chunk_arr
                st.cache.move_to_end(chunk_idx)
                while len(st.cache) > st.cache_size:
                    st.cache.popitem(last=False)
        return chunk_arr

    def _read_plane_at(self, t: int, z: int, c: int) -> np.ndarray:
        """Assemble one 2-D `(H, W)` (or packed RGB) plane from only intersecting chunks."""
        st = self._state
        roles = self._raw_roles
        shape = st.shape
        c_shape = st.chunk_shape

        axis_chunk_ranges: list[range | tuple[int, ...]] = []
        fixed_coords: dict[int, int] = {}
        sliced_axes: list[int] = []

        for d, role in enumerate(roles):
            if role in ("Y", "X", "S"):
                sliced_axes.append(d)
                n_chunks = max(1, math.ceil(shape[d] / c_shape[d]))
                axis_chunk_ranges.append(range(n_chunks))
            else:
                coord = t if role == "T" else (z if role == "Z" else (c if role == "C" else 0))
                fixed_coords[d] = coord
                axis_chunk_ranges.append((coord // c_shape[d],))

        out_shape = tuple(shape[d] for d in sliced_axes)
        buf = np.full(out_shape, st.fill_value, dtype=st.native_dtype)

        chunk_indices = list(itertools.product(*axis_chunk_ranges))
        if (
            len(chunk_indices) >= 4
            and st.zarr_arr is None
            and st.zarr_store is not None
            and not st.zarr_store.is_remote
        ):
            pool = _get_zarr_io_pool()
            chunk_arrays = list(pool.map(self._read_chunk, chunk_indices))
        else:
            chunk_arrays = [self._read_chunk(idx) for idx in chunk_indices]

        for chunk_idx, chunk_arr in zip(chunk_indices, chunk_arrays, strict=True):
            chunk_sel: list[int | slice] = []
            buf_sel: list[slice] = []
            for d in range(len(shape)):
                if d in fixed_coords:
                    chunk_sel.append(fixed_coords[d] - chunk_idx[d] * c_shape[d])
                else:
                    start = chunk_idx[d] * c_shape[d]
                    stop = min((chunk_idx[d] + 1) * c_shape[d], shape[d])
                    chunk_sel.append(slice(0, stop - start))
                    buf_sel.append(slice(start, stop))
            buf[tuple(buf_sel)] = chunk_arr[tuple(chunk_sel)]

        sliced_roles = [roles[d] for d in sliced_axes]
        if self._is_rgb:
            if "Y" not in sliced_roles:
                buf = np.expand_dims(buf, axis=0)
                sliced_roles = ["Y", *sliced_roles]
            if "X" not in sliced_roles:
                buf = np.expand_dims(buf, axis=1)
                sliced_roles = [sliced_roles[0], "X", *sliced_roles[1:]]
            perm = [sliced_roles.index("Y"), sliced_roles.index("X"), sliced_roles.index("S")]
            if perm != [0, 1, 2]:
                buf = np.transpose(buf, perm)
            return pack_rgb(np.ascontiguousarray(buf, dtype=np.uint8))

        if "Y" not in sliced_roles:
            buf = np.expand_dims(buf, axis=0)
            sliced_roles = ["Y", *sliced_roles]
        if "X" not in sliced_roles:
            buf = np.expand_dims(buf, axis=1)
            sliced_roles = [sliced_roles[0], "X"]
        perm = [sliced_roles.index("Y"), sliced_roles.index("X")]
        if perm != [0, 1]:
            buf = np.transpose(buf, perm)

        target_type = self.image_type_tag
        if target_type == GRAY8:
            if buf.dtype == np.bool_:
                return np.where(buf, np.uint8(255), np.uint8(0))
            return np.ascontiguousarray(buf, dtype=np.uint8)
        if target_type == GRAY16:
            return np.ascontiguousarray(buf, dtype=np.uint16)
        return np.ascontiguousarray(buf, dtype=np.float32)

    def get_processor(self, n: int) -> Plane:
        """Return 1-based slice `n` as a `Plane`, decoding only intersecting Zarr chunks."""
        n_translated = self.translate(int(n))
        size = self.get_size()
        if n_translated < 1 or n_translated > size:
            raise ValueError(f"Argument out of range: {n_translated}")
        t0, z0, c0 = (int(v) for v in np.unravel_index(n_translated - 1, self._raw_dims))
        pixels = self._read_plane_at(t0, z0, c0)
        return Plane(pixels, self.image_type_tag, c_table=self.c_table)

    def get_pixels(self, n: int) -> np.ndarray:
        """Return the 2-D NumPy array for 1-based slice `n`."""
        return self.get_processor(n).pixels


def open_virtual_zarr(
    path: str | os.PathLike[str],
    *,
    level: int = 0,
    cache_size: int = 16,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open a local or remote Zarr v2/v3 or OME-NGFF store lazily as a `ZarrVirtualStack`-backed `ImagePlus`.

    Reads only JSON metadata at open time without decoding any chunks; individual
    2-D `(t, z, c)` planes read only intersecting chunks on demand into a bounded LRU
    chunk cache.
    """
    stack = ZarrVirtualStack(
        path,
        level=level,
        cache_size=cache_size,
        scene=scene,
        position=position,
    )
    image_type = stack.image_type_tag
    stack.set_bit_depth(BIT_DEPTH[image_type])

    imp: ImagePlus = VirtualImagePlus(
        stack._file_name,
        stack,
        image_type=image_type,
        luts=[grayscale() for _ in range(max(1, stack._raw_dims[2]))],
    )
    if imp.n_channels > 1 and imp.image_type != COLOR_RGB and (imp.n_slices > 1 or imp.n_frames > 1):
        imp.open_as_hyperstack = True

    readers._apply_ngff_metadata(imp, stack._ngff_meta)

    imp.file_info = FileInfo(
        directory=stack.path,
        file_name=stack._file_name,
        file_format=opener.FORMAT_UNKNOWN,
        width=stack.width,
        height=stack.height,
        n_images=stack.get_size(),
    )
    if stack._plate_well is not None:
        imp.set_prop("OME.PlateWell", stack._plate_well)

    if stack._omero_meta is not None:
        imp = readers._apply_omero_display(imp, stack._omero_meta)

    if imp.slice_labels and len(imp.slice_labels) == stack.get_size():
        stack._slice_labels = list(imp.slice_labels)

    return _attach_virtual_methods(imp, stack)


def _series_page_layout(
    series: Any, n_pages: int
) -> tuple[int, int, int, list[int]]:
    """Compute `(n_c, n_z, n_t, logical_to_physical_page_indices)` for a TIFF series."""
    raw_axes = str(getattr(series, "axes", "") or "").upper()
    shape = tuple(int(d) for d in getattr(series, "shape", ()) or ())
    if not raw_axes or len(raw_axes) != len(shape):
        return 1, max(1, n_pages), 1, list(range(n_pages))

    # Strip spatial / sample axes (Y, X, S) to get the page-level axes.
    page_axes: list[str] = []
    page_shape: list[int] = []
    for ax, dim in zip(raw_axes, shape, strict=True):
        if ax in ("Y", "X", "S"):
            continue
        if ax in ("Q", "I"):
            ax = "Z" if "Z" not in page_axes else ("T" if "T" not in page_axes else "C")
        elif ax == "R":
            ax = "C"
        page_axes.append(ax)
        page_shape.append(dim)

    prod = math.prod(page_shape) if page_shape else 1
    if prod != n_pages:
        return 1, max(1, n_pages), 1, list(range(n_pages))

    dim_by_axis: dict[str, int] = {"C": 1, "Z": 1, "T": 1}
    for ax, dim in zip(page_axes, page_shape, strict=True):
        if ax in dim_by_axis:
            dim_by_axis[ax] *= dim
    n_c, n_z, n_t = dim_by_axis["C"], dim_by_axis["Z"], dim_by_axis["T"]
    if n_c * n_z * n_t != n_pages:
        return 1, max(1, n_pages), 1, list(range(n_pages))

    # Build logical IJ1 (T, Z, C) -> physical series page index mapping.
    strides: list[int] = []
    stride = 1
    for dim in reversed(page_shape):
        strides.append(stride)
        stride *= dim
    strides.reverse()

    axis_stride = {ax: st for ax, st in zip(page_axes, strides, strict=True)}
    c_stride = axis_stride.get("C", 0)
    z_stride = axis_stride.get("Z", 0)
    t_stride = axis_stride.get("T", 0)

    page_indices: list[int] = []
    for t in range(n_t):
        for z in range(n_z):
            for c in range(n_c):
                page_indices.append(t * t_stride + z * z_stride + c * c_stride)
    return n_c, n_z, n_t, page_indices


def open_virtual_tiff(
    path: str | os.PathLike[str],
    *,
    cache_size: int = 4,
    scene: int | str | None = None,
    position: int | str | None = None,
    level: int = 0,
) -> ImagePlus:
    """Open a single- or multi-page TIFF or OME-TIFF lazily as a `TiffVirtualStack`-backed `ImagePlus`.

    Inspects only the TIFF IFD metadata and slice 1 via `tifffile.TiffFile` without reading
    the rest of the pixel cube into memory. Supports multi-series OME-TIFF `scene=`/`position=`
    selection and pyramidal TIFF `level=` selection.
    """
    resolved = pathlib.Path(path).resolve()
    if not resolved.exists() or resolved.is_dir():
        raise FileNotFoundError(f"TIFF file not found: {path}")

    selected = readers._resolve_scene_arg(scene, position)
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    tf = tifffile.TiffFile(str(resolved))
    try:
        lower = resolved.name.lower()
        is_lsm = bool(getattr(tf, "is_lsm", False)) or lower.endswith(".lsm")
        is_svs = bool(getattr(tf, "is_svs", False)) or lower.endswith(".svs")
        is_qpi = bool(getattr(tf, "is_qpi", False)) or lower.endswith(".qptiff")
        is_slide_or_lsm = is_lsm or is_svs or is_qpi

        if selected is not None or level_int != 0 or is_slide_or_lsm:
            scenes, ome_images = readers._tiff_scenes_from_tif(tf)
            if not scenes:
                raise ValueError(f"{resolved.name}: TIFF contains no readable series or pages")

            # Lazy multi-position LSM (`P` axis on series 0) selects only pages for the chosen P.
            series0 = tf.series[0] if tf.series else None
            raw_axes0 = (
                str(series0.axes).upper()
                if (series0 is not None and getattr(series0, "axes", None))
                else ""
            )
            lsm_pos_pages: list[Any] | None = None
            lsm_pos_axes = ""
            lsm_pos_shape: tuple[int, ...] = ()
            scene_name: str | None = None
            idx = 0
            series = None
            target_series = None

            if (
                is_lsm
                and level_int == 0
                and series0 is not None
                and "P" in raw_axes0
                and int(series0.shape[raw_axes0.index("P")]) > 1
            ):
                p_axis = raw_axes0.index("P")
                n_pos = int(series0.shape[p_axis])
                pos_scenes = [
                    {"index": i, "id": str(i), "name": f"Position {i}"}
                    for i in range(n_pos)
                ]
                pos_idx = 0 if selected is None else readers._select_scene_index(pos_scenes, selected)
                scene_name = str(pos_scenes[pos_idx]["name"])
                series = series0
                target_series = series0
                all_pages = [pg for pg in (getattr(series0, "pages", None) or ()) if pg is not None]
                if all_pages and len(raw_axes0) == len(series0.shape):
                    prod = 1
                    split_at = -1
                    for k_ax in range(len(series0.shape)):
                        prod *= int(series0.shape[k_ax])
                        if prod == len(all_pages) and k_ax >= p_axis:
                            split_at = k_ax + 1
                            break
                    if split_at > p_axis:
                        lead_shape = tuple(int(d) for d in series0.shape[:split_at])
                        lead_strides = [1] * len(lead_shape)
                        for i_s in range(len(lead_shape) - 2, -1, -1):
                            lead_strides[i_s] = lead_strides[i_s + 1] * lead_shape[i_s + 1]
                        coord_ranges = [
                            (pos_idx,) if i_s == p_axis else range(lead_shape[i_s])
                            for i_s in range(len(lead_shape))
                        ]
                        lsm_pos_pages = [
                            all_pages[sum(c * st for c, st in zip(coords, lead_strides, strict=True))]
                            for coords in itertools.product(*coord_ranges)
                        ]
                        lsm_pos_axes = raw_axes0[:p_axis] + raw_axes0[p_axis + 1 :]
                        lsm_pos_shape = tuple(
                            int(series0.shape[i_s]) for i_s in range(len(series0.shape)) if i_s != p_axis
                        )

            if lsm_pos_pages is not None:
                target_pages = lsm_pos_pages
                first_page = target_pages[0]
                width, height, image_type, palette = _infer_page_geometry_and_type(first_page)
                proxy_series = type("_PosSeries", (), {"axes": lsm_pos_axes, "shape": lsm_pos_shape})()
                n_c, n_z, n_t, page_indices = _series_page_layout(proxy_series, len(target_pages))
                ome_root = None
                ome_img_el = None
                ome_pixels_el = None
            else:
                idx = 0 if selected is None else readers._select_scene_index(scenes, selected)
                scene_name = str(scenes[idx].get("name")) if scenes[idx].get("name") else None
                series = tf.series[idx] if tf.series and idx < len(tf.series) else None
                levels = tuple(getattr(series, "levels", (series,)) or (series,)) if series is not None else ()
                if (series is not None and level_int >= len(levels)) or (series is None and level_int != 0):
                    raise ValueError(
                        f"virtual=True with level={level_int} is out of range for {resolved.name!r} "
                        f"(series {idx} has {max(1, len(levels))} level(s); pyramidal TIFF or OME-Zarr required)"
                    )
                target_series = levels[level_int] if series is not None else None
                ome_root = None
                ome_img_el = None
                ome_pixels_el = None
                ome_ifds = None
                if (
                    idx < len(ome_images)
                    and tf.ome_metadata
                    and (not tf.series or len(ome_images) == len(tf.series))
                ):
                    ome_root = readers._safe_parse_xml(tf.ome_metadata)
                    ome_img_el = ome_images[idx]
                    ome_pixels_el = next((el for el in ome_img_el if readers._local_tag(el.tag) == "Pixels"), None)
                    if level_int == 0 and ome_pixels_el is not None:
                        ome_ifds = readers._ome_tiff_ifds(
                            ome_pixels_el,
                            len(tf.pages),
                            packed_rgb=readers._ome_pixels_packed_rgb(tf, ome_pixels_el),
                            root_uuid=ome_root.get("UUID"),
                            file_name=resolved.name,
                        )
                if ome_ifds is not None:
                    target_pages = [tf.pages[int(i)] for i in ome_ifds.ravel()]
                    n_t, n_z, n_c = ome_ifds.shape
                    page_indices = list(range(len(target_pages)))
                else:
                    target_pages = (
                        [pg for pg in target_series.pages if pg is not None]
                        if target_series is not None
                        else list(tf.pages)
                    )
                    if not target_pages:
                        raise ValueError(f"{resolved.name}: series {idx} level {level_int} contains no pages")
                    n_c, n_z, n_t, page_indices = (
                        _series_page_layout(target_series, len(target_pages))
                        if target_series is not None
                        else (1, len(target_pages), 1, list(range(len(target_pages))))
                    )
                first_page = target_pages[0]
                width, height, image_type, palette = _infer_page_geometry_and_type(first_page)

            pixel_sizes = None
            unit = None
            time_inc = None
            time_unit = None
            channel_names: list[str | None] | None = None

            if ome_pixels_el is None:
                meta_page = None
                if series is not None and getattr(series, "pages", None):
                    meta_page = next((pg for pg in series.pages if pg is not None), None)
                if meta_page is None:
                    meta_page = first_page

                if is_lsm:
                    pixel_sizes, unit, time_inc, time_unit, channel_names = readers._extract_lsm_calibration(
                        getattr(tf, "lsm_metadata", None)
                    )
                if pixel_sizes is None and meta_page is not None:
                    desc = getattr(meta_page, "description", None)
                    if is_svs:
                        mpp = readers._extract_svs_mpp(desc)
                        if mpp is not None:
                            pixel_sizes = (mpp, mpp, None)
                            unit = "µm"
                    if pixel_sizes is None:
                        rx, ry, runit = readers._extract_tiff_resolution(meta_page)
                        if rx is not None or ry is not None:
                            pixel_sizes = (rx, ry, None)
                            unit = runit
                if channel_names is None and series is not None and is_qpi:
                    qpi_names = readers._extract_qptiff_channel_names(series)
                    if qpi_names:
                        channel_names = qpi_names
                        if n_c == 1 and n_z == len(qpi_names):
                            n_c, n_z = len(qpi_names), 1

            stack = TiffVirtualStack(
                resolved,
                cache_size=cache_size,
                tif=tf,
                width=width,
                height=height,
                n_images=len(page_indices),
                image_type=image_type,
                palette=palette,
                pages=target_pages,
                page_indices=page_indices,
            )
            stack.set_bit_depth(BIT_DEPTH[image_type])
            if stack._imagej_series is not None:
                n_planes = opener._imagej_series_n_planes(stack._imagej_series, tf.pages[0])
                n_c, n_z, n_t, ij_page_indices = _series_page_layout(stack._imagej_series, n_planes)
                if ij_page_indices != list(range(n_planes)):
                    stack._page_indices = [
                        pg * stack._samples_per_page + sample
                        for pg in ij_page_indices
                        for sample in range(stack._samples_per_page)
                    ]
            n_c *= stack._samples_per_page
            stack._dims = (n_t, n_z, n_c)
            luts = [grayscale() for _ in range(max(1, n_c))]
            if palette is not None and image_type != COLOR_RGB:
                luts = [Lut(palette) for _ in range(max(1, n_c))]
            imp: ImagePlus = VirtualImagePlus(
                resolved.name,
                stack,
                image_type=image_type,
                luts=luts,
            )
            imp.set_dimensions(n_c, n_z, n_t)
            if n_c > 1 and image_type != COLOR_RGB and (n_z > 1 or n_t > 1):
                imp.open_as_hyperstack = True
            if image_type in (GRAY16, GRAY32):
                opener.set_open_display_range(imp)

            if level_int > 0 and pixel_sizes is not None and series is not None and target_series is not None:
                s0_axes = str(getattr(series, "axes", "") or "").upper()
                t_axes = str(getattr(target_series, "axes", "") or "").upper()
                if "X" in s0_axes and "Y" in s0_axes and "X" in t_axes and "Y" in t_axes:
                    base_w = int(series.shape[s0_axes.index("X")])
                    base_h = int(series.shape[s0_axes.index("Y")])
                    lvl_w = int(target_series.shape[t_axes.index("X")])
                    lvl_h = int(target_series.shape[t_axes.index("Y")])
                    px, py, pz = pixel_sizes
                    if px is not None and lvl_w > 0:
                        px = px * (base_w / lvl_w)
                    if py is not None and lvl_h > 0:
                        py = py * (base_h / lvl_h)
                    pixel_sizes = (px, py, pz)
            if pixel_sizes is not None:
                px, py, pz = pixel_sizes
                cal = imp.calibration
                if px is not None and px > 0.0:
                    cal.pixel_width = float(px)
                if py is not None and py > 0.0:
                    cal.pixel_height = float(py)
                elif px is not None and px > 0.0:
                    cal.pixel_height = float(px)
                if pz is not None and pz > 0.0:
                    cal.pixel_depth = float(pz)
                cal.set_unit(readers._normalize_unit(unit or "µm"))
            if time_inc is not None and time_inc > 0.0:
                imp.calibration.frame_interval = float(time_inc)
                if time_unit:
                    imp.calibration.set_time_unit(time_unit)
            if channel_names:
                readers._apply_channel_names(imp, channel_names)
            if scene_name:
                imp.set_prop("Scene.Name", scene_name)
            if ome_pixels_el is not None:
                imp = readers._apply_ome_tiff_metadata(
                    imp, ome_root, ome_img_el, ome_pixels_el, base_series=series if level_int else None
                )
            imp.file_info = FileInfo(
                directory=add_separator(str(resolved.parent)),
                file_name=resolved.name,
                file_format=opener.FORMAT_TIFF,
                width=width,
                height=height,
                n_images=stack.get_size(),
            )
            if n_c > 1 and image_type != COLOR_RGB and not imp.composite:
                from pyfiji.ij1 import composite_image

                imp = composite_image.wrap(imp, composite_image.COMPOSITE)
            return _attach_virtual_methods(imp, stack)

        pages = tf.pages
        n_pages = len(pages)
        if n_pages == 0:
            raise ValueError(f"{resolved.name}: TIFF contains no pages")

        # IFD 0 carries the file's OME-XML, but may be an unrelated thumbnail.
        # Select the first logical plane before deriving any image properties.
        ome_xml = tf.ome_metadata
        if not ome_xml and not tf.is_imagej:
            description = pages[0].description
            if isinstance(description, str) and "<" in description:
                ome_xml = description
        elements = readers._ome_tiff_elements(ome_xml)
        ifds = (
            readers._ome_tiff_ifds(
                elements[2],
                n_pages,
                packed_rgb=readers._ome_pixels_packed_rgb(tf, elements[2]),
                root_uuid=elements[0].get("UUID"),
                file_name=resolved.name,
            )
            if elements is not None
            else None
        )
        first_page = pages[int(ifds.flat[0])] if ifds is not None else pages[0]
        first_page = getattr(first_page, "keyframe", first_page)
        header = opener.read_header(tf, first_page)
        width, height, image_type, palette = _infer_page_geometry_and_type(first_page)

        stack = TiffVirtualStack(
            resolved,
            cache_size=cache_size,
            tif=tf,
            width=width,
            height=height,
            page_indices=ifds.ravel().tolist() if ifds is not None else None,
            image_type=image_type,
            palette=header.colormap if header.colormap is not None else palette,
            slice_labels=list(header.slice_labels) if header.slice_labels else None,
        )
        n_pages = stack.get_size()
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

    imp = VirtualImagePlus(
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
        slice_labels=header.slice_labels or (),
        info=header.info,
        roi=header.roi,
        overlay=header.overlay or (),
    )
    imp.file_info = fi

    if ifds is not None:
        n_t, n_z, n_c = ifds.shape
        n_c *= stack._samples_per_page
        imp.set_dimensions(n_c, n_z, n_t)
        if n_c > 1 and image_type != COLOR_RGB and (n_z > 1 or n_t > 1):
            imp.open_as_hyperstack = True
    elif stack._samples_per_page > 1:
        imp.set_dimensions(stack._samples_per_page, n_pages // stack._samples_per_page, 1)
    if elements is not None:
        imp = readers._apply_ome_tiff_metadata(imp, *elements)
    if imp.slice_labels and len(imp.slice_labels) == stack.get_size():
        stack._slice_labels = list(imp.slice_labels)

    # Wrap multi-channel ImageJ hyperstacks into CompositeImage when appropriate.
    if not imp.composite:
        imp = opener.make_composite(imp, fi, multipage_rgb48=stack._samples_per_page > 1)
    return _attach_virtual_methods(imp, stack)


# --------------------------------------------------------------------------
# Lazy HDF5 / Imaris (.h5 / .hdf5 / .ims) VirtualStack
# --------------------------------------------------------------------------
class _H5HandleState:
    """Shared HDF5 file handle and bounded LRU plane cache across shallow copies."""

    def __init__(
        self,
        path: pathlib.Path,
        h5f: Any,
        cache_size: int,
    ) -> None:
        self.path = path
        self.h5f = h5f
        self.cache_size = max(0, int(cache_size))
        self.cache: collections.OrderedDict[int, np.ndarray] = collections.OrderedDict()
        self.cache_hits = 0
        self.cache_misses = 0
        self.closed = False
        self.lock = threading.RLock()

    def ensure_open(self) -> Any:
        with self.lock:
            if self.closed or self.h5f is None:
                raise ValueError(f"H5VirtualStack for {self.path.name!r} is closed")
            return self.h5f

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.cache.clear()
            if self.h5f is not None:
                try:
                    self.h5f.close()
                finally:
                    self.h5f = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def _infer_h5_image_type(dtype: np.dtype, *, is_rgb: bool) -> int:
    if is_rgb:
        return COLOR_RGB
    dt = np.dtype(dtype)
    if dt in (np.dtype(np.uint8), np.dtype(np.bool_)):
        return GRAY8
    if dt == np.dtype(np.uint16):
        return GRAY16
    return GRAY32


def _resolve_h5_axis_layout(
    raw_shape: tuple[int, ...],
    axes_str: str | None,
) -> tuple[int, int, int, int, int, bool, dict[str, int], bool]:
    """Resolve `(n_t, n_z, n_c, height, width, is_rgb, axis_pos, swap_xy)` for an HDF5 dataset."""
    ndim = len(raw_shape)
    if axes_str is not None and len(axes_str) == ndim:
        labels = [ax.upper() for ax in axes_str]
    else:
        if ndim == 2:
            labels = ["Y", "X"]
        elif ndim == 3:
            labels = ["Y", "X", "S"] if raw_shape[-1] in (3, 4) else ["Z", "Y", "X"]
        elif ndim == 4:
            labels = ["Z", "Y", "X", "S"] if raw_shape[-1] in (3, 4) else ["Z", "C", "Y", "X"]
        elif ndim == 5:
            labels = ["T", "Z", "C", "Y", "X"]
        else:
            raise ValueError(f"Unsupported HDF5 dataset rank {ndim} for shape {raw_shape}")

    axis_pos: dict[str, int] = {}
    for idx_ax, (lbl, dim) in enumerate(zip(labels, raw_shape, strict=True)):
        if lbl in ("T", "Z", "C", "Y", "X", "S"):
            if lbl == "S" and dim not in (3, 4):
                if "C" not in axis_pos:
                    axis_pos["C"] = idx_ax
                    continue
                if dim == 1:
                    continue
                raise ValueError(f"Unsupported sample axis size {dim} in HDF5 shape {raw_shape}")
            if lbl in axis_pos:
                if dim == 1:
                    continue
                raise ValueError(f"Duplicate axis {lbl!r} in HDF5 axes {axes_str!r}")
            axis_pos[lbl] = idx_ax
        elif dim != 1:
            raise ValueError(
                f"Unsupported HDF5 axis {lbl!r} of size {dim} in {axes_str!r} for shape {raw_shape}"
            )

    if "Y" not in axis_pos or "X" not in axis_pos:
        raise ValueError(f"HDF5 dataset axes {labels!r} missing spatial Y/X axes")

    n_t = int(raw_shape[axis_pos["T"]]) if "T" in axis_pos else 1
    n_z = int(raw_shape[axis_pos["Z"]]) if "Z" in axis_pos else 1
    n_c = int(raw_shape[axis_pos["C"]]) if "C" in axis_pos else 1
    height = int(raw_shape[axis_pos["Y"]])
    width = int(raw_shape[axis_pos["X"]])
    is_rgb = "S" in axis_pos
    swap_xy = axis_pos["X"] < axis_pos["Y"]
    return n_t, n_z, n_c, height, width, is_rgb, axis_pos, swap_xy


class H5VirtualStack(VirtualStack):
    """Lazy slice-on-demand `VirtualStack` backed by an open `h5py.File` with a bounded LRU cache."""

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        h5f: Any,
        width: int,
        height: int,
        dims: tuple[int, int, int],
        image_type: int,
        cache_size: int = 4,
        imaris_layout: tuple[str, list[str], list[str], int, int, int] | None = None,
        dataset_layout: tuple[str, tuple[int, ...], dict[str, int], bool] | None = None,
        slice_labels: list[str | None] | None = None,
    ) -> None:
        resolved = pathlib.Path(path).resolve()
        n_t, n_z, n_c = (max(1, int(dims[0])), max(1, int(dims[1])), max(1, int(dims[2])))
        total = n_t * n_z * n_c
        super().__init__(int(width), int(height))
        self.path = str(resolved.parent)
        self._file_name = resolved.name
        self.n_slices = total
        self.n_images = total
        self.image_type: int | None = int(image_type)
        self._derived_type: int | None = int(image_type)
        self._dims: tuple[int, int, int] | None = (n_t, n_z, n_c)
        self._imaris_layout = imaris_layout
        self._dataset_layout = dataset_layout
        self._slice_labels: list[str | None] = (
            list(slice_labels)
            if slice_labels is not None and len(slice_labels) == total
            else [None] * total
        )
        self._state = _H5HandleState(resolved, h5f, cache_size=cache_size)
        self.set_bit_depth(BIT_DEPTH[int(image_type)])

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
    def cache_hits(self) -> int:
        return self._state.cache_hits

    @property
    def cache_misses(self) -> int:
        return self._state.cache_misses

    @property
    def closed(self) -> bool:
        return self._state.closed

    def cached_slices(self) -> tuple[int, ...]:
        """Return currently cached 1-based slice indices in LRU-to-MRU order."""
        with self._state.lock:
            return tuple(self._state.cache.keys())

    def clear_cache(self) -> None:
        with self._state.lock:
            self._state.cache.clear()

    def close(self) -> None:
        self._state.close()

    def __enter__(self) -> H5VirtualStack:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def get_width(self) -> int:
        return self.width

    def get_height(self) -> int:
        return self.height

    def size(self) -> int:
        return self.get_size()

    def get_size(self) -> int:
        return int(self.n_slices)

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

    def _read_plane_index(self, slice_index_1: int) -> np.ndarray:
        with self._state.lock:
            if self._state.cache_size > 0 and slice_index_1 in self._state.cache:
                self._state.cache.move_to_end(slice_index_1)
                self._state.cache_hits += 1
                return self._state.cache[slice_index_1]

            self._state.cache_misses += 1
            h5f = self._state.ensure_open()
            assert self._dims is not None
            _n_t, n_z, n_c = self._dims
            idx0 = slice_index_1 - 1
            c = idx0 % n_c
            rem = idx0 // n_c
            z = rem % n_z
            t = rem // n_z

            if self._imaris_layout is not None:
                lvl_key, tp_keys, ch_keys, _eff_z, eff_y, eff_x = self._imaris_layout
                ds = h5f["DataSet"][lvl_key][tp_keys[t]][ch_keys[c]]["Data"]
                if len(ds.shape) == 2:
                    raw = np.asarray(ds[:eff_y, :eff_x])
                else:
                    raw = np.asarray(ds[z, :eff_y, :eff_x])
            else:
                assert self._dataset_layout is not None
                ds_path, raw_shape, axis_pos, swap_xy = self._dataset_layout
                ds = h5f[ds_path]
                slicer: list[Any] = [0] * len(raw_shape)
                slicer[axis_pos["Y"]] = slice(None)
                slicer[axis_pos["X"]] = slice(None)
                if "S" in axis_pos:
                    slicer[axis_pos["S"]] = slice(None)
                if "T" in axis_pos:
                    slicer[axis_pos["T"]] = t
                if "Z" in axis_pos:
                    slicer[axis_pos["Z"]] = z
                if "C" in axis_pos:
                    slicer[axis_pos["C"]] = c
                raw = np.asarray(ds[tuple(slicer)])
                if "S" in axis_pos:
                    # Ensure sample axis is last `(H, W, S)` and spatial axes are `(Y, X)`.
                    kept_axes = sorted(
                        [
                            (axis_pos["Y"], "Y"),
                            (axis_pos["X"], "X"),
                            (axis_pos["S"], "S"),
                        ]
                    )
                    order_map = [ax_name for _, ax_name in kept_axes]
                    perm = [order_map.index("Y"), order_map.index("X"), order_map.index("S")]
                    if perm != [0, 1, 2]:
                        raw = np.transpose(raw, perm)
                elif swap_xy and raw.ndim == 2:
                    raw = raw.T

            plane_arr = _coerce_page_to_plane_array(raw, self.image_type_tag, self.height, self.width)
            if self._state.cache_size > 0:
                self._state.cache[slice_index_1] = plane_arr
                self._state.cache.move_to_end(slice_index_1)
                while len(self._state.cache) > self._state.cache_size:
                    self._state.cache.popitem(last=False)
            return plane_arr

    def get_processor(self, n: int) -> Plane:
        n_translated = self.translate(int(n))
        size = self.get_size()
        if n_translated < 1 or n_translated > size:
            raise ValueError(f"Argument out of range: {n_translated}")
        pixels = self._read_plane_index(n_translated)
        return Plane(pixels, self.image_type_tag, c_table=self.c_table)

    def get_pixels(self, n: int) -> np.ndarray:
        return self.get_processor(n).pixels


def open_virtual_hdf5(
    path: str | os.PathLike[str],
    *,
    cache_size: int = 4,
    level: int = 0,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open an Imaris (`.ims`) or generic HDF5 (`.h5`/`.hdf5`) file lazily as an `H5VirtualStack`."""
    resolved = pathlib.Path(path).resolve()
    if not resolved.exists() or resolved.is_dir():
        raise FileNotFoundError(f"HDF5 file not found: {path}")

    lower = resolved.name.lower()
    ext = ".ims" if lower.endswith(".ims") else ".h5"
    if isinstance(level, (bool, np.bool_)) or not isinstance(level, (int, np.integer)):
        raise ValueError(f"level must be a non-negative integer; got {level!r}")
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")
    selected = readers._resolve_scene_arg(scene, position)

    h5py = readers._import_h5py(ext)
    h5f = h5py.File(str(resolved), "r")
    try:
        if readers._is_imaris_h5(h5f):
            ds_group = h5f["DataSet"]
            levels = readers._sorted_indexed_children(ds_group, "ResolutionLevel")
            if level_int >= len(levels):
                raise ValueError(
                    f"level={level_int} is out of range for Imaris file {resolved.name!r} "
                    f"(file has {len(levels)} resolution level(s))"
                )
            _, lvl0_key = levels[0]
            _n_t0, n_c0, raw0_zyx, _dt0, _tp0, _ch0 = readers._imaris_level_dims(
                ds_group[lvl0_key], 0, (None, None, None)
            )
            pixel_sizes, unit, channel_names, channel_rgbs, declared_zyx = (
                readers._imaris_info_calibration(h5f, n_c0, raw0_zyx)
            )
            _, _, base_zyx, _, _, _ = readers._imaris_level_dims(
                ds_group[lvl0_key], 0, declared_zyx
            )
            scenes = [{"index": 0, "id": "0", "name": resolved.name}]
            if selected is not None:
                readers._select_scene_index(scenes, selected)

            lvl_num, lvl_key = levels[level_int]
            lvl_group = ds_group[lvl_key]
            n_t, n_c, (eff_z, eff_y, eff_x), dtype, tp_keys, ch_keys = readers._imaris_level_dims(
                lvl_group, lvl_num, declared_zyx
            )
            if level_int > 0 and pixel_sizes is not None:
                px, py, pz = pixel_sizes
                if px is not None and eff_x > 0:
                    px = px * (base_zyx[2] / eff_x)
                if py is not None and eff_y > 0:
                    py = py * (base_zyx[1] / eff_y)
                if pz is not None and eff_z > 0:
                    pz = pz * (base_zyx[0] / eff_z)
                pixel_sizes = (px, py, pz)

            image_type = _infer_h5_image_type(dtype, is_rgb=False)
            stack = H5VirtualStack(
                resolved,
                h5f=h5f,
                width=eff_x,
                height=eff_y,
                dims=(n_t, eff_z, n_c),
                image_type=image_type,
                cache_size=cache_size,
                imaris_layout=(lvl_key, tp_keys, ch_keys, eff_z, eff_y, eff_x),
            )
            luts = [grayscale() for _ in range(max(1, n_c))]
            imp: ImagePlus = VirtualImagePlus(
                resolved.name,
                stack,
                image_type=image_type,
                luts=luts,
            )
            imp.set_dimensions(n_c, eff_z, n_t)
            if n_c > 1 and (eff_z > 1 or n_t > 1):
                imp.open_as_hyperstack = True
            if image_type in (GRAY16, GRAY32):
                opener.set_open_display_range(imp)
            if pixel_sizes is not None:
                px, py, pz = pixel_sizes
                cal = imp.calibration
                if px is not None and px > 0.0:
                    cal.pixel_width = float(px)
                if py is not None and py > 0.0:
                    cal.pixel_height = float(py)
                elif px is not None and px > 0.0:
                    cal.pixel_height = float(px)
                if pz is not None and pz > 0.0:
                    cal.pixel_depth = float(pz)
                cal.set_unit(readers._normalize_unit(unit or "µm"))
            if channel_names:
                readers._apply_channel_names(imp, channel_names)
                if imp.slice_labels and len(imp.slice_labels) == stack.get_size():
                    stack._slice_labels = list(imp.slice_labels)
            imp.file_info = FileInfo(
                directory=add_separator(str(resolved.parent)),
                file_name=resolved.name,
                file_format=opener.FORMAT_UNKNOWN,
                width=eff_x,
                height=eff_y,
                n_images=stack.get_size(),
            )
            if any(rgb is not None for rgb in channel_rgbs[: imp.n_channels]):
                from pyfiji.ij1 import composite_image

                if n_c == 1 and channel_rgbs[0] is not None:
                    lut = composite_image.lut_from_color(channel_rgbs[0])
                    lut.min, lut.max = imp.luts[0].min, imp.luts[0].max
                    imp.luts = [lut]
                    imp._color_model = Lut(lut.palette.copy(), min=lut.min, max=lut.max)
                elif n_c > 1:
                    if not imp.composite:
                        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
                    for c_i in range(n_c):
                        rgb = channel_rgbs[c_i] if c_i < len(channel_rgbs) else None
                        if rgb is not None:
                            lut = composite_image.lut_from_color(rgb)
                            lut.min, lut.max = imp.luts[c_i].min, imp.luts[c_i].max
                            imp.luts[c_i] = lut
                    imp.custom_luts = True
            return _attach_virtual_methods(imp, stack)

        datasets = readers._h5_discover_datasets(h5f)
        if not datasets:
            raise ValueError(f"{resolved.name}: HDF5 file contains no readable numeric image datasets")
        if level_int != 0:
            raise ValueError(
                f"level={level_int} is only supported for pyramidal Imaris (.ims) HDF5 files; got {resolved.name!r}"
            )
        scenes = [
            {"index": i, "id": ds_path, "name": ds_path}
            for i, (ds_path, _ds) in enumerate(datasets)
        ]
        idx = 0 if selected is None else readers._select_scene_index(scenes, selected)
        ds_path, ds = datasets[idx]
        axes_str, pixel_sizes, unit, channel_names = readers._extract_h5_dataset_meta(ds, h5f)
        raw_shape = tuple(int(d) for d in ds.shape)
        n_t, n_z, n_c, height, width, is_rgb, axis_pos, swap_xy = _resolve_h5_axis_layout(
            raw_shape, axes_str
        )
        image_type = _infer_h5_image_type(np.dtype(ds.dtype), is_rgb=is_rgb)
        stack = H5VirtualStack(
            resolved,
            h5f=h5f,
            width=width,
            height=height,
            dims=(n_t, n_z, n_c),
            image_type=image_type,
            cache_size=cache_size,
            dataset_layout=(ds_path, raw_shape, axis_pos, swap_xy),
        )
        luts = [grayscale() for _ in range(max(1, n_c))]
        imp = VirtualImagePlus(
            resolved.name,
            stack,
            image_type=image_type,
            luts=luts,
        )
        imp.set_dimensions(n_c, n_z, n_t)
        if n_c > 1 and image_type != COLOR_RGB and (n_z > 1 or n_t > 1):
            imp.open_as_hyperstack = True
        if image_type in (GRAY16, GRAY32):
            opener.set_open_display_range(imp)
        if pixel_sizes is not None:
            px, py, pz = pixel_sizes
            cal = imp.calibration
            if px is not None and px > 0.0:
                cal.pixel_width = float(px)
            if py is not None and py > 0.0:
                cal.pixel_height = float(py)
            elif px is not None and px > 0.0:
                cal.pixel_height = float(px)
            if pz is not None and pz > 0.0:
                cal.pixel_depth = float(pz)
            cal.set_unit(readers._normalize_unit(unit or "µm"))
        if channel_names:
            readers._apply_channel_names(imp, channel_names)
            if imp.slice_labels and len(imp.slice_labels) == stack.get_size():
                stack._slice_labels = list(imp.slice_labels)
        imp.set_prop("Scene.Name", ds_path)
        imp.file_info = FileInfo(
            directory=add_separator(str(resolved.parent)),
            file_name=resolved.name,
            file_format=opener.FORMAT_UNKNOWN,
            width=width,
            height=height,
            n_images=stack.get_size(),
        )
        return _attach_virtual_methods(imp, stack)
    except Exception:
        try:
            h5f.close()
        except Exception:
            pass
        raise
