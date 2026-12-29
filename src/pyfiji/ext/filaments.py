"""NOT A TRANSCRIPTION — cleanroom Layer-B vesselness/ridge enhancement, skeleton graph analysis, and filament tracing.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `hessian_eigenvalues_2d`: 2D separable Gaussian second derivatives (scaled by `sigma^2`)
    and exact closed-form 2x2 symmetric eigenvalues sorted by `|l1| <= |l2|`.
  * `hessian_eigenvalues_3d`: 3D separable Gaussian second derivatives and exact vectorized
    trigonometric 3x3 symmetric eigenvalues sorted by `|l1| <= |l2| <= |l3|`.
  * `frangi_vesselness`: multi-scale 2D and 3D Frangi vesselness filter over `sigmas`,
    supporting `np.ndarray` and `ImagePlus` (preserving calibration and metadata).
  * `tubeness_filter`: Fiji Tubeness response in 2D and 3D, supporting `np.ndarray` and
    `ImagePlus`.
  * `skeletonize_2d`: pure-NumPy vectorized Zhang-Suen thinning with connectivity-preserving
    staircase corner cleanup returning a 1-pixel-thin 8-connected boolean skeleton.
  * `SkeletonBranch`, `SkeletonGraph`, `analyze_skeleton`, `skeleton_to_results_table`:
    8-connected skeleton topology, branch tracing, geodesic/Euclidean lengths, tortuosity,
    isolated loop detection, and ImageJ `ResultsTable` export.
  * `trace_filament`: pure-Python `heapq` 8-connected Dijkstra shortest-path tracer over a
    ridge/intensity cost map.
"""
from __future__ import annotations

import heapq
import itertools
import math
import os
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from pyfiji.ext._common import (
    copy_image_metadata as _copy_image_metadata_common,
    unpack_rgb_luminance as _unpack_rgb_luminance,
)
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "SWCNode",
    "SWCReconstruction",
    "SkeletonBranch",
    "SkeletonGraph",
    "analyze_skeleton",
    "frangi_vesselness",
    "hessian_eigenvalues_2d",
    "hessian_eigenvalues_3d",
    "read_swc",
    "skeleton_to_results_table",
    "skeletonize_2d",
    "skeletonize_3d",
    "trace_filament",
    "tubeness_filter",
    "write_swc",
]

_EPS = 1e-12
_SQRT2 = math.sqrt(2.0)
_NBR8_OFFSETS: tuple[tuple[int, int], ...] = (
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, -1),
    (0, 1),
    (1, -1),
    (1, 0),
    (1, 1),
)
_NBR26_OFFSETS: tuple[tuple[int, int, int], ...] = tuple(
    (dz, dy, dx)
    for dz in (-1, 0, 1)
    for dy in (-1, 0, 1)
    for dx in (-1, 0, 1)
    if (dz, dy, dx) != (0, 0, 0)
)


