#include "_kernels.h"

/* =========================================================================
 * 1. convolve_float_2d (Convolver.java:231-295, :299-353)
 *    Exact float32 product + row-major float64 accumulation + (float)(sum*scale).
 * ========================================================================= */
PyObject *fa_convolve_float_2d(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *src_obj = NULL, *dst_obj = NULL, *kern_obj = NULL;
    int kw = 0, kh = 0;
    double scale = 1.0;
    int x1 = 0, y1 = 0, x2 = 0, y2 = 0;
    if (!PyArg_ParseTuple(args, "OOOiidiiii",
                          &src_obj, &dst_obj, &kern_obj, &kw, &kh, &scale,
                          &x1, &y1, &x2, &y2)) {
        return NULL;
    }

    Py_buffer s_buf, d_buf, k_buf;
    if (PyObject_GetBuffer(src_obj, &s_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) return NULL;
    if (PyObject_GetBuffer(dst_obj, &d_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        PyBuffer_Release(&s_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(kern_obj, &k_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&d_buf);
        PyBuffer_Release(&s_buf);
        return NULL;
    }

    size_t k_total = 0;
    if (fa_buf_dtype(&s_buf) != FA_DTYPE_F32 || fa_buf_dtype(&d_buf) != FA_DTYPE_F32 ||
        fa_buf_dtype(&k_buf) != FA_DTYPE_F32 ||
        s_buf.ndim != 2 || d_buf.ndim != 2 ||
        s_buf.shape[0] != d_buf.shape[0] || s_buf.shape[1] != d_buf.shape[1] ||
        !fa_dim_fits_int(s_buf.shape[0]) || !fa_dim_fits_int(s_buf.shape[1]) ||
        kw < 1 || kh < 1 || (kw & 1) == 0 || (kh & 1) == 0 ||
        fa_mul_size_overflow((size_t)kw, (size_t)kh, &k_total) ||
        (size_t)(k_buf.len / 4) != k_total ||
        fa_buf_overlaps(&s_buf, &d_buf) || fa_buf_overlaps(&d_buf, &k_buf)) {
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&d_buf);
        PyBuffer_Release(&s_buf);
        PyErr_SetString(PyExc_ValueError, "invalid or overlapping arguments for convolve_float_2d");
        return NULL;
    }

    int height = (int)s_buf.shape[0];
    int width = (int)s_buf.shape[1];
    if (x1 < 0) x1 = 0;
    if (y1 < 0) y1 = 0;
    if (x2 > width) x2 = width;
    if (y2 > height) y2 = height;

    const float *src = (const float *)s_buf.buf;
    float *dst = (float *)d_buf.buf;
    const float *kern = (const float *)k_buf.buf;
    int uc = kw / 2;
    int vc = kh / 2;

    Py_BEGIN_ALLOW_THREADS
    for (int y = y1; y < y2; y++) {
        int y_inner = (y >= vc && y < height - vc);
        float *out_row = dst + (size_t)y * (size_t)width;
        if (y_inner) {
            int ix_start = (x1 > uc) ? x1 : uc;
            int ix_end = (x2 < width - uc) ? x2 : (width - uc);
            if (ix_start > x2) ix_start = x2;
            if (ix_end < ix_start) ix_end = ix_start;

            /* Left border pixels */
            for (int x = x1; x < ix_start; x++) {
                double sum = 0.0;
                int ki = 0;
                for (int v = -vc; v <= vc; v++) {
                    const float *srow = src + (size_t)(y + v) * (size_t)width;
                    for (int u = -uc; u <= uc; u++) {
                        int xx = x + u;
                        if (xx < 0) xx = 0;
                        else if (xx >= width) xx = width - 1;
                        float prod = srow[xx] * kern[ki++];
                        sum += (double)prod;
                    }
                }
                out_row[x] = (float)(sum * scale);
            }
            /* Interior pixels (no clamping) */
            for (int x = ix_start; x < ix_end; x++) {
                double sum = 0.0;
                int ki = 0;
                for (int v = -vc; v <= vc; v++) {
                    const float *srow = src + (size_t)(y + v) * (size_t)width + (x - uc);
                    for (int u = 0; u < kw; u++) {
                        float prod = srow[u] * kern[ki++];
                        sum += (double)prod;
                    }
                }
                out_row[x] = (float)(sum * scale);
            }
            /* Right border pixels */
            for (int x = ix_end; x < x2; x++) {
                double sum = 0.0;
                int ki = 0;
                for (int v = -vc; v <= vc; v++) {
                    const float *srow = src + (size_t)(y + v) * (size_t)width;
                    for (int u = -uc; u <= uc; u++) {
                        int64_t xx = (int64_t)x + (int64_t)u;
                        if (xx < 0) xx = 0;
                        else if (xx >= width) xx = width - 1;
                        float prod = srow[xx] * kern[ki++];
                        sum += (double)prod;
                    }
                }
                out_row[x] = (float)(sum * scale);
            }
        } else {
            for (int x = x1; x < x2; x++) {
                double sum = 0.0;
                int ki = 0;
                for (int v = -vc; v <= vc; v++) {
                    int64_t yy = (int64_t)y + (int64_t)v;
                    if (yy < 0) yy = 0;
                    else if (yy >= height) yy = height - 1;
                    const float *srow = src + (size_t)yy * (size_t)width;
                    for (int u = -uc; u <= uc; u++) {
                        int64_t xx = (int64_t)x + (int64_t)u;
                        if (xx < 0) xx = 0;
                        else if (xx >= width) xx = width - 1;
                        float prod = srow[xx] * kern[ki++];
                        sum += (double)prod;
                    }
                }
                out_row[x] = (float)(sum * scale);
            }
        }
    }
    Py_END_ALLOW_THREADS

    PyBuffer_Release(&k_buf);
    PyBuffer_Release(&d_buf);
    PyBuffer_Release(&s_buf);
    Py_RETURN_NONE;
}

/* =========================================================================
 * 2. gaussian_blur_lines (GaussianBlur.convolveLine :449-493)
 *    Handles arbitrary 2D strided float32 views (e.g. X contiguous & Y transposed).
 * ========================================================================= */
PyObject *fa_gaussian_blur_lines(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *inp_obj = NULL, *out_obj = NULL, *kern_obj = NULL, *ksum_obj = NULL;
    int write_from = 0, write_to = 0;
    if (!PyArg_ParseTuple(args, "OOOOii",
                          &inp_obj, &out_obj, &kern_obj, &ksum_obj,
                          &write_from, &write_to)) {
        return NULL;
    }

    Py_buffer in_buf, out_buf, k_buf, ks_buf;
    if (PyObject_GetBuffer(inp_obj, &in_buf, PyBUF_STRIDES | PyBUF_FORMAT) != 0) return NULL;
    if (PyObject_GetBuffer(out_obj, &out_buf, PyBUF_STRIDES | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&in_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(kern_obj, &k_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(ksum_obj, &ks_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        return NULL;
    }

    if (fa_buf_dtype(&in_buf) != FA_DTYPE_F32 || fa_buf_dtype(&out_buf) != FA_DTYPE_F32 ||
        fa_buf_dtype(&k_buf) != FA_DTYPE_F32 || fa_buf_dtype(&ks_buf) != FA_DTYPE_F32 ||
        in_buf.ndim != 2 || out_buf.ndim != 2 ||
        in_buf.shape[0] < 0 || !fa_dim_fits_int(in_buf.shape[1]) ||
        in_buf.shape[0] != out_buf.shape[0] || in_buf.shape[1] != out_buf.shape[1] ||
        k_buf.len != ks_buf.len || k_buf.len < 4 || !fa_dim_fits_int(k_buf.len / 4) ||
        (in_buf.strides[0] % 4) != 0 || (in_buf.strides[1] % 4) != 0 ||
        (out_buf.strides[0] % 4) != 0 || (out_buf.strides[1] % 4) != 0 ||
        fa_strided_buf_overlaps(&out_buf, &k_buf) ||
        fa_strided_buf_overlaps(&out_buf, &ks_buf)) {
        PyBuffer_Release(&ks_buf);
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers for gaussian_blur_lines");
        return NULL;
    }

    Py_ssize_t n_lines = in_buf.shape[0];
    int length = (int)in_buf.shape[1];
    int k_radius = (int)(k_buf.len / 4);
    if (n_lines == 0 || length == 0) {
        PyBuffer_Release(&ks_buf);
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        Py_RETURN_NONE;
    }
    if (write_from < 0 || write_to < 0 || write_to > length) {
        PyBuffer_Release(&ks_buf);
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        PyErr_SetString(PyExc_ValueError, "write_from/write_to out of bounds");
        return NULL;
    }

    const float *inp_base = (const float *)in_buf.buf;
    float *out_base = (float *)out_buf.buf;
    ptrdiff_t in_s0 = in_buf.strides[0] / 4;
    ptrdiff_t in_s1 = in_buf.strides[1] / 4;
    ptrdiff_t out_s0 = out_buf.strides[0] / 4;
    ptrdiff_t out_s1 = out_buf.strides[1] / 4;

    int in_out_overlap = fa_strided_buf_overlaps(&in_buf, &out_buf);
    int exact_inplace = (in_out_overlap && in_buf.buf == out_buf.buf &&
                         in_s0 == out_s0 && in_s1 == out_s1);
    if (in_out_overlap && !exact_inplace) {
        PyBuffer_Release(&ks_buf);
        PyBuffer_Release(&k_buf);
        PyBuffer_Release(&out_buf);
        PyBuffer_Release(&in_buf);
        PyErr_SetString(PyExc_ValueError, "incompatible overlapping input/output buffers");
        return NULL;
    }

    const float *kern = (const float *)k_buf.buf;
    const float *kern_sum = (const float *)ks_buf.buf;
    float kern0 = kern[0];
    int first_part = (k_radius < length) ? k_radius : length;
    int i_end_inside = (length - k_radius < write_to) ? (length - k_radius) : write_to;

    /* Scratch contiguous line if input is non-unit-strided along columns OR exact in-place */
    float *line_scratch = NULL;
    int use_scratch = (in_s1 != 1 || exact_inplace);
    if (use_scratch) {
        line_scratch = (float *)malloc((size_t)length * sizeof(float));
        if (!line_scratch) {
            PyBuffer_Release(&ks_buf);
            PyBuffer_Release(&k_buf);
            PyBuffer_Release(&out_buf);
            PyBuffer_Release(&in_buf);
            return PyErr_NoMemory();
        }
    }

    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t r = 0; r < n_lines; r++) {
        const float *in_row;
        if (!use_scratch) {
            in_row = inp_base + r * in_s0;
        } else if (in_s1 == 1) {
            memcpy(line_scratch, inp_base + r * in_s0, (size_t)length * sizeof(float));
            in_row = line_scratch;
        } else {
            const float *src_r = inp_base + r * in_s0;
            for (int c = 0; c < length; c++) line_scratch[c] = src_r[c * in_s1];
            in_row = line_scratch;
        }
        float *out_row = out_base + r * out_s0;
        float first = in_row[0];
        float last = in_row[length - 1];
        int i = write_from;

        /* Region 1: while sum would include pixels < 0 (:463-473) */
        for (; i < first_part; i++) {
            float result = in_row[i] * kern0;
            float t_first = kern_sum[i] * first;
            result += t_first;
            if ((int64_t)i + (int64_t)k_radius > (int64_t)length) {
                float t_last = kern_sum[length - i - 1] * last;
                result += t_last;
            }
            for (int k = 1; k < k_radius; k++) {
                float v = 0.0f;
                if (i - k >= 0) v += in_row[i - k];
                if ((int64_t)i + (int64_t)k < (int64_t)length) v += in_row[i + k];
                float term = v * kern[k];
                result += term;
            }
            out_row[i * out_s1] = result;
        }

        /* Region 2: interior (:475-481) */
        for (; i < i_end_inside; i++) {
            float result = in_row[i] * kern0;
            for (int k = 1; k < k_radius; k++) {
                float s = in_row[i - k] + in_row[i + k];
                float term = s * kern[k];
                result += term;
            }
            out_row[i * out_s1] = result;
        }

        /* Region 3: while sum would include pixels >= length (:482-493) */
        for (; i < write_to; i++) {
            float result = in_row[i] * kern0;
            if (i < k_radius) {
                float t_first = kern_sum[i] * first;
                result += t_first;
            }
            if ((int64_t)i + (int64_t)k_radius >= (int64_t)length) {
                float t_last = kern_sum[length - i - 1] * last;
                result += t_last;
            }
            for (int k = 1; k < k_radius; k++) {
                float v = 0.0f;
                if (i - k >= 0) v += in_row[i - k];
                if ((int64_t)i + (int64_t)k < (int64_t)length) v += in_row[i + k];
                float term = v * kern[k];
                result += term;
            }
            out_row[i * out_s1] = result;
        }
    }
    Py_END_ALLOW_THREADS

    free(line_scratch);
    PyBuffer_Release(&ks_buf);
    PyBuffer_Release(&k_buf);
    PyBuffer_Release(&out_buf);
    PyBuffer_Release(&in_buf);
    Py_RETURN_NONE;
}

/* =========================================================================
 * 3. rank_filter_2d (RankFilters.java:319-815)
 * ========================================================================= */
#define RF_MEAN       0
#define RF_MIN        1
#define RF_MAX        2
#define RF_VARIANCE   3
#define RF_MEDIAN     4
#define RF_OUTLIERS   5
#define RF_REMOVE_NAN 7

static float rf_find_nth_lowest(float *buf, int buf_length, int n) {
    int l = 0;
    int m = buf_length - 1;
    float med = buf[n];
    while (l < m) {
        int i = l;
        int j = m;
        do {
            while (buf[i] < med) i++;
            while (med < buf[j]) j--;
            float dum = buf[j];
            buf[j] = buf[i];
            buf[i] = dum;
            i++;
            j--;
        } while (j >= n && i <= n);
        if (j < n) l = i;
        if (n < i) m = j;
        med = buf[n];
    }
    return med;
}

static inline float rf_get_area_max(const float *cache, int x0, const int *kernel, int klen,
                                    int ignore_right, float maximum, float sign) {
    for (int kk = 0; kk < klen; kk += 2) {
        int p0 = kernel[kk] + x0;
        int p1 = kernel[kk + 1] + x0 - ignore_right;
        for (int p = p0; p <= p1; p++) {
            float v = cache[p] * sign;
            if (maximum < v) maximum = v;
        }
    }
    return maximum;
}

static inline float rf_get_side_max(const float *cache, int x0, const int *kernel, int klen,
                                    int is_right, float sign) {
    float maximum = -FLT_MAX;
    if (!is_right) x0--;
    for (int kk = is_right ? 1 : 0; kk < klen; kk += 2) {
        float v = cache[x0 + kernel[kk]] * sign;
        if (maximum < v) maximum = v;
    }
    return maximum;
}

static inline void rf_get_area_sums(const float *cache, int x0, const int *kernel, int klen,
                                    double sums[2]) {
    double s0 = 0.0, s1 = 0.0;
    for (int kk = 0; kk < klen; kk += 2) {
        int p0 = kernel[kk] + x0;
        int p1 = kernel[kk + 1] + x0;
        for (int p = p0; p <= p1; p++) {
            double v = (double)cache[p];
            s0 += v;
            s1 += v * v;
        }
    }
    sums[0] = s0;
    sums[1] = s1;
}

static inline void rf_add_side_sums(const float *cache, int x0, const int *kernel, int klen,
                                    double sums[2]) {
    double s0 = 0.0, s1 = 0.0;
    for (int kk = 0; kk < klen; kk += 2) {
        double v = (double)cache[kernel[kk] + (x0 - 1)];
        s0 -= v;
        s1 -= v * v;
        v = (double)cache[kernel[kk + 1] + x0];
        s0 += v;
        s1 += v * v;
    }
    sums[0] += s0;
    sums[1] += s1;
}

#define RF_SORT2(a, b) do { \
    float _a = (a), _b = (b); \
    (a) = (_a < _b) ? _a : _b; \
    (b) = (_a < _b) ? _b : _a; \
} while (0)

static inline float rf_median5(float a, float b, float c, float d, float e) {
    float mn1 = (a < b) ? a : b;
    float mx1 = (a < b) ? b : a;
    float mn2 = (c < d) ? c : d;
    float mx2 = (c < d) ? d : c;
    int drop1 = (mn1 < mn2);
    float p1_lo = drop1 ? mn2 : mn1;
    float p1_hi = drop1 ? mx2 : mx1;
    float other = drop1 ? mx1 : mx2;
    float p2_lo = (other < e) ? other : e;
    float p2_hi = (other < e) ? e : other;
    float lo = (p1_lo > p2_lo) ? p1_lo : p2_lo;
    float hi = (p1_hi < p2_hi) ? p1_hi : p2_hi;
    return (lo < hi) ? lo : hi;
}

static inline float rf_median9(float p[9]) {
    RF_SORT2(p[0], p[1]); RF_SORT2(p[1], p[2]); RF_SORT2(p[0], p[1]);
    RF_SORT2(p[3], p[4]); RF_SORT2(p[4], p[5]); RF_SORT2(p[3], p[4]);
    RF_SORT2(p[6], p[7]); RF_SORT2(p[7], p[8]); RF_SORT2(p[6], p[7]);
    RF_SORT2(p[0], p[3]); RF_SORT2(p[3], p[6]);
    RF_SORT2(p[5], p[8]); RF_SORT2(p[2], p[5]);
    RF_SORT2(p[1], p[4]); RF_SORT2(p[4], p[7]); RF_SORT2(p[1], p[4]);
    RF_SORT2(p[2], p[4]); RF_SORT2(p[4], p[6]); RF_SORT2(p[2], p[4]);
    return p[4];
}

static inline float rf_select_clean(float *a, int len, int k) {
    int l = 0, r = len - 1;
    for (;;) {
        if (r - l <= 6) {
            for (int i = l + 1; i <= r; i++) {
                float v = a[i];
                int j = i - 1;
                while (j >= l && a[j] > v) {
                    a[j + 1] = a[j];
                    j--;
                }
                a[j + 1] = v;
            }
            return a[k];
        }
        int mid = l + (r - l) / 2;
        { float t = a[mid]; a[mid] = a[l + 1]; a[l + 1] = t; }
        RF_SORT2(a[l], a[r]);
        RF_SORT2(a[l + 1], a[r]);
        RF_SORT2(a[l], a[l + 1]);
        int i = l + 1;
        int j = r;
        float pivot = a[l + 1];
        for (;;) {
            do { i++; } while (a[i] < pivot);
            do { j--; } while (a[j] > pivot);
            if (j < i) break;
            float t = a[i]; a[i] = a[j]; a[j] = t;
        }
        a[l + 1] = a[j];
        a[j] = pivot;
        if (j == k) return a[k];
        if (j < k) l = j + 1;
        else r = j - 1;
    }
}

static inline void rf_sort_floats(float *a, int n) {
    if (n <= 16) {
        for (int i = 1; i < n; i++) {
            float v = a[i];
            int j = i - 1;
            while (j >= 0 && a[j] > v) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = v;
        }
        return;
    }
    static const int gaps[8] = {701, 301, 132, 57, 23, 10, 4, 1};
    for (int gi = 0; gi < 8; gi++) {
        int gap = gaps[gi];
        for (int i = gap; i < n; i++) {
            float v = a[i];
            int j = i;
            while (j >= gap && a[j - gap] > v) {
                a[j] = a[j - gap];
                j -= gap;
            }
            a[j] = v;
        }
    }
}

static inline float rf_get_median_clean(const float *cache, int x0, const int *kernel, int klen,
                                        float *buf, int k_points) {
    int n = 0;
    for (int kk = 0; kk < klen; kk += 2) {
        const float *src = cache + kernel[kk] + x0;
        int len = kernel[kk + 1] - kernel[kk] + 1;
        for (int i = 0; i < len; i++) buf[n++] = src[i];
    }
    if (k_points == 5) return rf_median5(buf[0], buf[1], buf[2], buf[3], buf[4]);
    if (k_points == 9) return rf_median9(buf);
    return rf_select_clean(buf, k_points, k_points / 2);
}

static inline uint8_t rf_line_has_nan_or_negzero(const float *line, int len) {
    for (int i = 0; i < len; i++) {
        uint32_t bits;
        memcpy(&bits, &line[i], sizeof(bits));
        if ((bits & 0x7FFFFFFFu) > 0x7F800000u || bits == 0x80000000u) return 1;
    }
    return 0;
}

static inline float rf_get_median(const float *cache, int x0, const int *kernel, int klen,
                                  float *above, float *below, int k_points, float guess) {
    int n_above = 0, n_below = 0;
    for (int kk = 0; kk < klen; kk += 2) {
        int p0 = kernel[kk] + x0;
        int p1 = kernel[kk + 1] + x0;
        for (int p = p0; p <= p1; p++) {
            float v = cache[p];
            if (v > guess) above[n_above++] = v;
            else if (v < guess) below[n_below++] = v;
        }
    }
    int half = k_points / 2;
    if (n_above > half) return rf_find_nth_lowest(above, n_above, n_above - half - 1);
    if (n_below > half) return rf_find_nth_lowest(below, n_below, half);
    return guess;
}

static inline float rf_get_nan_aware_median(const float *cache, int x0, const int *kernel, int klen,
                                            float *above, float *below, int k_points, float guess) {
    int n_above = 0, n_below = 0;
    for (int kk = 0; kk < klen; kk += 2) {
        int p0 = kernel[kk] + x0;
        int p1 = kernel[kk + 1] + x0;
        for (int p = p0; p <= p1; p++) {
            float v = cache[p];
            if (isnan(v)) k_points--;
            else if (v > guess) above[n_above++] = v;
            else if (v < guess) below[n_below++] = v;
        }
    }
    if (k_points == 0) return fa_canonical_nan_f32();
    int half = k_points / 2;
    if (n_above > half) return rf_find_nth_lowest(above, n_above, n_above - half - 1);
    if (n_below > half) return rf_find_nth_lowest(below, n_below, half);
    return guess;
}

static void rf_read_line_to_cache(const void *pixels, FaDtype dt, int is_rgb,
                                  size_t pixel_line_p, int xmin_inside, int width_inside,
                                  float *cache, size_t cache_line_p,
                                  int pad_left, int pad_right, int color_channel) {
    size_t start = cache_line_p + (size_t)pad_left;
    size_t src_off = pixel_line_p + (size_t)xmin_inside;
    if (is_rgb) {
        uint32_t shift = (uint32_t)(16 - 8 * color_channel);
        const uint32_t *p = ((const uint32_t *)pixels) + src_off;
        for (int i = 0; i < width_inside; i++) {
            cache[start + (size_t)i] = (float)((p[i] >> shift) & 255u);
        }
    } else if (dt == FA_DTYPE_U8) {
        const uint8_t *p = ((const uint8_t *)pixels) + src_off;
        for (int i = 0; i < width_inside; i++) cache[start + (size_t)i] = (float)p[i];
    } else if (dt == FA_DTYPE_U16) {
        const uint16_t *p = ((const uint16_t *)pixels) + src_off;
        for (int i = 0; i < width_inside; i++) cache[start + (size_t)i] = (float)p[i];
    } else {
        const float *p = ((const float *)pixels) + src_off;
        memcpy(cache + start, p, (size_t)width_inside * sizeof(float));
    }
    if (pad_left > 0) {
        float lv = cache[start];
        for (int i = 0; i < pad_left; i++) cache[cache_line_p + (size_t)i] = lv;
    }
    if (pad_right > 0) {
        size_t end_in = start + (size_t)width_inside;
        float rv = cache[end_in - 1];
        for (int i = 0; i < pad_right; i++) cache[end_in + (size_t)i] = rv;
    }
}

static void rf_read_line_or_pad(const void *pixels, FaDtype dt, int is_rgb,
                                int width, int height, int roi_y,
                                int xmin_inside, int width_inside,
                                float *cache, int cache_width, int cache_height,
                                int pad_left, int pad_right, int color_channel,
                                int kh, int64_t y, uint8_t *line_dirty) {
    int line_in_cache = (int)(y % cache_height);
    if (y < height) {
        rf_read_line_to_cache(pixels, dt, is_rgb, (size_t)y * (size_t)width,
                              xmin_inside, width_inside, cache,
                              (size_t)line_in_cache * (size_t)cache_width,
                              pad_left, pad_right, color_channel);
        uint8_t dirty = (line_dirty != NULL)
            ? rf_line_has_nan_or_negzero(
                  cache + (size_t)line_in_cache * (size_t)cache_width, cache_width)
            : 0;
        if (line_dirty != NULL) line_dirty[line_in_cache] = dirty;
        if (y == 0) {
            for (int prev_y = roi_y - kh / 2; prev_y < 0; prev_y++) {
                int prev_line = cache_height + prev_y;
                memcpy(cache + (size_t)prev_line * (size_t)cache_width,
                       cache, (size_t)cache_width * sizeof(float));
                if (line_dirty != NULL) line_dirty[prev_line] = dirty;
            }
        }
    } else {
        int src_line = (height - 1) % cache_height;
        memcpy(cache + (size_t)line_in_cache * (size_t)cache_width,
               cache + (size_t)src_line * (size_t)cache_width,
               (size_t)cache_width * sizeof(float));
        if (line_dirty != NULL) line_dirty[line_in_cache] = line_dirty[src_line];
    }
}

static void rf_write_line(const float *values, void *pixels, FaDtype dt, int is_rgb,
                          size_t pixel_p, int length, int color_channel) {
    if (is_rgb) {
        uint32_t shift = (uint32_t)(16 - 8 * color_channel);
        uint32_t reset_mask = ~(0xFFu << shift);
        uint32_t *dst = ((uint32_t *)pixels) + pixel_p;
        for (int i = 0; i < length; i++) {
            uint32_t r = (uint32_t)fa_java_float_to_int32(values[i] + 0.5f);
            dst[i] = (dst[i] & reset_mask) | (r << shift);
        }
    } else if (dt == FA_DTYPE_U8) {
        uint8_t *dst = ((uint8_t *)pixels) + pixel_p;
        for (int i = 0; i < length; i++) {
            dst[i] = (uint8_t)(fa_java_float_to_int32(values[i] + 0.5f) & 0xFF);
        }
    } else if (dt == FA_DTYPE_U16) {
        uint16_t *dst = ((uint16_t *)pixels) + pixel_p;
        for (int i = 0; i < length; i++) {
            dst[i] = (uint16_t)(fa_java_float_to_int32(values[i] + 0.5f) & 0xFFFF);
        }
    }
}

PyObject *fa_rank_filter_2d(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL, *radii_obj = NULL;
    int is_rgb = 0, width = 0, height = 0;
    int roi_x = 0, roi_y = 0, roi_w = 0, roi_h = 0;
    int filter_type = 0, color_channel = 0;
    double sign_d = 1.0, threshold_d = 0.0, max_val_d = 255.0;
    if (!PyArg_ParseTuple(args, "OpiiiiiiOidddi",
                          &pix_obj, &is_rgb, &width, &height,
                          &roi_x, &roi_y, &roi_w, &roi_h,
                          &radii_obj, &filter_type, &sign_d, &threshold_d, &max_val_d,
                          &color_channel)) {
        return NULL;
    }

    Py_buffer p_buf, r_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    if (PyObject_GetBuffer(radii_obj, &r_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&p_buf);
        return NULL;
    }

    FaDtype dt = fa_buf_dtype(&p_buf);
    FaDtype r_dt = fa_buf_dtype(&r_buf);
    int ft_ok = (filter_type == RF_MEAN || filter_type == RF_MIN || filter_type == RF_MAX ||
                 filter_type == RF_VARIANCE || filter_type == RF_MEDIAN ||
                 filter_type == RF_OUTLIERS || filter_type == RF_REMOVE_NAN);
    size_t total_px = 0, total_bytes = 0;
    if (!ft_ok ||
        width < 0 || height < 0 ||
        (is_rgb ? (dt != FA_DTYPE_U32 || color_channel < 0 || color_channel > 2)
                : (dt != FA_DTYPE_U8 && dt != FA_DTYPE_U16 && dt != FA_DTYPE_F32)) ||
        (r_dt != FA_DTYPE_I32 && r_dt != FA_DTYPE_I64) ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_mul_size_overflow(total_px, (size_t)p_buf.itemsize, &total_bytes) ||
        (size_t)p_buf.len != total_bytes ||
        fa_buf_overlaps(&p_buf, &r_buf)) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or arguments for rank_filter_2d");
        return NULL;
    }
    if (roi_w <= 0 || roi_h <= 0) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        Py_RETURN_NONE;
    }
    if (width == 0 || height == 0 ||
        roi_x < 0 || roi_y < 0 || roi_x > width - roi_w || roi_y > height - roi_h) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "ROI out of bounds in rank_filter_2d");
        return NULL;
    }

    Py_ssize_t r_len_ss = r_buf.len / r_buf.itemsize;
    if (r_len_ss < 4 || (r_len_ss & 1) != 0 || !fa_dim_fits_int(r_len_ss)) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid line_radii length");
        return NULL;
    }
    int r_len = (int)r_len_ss;

    int kh = (r_len - 2) / 2;
    int64_t kp64 = (r_dt == FA_DTYPE_I32)
        ? (int64_t)((const int32_t *)r_buf.buf)[r_len - 2]
        : ((const int64_t *)r_buf.buf)[r_len - 2];
    int64_t kr64 = (r_dt == FA_DTYPE_I32)
        ? (int64_t)((const int32_t *)r_buf.buf)[r_len - 1]
        : ((const int64_t *)r_buf.buf)[r_len - 1];
    if (kh < 1 || kp64 < 1 || kp64 > INT_MAX || kr64 < 0 || kr64 > (INT_MAX - roi_w) / 2) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid kernel metadata in line_radii");
        return NULL;
    }
    int k_points = (int)kp64;
    int kr = (int)kr64;

    int cache_width = roi_w + 2 * kr;
    int cache_height = kh;
    size_t cache_len;
    /* All stored offsets are int. The float scratch buffers have at most
       cache_len entries and klen is bounded by the supplied radii buffer. */
    if (fa_mul_size_overflow((size_t)cache_width, (size_t)cache_height, &cache_len) ||
        cache_len > INT_MAX || cache_len > SIZE_MAX / sizeof(float) ||
        (size_t)k_points > cache_len) {
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid rank_filter_2d cache dimensions or point count");
        return NULL;
    }
    int klen = 2 * kh;
    int is_float = (dt == FA_DTYPE_F32);

    float *cache = (float *)calloc(cache_len, sizeof(float));
    int *cache_ptrs = (int *)malloc((size_t)klen * sizeof(int));
    float *scratch_vals = is_float ? NULL : (float *)calloc((size_t)roi_w, sizeof(float));
    int wants_med = (filter_type == RF_MEDIAN || filter_type == RF_OUTLIERS ||
                     filter_type == RF_REMOVE_NAN);
    float *med_buf1 = wants_med ? (float *)malloc((size_t)k_points * sizeof(float)) : NULL;
    float *med_buf2 = wants_med ? (float *)malloc((size_t)k_points * sizeof(float)) : NULL;
    int wants_slide = (filter_type == RF_MEDIAN && (k_points & 1) == 1 && k_points > 9 &&
                       !(dt == FA_DTYPE_U8 || is_rgb));
    float *med_rem = wants_slide ? (float *)malloc((size_t)kh * sizeof(float)) : NULL;
    float *med_ins = wants_slide ? (float *)malloc((size_t)kh * sizeof(float)) : NULL;

    int track_dirty = (is_float && filter_type == RF_MEDIAN);
    uint8_t *line_dirty = track_dirty ? (uint8_t *)calloc((size_t)cache_height, 1) : NULL;

    if (!cache || !cache_ptrs || (!is_float && !scratch_vals) ||
        (wants_med && (!med_buf1 || !med_buf2)) ||
        (wants_slide && (!med_rem || !med_ins)) ||
        (track_dirty && !line_dirty)) {
        free(line_dirty);
        free(med_ins);
        free(med_rem);
        free(med_buf2);
        free(med_buf1);
        free(scratch_vals);
        free(cache_ptrs);
        free(cache);
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        return PyErr_NoMemory();
    }

    int64_t sum_pts = 0;
    int radii_ok = 1;
    for (int i = 0; i < kh; i++) {
        int64_t l64 = (r_dt == FA_DTYPE_I32)
            ? (int64_t)((const int32_t *)r_buf.buf)[2 * i]
            : ((const int64_t *)r_buf.buf)[2 * i];
        int64_t r64 = (r_dt == FA_DTYPE_I32)
            ? (int64_t)((const int32_t *)r_buf.buf)[2 * i + 1]
            : ((const int64_t *)r_buf.buf)[2 * i + 1];
        if (l64 > r64 || l64 < -(int64_t)kr || r64 > (int64_t)kr) {
            radii_ok = 0;
            break;
        }
        int lval = (int)l64;
        int rval = (int)r64;
        sum_pts += (int64_t)(rval - lval) + 1;
        cache_ptrs[2 * i] = i * cache_width + kr + lval;
        cache_ptrs[2 * i + 1] = i * cache_width + kr + rval;
    }
    if (!radii_ok || sum_pts != (int64_t)k_points) {
        free(line_dirty);
        free(med_ins);
        free(med_rem);
        free(med_buf2);
        free(med_buf1);
        free(scratch_vals);
        free(cache_ptrs);
        free(cache);
        PyBuffer_Release(&r_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "inconsistent line_radii spans in rank_filter_2d");
        return NULL;
    }

    void *pixels = p_buf.buf;
    int xmin = roi_x - kr;
    int64_t xmax = (int64_t)roi_x + roi_w + kr;
    int pad_left = (xmin < 0) ? -xmin : 0;
    int pad_right = (xmax > width) ? (int)(xmax - width) : 0;
    int xmin_inside = (xmin > 0) ? xmin : 0;
    int xmax_inside = (xmax < width) ? (int)xmax : width;
    int width_inside = xmax_inside - xmin_inside;

    int min_or_max = (filter_type == RF_MIN || filter_type == RF_MAX);
    int min_or_max_or_outliers = (min_or_max || filter_type == RF_OUTLIERS);
    int sum_filter = (filter_type == RF_MEAN || filter_type == RF_VARIANCE);
    int small_kernel = (kr < 2);
    float sign_f = (float)sign_d;
    float threshold_f = (float)threshold_d;
    float max_val_f = (float)max_val_d;
    float *values = is_float ? (float *)pixels : scratch_vals;
    /* Reduce the initial row before multiplying. Subsequent rows move by
       one line, so each unsigned displacement needs at most one wrap. */
    int first_line = (roi_y - kh / 2) % cache_height;
    if (first_line < 0) first_line += cache_height;
    size_t step = (size_t)cache_width * (size_t)first_line;
    double sums[2] = {0.0, 0.0};

    Py_BEGIN_ALLOW_THREADS
    for (int y = roi_y; y < roi_y + roi_h; y++) {
        for (int k = 0; k < klen; k++) {
            size_t p = (size_t)cache_ptrs[k] + step;
            cache_ptrs[k] = (int)(p >= cache_len ? p - cache_len : p);
        }
        step = (size_t)cache_width;

        int64_t y_end_read = (int64_t)y + kh / 2;
        int64_t y_start_read = (y == roi_y) ? roi_y - kh / 2 : y_end_read;
        if (y_start_read < 0) y_start_read = 0;
        for (int64_t y_new = y_start_read; y_new <= y_end_read; y_new++) {
            rf_read_line_or_pad(pixels, dt, is_rgb, width, height, roi_y,
                                xmin_inside, width_inside, cache, cache_width, cache_height,
                                pad_left, pad_right, color_channel, kh, y_new, line_dirty);
        }

        int line_mod = y % cache_height;
        if (line_mod < 0) line_mod += cache_height;
        int cache_line_p = cache_width * line_mod + kr;
        size_t values_p = is_float ? ((size_t)roi_x + (size_t)y * (size_t)width) : 0;
        float maximum = 0.0f;
        float first = cache[cache_line_p];
        float median = isnan(first) ? 0.0f : first;
        int full_calc = 1;

        /* Fast exact O(r) sliding 256-bin histogram for 8-bit/RGB MEDIAN (k_points > 9, odd). */
        if (filter_type == RF_MEDIAN && (dt == FA_DTYPE_U8 || is_rgb) &&
            (k_points & 1) == 1 && k_points > 9) {
            int hist[256];
            memset(hist, 0, sizeof(hist));
            int half = k_points / 2;
            for (int kk = 0; kk < klen; kk += 2) {
                int p0 = cache_ptrs[kk];
                int p1 = cache_ptrs[kk + 1];
                for (int p = p0; p <= p1; p++) hist[(int)cache[p]]++;
            }
            int med_v = 0, lt = 0;
            while (lt + hist[med_v] <= half) {
                lt += hist[med_v];
                med_v++;
            }
            values[0] = (float)med_v;
            for (int x = 1; x < roi_w; x++) {
                for (int kk = 0; kk < klen; kk += 2) {
                    int out_v = (int)cache[cache_ptrs[kk] + (x - 1)];
                    hist[out_v]--;
                    if (out_v < med_v) lt--;
                    int in_v = (int)cache[cache_ptrs[kk + 1] + x];
                    hist[in_v]++;
                    if (in_v < med_v) lt++;
                }
                while (lt > half) {
                    med_v--;
                    lt -= hist[med_v];
                }
                while (lt + hist[med_v] <= half) {
                    lt += hist[med_v];
                    med_v++;
                }
                values[x] = (float)med_v;
            }
            rf_write_line(values, pixels, dt, is_rgb,
                          (size_t)roi_x + (size_t)y * (size_t)width, roi_w, color_channel);
            continue;
        }

        /* Fast exact median path for clean odd kernels (sorting networks for 5/9,
         * 1-pass sorted sliding-window merge for k_points > 9). */
        if (filter_type == RF_MEDIAN && (k_points & 1) == 1) {
            int stripe_clean = 1;
            if (track_dirty) {
                for (int c = 0; c < cache_height; c++) {
                    if (line_dirty[c]) {
                        stripe_clean = 0;
                        break;
                    }
                }
            }
            if (stripe_clean) {
                if (wants_slide && roi_w >= 2) {
                    int half = k_points / 2;
                    float *cur = med_buf1;
                    float *nxt = med_buf2;
                    int n = 0;
                    for (int kk = 0; kk < klen; kk += 2) {
                        const float *src = cache + cache_ptrs[kk];
                        int len = cache_ptrs[kk + 1] - cache_ptrs[kk] + 1;
                        for (int i = 0; i < len; i++) cur[n++] = src[i];
                    }
                    rf_sort_floats(cur, k_points);
                    values[values_p] = cur[half];
                    for (int x = 1; x < roi_w; x++) {
                        for (int i = 0; i < kh; i++) {
                            med_rem[i] = cache[cache_ptrs[2 * i] + (x - 1)];
                            med_ins[i] = cache[cache_ptrs[2 * i + 1] + x];
                        }
                        rf_sort_floats(med_rem, kh);
                        rf_sort_floats(med_ins, kh);
                        int si = 0, ri = 0, ii = 0, di = 0;
                        while (si < k_points) {
                            float sv = cur[si];
                            if (ri < kh && sv == med_rem[ri]) {
                                si++;
                                ri++;
                                continue;
                            }
                            while (ii < kh && med_ins[ii] < sv) {
                                nxt[di++] = med_ins[ii++];
                            }
                            nxt[di++] = sv;
                            si++;
                        }
                        while (ii < kh) {
                            nxt[di++] = med_ins[ii++];
                        }
                        float *tmp = cur;
                        cur = nxt;
                        nxt = tmp;
                        values[values_p + (size_t)x] = cur[half];
                    }
                } else {
                    for (int x = 0; x < roi_w; x++, values_p++) {
                        values[values_p] = rf_get_median_clean(
                            cache, x, cache_ptrs, klen, med_buf1, k_points);
                    }
                }
                if (!is_float) {
                    rf_write_line(values, pixels, dt, is_rgb,
                                  (size_t)roi_x + (size_t)y * (size_t)width, roi_w, color_channel);
                }
                continue;
            }
        }

        for (int x = 0; x < roi_w; x++, values_p++) {
            if (full_calc) {
                full_calc = small_kernel;
                if (min_or_max_or_outliers) {
                    maximum = rf_get_area_max(cache, x, cache_ptrs, klen, 0, -FLT_MAX, sign_f);
                }
                if (min_or_max) {
                    values[values_p] = maximum * sign_f;
                    continue;
                }
                if (sum_filter) {
                    rf_get_area_sums(cache, x, cache_ptrs, klen, sums);
                }
            } else {
                if (min_or_max_or_outliers) {
                    float new_max = rf_get_side_max(cache, x, cache_ptrs, klen, 1, sign_f);
                    if (new_max >= maximum) {
                        maximum = new_max;
                    } else {
                        float rem = rf_get_side_max(cache, x, cache_ptrs, klen, 0, sign_f);
                        if (rem >= maximum) {
                            maximum = rf_get_area_max(cache, x, cache_ptrs, klen, 1, new_max, sign_f);
                        }
                    }
                    if (min_or_max) {
                        values[values_p] = maximum * sign_f;
                        continue;
                    }
                } else if (sum_filter) {
                    rf_add_side_sums(cache, x, cache_ptrs, klen, sums);
                    if (isnan(sums[0])) full_calc = 1;
                }
            }

            if (sum_filter) {
                if (filter_type == RF_MEAN) {
                    values[values_p] = (float)(sums[0] / (double)k_points);
                } else {
                    float val = (float)((sums[1] - sums[0] * sums[0] / (double)k_points) /
                                        (double)k_points);
                    if (val > max_val_f) val = max_val_f;
                    if (val < 0.0f) val = 0.0f;
                    values[values_p] = val;
                }
            } else if (filter_type == RF_MEDIAN) {
                if (is_float) {
                    float px = values[values_p];
                    if (isnan(px)) {
                        values[values_p] = fa_canonical_nan_f32();
                        continue;
                    }
                    median = rf_get_nan_aware_median(cache, x, cache_ptrs, klen,
                                                     med_buf1, med_buf2, k_points, px);
                } else {
                    median = rf_get_median(cache, x, cache_ptrs, klen,
                                           med_buf1, med_buf2, k_points, median);
                }
                values[values_p] = median;
            } else if (filter_type == RF_OUTLIERS) {
                float v = cache[cache_line_p + x];
                float limit = v * sign_f + threshold_f;
                if (limit < maximum) {
                    median = rf_get_median(cache, x, cache_ptrs, klen,
                                           med_buf1, med_buf2, k_points, median);
                    if (limit < median * sign_f) {
                        v = median;
                    }
                }
                values[values_p] = v;
            } else if (filter_type == RF_REMOVE_NAN) {
                float px = values[values_p];
                if (isnan(px)) {
                    values[values_p] = rf_get_nan_aware_median(
                        cache, x, cache_ptrs, klen, med_buf1, med_buf2, k_points, median);
                } else {
                    median = px;
                }
            }
        }

        if (!is_float) {
            rf_write_line(values, pixels, dt, is_rgb,
                          (size_t)roi_x + (size_t)y * (size_t)width, roi_w, color_channel);
        }
    }
    Py_END_ALLOW_THREADS

    free(line_dirty);
    free(med_ins);
    free(med_rem);
    free(med_buf2);
    free(med_buf1);
    free(scratch_vals);
    free(cache_ptrs);
    free(cache);
    PyBuffer_Release(&r_buf);
    PyBuffer_Release(&p_buf);
    Py_RETURN_NONE;
}

