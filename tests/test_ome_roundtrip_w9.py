"""Check Layer-B OME-TIFF exports against raw IFDs and independently parsed OME-XML."""
from __future__ import annotations

import io
import json
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.__main__ import format_inspect_text
from pyfiji.ext import readers, reporting
from pyfiji.ij1 import file_info_virtual_stack, image_plus, opener
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ


@pytest.fixture(autouse=True)
def _isolate_reader_hooks(monkeypatch):
    # api.open_image installs Layer-B callbacks in the opener and virtual stack.
    monkeypatch.setattr(opener, "_EXTRA_READERS", [])
    monkeypatch.setattr(opener, "_TIFF_POSTPROCESSORS", [])
    monkeypatch.setattr(file_info_virtual_stack, "_TIFF_POSTPROCESSORS", [])


def _sentinels(tzc, dtype):
    # For T <= 2, Z <= 4, C <= 3 the first pixel uniquely encodes the
    # coordinates. A non-square spatial ramp also catches flips and transposes.
    nt, nz, nc = tzc
    t, z, c, y, x = np.ogrid[:nt, :nz, :nc, :7, :9]
    values = 96 * t + 24 * z + 8 * c + 9 * y + x
    if dtype == np.uint16:
        values = values * 251 + 1001
    elif dtype == np.float32:
        values = values / 8 - 13.25
    return values.astype(dtype)


def _ifd_coordinates(pixels: ET.Element, n_pages: int):
    """Expand single-file TiffData runs in OME's fastest-axis-first order."""
    order = pixels.attrib["DimensionOrder"]
    assert order.startswith("XY") and sorted(order[2:]) == ["C", "T", "Z"]
    axes = order[2:]
    sizes = tuple(int(pixels.attrib[f"Size{axis}"]) for axis in axes)
    assert np.prod(sizes) == n_pages
    mapping = {}
    for run in pixels.findall("{*}TiffData"):
        ifd = int(run.get("IFD", "0"))
        # With no explicit IFD, the default PlaneCount spans the entire file.
        default_count = 1 if "IFD" in run.attrib else n_pages
        count = int(run.get("PlaneCount", str(default_count)))
        assert 0 <= ifd < ifd + count <= n_pages
        first = tuple(int(run.get(f"First{axis}", "0")) for axis in axes)
        start = np.ravel_multi_index(first, sizes, order="F")
        for offset in range(count):
            assert ifd + offset not in mapping
            coords = np.unravel_index(start + offset, sizes, order="F")
            position = dict(zip(axes, coords, strict=True))
            mapping[ifd + offset] = tuple(position[axis] for axis in "TZC")
    assert set(mapping) == set(range(n_pages))
    assert len(set(mapping.values())) == n_pages
    return mapping


def _pixels(tif: tifffile.TiffFile) -> ET.Element:
    root = ET.fromstring(tif.pages[0].description)
    assert root.tag.endswith("}OME")
    (pixels,) = root.findall("{*}Image/{*}Pixels")
    return pixels


@pytest.mark.parametrize(
    "tzc, order, runs",
    [
        ((1, 1, 2), "XYCZT", '<TiffData IFD="0" FirstC="1" PlaneCount="1"/>'
         '<TiffData IFD="1" FirstC="0" PlaneCount="1"/>'),
        ((2, 3, 2), "XYTZC", '<TiffData IFD="4" PlaneCount="8"/>'
         '<TiffData FirstC="1" FirstZ="1" FirstT="1" PlaneCount="3"/>'
         '<TiffData IFD="3" FirstC="1" FirstZ="1" PlaneCount="1"/>'),
        ((2, 3, 2), "XYZCT", "<TiffData/>"),
    ],
    ids=["reversed-channels", "scrambled-runs", "implicit-run"],
)
def test_explicit_tiffdata_maps_physical_ifds_once(tmp_path: Path, tzc, order, runs):
    nt, nz, nc = tzc
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0"><Pixels ID="Pixels:0" Type="uint16" SizeX="9" SizeY="7" '
        f'DimensionOrder="{order}" SizeC="{nc}" SizeZ="{nz}" SizeT="{nt}">'
        '<Channel ID="Channel:0:0" Name="DAPI"/><Channel ID="Channel:0:1" Name="GFP"/>'
        f'{runs}</Pixels></Image></OME>'
    )
    expected = _sentinels(tzc, np.uint16)
    mapping = _ifd_coordinates(ET.fromstring(xml).find("{*}Image/{*}Pixels"), nt * nz * nc)
    physical = np.stack([expected[mapping[i]] for i in range(len(mapping))])
    path = tmp_path / "permuted.ome.tif"
    tifffile.imwrite(path, physical, photometric="minisblack", description=xml, metadata=None)
    with tifffile.TiffFile(path) as tif:
        raw = np.stack([page.asarray() for page in tif.pages])
        np.testing.assert_array_equal(raw, physical)
        assert _ifd_coordinates(_pixels(tif), len(tif.pages)) == mapping

    def check(imp):
        assert imp.planes.shape == expected.shape
        assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        assert len(imp.luts) == imp.n_channels == nc
        for index in np.ndindex(tzc):
            np.testing.assert_array_equal(imp.planes.plane(*index), expected[index])
        split = api.split_channels(imp)
        assert len(split) == nc
        for c, channel in enumerate(split):
            np.testing.assert_array_equal(channel.planes.array, expected[:, :, c : c + 1])
            assert json.loads(channel.get_prop("OME.Channels")) == [{"Name": ("DAPI", "GFP")[c]}]

    check(readers.enrich_ome_tiff(api.from_numpy(raw), None, xml))
    for virtual in (False, True):
        with closing(api.open_image(path, virtual=virtual)) as opened:
            assert opened.planes.is_virtual() is virtual
            check(opened)


