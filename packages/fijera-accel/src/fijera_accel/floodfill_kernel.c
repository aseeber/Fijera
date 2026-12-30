#include "_kernels.h"

typedef struct {
    int *xs;
    int *ys;
    size_t size;
    size_t cap;
} FfStack;

static int ff_stack_init(FfStack *s) {
    s->cap = 512;
    s->size = 0;
    s->xs = (int *)malloc(s->cap * sizeof(int));
    s->ys = (int *)malloc(s->cap * sizeof(int));
    if (!s->xs || !s->ys) {
        free(s->xs);
        free(s->ys);
        s->xs = s->ys = NULL;
        return 0;
    }
    return 1;
}

static void ff_stack_free(FfStack *s) {
    free(s->xs);
    free(s->ys);
}

static inline int ff_push(FfStack *s, int x, int y) {
    if (s->size == s->cap) {
        size_t new_cap = s->cap * 2;
        int *nxs = (int *)realloc(s->xs, new_cap * sizeof(int));
        if (!nxs) return 0;
        s->xs = nxs;
        int *nys = (int *)realloc(s->ys, new_cap * sizeof(int));
        if (!nys) return 0;
        s->ys = nys;
        s->cap = new_cap;
    }
    s->xs[s->size] = x;
    s->ys[s->size] = y;
    s->size++;
    return 1;
}

static inline int64_t ff_get_pixel_key(const void *data, FaDtype dt, int width, int height,
                                       int x, int y) {
    if (x < 0 || x >= width || y < 0 || y >= height) return 0;
    size_t off = (size_t)y * (size_t)width + (size_t)x;
    switch (dt) {
        case FA_DTYPE_U8:  return (int64_t)((const uint8_t *)data)[off];
        case FA_DTYPE_U16: return (int64_t)((const uint16_t *)data)[off];
        case FA_DTYPE_U32: return (int64_t)((const uint32_t *)data)[off];
        case FA_DTYPE_I32: return (int64_t)((const int32_t *)data)[off];
        case FA_DTYPE_F32: return (int64_t)fa_float_to_int_bits(((const float *)data)[off]);
        default: return 0;
    }
}

static inline void ff_put_pixel_key(void *data, FaDtype dt, int width, int height,
                                    int x, int y, int64_t key) {
    if (x < 0 || x >= width || y < 0 || y >= height) return;
    size_t off = (size_t)y * (size_t)width + (size_t)x;
    switch (dt) {
        case FA_DTYPE_U8:  ((uint8_t *)data)[off] = (uint8_t)key; break;
        case FA_DTYPE_U16: ((uint16_t *)data)[off] = (uint16_t)key; break;
        case FA_DTYPE_U32: ((uint32_t *)data)[off] = (uint32_t)key; break;
        case FA_DTYPE_I32: ((int32_t *)data)[off] = (int32_t)key; break;
        case FA_DTYPE_F32: ((float *)data)[off] = fa_int_bits_to_float((int32_t)key); break;
        default: break;
    }
}

static inline void ff_fill_line(void *data, FaDtype dt, int width, int height,
                                int x1, int x2, int y, double color_d) {
    if (x1 > x2) {
        int t = x1; x1 = x2; x2 = t;
    }
    if (y < 0 || y >= height) return;
    int lo = (x1 < 0) ? 0 : x1;
    int hi = (x2 >= width) ? (width - 1) : x2;
    if (lo > hi) return;
    size_t base = (size_t)y * (size_t)width;
    switch (dt) {
        case FA_DTYPE_U8: {
            uint8_t v = (uint8_t)fa_double_to_i64_safe(color_d);
            memset(((uint8_t *)data) + base + (size_t)lo, v, (size_t)(hi - lo + 1));
            break;
        }
        case FA_DTYPE_U16: {
            uint16_t v = (uint16_t)fa_double_to_i64_safe(color_d);
            uint16_t *p = ((uint16_t *)data) + base;
            for (int i = lo; i <= hi; i++) p[i] = v;
            break;
        }
        case FA_DTYPE_U32: {
            uint32_t v = (uint32_t)fa_double_to_i64_safe(color_d);
            uint32_t *p = ((uint32_t *)data) + base;
            for (int i = lo; i <= hi; i++) p[i] = v;
            break;
        }
        case FA_DTYPE_I32: {
            int32_t v = (int32_t)fa_double_to_i64_safe(color_d);
            int32_t *p = ((int32_t *)data) + base;
            for (int i = lo; i <= hi; i++) p[i] = v;
            break;
        }
        case FA_DTYPE_F32: {
            float v = (float)color_d;
            float *p = ((float *)data) + base;
            for (int i = lo; i <= hi; i++) p[i] = v;
            break;
        }
        default:
            break;
    }
}

