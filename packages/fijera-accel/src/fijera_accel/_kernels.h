#ifndef FIJERA_ACCEL_KERNELS_H
#define FIJERA_ACCEL_KERNELS_H

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#if defined(_MSC_VER)
#pragma fp_contract(off)
#elif defined(__clang__)
#pragma STDC FP_CONTRACT OFF
#endif

typedef enum {
    FA_DTYPE_UNKNOWN = 0,
    FA_DTYPE_BOOL,
    FA_DTYPE_U8,
    FA_DTYPE_I8,
    FA_DTYPE_U16,
    FA_DTYPE_I16,
    FA_DTYPE_U32,
    FA_DTYPE_I32,
    FA_DTYPE_U64,
    FA_DTYPE_I64,
    FA_DTYPE_F32,
    FA_DTYPE_F64
} FaDtype;

static inline bool fa_is_little_endian(void) {
    const uint16_t x = 1;
    return *((const uint8_t *)&x) == 1;
}

static inline FaDtype fa_buf_dtype(const Py_buffer *b) {
    if (b->format == NULL) {
        return (b->itemsize == 1) ? FA_DTYPE_U8 : FA_DTYPE_UNKNOWN;
    }
    const char *fmt = b->format;
    char prefix = '\0';
    if (fmt[0] == '@' || fmt[0] == '=' || fmt[0] == '<' || fmt[0] == '>' || fmt[0] == '!') {
        prefix = fmt[0];
        fmt++;
    }
    if (prefix == '<' && !fa_is_little_endian()) return FA_DTYPE_UNKNOWN;
    if ((prefix == '>' || prefix == '!') && fa_is_little_endian()) return FA_DTYPE_UNKNOWN;
    if (fmt[0] == '\0' || fmt[1] != '\0') return FA_DTYPE_UNKNOWN;

    char code = fmt[0];
    Py_ssize_t sz = b->itemsize;
    switch (code) {
        case '?': return (sz == 1) ? FA_DTYPE_BOOL : FA_DTYPE_UNKNOWN;
        case 'B': return (sz == 1) ? FA_DTYPE_U8 : FA_DTYPE_UNKNOWN;
        case 'b': return (sz == 1) ? FA_DTYPE_I8 : FA_DTYPE_UNKNOWN;
        case 'H': return (sz == 2) ? FA_DTYPE_U16 : FA_DTYPE_UNKNOWN;
        case 'h': return (sz == 2) ? FA_DTYPE_I16 : FA_DTYPE_UNKNOWN;
        case 'I':
        case 'L':
            if (sz == 4) return FA_DTYPE_U32;
            if (sz == 8) return FA_DTYPE_U64;
            return FA_DTYPE_UNKNOWN;
        case 'i':
        case 'l':
            if (sz == 4) return FA_DTYPE_I32;
            if (sz == 8) return FA_DTYPE_I64;
            return FA_DTYPE_UNKNOWN;
        case 'Q': return (sz == 8) ? FA_DTYPE_U64 : FA_DTYPE_UNKNOWN;
        case 'q': return (sz == 8) ? FA_DTYPE_I64 : FA_DTYPE_UNKNOWN;
        case 'f': return (sz == 4) ? FA_DTYPE_F32 : FA_DTYPE_UNKNOWN;
        case 'd': return (sz == 8) ? FA_DTYPE_F64 : FA_DTYPE_UNKNOWN;
        default: return FA_DTYPE_UNKNOWN;
    }
}

static inline int32_t fa_java_double_to_int32(double v) {
    if (isnan(v)) return 0;
    if (v >= 2147483647.0) return INT32_MAX;
    if (v <= -2147483648.0) return INT32_MIN;
    return (int32_t)v;
}

static inline int32_t fa_java_float_to_int32(float v) {
    if (isnan(v)) return 0;
    if (v >= 2147483648.0f) return INT32_MAX;
    if (v <= -2147483648.0f) return INT32_MIN;
    return (int32_t)v;
}

static inline int32_t fa_float_to_int_bits(float v) {
    if (isnan(v)) return (int32_t)0x7FC00000;
    int32_t bits;
    memcpy(&bits, &v, sizeof(bits));
    return bits;
}

static inline float fa_int_bits_to_float(int32_t bits) {
    float v;
    memcpy(&v, &bits, sizeof(v));
    return v;
}

static inline float fa_canonical_nan_f32(void) {
    return fa_int_bits_to_float(0x7FC00000);
}

static inline int fa_dim_fits_int(Py_ssize_t d) {
    return (d >= 0 && d <= (Py_ssize_t)INT_MAX);
}

static inline int fa_mul_size_overflow(size_t a, size_t b, size_t *out) {
    if (a != 0 && b > SIZE_MAX / a) return 1;
    *out = a * b;
    return 0;
}

static inline int fa_add_i64_overflow(int64_t a, int64_t b, int64_t *out) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;
    *out = a + b;
    return 0;
}

static inline int fa_mul_i64_overflow(int64_t a, int64_t b, int64_t *out) {
    if (a == 0 || b == 0) {
        *out = 0;
        return 0;
    }
    if (a > 0) {
        if (b > 0) {
            if (a > INT64_MAX / b) return 1;
        } else {
            if (b < INT64_MIN / a) return 1;
        }
    } else {
        if (b > 0) {
            if (a < INT64_MIN / b) return 1;
        } else {
            if (a < INT64_MAX / b) return 1;
        }
    }
    *out = a * b;
    return 0;
}