@pytest.mark.parametrize("order", ["XYCZT", "XYCTZ", "XYZCT", "XYZTC", "XYTCZ", "XYTZC"])
@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
def test_logical_slices_match_all_stack_readers(tmp_path, order, dtype):
    """Check each C-fastest slice against an independent physical DimensionOrder."""
    path = tmp_path / "logical.ome.tif"
    expected = _sentinels((2, 3, 2), dtype)
    axes = ["TZC".index(axis) for axis in reversed(order[2:])]
    physical = expected.transpose(*axes, 3, 4).reshape(-1, 7, 9)
    pixel_type = "float" if dtype == np.float32 else np.dtype(dtype).name
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0"><Pixels ID="Pixels:0" SizeX="9" SizeY="7" '
        f'SizeT="2" SizeZ="3" SizeC="2" Type="{pixel_type}" DimensionOrder="{order}">'
        '<Channel ID="Channel:0:0" Name="DAPI"/><Channel ID="Channel:0:1" Name="GFP"/>'
        '<TiffData IFD="0" PlaneCount="12"/></Pixels></Image></OME>'
    )
    tifffile.imwrite(path, physical, photometric="minisblack", description=xml, metadata=None)
    readers.install()
    for n, coords in enumerate(np.ndindex(expected.shape[:3]), start=1):
        with closing(opener.open_image(path, n=n)) as imp:
            np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), expected[coords])
            assert imp.get_prop("OME.ChannelNames") == ("DAPI", "GFP")[coords[2]]
    for scene, virtual in ((None, False), (None, True), (0, False), (0, True)):
        with closing(api.open_image(path, virtual=virtual, scene=scene)) as imp:
            assert imp.planes.shape == expected.shape
            for coords in np.ndindex(expected.shape[:3]):
                np.testing.assert_array_equal(imp.planes.plane(*coords), expected[coords])


def test_explicit_ifd_without_count_maps_one_plane():
    xml = (
        '<OME><Image><Pixels DimensionOrder="XYCZT" SizeC="2" SizeZ="2" SizeT="1">'
        '<TiffData IFD="2" FirstZ="0"/><TiffData IFD="3" FirstC="1"/>'
        '<TiffData FirstZ="1" PlaneCount="2"/>'
        '</Pixels></Image></OME>'
    )
    raw = np.array([30, 40, 10, 20], dtype=np.uint16).reshape(4, 1, 1)
    incomplete = xml.replace('<TiffData IFD="3" FirstC="1"/>', "")
    with pytest.raises(ValueError, match="TiffData"):
        readers.enrich_ome_tiff(api.from_numpy(raw), None, incomplete)
    imp = api.from_numpy(raw)
    readers.enrich_ome_tiff(imp, None, xml)
    np.testing.assert_array_equal(imp.planes.array[0, :, :, 0, 0], [[10, 20], [30, 40]])


@pytest.mark.parametrize("run", [
    '<TiffData IFD="1" FirstC="0" PlaneCount="1"/>',
    '<TiffData IFD="1" FirstC="1" PlaneCount="2"/>',
    '<TiffData IFD="0" FirstC="1" PlaneCount="1"/>',
    '<TiffData IFD="1" FirstC="1"><UUID FileName="other.ome.tif"/></TiffData>',
    "",
])
def test_invalid_tiffdata_cannot_silently_mislabel_channels(run):
    xml = (
        '<OME><Image><Pixels DimensionOrder="XYCZT" SizeC="2" SizeZ="1" SizeT="1">'
        f'<TiffData PlaneCount="1"/>{run}</Pixels></Image></OME>'
    )
    imp = api.from_numpy(np.array([10, 20], dtype=np.uint16).reshape(2, 1, 1))
    with pytest.raises(ValueError, match="TiffData"):
        readers.enrich_ome_tiff(imp, None, xml)
    assert imp.n_channels == len(imp.luts) == 1


@pytest.mark.parametrize("virtual", [False, True])
@pytest.mark.parametrize("scene", [None, 0])
def test_rgb48_scalar_channels_keep_parent_metadata(tmp_path, virtual, scene):
    data = np.arange(2 * 4 * 5 * 3, dtype=np.uint16).reshape(2, 4, 5, 3)
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0"><Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="5" SizeY="4" SizeZ="1" SizeC="6" SizeT="1">'
        '<Channel ID="Channel:0:0" SamplesPerPixel="3" Name="A" Fluor="DAPI"/>'
        '<Channel ID="Channel:0:1" SamplesPerPixel="3" Name="B" Fluor="EGFP"/>'
        '<TiffData IFD="0" PlaneCount="2"/>'
        '<Plane TheT="0" TheZ="0" TheC="0" DeltaT="1.5"/>'
        '<Plane TheT="0" TheZ="0" TheC="1" DeltaT="2.5"/>'
        '</Pixels></Image></OME>'
    )
    path = tmp_path / "two-rgb.ome.tif"
    tifffile.imwrite(path, data, photometric="rgb", description=xml, metadata=None)
    with closing(api.open_image(path, virtual=virtual, scene=scene)) as imp:
        assert imp.planes.is_virtual() is virtual
        assert imp.planes.shape == (1, 1, 6, 4, 5)
        assert imp.get_prop("OME.ChannelNames").splitlines() == ["A"] * 3 + ["B"] * 3
        assert len(json.loads(imp.get_prop("OME.Channels"))) == 6
        assert [p["TheC"] for p in json.loads(imp.get_prop("OME.Planes"))] == list(range(6))
        for c in range(6):
            parent, sample = divmod(c, 3)
            plane = imp.planes.plane(0, 0, c)
            assert plane.dtype == np.uint16
            np.testing.assert_array_equal(plane, data[parent, :, :, sample])
            sub = api.slice_hyperstack(imp, c=c)
            assert sub.get_prop("OME.ChannelNames") == ("A", "B")[parent]
            channel, = json.loads(sub.get_prop("OME.Channels"))
            assert channel["Fluor"] == ("DAPI", "EGFP")[parent]
            record, = json.loads(sub.get_prop("OME.Planes"))
            assert (record["TheC"], record["DeltaT"]) == (0, 1.5 + parent)


