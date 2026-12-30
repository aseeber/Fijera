#include "_kernels.h"

/* Exact IJ1 EDM.minDist2 + EDM.edmLine (EDM.java:318-392). */
static inline float edm_min_dist2(int32_t *px_arr, int32_t *py_arr, int x, int y,
                                  int32_t p_prev_x, int32_t p_prev_y,
                                  int32_t p_diag_x, int32_t p_diag_y,
                                  int64_t dist_sqr) {
    int32_t p0_x = px_arr[x];
    int32_t p0_y = py_arr[x];
    int32_t near_x = p0_x;
    int32_t near_y = p0_y;

    if (p0_x != -1) {
        int64_t dx = (int64_t)x - (int64_t)p0_x;
        int64_t dy = (int64_t)y - (int64_t)p0_y;
        int64_t d1 = dx * dx + dy * dy;
        if (d1 < dist_sqr) dist_sqr = d1;
    }
    if (p_diag_x != -1 && (p_diag_x != p0_x || p_diag_y != p0_y)) {
        int64_t dx = (int64_t)x - (int64_t)p_diag_x;
        int64_t dy = (int64_t)y - (int64_t)p_diag_y;
        int64_t d1 = dx * dx + dy * dy;
        if (d1 < dist_sqr) {
            near_x = p_diag_x;
            near_y = p_diag_y;
            dist_sqr = d1;
        }
    }
    if (p_prev_x != -1 && (p_prev_x != p_diag_x || p_prev_y != p_diag_y)) {
        int64_t dx = (int64_t)x - (int64_t)p_prev_x;
        int64_t dy = (int64_t)y - (int64_t)p_prev_y;
        int64_t d1 = dx * dx + dy * dy;
        if (d1 < dist_sqr) {
            near_x = p_prev_x;
            near_y = p_prev_y;
            dist_sqr = d1;
        }
    }
    px_arr[x] = near_x;
    py_arr[x] = near_y;
    return (float)dist_sqr;
}

static void edm_line(const uint8_t *b_pixels, float *f_pixels,
                     int32_t *px0, int32_t *py0, int32_t *px1, int32_t *py1,
                     int width, size_t offset, int y, int bg_val, int y_dist) {
    int edges_are_bg = (y_dist != INT32_MAX);
    int64_t y_dist_sq = edges_are_bg ? (int64_t)y_dist * (int64_t)y_dist : (int64_t)INT32_MAX;

    /* Pass L -> R */
    int32_t p_prev_x = -1, p_prev_y = -1;
    int32_t p_diag_x = -1, p_diag_y = -1;
    int64_t dist_sqr = INT32_MAX;
    for (int x = 0; x < width; x++, offset++) {
        int32_t p_next_x = px0[x];
        int32_t p_next_y = py0[x];
        if ((int)b_pixels[offset] == bg_val) {
            px0[x] = x;
            py0[x] = y;
        } else {
            if (edges_are_bg) {
                int64_t xd = (int64_t)x + 1;
                dist_sqr = (xd < (int64_t)y_dist) ? (xd * xd) : y_dist_sq;
            }
            float dist2 = edm_min_dist2(px0, py0, x, y, p_prev_x, p_prev_y,
                                        p_diag_x, p_diag_y, dist_sqr);
            if (f_pixels[offset] > dist2) f_pixels[offset] = dist2;
        }
        p_prev_x = px0[x];
        p_prev_y = py0[x];
        p_diag_x = p_next_x;
        p_diag_y = p_next_y;
    }

    /* Pass R -> L */
    offset--;
    p_prev_x = -1; p_prev_y = -1;
    p_diag_x = -1; p_diag_y = -1;
    dist_sqr = INT32_MAX;
    for (int x = width - 1; x >= 0; x--, offset--) {
        int32_t p_next_x = px1[x];
        int32_t p_next_y = py1[x];
        if ((int)b_pixels[offset] == bg_val) {
            px1[x] = x;
            py1[x] = y;
        } else {
            if (edges_are_bg) {
                int64_t xd = (int64_t)(width - x);
                dist_sqr = (xd < (int64_t)y_dist) ? (xd * xd) : y_dist_sq;
            }
            float dist2 = edm_min_dist2(px1, py1, x, y, p_prev_x, p_prev_y,
                                        p_diag_x, p_diag_y, dist_sqr);
            if (f_pixels[offset] > dist2) f_pixels[offset] = dist2;
        }
        p_prev_x = px1[x];
        p_prev_y = py1[x];
        p_diag_x = p_next_x;
        p_diag_y = p_next_y;
    }
}