/* =========================================================================
 * 4. line_slide_parabola & filter1d_parabola (BackgroundSubtracter.java)
 * ========================================================================= */
static int line_slide_parabola_impl(float *pixels, ptrdiff_t start, ptrdiff_t inc, int length,
                                    float coeff2, float *cache, int32_t *next_point,
                                    float curvature_slack, int search_limit_delay,
                                    float *corrected_edges, int *stuck_i1) {
    float min_value = FLT_MAX;
    int lastpoint = 0;
    int first_corner = length - 1;
    int last_corner = 0;
    float curvature_test = curvature_slack * coeff2;

    float v_prev1 = 0.0f, v_prev2 = 0.0f;
    for (int i = 0; i < length; i++) {
        float v = pixels[start + (ptrdiff_t)i * inc];
        cache[i] = v;
        if (v < min_value) min_value = v;
        if (i >= 2) {
            float d2 = ((v_prev1 + v_prev1) - v_prev2) - v;
            if (d2 < curvature_test) {
                next_point[lastpoint] = i - 1;
                lastpoint = i - 1;
            }
        }
        v_prev2 = v_prev1;
        v_prev1 = v;
    }
    next_point[lastpoint] = length - 1;
    next_point[length - 1] = INT32_MAX;

    int i1 = 0;
    while (i1 < length - 1) {
        float v1 = cache[i1];
        float min_slope = FLT_MAX;
        int i2 = 0;
        int search_to = length;
        int64_t recalc = 0;
        for (int j = next_point[i1]; j < search_to; j = next_point[j], recalc++) {
            float v2 = cache[j];
            float diff_ji = (float)(j - i1);
            float slope = (v2 - v1) / diff_ji + coeff2 * diff_ji;
            if (slope < min_slope) {
                min_slope = slope;
                i2 = j;
                recalc = search_limit_delay;
            }
            if (recalc == 0) {
                double b = (double)((0.5f * min_slope) / coeff2);
                double term = b * b + (double)((v1 - min_value) / coeff2);
                double root = b + ((term >= 0.0) ? sqrt(term) : (double)NAN) + 1.0;
                int32_t jint_root = fa_java_double_to_int32(root);
                int32_t max_search = (int32_t)((uint32_t)i1 + (uint32_t)jint_root);
                if (max_search < search_to && max_search > 0) {
                    search_to = max_search;
                }
            }
        }
        if (i2 <= i1) {
            *stuck_i1 = i1;
            return -2;
        }
        if (i1 == 0) first_corner = i2;
        if (i2 == length - 1) last_corner = i1;
        ptrdiff_t p = start + (ptrdiff_t)(i1 + 1) * inc;
        for (int j2 = i1 + 1; j2 < i2; j2++, p += inc) {
            float dj = (float)(j2 - i1);
            pixels[p] = v1 + dj * (min_slope - dj * coeff2);
        }
        i1 = i2;
    }

    if (corrected_edges != NULL) {
        if (4LL * first_corner >= length) first_corner = 0;
        if (4LL * (length - 1 - last_corner) >= length) last_corner = length - 1;
        float v1 = cache[first_corner];
        float v2 = cache[last_corner];
        float denom = (float)(last_corner - first_corner);
        float slope = (v2 - v1) / denom;
        float value0 = v1 - slope * (float)first_corner;
        float coeff6 = 0.0f;
        float mid = 0.5f * (float)((int64_t)last_corner + first_corner);
        int i_lo = (int)((length + 2LL) / 3);
        int i_hi = (int)((2LL * length) / 3);
        for (int i = i_lo; i <= i_hi; i++) {
            float dx = ((float)i - mid) * 2.0f / denom;
            float poly6 = dx * dx * dx * dx * dx * dx - 1.0f;
            if (cache[i] < value0 + slope * (float)i + coeff6 * poly6) {
                coeff6 = -(value0 + slope * (float)i - cache[i]) / poly6;
            }
        }
        float dx0 = ((float)first_corner - mid) * 2.0f / denom;
        float p6_0 = dx0 * dx0 * dx0 * dx0 * dx0 * dx0 - 1.0f;
        corrected_edges[0] = value0 + coeff6 * p6_0 +
                             coeff2 * (float)first_corner * (float)first_corner;
        float dx1 = ((float)last_corner - mid) * 2.0f / denom;
        float p6_1 = dx1 * dx1 * dx1 * dx1 * dx1 * dx1 - 1.0f;
        float tail = (float)(length - 1 - last_corner);
        corrected_edges[1] = value0 + (float)(length - 1) * slope +
                             coeff6 * p6_1 + coeff2 * tail * tail;
    }
    return 0;
}