static inline double ff_read_double(const void *data, FaDtype dt, int width, int x, int y) {
    size_t off = (size_t)y * (size_t)width + (size_t)x;
    switch (dt) {
        case FA_DTYPE_U8:  return (double)((const uint8_t *)data)[off];
        case FA_DTYPE_U16: return (double)((const uint16_t *)data)[off];
        case FA_DTYPE_U32: return (double)((const uint32_t *)data)[off];
        case FA_DTYPE_I32: return (double)((const int32_t *)data)[off];
        case FA_DTYPE_F32: return (double)((const float *)data)[off];
        default: return 0.0;
    }
}

static PyObject *flood_fill_common(PyObject *args, int conn8) {
    PyObject *pix_obj = NULL;
    int sx = 0, sy = 0;
    double color_d = 0.0;
    if (!PyArg_ParseTuple(args, "Oiid", &pix_obj, &sx, &sy, &color_d)) return NULL;

    Py_buffer p_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    FaDtype dt = fa_buf_dtype(&p_buf);
    size_t total_px = 0;
    if (p_buf.ndim != 2 ||
        !fa_dim_fits_int(p_buf.shape[0]) || !fa_dim_fits_int(p_buf.shape[1]) ||
        fa_mul_size_overflow((size_t)p_buf.shape[0], (size_t)p_buf.shape[1], &total_px) ||
        (dt != FA_DTYPE_U8 && dt != FA_DTYPE_U16 &&
         dt != FA_DTYPE_U32 && dt != FA_DTYPE_I32 &&
         dt != FA_DTYPE_F32)) {
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "flood_fill requires 2D C-contiguous u8/u16/u32/i32/f32");
        return NULL;
    }

    int height = (int)p_buf.shape[0];
    int width = (int)p_buf.shape[1];
    void *data = p_buf.buf;

    /* Probe matching FloodFiller.java:31-35 / :71-77 */
    int64_t seed_color = ff_get_pixel_key(data, dt, width, height, sx, sy);
    ff_fill_line(data, dt, width, height, sx, sx, sy, color_d);
    int64_t new_color = ff_get_pixel_key(data, dt, width, height, sx, sy);
    ff_put_pixel_key(data, dt, width, height, sx, sy, seed_color);
    if (seed_color == new_color) {
        PyBuffer_Release(&p_buf);
        Py_RETURN_FALSE;
    }

    FfStack st;
    if (!ff_stack_init(&st)) {
        PyBuffer_Release(&p_buf);
        return PyErr_NoMemory();
    }

    int oom = 0;
    int wm1 = width - 1;
    int hm1 = height - 1;

    Py_BEGIN_ALLOW_THREADS
    if (!ff_push(&st, sx, sy)) {
        oom = 1;
    } else if (!conn8) {
        /* 4-connected fill (FloodFiller.java:38-64) */
        while (st.size > 0 && !oom) {
            st.size--;
            int x = st.xs[st.size];
            int y = st.ys[st.size];
            if (ff_get_pixel_key(data, dt, width, height, x, y) != seed_color) continue;
            int x1 = x, x2 = x;
            while (x1 >= 0 && ff_get_pixel_key(data, dt, width, height, x1, y) == seed_color) {
                x1--;
            }
            x1++;
            while (x2 < width && ff_get_pixel_key(data, dt, width, height, x2, y) == seed_color) {
                x2++;
            }
            x2--;
            ff_fill_line(data, dt, width, height, x1, x2, y, color_d);

            if (y > 0) {
                int in_scan = 0;
                for (int i = x1; i <= x2; i++) {
                    int eq = (ff_get_pixel_key(data, dt, width, height, i, y - 1) == seed_color);
                    if (!in_scan && eq) {
                        if (!ff_push(&st, i, y - 1)) { oom = 1; break; }
                        in_scan = 1;
                    } else if (in_scan && !eq) {
                        in_scan = 0;
                    }
                }
            }
            if (oom) break;
            if (y < hm1) {
                int in_scan = 0;
                for (int i = x1; i <= x2; i++) {
                    int eq = (ff_get_pixel_key(data, dt, width, height, i, y + 1) == seed_color);
                    if (!in_scan && eq) {
                        if (!ff_push(&st, i, y + 1)) { oom = 1; break; }
                        in_scan = 1;
                    } else if (in_scan && !eq) {
                        in_scan = 0;
                    }
                }
            }
        }
    } else {
        /* 8-connected fill8 (FloodFiller.java:80-131) */
        while (st.size > 0 && !oom) {
            st.size--;
            int x = st.xs[st.size];
            int y = st.ys[st.size];
            int x1 = x, x2 = x;
            if (ff_get_pixel_key(data, dt, width, height, x1, y) == seed_color) {
                while (x1 >= 0 && ff_get_pixel_key(data, dt, width, height, x1, y) == seed_color) {
                    x1--;
                }
                x1++;
                while (x2 < width && ff_get_pixel_key(data, dt, width, height, x2, y) == seed_color) {
                    x2++;
                }
                x2--;
                ff_fill_line(data, dt, width, height, x1, x2, y, color_d);
            }
            if (y > 0) {
                if (x1 > 0 && ff_get_pixel_key(data, dt, width, height, x1 - 1, y - 1) == seed_color) {
                    if (!ff_push(&st, x1 - 1, y - 1)) { oom = 1; break; }
                }
                if (x2 < wm1 && ff_get_pixel_key(data, dt, width, height, x2 + 1, y - 1) == seed_color) {
                    if (!ff_push(&st, x2 + 1, y - 1)) { oom = 1; break; }
                }
            }
            if (y < hm1) {
                if (x1 > 0 && ff_get_pixel_key(data, dt, width, height, x1 - 1, y + 1) == seed_color) {
                    if (!ff_push(&st, x1 - 1, y + 1)) { oom = 1; break; }
                }
                if (x2 < wm1 && ff_get_pixel_key(data, dt, width, height, x2 + 1, y + 1) == seed_color) {
                    if (!ff_push(&st, x2 + 1, y + 1)) { oom = 1; break; }
                }
            }
            if (y > 0) {
                int in_scan = 0;
                for (int i = x1; i <= x2; i++) {
                    int eq = (ff_get_pixel_key(data, dt, width, height, i, y - 1) == seed_color);
                    if (!in_scan && eq) {
                        if (!ff_push(&st, i, y - 1)) { oom = 1; break; }
                        in_scan = 1;
                    } else if (in_scan && !eq) {
                        in_scan = 0;
                    }
                }
            }
            if (oom) break;
            if (y < hm1) {
                int in_scan = 0;
                for (int i = x1; i <= x2; i++) {
                    int eq = (ff_get_pixel_key(data, dt, width, height, i, y + 1) == seed_color);
                    if (!in_scan && eq) {
                        if (!ff_push(&st, i, y + 1)) { oom = 1; break; }
                        in_scan = 1;
                    } else if (in_scan && !eq) {
                        in_scan = 0;
                    }
                }
            }
        }
    }
    Py_END_ALLOW_THREADS

    ff_stack_free(&st);
    PyBuffer_Release(&p_buf);
    if (oom) return PyErr_NoMemory();
    Py_RETURN_TRUE;
}

