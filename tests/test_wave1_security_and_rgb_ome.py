"""Zero-Qt security hardening and RGB OME-TIFF regression tests (Wave 1A)."""
from __future__ import annotations

import collections
import http.server
import io
import pathlib
import pickle
import socketserver
import threading
import urllib.error
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from fijera import api
from pyfiji.ext import annotations, readers, tracking, writers
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, ArrayPlanes, ImagePlus


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def _write_raw_npy_with_pickle(path: pathlib.Path, pickle_bytes: bytes, shape: tuple[int, ...] = ()) -> None:
    """Write a valid NPY v1.0 object-array header followed by raw pickle bytes."""
    buf = io.BytesIO()
    np.lib.format.write_array_header_1_0(
        buf,
        {"descr": "|O", "fortran_order": False, "shape": shape},
    )
    buf.write(pickle_bytes)
    path.write_bytes(buf.getvalue())


class _MaliciousEval:
    def __reduce__(self):
        return (eval, ("1 + 1",))


class _MaliciousOsSystem:
    def __reduce__(self):
        import os

        return (os.system, ("echo SHOULD_NEVER_RUN",))


class _MaliciousImport:
    def __reduce__(self):
        return (__import__, ("os",))


class TestCellposeRestrictedUnpickler:
    def test_valid_cellpose_dict_roundtrips_2d_and_3d(self, tmp_path: pathlib.Path) -> None:
        masks = np.zeros((16, 16), dtype=np.uint16)
        masks[2:6, 2:6] = 1
        masks[9:13, 9:13] = 2
        payload = {
            "masks": masks,
            "outlines": (masks > 0).astype(np.uint8),
            "flows": [np.zeros((16, 16, 3), dtype=np.uint8)],
            "img": np.zeros((16, 16), dtype=np.uint16),
            "diameter": np.float32(15.0),
            "extra": collections.OrderedDict([("a", 1), ("b", 2)]),
            "source_path": pathlib.PurePosixPath("/data/sample.tif"),
        }
        seg_path = tmp_path / "sample_seg.npy"
        np.save(seg_path, payload, allow_pickle=True)

        loaded = annotations.load_cellpose_seg(seg_path)
        assert np.array_equal(loaded["masks"], masks)
        assert len(loaded["rois"]) == 2
        assert loaded["metadata"]["diameter"] == pytest.approx(15.0)
        assert loaded["metadata"]["has_img"] is True
        assert loaded["metadata"]["has_flows"] is True

    def test_valid_1_element_object_array_loads(self, tmp_path: pathlib.Path) -> None:
        masks = np.zeros((8, 8), dtype=np.int32)
        masks[1:4, 1:4] = 1
        arr = np.empty((1,), dtype=object)
        arr[0] = {"masks": masks}
        seg_path = tmp_path / "elem1_seg.npy"
        np.save(seg_path, arr, allow_pickle=True)

        loaded = annotations.load_cellpose_seg(seg_path)
        assert np.array_equal(loaded["masks"], masks)

    def test_numpy_1x_pickle_module_paths_load(self, tmp_path: pathlib.Path) -> None:
        masks = np.zeros((6, 6), dtype=np.uint16)
        masks[1:3, 1:3] = 1
        seg_path = tmp_path / "np1_seg.npy"
        # Protocol 2 uses newline-delimited GLOBAL opcodes (no FRAME length prefix),
        # letting us rewrite `numpy._core.multiarray` to NumPy 1.x's `numpy.core.multiarray`.
        pkl = pickle.dumps(
            np.array({"masks": masks, "diameter": np.float32(10.0)}, dtype=object),
            protocol=2,
        )
        pkl_np1 = pkl.replace(b"numpy._core.multiarray", b"numpy.core.multiarray")
        assert b"numpy.core.multiarray" in pkl_np1
        _write_raw_npy_with_pickle(seg_path, pkl_np1, shape=())

        loaded = annotations.load_cellpose_seg(seg_path)
        assert np.array_equal(loaded["masks"], masks)
        assert loaded["metadata"]["diameter"] == pytest.approx(10.0)

    @pytest.mark.parametrize("malicious", [_MaliciousEval(), _MaliciousOsSystem(), _MaliciousImport()])
    def test_malicious_pickle_globals_rejected_without_execution(
        self, tmp_path: pathlib.Path, malicious: object
    ) -> None:
        seg_path = tmp_path / "evil_seg.npy"
        payload_bytes = pickle.dumps(malicious, protocol=4)
        _write_raw_npy_with_pickle(seg_path, payload_bytes, shape=())

        with pytest.raises(ValueError, match="unsafe or invalid"):
            annotations.load_cellpose_seg(seg_path)

    def test_persistent_id_pickle_rejected(self, tmp_path: pathlib.Path) -> None:
        seg_path = tmp_path / "persid_seg.npy"
        buf = io.BytesIO()

        class _PersPickler(pickle.Pickler):
            def persistent_id(self, obj):
                if obj == "SENTINEL":
                    return "evil_pid"
                return None

        _PersPickler(buf, protocol=4).dump({"masks": "SENTINEL"})
        _write_raw_npy_with_pickle(seg_path, buf.getvalue(), shape=())

        with pytest.raises(ValueError, match="unsafe or invalid"):
            annotations.load_cellpose_seg(seg_path)