def _write_thumbnail_tiff(
    tmp_path, thumbnail_shape, spacing="", second_resolution=None, *,
    resolution=(2, 4), resolutionunit=1, suffix="", end_space="", namespace_prefix="",
):
    path = tmp_path / "thumbnail.ome.tif"
    prefix = f"{namespace_prefix}:" if namespace_prefix else ""
    xmlns = f"xmlns:{namespace_prefix}" if namespace_prefix else "xmlns"
    xml = (
        f'<{prefix}OME {xmlns}="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        f'<{prefix}Image ID="Image:0"><{prefix}Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        f'SizeX="20" SizeY="16" SizeZ="2" SizeC="1" SizeT="1" {spacing}>'
        f'<{prefix}Channel ID="Channel:0:0" Name="DAPI"/><{prefix}TiffData IFD="1" PlaneCount="2"/>'
        f'</{prefix}Pixels></{prefix}Image></{prefix}OME{end_space}>{suffix}'
    )
    with tifffile.TiffWriter(path) as writer:
        writer.write(np.zeros(thumbnail_shape, np.uint8), description=xml.encode("utf-8"), metadata=None,
                     resolution=(1, 1), resolutionunit=1)
        for value, res in ((1000, resolution), (2000, second_resolution or resolution)):
            writer.write(np.full((16, 20), value, np.uint16), metadata=None,
                         resolution=res, resolutionunit=resolutionunit)
    return path


@pytest.mark.parametrize("thumbnail_shape", [(8, 8), (16, 20)])
@pytest.mark.parametrize("suffix", ["", "<!-- ok -->  \n"], ids=["plain", "trailing-comment"])
@pytest.mark.parametrize("resolutionunit,resolution,unit", [
    (1, (2, 4), " "), (3, (20000, 40000), "cm"), (2, (100, 200), "inch"),
])
def test_tiff_uses_first_mapped_ifd_for_geometry_type_and_resolution(
    tmp_path, thumbnail_shape, suffix, resolutionunit, resolution, unit,
):
    path = _write_thumbnail_tiff(
        tmp_path, thumbnail_shape, suffix=suffix, resolution=resolution, resolutionunit=resolutionunit,
    )
    spacing = (1 / resolution[0], 1 / resolution[1], unit)
    info = readers.inspect_metadata(path)
    assert info["format"] == "OME-TIFF"
    assert info["series_count"] == 1
    assert info["dtype"] == "uint16"
    assert info["dims"] == {"x": 20, "y": 16, "z": 2, "c": 1, "t": 1}
    assert (info["voxel_size"]["x"], info["voxel_size"]["y"], info["unit"]) == spacing
    for scene, virtual in ((None, False), (None, True), (0, False), (0, True)):
        with closing(api.open_image(path, scene=scene, virtual=virtual)) as imp:
            assert imp.planes.is_virtual() is virtual
            assert imp.planes.shape == (1, 2, 1, 16, 20)
            cal = imp.calibration
            assert (cal.pixel_width, cal.pixel_height, cal.unit) == spacing
            fi = imp.file_info
            assert (fi.pixel_width, fi.pixel_height, fi.unit) == spacing
            assert "TiffData" in fi.description
            assert imp.get_prop("OME.ChannelNames") == "DAPI"
            if virtual:
                assert imp.display_range() == (1000, 1000)
            for z, value in enumerate((1000, 2000)):
                plane = imp.planes.plane(0, z, 0)
                assert plane.dtype == np.uint16
                np.testing.assert_array_equal(plane, np.full((16, 20), value, np.uint16))

    with closing(opener.open_image(path, n=2)) as imp:
        assert imp.planes.shape == (1, 1, 1, 16, 20)
        assert imp.get_prop("OME.ChannelNames") == "DAPI"
        np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), 2000)
        cal = imp.calibration
        assert (cal.pixel_width, cal.pixel_height, cal.unit) == spacing
    (plane,), header = opener.read_tiff_planes(path, slice_index=2)
    np.testing.assert_array_equal(plane, 2000)
    assert (header.pixel_width, header.pixel_height, header.unit) == spacing


@pytest.mark.parametrize("suffix", ["", "<!-- ok -->"])
def test_ome_scenes_use_their_own_mapped_resolution(tmp_path, suffix):
    path = tmp_path / "same-shape.ome.tif"
    # Two scenes with identical geometry may collapse into a single generic
    # TIFF series. Their physical IFD order is the reverse of the XML order.
    xml = '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
    for i, name in enumerate(("Alpha", "Beta")):
        xml += (
            f'<Image ID="Image:{i}" Name="{name}"><Pixels ID="Pixels:{i}" '
            'DimensionOrder="XYCZT" Type="uint16" SizeX="20" SizeY="16" '
            'SizeZ="1" SizeC="1" SizeT="1">'
            f'<Channel ID="Channel:{i}:0"/><TiffData IFD="{1 - i}" PlaneCount="1"/>'
            '</Pixels></Image>'
        )
    with tifffile.TiffWriter(path, ome=False) as writer:
        writer.write(np.full((16, 20), 2000, np.uint16), description=xml + "</OME>" + suffix,
                     metadata=None, resolution=(20000, 40000), resolutionunit=3)
        writer.write(np.full((16, 20), 1000, np.uint16), metadata=None,
                     resolution=(2, 4), resolutionunit=1)
    assert [s["name"] for s in readers.list_scenes(path)] == ["Alpha", "Beta"]
    for scene, value, spacing in ((0, 1000, (0.5, 0.25, " ")), (1, 2000, (1 / 20000, 1 / 40000, "cm"))):
        for virtual in (False, True):
            with closing(api.open_image(path, scene=scene, virtual=virtual)) as imp:
                assert imp.stack_size() == 1
                np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), value)
                cal = imp.calibration
                assert (cal.pixel_width, cal.pixel_height, cal.unit) == spacing