PyObject *fa_flood_fill_4(PyObject *self, PyObject *args) {
    (void)self;
    return flood_fill_common(args, 0);
}

PyObject *fa_flood_fill_8(PyObject *self, PyObject *args) {
    (void)self;
    return flood_fill_common(args, 1);
}

PyObject *fa_flood_fill_particle(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL, *mask_obj = NULL;
    int sx = 0, sy = 0, bx = 0, by = 0;
    double level1 = 0.0, level2 = 0.0, color_d = 0.0;
    if (!PyArg_ParseTuple(args, "OiiddOiid",
                          &pix_obj, &sx, &sy, &level1, &level2,
                          &mask_obj, &bx, &by, &color_d)) {
        return NULL;
    }

    Py_buffer p_buf, m_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    if (PyObject_GetBuffer(mask_obj, &m_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        PyBuffer_Release(&p_buf);
        return NULL;
    }

    FaDtype dt = fa_buf_dtype(&p_buf);
    size_t pix_total = 0, mask_total = 0;
    if (p_buf.ndim != 2 || m_buf.ndim != 2 ||
        !fa_dim_fits_int(p_buf.shape[0]) || !fa_dim_fits_int(p_buf.shape[1]) ||
        !fa_dim_fits_int(m_buf.shape[0]) || !fa_dim_fits_int(m_buf.shape[1]) ||
        fa_mul_size_overflow((size_t)p_buf.shape[0], (size_t)p_buf.shape[1], &pix_total) ||
        fa_mul_size_overflow((size_t)m_buf.shape[0], (size_t)m_buf.shape[1], &mask_total) ||
        fa_buf_overlaps(&p_buf, &m_buf) ||
        fa_buf_dtype(&m_buf) != FA_DTYPE_U8 ||
        (dt != FA_DTYPE_U8 && dt != FA_DTYPE_U16 &&
         dt != FA_DTYPE_U32 && dt != FA_DTYPE_I32 && dt != FA_DTYPE_F32)) {
        PyBuffer_Release(&m_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid or overlapping buffers for flood_fill_particle");
        return NULL;
    }

    int height = (int)p_buf.shape[0];
    int width = (int)p_buf.shape[1];
    int mask_h = (int)m_buf.shape[0];
    int mask_w = (int)m_buf.shape[1];
    void *data = p_buf.buf;
    uint8_t *mask = (uint8_t *)m_buf.buf;

    /* FloodFiller.java:140 whole-image 8-bit shortcut (leaves mask untouched) */
    if (sx == 0 && sy == 0 && level1 == 0.0 && level2 == 255.0 && dt == FA_DTYPE_U8) {
        uint8_t v = (uint8_t)fa_double_to_i64_safe(color_d);
        Py_BEGIN_ALLOW_THREADS
        if (pix_total > 0) memset(data, v, pix_total);
        Py_END_ALLOW_THREADS
        PyBuffer_Release(&m_buf);
        PyBuffer_Release(&p_buf);
        Py_RETURN_NONE;
    }

    FfStack st;
    if (!ff_stack_init(&st)) {
        PyBuffer_Release(&m_buf);
        PyBuffer_Release(&p_buf);
        return PyErr_NoMemory();
    }

    int oom = 0;
    Py_BEGIN_ALLOW_THREADS
    memset(mask, 0, (size_t)mask_h * (size_t)mask_w);
    if (!ff_push(&st, sx, sy)) {
        oom = 1;
    } else {
        while (st.size > 0 && !oom) {
            st.size--;
            int x = st.xs[st.size];
            int y = st.ys[st.size];
            if (x < 0 || x >= width || y < 0 || y >= height) continue;
            double v0 = ff_read_double(data, dt, width, x, y);
            if (!(v0 >= level1 && v0 <= level2)) continue;

            int x1 = x;
            while (x1 > 0) {
                double vl = ff_read_double(data, dt, width, x1 - 1, y);
                if (vl >= level1 && vl <= level2) x1--;
                else break;
            }
            int x2 = x;
            while (x2 < width - 1) {
                double vr = ff_read_double(data, dt, width, x2 + 1, y);
                if (vr >= level1 && vr <= level2) x2++;
                else break;
            }

            /* Write clipped span to mask */
            int my = y - by;
            if (my >= 0 && my < mask_h) {
                int mlo = x1 - bx;
                if (mlo < 0) mlo = 0;
                int mhi = x2 - bx;
                if (mhi >= mask_w) mhi = mask_w - 1;
                if (mlo <= mhi) {
                    memset(mask + (size_t)my * (size_t)mask_w + (size_t)mlo,
                           255, (size_t)(mhi - mlo + 1));
                }
            }
            ff_fill_line(data, dt, width, height, x1, x2, y, color_d);

            /* 8-connected expansion matching FloodFiller.java:162 */
            if (x1 > 0) x1--;
            if (x2 < width - 1) x2++;

            if (y > 0) {
                int ny = y - 1;
                int in_run = 0;
                for (int i = x1; i <= x2; i++) {
                    double vn = ff_read_double(data, dt, width, i, ny);
                    int ok = (vn >= level1 && vn <= level2);
                    if (!in_run && ok) {
                        if (!ff_push(&st, i, ny)) { oom = 1; break; }
                        in_run = 1;
                    } else if (in_run && !ok) {
                        in_run = 0;
                    }
                }
            }
            if (oom) break;
            if (y < height - 1) {
                int ny = y + 1;
                int in_run = 0;
                for (int i = x1; i <= x2; i++) {
                    double vn = ff_read_double(data, dt, width, i, ny);
                    int ok = (vn >= level1 && vn <= level2);
                    if (!in_run && ok) {
                        if (!ff_push(&st, i, ny)) { oom = 1; break; }
                        in_run = 1;
                    } else if (in_run && !ok) {
                        in_run = 0;
                    }
                }
            }
        }
    }
    Py_END_ALLOW_THREADS

    ff_stack_free(&st);
    PyBuffer_Release(&m_buf);
    PyBuffer_Release(&p_buf);
    if (oom) return PyErr_NoMemory();
    Py_RETURN_NONE;
}