static inline int fa_ranges_overlap(const void *a, size_t a_len, const void *b, size_t b_len) {
    if (a_len == 0 || b_len == 0 || a == NULL || b == NULL) return 0;
    uintptr_t a0 = (uintptr_t)a;
    uintptr_t b0 = (uintptr_t)b;
    return (a0 <= b0) ? ((size_t)(b0 - a0) < a_len) : ((size_t)(a0 - b0) < b_len);
}

static inline int fa_buf_overlaps(const Py_buffer *a, const Py_buffer *b) {
    if (a->len <= 0 || b->len <= 0) return 0;
    return fa_ranges_overlap(a->buf, (size_t)a->len, b->buf, (size_t)b->len);
}

static inline int fa_strided_buf_overlaps(const Py_buffer *a, const Py_buffer *b) {
    if (a->len <= 0 || b->len <= 0 || a->buf == NULL || b->buf == NULL) return 0;
    int64_t a_lo = 0, a_hi = 0;
    for (int d = 0; d < a->ndim; d++) {
        if (a->shape[d] <= 1) continue;
        int64_t span = 0;
        if (fa_mul_i64_overflow((int64_t)(a->shape[d] - 1), (int64_t)a->strides[d], &span)) return 1;
        if (span < 0) {
            if (fa_add_i64_overflow(a_lo, span, &a_lo)) return 1;
        } else {
            if (fa_add_i64_overflow(a_hi, span, &a_hi)) return 1;
        }
    }
    int64_t b_lo = 0, b_hi = 0;
    for (int d = 0; d < b->ndim; d++) {
        if (b->shape[d] <= 1) continue;
        int64_t span = 0;
        if (fa_mul_i64_overflow((int64_t)(b->shape[d] - 1), (int64_t)b->strides[d], &span)) return 1;
        if (span < 0) {
            if (fa_add_i64_overflow(b_lo, span, &b_lo)) return 1;
        } else {
            if (fa_add_i64_overflow(b_hi, span, &b_hi)) return 1;
        }
    }
    int64_t a_end_off = 0, b_end_off = 0;
    if (fa_add_i64_overflow(a_hi, (int64_t)a->itemsize, &a_end_off) ||
        fa_add_i64_overflow(b_hi, (int64_t)b->itemsize, &b_end_off)) return 1;
    if (a_end_off < a_lo || b_end_off < b_lo) return 1;
    uintptr_t a0 = (uintptr_t)a->buf + (uintptr_t)(intptr_t)a_lo;
    uintptr_t b0 = (uintptr_t)b->buf + (uintptr_t)(intptr_t)b_lo;
    size_t a_len = (size_t)((uint64_t)a_end_off - (uint64_t)a_lo);
    size_t b_len = (size_t)((uint64_t)b_end_off - (uint64_t)b_lo);
    return (a0 <= b0) ? ((size_t)(b0 - a0) < a_len) : ((size_t)(a0 - b0) < b_len);
}

static inline int64_t fa_double_to_i64_safe(double v) {
    if (isnan(v)) return 0;
    if (v >= 9223372036854775808.0) return INT64_MAX;
    if (v <= -9223372036854775808.0) return INT64_MIN;
    return (int64_t)v;
}

/* Kernel entry points implemented in sibling .c units */
PyObject *fa_jpeg_encode_scan(PyObject *self, PyObject *args);
PyObject *fa_edm_float(PyObject *self, PyObject *args);

PyObject *fa_maxfinder_analyze_and_mark(PyObject *self, PyObject *args);
PyObject *fa_maxfinder_cleanup_maxima(PyObject *self, PyObject *args);
PyObject *fa_maxfinder_process_level(PyObject *self, PyObject *args);
PyObject *fa_maxfinder_watershed_segment(PyObject *self, PyObject *args);
PyObject *fa_maxfinder_cleanup_extra_lines(PyObject *self, PyObject *args);

PyObject *fa_flood_fill_4(PyObject *self, PyObject *args);
PyObject *fa_flood_fill_8(PyObject *self, PyObject *args);
PyObject *fa_flood_fill_particle(PyObject *self, PyObject *args);

PyObject *fa_binary_thin_pass(PyObject *self, PyObject *args);
PyObject *fa_binary_skeletonize_loop(PyObject *self, PyObject *args);

PyObject *fa_composite_render_u16(PyObject *self, PyObject *args);
PyObject *fa_composite_render_u8(PyObject *self, PyObject *args);

PyObject *fa_convolve_float_2d(PyObject *self, PyObject *args);
PyObject *fa_gaussian_blur_lines(PyObject *self, PyObject *args);
PyObject *fa_rank_filter_2d(PyObject *self, PyObject *args);
PyObject *fa_line_slide_parabola(PyObject *self, PyObject *args);
PyObject *fa_filter1d_parabola(PyObject *self, PyObject *args);

PyObject *fa_bicubic_resample(PyObject *self, PyObject *args);
PyObject *fa_fht_dfht3_rows(PyObject *self, PyObject *args);
PyObject *fa_stats_histogram_ordered(PyObject *self, PyObject *args);

#endif /* FIJERA_ACCEL_KERNELS_H */