@pytest.mark.parametrize("xml_options", [
    {}, {"end_space": " ", "suffix": "<!--ok -->"},
    {"namespace_prefix": "ome", "suffix": "<!--ok -->"},
    {"namespace_prefix": "Ω", "suffix": "<!--ok -->"},
], ids=["plain", "end-tag-space", "prefixed", "unicode-prefix"])
@pytest.mark.parametrize("scene,virtual,n", [
    (None, False, None), (None, True, None), (None, False, 2), (0, False, None), (0, True, None),
], ids=["eager", "virtual", "plane", "scene", "virtual-scene"])
def test_ome_thumbnail_mapping_and_independent_default_units(tmp_path, xml_options, scene, virtual, n):
    path = _write_thumbnail_tiff(
        tmp_path, (8, 8),
        'PhysicalSizeX="0.125" PhysicalSizeY="0.375" PhysicalSizeZ="2.5" PhysicalSizeZUnit="nm"',
        **xml_options,
    )
    readers.install()
    image = opener.open_image(path, n=n) if n else api.open_image(path, scene=scene, virtual=virtual)
    with closing(image) as imp:
        assert imp.planes.is_virtual() is virtual
        assert imp.planes.shape == (1, 1 if n else 2, 1, 16, 20)
        for z, value in enumerate((2000,) if n else (1000, 2000)):
            np.testing.assert_array_equal(imp.planes.plane(0, z, 0), value)
        cal = imp.calibration
        assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.125, 0.375, 2.5)
        assert (cal.unit, cal.get_y_unit(), cal.get_z_unit()) == ("µm", "µm", "nm")


@pytest.mark.parametrize("description", ["SOME TEXT", "<SOME><Image><Pixels/></Image></SOME>"])
def test_tiff_description_containing_ome_requires_an_ome_root(tmp_path, description):
    path = tmp_path / "ordinary.tif"
    tifffile.imwrite(path, np.zeros((4, 5), np.uint8), description=description, metadata=None)
    assert readers.inspect_metadata(path)["format"] == "TIFF"


@pytest.mark.parametrize("spacing,unit", [
    ('PhysicalSizeX="0.125" PhysicalSizeY="0.375"', "µm"),
    ('PhysicalSizeY="0.375"', "cm"),
    ('', "cm"),
])
def test_ome_inspector_uses_first_resolved_axis_unit(tmp_path, spacing, unit):
    path = _write_thumbnail_tiff(
        tmp_path, (8, 8), f'{spacing} PhysicalSizeZ="2.5" PhysicalSizeZUnit="nm"',
        resolutionunit=3,
    )
    info = api.inspect_metadata(path)
    assert info["unit"] == unit
    assert info["voxel_units"] == {
        "x": "µm" if "PhysicalSizeX" in spacing else "cm",
        "y": "µm" if "PhysicalSizeY" in spacing else "cm",
        "z": "nm",
    }
    assert info["voxel_size"]["z"] == 2.5
    if "PhysicalSizeX" not in spacing:
        with closing(api.open_image(path)) as imp:
            assert imp.calibration.unit == "cm"
            assert imp.calibration.get_y_unit() == ("µm" if spacing else "cm")


@pytest.mark.parametrize("spacing", [
    'PhysicalSizeXUnit="nm"',
    'PhysicalSizeX="0" PhysicalSizeXUnit="nm" PhysicalSizeZUnit="nm"',
])
def test_orphan_ome_unit_preserves_tiff_resolution(tmp_path, spacing):
    path = tmp_path / "orphan-unit.ome.tif"
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0"><Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        f'SizeX="5" SizeY="4" SizeC="1" SizeZ="1" SizeT="2" {spacing}>'
        '<Channel ID="Channel:0:0"/><TiffData IFD="0" PlaneCount="2"/></Pixels></Image></OME>'
    )
    tifffile.imwrite(
        path, np.zeros((2, 4, 5), np.uint16), photometric="minisblack", description=xml,
        metadata=None, resolution=(20000, 40000), resolutionunit=tifffile.RESUNIT.CENTIMETER,
    )
    meta = api.inspect_metadata(path)
    assert meta["unit"] == "cm"
    assert meta["voxel_units"] == {"x": "cm", "y": "cm", "z": None}
    expected = "Voxel size: x=5e-05, y=2.5e-05 (unit: cm)"
    assert expected in format_inspect_text(meta).splitlines()
    assert expected in format_inspect_text({**meta, "unit": "nm"}).splitlines()

    def check_sidecar(source):
        sidecar = reporting.bids_sidecar(source)
        assert sidecar["PixelSize"] == [5e-5, 2.5e-5]
        assert sidecar["PixelSizeUnits"] == "cm"

    check_sidecar(meta)
    readers.install()
    for scene, virtual, n in (
        (None, False, None), (None, True, None), (0, False, None), (0, True, None), (None, False, 2),
    ):
        image = opener.open_image(path, n=n) if n else api.open_image(path, scene=scene, virtual=virtual)
        with closing(image) as imp:
            assert imp.planes.is_virtual() is virtual
            cal = imp.calibration
            assert (cal.pixel_width, cal.pixel_height, cal.unit) == (5e-5, 2.5e-5, "cm")
            check_sidecar(imp)


def test_inspect_uses_legacy_unit_only_for_missing_axis_entries():
    meta = {"voxel_size": {"x": 1, "y": 2}, "voxel_units": {"y": None}, "unit": "cm"}
    assert "Voxel size: x=1 cm, y=2" in format_inspect_text(meta).splitlines()


def test_thumbnail_ome_spacing_overrides_biological_tiff_resolution(tmp_path):
    path = _write_thumbnail_tiff(
        tmp_path, (8, 8), 'PhysicalSizeX="0.125" PhysicalSizeY="0.375" PhysicalSizeZ="2.5"'
    )
    for scene, virtual in ((None, False), (None, True), (0, False), (0, True)):
        with closing(api.open_image(path, scene=scene, virtual=virtual)) as imp:
            cal = imp.calibration
            assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.125, 0.375, 2.5)


def test_partial_xml_spacing_preserves_other_tiff_axes(tmp_path):
    path = _write_thumbnail_tiff(
        tmp_path, (8, 8), 'PhysicalSizeX="0.125" PhysicalSizeXUnit="um" PhysicalSizeZ="2.5"',
        resolution=(20000, 40000), resolutionunit=3, suffix="<!-- ok -->",
    )
    assert api.inspect_metadata(path)["voxel_units"] == {"x": "µm", "y": "cm", "z": "µm"}
    for scene, virtual in ((None, False), (None, True), (0, False), (0, True)):
        with closing(api.open_image(path, virtual=virtual, scene=scene)) as imp:
            cal = imp.calibration
            assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.125, 1 / 40000, 2.5)
            assert (cal.unit, cal.get_y_unit(), cal.get_z_unit()) == ("µm", "cm", "µm")