PyObject *fa_line_slide_parabola(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL;
    Py_ssize_t start = 0, inc = 0;
    int length = 0, search_limit_delay = -3, want_edges = 0;
    double coeff2_d = 0.0, slack_d = 1.999;
    if (!PyArg_ParseTuple(args, "Onnid|dip",
                          &pix_obj, &start, &inc, &length,
                          &coeff2_d, &slack_d, &search_limit_delay, &want_edges)) {
        return NULL;
    }

    Py_buffer p_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    if (fa_buf_dtype(&p_buf) != FA_DTYPE_F32 || length < 1) {
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid arguments for line_slide_parabola");
        return NULL;
    }
    Py_ssize_t n_px = p_buf.len / 4;
    Py_ssize_t span = (Py_ssize_t)(length - 1);
    int idx_oob = (start < 0 || start >= n_px);
    if (!idx_oob && span > 0) {
        if (inc > 0) {
            if (span > (n_px - 1 - start) / inc) idx_oob = 1;
        } else if (inc < 0) {
            if (inc == PY_SSIZE_T_MIN || span > start / (-inc)) idx_oob = 1;
        }
    }
    if (idx_oob) {
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_IndexError, "line_slide_parabola indices out of bounds");
        return NULL;
    }

    /* With a zero stride, the pixel buffer does not bound the scratch size. */
    size_t cache_bytes, index_bytes;
    if (fa_mul_size_overflow((size_t)length, sizeof(float), &cache_bytes) ||
        fa_mul_size_overflow((size_t)length, sizeof(int32_t), &index_bytes)) {
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_OverflowError, "line_slide_parabola scratch size overflow");
        return NULL;
    }
    float *cache = (float *)malloc(cache_bytes);
    int32_t *next_point = (int32_t *)malloc(index_bytes);
    if (!cache || !next_point) {
        free(next_point);
        free(cache);
        PyBuffer_Release(&p_buf);
        return PyErr_NoMemory();
    }

    float *pixels = (float *)p_buf.buf;
    float edges[2] = {0.0f, 0.0f};
    int stuck_i1 = 0;
    int rc = 0;

    Py_BEGIN_ALLOW_THREADS
    rc = line_slide_parabola_impl(pixels, (ptrdiff_t)start, (ptrdiff_t)inc, length,
                                  (float)coeff2_d, cache, next_point,
                                  (float)slack_d, search_limit_delay,
                                  want_edges ? edges : NULL, &stuck_i1);
    Py_END_ALLOW_THREADS

    free(next_point);
    free(cache);
    PyBuffer_Release(&p_buf);

    if (rc == -2) {
        PyErr_Format(PyExc_RuntimeError,
                     "BackgroundSubtracter.lineSlideParabola:428-455 cannot advance from point "
                     "%d of %d: every candidate slope was NaN, which ij1 answers with "
                     "an infinite loop", stuck_i1, length);
        return NULL;
    }
    if (want_edges) {
        return Py_BuildValue("(ff)", edges[0], edges[1]);
    }
    Py_RETURN_NONE;
}

