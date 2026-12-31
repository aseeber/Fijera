#include "_kernels.h"

/* =========================================================================
 * 1. bicubic_resample (ImageProcessor.java:2032-2070, FloatProcessor.java:857-876)
 * ========================================================================= */
static inline double fa_sum4_nan(double a, double b, double c, double d, int nan_last) {
    double s = (((0.0 + a) + b) + c) + d;
    if (isnan(s)) {
        if (nan_last) {
            if (isnan(d)) return d;
            if (isnan(c)) return c;
            if (isnan(b)) return b;
            if (isnan(a)) return a;
        } else {
            if (isnan(a)) return a;
            if (isnan(b)) return b;
            if (isnan(c)) return c;
            if (isnan(d)) return d;
        }
    }
    return s;
}

static inline double fa_cubic(double x, double a) {
    if (x < 0.0) x = -x;
    double z = 0.0;
    if (x < 1.0) {
        z = x * x * (x * (-a + 2.0) + (a - 3.0)) + 1.0;
    } else if (x < 2.0) {
        z = -a * x * x * x + 5.0 * a * x * x - 8.0 * a * x + 4.0 * a;
    }
    return z;
}

static inline double fa_bilinear_edge(const double *raw, int width, int height,
                                      int is_float, double x, double y, double bg) {
    if (!(x >= -1.0 && x < (double)width && y >= -1.0 && y < (double)height)) {
        return bg;
    }
    double x_limit = (double)width - 1.0;
    double x_limit2 = (double)width - 1.001;
    double y_limit = (double)height - 1.0;
    double y_limit2 = (double)height - 1.001;
    double xc = (x < 0.0) ? 0.0 : ((x >= x_limit) ? x_limit2 : x);
    double yc = (y < 0.0) ? 0.0 : ((y >= y_limit) ? y_limit2 : y);
    int xb = (int)xc;
    int yb = (int)yc;
    double xf = xc - (double)xb;
    double yf = yc - (double)yb;
    const double *r0 = raw + (size_t)yb * (size_t)width;
    const double *r1 = raw + (size_t)(yb + 1) * (size_t)width;
    double ll = r0[xb];
    double lr = r0[xb + 1];
    double ul = r1[xb];
    double ur = r1[xb + 1];
    if (!is_float) {
        double upper = ul + xf * (ur - ul);
        double lower = ll + xf * (lr - ll);
        return lower + yf * (upper - lower);
    }
    double upper;
    if (isnan(ul) && xf >= 0.5) upper = ur;
    else if (isnan(ur) && xf < 0.5) upper = ul;
    else upper = ul + xf * (ur - ul);

    double lower;
    if (isnan(ll) && xf >= 0.5) lower = lr;
    else if (isnan(lr) && xf < 0.5) lower = ll;
    else lower = ll + xf * (lr - ll);

    if (isnan(lower) && yf >= 0.5) return upper;
    if (isnan(upper) && yf < 0.5) return lower;
    return lower + yf * (upper - lower);
}