def _write_two_plane_ome_tiff(tmp_path, axis, reversed_ifds):
    path = tmp_path / "stack.ome.tif"
    channels = '<Channel Name="Red" Color="-16776961"/>'
    if axis == "C":
        channels += '<Channel Name="Green" Color="16711935" Fluor="EGFP"/>'
    if reversed_ifds:
        runs = f'<TiffData IFD="1"/><TiffData IFD="0" First{axis}="1"/>'
        values = (2000, 1000)
    else:
        runs = '<TiffData IFD="0" PlaneCount="2"/>'
        values = (1000, 2000)
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image><Pixels DimensionOrder="XYCZT" Type="uint16" SizeX="20" SizeY="16" '
        f'SizeC="{2 if axis == "C" else 1}" SizeZ="{2 if axis == "Z" else 1}" SizeT="1" '
        'PhysicalSizeX="0.125" PhysicalSizeY="0.375" PhysicalSizeZ="2.5">'
        f'{channels}{runs}<Plane The{axis}="0" DeltaT="1"/>'
        f'<Plane The{axis}="1" DeltaT="2"/></Pixels></Image></OME>'
    )
    with tifffile.TiffWriter(path) as writer:
        for i, value in enumerate(values):
            writer.write(np.full((16, 20), value, np.uint16), metadata=None,
                         description=xml if i == 0 else None, resolution=(2, 4), resolutionunit=1)
    return path


@pytest.mark.parametrize("installed", [False, True])
@pytest.mark.parametrize("axis, reversed_ifds", [
    ("Z", False), ("Z", True), ("C", False), ("C", True), (None, False),
], ids=["normal", "reversed", "channels", "reversed-channels", "thumbnail"])
def test_ome_single_plane_follows_logical_stack_order(tmp_path, monkeypatch, installed, axis, reversed_ifds):
    if installed:
        readers.install()
    if axis is None:
        path = _write_thumbnail_tiff(tmp_path, (8, 8), second_resolution=(8, 16))
        spacing = (0.125, 0.0625, 1.0)
    else:
        path = _write_two_plane_ome_tiff(tmp_path, axis, reversed_ifds)
        spacing = (0.125, 0.375, 2.5)

    shown = []
    monkeypatch.setattr(image_plus, "show_listener", shown.append)
    IJ.open(path, 2)
    (displayed,) = shown
    for imp in (
        displayed,
        opener.open_image(path, n=2),
        opener.open_tiff(path, n=2),
        opener._open_tiff(io.BytesIO(path.read_bytes()), path.name, False, opener.FileInfo(), slice_index=2),
    ):
        with closing(imp):
            assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 1, 1)
            plane = imp.planes.plane(0, 0, 0)
            assert plane.dtype == np.uint16
            physical_value = 1000 if reversed_ifds or axis is None else 2000
            expected = 2000 if installed else physical_value
            np.testing.assert_array_equal(plane, np.full((16, 20), expected, np.uint16))
            cal = imp.calibration
            assert "TiffData" in imp.file_info.description
            if not installed:
                # Bare IJ1 decodes physical IFD 1 with IFD 0's header.
                physical_spacing = (1, 1, 1) if axis is None else (0.5, 0.25, 1)
                assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == physical_spacing
                assert imp.get_prop("OME.ChannelNames") is None
                assert imp.get_prop("OME.Planes") is None
                continue
            assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == spacing
            if axis == "C":
                assert imp.get_prop("OME.ChannelNames") == "Green"
                (channel,) = json.loads(imp.get_prop("OME.Channels"))
                assert channel["Fluor"] == "EGFP"
                np.testing.assert_array_equal(imp.luts[0].palette[-1], [0, 255, 0])
            if axis is not None:
                (record,) = json.loads(imp.get_prop("OME.Planes"))
                assert record["DeltaT"] == 2
                assert record[f"The{axis}"] == 0


def test_ome_single_plane_uses_logical_bounds_and_original_page_count(tmp_path):
    path = _write_thumbnail_tiff(tmp_path, (8, 8))
    readers.install()
    with pytest.raises(ValueError, match="N out of 1-2 range"):
        opener.open_tiff(path, n=3)
    with closing(opener.open_tiff_stream(io.BytesIO(path.read_bytes()), path.name)) as imp:
        assert imp.planes.shape == (1, 2, 1, 16, 20)
        assert imp.file_info.file_type == opener.TYPE_GRAY16_UNSIGNED
        assert (imp.file_info.pixel_width, imp.file_info.pixel_height) == (0.5, 0.25)


def test_ome_stack_selection_follows_reader_installation(tmp_path):
    path = _write_thumbnail_tiff(tmp_path, (8, 8))
    with closing(opener.open_image(path, n=2)) as imp:
        assert imp.planes.plane(0, 0, 0)[0, 0] == 1000
    readers.install()
    readers.install()
    with closing(opener.open_tiff(path)) as imp:
        assert imp.stack_size() == 2
    with closing(opener.open_image(path, n=2)) as imp:
        assert imp.planes.plane(0, 0, 0)[0, 0] == 2000
        assert imp.get_prop("OME.ChannelNames") == "DAPI"
    readers.uninstall()
    with pytest.raises(ValueError, match="pages differ in size"):
        opener.open_tiff(path)
    with closing(opener.open_tiff(path, n=2)) as imp:
        assert imp.planes.plane(0, 0, 0)[0, 0] == 1000
        assert imp.get_prop("OME.ChannelNames") is None