class TestZarrStoreSecurity:
    @pytest.mark.parametrize(
        "bad_url",
        [
            "file:///etc/passwd",
            "ftp://example.org/data.ome.zarr",
            "gopher://example.org/data.ome.zarr",
            "data:text/plain;base64,SGVsbG8=",
            "http:///no-host/data.ome.zarr",
            "http://example.org/data.ome.zarr\r\nX-Injected: 1",
        ],
    )
    def test_http_zarr_store_rejects_disallowed_schemes(self, bad_url: str) -> None:
        with pytest.raises(ValueError):
            readers._HttpZarrStore(bad_url)

    @pytest.mark.parametrize(
        "bad_rel",
        [
            "../secret",
            "a/../../secret",
            "%2e%2e/secret",
            "a/%2E%2E/b",
            "a\\b",
            "0/0.0?token=1",
            "0/0.0#frag",
            "0/\x00bad",
        ],
    )
    def test_http_zarr_store_rejects_traversal_and_smuggling(self, bad_rel: str) -> None:
        store = readers._HttpZarrStore("https://example.org/store.ome.zarr")
        with pytest.raises(ValueError):
            store._url_for(bad_rel)

    @pytest.mark.parametrize("bad_rel", ["../secret", "a/../../secret", "%2e%2e/secret", "a\\b"])
    def test_local_zarr_store_rejects_traversal(self, tmp_path: pathlib.Path, bad_rel: str) -> None:
        store = readers._LocalZarrStore(tmp_path)
        with pytest.raises(ValueError):
            store._resolve(bad_rel)

    def test_http_zarr_store_enforces_size_and_redirect_caps(self) -> None:
        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/store/ok":
                    body = b"12345"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/store/big_cl":
                    body = b"x" * 100
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/store/big_stream":
                    body = b"y" * 100
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/store/redir1":
                    self.send_response(302)
                    self.send_header("Location", "/store/ok")
                    self.end_headers()
                elif self.path == "/store/redir_loop":
                    self.send_response(302)
                    self.send_header("Location", "/store/redir_loop")
                    self.end_headers()
                elif self.path == "/store/redir_file":
                    self.send_response(302)
                    self.send_header("Location", "file:///etc/passwd")
                    self.end_headers()
                elif self.path == "/store/redir_ftp":
                    self.send_response(302)
                    self.send_header("Location", "ftp://example.org/secret")
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

        server = _ThreadedHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            store = readers._HttpZarrStore(
                f"http://127.0.0.1:{port}/store",
                timeout=5.0,
                max_bytes=16,
                max_redirects=2,
            )
            assert store.read_bytes("ok") == b"12345"
            assert store.read_bytes("missing") is None
            assert store.read_bytes("redir1") == b"12345"

            with pytest.raises(ValueError, match="Content-Length"):
                store.read_bytes("big_cl")

            with pytest.raises(ValueError, match="exceeds 16-byte limit"):
                store.read_bytes("big_stream")

            with pytest.raises(ValueError, match="Disallowed redirect target scheme"):
                store.read_bytes("redir_file")

            with pytest.raises(ValueError, match="Disallowed redirect target scheme"):
                store.read_bytes("redir_ftp")

            with pytest.raises(urllib.error.HTTPError):
                store.read_bytes("redir_loop")
        finally:
            server.shutdown()
            server.server_close()


class TestXmlSecurityGuards:
    def test_safe_parse_xml_rejects_billion_laughs_and_xxe(self) -> None:
        bomb = (
            '<?xml version="1.0"?>'
            '<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;">]>'
            "<lolz>&lol2;</lolz>"
        )
        with pytest.raises(ValueError, match="DOCTYPE/ENTITY"):
            readers._safe_parse_xml(bomb)

        xxe = (
            '<?xml version="1.0"?>'
            '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
            "<foo>&xxe;</foo>"
        )
        with pytest.raises(ValueError, match="DOCTYPE/ENTITY"):
            readers._safe_parse_xml(xxe)

    def test_safe_parse_xml_enforces_size_limit_and_handles_namespaces(self) -> None:
        with pytest.raises(ValueError, match="exceeds"):
            readers._safe_parse_xml("<a/>", max_bytes=2)

        root = readers._safe_parse_xml(
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
            '<Image Name="A &amp; B &#181;m"/>'
            "</OME>"
        )
        assert root.tag == "{http://www.openmicroscopy.org/Schemas/OME/2016-06}OME"
        assert root[0].attrib["Name"] == "A & B µm"

        with pytest.raises(ET.ParseError):
            readers._safe_parse_xml("<OME><unclosed>")

    def test_import_trackmate_xml_rejects_doctype_entity(self, tmp_path: pathlib.Path) -> None:
        evil_xml = tmp_path / "evil_trackmate.xml"
        evil_xml.write_text(
            '<?xml version="1.0"?>'
            '<!DOCTYPE TrackMate [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
            "<TrackMate><Model>&xxe;</Model></TrackMate>",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="DOCTYPE/ENTITY"):
            tracking.import_trackmate_xml(evil_xml)

    def test_enrich_ome_tiff_rejects_doctype_entity(self) -> None:
        imp = ImagePlus("test", ArrayPlanes(np.zeros((1, 1, 1, 4, 4), dtype=np.uint8)), 0)
        evil_ome = (
            '<?xml version="1.0"?>'
            '<!DOCTYPE OME [<!ENTITY a "boom">]>'
            "<OME><Image><Pixels SizeC='1' SizeZ='1' SizeT='1'/></Image></OME>"
        )
        with pytest.raises(ValueError, match="DOCTYPE/ENTITY"):
            readers.enrich_ome_tiff(imp, None, evil_ome)


