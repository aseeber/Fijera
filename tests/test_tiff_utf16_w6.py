"""ImageJ 1.54p TIFF metadata with astral characters in all three string fields.

Captured from headless jjs with ij.Prefs.intelByteOrder set before constructing
ij.io.TiffEncoder (TiffEncoder.java:27-34). The hex covers tags 50838 and 50839
and the SHA-256 covers the entire ByteArrayOutputStream, including later IFDs.
"""

import hashlib
import io

import numpy as np
import pytest
import tifffile

from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.tiff_encoder import TiffEncoder


@pytest.mark.parametrize(
    "little, counts_hex, metadata_hex, digest",
    [
        (
            False,
            "0000001c 0000000c 00000006 00000000 00000000 00000006 0000000c 00000006",
            "494a494a 696e666f 00000001 6c61626c 00000004 70726f70 00000002 "
            "0041d83ddd2cd835dc53005a 03b1d83ddd2c d835dc530034 "
            "006c0065006e0073d83ddd2c d835dc5300b5",
            "9dd1fc990d58e23a66bf323ec49f49bf584fbb532d953dccdbe2045f320af52c",
        ),
        (
            True,
            "1c000000 0c000000 06000000 00000000 00000000 06000000 0c000000 06000000",
            "4a494a49 6f666e69 01000000 6c62616c 04000000 706f7270 02000000 "
            "41003dd82cdd35d853dc5a00 b1033dd82cdd 35d853dc3400 "
            "6c0065006e0073003dd82cdd 35d853dcb500",
            "d225bdbb01ebc6c3ae384d9ae85ae5924a7ee5c34a45bd7994df9f343424e3f4",
        ),
    ],
    ids=["big-endian", "little-endian"],
)
def test_astral_metadata_matches_imagej_and_decodes_in_tifffile(
    little, counts_hex, metadata_hex, digest
):
    scope, italic_f = "\U0001F52C", "\U0001D453"
    fi = FileInfo(
        width=2,
        height=1,
        n_images=4,
        pixels=list(np.arange(1, 9, dtype=np.uint8).reshape(4, 1, 2)),
        description="ImageJ=1.54p\nimages=4\nslices=4\n\x00",
        info=f"A{scope}{italic_f}Z",
        slice_labels=(f"α{scope}", "", None, f"{italic_f}4"),
        properties=(f"lens{scope}", f"{italic_f}µ"),
    )
    out = io.BytesIO()
    encoder = TiffEncoder(fi, little_endian=little)
    assert encoder.metadata_size == 70
    assert fi.offset == 304
    encoder.write(out)
    data = out.getvalue()
    assert data[202:234] == bytes.fromhex(counts_hex)
    assert data[234:304] == bytes.fromhex(metadata_hex)
    assert hashlib.sha256(data).hexdigest() == digest

    with tifffile.TiffFile(io.BytesIO(data)) as tif:
        assert [page.offset for page in tif.pages] == [8, 312, 450, 588]
        assert [page.dataoffsets for page in tif.pages] == [(304,), (306,), (308,), (310,)]
        metadata = tif.imagej_metadata
        assert metadata["Info"] == fi.info
        # Empty and null labels both occupy zero bytes (TiffEncoder.java:377-382).
        assert metadata["Labels"] == [fi.slice_labels[0], "", "", fi.slice_labels[3]]
        assert metadata["Properties"] == {fi.properties[0]: fi.properties[1]}