def _build_lee_euler_lut() -> tuple[int, ...]:
    """Derive exact 128-entry Lee (1994) 26-connected octree `8 * delta_chi` LUT."""
    corners = [(dx, dy, dz) for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
    faces_2 = [
        (i, j)
        for i in range(8)
        for j in range(i + 1, 8)
        if sum(a != b for a, b in zip(corners[i], corners[j], strict=False)) == 1
    ]
    quads_4 = [
        [i for i in range(8) if corners[i][axis] == val]
        for axis in range(3)
        for val in (0, 1)
    ]

    def _chi8(occ: set[int]) -> int:
        if not occ:
            return 0
        f1 = sum(1 for q in quads_4 if any(i in occ for i in q))
        f2 = sum(1 for i, j in faces_2 if (i in occ or j in occ))
        return 8 - 4 * f1 + 2 * f2 - len(occ)

    lut: list[int] = []
    for mask in range(128):
        without = {k + 1 for k in range(7) if (mask >> k) & 1}
        lut.append(_chi8(without | {0}) - _chi8(without))
    return tuple(lut)


_LEE_EULER_LUT: tuple[int, ...] = _build_lee_euler_lut()
_LEE_EULER_LUT_ARR: np.ndarray = np.asarray(_LEE_EULER_LUT, dtype=np.int16)

# Precompute 26-neighbor adjacency bitmasks within the 3x3x3 neighborhood (excluding center).
_NBR26_ADJ_MASKS: tuple[int, ...] = tuple(
    sum(
        1 << j
        for j, (dz2, dy2, dx2) in enumerate(_NBR26_OFFSETS)
        if i != j and abs(dz1 - dz2) <= 1 and abs(dy1 - dy2) <= 1 and abs(dx1 - dx2) <= 1
    )
    for i, (dz1, dy1, dx1) in enumerate(_NBR26_OFFSETS)
)

# For each of the 8 octants (sz, sy, sx) in {-1,+1}^3, bit indices 0..6 correspond to
# corners (0,0,sx), (0,sy,0), (0,sy,sx), (sz,0,0), (sz,0,sx), (sz,sy,0), (sz,sy,sx).
_OCTANT_OFFSETS: tuple[tuple[tuple[int, int, int], ...], ...] = tuple(
    (
        (0, 0, sx),
        (0, sy, 0),
        (0, sy, sx),
        (sz, 0, 0),
        (sz, 0, sx),
        (sz, sy, 0),
        (sz, sy, sx),
    )
    for sz in (-1, 1)
    for sy in (-1, 1)
    for sx in (-1, 1)
)


@dataclass
class SkeletonBranch:
    """Single branch segment between two skeleton nodes (or a closed loop)."""

    start: tuple[int, ...]
    end: tuple[int, ...]
    path: list[tuple[int, ...]]
    geodesic_length: float
    euclidean_length: float
    tortuosity: float
    is_loop: bool = False


@dataclass
class SkeletonGraph:
    """Topological and geometric summary of a 2D (8-connected) or 3D (26-connected) skeleton."""

    branches: list[SkeletonBranch]
    n_branches: int
    n_endpoints: int
    n_junctions: int
    n_trees: int
    total_length: float
    endpoints: list[tuple[int, ...]]
    junctions: list[tuple[int, ...]]


@dataclass
class SWCNode:
    """Single sample row in a standard 7-column neuromorphology `.swc` file."""

    sample_id: int
    structure_type: int
    x: float
    y: float
    z: float
    radius: float
    parent: int


@dataclass
class SWCReconstruction:
    """Parsed or constructed `.swc` neuromorphology tree/forest."""

    nodes: list[SWCNode]
    header: list[str] = field(default_factory=list)

    @property
    def n_nodes(self) -> int:
        return len(self.nodes)

    @property
    def roots(self) -> list[SWCNode]:
        return [n for n in self.nodes if n.parent == -1]

    def total_length(self) -> float:
        """Sum of 3D Euclidean parent-child edge lengths across all trees."""
        by_id = {n.sample_id: n for n in self.nodes}
        total = 0.0
        for node in self.nodes:
            if node.parent != -1 and node.parent in by_id:
                p = by_id[node.parent]
                total += math.sqrt(
                    (node.x - p.x) ** 2 + (node.y - p.y) ** 2 + (node.z - p.z) ** 2
                )
        return total

    def bounding_box(self) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """Return `((min_x, min_y, min_z), (max_x, max_y, max_z))` across all nodes."""
        if not self.nodes:
            raise ValueError("SWCReconstruction has no nodes")
        xs = [n.x for n in self.nodes]
        ys = [n.y for n in self.nodes]
        zs = [n.z for n in self.nodes]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def validate(self) -> None:
        """Validate sample ID uniqueness, finite coordinates, non-negative radii, and acyclicity."""
        seen: dict[int, SWCNode] = {}
        for node in self.nodes:
            if node.sample_id in seen:
                raise ValueError(f"Duplicate SWC sample_id {node.sample_id}")
            if node.sample_id < 1:
                raise ValueError(f"SWC sample_id must be >= 1; got {node.sample_id}")
            if not (
                math.isfinite(node.x)
                and math.isfinite(node.y)
                and math.isfinite(node.z)
                and math.isfinite(node.radius)
            ):
                raise ValueError(f"Non-finite SWC values at sample_id {node.sample_id}")
            if node.radius < 0.0:
                raise ValueError(
                    f"Negative SWC radius {node.radius} at sample_id {node.sample_id}"
                )
            if node.parent == node.sample_id:
                raise ValueError(f"Self-parenting SWC node {node.sample_id}")
            seen[node.sample_id] = node

        for node in self.nodes:
            if node.parent != -1 and node.parent not in seen:
                raise ValueError(
                    f"SWC node {node.sample_id} references missing parent {node.parent}"
                )

        # Cycle check via 3-color traversal (0=unvisited, 1=visiting, 2=done).
        state: dict[int, int] = {}
        for sid in seen:
            if state.get(sid, 0) != 0:
                continue
            trail: list[int] = []
            cur = sid
            while cur != -1:
                st = state.get(cur, 0)
                if st == 1:
                    raise ValueError(f"Cycle detected in SWC parent chain at node {cur}")
                if st == 2:
                    break
                state[cur] = 1
                trail.append(cur)
                cur = seen[cur].parent
            for t in trail:
                state[t] = 2

    def to_skeleton_mask(
        self,
        shape: tuple[int, int, int],
        *,
        voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ) -> np.ndarray:
        """Rasterize all SWC nodes and parent-child segments into a `(Z, Y, X)` boolean mask."""
        nz, ny, nx = (int(shape[0]), int(shape[1]), int(shape[2]))
        if nz <= 0 or ny <= 0 or nx <= 0:
            raise ValueError(f"shape must be positive; got {shape!r}")
        dz, dy, dx = _normalize_voxel_size(voxel_size)
        mask = np.zeros((nz, ny, nx), dtype=bool)
        by_id = {n.sample_id: n for n in self.nodes}

        def _to_vox(n: SWCNode) -> tuple[int, int, int]:
            return (int(round(n.z / dz)), int(round(n.y / dy)), int(round(n.x / dx)))

        for node in self.nodes:
            vz, vy, vx = _to_vox(node)
            if 0 <= vz < nz and 0 <= vy < ny and 0 <= vx < nx:
                mask[vz, vy, vx] = True
            if node.parent != -1 and node.parent in by_id:
                pz, py, px = _to_vox(by_id[node.parent])
                steps = max(abs(vz - pz), abs(vy - py), abs(vx - px))
                if steps > 0:
                    for s in range(steps + 1):
                        t = s / float(steps)
                        cz = int(round(pz + (vz - pz) * t))
                        cy = int(round(py + (vy - py) * t))
                        cx = int(round(px + (vx - px) * t))
                        if 0 <= cz < nz and 0 <= cy < ny and 0 <= cx < nx:
                            mask[cz, cy, cx] = True
        return mask


def _validate_positive_sigma(sigma: float, name: str = "sigma") -> float:
    """Validate that `sigma` is a finite strictly positive float."""
    val = float(sigma)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {sigma!r}")
    return val


def _normalize_sigmas(sigmas: float | Sequence[float]) -> tuple[float, ...]:
    """Validate `sigmas` scalar or non-empty sequence into a tuple of positive floats."""
    if isinstance(sigmas, (int, float, np.number)):
        return (_validate_positive_sigma(float(sigmas), "sigmas"),)
    seq = tuple(_validate_positive_sigma(float(s), "sigmas") for s in sigmas)
    if not seq:
        raise ValueError("sigmas must be non-empty")
    return seq


def _gaussian_kernels_1d(
    sigma: float,
    truncate: float = 5.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build 1D Gaussian smoothing `g0`, first-derivative `g1`, and second-derivative `g2` kernels.

    Kernels are designed for correlation (`sum_k f[i + k] * w[k]`):
      * `sum(g0) == 1`
      * `g1` is antisymmetric with `sum(x * g1) == 1` so `f(x)=x` yields `+1`
      * `g2` has zero sum (`sum(g2) == 0`) and `sum(0.5 * x^2 * g2) == 1` so constants yield `0`
        and quadratics yield exact second derivatives across all `sigma`.
    """
    radius = max(1, int(math.ceil(truncate * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    s2 = sigma * sigma
    g0 = np.exp(-0.5 * (x * x) / s2)
    g0 /= float(np.sum(g0))
    # For correlation sum_k f[i + k] * g1[k], +k/s^2 * g0 produces +df/dx.
    g1 = (x / s2) * g0
    d1 = float(np.sum(x * g1))
    if d1 > 0.0:
        g1 /= d1
    g2 = ((x * x - s2) / (s2 * s2)) * g0
    # Remove truncation residual DC offset so constant backgrounds give exact 0.
    g2 = g2 - float(np.sum(g2)) * g0
    d2 = float(np.sum(0.5 * x * x * g2))
    if d2 > 0.0:
        g2 /= d2
    return g0, g1, g2


def _convolve_1d_axis(
    arr: np.ndarray,
    kernel: np.ndarray,
    axis: int,
) -> np.ndarray:
    """Apply 1D correlation kernel along `axis` with reflect (or edge for size 1) padding."""
    k = np.asarray(kernel, dtype=np.float64)
    radius = (k.size - 1) // 2
    if radius == 0:
        return arr * float(k[0])

    pad_widths = [(0, 0)] * arr.ndim
    pad_widths[axis] = (radius, radius)
    mode: Any = "edge" if arr.shape[axis] <= 1 else "reflect"
    padded = np.pad(arr, pad_widths, mode=mode)

    dim_len = arr.shape[axis]
    out = np.zeros_like(arr, dtype=np.float64)
    sl = [slice(None)] * arr.ndim
    for offset in range(k.size):
        weight = float(k[offset])
        if weight == 0.0:
            continue
        sl[axis] = slice(offset, offset + dim_len)
        out += weight * padded[tuple(sl)]
    return out


def _hessian_2d_components(
    image: np.ndarray,
    sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute scale-normalized (`sigma^2`) 2D Hessian components `(Hyy, Hyx, Hxx)`."""
    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError(f"Expected 2-D image; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Image cannot be empty; got shape {arr.shape}")
    s = _validate_positive_sigma(sigma)

    g0, g1, g2 = _gaussian_kernels_1d(s)
    s2 = s * s

    # Hyy = sigma^2 * d^2/dy^2 (G * I)
    hyy = _convolve_1d_axis(_convolve_1d_axis(arr, g0, axis=1), g2, axis=0) * s2
    # Hxx = sigma^2 * d^2/dx^2 (G * I)
    hxx = _convolve_1d_axis(_convolve_1d_axis(arr, g2, axis=1), g0, axis=0) * s2
    # Hyx = sigma^2 * d^2/(dy dx) (G * I)
    hyx = _convolve_1d_axis(_convolve_1d_axis(arr, g1, axis=1), g1, axis=0) * s2
    return hyy, hyx, hxx


def _eigvals_2x2_sym(
    hyy: np.ndarray,
    hyx: np.ndarray,
    hxx: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Solve exact closed-form 2x2 symmetric eigenvalues sorted by `|l1| <= |l2|`."""
    trace = hyy + hxx
    diff = hyy - hxx
    disc = np.sqrt(diff * diff + 4.0 * hyx * hyx)
    mu1 = 0.5 * (trace + disc)
    mu2 = 0.5 * (trace - disc)
    swap = np.abs(mu1) > np.abs(mu2)
    l1 = np.where(swap, mu2, mu1)
    l2 = np.where(swap, mu1, mu2)
    return l1, l2


def hessian_eigenvalues_2d(
    image: np.ndarray,
    sigma: float = 1.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute 2D Gaussian-smoothed Hessian eigenvalues `(l1, l2)` sorted by `|l1| <= |l2|`.

    Second partial derivatives (`Hyy, Hyx, Hxx`) are scaled by `sigma^2`.
    """
    hyy, hyx, hxx = _hessian_2d_components(image, sigma)
    return _eigvals_2x2_sym(hyy, hyx, hxx)


def _hessian_3d_components(
    volume: np.ndarray,
    sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute scale-normalized (`sigma^2`) 3D Hessian `(Hzz, Hyy, Hxx, Hzy, Hzx, Hyx)`."""
    arr = np.asarray(volume, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"Expected 3-D volume; got shape {arr.shape}")
    if 0 in arr.shape:
        raise ValueError(f"Volume cannot be empty; got shape {arr.shape}")
    s = _validate_positive_sigma(sigma)

    g0, g1, g2 = _gaussian_kernels_1d(s)
    s2 = s * s

    # Smooth along X once with g0 for components that do not differentiate X, and with g1/g2 otherwise.
    sm_x = _convolve_1d_axis(arr, g0, axis=2)
    d1_x = _convolve_1d_axis(arr, g1, axis=2)
    d2_x = _convolve_1d_axis(arr, g2, axis=2)

    hzz = _convolve_1d_axis(_convolve_1d_axis(sm_x, g0, axis=1), g2, axis=0) * s2
    hyy = _convolve_1d_axis(_convolve_1d_axis(sm_x, g2, axis=1), g0, axis=0) * s2
    hxx = _convolve_1d_axis(_convolve_1d_axis(d2_x, g0, axis=1), g0, axis=0) * s2

    hzy = _convolve_1d_axis(_convolve_1d_axis(sm_x, g1, axis=1), g1, axis=0) * s2
    hzx = _convolve_1d_axis(_convolve_1d_axis(d1_x, g0, axis=1), g1, axis=0) * s2
    hyx = _convolve_1d_axis(_convolve_1d_axis(d1_x, g1, axis=1), g0, axis=0) * s2

    return hzz, hyy, hxx, hzy, hzx, hyx


def _eigvals_3x3_sym(
    a00: np.ndarray,
    a11: np.ndarray,
    a22: np.ndarray,
    a01: np.ndarray,
    a02: np.ndarray,
    a12: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized exact trigonometric 3x3 symmetric eigensolver sorted by `|l1| <= |l2| <= |l3|`."""
    p1 = a01 * a01 + a02 * a02 + a12 * a12
    diag_scale = a00 * a00 + a11 * a11 + a22 * a22
    is_diag = p1 <= 1e-30 * np.maximum(diag_scale, 1.0)

    q = (a00 + a11 + a22) / 3.0
    b00 = a00 - q
    b11 = a11 - q
    b22 = a22 - q
    p2 = b00 * b00 + b11 * b11 + b22 * b22 + 2.0 * p1
    p = np.sqrt(np.maximum(p2 / 6.0, 0.0))

    p_safe = np.where(p > 0.0, p, 1.0)
    inv_p = 1.0 / p_safe
    c00 = b00 * inv_p
    c11 = b11 * inv_p
    c22 = b22 * inv_p
    c01 = a01 * inv_p
    c02 = a02 * inv_p
    c12 = a12 * inv_p

    det_b = (
        c00 * (c11 * c22 - c12 * c12)
        - c01 * (c01 * c22 - c12 * c02)
        + c02 * (c01 * c12 - c11 * c02)
    )
    r = np.clip(0.5 * det_b, -1.0, 1.0)
    phi = np.arccos(r) / 3.0

    eig1 = q + 2.0 * p * np.cos(phi)
    eig3 = q + 2.0 * p * np.cos(phi + (2.0 * math.pi / 3.0))
    eig2 = 3.0 * q - eig1 - eig3

    # Exact diagonal fallback avoids trigonometric rounding on diagonal matrices.
    e0 = np.where(is_diag, a00, eig1)
    e1 = np.where(is_diag, a11, eig2)
    e2 = np.where(is_diag, a22, eig3)

    # 3-element sorting network by absolute magnitude: (0,1), (1,2), (0,1).
    s01 = np.abs(e0) > np.abs(e1)
    e0, e1 = np.where(s01, e1, e0), np.where(s01, e0, e1)
    s12 = np.abs(e1) > np.abs(e2)
    e1, e2 = np.where(s12, e2, e1), np.where(s12, e1, e2)
    s01_2 = np.abs(e0) > np.abs(e1)
    e0, e1 = np.where(s01_2, e1, e0), np.where(s01_2, e0, e1)

    return e0, e1, e2


def hessian_eigenvalues_3d(
    volume: np.ndarray,
    sigma: float = 1.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute 3D Gaussian-smoothed Hessian eigenvalues `(l1, l2, l3)` sorted by `|l1| <= |l2| <= |l3|`.

    Second partial derivatives (`Hzz, Hyy, Hxx, Hzy, Hzx, Hyx`) are scaled by `sigma^2`.
    """
    hzz, hyy, hxx, hzy, hzx, hyx = _hessian_3d_components(volume, sigma)
    return _eigvals_3x3_sym(hzz, hyy, hxx, hzy, hzx, hyx)


def _frangi_2d_array(
    arr: np.ndarray,
    *,
    sigmas: tuple[float, ...],
    beta: float,
    gamma: float | None,
    black_ridges: bool,
) -> np.ndarray:
    """Compute multi-scale 2D Frangi vesselness response on a 2D `float64` array."""
    out = np.zeros(arr.shape, dtype=np.float64)
    two_beta2 = 2.0 * beta * beta

    for s in sigmas:
        l1, l2 = hessian_eigenvalues_2d(arr, sigma=s)
        valid = (l2 > 0.0) if black_ridges else (l2 < 0.0)
        if not np.any(valid):
            continue
        fro2 = l1 * l1 + l2 * l2
        fro = np.sqrt(fro2)
        c = (0.5 * float(np.max(fro))) if gamma is None else gamma
        if c <= 0.0:
            continue

        rb = np.abs(l1) / np.maximum(np.abs(l2), _EPS)
        two_c2 = 2.0 * c * c
        resp = np.exp(-(rb * rb) / two_beta2) * (1.0 - np.exp(-fro2 / two_c2))
        resp = np.where(valid, resp, 0.0)
        np.maximum(out, resp, out=out)

    return out


def _frangi_3d_array(
    arr: np.ndarray,
    *,
    sigmas: tuple[float, ...],
    alpha: float,
    beta: float,
    gamma: float | None,
    black_ridges: bool,
) -> np.ndarray:
    """Compute multi-scale 3D Frangi vesselness response on a 3D `float64` array."""
    out = np.zeros(arr.shape, dtype=np.float64)
    two_alpha2 = 2.0 * alpha * alpha
    two_beta2 = 2.0 * beta * beta

    for s in sigmas:
        l1, l2, l3 = hessian_eigenvalues_3d(arr, sigma=s)
        valid = ((l2 > 0.0) & (l3 > 0.0)) if black_ridges else ((l2 < 0.0) & (l3 < 0.0))
        if not np.any(valid):
            continue
        fro2 = l1 * l1 + l2 * l2 + l3 * l3
        fro = np.sqrt(fro2)
        c = (0.5 * float(np.max(fro))) if gamma is None else gamma
        if c <= 0.0:
            continue

        abs_l2 = np.abs(l2)
        abs_l3 = np.abs(l3)
        ra = abs_l2 / np.maximum(abs_l3, _EPS)
        rb = np.abs(l1) / np.maximum(np.sqrt(abs_l2 * abs_l3), _EPS)
        two_c2 = 2.0 * c * c
        resp = (
            (1.0 - np.exp(-(ra * ra) / two_alpha2))
            * np.exp(-(rb * rb) / two_beta2)
            * (1.0 - np.exp(-fro2 / two_c2))
        )
        resp = np.where(valid, resp, 0.0)
        np.maximum(out, resp, out=out)

    return out


def _tubeness_2d_array(arr: np.ndarray, *, sigma: float) -> np.ndarray:
    """Compute 2D Tubeness response (`max(0, -l2 - |l1|)` where `l2 < 0`)."""
    l1, l2 = hessian_eigenvalues_2d(arr, sigma=sigma)
    valid = l2 < 0.0
    # Subtracting |l1| enforces ridge selectivity (0 at isotropic circular blobs where |l1|==|l2|,
    # and equal to -l2 on ideal 1D ridges where l1==0).
    return np.where(valid, np.maximum(0.0, -l2 - np.abs(l1)), 0.0)


def _tubeness_3d_array(arr: np.ndarray, *, sigma: float) -> np.ndarray:
    """Compute 3D Fiji Tubeness response (`sqrt(|l2 * l3|)` where `l2 < 0` and `l3 < 0`)."""
    _, l2, l3 = hessian_eigenvalues_3d(arr, sigma=sigma)
    valid = (l2 < 0.0) & (l3 < 0.0)
    return np.where(valid, np.sqrt(np.maximum(0.0, l2 * l3)), 0.0)


def _copy_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, slice labels, and properties on `dst`."""
    _copy_image_metadata_common(src, dst, copy_luts=False)


def _apply_filter_to_image_plus(
    imp: ImagePlus,
    fn_2d: Any,
    fn_3d: Any,
    title_prefix: str,
) -> ImagePlus:
    """Apply a 2D/3D spatial filter to an `ImagePlus` returning a `GRAY32` `ImagePlus`."""
    nT, nZ, nC, h, w = imp.planes.shape
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=np.float32)
    is_rgb = imp.image_type == COLOR_RGB

    for t in range(nT):
        for c in range(nC):
            if nZ == 1:
                plane = imp.planes.plane(t, 0, c)
                src = _unpack_rgb_luminance(plane) if is_rgb else np.asarray(plane, dtype=np.float64)
                out_arr[t, 0, c] = fn_2d(src).astype(np.float32)
            else:
                vol = np.stack([imp.planes.plane(t, z, c) for z in range(nZ)], axis=0)
                src = _unpack_rgb_luminance(vol) if is_rgb else np.asarray(vol, dtype=np.float64)
                out_arr[t, :, c] = fn_3d(src).astype(np.float32)

    title = f"{title_prefix}_{imp.title}" if imp.title else title_prefix
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=GRAY32)
    _copy_image_metadata(imp, out_imp)
    return out_imp


def frangi_vesselness(
    image: np.ndarray | ImagePlus,
    *,
    sigmas: float | Sequence[float] = (1.0, 2.0, 3.0),
    alpha: float = 0.5,
    beta: float = 0.5,
    gamma: float | None = None,
    black_ridges: bool = False,
) -> np.ndarray | ImagePlus:
    """Compute multi-scale 2D or 3D Frangi vesselness filter taking max response across `sigmas`.

    Accepts a 2D/3D `np.ndarray` or an `ImagePlus` (returning a matching type and preserving
    calibration and metadata on `ImagePlus`).
    """
    sigma_seq = _normalize_sigmas(sigmas)
    a_val = _validate_positive_sigma(alpha, "alpha")
    b_val = _validate_positive_sigma(beta, "beta")
    g_val = None if gamma is None else _validate_positive_sigma(gamma, "gamma")
    dark = bool(black_ridges)

    if isinstance(image, ImagePlus):
        return _apply_filter_to_image_plus(
            image,
            lambda arr2: _frangi_2d_array(
                arr2, sigmas=sigma_seq, beta=b_val, gamma=g_val, black_ridges=dark
            ),
            lambda arr3: _frangi_3d_array(
                arr3,
                sigmas=sigma_seq,
                alpha=a_val,
                beta=b_val,
                gamma=g_val,
                black_ridges=dark,
            ),
            "Frangi",
        )

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return _frangi_2d_array(
            arr, sigmas=sigma_seq, beta=b_val, gamma=g_val, black_ridges=dark
        )
    if arr.ndim == 3:
        return _frangi_3d_array(
            arr,
            sigmas=sigma_seq,
            alpha=a_val,
            beta=b_val,
            gamma=g_val,
            black_ridges=dark,
        )
    raise ValueError(f"Expected 2-D or 3-D image/volume; got shape {arr.shape}")


def tubeness_filter(
    image: np.ndarray | ImagePlus,
    *,
    sigma: float = 2.0,
) -> np.ndarray | ImagePlus:
    """Compute Fiji Tubeness response for a 2D/3D `np.ndarray` or `ImagePlus`.

    In 3D, computes `sqrt(|l2 * l3|)` where `l2 < 0` and `l3 < 0`.
    In 2D, computes ridge-selective `max(0, -l2 - |l1|)` where `l2 < 0`.
    """
    s = _validate_positive_sigma(sigma)

    if isinstance(image, ImagePlus):
        return _apply_filter_to_image_plus(
            image,
            lambda arr2: _tubeness_2d_array(arr2, sigma=s),
            lambda arr3: _tubeness_3d_array(arr3, sigma=s),
            "Tubeness",
        )

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return _tubeness_2d_array(arr, sigma=s)
    if arr.ndim == 3:
        return _tubeness_3d_array(arr, sigma=s)
    raise ValueError(f"Expected 2-D or 3-D image/volume; got shape {arr.shape}")


def _extract_2d_array(image: np.ndarray | ImagePlus, *, as_bool: bool = False) -> np.ndarray:
    """Extract a validated 2D array from `np.ndarray` or single-slice `ImagePlus`."""
    if isinstance(image, ImagePlus):
        _, nZ, _, _, _ = image.planes.shape
        if nZ != 1:
            raise ValueError(f"Expected single-slice 2-D ImagePlus; got nZ={nZ}")
        plane = image.planes.plane(0, 0, 0)
        if image.image_type == COLOR_RGB and not as_bool:
            return _unpack_rgb_luminance(plane)
        arr = np.asarray(plane)
    else:
        arr = np.asarray(image)

    if arr.ndim != 2:
        raise ValueError(f"Expected 2-D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Input cannot be empty; got shape {arr.shape}")
    if as_bool:
        return arr != 0
    return np.asarray(arr, dtype=np.float64)


def skeletonize_2d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray:
    """Thin a 2D binary mask to a 1-pixel-thin 8-connected boolean skeleton via Zhang-Suen.

    Applies vectorized Zhang-Suen two-subiteration thinning followed by a 4-phase
    checkerboard staircase-corner cleanup pass that preserves 8-connectivity, loops,
    and junction topology.
    """
    fg = _extract_2d_array(binary_mask, as_bool=True)
    if not np.any(fg):
        return fg.copy()

    img = np.pad(fg, 1, mode="constant", constant_values=False)
    interior = img[1:-1, 1:-1]

    while True:
        changed = False
        for step in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]

            nb = (
                p2.astype(np.uint8)
                + p3
                + p4
                + p5
                + p6
                + p7
                + p8
                + p9
            )
            a = (
                (~p2 & p3).astype(np.uint8)
                + (~p3 & p4)
                + (~p4 & p5)
                + (~p5 & p6)
                + (~p6 & p7)
                + (~p7 & p8)
                + (~p8 & p9)
                + (~p9 & p2)
            )
            if step == 0:
                cond = (~(p2 & p4 & p6)) & (~(p4 & p6 & p8))
            else:
                cond = (~(p2 & p4 & p8)) & (~(p2 & p6 & p8))

            remove = interior & (nb >= 2) & (nb <= 6) & (a == 1) & cond
            if np.any(remove):
                interior[remove] = False
                changed = True
        if not changed:
            break

    # Remove redundant 4-connected staircase corners in 4 disjoint checkerboard phases
    # so no two 8-adjacent pixels are ever pruned simultaneously.
    for dy_mod in (0, 1):
        for dx_mod in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]

            c_ne = p2 & p4 & (~p6) & (~p8) & (~p7)
            c_se = p4 & p6 & (~p2) & (~p8) & (~p9)
            c_sw = p6 & p8 & (~p2) & (~p4) & (~p3)
            c_nw = p8 & p2 & (~p4) & (~p6) & (~p5)
            corner = interior & (c_ne | c_se | c_sw | c_nw)

            phase = np.zeros_like(interior)
            phase[dy_mod::2, dx_mod::2] = True
            prune = corner & phase
            if np.any(prune):
                interior[prune] = False

    return img[1:-1, 1:-1].copy()


def _normalize_voxel_size(
    voxel_size: tuple[float, float, float] | Sequence[float],
) -> tuple[float, float, float]:
    """Validate a 3-element `(dz, dy, dx)` voxel-size sequence."""
    vals = tuple(float(v) for v in voxel_size)
    if len(vals) != 3:
        raise ValueError(f"voxel_size must have 3 elements (dz, dy, dx); got {voxel_size!r}")
    return (
        _validate_positive_sigma(vals[0], "voxel_size[0]"),
        _validate_positive_sigma(vals[1], "voxel_size[1]"),
        _validate_positive_sigma(vals[2], "voxel_size[2]"),
    )


def _resolve_voxel_size_3d(
    source: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
    voxel_size: tuple[float, float, float] | None = None,
) -> tuple[float, float, float]:
    """Resolve physical `(dz, dy, dx)` from explicit `voxel_size`, `ImagePlus.calibration`, or `pixel_size`."""
    if voxel_size is not None:
        return _normalize_voxel_size(voxel_size)
    if isinstance(source, ImagePlus) and source.calibration is not None:
        cal = source.calibration
        pw = float(getattr(cal, "pixel_width", 1.0) or 1.0)
        ph = float(getattr(cal, "pixel_height", 1.0) or 1.0)
        pd = float(getattr(cal, "pixel_depth", 1.0) or 1.0)
        if pw > 0.0 and ph > 0.0 and pd > 0.0 and (pw != 1.0 or ph != 1.0 or pd != 1.0):
            return (pd, ph, pw)
    ps = _validate_positive_sigma(pixel_size, "pixel_size")
    return (ps, ps, ps)


def _extract_3d_array(volume: np.ndarray | ImagePlus, *, as_bool: bool = False) -> np.ndarray:
    """Extract a validated 3D `(Z, Y, X)` array from `np.ndarray` or `ImagePlus`."""
    if isinstance(volume, ImagePlus):
        _, nZ, _, _, _ = volume.planes.shape
        stack = np.stack([volume.planes.plane(0, z, 0) for z in range(nZ)], axis=0)
        if volume.image_type == COLOR_RGB and not as_bool:
            arr = _unpack_rgb_luminance(stack)
        else:
            arr = np.asarray(stack)
    else:
        arr = np.asarray(volume)

    if arr.ndim != 3:
        raise ValueError(f"Expected 3-D volume; got shape {arr.shape}")
    if 0 in arr.shape:
        raise ValueError(f"Volume cannot be empty; got shape {arr.shape}")
    if as_bool:
        return arr != 0
    return np.asarray(arr, dtype=np.float64)


def _is_26_simple_and_euler(vol: np.ndarray, z: int, y: int, x: int) -> bool:
    """Exact Lee (1994) local check: `n26 >= 2`, `delta_chi == 0`, and 1 26-component."""
    mask = 0
    n26 = 0
    for bit, (dz, dy, dx) in enumerate(_NBR26_OFFSETS):
        if vol[z + dz, y + dy, x + dx]:
            mask |= 1 << bit
            n26 += 1
    if n26 < 2:
        return False

    # 1. Euler invariance across all 8 octants using derived 128-entry Lee LUT.
    euler = 0
    for oct_offs in _OCTANT_OFFSETS:
        idx = 0
        for b, (dz, dy, dx) in enumerate(oct_offs):
            if vol[z + dz, y + dy, x + dx]:
                idx |= 1 << b
        euler += _LEE_EULER_LUT[idx]
    if euler != 0:
        return False

    # 2. Single 26-connected foreground component in N26*(p) via bitmask BFS.
    lowest = mask & -mask
    visited = lowest
    frontier = lowest
    while frontier:
        nxt = 0
        rem = frontier
        while rem:
            lsb = rem & -rem
            rem ^= lsb
            nxt |= _NBR26_ADJ_MASKS[lsb.bit_length() - 1]
        frontier = (nxt & mask) & ~visited
        visited |= frontier
    return visited == mask


def skeletonize_3d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray:
    """Thin a 3D binary volume to a 1-voxel-thin 26-connected skeleton via Lee (1994).

    Implements the 6-subiteration directional border thinning algorithm of Lee, Kashyap,
    and Chu (CVGIP 1994), preserving 26-connectivity, endpoints, tunnels, and cavities
    using the exact octree Euler characteristic LUT and 26-simple-point condition with
    sequential in-pass re-verification.

    Accepts a 3D `(Z, Y, X)` `np.ndarray` or multi-slice `ImagePlus` and returns a boolean
    `(Z, Y, X)` skeleton mask.
    """
    fg = _extract_3d_array(binary_mask, as_bool=True)
    if not np.any(fg):
        return fg.copy()

    vol = np.pad(fg, 1, mode="constant", constant_values=False)
    interior = vol[1:-1, 1:-1, 1:-1]
    nz, ny, nx = fg.shape

    # 6 border directions: N(-y), S(+y), W(-x), E(+x), U(-z), D(+z)
    directions: tuple[tuple[slice, slice, slice], ...] = (
        (slice(1, nz + 1), slice(0, ny), slice(1, nx + 1)),      # N
        (slice(1, nz + 1), slice(2, ny + 2), slice(1, nx + 1)),  # S
        (slice(1, nz + 1), slice(1, ny + 1), slice(0, nx)),      # W
        (slice(1, nz + 1), slice(1, ny + 1), slice(2, nx + 2)),  # E
        (slice(0, nz), slice(1, ny + 1), slice(1, nx + 1)),      # U
        (slice(2, nz + 2), slice(1, ny + 1), slice(1, nx + 1)),  # D
    )

    while True:
        changed = False
        for d_sl in directions:
            border = interior & (~vol[d_sl])
            if not np.any(border):
                continue

            # Vectorized pre-filter: require >= 2 foreground 26-neighbors and Euler delta == 0.
            bz, by, bx = np.nonzero(border)
            pz = bz + 1
            py = by + 1
            px = bx + 1

            n26_vec = np.zeros(pz.size, dtype=np.uint8)
            for dz, dy, dx in _NBR26_OFFSETS:
                n26_vec += vol[pz + dz, py + dy, px + dx]
            keep = n26_vec >= 2
            if not np.any(keep):
                continue
            pz, py, px = pz[keep], py[keep], px[keep]

            euler_vec = np.zeros(pz.size, dtype=np.int16)
            for oct_offs in _OCTANT_OFFSETS:
                oidx = np.zeros(pz.size, dtype=np.int16)
                for b, (dz, dy, dx) in enumerate(oct_offs):
                    oidx |= vol[pz + dz, py + dy, px + dx].astype(np.int16) << b
                euler_vec += _LEE_EULER_LUT_ARR[oidx]
            keep2 = euler_vec == 0
            if not np.any(keep2):
                continue

            # Sequential re-verification on live `vol` (Lee 1994 §3.2) prevents simultaneous
            # deletion of adjacent border voxels from disconnecting 2-voxel-thick structures.
            for z_i, y_i, x_i in zip(
                pz[keep2].tolist(), py[keep2].tolist(), px[keep2].tolist(), strict=False
            ):
                if _is_26_simple_and_euler(vol, z_i, y_i, x_i):
                    vol[z_i, y_i, x_i] = False
                    changed = True

        if not changed:
            break

    return vol[1:-1, 1:-1, 1:-1].copy()


def _neighbors_26(
    z: int,
    y: int,
    x: int,
    sk: np.ndarray,
) -> list[tuple[int, int, int]]:
    """Return 26-connected foreground neighbors of `(z, y, x)` in deterministic order."""
    nz, ny, nx = sk.shape
    out: list[tuple[int, int, int]] = []
    for dz, dy, dx in _NBR26_OFFSETS:
        cz, cy, cx = z + dz, y + dy, x + dx
        if 0 <= cz < nz and 0 <= cy < ny and 0 <= cx < nx and bool(sk[cz, cy, cx]):
            out.append((cz, cy, cx))
    return out


def _shortest_path_in_cluster_3d(
    cluster: set[tuple[int, int, int]],
    src: tuple[int, int, int],
    dst: tuple[int, int, int],
    sk: np.ndarray,
) -> list[tuple[int, int, int]]:
    """Find shortest 26-connected path from `src` to `dst` within a 3D junction cluster."""
    if src == dst:
        return [src]
    queue: deque[list[tuple[int, int, int]]] = deque([[src]])
    visited = {src}
    while queue:
        path = queue.popleft()
        cz, cy, cx = path[-1]
        for nb in _neighbors_26(cz, cy, cx, sk):
            if nb in cluster and nb not in visited:
                if nb == dst:
                    return [*path, nb]
                visited.add(nb)
                queue.append([*path, nb])
    return [src, dst]


def _build_branch_3d(
    path: list[tuple[int, int, int]],
    voxel_size: tuple[float, float, float],
    *,
    is_loop: bool,
) -> SkeletonBranch:
    """Construct a 3D :class:`SkeletonBranch` with physical voxel-scaled lengths."""
    vz, vy, vx = voxel_size
    geodesic = 0.0
    for (z0, y0, x0), (z1, y1, x1) in itertools.pairwise(path):
        geodesic += math.sqrt(
            ((z1 - z0) * vz) ** 2 + ((y1 - y0) * vy) ** 2 + ((x1 - x0) * vx) ** 2
        )
    sz, sy, sx = path[0]
    ez, ey, ex = path[-1]
    euclidean = math.sqrt(
        ((ez - sz) * vz) ** 2 + ((ey - sy) * vy) ** 2 + ((ex - sx) * vx) ** 2
    )
    if euclidean > 0.0:
        tortuosity = geodesic / euclidean
    elif is_loop:
        tortuosity = math.inf
    else:
        tortuosity = 1.0
    return SkeletonBranch(
        start=path[0],
        end=path[-1],
        path=list(path),
        geodesic_length=geodesic,
        euclidean_length=euclidean,
        tortuosity=tortuosity,
        is_loop=is_loop,
    )


def _analyze_skeleton_3d(
    sk: np.ndarray,
    voxel_size: tuple[float, float, float],
) -> SkeletonGraph:
    """Analyze a 3D 26-connected boolean skeleton into endpoints, junctions, trees, and branches."""
    if not np.any(sk):
        return SkeletonGraph(
            branches=[],
            n_branches=0,
            n_endpoints=0,
            n_junctions=0,
            n_trees=0,
            total_length=0.0,
            endpoints=[],
            junctions=[],
        )

    pad = np.pad(sk, 1, mode="constant", constant_values=False)
    nz, ny, nx = sk.shape
    deg_arr = np.zeros(sk.shape, dtype=np.uint8)
    for dz, dy, dx in _NBR26_OFFSETS:
        deg_arr += pad[1 + dz : nz + 1 + dz, 1 + dy : ny + 1 + dy, 1 + dx : nx + 1 + dx]

    seen_tree: set[tuple[int, int, int]] = set()
    n_trees = 0
    fg_zs, fg_ys, fg_xs = np.where(sk)
    for z, y, x in zip(fg_zs.tolist(), fg_ys.tolist(), fg_xs.tolist(), strict=False):
        pt = (int(z), int(y), int(x))
        if pt in seen_tree:
            continue
        n_trees += 1
        seen_tree.add(pt)
        q: deque[tuple[int, int, int]] = deque([pt])
        while q:
            cz, cy, cx = q.popleft()
            for nb in _neighbors_26(cz, cy, cx, sk):
                if nb not in seen_tree:
                    seen_tree.add(nb)
                    q.append(nb)

    ep_zs, ep_ys, ep_xs = np.where(sk & (deg_arr == 1))
    endpoints: list[tuple[int, int, int]] = sorted(
        (int(z), int(y), int(x))
        for z, y, x in zip(ep_zs.tolist(), ep_ys.tolist(), ep_xs.tolist(), strict=False)
    )
    ep_set = set(endpoints)

    jp_zs, jp_ys, jp_xs = np.where(sk & (deg_arr >= 3))
    junc_pixels = {
        (int(z), int(y), int(x))
        for z, y, x in zip(jp_zs.tolist(), jp_ys.tolist(), jp_xs.tolist(), strict=False)
    }

    junc_cluster_id: dict[tuple[int, int, int], int] = {}
    junc_clusters: list[set[tuple[int, int, int]]] = []
    junc_reps: list[tuple[int, int, int]] = []
    seen_junc: set[tuple[int, int, int]] = set()

    for jp in sorted(junc_pixels):
        if jp in seen_junc:
            continue
        comp: list[tuple[int, int, int]] = []
        seen_junc.add(jp)
        jq: deque[tuple[int, int, int]] = deque([jp])
        while jq:
            cur = jq.popleft()
            comp.append(cur)
            for nb in _neighbors_26(cur[0], cur[1], cur[2], sk):
                if nb in junc_pixels and nb not in seen_junc:
                    seen_junc.add(nb)
                    jq.append(nb)
        cid = len(junc_clusters)
        for p in comp:
            junc_cluster_id[p] = cid
        cz_m = sum(p[0] for p in comp) / float(len(comp))
        cy_m = sum(p[1] for p in comp) / float(len(comp))
        cx_m = sum(p[2] for p in comp) / float(len(comp))
        rep = min(
            comp,
            key=lambda p: (
                (p[0] - cz_m) ** 2 + (p[1] - cy_m) ** 2 + (p[2] - cx_m) ** 2,
                -int(deg_arr[p]),
                p,
            ),
        )
        junc_clusters.append(set(comp))
        junc_reps.append(rep)

    deg2_visited: set[tuple[int, int, int]] = set()
    ep_edge_visited: set[tuple[tuple[int, int, int], tuple[int, int, int]]] = set()
    branches: list[SkeletonBranch] = []

    # 1. Endpoint-initiated branches.
    for ep in endpoints:
        nbr = _neighbors_26(ep[0], ep[1], ep[2], sk)[0]
        if nbr in ep_set:
            pair = (ep, nbr) if ep < nbr else (nbr, ep)
            if pair not in ep_edge_visited:
                ep_edge_visited.add(pair)
                branches.append(_build_branch_3d([ep, nbr], voxel_size, is_loop=False))
            continue
        if nbr in junc_cluster_id:
            cid = junc_cluster_id[nbr]
            rep = junc_reps[cid]
            tail = _shortest_path_in_cluster_3d(junc_clusters[cid], nbr, rep, sk)
            branches.append(_build_branch_3d([ep, *tail], voxel_size, is_loop=False))
            continue
        if nbr in deg2_visited:
            continue

        path = [ep, nbr]
        deg2_visited.add(nbr)
        prev, cur = ep, nbr
        while True:
            cands = [n for n in _neighbors_26(cur[0], cur[1], cur[2], sk) if n != prev]
            if not cands:
                break
            nxt = cands[0]
            if nxt in ep_set:
                path.append(nxt)
                branches.append(_build_branch_3d(path, voxel_size, is_loop=False))
                break
            if nxt in junc_cluster_id:
                cid = junc_cluster_id[nxt]
                rep = junc_reps[cid]
                tail = _shortest_path_in_cluster_3d(junc_clusters[cid], nxt, rep, sk)
                path.extend(tail)
                branches.append(_build_branch_3d(path, voxel_size, is_loop=False))
                break
            if nxt in deg2_visited:
                break
            path.append(nxt)
            deg2_visited.add(nxt)
            prev, cur = cur, nxt

    # 2. Junction-to-junction branches (including self-loops).
    for cid, junc_comp in enumerate(junc_clusters):
        rep = junc_reps[cid]
        for q_px in sorted(junc_comp):
            for nbr in _neighbors_26(q_px[0], q_px[1], q_px[2], sk):
                if (
                    nbr in junc_comp
                    or nbr in ep_set
                    or nbr in junc_cluster_id
                    or nbr in deg2_visited
                ):
                    continue
                head = _shortest_path_in_cluster_3d(junc_comp, rep, q_px, sk)
                path = [*head, nbr]
                deg2_visited.add(nbr)
                prev, cur = q_px, nbr
                while True:
                    cands = [n for n in _neighbors_26(cur[0], cur[1], cur[2], sk) if n != prev]
                    if not cands:
                        break
                    nxt = cands[0]
                    if nxt in junc_cluster_id:
                        cid2 = junc_cluster_id[nxt]
                        rep2 = junc_reps[cid2]
                        tail = _shortest_path_in_cluster_3d(junc_clusters[cid2], nxt, rep2, sk)
                        path.extend(tail)
                        branches.append(
                            _build_branch_3d(path, voxel_size, is_loop=(cid == cid2))
                        )
                        break
                    if nxt in ep_set:
                        path.append(nxt)
                        branches.append(_build_branch_3d(path, voxel_size, is_loop=False))
                        break
                    if nxt in deg2_visited:
                        break
                    path.append(nxt)
                    deg2_visited.add(nxt)
                    prev, cur = cur, nxt

    # 3. Isolated closed 3D loops (all voxels degree 2).
    d2_zs, d2_ys, d2_xs = np.where(sk & (deg_arr == 2))
    all_deg2 = sorted(
        (int(z), int(y), int(x))
        for z, y, x in zip(d2_zs.tolist(), d2_ys.tolist(), d2_xs.tolist(), strict=False)
    )
    for start_px in all_deg2:
        if start_px in deg2_visited:
            continue
        nbrs = _neighbors_26(start_px[0], start_px[1], start_px[2], sk)
        if not nbrs:
            continue
        nxt = min(nbrs)
        path = [start_px, nxt]
        deg2_visited.add(start_px)
        deg2_visited.add(nxt)
        prev, cur = start_px, nxt
        while True:
            cands = [n for n in _neighbors_26(cur[0], cur[1], cur[2], sk) if n != prev]
            if not cands:
                break
            n2 = cands[0]
            if n2 == start_px:
                path.append(start_px)
                branches.append(_build_branch_3d(path, voxel_size, is_loop=True))
                break
            if n2 in deg2_visited:
                break
            path.append(n2)
            deg2_visited.add(n2)
            prev, cur = cur, n2

    total_length = float(sum(b.geodesic_length for b in branches))
    junctions: list[tuple[int, ...]] = sorted(junc_reps)
    return SkeletonGraph(
        branches=branches,
        n_branches=len(branches),
        n_endpoints=len(endpoints),
        n_junctions=len(junctions),
        n_trees=n_trees,
        total_length=total_length,
        endpoints=list(endpoints),
        junctions=junctions,
    )


def _neighbors_8(
    y: int,
    x: int,
    sk: np.ndarray,
) -> list[tuple[int, int]]:
    """Return 8-connected foreground neighbors of `(y, x)` in deterministic order."""
    h, w = sk.shape
    out: list[tuple[int, int]] = []
    for dy, dx in _NBR8_OFFSETS:
        ny, nx = y + dy, x + dx
        if 0 <= ny < h and 0 <= nx < w and bool(sk[ny, nx]):
            out.append((ny, nx))
    return out


def _shortest_path_in_cluster(
    cluster: set[tuple[int, int]],
    src: tuple[int, int],
    dst: tuple[int, int],
    sk: np.ndarray,
) -> list[tuple[int, int]]:
    """Find shortest 8-connected path from `src` to `dst` within a junction pixel cluster."""
    if src == dst:
        return [src]
    queue: deque[list[tuple[int, int]]] = deque([[src]])
    visited = {src}
    while queue:
        path = queue.popleft()
        cy, cx = path[-1]
        for nb in _neighbors_8(cy, cx, sk):
            if nb in cluster and nb not in visited:
                if nb == dst:
                    return [*path, nb]
                visited.add(nb)
                queue.append([*path, nb])
    return [src, dst]


def _build_branch(
    path: list[tuple[int, int]],
    pixel_size: float,
    *,
    is_loop: bool,
) -> SkeletonBranch:
    """Construct a :class:`SkeletonBranch` with geodesic/Euclidean lengths and tortuosity."""
    geodesic = 0.0
    for (y0, x0), (y1, x1) in itertools.pairwise(path):
        step = _SQRT2 if (y0 != y1 and x0 != x1) else 1.0
        geodesic += step * pixel_size
    sy, sx = path[0]
    ey, ex = path[-1]
    euclidean = math.hypot(ey - sy, ex - sx) * pixel_size
    if euclidean > 0.0:
        tortuosity = geodesic / euclidean
    elif is_loop:
        tortuosity = math.inf
    else:
        tortuosity = 1.0
    return SkeletonBranch(
        start=path[0],
        end=path[-1],
        path=list(path),
        geodesic_length=geodesic,
        euclidean_length=euclidean,
        tortuosity=tortuosity,
        is_loop=is_loop,
    )


def analyze_skeleton(
    skeleton_mask: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
    voxel_size: tuple[float, float, float] | None = None,
) -> SkeletonGraph:
    """Analyze a 2D (8-connected) or 3D (26-connected) skeleton into endpoints, junctions, trees, and branches.

    For 2D inputs, identifies degree-1 endpoints and 8-connected clusters of degree->=3
    junction pixels, counts 8-connected trees, traces all branches and isolated closed loops,
    and scales lengths by `pixel_size`. For 3D `(Z, Y, X)` volumes or multi-slice `ImagePlus`
    stacks, uses 26-connectivity and scales physical distances by `voxel_size=(dz, dy, dx)`
    (honoring `ImagePlus.calibration` when `voxel_size` is omitted).
    """
    is_3d = (
        (isinstance(skeleton_mask, ImagePlus) and skeleton_mask.planes.shape[1] > 1)
        or (not isinstance(skeleton_mask, ImagePlus) and np.asarray(skeleton_mask).ndim == 3)
    )
    if is_3d:
        vs = _resolve_voxel_size_3d(skeleton_mask, pixel_size=pixel_size, voxel_size=voxel_size)
        sk3 = _extract_3d_array(skeleton_mask, as_bool=True)
        return _analyze_skeleton_3d(sk3, vs)

    px_size = _validate_positive_sigma(pixel_size, "pixel_size")
    sk = _extract_2d_array(skeleton_mask, as_bool=True)

    if not np.any(sk):
        return SkeletonGraph(
            branches=[],
            n_branches=0,
            n_endpoints=0,
            n_junctions=0,
            n_trees=0,
            total_length=0.0,
            endpoints=[],
            junctions=[],
        )

    pad = np.pad(sk, 1, mode="constant", constant_values=False)
    deg_arr = (
        pad[:-2, 1:-1].astype(np.uint8)
        + pad[:-2, 2:]
        + pad[1:-1, 2:]
        + pad[2:, 2:]
        + pad[2:, 1:-1]
        + pad[2:, :-2]
        + pad[1:-1, :-2]
        + pad[:-2, :-2]
    )

    # Count 8-connected foreground trees.
    seen_tree: set[tuple[int, int]] = set()
    n_trees = 0
    fg_ys, fg_xs = np.where(sk)
    for y, x in zip(fg_ys.tolist(), fg_xs.tolist(), strict=False):
        pt = (y, x)
        if pt in seen_tree:
            continue
        n_trees += 1
        seen_tree.add(pt)
        q: deque[tuple[int, int]] = deque([pt])
        while q:
            cy, cx = q.popleft()
            for nb in _neighbors_8(cy, cx, sk):
                if nb not in seen_tree:
                    seen_tree.add(nb)
                    q.append(nb)

    ep_ys, ep_xs = np.where(sk & (deg_arr == 1))
    endpoints = sorted((int(y), int(x)) for y, x in zip(ep_ys.tolist(), ep_xs.tolist(), strict=False))
    ep_set = set(endpoints)

    jp_ys, jp_xs = np.where(sk & (deg_arr >= 3))
    junc_pixels = {(int(y), int(x)) for y, x in zip(jp_ys.tolist(), jp_xs.tolist(), strict=False)}

    # Collapse 8-connected clusters of degree >= 3 pixels into single junction nodes.
    junc_cluster_id: dict[tuple[int, int], int] = {}
    junc_clusters: list[set[tuple[int, int]]] = []
    junc_reps: list[tuple[int, int]] = []
    seen_junc: set[tuple[int, int]] = set()

    for jp in sorted(junc_pixels):
        if jp in seen_junc:
            continue
        comp: list[tuple[int, int]] = []
        seen_junc.add(jp)
        jq: deque[tuple[int, int]] = deque([jp])
        while jq:
            cur = jq.popleft()
            comp.append(cur)
            for nb in _neighbors_8(cur[0], cur[1], sk):
                if nb in junc_pixels and nb not in seen_junc:
                    seen_junc.add(nb)
                    jq.append(nb)
        cid = len(junc_clusters)
        for p in comp:
            junc_cluster_id[p] = cid
        cy_mean = sum(p[0] for p in comp) / float(len(comp))
        cx_mean = sum(p[1] for p in comp) / float(len(comp))
        rep = min(
            comp,
            key=lambda p: (
                (p[0] - cy_mean) ** 2 + (p[1] - cx_mean) ** 2,
                -int(deg_arr[p]),
                p,
            ),
        )
        junc_clusters.append(set(comp))
        junc_reps.append(rep)

    deg2_visited: set[tuple[int, int]] = set()
    ep_edge_visited: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    branches: list[SkeletonBranch] = []

    # 1. Trace branches starting at degree-1 endpoints.
    for ep in endpoints:
        nbr = _neighbors_8(ep[0], ep[1], sk)[0]
        if nbr in ep_set:
            pair = (ep, nbr) if ep < nbr else (nbr, ep)
            if pair not in ep_edge_visited:
                ep_edge_visited.add(pair)
                branches.append(_build_branch([ep, nbr], px_size, is_loop=False))
            continue
        if nbr in junc_cluster_id:
            cid = junc_cluster_id[nbr]
            rep = junc_reps[cid]
            tail = _shortest_path_in_cluster(junc_clusters[cid], nbr, rep, sk)
            branches.append(_build_branch([ep, *tail], px_size, is_loop=False))
            continue
        if nbr in deg2_visited:
            continue

        path = [ep, nbr]
        deg2_visited.add(nbr)
        prev, cur = ep, nbr
        while True:
            cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
            if not cands:
                break
            nxt = cands[0]
            if nxt in ep_set:
                path.append(nxt)
                branches.append(_build_branch(path, px_size, is_loop=False))
                break
            if nxt in junc_cluster_id:
                cid = junc_cluster_id[nxt]
                rep = junc_reps[cid]
                tail = _shortest_path_in_cluster(junc_clusters[cid], nxt, rep, sk)
                path.extend(tail)
                branches.append(_build_branch(path, px_size, is_loop=False))
                break
            if nxt in deg2_visited:
                break
            path.append(nxt)
            deg2_visited.add(nxt)
            prev, cur = cur, nxt

    # 2. Trace junction-to-junction branches (including self-loops / lassos on a junction).
    for cid, junc_comp in enumerate(junc_clusters):
        rep = junc_reps[cid]
        for q_px in sorted(junc_comp):
            for nbr in _neighbors_8(q_px[0], q_px[1], sk):
                if (
                    nbr in junc_comp
                    or nbr in ep_set
                    or nbr in junc_cluster_id
                    or nbr in deg2_visited
                ):
                    continue
                head = _shortest_path_in_cluster(junc_comp, rep, q_px, sk)
                path = [*head, nbr]
                deg2_visited.add(nbr)
                prev, cur = q_px, nbr
                while True:
                    cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
                    if not cands:
                        break
                    nxt = cands[0]
                    if nxt in junc_cluster_id:
                        cid2 = junc_cluster_id[nxt]
                        rep2 = junc_reps[cid2]
                        tail = _shortest_path_in_cluster(junc_clusters[cid2], nxt, rep2, sk)
                        path.extend(tail)
                        branches.append(
                            _build_branch(path, px_size, is_loop=(cid == cid2))
                        )
                        break
                    if nxt in ep_set:
                        path.append(nxt)
                        branches.append(_build_branch(path, px_size, is_loop=False))
                        break
                    if nxt in deg2_visited:
                        break
                    path.append(nxt)
                    deg2_visited.add(nxt)
                    prev, cur = cur, nxt

    # 3. Trace isolated closed loops (components with all pixels degree 2).
    d2_ys, d2_xs = np.where(sk & (deg_arr == 2))
    all_deg2 = sorted((int(y), int(x)) for y, x in zip(d2_ys.tolist(), d2_xs.tolist(), strict=False))
    for start_px in all_deg2:
        if start_px in deg2_visited:
            continue
        nbrs = _neighbors_8(start_px[0], start_px[1], sk)
        if not nbrs:
            continue
        nxt = min(nbrs)
        path = [start_px, nxt]
        deg2_visited.add(start_px)
        deg2_visited.add(nxt)
        prev, cur = start_px, nxt
        while True:
            cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
            if not cands:
                break
            n2 = cands[0]
            if n2 == start_px:
                path.append(start_px)
                branches.append(_build_branch(path, px_size, is_loop=True))
                break
            if n2 in deg2_visited:
                break
            path.append(n2)
            deg2_visited.add(n2)
            prev, cur = cur, n2

    total_length = float(sum(b.geodesic_length for b in branches))
    junctions: list[tuple[int, ...]] = sorted(junc_reps)
    return SkeletonGraph(
        branches=branches,
        n_branches=len(branches),
        n_endpoints=len(endpoints),
        n_junctions=len(junctions),
        n_trees=n_trees,
        total_length=total_length,
        endpoints=list(endpoints),
        junctions=junctions,
    )


def skeleton_to_results_table(
    graph: SkeletonGraph,
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Export per-branch metrics of a 2D or 3D :class:`SkeletonGraph` into an ImageJ `ResultsTable`."""
    table = ResultsTable() if rt is None else rt
    if rt is None:
        table.title = "Results"

    for idx, branch in enumerate(graph.branches):
        table.increment_counter()
        table.add_value("branch_id", float(idx + 1))
        if len(branch.start) == 3:
            table.add_value("start_z", float(branch.start[0]))
            table.add_value("start_y", float(branch.start[1]))
            table.add_value("start_x", float(branch.start[2]))
            table.add_value("end_z", float(branch.end[0]))
            table.add_value("end_y", float(branch.end[1]))
            table.add_value("end_x", float(branch.end[2]))
        else:
            table.add_value("start_y", float(branch.start[0]))
            table.add_value("start_x", float(branch.start[1]))
            table.add_value("end_y", float(branch.end[0]))
            table.add_value("end_x", float(branch.end[1]))
        table.add_value("n_pixels", float(len(branch.path)))
        table.add_value("geodesic_length", float(branch.geodesic_length))
        table.add_value("euclidean_length", float(branch.euclidean_length))
        table.add_value("tortuosity", float(branch.tortuosity))
        table.add_value("is_loop", 1.0 if branch.is_loop else 0.0)

    return table


def _trace_filament_3d(
    volume: np.ndarray | ImagePlus,
    start: tuple[int, int, int],
    end: tuple[int, int, int],
    *,
    ridge_sigma: float,
    cost_power: float,
    voxel_size: tuple[float, float, float] | None,
) -> tuple[np.ndarray, float]:
    """26-connected Dijkstra filament tracer in 3D `(Z, Y, X)`."""
    arr = _extract_3d_array(volume, as_bool=False)
    nz, ny, nx = arr.shape
    vz, vy, vx = _resolve_voxel_size_3d(volume, voxel_size=voxel_size)

    sz, sy, sx = int(start[0]), int(start[1]), int(start[2])
    ez, ey, ex = int(end[0]), int(end[1]), int(end[2])
    if not (0 <= sz < nz and 0 <= sy < ny and 0 <= sx < nx):
        raise ValueError(f"start {start!r} out of bounds for shape {(nz, ny, nx)}")
    if not (0 <= ez < nz and 0 <= ey < ny and 0 <= ex < nx):
        raise ValueError(f"end {end!r} out of bounds for shape {(nz, ny, nx)}")

    if (sz, sy, sx) == (ez, ey, ex):
        return np.array([[sz, sy, sx]], dtype=np.int64), 0.0

    vmin = float(np.min(arr))
    vmax = float(np.max(arr))
    int_norm = (arr - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(arr)

    ridge = _tubeness_3d_array(arr, sigma=ridge_sigma)
    rmax = float(np.max(ridge))
    ridge_norm = ridge / rmax if rmax > 0.0 else np.zeros_like(arr)

    score = np.clip(0.6 * ridge_norm + 0.4 * int_norm, 0.0, 1.0)
    cost_map = (1.0 - score + 1e-3) ** cost_power

    plane_stride = ny * nx
    n_nodes = nz * plane_stride
    start_idx = sz * plane_stride + sy * nx + sx
    end_idx = ez * plane_stride + ey * nx + ex

    dist = [math.inf] * n_nodes
    parent = [-1] * n_nodes
    dist[start_idx] = 0.0

    cost_flat = cost_map.ravel().tolist()
    step_table = tuple(
        (dz, dy, dx, math.sqrt((dz * vz) ** 2 + (dy * vy) ** 2 + (dx * vx) ** 2))
        for dz, dy, dx in _NBR26_OFFSETS
    )
    heap: list[tuple[float, int]] = [(0.0, start_idx)]

    while heap:
        d_cur, idx = heapq.heappop(heap)
        if d_cur > dist[idx]:
            continue
        if idx == end_idx:
            break
        cz, rem = divmod(idx, plane_stride)
        cy, cx = divmod(rem, nx)
        c_here = cost_flat[idx]
        for dz, dy, dx, step_len in step_table:
            zz, yy, xx = cz + dz, cy + dy, cx + dx
            if 0 <= zz < nz and 0 <= yy < ny and 0 <= xx < nx:
                n_idx = zz * plane_stride + yy * nx + xx
                nd = d_cur + step_len * 0.5 * (c_here + cost_flat[n_idx])
                if nd < dist[n_idx]:
                    dist[n_idx] = nd
                    parent[n_idx] = idx
                    heapq.heappush(heap, (nd, n_idx))

    coords: list[tuple[int, int, int]] = []
    cur_idx = end_idx
    while cur_idx != -1:
        cz, rem = divmod(cur_idx, plane_stride)
        cy, cx = divmod(rem, nx)
        coords.append((cz, cy, cx))
        cur_idx = parent[cur_idx]
    coords.reverse()
    return np.asarray(coords, dtype=np.int64), float(dist[end_idx])


def trace_filament(
    image: np.ndarray | ImagePlus,
    start: tuple[int, int] | tuple[int, int, int],
    end: tuple[int, int] | tuple[int, int, int],
    *,
    ridge_sigma: float = 1.5,
    cost_power: float = 2.0,
    voxel_size: tuple[float, float, float] | None = None,
) -> tuple[np.ndarray, float]:
    """Trace an 8-connected (2D) or 26-connected (3D) shortest path along a bright filament.

    Combines normalized ridge/tubeness response and normalized intensity into a strictly
    positive traversal cost `(1.0 - score + eps)^cost_power` so paths follow bright
    curved filaments rather than cutting across dark gaps.

    Returns `(path, total_cost)` where `path` is an `(N, 2)` `(y, x)` array in 2D or an
    `(N, 3)` `(z, y, x)` array in 3D from `start` to `end`.
    """
    s_sigma = _validate_positive_sigma(ridge_sigma, "ridge_sigma")
    p_val = float(cost_power)
    if not math.isfinite(p_val) or p_val < 0.0:
        raise ValueError(f"cost_power must be finite and >= 0; got {cost_power!r}")

    is_3d = (
        (isinstance(image, ImagePlus) and image.planes.shape[1] > 1)
        or (not isinstance(image, ImagePlus) and np.asarray(image).ndim == 3)
    )
    if is_3d:
        if len(start) != 3 or len(end) != 3:
            raise ValueError(
                f"3-D trace_filament requires 3-tuple (z, y, x) start/end; got {start!r}, {end!r}"
            )
        return _trace_filament_3d(
            image,
            (int(start[0]), int(start[1]), int(start[2])),
            (int(end[0]), int(end[1]), int(end[2])),
            ridge_sigma=s_sigma,
            cost_power=p_val,
            voxel_size=voxel_size,
        )

    arr = _extract_2d_array(image, as_bool=False)
    h, w = arr.shape
    if len(start) != 2 or len(end) != 2:
        raise ValueError(
            f"2-D trace_filament requires 2-tuple (y, x) start/end; got {start!r}, {end!r}"
        )

    sy, sx = int(start[0]), int(start[1])
    ey, ex = int(end[0]), int(end[1])
    if not (0 <= sy < h and 0 <= sx < w):
        raise ValueError(f"start {start!r} out of bounds for shape {(h, w)}")
    if not (0 <= ey < h and 0 <= ex < w):
        raise ValueError(f"end {end!r} out of bounds for shape {(h, w)}")

    if (sy, sx) == (ey, ex):
        return np.array([[sy, sx]], dtype=np.int64), 0.0

    vmin = float(np.min(arr))
    vmax = float(np.max(arr))
    if vmax > vmin:
        int_norm = (arr - vmin) / (vmax - vmin)
    else:
        int_norm = np.zeros_like(arr, dtype=np.float64)

    ridge = _tubeness_2d_array(arr, sigma=s_sigma)
    rmax = float(np.max(ridge))
    if rmax > 0.0:
        ridge_norm = ridge / rmax
    else:
        ridge_norm = np.zeros_like(arr, dtype=np.float64)

    score = np.clip(0.6 * ridge_norm + 0.4 * int_norm, 0.0, 1.0)
    cost_map = (1.0 - score + 1e-3) ** p_val

    n_nodes = h * w
    start_idx = sy * w + sx
    end_idx = ey * w + ex

    dist = [math.inf] * n_nodes
    parent = [-1] * n_nodes
    dist[start_idx] = 0.0

    # Precompute flat neighbor offsets? Use local (y, x) unpacking for boundary safety.
    cost_flat = cost_map.ravel().tolist()
    heap: list[tuple[float, int]] = [(0.0, start_idx)]

    while heap:
        d_cur, idx = heapq.heappop(heap)
        if d_cur > dist[idx]:
            continue
        if idx == end_idx:
            break
        cy, cx = divmod(idx, w)
        c_here = cost_flat[idx]
        for dy, dx in _NBR8_OFFSETS:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w:
                n_idx = ny * w + nx
                step_len = _SQRT2 if (dy != 0 and dx != 0) else 1.0
                edge_cost = step_len * 0.5 * (c_here + cost_flat[n_idx])
                nd = d_cur + edge_cost
                if nd < dist[n_idx]:
                    dist[n_idx] = nd
                    parent[n_idx] = idx
                    heapq.heappush(heap, (nd, n_idx))

    coords: list[tuple[int, int]] = []
    cur_idx = end_idx
    while cur_idx != -1:
        coords.append(divmod(cur_idx, w))
        cur_idx = parent[cur_idx]
    coords.reverse()
    return np.asarray(coords, dtype=np.int64), float(dist[end_idx])


def _skeleton_graph_to_swc_nodes(
    graph: SkeletonGraph,
    *,
    structure_type: int = 3,
    default_radius: float = 1.0,
    voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> list[SWCNode]:
    """Convert a 2D or 3D :class:`SkeletonGraph` into a valid acyclic forest of `SWCNode`s."""
    vz, vy, vx = _normalize_voxel_size(voxel_size)
    rad = float(default_radius)
    if not math.isfinite(rad) or rad < 0.0:
        raise ValueError(f"default_radius must be finite and >= 0; got {default_radius!r}")
    stype = int(structure_type)

    # Build adjacency over all branch path points; span each connected component via BFS
    # so loops are cleanly broken into valid SWC trees with zero cycles.
    adj: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    for branch in graph.branches:
        pts3: list[tuple[int, int, int]] = [
            (p[0], p[1], p[2]) if len(p) == 3 else (0, p[0], p[1]) for p in branch.path
        ]
        for pt in pts3:
            adj.setdefault(pt, [])
        for a, b in itertools.pairwise(pts3):
            if a != b:
                adj[a].append(b)
                adj[b].append(a)

    if not adj:
        return []

    # Prefer endpoints (or lowest-coordinate node for pure loops) as tree roots.
    root_priority = sorted(adj.keys(), key=lambda pt: (len(adj[pt]) != 1, pt))
    visited: set[tuple[int, int, int]] = set()
    id_map: dict[tuple[int, int, int], int] = {}
    nodes: list[SWCNode] = []
    next_id = 1

    for seed in root_priority:
        if seed in visited:
            continue
        visited.add(seed)
        id_map[seed] = next_id
        nodes.append(
            SWCNode(
                sample_id=next_id,
                structure_type=stype,
                x=float(seed[2]) * vx,
                y=float(seed[1]) * vy,
                z=float(seed[0]) * vz,
                radius=rad,
                parent=-1,
            )
        )
        next_id += 1
        q: deque[tuple[int, int, int]] = deque([seed])
        while q:
            cur = q.popleft()
            pid = id_map[cur]
            for nb in sorted(set(adj[cur])):
                if nb in visited:
                    continue
                visited.add(nb)
                id_map[nb] = next_id
                nodes.append(
                    SWCNode(
                        sample_id=next_id,
                        structure_type=stype,
                        x=float(nb[2]) * vx,
                        y=float(nb[1]) * vy,
                        z=float(nb[0]) * vz,
                        radius=rad,
                        parent=pid,
                    )
                )
                next_id += 1
                q.append(nb)

    return nodes


def read_swc(
    path: str | os.PathLike[str],
    *,
    strict: bool = True,
) -> SWCReconstruction:
    """Read a standard 7-column neuromorphology `.swc` file (`n T x y z R P`).

    Preserves `#` header comments and validates sample IDs, finite coordinates, non-negative
    radii, parent references, and acyclicity when `strict=True`.
    """
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    header: list[str] = []
    nodes: list[SWCNode] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            header.append(line.lstrip("#").strip())
            continue
        parts = line.split()
        if len(parts) != 7:
            raise ValueError(
                f"Malformed SWC line {lineno} in {p}: expected 7 columns, got {len(parts)}"
            )
        try:
            sid = int(parts[0])
            stype = int(parts[1])
            x = float(parts[2])
            y = float(parts[3])
            z = float(parts[4])
            radius = float(parts[5])
            parent = int(parts[6])
        except ValueError as exc:
            raise ValueError(f"Invalid numeric token at SWC line {lineno} in {p}: {exc}") from exc
        nodes.append(
            SWCNode(
                sample_id=sid,
                structure_type=stype,
                x=x,
                y=y,
                z=z,
                radius=radius,
                parent=parent,
            )
        )
    rec = SWCReconstruction(nodes=nodes, header=header)
    if strict:
        rec.validate()
    return rec


def write_swc(
    data: SWCReconstruction | SkeletonGraph | Sequence[SWCNode],
    path: str | os.PathLike[str],
    *,
    structure_type: int = 3,
    default_radius: float = 1.0,
    voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
    header: Sequence[str] | None = None,
) -> Path:
    """Write an :class:`SWCReconstruction`, :class:`SkeletonGraph`, or sequence of `SWCNode`s to `.swc`.

    Validates the output tree before writing standard 7-column LF-terminated SWC lines.
    """
    hdr_lines: list[str] = []
    if isinstance(data, SWCReconstruction):
        nodes = list(data.nodes)
        hdr_lines = list(data.header) if header is None else [str(h) for h in header]
    elif isinstance(data, SkeletonGraph):
        nodes = _skeleton_graph_to_swc_nodes(
            data,
            structure_type=structure_type,
            default_radius=default_radius,
            voxel_size=voxel_size,
        )
        hdr_lines = (
            ["Generated by Fijera write_swc from SkeletonGraph"]
            if header is None
            else [str(h) for h in header]
        )
    else:
        nodes = list(data)
        hdr_lines = [] if header is None else [str(h) for h in header]

    rec = SWCReconstruction(nodes=nodes, header=hdr_lines)
    rec.validate()

    lines: list[str] = [f"# {h}" if h else "#" for h in rec.header]
    for n in rec.nodes:
        lines.append(
            f"{n.sample_id} {n.structure_type} "
            f"{n.x:.6g} {n.y:.6g} {n.z:.6g} {n.radius:.6g} {n.parent}"
        )
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")
    return out_path