PyObject *fa_filter1d_parabola(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL;
    int width = 0, height = 0, direction = 0, search_limit_delay = -3;
    double coeff2_d = 0.0, slack_d = 1.999;
    if (!PyArg_ParseTuple(args, "Oiiiddi",
                          &pix_obj, &width, &height, &direction,
                          &coeff2_d, &slack_d, &search_limit_delay)) {
        return NULL;
    }

    Py_buffer p_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    size_t total_px = 0;
    if (width < 0 || height < 0 || direction < 0 || direction > 5 ||
        fa_buf_dtype(&p_buf) != FA_DTYPE_F32 ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        (size_t)(p_buf.len / 4) != total_px) {
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffer or arguments for filter1d_parabola");
        return NULL;
    }

    if (width < 1 || height < 1) {
        PyBuffer_Release(&p_buf);
        Py_RETURN_NONE;
    }
    int max_len = (width > height) ? width : height;
    float *cache = (float *)malloc((size_t)max_len * sizeof(float));
    int32_t *next_point = (int32_t *)malloc((size_t)max_len * sizeof(int32_t));
    if (!cache || !next_point) {
        free(next_point);
        free(cache);
        PyBuffer_Release(&p_buf);
        return PyErr_NoMemory();
    }

    float *pixels = (float *)p_buf.buf;
    float coeff2 = (float)coeff2_d;
    float slack = (float)slack_d;
    int rc = 0;
    int stuck_i1 = 0, stuck_len = 0;

    Py_BEGIN_ALLOW_THREADS
    int start_line = 0, n_lines = 0;
    ptrdiff_t line_inc = 0, point_inc = 0;
    int length = 0;
    if (direction == 0) {
        n_lines = height; line_inc = width; point_inc = 1; length = width;
    } else if (direction == 1) {
        n_lines = width; line_inc = 1; point_inc = width; length = height;
    } else if (direction == 2) {
        n_lines = width - 2; line_inc = 1; point_inc = (ptrdiff_t)width + 1;
    } else if (direction == 3) {
        start_line = 1; n_lines = height - 2; line_inc = width; point_inc = (ptrdiff_t)width + 1;
    } else if (direction == 4) {
        start_line = 2; n_lines = width; line_inc = 1; point_inc = (ptrdiff_t)width - 1;
    } else if (direction == 5) {
        start_line = 0; n_lines = height - 2; line_inc = width; point_inc = (ptrdiff_t)width - 1;
    }

    for (int i = start_line; i < n_lines; i++) {
        ptrdiff_t start_pixel = (ptrdiff_t)i * line_inc;
        if (direction == 5) start_pixel += (ptrdiff_t)(width - 1);
        if (direction == 2) length = (height < width - i) ? height : (width - i);
        else if (direction == 3) length = (width < height - i) ? width : (height - i);
        else if (direction == 4) length = (height < i + 1) ? height : (i + 1);
        else if (direction == 5) length = (width < height - i) ? width : (height - i);
        if (length < 1) continue;
        rc = line_slide_parabola_impl(pixels, start_pixel, point_inc, length,
                                      coeff2, cache, next_point, slack, search_limit_delay,
                                      NULL, &stuck_i1);
        if (rc != 0) {
            stuck_len = length;
            break;
        }
    }
    Py_END_ALLOW_THREADS

    free(next_point);
    free(cache);
    PyBuffer_Release(&p_buf);

    if (rc == -2) {
        PyErr_Format(PyExc_RuntimeError,
                     "BackgroundSubtracter.lineSlideParabola:428-455 cannot advance from point "
                     "%d of %d: every candidate slope was NaN, which ij1 answers with "
                     "an infinite loop", stuck_i1, stuck_len);
        return NULL;
    }
    Py_RETURN_NONE;
}