@pytest.mark.parametrize("installed", [False, True])
def test_ome_single_rgb48_sample_is_one_scalar_plane(tmp_path, installed):
    path = tmp_path / "rgb48.ome.tif"
    data = np.arange(16 * 20 * 3, dtype=np.uint16).reshape(16, 20, 3)
    tifffile.imwrite(path, data, photometric="rgb", ome=True, metadata={"axes": "YXS"})
    if not installed:
        with pytest.raises(ValueError, match="N out of 1-1 range"):
            opener.open_tiff(path, n=2)
        return
    readers.install()
    with closing(opener.open_tiff(path, n=2)) as imp:
        assert imp.planes.shape == (1, 1, 1, 16, 20)
        np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), data[..., 1])


@pytest.mark.parametrize("n", [None, 1])
def test_truncated_ome_tiff_rejects_missing_plane(tmp_path, n):
    path = tmp_path / "truncated.ome.tif"
    xml = (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image><Pixels DimensionOrder="XYCZT" SizeC="1" SizeZ="2" SizeT="1">'
        '<TiffData IFD="0" PlaneCount="2"/></Pixels></Image></OME>'
    )
    tifffile.imwrite(path, np.zeros((16, 20), np.uint16), description=xml, metadata=None)
    readers.install()
    with pytest.raises(ValueError, match="OME TiffData requires more planes than available TIFF pages"):
        opener.open_tiff(path, n=n)


def test_plain_tiff_rejects_mismatched_pages(tmp_path):
    path = tmp_path / "mismatched.tif"
    with tifffile.TiffWriter(path) as writer:
        writer.write(np.zeros((8, 8), np.uint16), metadata=None)
        writer.write(np.zeros((16, 20), np.uint16), metadata=None)
    readers.install()
    with pytest.raises(ValueError, match="pages differ in size"):
        opener.open_tiff(path)


@pytest.mark.parametrize("scene, virtual", [(None, False), (0, False), (0, True)])
@pytest.mark.parametrize("dy, y_unit", [(0.5, "µm"), (500, "nm")])
def test_tiff_scene_preserves_mixed_units(tmp_path, scene, virtual, dy, y_unit):
    path = tmp_path / "mixed.ome.tif"
    metadata = {
        "axes": "ZYX", "PhysicalSizeX": 0.5, "PhysicalSizeXUnit": "µm",
        "PhysicalSizeY": dy, "PhysicalSizeYUnit": y_unit,
        "PhysicalSizeZ": 1000, "PhysicalSizeZUnit": "nm",
    }
    tifffile.imwrite(path, np.ones((2, 2, 2), np.uint16), photometric="minisblack",
                     ome=True, metadata=metadata)
    with closing(api.open_image(path, scene=scene, virtual=virtual)) as imp:
        cal = imp.calibration
        assert (cal.unit, cal.get_y_unit(), cal.get_z_unit()) == ("µm", y_unit, "nm")
        _, rows = api.analyze_objects_3d(imp, is_labels=True)
        assert rows[0]["unit"] == "µm"
        assert rows[0]["volume"] == pytest.approx(2.0)


@pytest.mark.parametrize("virtual", [False, True])
def test_ome_pyramid_preserves_per_axis_units(tmp_path, virtual):
    path = tmp_path / "pyramid.ome.tif"
    data = np.ones((2, 8, 10), np.uint16)
    metadata = {
        "axes": "ZYX", "PhysicalSizeX": 0.5, "PhysicalSizeXUnit": "µm",
        "PhysicalSizeY": 500, "PhysicalSizeYUnit": "nm",
        "PhysicalSizeZ": 1000, "PhysicalSizeZUnit": "nm",
    }
    with tifffile.TiffWriter(path, ome=True) as writer:
        writer.write(data, photometric="minisblack", metadata=metadata, subifds=1)
        writer.write(data[:, ::2, ::2], photometric="minisblack", subfiletype=1)
    with closing(api.open_image(path, scene=0, level=1, virtual=virtual)) as imp:
        cal = imp.calibration
        assert (cal.unit, cal.get_y_unit(), cal.get_z_unit()) == ("µm", "nm", "nm")
        assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (1, 1000, 1000)


def _check_file(path: Path, expected: np.ndarray, names, compression):
    with tifffile.TiffFile(path) as tif:
        # Read the IFD description and individual samples without asking
        # tifffile's series machinery or PyFiji to reconstruct the stack.
        pixels = _pixels(tif)
        attrs = pixels.attrib
        assert tuple(int(attrs[f"Size{a}"]) for a in "TZCYX") == expected.shape
        assert attrs["Type"] == ("float" if expected.dtype == np.float32 else expected.dtype.name)
        channels = pixels.findall("{*}Channel")
        assert [ch.get("Name") for ch in channels] == names
        assert all(int(ch.get("SamplesPerPixel", "1")) == 1 for ch in channels)
        for axis, value, unit in (("X", 0.125, "µm"), ("Y", 375, "nm"), ("Z", 0.002, "mm")):
            assert float(attrs[f"PhysicalSize{axis}"]) == pytest.approx(value)
            assert attrs[f"PhysicalSize{axis}Unit"] == unit
        assert float(attrs["TimeIncrement"]) == pytest.approx(12.5)
        assert attrs["TimeIncrementUnit"] == "ms"

        mapping = _ifd_coordinates(pixels, len(tif.pages))
        for ifd, tzc in mapping.items():
            page = tif.pages[ifd]
            assert page.samplesperpixel == 1
            assert int(page.compression) in ((8, 32946) if compression else (1,))
            samples = page.asarray()
            assert samples.dtype == expected.dtype
            np.testing.assert_array_equal(
                samples, expected[tzc], err_msg=f"{path.name} IFD {ifd} at {tzc}"
            )


