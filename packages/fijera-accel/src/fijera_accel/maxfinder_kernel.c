#include "_kernels.h"

#define MF_MAXIMUM    1u
#define MF_LISTED     2u
#define MF_PROCESSED  4u
#define MF_MAX_AREA   8u
#define MF_EQUAL      16u
#define MF_MAX_POINT  32u
#define MF_ELIMINATED 64u

static const int MF_DIR_X[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const int MF_DIR_Y[8] = {-1, -1, 0, 1, 1, 1, 0, -1};
static const int MF_DIR_SEQ[8] = {7, 3, 1, 5, 0, 4, 2, 6};

static inline int mf_is_within(int x, int y, int xmax, int ymax, int d) {
    switch (d) {
        case 0: return y > 0;
        case 1: return x < xmax && y > 0;
        case 2: return x < xmax;
        case 3: return x < xmax && y < ymax;
        case 4: return y < ymax;
        case 5: return x > 0 && y < ymax;
        case 6: return x > 0;
        case 7: return x > 0 && y > 0;
        default: return 0;
    }
}

/* -------------------------------------------------------------------------
 * 1. maxfinder_analyze_and_mark (MaximumFinder.analyzeAndMarkMaxima :645-772)
 * ------------------------------------------------------------------------- */
PyObject *fa_maxfinder_analyze_and_mark(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *heights_obj = NULL, *edm_obj = NULL, *types_obj = NULL, *mp_obj = NULL;
    int width = 0, height = 0;
    int is_edm = 0, exclude_edges_now = 0, exclude_on_edges = 0, strict = 0, record_xy = 0;
    double tolerance_d = 0.0, max_sort_err_d = 0.0;
    if (!PyArg_ParseTuple(args, "OOOOiipppdpdp",
                          &heights_obj, &edm_obj, &types_obj, &mp_obj,
                          &width, &height, &is_edm, &exclude_edges_now, &exclude_on_edges,
                          &tolerance_d, &strict, &max_sort_err_d, &record_xy)) {
        return NULL;
    }

    Py_buffer h_buf, edm_buf, t_buf, mp_buf;
    bool have_edm = false;
    if (PyObject_GetBuffer(heights_obj, &h_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) return NULL;
    if (is_edm && edm_obj != Py_None) {
        if (PyObject_GetBuffer(edm_obj, &edm_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            PyBuffer_Release(&h_buf);
            return NULL;
        }
        have_edm = true;
    }
    if (PyObject_GetBuffer(types_obj, &t_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        if (have_edm) PyBuffer_Release(&edm_buf);
        PyBuffer_Release(&h_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(mp_obj, &mp_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&t_buf);
        if (have_edm) PyBuffer_Release(&edm_buf);
        PyBuffer_Release(&h_buf);
        return NULL;
    }

    size_t total_px = 0;
    if (width < 0 || height < 0 ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_buf_dtype(&h_buf) != FA_DTYPE_F32 ||
        (size_t)(h_buf.len / 4) != total_px ||
        (have_edm && (fa_buf_dtype(&edm_buf) != FA_DTYPE_F32 ||
                      (size_t)(edm_buf.len / 4) != total_px)) ||
        fa_buf_dtype(&t_buf) != FA_DTYPE_U8 ||
        (size_t)t_buf.len != total_px ||
        fa_buf_dtype(&mp_buf) != FA_DTYPE_I64 ||
        fa_buf_overlaps(&t_buf, &h_buf) ||
        fa_buf_overlaps(&t_buf, &mp_buf) ||
        (have_edm && fa_buf_overlaps(&t_buf, &edm_buf))) {
        PyBuffer_Release(&mp_buf);
        PyBuffer_Release(&t_buf);
        if (have_edm) PyBuffer_Release(&edm_buf);
        PyBuffer_Release(&h_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or dimensions for maxfinder_analyze_and_mark");
        return NULL;
    }

    const float *heights = (const float *)h_buf.buf;
    const float *edm_pixels = have_edm ? (const float *)edm_buf.buf : NULL;
    uint8_t *types = (uint8_t *)t_buf.buf;
    const int64_t *max_points = (const int64_t *)mp_buf.buf;
    Py_ssize_t n_max = mp_buf.len / 8;

    for (Py_ssize_t i = 0; i < n_max; i++) {
        size_t off = (size_t)((uint64_t)max_points[i] & 0xFFFFFFFFULL);
        if (off >= total_px) {
            PyBuffer_Release(&mp_buf);
            PyBuffer_Release(&t_buf);
            if (have_edm) PyBuffer_Release(&edm_buf);
            PyBuffer_Release(&h_buf);
            PyErr_SetString(PyExc_ValueError, "max_points offset out of range");
            return NULL;
        }
    }

    float tolerance_f = (float)tolerance_d;
    float max_sort_err_f = (float)max_sort_err_d;

    size_t p_cap = (total_px > 4096) ? 4096 : (total_px > 0 ? total_px : 1);
    size_t *p_list = (size_t *)malloc(p_cap * sizeof(size_t));
    int32_t *xy_out = NULL;
    size_t xy_len = 0, xy_cap = 0;
    int oom = (p_list == NULL);

    if (!oom && record_xy && n_max > 0) {
        xy_cap = 256;
        xy_out = (int32_t *)malloc(xy_cap * 2 * sizeof(int32_t));
        if (!xy_out) oom = 1;
    }

    if (!oom) {
        ptrdiff_t dir_off[8] = {
            -(ptrdiff_t)width, -(ptrdiff_t)width + 1, 1, (ptrdiff_t)width + 1,
            (ptrdiff_t)width, (ptrdiff_t)width - 1, -1, -(ptrdiff_t)width - 1
        };
        int w1 = width - 1;
        int h1 = height - 1;

        Py_BEGIN_ALLOW_THREADS
        for (Py_ssize_t i_max = n_max - 1; i_max >= 0 && !oom; i_max--) {
            size_t offset0 = (size_t)((uint64_t)max_points[i_max] & 0xFFFFFFFFULL);
            if (types[offset0] & MF_PROCESSED) continue;
            int x0 = (int)(offset0 % (size_t)width);
            int y0 = (int)(offset0 / (size_t)width);
            float v0 = heights[offset0];
            for (;;) {
                p_list[0] = offset0;
                types[offset0] |= (uint8_t)(MF_EQUAL | MF_LISTED);
                size_t list_len = 1;
                size_t list_i = 0;
                int is_edge_max = (x0 == 0 || x0 == w1 || y0 == 0 || y0 == h1);
                int sorting_error = 0;
                int max_possible = 1;
                double x_equal = (double)x0;
                double y_equal = (double)y0;
                int n_equal = 1;
                float v0_hi = v0 + max_sort_err_f;
                float v0_lo = v0 - tolerance_f;

                do {
                    size_t offset = p_list[list_i];
                    int x = (int)(offset % (size_t)width);
                    int y = (int)(offset / (size_t)width);
                    int interior = (x > 0 && x < w1 && y > 0 && y < h1);
                    for (int d = 0; d < 8; d++) {
                        int x2 = x + MF_DIR_X[d];
                        int y2 = y + MF_DIR_Y[d];
                        if (!interior && (x2 < 0 || x2 >= width || y2 < 0 || y2 >= height)) {
                            continue;
                        }
                        size_t offset2 = (size_t)((ptrdiff_t)offset + dir_off[d]);
                        uint8_t t2 = types[offset2];
                        if (t2 & MF_LISTED) continue;
                        if (is_edm && edm_pixels != NULL && edm_pixels[offset2] <= 0.0f) continue;
                        if (t2 & MF_PROCESSED) {
                            max_possible = 0;
                            break;
                        }
                        float v2 = heights[offset2];
                        if (v2 > v0_hi) {
                            max_possible = 0;
                            break;
                        }
                        if (v2 >= v0_lo) {
                            if (v2 > v0) {
                                sorting_error = 1;
                                offset0 = offset2;
                                v0 = v2;
                                v0_hi = v0 + max_sort_err_f;
                                v0_lo = v0 - tolerance_f;
                                x0 = x2;
                                y0 = y2;
                            }
                            if (list_len == p_cap) {
                                size_t new_cap = p_cap * 2;
                                if (new_cap > total_px) new_cap = total_px;
                                size_t *nb = (size_t *)realloc(p_list, new_cap * sizeof(size_t));
                                if (!nb) {
                                    oom = 1;
                                    break;
                                }
                                p_list = nb;
                                p_cap = new_cap;
                            }
                            p_list[list_len++] = offset2;
                            types[offset2] = (uint8_t)(t2 | MF_LISTED);
                            if ((x2 == 0 || x2 == w1 || y2 == 0 || y2 == h1) &&
                                (strict || v2 >= v0)) {
                                is_edge_max = 1;
                                if (exclude_edges_now) {
                                    max_possible = 0;
                                    break;
                                }
                            }
                            if (v2 == v0) {
                                types[offset2] |= MF_EQUAL;
                                x_equal += (double)x2;
                                y_equal += (double)y2;
                                n_equal++;
                            }
                        }
                    }
                    if (oom) break;
                    list_i++;
                } while (list_i < list_len);

                if (oom) break;
                if (sorting_error) {
                    for (size_t k = 0; k < list_len; k++) {
                        types[p_list[k]] = 0;
                    }
                } else {
                    uint8_t reset_mask = max_possible
                        ? (uint8_t)(~MF_LISTED)
                        : (uint8_t)(~(MF_LISTED | MF_EQUAL));
                    x_equal /= (double)n_equal;
                    y_equal /= (double)n_equal;
                    double min_dist2 = 1e20;
                    size_t nearest_i = 0;
                    for (size_t k = 0; k < list_len; k++) {
                        size_t offset = p_list[k];
                        types[offset] &= reset_mask;
                        types[offset] |= MF_PROCESSED;
                        if (max_possible) {
                            types[offset] |= MF_MAX_AREA;
                            if (types[offset] & MF_EQUAL) {
                                int x = (int)(offset % (size_t)width);
                                int y = (int)(offset / (size_t)width);
                                double dx = x_equal - (double)x;
                                double dy = y_equal - (double)y;
                                double dist2 = dx * dx + dy * dy;
                                if (dist2 < min_dist2) {
                                    min_dist2 = dist2;
                                    nearest_i = k;
                                }
                            }
                        }
                    }
                    if (max_possible) {
                        size_t offset = p_list[nearest_i];
                        types[offset] |= MF_MAX_POINT;
                        if (record_xy && !(exclude_on_edges && is_edge_max)) {
                            if (xy_len == xy_cap) {
                                size_t new_cap = xy_cap * 2;
                                int32_t *nb = (int32_t *)realloc(xy_out, new_cap * 2 * sizeof(int32_t));
                                if (!nb) {
                                    oom = 1;
                                    break;
                                }
                                xy_out = nb;
                                xy_cap = new_cap;
                            }
                            xy_out[xy_len * 2] = (int32_t)(offset % (size_t)width);
                            xy_out[xy_len * 2 + 1] = (int32_t)(offset / (size_t)width);
                            xy_len++;
                        }
                    }
                    break;
                }
            }
        }
        if (!oom && n_max == 0 && total_px > 0) {
            memset(types, (int)(MF_PROCESSED | MF_MAX_AREA), total_px);
        }
        Py_END_ALLOW_THREADS
    }

    free(p_list);
    PyBuffer_Release(&mp_buf);
    PyBuffer_Release(&t_buf);
    if (have_edm) PyBuffer_Release(&edm_buf);
    PyBuffer_Release(&h_buf);

    if (oom) {
        free(xy_out);
        return PyErr_NoMemory();
    }
    if (!record_xy) {
        free(xy_out);
        Py_RETURN_NONE;
    }

    PyObject *res = PyList_New((Py_ssize_t)xy_len);
    if (!res) {
        free(xy_out);
        return NULL;
    }
    for (size_t i = 0; i < xy_len; i++) {
        PyObject *tup = Py_BuildValue("(ii)", (int)xy_out[i * 2], (int)xy_out[i * 2 + 1]);
        if (!tup) {
            Py_DECREF(res);
            free(xy_out);
            return NULL;
        }
        PyList_SET_ITEM(res, (Py_ssize_t)i, tup);
    }
    free(xy_out);
    return res;
}

/* -------------------------------------------------------------------------
 * 2. maxfinder_cleanup_maxima (MaximumFinder.cleanupMaxima :917-974)
 * ------------------------------------------------------------------------- */
PyObject *fa_maxfinder_cleanup_maxima(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL, *types_obj = NULL, *mp_obj = NULL;
    int width = 0, height = 0;
    if (!PyArg_ParseTuple(args, "OOOii", &pix_obj, &types_obj, &mp_obj, &width, &height)) {
        return NULL;
    }

    Py_buffer p_buf, t_buf, mp_buf;
    if (PyObject_GetBuffer(pix_obj, &p_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    if (PyObject_GetBuffer(types_obj, &t_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&p_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(mp_obj, &mp_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&t_buf);
        PyBuffer_Release(&p_buf);
        return NULL;
    }

    size_t total_px = 0;
    if (width < 0 || height < 0 ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_buf_dtype(&p_buf) != FA_DTYPE_U8 || fa_buf_dtype(&t_buf) != FA_DTYPE_U8 ||
        (size_t)p_buf.len != total_px || (size_t)t_buf.len != total_px ||
        fa_buf_dtype(&mp_buf) != FA_DTYPE_I64 ||
        fa_buf_overlaps(&p_buf, &t_buf) ||
        fa_buf_overlaps(&p_buf, &mp_buf) ||
        fa_buf_overlaps(&t_buf, &mp_buf)) {
        PyBuffer_Release(&mp_buf);
        PyBuffer_Release(&t_buf);
        PyBuffer_Release(&p_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or dimensions for maxfinder_cleanup_maxima");
        return NULL;
    }

    uint8_t *pixels = (uint8_t *)p_buf.buf;
    uint8_t *types = (uint8_t *)t_buf.buf;
    const int64_t *max_points = (const int64_t *)mp_buf.buf;
    Py_ssize_t n_max = mp_buf.len / 8;

    for (Py_ssize_t i = 0; i < n_max; i++) {
        size_t off = (size_t)((uint64_t)max_points[i] & 0xFFFFFFFFULL);
        if (off >= total_px) {
            PyBuffer_Release(&mp_buf);
            PyBuffer_Release(&t_buf);
            PyBuffer_Release(&p_buf);
            PyErr_SetString(PyExc_ValueError, "max_points offset out of range");
            return NULL;
        }
    }

    size_t p_cap = (total_px > 4096) ? 4096 : (total_px > 0 ? total_px : 1);
    size_t *p_list = (size_t *)malloc(p_cap * sizeof(size_t));
    int oom = (p_list == NULL);

    if (!oom) {
        ptrdiff_t dir_off[8] = {
            -(ptrdiff_t)width, -(ptrdiff_t)width + 1, 1, (ptrdiff_t)width + 1,
            (ptrdiff_t)width, (ptrdiff_t)width - 1, -1, -(ptrdiff_t)width - 1
        };
        int w1 = width - 1;
        int h1 = height - 1;

        Py_BEGIN_ALLOW_THREADS
        for (Py_ssize_t i_max = n_max - 1; i_max >= 0 && !oom; i_max--) {
            size_t offset0 = (size_t)((uint64_t)max_points[i_max] & 0xFFFFFFFFULL);
            if (types[offset0] & (MF_MAX_AREA | MF_ELIMINATED)) continue;
            int level = (int)pixels[offset0];
            int lo_level = level + 1;
            p_list[0] = offset0;
            types[offset0] |= MF_LISTED;
            size_t list_len = 1;
            size_t last_len = 1;
            int saddle_found = 0;

            while (!saddle_found && lo_level > 0) {
                lo_level--;
                last_len = list_len;
                size_t list_i = 0;
                do {
                    size_t offset = p_list[list_i];
                    int x = (int)(offset % (size_t)width);
                    int y = (int)(offset / (size_t)width);
                    int interior = (x > 0 && x < w1 && y > 0 && y < h1);
                    for (int d = 0; d < 8; d++) {
                        if (!interior) {
                            int x2 = x + MF_DIR_X[d];
                            int y2 = y + MF_DIR_Y[d];
                            if (x2 < 0 || x2 >= width || y2 < 0 || y2 >= height) continue;
                        }
                        size_t offset2 = (size_t)((ptrdiff_t)offset + dir_off[d]);
                        uint8_t t2 = types[offset2];
                        if (t2 & MF_LISTED) continue;
                        if ((t2 & MF_MAX_AREA) ||
                            ((t2 & MF_ELIMINATED) && (int)pixels[offset2] >= lo_level)) {
                            saddle_found = 1;
                            break;
                        }
                        if ((int)pixels[offset2] >= lo_level && !(t2 & MF_ELIMINATED)) {
                            if (list_len == p_cap) {
                                size_t new_cap = p_cap * 2;
                                if (new_cap > total_px) new_cap = total_px;
                                size_t *nb = (size_t *)realloc(p_list, new_cap * sizeof(size_t));
                                if (!nb) {
                                    oom = 1;
                                    break;
                                }
                                p_list = nb;
                                p_cap = new_cap;
                            }
                            p_list[list_len++] = offset2;
                            types[offset2] = (uint8_t)(t2 | MF_LISTED);
                        }
                    }
                    if (oom || saddle_found) break;
                    list_i++;
                } while (list_i < list_len);
                if (oom) break;
            }
            if (oom) break;
            for (size_t k = 0; k < list_len; k++) {
                types[p_list[k]] &= (uint8_t)(~MF_LISTED);
            }
            uint8_t lo_u8 = (uint8_t)(lo_level & 0xFF);
            for (size_t k = 0; k < last_len; k++) {
                size_t offset = p_list[k];
                pixels[offset] = lo_u8;
                types[offset] |= MF_ELIMINATED;
            }
        }
        Py_END_ALLOW_THREADS
    }

    free(p_list);
    PyBuffer_Release(&mp_buf);
    PyBuffer_Release(&t_buf);
    PyBuffer_Release(&p_buf);
    if (oom) return PyErr_NoMemory();
    Py_RETURN_NONE;
}

/* -------------------------------------------------------------------------
 * 3. maxfinder_process_level & maxfinder_watershed_segment (:1122-1283)
 * ------------------------------------------------------------------------- */
static size_t process_level_u64(int a_pass, uint8_t *pixels, const uint8_t *fate_table,
                                size_t level_start, size_t level_n_points,
                                uint64_t *coords, size_t *set_point_list, size_t set_cap,
                                int width, int height,
                                uint64_t x_mask, uint64_t y_mask, int y_shift,
                                int *overflow_err) {
    int xmax = width - 1;
    int ymax = height - 1;
    size_t w = (size_t)width;
    uint8_t mask = (uint8_t)(1u << a_pass);
    size_t n_changed = 0;
    size_t n_unchanged = 0;
    size_t end = level_start + level_n_points;

    for (size_t p = level_start; p < end; p++) {
        uint64_t xy = coords[p];
        int x = (int)(xy & x_mask);
        int y = (int)((xy & y_mask) >> y_shift);
        size_t off = (size_t)x + (size_t)y * w;
        unsigned int idx = 0;
        if (x > 0 && x < xmax && y > 0 && y < ymax) {
            if (pixels[off - w] == 255)     idx |= 1u;
            if (pixels[off - w + 1] == 255) idx |= 2u;
            if (pixels[off + 1] == 255)     idx |= 4u;
            if (pixels[off + w + 1] == 255) idx |= 8u;
            if (pixels[off + w] == 255)     idx |= 16u;
            if (pixels[off + w - 1] == 255) idx |= 32u;
            if (pixels[off - 1] == 255)     idx |= 64u;
            if (pixels[off - w - 1] == 255) idx |= 128u;
        } else {
            if (y > 0 && pixels[off - w] == 255)                   idx |= 1u;
            if (x < xmax && y > 0 && pixels[off - w + 1] == 255)   idx |= 2u;
            if (x < xmax && pixels[off + 1] == 255)                idx |= 4u;
            if (x < xmax && y < ymax && pixels[off + w + 1] == 255) idx |= 8u;
            if (y < ymax && pixels[off + w] == 255)                idx |= 16u;
            if (x > 0 && y < ymax && pixels[off + w - 1] == 255)   idx |= 32u;
            if (x > 0 && pixels[off - 1] == 255)                   idx |= 64u;
            if (x > 0 && y > 0 && pixels[off - w - 1] == 255)      idx |= 128u;
        }
        if ((fate_table[idx] & mask) == mask) {
            if (n_changed >= set_cap) {
                *overflow_err = 1;
                return n_changed;
            }
            set_point_list[n_changed++] = off;
        } else {
            coords[level_start + n_unchanged++] = xy;
        }
    }
    for (size_t i = 0; i < n_changed; i++) {
        pixels[set_point_list[i]] = 255;
    }
    return n_changed;
}

PyObject *fa_maxfinder_process_level(PyObject *self, PyObject *args) {
    (void)self;
    int a_pass = 0;
    PyObject *pix_obj = NULL, *ft_obj = NULL, *coords_obj = NULL, *set_obj = NULL;
    Py_ssize_t level_start = 0, level_n_points = 0;
    int width = 0, height = 0, y_shift = 0;
    long long x_mask_ll = 0, y_mask_ll = 0;
    if (!PyArg_ParseTuple(args, "iOOnnOOiiLLi",
                          &a_pass, &pix_obj, &ft_obj, &level_start, &level_n_points,
                          &coords_obj, &set_obj, &width, &height,
                          &x_mask_ll, &y_mask_ll, &y_shift)) {
        return NULL;
    }

    Py_buffer pix_buf, ft_buf, c_buf, s_buf;
    if (PyObject_GetBuffer(pix_obj, &pix_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    if (PyObject_GetBuffer(ft_obj, &ft_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&pix_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(coords_obj, &c_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&ft_buf);
        PyBuffer_Release(&pix_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(set_obj, &s_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&ft_buf);
        PyBuffer_Release(&pix_buf);
        return NULL;
    }

    FaDtype c_dt = fa_buf_dtype(&c_buf);
    FaDtype s_dt = fa_buf_dtype(&s_buf);
    size_t total_px = 0;
    Py_ssize_t c_len = (c_buf.itemsize > 0) ? (c_buf.len / c_buf.itemsize) : 0;
    if (a_pass < 0 || a_pass >= 8 ||
        width < 0 || height < 0 ||
        y_shift < 0 || y_shift >= 64 ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_buf_dtype(&pix_buf) != FA_DTYPE_U8 || (size_t)pix_buf.len != total_px ||
        fa_buf_dtype(&ft_buf) != FA_DTYPE_U8 || ft_buf.len != 256 ||
        (c_dt != FA_DTYPE_I32 && c_dt != FA_DTYPE_I64) ||
        (s_dt != FA_DTYPE_I32 && s_dt != FA_DTYPE_I64) ||
        level_start < 0 || level_n_points < 0 ||
        level_start > c_len || level_n_points > c_len - level_start ||
        fa_buf_overlaps(&pix_buf, &ft_buf) ||
        fa_buf_overlaps(&pix_buf, &c_buf) ||
        fa_buf_overlaps(&pix_buf, &s_buf) ||
        fa_buf_overlaps(&c_buf, &s_buf)) {
        PyBuffer_Release(&s_buf);
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&ft_buf);
        PyBuffer_Release(&pix_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or arguments for maxfinder_process_level");
        return NULL;
    }
    if (level_n_points == 0) {
        PyBuffer_Release(&s_buf);
        PyBuffer_Release(&c_buf);
        PyBuffer_Release(&ft_buf);
        PyBuffer_Release(&pix_buf);
        return PyLong_FromLong(0);
    }

    uint8_t *pixels = (uint8_t *)pix_buf.buf;
    const uint8_t *fate_table = (const uint8_t *)ft_buf.buf;
    size_t set_cap = (size_t)(s_buf.len / s_buf.itemsize);
    int xmax = width - 1;
    int ymax = height - 1;
    size_t w = (size_t)width;
    uint8_t mask = (uint8_t)(1u << a_pass);
    size_t n_changed = 0;
    size_t n_unchanged = 0;
    int overflow_err = 0;
    int oob_err = 0;
    uint64_t x_mask = (uint64_t)x_mask_ll;
    uint64_t y_mask = (uint64_t)y_mask_ll;

    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t p = level_start; p < level_start + level_n_points; p++) {
        uint64_t xy = (c_dt == FA_DTYPE_I32)
            ? (uint64_t)(uint32_t)((int32_t *)c_buf.buf)[p]
            : (uint64_t)((int64_t *)c_buf.buf)[p];
        uint64_t ux = xy & x_mask;
        uint64_t uy = (xy & y_mask) >> y_shift;
        if (ux >= (uint64_t)width || uy >= (uint64_t)height) {
            oob_err = 1;
            break;
        }
        int x = (int)ux;
        int y = (int)uy;
        size_t off = (size_t)x + (size_t)y * w;
        unsigned int idx = 0;
        if (x > 0 && x < xmax && y > 0 && y < ymax) {
            if (pixels[off - w] == 255)     idx |= 1u;
            if (pixels[off - w + 1] == 255) idx |= 2u;
            if (pixels[off + 1] == 255)     idx |= 4u;
            if (pixels[off + w + 1] == 255) idx |= 8u;
            if (pixels[off + w] == 255)     idx |= 16u;
            if (pixels[off + w - 1] == 255) idx |= 32u;
            if (pixels[off - 1] == 255)     idx |= 64u;
            if (pixels[off - w - 1] == 255) idx |= 128u;
        } else {
            if (y > 0 && pixels[off - w] == 255)                   idx |= 1u;
            if (x < xmax && y > 0 && pixels[off - w + 1] == 255)   idx |= 2u;
            if (x < xmax && pixels[off + 1] == 255)                idx |= 4u;
            if (x < xmax && y < ymax && pixels[off + w + 1] == 255) idx |= 8u;
            if (y < ymax && pixels[off + w] == 255)                idx |= 16u;
            if (x > 0 && y < ymax && pixels[off + w - 1] == 255)   idx |= 32u;
            if (x > 0 && pixels[off - 1] == 255)                   idx |= 64u;
            if (x > 0 && y > 0 && pixels[off - w - 1] == 255)      idx |= 128u;
        }
        if ((fate_table[idx] & mask) == mask) {
            if (n_changed >= set_cap) {
                overflow_err = 1;
                break;
            }
            if (s_dt == FA_DTYPE_I32) {
                ((int32_t *)s_buf.buf)[n_changed] = (int32_t)off;
            } else {
                ((int64_t *)s_buf.buf)[n_changed] = (int64_t)off;
            }
            n_changed++;
        } else {
            if (c_dt == FA_DTYPE_I32) {
                ((int32_t *)c_buf.buf)[level_start + (Py_ssize_t)n_unchanged] = (int32_t)xy;
            } else {
                ((int64_t *)c_buf.buf)[level_start + (Py_ssize_t)n_unchanged] = (int64_t)xy;
            }
            n_unchanged++;
        }
    }
    if (!overflow_err && !oob_err) {
        if (s_dt == FA_DTYPE_I32) {
            const int32_t *sp = (const int32_t *)s_buf.buf;
            for (size_t i = 0; i < n_changed; i++) pixels[sp[i]] = 255;
        } else {
            const int64_t *sp = (const int64_t *)s_buf.buf;
            for (size_t i = 0; i < n_changed; i++) pixels[sp[i]] = 255;
        }
    }
    Py_END_ALLOW_THREADS

    PyBuffer_Release(&s_buf);
    PyBuffer_Release(&c_buf);
    PyBuffer_Release(&ft_buf);
    PyBuffer_Release(&pix_buf);
    if (oob_err) {
        PyErr_SetString(PyExc_ValueError, "decoded coordinate out of range in maxfinder_process_level");
        return NULL;
    }
    if (overflow_err) {
        PyErr_SetString(PyExc_IndexError, "set_point_list overflow in maxfinder_process_level");
        return NULL;
    }
    return PyLong_FromSize_t(n_changed);
}

PyObject *fa_maxfinder_watershed_segment(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL, *ft_obj = NULL;
    int width = 0, height = 0, y_shift = 0;
    long long x_mask_ll = 0, y_mask_ll = 0;
    if (!PyArg_ParseTuple(args, "OOiiLLi", &pix_obj, &ft_obj, &width, &height,
                          &x_mask_ll, &y_mask_ll, &y_shift)) {
        return NULL;
    }

    Py_buffer pix_buf, ft_buf;
    if (PyObject_GetBuffer(pix_obj, &pix_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    if (PyObject_GetBuffer(ft_obj, &ft_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&pix_buf);
        return NULL;
    }

    size_t total_px = 0;
    uint64_t x_mask = (uint64_t)x_mask_ll;
    uint64_t y_mask = (uint64_t)y_mask_ll;
    int mask_ok = 1;
    if (width > 0 && height > 0) {
        uint64_t max_x = (uint64_t)(uint32_t)(width - 1);
        uint64_t max_y = (uint64_t)(uint32_t)(height - 1);
        if (y_shift < 0 || y_shift >= 63 || (x_mask & y_mask) != 0 ||
            (max_x & x_mask) != max_x ||
            (((max_y << y_shift) & y_mask) >> y_shift) != max_y) {
            mask_ok = 0;
        }
    }
    if (width < 0 || height < 0 || !mask_ok ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_buf_dtype(&pix_buf) != FA_DTYPE_U8 || (size_t)pix_buf.len != total_px ||
        fa_buf_dtype(&ft_buf) != FA_DTYPE_U8 || ft_buf.len != 256 ||
        fa_buf_overlaps(&pix_buf, &ft_buf)) {
        PyBuffer_Release(&ft_buf);
        PyBuffer_Release(&pix_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or arguments for maxfinder_watershed_segment");
        return NULL;
    }

    uint8_t *pixels = (uint8_t *)pix_buf.buf;
    const uint8_t *fate_table = (const uint8_t *)ft_buf.buf;

    int oom = 0;
    int overflow_err = 0;

    Py_BEGIN_ALLOW_THREADS
    size_t histogram[256];
    memset(histogram, 0, sizeof(histogram));
    for (size_t i = 0; i < total_px; i++) {
        histogram[pixels[i]]++;
    }
    size_t array_size = total_px - histogram[0] - histogram[255];
    if (array_size > 0) {
        size_t level_start[256];
        size_t level_pos[256];
        memset(level_start, 0, sizeof(level_start));
        int highest_value = 0;
        size_t max_bin_size = 0;
        size_t offset = 0;
        for (int v = 1; v < 255; v++) {
            level_start[v] = offset;
            level_pos[v] = offset;
            offset += histogram[v];
            if (histogram[v] > 0) highest_value = v;
            if (histogram[v] > max_bin_size) max_bin_size = histogram[v];
        }

        size_t set_cap = (total_px + 2) / 3;
        if (max_bin_size < set_cap) set_cap = max_bin_size;
        if (set_cap < 1) set_cap = 1;

        uint64_t *coordinates = (uint64_t *)malloc(array_size * sizeof(uint64_t));
        size_t *set_point_list = (size_t *)malloc(set_cap * sizeof(size_t));
        if (!coordinates || !set_point_list) {
            oom = 1;
        } else {
            /* Raster-order bucketing matching MaximumFinder.java:1147-1157 */
            size_t off = 0;
            for (int y = 0; y < height; y++) {
                uint64_t y_enc = ((uint64_t)(uint32_t)y) << y_shift;
                for (int x = 0; x < width; x++, off++) {
                    uint8_t v = pixels[off];
                    if (v > 0 && v < 255) {
                        coordinates[level_pos[v]++] = (uint64_t)(uint32_t)x | y_enc;
                    }
                }
            }

            ptrdiff_t dir_off[8] = {
                -(ptrdiff_t)width, -(ptrdiff_t)width + 1, 1, (ptrdiff_t)width + 1,
                (ptrdiff_t)width, (ptrdiff_t)width - 1, -1, -(ptrdiff_t)width - 1
            };

            for (int level = highest_value; level >= 1 && !overflow_err; level--) {
                size_t remaining = histogram[level];
                int idle = 0;
                while (remaining > 0 && idle < 8 && !overflow_err) {
                    int d_index = 0;
                    do {
                        size_t n = process_level_u64(
                            MF_DIR_SEQ[d_index % 8], pixels, fate_table,
                            level_start[level], remaining, coordinates,
                            set_point_list, set_cap, width, height,
                            x_mask, y_mask, y_shift, &overflow_err);
                        if (overflow_err) break;
                        remaining -= n;
                        if (n > 0) idle = 0;
                        d_index++;
                    } while (remaining > 0 && idle++ < 8);
                }
                if (!overflow_err && remaining > 0 && level > 1) {
                    int next_level = level;
                    do {
                        next_level--;
                    } while (next_level > 1 && histogram[next_level] == 0);
                    if (next_level > 0) {
                        size_t new_end = level_start[next_level] + histogram[next_level];
                        size_t p = level_start[level];
                        for (size_t r = 0; r < remaining; r++, p++) {
                            uint64_t xy = coordinates[p];
                            int x = (int)(xy & x_mask);
                            int y = (int)((xy & y_mask) >> y_shift);
                            int add = (x == 0 || y == 0 || x == width - 1 || y == height - 1);
                            if (!add) {
                                size_t p_off = (size_t)x + (size_t)y * (size_t)width;
                                for (int d = 0; d < 8; d++) {
                                    if (pixels[(ptrdiff_t)p_off + dir_off[d]] == 0) {
                                        add = 1;
                                        break;
                                    }
                                }
                            }
                            if (add) {
                                coordinates[new_end++] = xy;
                            }
                        }
                        histogram[next_level] = new_end - level_start[next_level];
                    }
                }
            }
        }
        free(set_point_list);
        free(coordinates);
    }
    Py_END_ALLOW_THREADS

    PyBuffer_Release(&ft_buf);
    PyBuffer_Release(&pix_buf);
    if (oom) return PyErr_NoMemory();
    if (overflow_err) {
        PyErr_SetString(PyExc_IndexError, "set_point_list overflow in maxfinder_watershed_segment");
        return NULL;
    }
    Py_RETURN_TRUE;
}

/* -------------------------------------------------------------------------
 * 4. maxfinder_cleanup_extra_lines (:976-1054)
 * ------------------------------------------------------------------------- */
static inline int mf_n_radii(const uint8_t *pixels, int x, int y,
                             int width, int xmax, int ymax, const ptrdiff_t *dir_off) {
    size_t offset = (size_t)x + (size_t)y * (size_t)width;
    int count = 0;
    int prev_set = 1;
    int first_set = 1;
    int interior = (x > 0 && x < xmax && y > 0 && y < ymax);
    for (int d = 0; d < 8; d++) {
        int pixel_set = prev_set;
        if (interior || mf_is_within(x, y, xmax, ymax, d)) {
            int is_set = (pixels[(ptrdiff_t)offset + dir_off[d]] != 255);
            if ((d & 1) == 0) {
                pixel_set = is_set;
            } else if (!is_set) {
                pixel_set = 0;
            }
        } else {
            pixel_set = 1;
        }
        if (pixel_set && !prev_set) count++;
        prev_set = pixel_set;
        if (d == 0) first_set = pixel_set;
    }
    if (first_set && !prev_set) count++;
    return count;
}

static void mf_remove_line_from(uint8_t *pixels, int x, int y,
                                int width, int xmax, int ymax, const ptrdiff_t *dir_off) {
    pixels[(size_t)x + (size_t)y * (size_t)width] = 255;
    int continues;
    do {
        continues = 0;
        for (int d = 0; d < 8; d += 2) {
            if (!mf_is_within(x, y, xmax, ymax, d)) continue;
            uint8_t v = pixels[(ptrdiff_t)((size_t)x + (size_t)y * (size_t)width) + dir_off[d]];
            if (v != 255 && v != 0) {
                int n = mf_n_radii(pixels, x + MF_DIR_X[d], y + MF_DIR_Y[d],
                                   width, xmax, ymax, dir_off);
                if (n <= 1) {
                    x += MF_DIR_X[d];
                    y += MF_DIR_Y[d];
                    pixels[(size_t)x + (size_t)y * (size_t)width] = 255;
                    continues = (n == 1);
                    break;
                }
            }
        }
    } while (continues);
}

PyObject *fa_maxfinder_cleanup_extra_lines(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *pix_obj = NULL;
    int width = 0, height = 0;
    if (!PyArg_ParseTuple(args, "Oii", &pix_obj, &width, &height)) return NULL;

    Py_buffer pix_buf;
    if (PyObject_GetBuffer(pix_obj, &pix_buf, PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT) != 0) return NULL;
    size_t total_px = 0;
    if (width < 0 || height < 0 ||
        fa_mul_size_overflow((size_t)width, (size_t)height, &total_px) ||
        fa_buf_dtype(&pix_buf) != FA_DTYPE_U8 ||
        (size_t)pix_buf.len != total_px) {
        PyBuffer_Release(&pix_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffer or dimensions in maxfinder_cleanup_extra_lines");
        return NULL;
    }

    uint8_t *pixels = (uint8_t *)pix_buf.buf;
    ptrdiff_t dir_off[8] = {
        -(ptrdiff_t)width, -(ptrdiff_t)width + 1, 1, (ptrdiff_t)width + 1,
        (ptrdiff_t)width, (ptrdiff_t)width - 1, -1, -(ptrdiff_t)width - 1
    };
    int xmax = width - 1;
    int ymax = height - 1;

    Py_BEGIN_ALLOW_THREADS
    size_t i = 0;
    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++, i++) {
            uint8_t v = pixels[i];
            if (v != 255 && v != 0) {
                int n = mf_n_radii(pixels, x, y, width, xmax, ymax, dir_off);
                if (n == 0) {
                    pixels[i] = 255;
                } else if (n == 1) {
                    mf_remove_line_from(pixels, x, y, width, xmax, ymax, dir_off);
                }
            }
        }
    }
    Py_END_ALLOW_THREADS

    PyBuffer_Release(&pix_buf);
    Py_RETURN_NONE;
}
