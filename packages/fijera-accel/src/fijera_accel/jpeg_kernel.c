#include "_kernels.h"

static const int JPEG_NATURAL_ORDER[64] = {
    0,  1,  8, 16,  9,  2,  3, 10,
    17, 24, 32, 25, 18, 11,  4,  5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13,  6,  7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63
};

typedef struct {
    uint8_t *data;
    size_t len;
    size_t cap;
    uint64_t buf;
    int bits;
} JpegBitBuf;

static int bb_grow(JpegBitBuf *bb, size_t need) {
    if (need > (size_t)PY_SSIZE_T_MAX - bb->len) return 0;
    size_t new_cap = (bb->cap == 0) ? 4096 : bb->cap;
    while (new_cap < bb->len + need) {
        if (new_cap > SIZE_MAX / 2) return 0;
        new_cap *= 2;
    }
    uint8_t *p = (uint8_t *)realloc(bb->data, new_cap);
    if (!p) return 0;
    bb->data = p;
    bb->cap = new_cap;
    return 1;
}

static inline int bb_emit(JpegBitBuf *bb, uint32_t code, int size) {
    if (size <= 0) return 1;
    if (size > 32) return 0;
    uint64_t mask = (size >= 32) ? 0xFFFFFFFFULL : ((1ULL << size) - 1ULL);
    bb->buf = (bb->buf << size) | ((uint64_t)code & mask);
    bb->bits += size;
    if (bb->cap - bb->len < 16) {
        if (!bb_grow(bb, 16)) return 0;
    }
    while (bb->bits >= 8) {
        bb->bits -= 8;
        uint8_t byte = (uint8_t)((bb->buf >> bb->bits) & 0xFFu);
        bb->data[bb->len++] = byte;
        if (byte == 0xFFu) {
            bb->data[bb->len++] = 0x00u;
        }
    }
    bb->buf &= (1ULL << bb->bits) - 1ULL;
    return 1;
}

static inline int bit_length_u64(uint64_t v) {
    int n = 0;
    while (v != 0) {
        n++;
        v >>= 1;
    }
    return n;
}

typedef struct {
    const int64_t *blocks;
    Py_ssize_t blocks_down;
    Py_ssize_t blocks_across;
    int h_samp;
    int v_samp;
    const uint32_t *dc_code;
    const uint8_t *dc_size;
    Py_ssize_t dc_len;
    const uint32_t *ac_code;
    const uint8_t *ac_size;
    Py_ssize_t ac_len;
} JpegComp;

static int encode_one_block(JpegBitBuf *bb, const int64_t *block, int64_t last_dc,
                            const JpegComp *comp, int64_t *out_dc) {
    int64_t dc = block[0];
    /* The distance between two int64 coefficients fits uint64 even when
       their signed difference would overflow. JPEG complements negative magnitudes. */
    bool negative = dc < last_dc;
    uint64_t mag = negative ? (uint64_t)last_dc - (uint64_t)dc
                            : (uint64_t)dc - (uint64_t)last_dc;
    int nbits = bit_length_u64(mag);
    if (nbits > 32 || nbits >= comp->dc_len || comp->dc_size[nbits] == 0) return -2;

    if (!bb_emit(bb, comp->dc_code[nbits], comp->dc_size[nbits])) return -1;
    if (nbits > 0) {
        uint32_t val_bits = negative ? ~(uint32_t)mag : (uint32_t)mag;
        if (!bb_emit(bb, val_bits, nbits)) return -1;
    }

    uint32_t zrl_code = comp->ac_code[0xF0];
    int zrl_size = comp->ac_size[0xF0];
    int run = 0;
    for (int k = 1; k < 64; k++) {
        int64_t value = block[JPEG_NATURAL_ORDER[k]];
        if (value == 0) {
            run++;
            continue;
        }
        while (run > 15) {
            if (zrl_size == 0) return -2;
            if (!bb_emit(bb, zrl_code, zrl_size)) return -1;
            run -= 16;
        }
        uint64_t vmag = (value < 0) ? 0ULL - (uint64_t)value : (uint64_t)value;
        int vbits = bit_length_u64(vmag);
        int sym = (run << 4) + vbits;
        if (vbits > 15 || sym >= comp->ac_len || comp->ac_size[sym] == 0) return -2;
        if (!bb_emit(bb, comp->ac_code[sym], comp->ac_size[sym])) return -1;
        uint32_t val_bits = (value < 0) ? ~(uint32_t)vmag : (uint32_t)vmag;
        if (!bb_emit(bb, val_bits, vbits)) return -1;
        run = 0;
    }
    if (run > 0) {
        if (comp->ac_size[0x00] == 0) return -2;
        if (!bb_emit(bb, comp->ac_code[0x00], comp->ac_size[0x00])) return -1;
    }
    *out_dc = dc;
    return 0;
}

