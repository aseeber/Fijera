#include "_kernels.h"

/* Single synchronous 8-neighbor LUT thinning pass (BinaryProcessor.thin, :202-250). */
static size_t thin_pass_impl(const uint8_t *src, uint8_t *dst, int height, int width,
                             const uint8_t *lut, uint8_t bg) {
    size_t removed = 0;
    size_t w = (size_t)width;
    for (int y = 1; y < height - 1; y++) {
        const uint8_t *r_up = src + (size_t)(y - 1) * w;
        const uint8_t *r_mid = src + (size_t)y * w;
        const uint8_t *r_dn = src + (size_t)(y + 1) * w;
        uint8_t *d_mid = dst + (size_t)y * w;
        for (int x = 1; x < width - 1; x++) {
            if (r_mid[x] == bg) continue;
            unsigned int idx = 0;
            if (r_up[x - 1] != bg)  idx |= 1u;
            if (r_up[x]     != bg)  idx |= 2u;
            if (r_up[x + 1] != bg)  idx |= 4u;
            if (r_mid[x + 1] != bg) idx |= 8u;
            if (r_dn[x + 1] != bg)  idx |= 16u;
            if (r_dn[x]     != bg)  idx |= 32u;
            if (r_dn[x - 1] != bg)  idx |= 64u;
            if (r_mid[x - 1] != bg) idx |= 128u;
            if (lut[idx]) {
                d_mid[x] = bg;
                removed++;
            }
        }
    }
    return removed;
}

