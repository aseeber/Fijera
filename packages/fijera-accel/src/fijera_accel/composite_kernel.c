#include "_kernels.h"

#define COMP_SUM    0
#define COMP_MAX    1
#define COMP_MIN    2
#define COMP_INVERT 3
#define COMP_TILE   512

typedef struct {
    Py_buffer p_buf;
    Py_buffer d_buf;
    Py_buffer pal_buf;
    bool have_p;
    bool have_d;
    bool have_pal;
    const void *plane;
    const uint8_t *dlut;
    const uint8_t *pal;
} CompChan;

static PyObject *composite_render_impl(PyObject *args, int is_u16) {
    PyObject *planes_obj = NULL, *dluts_obj = NULL, *pals_obj = NULL, *out_obj = NULL;
    int mode = 0;
    if (!PyArg_ParseTuple(args, "OOOiO", &planes_obj, &dluts_obj, &pals_obj, &mode, &out_obj)) {
        return NULL;
    }
    if (mode < COMP_SUM || mode > COMP_INVERT) {
        PyErr_SetString(PyExc_ValueError, "composite mode must be 0..3");
        return NULL;
    }

    Py_buffer out_buf;
    if (PyObject_GetBuffer(out_obj, &out_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    if (fa_buf_dtype(&out_buf) != FA_DTYPE_U32 || out_buf.ndim != 2) {
        PyBuffer_Release(&out_buf);
        PyErr_SetString(PyExc_ValueError, "out_u32 must be 2D C-contiguous uint32");
        return NULL;
    }

    PyObject *p_seq = PySequence_Fast(planes_obj, "planes must be a sequence");
    PyObject *d_seq = PySequence_Fast(dluts_obj, "disp_luts must be a sequence");
    PyObject *pal_seq = PySequence_Fast(pals_obj, "palettes must be a sequence");
    if (!p_seq || !d_seq || !pal_seq) {
        Py_XDECREF(p_seq);
        Py_XDECREF(d_seq);
        Py_XDECREF(pal_seq);
        PyBuffer_Release(&out_buf);
        return NULL;
    }

    Py_ssize_t n_ch = PySequence_Fast_GET_SIZE(p_seq);
    if (PySequence_Fast_GET_SIZE(d_seq) != n_ch || PySequence_Fast_GET_SIZE(pal_seq) != n_ch) {
        Py_DECREF(p_seq);
        Py_DECREF(d_seq);
        Py_DECREF(pal_seq);
        PyBuffer_Release(&out_buf);
        PyErr_SetString(PyExc_ValueError, "planes, disp_luts, palettes lengths must match");
        return NULL;
    }

    Py_ssize_t h = out_buf.shape[0];
    Py_ssize_t w = out_buf.shape[1];
    size_t total_px = 0;
    if (h < 0 || w < 0 || n_ch > 1000000 ||
        fa_mul_size_overflow((size_t)h, (size_t)w, &total_px)) {
        Py_DECREF(p_seq);
        Py_DECREF(d_seq);
        Py_DECREF(pal_seq);
        PyBuffer_Release(&out_buf);
        PyErr_SetString(PyExc_ValueError, "invalid dimensions or channel count");
        return NULL;
    }
    uint32_t *out = (uint32_t *)out_buf.buf;

    if (n_ch == 0) {
        uint32_t fill = (mode == COMP_MIN || mode == COMP_INVERT) ? 0xFFFFFFFFu : 0xFF000000u;
        Py_BEGIN_ALLOW_THREADS
        for (size_t i = 0; i < total_px; i++) out[i] = fill;
        Py_END_ALLOW_THREADS
        Py_DECREF(p_seq);
        Py_DECREF(d_seq);
        Py_DECREF(pal_seq);
        PyBuffer_Release(&out_buf);
        Py_RETURN_NONE;
    }

    CompChan *chans = (CompChan *)calloc((size_t)n_ch, sizeof(CompChan));
    if (!chans) {
        Py_DECREF(p_seq);
        Py_DECREF(d_seq);
        Py_DECREF(pal_seq);
        PyBuffer_Release(&out_buf);
        return PyErr_NoMemory();
    }

    FaDtype want_plane_dt = is_u16 ? FA_DTYPE_U16 : FA_DTYPE_U8;
    Py_ssize_t want_dlut_len = is_u16 ? 65536 : 256;
    int ok = 1;
    for (Py_ssize_t c = 0; c < n_ch && ok; c++) {
        if (PyObject_GetBuffer(PySequence_Fast_GET_ITEM(p_seq, c), &chans[c].p_buf,
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
            ok = 0; break;
        }
        chans[c].have_p = true;
        if (PyObject_GetBuffer(PySequence_Fast_GET_ITEM(d_seq, c), &chans[c].d_buf,
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        chans[c].have_d = true;
        if (PyObject_GetBuffer(PySequence_Fast_GET_ITEM(pal_seq, c), &chans[c].pal_buf,
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        chans[c].have_pal = true;

        if (fa_buf_dtype(&chans[c].p_buf) != want_plane_dt ||
            chans[c].p_buf.ndim != 2 ||
            chans[c].p_buf.shape[0] != h || chans[c].p_buf.shape[1] != w ||
            fa_buf_dtype(&chans[c].d_buf) != FA_DTYPE_U8 ||
            chans[c].d_buf.len != want_dlut_len ||
            fa_buf_dtype(&chans[c].pal_buf) != FA_DTYPE_U8 ||
            chans[c].pal_buf.len != 768 ||
            fa_buf_overlaps(&out_buf, &chans[c].p_buf) ||
            fa_buf_overlaps(&out_buf, &chans[c].d_buf) ||
            fa_buf_overlaps(&out_buf, &chans[c].pal_buf)) {
            PyErr_SetString(PyExc_ValueError, "invalid or overlapping channel/LUT/palette buffer");
            ok = 0;
            break;
        }
        chans[c].plane = chans[c].p_buf.buf;
        chans[c].dlut = (const uint8_t *)chans[c].d_buf.buf;
        chans[c].pal = (const uint8_t *)chans[c].pal_buf.buf;
    }

    uint8_t *u8_rgb_luts = NULL;
    if (ok && !is_u16) {
        u8_rgb_luts = (uint8_t *)malloc((size_t)n_ch * 768);
        if (!u8_rgb_luts) {
            ok = 0;
            PyErr_NoMemory();
        }
    }

    if (ok) {
        Py_BEGIN_ALLOW_THREADS
        if (!is_u16) {
            /* Pre-compose 256-entry RGB LUT per 8-bit channel: fits wholly in L1 cache. */
            for (Py_ssize_t c = 0; c < n_ch; c++) {
                const uint8_t *dlut = chans[c].dlut;
                const uint8_t *pal = chans[c].pal;
                uint8_t *rl = u8_rgb_luts + (size_t)c * 768;
                uint8_t *gl = rl + 256;
                uint8_t *bl = rl + 512;
                for (int v = 0; v < 256; v++) {
                    int idx3 = (int)dlut[v] * 3;
                    rl[v] = pal[idx3];
                    gl[v] = pal[idx3 + 1];
                    bl[v] = pal[idx3 + 2];
                }
            }
            if (mode == COMP_SUM) {
                uint32_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n * sizeof(uint32_t));
                    memset(ag, 0, n * sizeof(uint32_t));
                    memset(ab, 0, n * sizeof(uint32_t));
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint8_t *src = ((const uint8_t *)chans[c].plane) + base;
                        const uint8_t *rl = u8_rgb_luts + (size_t)c * 768;
                        const uint8_t *gl = rl + 256;
                        const uint8_t *bl = rl + 512;
                        for (size_t k = 0; k < n; k++) {
                            uint8_t v = src[k];
                            ar[k] += rl[v];
                            ag[k] += gl[v];
                            ab[k] += bl[v];
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        uint32_t r = (ar[k] > 255u) ? 255u : ar[k];
                        uint32_t g = (ag[k] > 255u) ? 255u : ag[k];
                        uint32_t b = (ab[k] > 255u) ? 255u : ab[k];
                        dst[k] = 0xFF000000u | (r << 16) | (g << 8) | b;
                    }
                }
            } else if (mode == COMP_MAX) {
                uint8_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n);
                    memset(ag, 0, n);
                    memset(ab, 0, n);
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint8_t *src = ((const uint8_t *)chans[c].plane) + base;
                        const uint8_t *rl = u8_rgb_luts + (size_t)c * 768;
                        const uint8_t *gl = rl + 256;
                        const uint8_t *bl = rl + 512;
                        for (size_t k = 0; k < n; k++) {
                            uint8_t v = src[k];
                            uint8_t rv = rl[v], gv = gl[v], bv = bl[v];
                            if (rv > ar[k]) ar[k] = rv;
                            if (gv > ag[k]) ag[k] = gv;
                            if (bv > ab[k]) ab[k] = bv;
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        dst[k] = 0xFF000000u | ((uint32_t)ar[k] << 16) |
                                 ((uint32_t)ag[k] << 8) | (uint32_t)ab[k];
                    }
                }
            } else if (mode == COMP_MIN) {
                uint8_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 255, n);
                    memset(ag, 255, n);
                    memset(ab, 255, n);
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint8_t *src = ((const uint8_t *)chans[c].plane) + base;
                        const uint8_t *rl = u8_rgb_luts + (size_t)c * 768;
                        const uint8_t *gl = rl + 256;
                        const uint8_t *bl = rl + 512;
                        for (size_t k = 0; k < n; k++) {
                            uint8_t v = src[k];
                            uint8_t rv = rl[v], gv = gl[v], bv = bl[v];
                            if (rv < ar[k]) ar[k] = rv;
                            if (gv < ag[k]) ag[k] = gv;
                            if (bv < ab[k]) ab[k] = bv;
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        dst[k] = 0xFF000000u | ((uint32_t)ar[k] << 16) |
                                 ((uint32_t)ag[k] << 8) | (uint32_t)ab[k];
                    }
                }
            } else { /* COMP_INVERT */
                int32_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                int32_t offset = (int32_t)(n_ch - 1) * 255;
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n * sizeof(int32_t));
                    memset(ag, 0, n * sizeof(int32_t));
                    memset(ab, 0, n * sizeof(int32_t));
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint8_t *src = ((const uint8_t *)chans[c].plane) + base;
                        const uint8_t *rl = u8_rgb_luts + (size_t)c * 768;
                        const uint8_t *gl = rl + 256;
                        const uint8_t *bl = rl + 512;
                        for (size_t k = 0; k < n; k++) {
                            uint8_t v = src[k];
                            ar[k] += (int32_t)rl[v];
                            ag[k] += (int32_t)gl[v];
                            ab[k] += (int32_t)bl[v];
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        int32_t r = ar[k] - offset;
                        int32_t g = ag[k] - offset;
                        int32_t b = ab[k] - offset;
                        if (r < 0) r = 0; else if (r > 255) r = 255;
                        if (g < 0) g = 0; else if (g > 255) g = 255;
                        if (b < 0) b = 0; else if (b > 255) b = 255;
                        dst[k] = 0xFF000000u | ((uint32_t)r << 16) |
                                 ((uint32_t)g << 8) | (uint32_t)b;
                    }
                }
            }
        } else {
            /* 16-bit path: 64 KiB uint8 display LUT + 768-byte RGB palette per channel */
            if (mode == COMP_SUM) {
                uint32_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n * sizeof(uint32_t));
                    memset(ag, 0, n * sizeof(uint32_t));
                    memset(ab, 0, n * sizeof(uint32_t));
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint16_t *src = ((const uint16_t *)chans[c].plane) + base;
                        const uint8_t *dlut = chans[c].dlut;
                        const uint8_t *pal = chans[c].pal;
                        for (size_t k = 0; k < n; k++) {
                            int idx3 = (int)dlut[src[k]] * 3;
                            ar[k] += pal[idx3];
                            ag[k] += pal[idx3 + 1];
                            ab[k] += pal[idx3 + 2];
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        uint32_t r = (ar[k] > 255u) ? 255u : ar[k];
                        uint32_t g = (ag[k] > 255u) ? 255u : ag[k];
                        uint32_t b = (ab[k] > 255u) ? 255u : ab[k];
                        dst[k] = 0xFF000000u | (r << 16) | (g << 8) | b;
                    }
                }
            } else if (mode == COMP_MAX) {
                uint8_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n);
                    memset(ag, 0, n);
                    memset(ab, 0, n);
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint16_t *src = ((const uint16_t *)chans[c].plane) + base;
                        const uint8_t *dlut = chans[c].dlut;
                        const uint8_t *pal = chans[c].pal;
                        for (size_t k = 0; k < n; k++) {
                            int idx3 = (int)dlut[src[k]] * 3;
                            uint8_t rv = pal[idx3], gv = pal[idx3 + 1], bv = pal[idx3 + 2];
                            if (rv > ar[k]) ar[k] = rv;
                            if (gv > ag[k]) ag[k] = gv;
                            if (bv > ab[k]) ab[k] = bv;
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        dst[k] = 0xFF000000u | ((uint32_t)ar[k] << 16) |
                                 ((uint32_t)ag[k] << 8) | (uint32_t)ab[k];
                    }
                }
            } else if (mode == COMP_MIN) {
                uint8_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 255, n);
                    memset(ag, 255, n);
                    memset(ab, 255, n);
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint16_t *src = ((const uint16_t *)chans[c].plane) + base;
                        const uint8_t *dlut = chans[c].dlut;
                        const uint8_t *pal = chans[c].pal;
                        for (size_t k = 0; k < n; k++) {
                            int idx3 = (int)dlut[src[k]] * 3;
                            uint8_t rv = pal[idx3], gv = pal[idx3 + 1], bv = pal[idx3 + 2];
                            if (rv < ar[k]) ar[k] = rv;
                            if (gv < ag[k]) ag[k] = gv;
                            if (bv < ab[k]) ab[k] = bv;
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        dst[k] = 0xFF000000u | ((uint32_t)ar[k] << 16) |
                                 ((uint32_t)ag[k] << 8) | (uint32_t)ab[k];
                    }
                }
            } else { /* COMP_INVERT */
                int32_t ar[COMP_TILE], ag[COMP_TILE], ab[COMP_TILE];
                int32_t offset = (int32_t)(n_ch - 1) * 255;
                for (size_t base = 0; base < total_px; base += COMP_TILE) {
                    size_t n = total_px - base;
                    if (n > COMP_TILE) n = COMP_TILE;
                    memset(ar, 0, n * sizeof(int32_t));
                    memset(ag, 0, n * sizeof(int32_t));
                    memset(ab, 0, n * sizeof(int32_t));
                    for (Py_ssize_t c = 0; c < n_ch; c++) {
                        const uint16_t *src = ((const uint16_t *)chans[c].plane) + base;
                        const uint8_t *dlut = chans[c].dlut;
                        const uint8_t *pal = chans[c].pal;
                        for (size_t k = 0; k < n; k++) {
                            int idx3 = (int)dlut[src[k]] * 3;
                            ar[k] += (int32_t)pal[idx3];
                            ag[k] += (int32_t)pal[idx3 + 1];
                            ab[k] += (int32_t)pal[idx3 + 2];
                        }
                    }
                    uint32_t *dst = out + base;
                    for (size_t k = 0; k < n; k++) {
                        int32_t r = ar[k] - offset;
                        int32_t g = ag[k] - offset;
                        int32_t b = ab[k] - offset;
                        if (r < 0) r = 0; else if (r > 255) r = 255;
                        if (g < 0) g = 0; else if (g > 255) g = 255;
                        if (b < 0) b = 0; else if (b > 255) b = 255;
                        dst[k] = 0xFF000000u | ((uint32_t)r << 16) |
                                 ((uint32_t)g << 8) | (uint32_t)b;
                    }
                }
            }
        }
        Py_END_ALLOW_THREADS
    }

    free(u8_rgb_luts);
    for (Py_ssize_t c = 0; c < n_ch; c++) {
        if (chans[c].have_p) PyBuffer_Release(&chans[c].p_buf);
        if (chans[c].have_d) PyBuffer_Release(&chans[c].d_buf);
        if (chans[c].have_pal) PyBuffer_Release(&chans[c].pal_buf);
    }
    free(chans);
    Py_DECREF(p_seq);
    Py_DECREF(d_seq);
    Py_DECREF(pal_seq);
    PyBuffer_Release(&out_buf);
    if (!ok) return NULL;
    Py_RETURN_NONE;
}

PyObject *fa_composite_render_u16(PyObject *self, PyObject *args) {
    (void)self;
    return composite_render_impl(args, 1);
}

PyObject *fa_composite_render_u8(PyObject *self, PyObject *args) {
    (void)self;
    return composite_render_impl(args, 0);
}