PyObject *fa_bicubic_resample(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *src_obj = NULL, *raw_obj = NULL;
    int is_float = 0, separable = 0, nan_last = 0;
    PyObject *xs_obj = NULL, *ys_obj = NULL, *out_obj = NULL;
    double background = 0.0, cubic_a = 0.5;
    if (!PyArg_ParseTuple(args, "OOpOOOddp|p",
                          &src_obj, &raw_obj, &is_float,
                          &xs_obj, &ys_obj, &out_obj,
                          &background, &cubic_a, &separable, &nan_last)) {
        return NULL;
    }

    Py_buffer s_buf, r_buf, x_buf, y_buf, o_buf;
    bool have_raw = false;
    if (PyObject_GetBuffer(src_obj, &s_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) return NULL;
    if (raw_obj != Py_None) {
        if (PyObject_GetBuffer(raw_obj, &r_buf,
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
            PyBuffer_Release(&s_buf);
            return NULL;
        }
        have_raw = true;
    }
    if (PyObject_GetBuffer(xs_obj, &x_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        if (have_raw) PyBuffer_Release(&r_buf);
        PyBuffer_Release(&s_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(ys_obj, &y_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&x_buf);
        if (have_raw) PyBuffer_Release(&r_buf);
        PyBuffer_Release(&s_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(out_obj, &o_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&y_buf);
        PyBuffer_Release(&x_buf);
        if (have_raw) PyBuffer_Release(&r_buf);
        PyBuffer_Release(&s_buf);
        return NULL;
    }

    int ok = (fa_buf_dtype(&s_buf) == FA_DTYPE_F64 && s_buf.ndim == 2 &&
              fa_dim_fits_int(s_buf.shape[0]) && fa_dim_fits_int(s_buf.shape[1]) &&
              fa_buf_dtype(&x_buf) == FA_DTYPE_F64 &&
              fa_buf_dtype(&y_buf) == FA_DTYPE_F64 &&
              fa_buf_dtype(&o_buf) == FA_DTYPE_F64 &&
              !fa_buf_overlaps(&o_buf, &s_buf) &&
              !fa_buf_overlaps(&o_buf, &x_buf) &&
              !fa_buf_overlaps(&o_buf, &y_buf));
    if (ok && have_raw) {
        if (fa_buf_dtype(&r_buf) != FA_DTYPE_F64 || r_buf.ndim != 2 ||
            r_buf.shape[0] != s_buf.shape[0] || r_buf.shape[1] != s_buf.shape[1] ||
            fa_buf_overlaps(&o_buf, &r_buf)) {
            ok = 0;
        }
    }

    int height = ok ? (int)s_buf.shape[0] : 0;
    int width = ok ? (int)s_buf.shape[1] : 0;
    Py_ssize_t nx = x_buf.len / 8;
    Py_ssize_t ny = y_buf.len / 8;
    Py_ssize_t nout = o_buf.len / 8;

    if (ok) {
        size_t sep_total = 0;
        if (height < 4 || width < 4) ok = 0;
        else if (separable && ((size_t)nx > SIZE_MAX / (4 * sizeof(double)) ||
                               fa_mul_size_overflow((size_t)nx, (size_t)ny, &sep_total) ||
                               (size_t)nout != sep_total)) ok = 0;
        else if (!separable && (nx != ny || nout != nx)) ok = 0;
    }

    if (!ok) {
        PyBuffer_Release(&o_buf);
        PyBuffer_Release(&y_buf);
        PyBuffer_Release(&x_buf);
        if (have_raw) PyBuffer_Release(&r_buf);
        PyBuffer_Release(&s_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or shapes for bicubic_resample");
        return NULL;
    }

    const double *src = (const double *)s_buf.buf;
    const double *raw = have_raw ? (const double *)r_buf.buf : src;
    const double *xs = (const double *)x_buf.buf;
    const double *ys = (const double *)y_buf.buf;
    double *out = (double *)o_buf.buf;
    double w_hi = (double)(width - 2);
    double h_hi = (double)(height - 2);
    int oom = 0;

    if (separable) {
        int *u0_arr = (int *)malloc((size_t)(nx > 0 ? nx : 1) * sizeof(int));
        uint8_t *x_ok = (uint8_t *)malloc((size_t)(nx > 0 ? nx : 1));
        double *cx_arr = (double *)malloc((size_t)(nx > 0 ? nx : 1) * 4 * sizeof(double));
        if (!u0_arr || !x_ok || !cx_arr) {
            free(cx_arr);
            free(x_ok);
            free(u0_arr);
            oom = 1;
        } else {
            Py_BEGIN_ALLOW_THREADS
            for (Py_ssize_t ix = 0; ix < nx; ix++) {
                double x0 = xs[ix];
                if (x0 >= 1.0 && x0 < w_hi) {
                    int u0 = (int)floor(x0);
                    u0_arr[ix] = u0;
                    x_ok[ix] = 1;
                    cx_arr[ix * 4 + 0] = fa_cubic(x0 - (double)(u0 - 1), cubic_a);
                    cx_arr[ix * 4 + 1] = fa_cubic(x0 - (double)u0, cubic_a);
                    cx_arr[ix * 4 + 2] = fa_cubic(x0 - (double)(u0 + 1), cubic_a);
                    cx_arr[ix * 4 + 3] = fa_cubic(x0 - (double)(u0 + 2), cubic_a);
                } else {
                    u0_arr[ix] = 0;
                    x_ok[ix] = 0;
                }
            }
            for (Py_ssize_t iy = 0; iy < ny; iy++) {
                double y0 = ys[iy];
                double *out_row = out + (size_t)iy * (size_t)nx;
                if (y0 >= 1.0 && y0 < h_hi) {
                    int v0 = (int)floor(y0);
                    double cy0 = fa_cubic(y0 - (double)(v0 - 1), cubic_a);
                    double cy1 = fa_cubic(y0 - (double)v0, cubic_a);
                    double cy2 = fa_cubic(y0 - (double)(v0 + 1), cubic_a);
                    double cy3 = fa_cubic(y0 - (double)(v0 + 2), cubic_a);
                    const double *r0 = src + (size_t)(v0 - 1) * (size_t)width;
                    const double *r1 = src + (size_t)v0 * (size_t)width;
                    const double *r2 = src + (size_t)(v0 + 1) * (size_t)width;
                    const double *r3 = src + (size_t)(v0 + 2) * (size_t)width;
                    for (Py_ssize_t ix = 0; ix < nx; ix++) {
                        if (!x_ok[ix]) {
                            out_row[ix] = fa_bilinear_edge(raw, width, height, is_float,
                                                           xs[ix], y0, background);
                            continue;
                        }
                        int u0 = u0_arr[ix];
                        double c0 = cx_arr[ix * 4 + 0];
                        double c1 = cx_arr[ix * 4 + 1];
                        double c2 = cx_arr[ix * 4 + 2];
                        double c3 = cx_arr[ix * 4 + 3];
                        double p0 = fa_sum4_nan(r0[u0 - 1] * c0, r0[u0] * c1,
                                                r0[u0 + 1] * c2, r0[u0 + 2] * c3, nan_last);
                        double p1 = fa_sum4_nan(r1[u0 - 1] * c0, r1[u0] * c1,
                                                r1[u0 + 1] * c2, r1[u0 + 2] * c3, nan_last);
                        double p2 = fa_sum4_nan(r2[u0 - 1] * c0, r2[u0] * c1,
                                                r2[u0 + 1] * c2, r2[u0 + 2] * c3, nan_last);
                        double p3 = fa_sum4_nan(r3[u0 - 1] * c0, r3[u0] * c1,
                                                r3[u0 + 1] * c2, r3[u0 + 2] * c3, nan_last);
                        out_row[ix] = fa_sum4_nan(p0 * cy0, p1 * cy1, p2 * cy2, p3 * cy3, nan_last);
                    }
                } else {
                    for (Py_ssize_t ix = 0; ix < nx; ix++) {
                        out_row[ix] = fa_bilinear_edge(raw, width, height, is_float,
                                                       xs[ix], y0, background);
                    }
                }
            }
            Py_END_ALLOW_THREADS
            free(cx_arr);
            free(x_ok);
            free(u0_arr);
        }
    } else {
        Py_BEGIN_ALLOW_THREADS
        for (Py_ssize_t i = 0; i < nout; i++) {
            double x0 = xs[i];
            double y0 = ys[i];
            if (x0 >= 1.0 && x0 < w_hi && y0 >= 1.0 && y0 < h_hi) {
                int u0 = (int)floor(x0);
                int v0 = (int)floor(y0);
                double c0 = fa_cubic(x0 - (double)(u0 - 1), cubic_a);
                double c1 = fa_cubic(x0 - (double)u0, cubic_a);
                double c2 = fa_cubic(x0 - (double)(u0 + 1), cubic_a);
                double c3 = fa_cubic(x0 - (double)(u0 + 2), cubic_a);
                double cy0 = fa_cubic(y0 - (double)(v0 - 1), cubic_a);
                double cy1 = fa_cubic(y0 - (double)v0, cubic_a);
                double cy2 = fa_cubic(y0 - (double)(v0 + 1), cubic_a);
                double cy3 = fa_cubic(y0 - (double)(v0 + 2), cubic_a);
                const double *r0 = src + (size_t)(v0 - 1) * (size_t)width;
                const double *r1 = src + (size_t)v0 * (size_t)width;
                const double *r2 = src + (size_t)(v0 + 1) * (size_t)width;
                const double *r3 = src + (size_t)(v0 + 2) * (size_t)width;
                double p0 = fa_sum4_nan(r0[u0 - 1] * c0, r0[u0] * c1,
                                        r0[u0 + 1] * c2, r0[u0 + 2] * c3, nan_last);
                double p1 = fa_sum4_nan(r1[u0 - 1] * c0, r1[u0] * c1,
                                        r1[u0 + 1] * c2, r1[u0 + 2] * c3, nan_last);
                double p2 = fa_sum4_nan(r2[u0 - 1] * c0, r2[u0] * c1,
                                        r2[u0 + 1] * c2, r2[u0 + 2] * c3, nan_last);
                double p3 = fa_sum4_nan(r3[u0 - 1] * c0, r3[u0] * c1,
                                        r3[u0 + 1] * c2, r3[u0 + 2] * c3, nan_last);
                out[i] = fa_sum4_nan(p0 * cy0, p1 * cy1, p2 * cy2, p3 * cy3, nan_last);
            } else {
                out[i] = fa_bilinear_edge(raw, width, height, is_float, x0, y0, background);
            }
        }
        Py_END_ALLOW_THREADS
    }

    PyBuffer_Release(&o_buf);
    PyBuffer_Release(&y_buf);
    PyBuffer_Release(&x_buf);
    if (have_raw) PyBuffer_Release(&r_buf);
    PyBuffer_Release(&s_buf);
    if (oom) return PyErr_NoMemory();
    Py_RETURN_NONE;
}

/* =========================================================================
 * 2. fht_dfht3_rows (FHT.java:278-350)
 * ========================================================================= */
PyObject *fa_fht_dfht3_rows(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *rows_obj = NULL, *bitrev_obj = NULL, *c_obj = NULL, *s_obj = NULL;
    int inverse = 0;
    if (!PyArg_ParseTuple(args, "OOOOp", &rows_obj, &bitrev_obj, &c_obj, &s_obj, &inverse)) {
        return NULL;
    }

    Py_buffer r_buf, br_buf, c_buf, s_buf;
    if (PyObject_GetBuffer(rows_obj, &r_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    if (PyObject_GetBuffer(bitrev_obj, &br_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&r_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(c_obj, &c_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&br_buf);
        PyBuffer_Release(&r_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(s_obj, &s_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&br_buf);
        PyBuffer_Release(&r_buf);
        return NULL;
    }

    FaDtype br_dt = fa_buf_dtype(&br_buf);
    int ok = (fa_buf_dtype(&r_buf) == FA_DTYPE_F32 && r_buf.ndim == 2 &&
              r_buf.shape[0] >= 0 && fa_dim_fits_int(r_buf.shape[1]) &&
              (br_dt == FA_DTYPE_I32 || br_dt == FA_DTYPE_I64) &&
              fa_buf_dtype(&c_buf) == FA_DTYPE_F32 &&
              fa_buf_dtype(&s_buf) == FA_DTYPE_F32 &&
              !fa_buf_overlaps(&r_buf, &c_buf) &&
              !fa_buf_overlaps(&r_buf, &s_buf) &&
              !fa_buf_overlaps(&r_buf, &br_buf));
    Py_ssize_t n_rows = ok ? r_buf.shape[0] : 0;
    int max_n = ok ? (int)r_buf.shape[1] : 0;
    if (ok) {
        if (max_n < 4 || (max_n & (max_n - 1)) != 0 ||
            br_buf.len / br_buf.itemsize != (Py_ssize_t)max_n ||
            c_buf.len / 4 != (Py_ssize_t)(max_n / 4) ||
            s_buf.len / 4 != (Py_ssize_t)(max_n / 4)) {
            ok = 0;
        }
    }
    if (!ok) {
        PyBuffer_Release(&s_buf);
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&br_buf);
        PyBuffer_Release(&r_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or size for fht_dfht3_rows");
        return NULL;
    }

    float *temp = (float *)malloc((size_t)max_n * sizeof(float));
    int *br_i32 = (int *)malloc((size_t)max_n * sizeof(int));
    if (!temp || !br_i32) {
        free(br_i32);
        free(temp);
        PyBuffer_Release(&s_buf);
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&br_buf);
        PyBuffer_Release(&r_buf);
        return PyErr_NoMemory();
    }
    for (int i = 0; i < max_n; i++) {
        int64_t idx = (br_dt == FA_DTYPE_I32)
            ? (int64_t)((const int32_t *)br_buf.buf)[i]
            : ((const int64_t *)br_buf.buf)[i];
        if (idx < 0 || idx >= (int64_t)max_n) {
            free(br_i32);
            free(temp);
            PyBuffer_Release(&s_buf);
            PyBuffer_Release(&c_buf);
            PyBuffer_Release(&br_buf);
            PyBuffer_Release(&r_buf);
            PyErr_SetString(PyExc_ValueError, "bitrev index out of range in fht_dfht3_rows");
            return NULL;
        }
        br_i32[i] = (int)idx;
    }

    float *rows = (float *)r_buf.buf;
    const float *C = (const float *)c_buf.buf;
    const float *S = (const float *)s_buf.buf;
    int n_log2 = 0;
    for (int tmp = max_n; tmp > 1; tmp >>= 1) n_log2++;
    float f_max_n = (float)max_n;

    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t r = 0; r < n_rows; r++) {
        float *row = rows + (size_t)r * (size_t)max_n;
        /* Bit-reverse gather */
        for (int i = 0; i < max_n; i++) temp[i] = row[br_i32[i]];
        memcpy(row, temp, (size_t)max_n * sizeof(float));

        /* Stages 0 & 1 combined (radix-4, gpSize = 2) */
        int num_gps = max_n / 4;
        for (int gp = 0; gp < num_gps; gp++) {
            float *q = row + (size_t)gp * 4;
            float a1 = q[0], a2 = q[1], a3 = q[2], a4 = q[3];
            float rt1 = a1 + a2;
            float rt2 = a1 - a2;
            float rt3 = a3 + a4;
            float rt4 = a3 - a4;
            q[0] = rt1 + rt3;
            q[1] = rt2 + rt4;
            q[2] = rt1 - rt3;
            q[3] = rt2 - rt4;
        }

        /* Stage 2 .. n_log2 - 1 */
        if (n_log2 > 2) {
            int gp_size = 4;
            int num_bfs = 2;
            num_gps /= 2;
            for (int stage = 2; stage < n_log2; stage++) {
                int half = gp_size / 2;
                int stride = 2 * gp_size;
                for (int gp = 0; gp < num_gps; gp++) {
                    float *blk = row + (size_t)gp * (size_t)stride;
                    float t = blk[0];
                    blk[0] = t + blk[gp_size];
                    blk[gp_size] = t - blk[gp_size];
                    t = blk[half];
                    blk[half] = t + blk[half + gp_size];
                    blk[half + gp_size] = t - blk[half + gp_size];
                    for (int bf = 1; bf < num_bfs; bf++) {
                        int cs_idx = bf * num_gps;
                        float cc = C[cs_idx];
                        float ss = S[cs_idx];
                        int ad1 = bf;
                        int ad2 = gp_size + bf;
                        int ad3 = gp_size - bf;
                        int ad4 = stride - bf;
                        float x1 = blk[ad1];
                        float x2 = blk[ad2];
                        float x3 = blk[ad3];
                        float x4 = blk[ad4];
                        float rt1 = x2 * cc + x4 * ss;
                        float rt2 = x4 * cc - x2 * ss;
                        blk[ad2] = x1 - rt1;
                        blk[ad1] = x1 + rt1;
                        blk[ad4] = x3 + rt2;
                        blk[ad3] = x3 - rt2;
                    }
                }
                gp_size *= 2;
                num_bfs *= 2;
                num_gps /= 2;
            }
        }

        if (inverse) {
            for (int i = 0; i < max_n; i++) {
                row[i] /= f_max_n;
            }
        }
    }
    Py_END_ALLOW_THREADS

    free(br_i32);
    free(temp);
    PyBuffer_Release(&s_buf);
    PyBuffer_Release(&c_buf);
    PyBuffer_Release(&br_buf);
    PyBuffer_Release(&r_buf);
    Py_RETURN_NONE;
}

/* =========================================================================
 * 3. stats_histogram_ordered (ImageStatistics / ShortStatistics / ByteStatistics)
 *    Exact Java sequential double accumulation (0-ULP calibrated & uncalibrated).
 * ========================================================================= */
PyObject *fa_stats_histogram_ordered(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *hist_obj = NULL, *ctab_obj = NULL, *out_hist_obj = NULL;
    Py_ssize_t lo_i = 0, hi_i = 0, h_min = 0;
    double scale = 0.0;
    int skip_nan_zero = 0;
    if (!PyArg_ParseTuple(args, "OnnOOdnp",
                          &hist_obj, &lo_i, &hi_i, &ctab_obj, &out_hist_obj,
                          &scale, &h_min, &skip_nan_zero)) {
        return NULL;
    }

    Py_buffer h_buf, ct_buf, oh_buf;
    bool have_ct = false, have_oh = false;
    if (PyObject_GetBuffer(hist_obj, &h_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) return NULL;
    if (ctab_obj != Py_None) {
        if (PyObject_GetBuffer(ctab_obj, &ct_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            PyBuffer_Release(&h_buf);
            return NULL;
        }
        have_ct = true;
    }
    if (out_hist_obj != Py_None) {
        if (PyObject_GetBuffer(out_hist_obj, &oh_buf,
                               PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
            if (have_ct) PyBuffer_Release(&ct_buf);
            PyBuffer_Release(&h_buf);
            return NULL;
        }
        have_oh = true;
    }

    FaDtype h_dt = fa_buf_dtype(&h_buf);
    FaDtype ct_dt = have_ct ? fa_buf_dtype(&ct_buf) : FA_DTYPE_UNKNOWN;
    FaDtype oh_dt = have_oh ? fa_buf_dtype(&oh_buf) : FA_DTYPE_UNKNOWN;
    Py_ssize_t h_len = h_buf.len / h_buf.itemsize;
    Py_ssize_t ct_len = have_ct ? (ct_buf.len / ct_buf.itemsize) : 0;
    Py_ssize_t n_bins = have_oh ? (oh_buf.len / oh_buf.itemsize) : 0;

    int ok = (h_dt == FA_DTYPE_I64);
    if (ok && have_ct && ct_dt != FA_DTYPE_F32 && ct_dt != FA_DTYPE_F64) ok = 0;
    if (ok && have_oh && (oh_dt != FA_DTYPE_I64 || n_bins < 1 ||
                          fa_buf_overlaps(&oh_buf, &h_buf) ||
                          (have_ct && fa_buf_overlaps(&oh_buf, &ct_buf)))) ok = 0;
    if (ok && hi_i >= lo_i) {
        if (lo_i < 0 || hi_i >= h_len) ok = 0;
        if (have_ct && hi_i >= ct_len) ok = 0;
    }

    if (!ok) {
        if (have_oh) PyBuffer_Release(&oh_buf);
        if (have_ct) PyBuffer_Release(&ct_buf);
        PyBuffer_Release(&h_buf);
        PyErr_SetString(PyExc_ValueError, "invalid arguments for stats_histogram_ordered");
        return NULL;
    }

    const int64_t *hist = (const int64_t *)h_buf.buf;
    const float *ct32 = (have_ct && ct_dt == FA_DTYPE_F32) ? (const float *)ct_buf.buf : NULL;
    const double *ct64 = (have_ct && ct_dt == FA_DTYPE_F64) ? (const double *)ct_buf.buf : NULL;
    int64_t *out_hist = have_oh ? (int64_t *)oh_buf.buf : NULL;

    int64_t total = 0;
    double acc = 0.0;
    double acc2 = 0.0;
    double i_acc = 0.0;
    int64_t max_count = 0;
    Py_ssize_t mode_bin = 0;
    int overflow = 0;

    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i = lo_i; i <= hi_i; i++) {
        int64_t count = hist[i];
        double v;
        if (!have_ct) {
            v = (double)i;
        } else if (ct32 != NULL) {
            v = (double)ct32[i];
        } else {
            v = ct64[i];
        }
        if (skip_nan_zero && (count <= 0 || isnan(v))) continue;
        if (fa_add_i64_overflow(total, count, &total)) {
            overflow = 1;
            break;
        }
        if (count > max_count) {
            max_count = count;
            mode_bin = i;
        }
        double c_d = (double)count;
        acc += v * c_d;
        acc2 += (v * v) * c_d;
        if (skip_nan_zero) {
            i_acc += (double)i * c_d;
        } else if (out_hist != NULL) {
            /* i >= 0, so a negative h_min can make the distance exceed PY_SSIZE_T_MAX. */
            double offset = h_min < 0 ? (double)((size_t)i - (size_t)h_min) : (double)(i - h_min);
            int32_t idx = fa_java_double_to_int32(scale * offset);
            if ((Py_ssize_t)idx >= n_bins) idx = (int32_t)(n_bins - 1);
            if (idx >= 0 && fa_add_i64_overflow(out_hist[idx], count, &out_hist[idx])) {
                overflow = 1;
                break;
            }
        }
    }
    Py_END_ALLOW_THREADS

    if (have_oh) PyBuffer_Release(&oh_buf);
    if (have_ct) PyBuffer_Release(&ct_buf);
    PyBuffer_Release(&h_buf);

    if (overflow) {
        PyErr_SetString(PyExc_OverflowError, "histogram count exceeds int64 range");
        return NULL;
    }
    return Py_BuildValue("(LdddLn)",
                         (long long)total, acc, acc2, i_acc,
                         (long long)max_count, mode_bin);
}