class TestRgbOmeTiffRoundTrip:
    def test_rgb_timelapse_preserves_t_axis_and_pixels(self, tmp_path: pathlib.Path) -> None:
        # 3-frame RGB timelapse: (T=3, Z=1, C=1, H=6, W=8)
        arr = np.zeros((3, 1, 1, 6, 8), dtype=np.uint32)
        arr[0] = 0xFFFF0000  # red
        arr[1] = 0xFF00FF00  # green
        arr[2] = 0xFF0000FF  # blue
        imp = ImagePlus("rgb_t3", ArrayPlanes(arr), COLOR_RGB)
        imp.calibration.frame_interval = 2.5
        imp.calibration.set_time_unit("s")

        out_path = tmp_path / "rgb_t3.ome.tif"
        writers.save_ome_tiff(imp, out_path)

        reopened = api.open_image(out_path)
        assert reopened.image_type == COLOR_RGB
        assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (1, 1, 3)
        assert reopened.calibration.frame_interval == pytest.approx(2.5)
        for t, expected in enumerate((0xFFFF0000, 0xFF00FF00, 0xFF0000FF)):
            plane = np.asarray(reopened.planes.plane(t, 0, 0))
            assert int(plane[0, 0]) == expected

    def test_rgb_tz_hyperstack_eager_and_virtual_roundtrip(self, tmp_path: pathlib.Path) -> None:
        # 3 frames x 2 slices RGB hyperstack
        arr = np.zeros((3, 2, 1, 4, 5), dtype=np.uint32)
        for t in range(3):
            for z in range(2):
                r = (t + 1) * 40
                g = (z + 1) * 70
                b = (t * 2 + z + 1) * 20
                arr[t, z, 0] = (0xFF << 24) | (r << 16) | (g << 8) | b
        imp = ImagePlus("rgb_tz", ArrayPlanes(arr), COLOR_RGB)
        out_path = tmp_path / "rgb_tz.ome.tif"
        writers.save_ome_tiff(imp, out_path)

        for virtual in (False, True):
            reopened = api.open_image(out_path, virtual=virtual)
            assert reopened.image_type == COLOR_RGB
            assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (1, 2, 3)
            for t in range(3):
                for z in range(2):
                    assert np.array_equal(
                        np.asarray(reopened.planes.plane(t, z, 0)),
                        arr[t, z, 0],
                    )

    def test_rgb_ome_dimension_order_xyctz_reorders_cleanly(self) -> None:
        # 6 RGB planes stored on disk in XYCTZ order (outer=Z, mid=T, inner=C=1)
        flat = np.zeros((1, 6, 1, 3, 3), dtype=np.uint32)
        idx = 0
        for z in range(2):
            for t in range(3):
                flat[0, idx, 0] = (0xFF << 24) | ((t + 1) * 50 << 16) | ((z + 1) * 80 << 8)
                idx += 1
        imp = ImagePlus("rgb_xyctz", ArrayPlanes(flat), COLOR_RGB)
        ome_xml = (
            '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
            '<Image ID="Image:0"><Pixels ID="Pixels:0" DimensionOrder="XYCTZ" '
            'Type="uint8" SizeX="3" SizeY="3" SizeC="3" SizeZ="2" SizeT="3" Interleaved="true">'
            '<Channel ID="Channel:0:0" SamplesPerPixel="3"/>'
            "</Pixels></Image></OME>"
        )
        readers.enrich_ome_tiff(imp, None, ome_xml)
        assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 2, 3)
        for t in range(3):
            for z in range(2):
                expected = (0xFF << 24) | ((t + 1) * 50 << 16) | ((z + 1) * 80 << 8)
                assert int(np.asarray(imp.planes.plane(t, z, 0))[0, 0]) == expected

    def test_non_rgb_multichannel_hyperstack_unaffected(self, tmp_path: pathlib.Path) -> None:
        arr = np.arange(2 * 2 * 3 * 4 * 4, dtype=np.uint16).reshape(2, 2, 3, 4, 4)
        imp = ImagePlus("g16_tzc", ArrayPlanes(arr), GRAY16)
        out_path = tmp_path / "g16_tzc.ome.tif"
        writers.save_ome_tiff(imp, out_path)

        reopened = api.open_image(out_path)
        assert reopened.image_type == GRAY16
        assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (3, 2, 2)
        assert np.array_equal(reopened.planes.array, arr)