PyObject *fa_edm_float(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *src_obj = NULL, *out_obj = NULL;
    int bg_val = 0, edges_are_bg = 0;
    if (!PyArg_ParseTuple(args, "OOip", &src_obj, &out_obj, &bg_val, &edges_are_bg)) {
        return NULL;
    }

    Py_buffer src_buf, out_buf;
    if (PyObject_GetBuffer(src_obj, &src_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    if (PyObject_GetBuffer(out_obj, &out_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        PyBuffer_Release(&src_buf);
        return NULL;
    }

    size_t total = 0;
    if (fa_buf_dtype(&src_buf) != FA_DTYPE_U8 || fa_buf_dtype(&out_buf) != FA_DTYPE_F32 ||
        src_buf.ndim != 2 || out_buf.ndim != 2 ||
        src_buf.shape[0] != out_buf.shape[0] || src_buf.shape[1] != out_buf.shape[1] ||
        !fa_dim_fits_int(src_buf.shape[0]) || !fa_dim_fits_int(src_buf.shape[1]) ||
        fa_mul_size_overflow((size_t)src_buf.shape[0], (size_t)src_buf.shape[1], &total) ||
        fa_buf_overlaps(&src_buf, &out_buf)) {
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&src_buf);
        PyErr_SetString(PyExc_ValueError,
                        "edm_float requires matching non-overlapping 2D C-contiguous uint8 src and float32 out");
        return NULL;
    }

    int height = (int)src_buf.shape[0];
    int width = (int)src_buf.shape[1];
    const uint8_t *b_pixels = (const uint8_t *)src_buf.buf;
    float *f_pixels = (float *)out_buf.buf;

    if (width == 0 || height == 0) {
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&src_buf);
        Py_RETURN_NONE;
    }

    int32_t *pts = (int32_t *)malloc((size_t)width * 4 * sizeof(int32_t));
    if (!pts) {
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&src_buf);
        return PyErr_NoMemory();
    }

    int32_t *px0 = pts;
    int32_t *py0 = pts + width;
    int32_t *px1 = pts + (size_t)width * 2;
    int32_t *py1 = pts + (size_t)width * 3;

    Py_BEGIN_ALLOW_THREADS
    for (size_t i = 0; i < total; i++) {
        f_pixels[i] = ((int)b_pixels[i] == bg_val) ? 0.0f : FLT_MAX;
    }

    /* Downward pass (y = 0 .. height - 1) */
    for (int x = 0; x < width; x++) {
        px0[x] = -1; py0[x] = -1;
        px1[x] = -1; py1[x] = -1;
    }
    for (int y = 0; y < height; y++) {
        int y_dist = edges_are_bg ? (y + 1) : INT32_MAX;
        edm_line(b_pixels, f_pixels, px0, py0, px1, py1, width,
                 (size_t)y * (size_t)width, y, bg_val, y_dist);
    }

    /* Upward pass (y = height - 1 .. 0) */
    for (int x = 0; x < width; x++) {
        px0[x] = -1; py0[x] = -1;
        px1[x] = -1; py1[x] = -1;
    }
    for (int y = height - 1; y >= 0; y--) {
        int y_dist = edges_are_bg ? (height - y) : INT32_MAX;
        edm_line(b_pixels, f_pixels, px0, py0, px1, py1, width,
                 (size_t)y * (size_t)width, y, bg_val, y_dist);
    }

    /* Final fp.sqrt() matching FloatProcessor.process(SQRT): (float)Math.sqrt((double)v) */
    for (size_t i = 0; i < total; i++) {
        f_pixels[i] = (float)sqrt((double)f_pixels[i]);
    }
    Py_END_ALLOW_THREADS

    free(pts);
    PyBuffer_Release(&out_buf);
    PyBuffer_Release(&src_buf);
    Py_RETURN_NONE;
}