PyObject *fa_binary_thin_pass(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *src_obj = NULL, *dst_obj = NULL, *lut_obj = NULL;
    int bg_val = 0;
    if (!PyArg_ParseTuple(args, "OOOi", &src_obj, &dst_obj, &lut_obj, &bg_val)) {
        return NULL;
    }

    Py_buffer src_buf, dst_buf, lut_buf;
    if (PyObject_GetBuffer(src_obj, &src_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    if (PyObject_GetBuffer(dst_obj, &dst_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        PyBuffer_Release(&src_buf);
        return NULL;
    }
    if (PyObject_GetBuffer(lut_obj, &lut_buf, PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
        PyBuffer_Release(&dst_buf);
        PyBuffer_Release(&src_buf);
        return NULL;
    }

    FaDtype lut_dt = fa_buf_dtype(&lut_buf);
    size_t total = 0;
    if (fa_buf_dtype(&src_buf) != FA_DTYPE_U8 || fa_buf_dtype(&dst_buf) != FA_DTYPE_U8 ||
        (lut_dt != FA_DTYPE_U8 && lut_dt != FA_DTYPE_BOOL) ||
        src_buf.ndim != 2 || dst_buf.ndim != 2 ||
        src_buf.shape[0] != dst_buf.shape[0] || src_buf.shape[1] != dst_buf.shape[1] ||
        !fa_dim_fits_int(src_buf.shape[0]) || !fa_dim_fits_int(src_buf.shape[1]) ||
        fa_mul_size_overflow((size_t)src_buf.shape[0], (size_t)src_buf.shape[1], &total) ||
        lut_buf.len != 256 || bg_val < 0 || bg_val > 255 ||
        fa_buf_overlaps(&src_buf, &dst_buf) || fa_buf_overlaps(&dst_buf, &lut_buf)) {
        PyBuffer_Release(&lut_buf);
        PyBuffer_Release(&dst_buf);
        PyBuffer_Release(&src_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or arguments for binary_thin_pass");
        return NULL;
    }

    int height = (int)src_buf.shape[0];
    int width = (int)src_buf.shape[1];
    const uint8_t *src = (const uint8_t *)src_buf.buf;
    uint8_t *dst = (uint8_t *)dst_buf.buf;
    const uint8_t *lut = (const uint8_t *)lut_buf.buf;
    uint8_t bg = (uint8_t)bg_val;
    size_t removed = 0;

    Py_BEGIN_ALLOW_THREADS
    if (total > 0) {
        memcpy(dst, src, total);
    }
    if (height >= 3 && width >= 3) {
        removed = thin_pass_impl(src, dst, height, width, lut, bg);
    }
    Py_END_ALLOW_THREADS

    PyBuffer_Release(&lut_buf);
    PyBuffer_Release(&dst_buf);
    PyBuffer_Release(&src_buf);
    return PyLong_FromSize_t(removed);
}

/* Synchronous in-place pass using a deletion offset list (avoids full-frame memcpy). */
static size_t skel_dense_pass(uint8_t *pix, int y_min, int y_max, int width,
                              const uint8_t *lut, uint8_t bg,
                              size_t *del_offs, int *out_ymin, int *out_ymax) {
    size_t n_del = 0;
    size_t w = (size_t)width;
    int new_ymin = y_max + 1;
    int new_ymax = y_min - 1;
    for (int y = y_min; y <= y_max; y++) {
        const uint8_t *r_up = pix + (size_t)(y - 1) * w;
        const uint8_t *r_mid = pix + (size_t)y * w;
        const uint8_t *r_dn = pix + (size_t)(y + 1) * w;
        int row_has_fg = 0;
        for (int x = 1; x < width - 1; x++) {
            if (r_mid[x] == bg) continue;
            unsigned int idx = 0;
            if (r_up[x - 1] != bg)  idx |= 1u;
            if (r_up[x]     != bg)  idx |= 2u;
            if (r_up[x + 1] != bg)  idx |= 4u;
            if (r_mid[x + 1] != bg) idx |= 8u;
            if (r_dn[x + 1] != bg)  idx |= 16u;
            if (r_dn[x]     != bg)  idx |= 32u;
            if (r_dn[x - 1] != bg)  idx |= 64u;
            if (r_mid[x - 1] != bg) idx |= 128u;
            if (lut[idx]) {
                del_offs[n_del++] = (size_t)y * w + (size_t)x;
            } else {
                row_has_fg = 1;
            }
        }
        if (row_has_fg) {
            if (y < new_ymin) new_ymin = y;
            if (y > new_ymax) new_ymax = y;
        }
    }
    for (size_t k = 0; k < n_del; k++) {
        pix[del_offs[k]] = bg;
    }
    *out_ymin = new_ymin;
    *out_ymax = new_ymax;
    return n_del;
}

static size_t skel_sparse_pass(uint8_t *pix, int width, const uint8_t *lut, uint8_t bg,
                               size_t *active, size_t *n_active_io, size_t *del_offs) {
    size_t n_act = *n_active_io;
    size_t w = (size_t)width;
    size_t n_del = 0;
    size_t n_keep = 0;
    for (size_t i = 0; i < n_act; i++) {
        size_t off = active[i];
        unsigned int idx = 0;
        if (pix[off - w - 1] != bg) idx |= 1u;
        if (pix[off - w]     != bg) idx |= 2u;
        if (pix[off - w + 1] != bg) idx |= 4u;
        if (pix[off + 1]     != bg) idx |= 8u;
        if (pix[off + w + 1] != bg) idx |= 16u;
        if (pix[off + w]     != bg) idx |= 32u;
        if (pix[off + w - 1] != bg) idx |= 64u;
        if (pix[off - 1]     != bg) idx |= 128u;
        if (lut[idx]) {
            del_offs[n_del++] = off;
        } else {
            active[n_keep++] = off;
        }
    }
    for (size_t k = 0; k < n_del; k++) {
        pix[del_offs[k]] = bg;
    }
    *n_active_io = n_keep;
    return n_del;
}

PyObject *fa_binary_skeletonize_loop(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *out_obj = NULL;
    int bg_val = 0;
    PyObject *l1e_obj = NULL, *l1o_obj = NULL, *l2e_obj = NULL, *l2o_obj = NULL;
    if (!PyArg_ParseTuple(args, "OiOOOO", &out_obj, &bg_val,
                          &l1e_obj, &l1o_obj, &l2e_obj, &l2o_obj)) {
        return NULL;
    }

    Py_buffer out_buf, luts_buf[4];
    PyObject *lut_objs[4] = {l1e_obj, l1o_obj, l2e_obj, l2o_obj};
    if (PyObject_GetBuffer(out_obj, &out_buf,
                           PyBUF_C_CONTIGUOUS | PyBUF_WRITABLE | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
        return NULL;
    }
    int got_luts = 0;
    for (int i = 0; i < 4; i++) {
        if (PyObject_GetBuffer(lut_objs[i], &luts_buf[i],
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            for (int j = 0; j < got_luts; j++) PyBuffer_Release(&luts_buf[j]);
            PyBuffer_Release(&out_buf);
            return NULL;
        }
        got_luts++;
    }

    size_t total = 0;
    int ok = (fa_buf_dtype(&out_buf) == FA_DTYPE_U8 && out_buf.ndim == 2 &&
              fa_dim_fits_int(out_buf.shape[0]) && fa_dim_fits_int(out_buf.shape[1]) &&
              !fa_mul_size_overflow((size_t)out_buf.shape[0], (size_t)out_buf.shape[1], &total) &&
              bg_val >= 0 && bg_val <= 255);
    for (int i = 0; i < 4 && ok; i++) {
        FaDtype dt = fa_buf_dtype(&luts_buf[i]);
        if ((dt != FA_DTYPE_U8 && dt != FA_DTYPE_BOOL) || luts_buf[i].len != 256 ||
            fa_buf_overlaps(&out_buf, &luts_buf[i])) {
            ok = 0;
        }
    }
    if (!ok) {
        for (int j = 0; j < 4; j++) PyBuffer_Release(&luts_buf[j]);
        PyBuffer_Release(&out_buf);
        PyErr_SetString(PyExc_ValueError, "invalid buffers or arguments for binary_skeletonize_loop");
        return NULL;
    }

    int height = (int)out_buf.shape[0];
    int width = (int)out_buf.shape[1];
    uint8_t *pix = (uint8_t *)out_buf.buf;
    uint8_t bg = (uint8_t)bg_val;
    const uint8_t *lut1[2] = {(const uint8_t *)luts_buf[0].buf, (const uint8_t *)luts_buf[1].buf};
    const uint8_t *lut2[2] = {(const uint8_t *)luts_buf[2].buf, (const uint8_t *)luts_buf[3].buf};

    int oom = 0;
    if (height >= 3 && width >= 3) {
        size_t interior = (size_t)(height - 2) * (size_t)(width - 2);
        size_t *del_offs = (size_t *)malloc(interior * sizeof(size_t));
        size_t *active = NULL;
        if (!del_offs) {
            oom = 1;
        } else {
            Py_BEGIN_ALLOW_THREADS
            size_t n_fg = 0;
            size_t w = (size_t)width;
            int y_min = height, y_max = -1;
            for (int y = 1; y < height - 1; y++) {
                const uint8_t *row = pix + (size_t)y * w;
                int row_fg = 0;
                for (int x = 1; x < width - 1; x++) {
                    if (row[x] != bg) {
                        n_fg++;
                        row_fg = 1;
                    }
                }
                if (row_fg) {
                    if (y < y_min) y_min = y;
                    if (y > y_max) y_max = y;
                }
            }

            if (n_fg > 0) {
                size_t sparse_thresh = interior / 5;
                if (sparse_thresh < 4096) sparse_thresh = 4096;
                int use_sparse = 0;
                size_t n_active = 0;
                int pass = 0;

                for (int tbl_idx = 0; tbl_idx < 2; tbl_idx++) {
                    const uint8_t *const *tbl = (tbl_idx == 0) ? lut1 : lut2;
                    for (;;) {
                        size_t pair_removed = 0;
                        for (int sub = 0; sub < 2; sub++) {
                            const uint8_t *lut = tbl[pass & 1];
                            pass++;
                            if (n_fg == 0) continue;
                            if (!use_sparse && n_fg <= sparse_thresh) {
                                active = (size_t *)malloc(n_fg * sizeof(size_t));
                                if (active) {
                                    n_active = 0;
                                    for (int y = y_min; y <= y_max; y++) {
                                        const uint8_t *row = pix + (size_t)y * w;
                                        for (int x = 1; x < width - 1; x++) {
                                            if (row[x] != bg) {
                                                active[n_active++] = (size_t)y * w + (size_t)x;
                                            }
                                        }
                                    }
                                    use_sparse = 1;
                                }
                            }
                            size_t rem = 0;
                            if (use_sparse) {
                                rem = skel_sparse_pass(pix, width, lut, bg, active,
                                                       &n_active, del_offs);
                                n_fg = n_active;
                            } else {
                                if (y_min <= y_max) {
                                    int ny0 = y_min, ny1 = y_max;
                                    rem = skel_dense_pass(pix, y_min, y_max, width, lut, bg,
                                                          del_offs, &ny0, &ny1);
                                    y_min = ny0;
                                    y_max = ny1;
                                    n_fg -= rem;
                                }
                            }
                            pair_removed += rem;
                        }
                        if (pair_removed == 0) break;
                    }
                }
            }
            free(active);
            free(del_offs);
            Py_END_ALLOW_THREADS
        }
    }

    for (int j = 0; j < 4; j++) PyBuffer_Release(&luts_buf[j]);
    PyBuffer_Release(&out_buf);
    if (oom) return PyErr_NoMemory();
    Py_RETURN_NONE;
}