static int encode_zero_block(JpegBitBuf *bb, const JpegComp *comp) {
    /* DC diff == 0 (category 0) + all 63 AC == 0 (EOB 0x00) */
    if (comp->dc_size[0] == 0 || comp->ac_size[0x00] == 0) return -2;
    if (!bb_emit(bb, comp->dc_code[0], comp->dc_size[0])) return -1;
    if (!bb_emit(bb, comp->ac_code[0x00], comp->ac_size[0x00])) return -1;
    return 0;
}

PyObject *fa_jpeg_encode_scan(PyObject *self, PyObject *args) {
    (void)self;
    PyObject *blocks_obj = NULL;
    PyObject *sampling_obj = NULL;
    PyObject *huff_obj = NULL;
    Py_ssize_t mcu_rows = 0, mcus_across = 0;
    if (!PyArg_ParseTuple(args, "OOOnn", &blocks_obj, &sampling_obj, &huff_obj,
                          &mcu_rows, &mcus_across)) {
        return NULL;
    }
    if (mcu_rows < 0 || mcus_across < 0) {
        PyErr_SetString(PyExc_ValueError, "mcu_rows and mcus_across must be >= 0");
        return NULL;
    }

    PyObject *blocks_seq = PySequence_Fast(blocks_obj, "blocks must be a sequence");
    PyObject *samp_seq = PySequence_Fast(sampling_obj, "sampling must be a sequence");
    PyObject *huff_seq = PySequence_Fast(huff_obj, "huff_tables must be a sequence");
    if (!blocks_seq || !samp_seq || !huff_seq) {
        Py_XDECREF(blocks_seq);
        Py_XDECREF(samp_seq);
        Py_XDECREF(huff_seq);
        return NULL;
    }

    Py_ssize_t n_comp = PySequence_Fast_GET_SIZE(blocks_seq);
    if (n_comp < 1 || n_comp > 4 ||
        PySequence_Fast_GET_SIZE(samp_seq) != n_comp ||
        PySequence_Fast_GET_SIZE(huff_seq) != n_comp) {
        Py_DECREF(blocks_seq);
        Py_DECREF(samp_seq);
        Py_DECREF(huff_seq);
        PyErr_SetString(PyExc_ValueError, "invalid component count in jpeg_encode_scan");
        return NULL;
    }

    Py_buffer block_bufs[4];
    Py_buffer dc_code_bufs[4], dc_size_bufs[4], ac_code_bufs[4], ac_size_bufs[4];
    bool have_blk[4] = {false, false, false, false};
    bool have_huff[4][4] = {{false}};
    JpegComp comps[4];
    memset(comps, 0, sizeof(comps));

    int ok = 1;
    for (Py_ssize_t ci = 0; ci < n_comp && ok; ci++) {
        PyObject *blk_item = PySequence_Fast_GET_ITEM(blocks_seq, ci);
        if (PyObject_GetBuffer(blk_item, &block_bufs[ci],
                               PyBUF_C_CONTIGUOUS | PyBUF_FORMAT | PyBUF_STRIDES) != 0) {
            ok = 0;
            break;
        }
        have_blk[ci] = true;
        if (fa_buf_dtype(&block_bufs[ci]) != FA_DTYPE_I64 ||
            block_bufs[ci].ndim != 3 || block_bufs[ci].shape[2] != 64) {
            PyErr_SetString(PyExc_ValueError, "blocks must be C-contiguous int64 (bh, bw, 64)");
            ok = 0;
            break;
        }
        comps[ci].blocks = (const int64_t *)block_bufs[ci].buf;
        comps[ci].blocks_down = block_bufs[ci].shape[0];
        comps[ci].blocks_across = block_bufs[ci].shape[1];

        PyObject *s_item = PySequence_Fast_GET_ITEM(samp_seq, ci);
        if (!PyArg_ParseTuple(s_item, "ii", &comps[ci].h_samp, &comps[ci].v_samp)) {
            ok = 0;
            break;
        }
        if (comps[ci].h_samp < 1 || comps[ci].v_samp < 1) {
            PyErr_SetString(PyExc_ValueError, "sampling factors must be >= 1");
            ok = 0;
            break;
        }
        if (mcu_rows > PY_SSIZE_T_MAX / comps[ci].v_samp ||
            mcus_across > PY_SSIZE_T_MAX / comps[ci].h_samp) {
            PyErr_SetString(PyExc_OverflowError, "JPEG component dimensions overflow");
            ok = 0;
            break;
        }

        PyObject *h_item = PySequence_Fast_GET_ITEM(huff_seq, ci);
        PyObject *o_dc_c = NULL, *o_dc_s = NULL, *o_ac_c = NULL, *o_ac_s = NULL;
        if (!PyArg_ParseTuple(h_item, "OOOO", &o_dc_c, &o_dc_s, &o_ac_c, &o_ac_s)) {
            ok = 0;
            break;
        }
        if (PyObject_GetBuffer(o_dc_c, &dc_code_bufs[ci], PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        have_huff[ci][0] = true;
        if (PyObject_GetBuffer(o_dc_s, &dc_size_bufs[ci], PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        have_huff[ci][1] = true;
        if (PyObject_GetBuffer(o_ac_c, &ac_code_bufs[ci], PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        have_huff[ci][2] = true;
        if (PyObject_GetBuffer(o_ac_s, &ac_size_bufs[ci], PyBUF_C_CONTIGUOUS | PyBUF_FORMAT) != 0) {
            ok = 0; break;
        }
        have_huff[ci][3] = true;

        if (fa_buf_dtype(&dc_code_bufs[ci]) != FA_DTYPE_U32 ||
            fa_buf_dtype(&dc_size_bufs[ci]) != FA_DTYPE_U8 ||
            fa_buf_dtype(&ac_code_bufs[ci]) != FA_DTYPE_U32 ||
            fa_buf_dtype(&ac_size_bufs[ci]) != FA_DTYPE_U8 ||
            dc_code_bufs[ci].len / 4 < 12 ||
            dc_size_bufs[ci].len < 12 ||
            ac_code_bufs[ci].len / 4 < 256 ||
            ac_size_bufs[ci].len < 256) {
            PyErr_SetString(PyExc_ValueError, "invalid Huffman table buffers");
            ok = 0;
            break;
        }
        Py_ssize_t dc_code_len = dc_code_bufs[ci].len / 4;
        Py_ssize_t dc_size_len = dc_size_bufs[ci].len;
        Py_ssize_t ac_code_len = ac_code_bufs[ci].len / 4;
        Py_ssize_t ac_size_len = ac_size_bufs[ci].len;
        comps[ci].dc_code = (const uint32_t *)dc_code_bufs[ci].buf;
        comps[ci].dc_size = (const uint8_t *)dc_size_bufs[ci].buf;
        comps[ci].dc_len = (dc_code_len < dc_size_len) ? dc_code_len : dc_size_len;
        comps[ci].ac_code = (const uint32_t *)ac_code_bufs[ci].buf;
        comps[ci].ac_size = (const uint8_t *)ac_size_bufs[ci].buf;
        comps[ci].ac_len = (ac_code_len < ac_size_len) ? ac_code_len : ac_size_len;
    }

    JpegBitBuf bb = {NULL, 0, 0, 0, 0};
    int err_code = 0;

    size_t init_cap = 0;
    if (ok && (fa_mul_size_overflow((size_t)mcu_rows, (size_t)mcus_across, &init_cap) ||
               fa_mul_size_overflow(init_cap, (size_t)n_comp * 8, &init_cap))) {
        PyErr_SetString(PyExc_OverflowError, "JPEG scan dimensions overflow");
        ok = 0;
    }
    if (ok && init_cap != 0) {
        if (init_cap < 4096) init_cap = 4096;
        if (init_cap > (size_t)64 * 1024 * 1024) init_cap = (size_t)64 * 1024 * 1024;
        bb.data = (uint8_t *)malloc(init_cap);
        if (!bb.data) {
            err_code = -1;
        } else {
            bb.cap = init_cap;
            int64_t last_dc[4] = {0, 0, 0, 0};
            Py_BEGIN_ALLOW_THREADS
            for (Py_ssize_t my = 0; my < mcu_rows && err_code == 0; my++) {
                for (Py_ssize_t mx = 0; mx < mcus_across && err_code == 0; mx++) {
                    for (Py_ssize_t ci = 0; ci < n_comp && err_code == 0; ci++) {
                        const JpegComp *comp = &comps[ci];
                        int v_samp = comp->v_samp;
                        int h_samp = comp->h_samp;
                        Py_ssize_t bd = comp->blocks_down;
                        Py_ssize_t ba = comp->blocks_across;
                        for (int by = 0; by < v_samp && err_code == 0; by++) {
                            Py_ssize_t row = my * v_samp + by;
                            if (row >= bd) {
                                for (int bx = 0; bx < h_samp; bx++) {
                                    err_code = encode_zero_block(&bb, comp);
                                    if (err_code != 0) break;
                                }
                                continue;
                            }
                            const int64_t *row_ptr = comp->blocks + row * ba * 64;
                            for (int bx = 0; bx < h_samp && err_code == 0; bx++) {
                                Py_ssize_t col = mx * h_samp + bx;
                                if (col < ba) {
                                    int64_t new_dc = last_dc[ci];
                                    err_code = encode_one_block(&bb, row_ptr + col * 64,
                                                                last_dc[ci], comp, &new_dc);
                                    last_dc[ci] = new_dc;
                                } else {
                                    err_code = encode_zero_block(&bb, comp);
                                }
                            }
                        }
                    }
                }
            }
            if (err_code == 0 && bb.bits > 0) {
                if (!bb_emit(&bb, 0x7Fu, 7)) err_code = -1;
            }
            Py_END_ALLOW_THREADS
        }
    }

    for (Py_ssize_t ci = 0; ci < n_comp; ci++) {
        if (have_blk[ci]) PyBuffer_Release(&block_bufs[ci]);
        if (have_huff[ci][0]) PyBuffer_Release(&dc_code_bufs[ci]);
        if (have_huff[ci][1]) PyBuffer_Release(&dc_size_bufs[ci]);
        if (have_huff[ci][2]) PyBuffer_Release(&ac_code_bufs[ci]);
        if (have_huff[ci][3]) PyBuffer_Release(&ac_size_bufs[ci]);
    }
    Py_DECREF(blocks_seq);
    Py_DECREF(samp_seq);
    Py_DECREF(huff_seq);

    if (!ok) {
        free(bb.data);
        return NULL;
    }
    if (err_code == -1) {
        free(bb.data);
        return PyErr_NoMemory();
    }
    if (err_code == -2) {
        free(bb.data);
        PyErr_SetString(PyExc_ValueError, "DCT coefficient out of Huffman table range");
        return NULL;
    }
    PyObject *res = PyBytes_FromStringAndSize((const char *)bb.data, (Py_ssize_t)bb.len);
    free(bb.data);
    return res;
}