@pytest.mark.parametrize("compression", [None, "deflate"])
@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
@pytest.mark.parametrize(
    "tzc",
    [(1, 1, 1), (1, 4, 1), (1, 1, 3), (2, 1, 1), (2, 4, 3)],
    ids=["2D", "Z", "C", "T", "CZT"],
)
def test_ome_tiff_roundtrip(tmp_path: Path, tzc, dtype, compression):
    expected = _sentinels(tzc, dtype)
    nt, nz, nc = tzc
    # Only Z stacks can be expressed with a bare third dimension.
    source = expected
    if nt == nc == 1:
        source = expected[0, :, 0] if nz > 1 else expected[0, 0, 0]
    cal = Calibration()
    cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.125, 375, 0.002
    cal.set_unit("um")
    cal.set_y_unit("nm")
    cal.set_z_unit("mm")
    cal.frame_interval = 12.5
    cal.set_time_unit("milliseconds")
    imp = api.from_numpy(source.copy(), calibration=cal)
    names = ["DAPI", "GFP & YFP", "α-tubulin"][:nc]
    original = tmp_path / "original.ome.tif"
    api.save_ome_tiff(imp, original, compression=compression, channel_names=names)
    _check_file(original, expected, names, compression)

    for virtual in (False, True):
        resaved = tmp_path / ("virtual.ome.tif" if virtual else "eager.ome.tif")
        with closing(api.open_image(original, virtual=virtual)) as reopened:
            assert reopened.planes.is_virtual() is virtual
            assert (reopened.n_frames, reopened.n_slices, reopened.n_channels) == tzc
            assert reopened.get_prop("OME.ChannelNames") == "\n".join(names)
            restored = reopened.calibration
            spacing = restored.pixel_width, restored.pixel_height, restored.pixel_depth
            units = restored.unit, restored.get_y_unit(), restored.get_z_unit()
            assert spacing == pytest.approx((0.125, 375, 0.002))
            assert units == ("µm", "nm", "mm")
            assert restored.frame_interval == pytest.approx(12.5)
            assert restored.time_unit == "ms"
            for index in np.ndindex(tzc):
                plane = reopened.planes.plane(*index)
                assert plane.dtype == expected.dtype
                np.testing.assert_array_equal(plane, expected[index])
            # Inherit the channel names and calibration from the reader.
            api.save_ome_tiff(reopened, resaved, compression=compression)
        _check_file(resaved, expected, names, compression)


@pytest.mark.parametrize(
    "explicit, prop, expected",
    [
        (["Red", "Green"], "A\nB", ["Red", "Green"]),
        (None, "A\nB", ["A", "B"]),
        (None, None, ["DAPI", "GFP"]),
    ],
    ids=["explicit", "property", "repeating-labels"],
)
def test_channel_name_precedence(tmp_path: Path, explicit, prop, expected):
    # Readers usually set both the property and labels to identical names.
    # Give them distinct values here so one cannot mask loss of the other.
    imp = api.from_numpy(_sentinels((2, 3, 2), np.uint8))
    imp.slice_labels = ["DAPI", "GFP"] * 6
    imp.set_prop("OME.ChannelNames", prop)
    path = tmp_path / "channels.ome.tif"
    api.save_ome_tiff(imp, path, channel_names=explicit)
    with tifffile.TiffFile(path) as tif:
        assert [ch.get("Name") for ch in _pixels(tif).findall("{*}Channel")] == expected


def test_ome_tiff_rgb48_and_unused_ifds(tmp_path: Path):
    """RGB48 OME-TIFFs (SamplesPerPixel=3) and unused physical IFDs open accurately."""
    # 1. RGB48 OME-TIFF: 1 physical IFD carrying 3 uint16 samples
    rgb48 = np.zeros((4, 5, 3), dtype=np.uint16)
    rgb48[..., 0] = 100
    rgb48[..., 1] = 200
    rgb48[..., 2] = 300
    rgb48_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="rgb48">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="5" SizeY="4" SizeZ="1" SizeC="3" SizeT="1">'
        '<Channel ID="Channel:0:0" SamplesPerPixel="3"/>'
        '<TiffData IFD="0" FirstC="0" FirstZ="0" FirstT="0" PlaneCount="1"/>'
        '</Pixels></Image></OME>'
    )
    rgb48_path = tmp_path / "rgb48.ome.tif"
    tifffile.imwrite(
        rgb48_path, rgb48, photometric="rgb", description=rgb48_xml, metadata=None
    )
    for virtual in (False, True):
        with closing(api.open_image(rgb48_path, virtual=virtual)) as imp_rgb:
            assert imp_rgb.n_channels == 3
            for c in range(3):
                np.testing.assert_array_equal(imp_rgb.planes.plane(0, 0, c), rgb48[..., c])

    # 2. Unused IFD skipped by explicit TiffData (IFD 2 -> C0, IFD 0 -> C1; IFD 1 unused)
    p0 = np.full((3, 4), 20, dtype=np.uint16)
    p1 = np.full((3, 4), 999, dtype=np.uint16)
    p2 = np.full((3, 4), 10, dtype=np.uint16)
    skip_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="skip">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="4" SizeY="3" SizeZ="1" SizeC="2" SizeT="1">'
        '<Channel ID="Channel:0:0" Name="DAPI"/>'
        '<Channel ID="Channel:0:1" Name="GFP"/>'
        '<TiffData IFD="2" FirstC="0" FirstZ="0" FirstT="0" PlaneCount="1"/>'
        '<TiffData IFD="0" FirstC="1" FirstZ="0" FirstT="0" PlaneCount="1"/>'
        '</Pixels></Image></OME>'
    )
    skip_path = tmp_path / "skip_unused.ome.tif"
    with tifffile.TiffWriter(skip_path) as tw:
        tw.write(p0, description=skip_xml, metadata=None)
        tw.write(p1, metadata=None)
        tw.write(p2, metadata=None)
    for virtual in (False, True):
        with closing(api.open_image(skip_path, virtual=virtual)) as imp_s:
            assert (imp_s.n_frames, imp_s.n_slices, imp_s.n_channels) == (1, 1, 2)
            assert int(imp_s.planes.plane(0, 0, 0)[0, 0]) == 10
            assert int(imp_s.planes.plane(0, 0, 1)[0, 0]) == 20


