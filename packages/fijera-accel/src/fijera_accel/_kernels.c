#include "_kernels.h"

static PyMethodDef fijera_accel_methods[] = {
    {"jpeg_encode_scan", fa_jpeg_encode_scan, METH_VARARGS,
     "Encode JPEG MCU scan with zigzag, Huffman tables, and 0xFF byte stuffing."},
    {"edm_float", fa_edm_float, METH_VARARGS,
     "Exact IJ1 2-pass float32 Euclidean Distance Map (makeFloatEDM)."},
    {"maxfinder_analyze_and_mark", fa_maxfinder_analyze_and_mark, METH_VARARGS,
     "Exact IJ1 MaximumFinder.analyzeAndMarkMaxima flood BFS."},
    {"maxfinder_cleanup_maxima", fa_maxfinder_cleanup_maxima, METH_VARARGS,
     "Exact IJ1 MaximumFinder.cleanupMaxima saddle flattening."},
    {"maxfinder_process_level", fa_maxfinder_process_level, METH_VARARGS,
     "Exact IJ1 MaximumFinder.processLevel constrained dilation pass."},
    {"maxfinder_watershed_segment", fa_maxfinder_watershed_segment, METH_VARARGS,
     "Exact IJ1 MaximumFinder.watershedSegment full level-by-level dilation."},
    {"maxfinder_cleanup_extra_lines", fa_maxfinder_cleanup_extra_lines, METH_VARARGS,
     "Exact IJ1 MaximumFinder.cleanupExtraLines dead-end pruning."},
    {"flood_fill_4", fa_flood_fill_4, METH_VARARGS,
     "Exact IJ1 FloodFiller.fill 4-connected scanline flood fill."},
    {"flood_fill_8", fa_flood_fill_8, METH_VARARGS,
     "Exact IJ1 FloodFiller.fill8 8-connected scanline flood fill."},
    {"flood_fill_particle", fa_flood_fill_particle, METH_VARARGS,
     "Exact IJ1 FloodFiller.particleAnalyzerFill thresholded dual flood fill."},
    {"binary_thin_pass", fa_binary_thin_pass, METH_VARARGS,
     "Exact IJ1 BinaryProcessor.thin single 8-neighbor LUT pass."},
    {"binary_skeletonize_loop", fa_binary_skeletonize_loop, METH_VARARGS,
     "Exact IJ1 BinaryProcessor.skeletonize2 full two-table thinning loop."},
    {"composite_render_u16", fa_composite_render_u16, METH_VARARGS,
     "Single-pass tiled 16-bit multi-channel composite (SUM/MAX/MIN/INVERT)."},
    {"composite_render_u8", fa_composite_render_u8, METH_VARARGS,
     "Single-pass tiled 8-bit multi-channel composite (SUM/MAX/MIN/INVERT)."},
    {"convolve_float_2d", fa_convolve_float_2d, METH_VARARGS,
     "Exact IJ1 Convolver.convolveFloat float32 product + float64 accumulation."},
    {"gaussian_blur_lines", fa_gaussian_blur_lines, METH_VARARGS,
     "Exact IJ1 GaussianBlur.convolveLine over strided 2D float32 lines."},
    {"rank_filter_2d", fa_rank_filter_2d, METH_VARARGS,
     "Exact IJ1 RankFilters.doFiltering across all filter and pixel types."},
    {"line_slide_parabola", fa_line_slide_parabola, METH_VARARGS,
     "Exact IJ1 BackgroundSubtracter.lineSlideParabola single-line hull."},
    {"filter1d_parabola", fa_filter1d_parabola, METH_VARARGS,
     "Exact IJ1 BackgroundSubtracter.filter1D full directional parabola pass."},
    {"bicubic_resample", fa_bicubic_resample, METH_VARARGS,
     "Exact IJ1 ImageProcessor.getBicubicInterpolatedPixel + bilinear edge fallback."},
    {"fht_dfht3_rows", fa_fht_dfht3_rows, METH_VARARGS,
     "Exact IJ1 FHT.dfht3 radix-2/4 float32 Hartley butterfly pass."},
    {"stats_histogram_ordered", fa_stats_histogram_ordered, METH_VARARGS,
     "Exact IJ1 sequential double histogram accumulation (0-ULP calibrated/raw)."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef fijera_accel_module = {
    PyModuleDef_HEAD_INIT,
    "_kernels",
    "Pure-C11 bit-exact native accelerator kernels for Fijera Layer A.",
    -1,
    fijera_accel_methods,
    NULL,
    NULL,
    NULL,
    NULL
};

PyMODINIT_FUNC PyInit__kernels(void) {
    PyObject *m = PyModule_Create(&fijera_accel_module);
    if (m == NULL) return NULL;
    if (PyModule_AddIntConstant(m, "API_VERSION", 2) < 0) {
        Py_DECREF(m);
        return NULL;
    }
    PyObject *caps = Py_BuildValue("(sss)", "bicubic_nan_tie", "checked_bounds", "outliers_f32");
    if (caps == NULL || PyModule_AddObject(m, "CAPABILITIES", caps) < 0) {
        Py_XDECREF(caps);
        Py_DECREF(m);
        return NULL;
    }
    return m;
}
