"""Optional pure-C11 bit-exact native accelerator kernels for Fijera Layer A."""
from __future__ import annotations

from fijera_accel._kernels import (
    bicubic_resample,
    binary_skeletonize_loop,
    binary_thin_pass,
    composite_render_u8,
    composite_render_u16,
    convolve_float_2d,
    edm_float,
    fht_dfht3_rows,
    filter1d_parabola,
    flood_fill_4,
    flood_fill_8,
    flood_fill_particle,
    gaussian_blur_lines,
    jpeg_encode_scan,
    line_slide_parabola,
    maxfinder_analyze_and_mark,
    maxfinder_cleanup_extra_lines,
    maxfinder_cleanup_maxima,
    maxfinder_process_level,
    maxfinder_watershed_segment,
    rank_filter_2d,
    stats_histogram_ordered,
)

__version__ = "0.1.0"
HAS_NATIVE = True

__all__ = [
    "HAS_NATIVE",
    "__version__",
    "bicubic_resample",
    "binary_skeletonize_loop",
    "binary_thin_pass",
    "composite_render_u8",
    "composite_render_u16",
    "convolve_float_2d",
    "edm_float",
    "fht_dfht3_rows",
    "filter1d_parabola",
    "flood_fill_4",
    "flood_fill_8",
    "flood_fill_particle",
    "gaussian_blur_lines",
    "jpeg_encode_scan",
    "line_slide_parabola",
    "maxfinder_analyze_and_mark",
    "maxfinder_cleanup_extra_lines",
    "maxfinder_cleanup_maxima",
    "maxfinder_process_level",
    "maxfinder_watershed_segment",
    "rank_filter_2d",
    "stats_histogram_ordered",
]