def test_ome_local_uuid_packed_rgb8_and_reversed_rgb48_tiffframe(tmp_path: Path):
    """Local OME UUIDs, packed RGB8 without SamplesPerPixel, and reversed RGB48 TiffFrame open cleanly."""
    # 1. Local self-referential UUID opens; external FileName still rejected.
    local_path = tmp_path / "local_uuid.ome.tif"
    local_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06" '
        'UUID="urn:uuid:11111111-2222-3333-4444-555555555555">'
        '<Image ID="Image:0" Name="local">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="8" SizeY="8" SizeZ="2" SizeC="1" SizeT="1">'
        '<Channel ID="Channel:0:0" SamplesPerPixel="1"/>'
        '<TiffData IFD="0" PlaneCount="2">'
        '<UUID FileName="local_uuid.ome.tif">urn:uuid:11111111-2222-3333-4444-555555555555</UUID>'
        "</TiffData></Pixels></Image></OME>"
    )
    tifffile.imwrite(local_path, np.arange(2 * 8 * 8, dtype=np.uint16).reshape(2, 8, 8), description=local_xml)
    for virtual in (False, True):
        for scene in (None, 0):
            with closing(api.open_image(local_path, virtual=virtual, scene=scene)) as imp_u:
                assert imp_u.stack_size() == 2

    ext_path = tmp_path / "ext_uuid.ome.tif"
    ext_xml = local_xml.replace('FileName="local_uuid.ome.tif"', 'FileName="other.ome.tif"')
    tifffile.imwrite(ext_path, np.arange(2 * 8 * 8, dtype=np.uint16).reshape(2, 8, 8), description=ext_xml)
    for virtual in (False, True):
        for scene in (None, 0):
            with pytest.raises(ValueError, match="external"):
                api.open_image(ext_path, virtual=virtual, scene=scene)

    # 2. Packed RGB8 without explicit SamplesPerPixel (including reversed IFDs) opens accurately.
    rgb8_path = tmp_path / "rgb8_no_spp.ome.tif"
    rgb8_arr = np.zeros((2, 8, 8, 3), dtype=np.uint8)
    rgb8_arr[0, :, :, 0] = 100
    rgb8_arr[1, :, :, 0] = 200
    rgb8_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="rgb8">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint8" '
        'SizeX="8" SizeY="8" SizeZ="2" SizeC="3" SizeT="1">'
        '<Channel ID="Channel:0:0"/>'
        '<TiffData IFD="1" FirstC="0" FirstZ="0" FirstT="0" PlaneCount="1"/>'
        '<TiffData IFD="0" FirstC="0" FirstZ="1" FirstT="0" PlaneCount="1"/>'
        "</Pixels></Image></OME>"
    )
    tifffile.imwrite(rgb8_path, rgb8_arr, photometric="rgb", description=rgb8_xml)
    for virtual in (False, True):
        for scene in (None, 0):
            with closing(api.open_image(rgb8_path, virtual=virtual, scene=scene)) as imp_r:
                assert (imp_r.n_slices, imp_r.stack_size()) == (2, 2)
                r0 = int((int(imp_r.planes.plane(0, 0, 0)[0, 0]) >> 16) & 0xFF)
                r1 = int((int(imp_r.planes.plane(0, 1, 0)[0, 0]) >> 16) & 0xFF)
                assert [r0, r1] == [200, 100]

    # 3. Reversed RGB48 OME with TiffFrame as target_pages[0] opens virtually with scene=0.
    a48 = np.zeros((2, 8, 8, 3), dtype=np.uint16)
    a48[0, :, :, 0] = 100
    a48[1, :, :, 0] = 200
    buf = io.BytesIO()
    tifffile.imwrite(buf, a48, ome=True, photometric="rgb")
    buf.seek(0)
    with tifffile.TiffFile(buf) as tf_tmp:
        desc = tf_tmp.ome_metadata
    assert desc is not None
    desc_rev = desc.replace(
        '<TiffData IFD="0" PlaneCount="2"/>',
        '<TiffData IFD="1" FirstC="0" FirstZ="0" FirstT="0" PlaneCount="1"/>'
        '<TiffData IFD="0" FirstC="1" FirstZ="0" FirstT="0" PlaneCount="1"/>',
    )
    rev_path = tmp_path / "rgb48_tiffframe_rev.ome.tif"
    tifffile.imwrite(rev_path, a48, photometric="rgb", description=desc_rev, metadata=None)
    for virtual in (False, True):
        for scene in (None, 0):
            with closing(api.open_image(rev_path, virtual=virtual, scene=scene)) as imp48:
                assert imp48.n_channels == 6
                assert int(api.to_numpy(imp48, slice_index=1)[0, 0]) == 200
                assert int(api.to_numpy(imp48, slice_index=4)[0, 0]) == 100

    # 4. Preceding <MetadataOnly/> OME Image must not shift scene indices.
    meta_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="empty">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="4" SizeY="4" SizeZ="1" SizeC="1" SizeT="1">'
        '<Channel ID="Channel:0:0"/><MetadataOnly/></Pixels></Image>'
        '<Image ID="Image:1" Name="sceneA">'
        '<Pixels ID="Pixels:1" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="4" SizeY="4" SizeZ="1" SizeC="1" SizeT="1">'
        '<Channel ID="Channel:1:0"/><TiffData IFD="0" PlaneCount="1"/></Pixels></Image>'
        '<Image ID="Image:2" Name="sceneB">'
        '<Pixels ID="Pixels:2" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="4" SizeY="4" SizeZ="1" SizeC="1" SizeT="1">'
        '<Channel ID="Channel:2:0"/><TiffData IFD="1" PlaneCount="1"/></Pixels></Image>'
        "</OME>"
    )
    meta_path = tmp_path / "metadata_only_prefix.ome.tif"
    with tifffile.TiffWriter(meta_path) as tw:
        tw.write(np.full((4, 4), 100, dtype=np.uint16), description=meta_xml, metadata=None)
        tw.write(np.full((4, 4), 200, dtype=np.uint16), metadata=None)
    for virtual in (False, True):
        with closing(api.open_image(meta_path, virtual=virtual, scene=0)) as s0:
            assert int(s0.planes.plane(0, 0, 0)[0, 0]) == 100
        with closing(api.open_image(meta_path, virtual=virtual, scene=1)) as s1:
            assert int(s1.planes.plane(0, 0, 0)[0, 0]) == 200
