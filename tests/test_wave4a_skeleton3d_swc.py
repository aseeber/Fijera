"""Wave 4A tests: 3D Lee (1994) skeletonization, 3D analyze_skeleton/trace_filament, and SWC I/O."""
from __future__ import annotations

import math

import numpy as np
import pytest

from fijera import api
from pyfiji.ext.filaments import (
    SWCNode,
    SWCReconstruction,
    _build_lee_euler_lut,
    analyze_skeleton,
    read_swc,
    skeleton_to_results_table,
    skeletonize_3d,
    trace_filament,
    write_swc,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY8, GRAY32, ImagePlus


def _euler_26(vol: np.ndarray) -> int:
    """Compute exact 26-connected 3D Euler characteristic via 2x2x2 octant complex."""
    corners = [(dx, dy, dz) for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
    faces_2 = [
        (i, j)
        for i in range(8)
        for j in range(i + 1, 8)
        if sum(a != b for a, b in zip(corners[i], corners[j], strict=False)) == 1
    ]
    quads_4 = [
        [i for i in range(8) if corners[i][ax] == val]
        for ax in range(3)
        for val in (0, 1)
    ]
    p = np.pad(vol.astype(bool), 1, mode="constant", constant_values=False)
    nz, ny, nx = p.shape
    total = 0
    for z in range(nz - 1):
        for y in range(ny - 1):
            for x in range(nx - 1):
                occ = {i for i, (dx, dy, dz) in enumerate(corners) if p[z + dz, y + dy, x + dx]}
                if not occ:
                    continue
                f1 = sum(1 for q in quads_4 if any(i in occ for i in q))
                f2 = sum(1 for i, j in faces_2 if (i in occ or j in occ))
                total += 8 - 4 * f1 + 2 * f2 - len(occ)
    assert total % 8 == 0
    return total // 8


def test_skeletonize_3d_empty_and_invalid():
    empty = np.zeros((6, 8, 8), dtype=bool)
    out = skeletonize_3d(empty)
    assert out.dtype == bool and not np.any(out) and out.shape == empty.shape

    with pytest.raises(ValueError, match="3-D"):
        skeletonize_3d(np.ones((8, 8), dtype=bool))
    with pytest.raises(ValueError, match="empty"):
        skeletonize_3d(np.zeros((0, 4, 4), dtype=bool))


def test_skeletonize_3d_rod_t_junction_torus_and_cavity():
    assert len(_build_lee_euler_lut()) == 128

    # 1. Thick 3D rod -> 1-voxel-thin 3D centerline with 1 tree, 2 endpoints, 0 junctions
    rod = np.zeros((11, 11, 19), dtype=bool)
    rod[3:8, 3:8, 2:17] = True
    sk_rod = skeletonize_3d(rod)
    assert sk_rod.dtype == bool
    assert np.any(sk_rod) and int(sk_rod.sum()) < int(rod.sum()) // 5
    assert _euler_26(sk_rod) == 1
    g_rod = analyze_skeleton(sk_rod)
    assert g_rod.n_trees == 1
    assert g_rod.n_endpoints == 2
    assert g_rod.n_junctions == 0
    assert g_rod.n_branches == 1

    # 2. Thick 3D T-junction -> 1 tree, 3 endpoints, 1 junction, 3 branches
    t_vol = np.zeros((13, 17, 17), dtype=bool)
    t_vol[5:8, 7:10, 2:15] = True  # bar along X
    t_vol[5:8, 7:15, 7:10] = True  # stem along +Y
    sk_t = skeletonize_3d(t_vol)
    assert _euler_26(sk_t) == 1
    g_t = analyze_skeleton(sk_t)
    assert g_t.n_trees == 1
    assert g_t.n_endpoints == 3
    assert g_t.n_junctions == 1
    assert g_t.n_branches == 3

    # 3. 3D torus (thick square ring) -> preserves tunnel (chi == 0, 1 closed loop, 0 endpoints)
    ring = np.zeros((11, 15, 15), dtype=bool)
    ring[4:7, 2:13, 2:13] = True
    ring[:, 5:10, 5:10] = False
    assert _euler_26(ring) == 0
    sk_ring = skeletonize_3d(ring)
    assert _euler_26(sk_ring) == 0
    g_ring = analyze_skeleton(sk_ring)
    assert g_ring.n_trees == 1
    assert g_ring.n_endpoints == 0
    assert g_ring.n_branches == 1
    assert g_ring.branches[0].is_loop is True

    # 4. Hollow 3D cube (1 internal cavity -> chi == 2) never gets punctured
    shell = np.zeros((9, 9, 9), dtype=bool)
    shell[1:8, 1:8, 1:8] = True
    shell[3:6, 3:6, 3:6] = False
    assert _euler_26(shell) == 2
    sk_shell = skeletonize_3d(shell)
    assert _euler_26(sk_shell) == 2

    # 5. Solid ball collapses to a 1- or 2-voxel central core (Lee 1994 preserves endpoints, chi == 1)
    zz, yy, xx = np.ogrid[:11, :11, :11]
    ball = (zz - 5) ** 2 + (yy - 5) ** 2 + (xx - 5) ** 2 <= 9
    sk_ball = skeletonize_3d(ball)
    assert 1 <= int(sk_ball.sum()) <= 2
    assert _euler_26(sk_ball) == 1


def test_skeletonize_3d_and_analyze_3d_with_calibrated_image_plus():
    vol = np.zeros((9, 9, 13), dtype=np.uint8)
    vol[4, 4, 2:11] = 255  # 8 steps along X
    imp = ImagePlus("rod3d", vol[:, None, None, :, :].transpose(1, 0, 2, 3, 4), image_type=GRAY8)
    imp.calibration = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0, unit="um")

    sk = api.skeletonize_3d(imp)
    assert sk.shape == (9, 9, 13) and int(sk.sum()) == 9

    # Explicit anisotropic diagonal segment on calibrated ImagePlus
    diag = np.zeros((10, 10, 10), dtype=np.uint8)
    for k in range(5):
        diag[2 + k, 2 + k, 2 + k] = 255
    imp_diag = ImagePlus(
        "diag3d",
        diag[None, :, None, :, :],
        image_type=GRAY8,
    )
    imp_diag.calibration = Calibration(pixel_width=0.5, pixel_height=1.0, pixel_depth=2.0, unit="um")
    g = api.analyze_skeleton(imp_diag)
    expected_len = 4.0 * math.sqrt(2.0**2 + 1.0**2 + 0.5**2)
    assert g.n_branches == 1
    assert math.isclose(g.total_length, expected_len, rel_tol=1e-6)
    assert math.isclose(g.branches[0].tortuosity, 1.0, rel_tol=1e-6)

    rt = skeleton_to_results_table(g)
    assert rt.size() == 1
    assert rt.get_value("start_z", 0) == 2.0
    assert rt.get_value("end_z", 0) == 6.0


def test_trace_filament_3d_follows_bright_curved_tube():
    # Bright 3D U-shaped tube in Z-Y-X: direct chord between start and end crosses dark gap
    vol = np.zeros((15, 19, 19), dtype=np.float32)
    # Build bright centerline along a 3D arc: (7, 3, 3) -> (7, 3, 15) -> (7, 15, 15) -> (7, 15, 3)
    # lifted in Z along the middle leg so Z changes non-trivially
    pts: list[tuple[int, int, int]] = []
    for x in range(3, 16):
        pts.append((3, 3, x))
    for k in range(1, 13):
        z = 3 + (k * 8) // 12
        pts.append((z, 3 + k, 15))
    for x in range(14, 2, -1):
        pts.append((11, 15, x))
    zz, yy, xx = np.indices(vol.shape, dtype=np.float32)
    for pz, py, px in pts:
        d2 = (zz - pz) ** 2 + (yy - py) ** 2 + (xx - px) ** 2
        vol = np.maximum(vol, np.exp(-d2 / 2.0).astype(np.float32))

    path, cost = api.trace_filament(vol, (3, 3, 3), (11, 15, 3), ridge_sigma=1.0, cost_power=3.0)
    assert path.ndim == 2 and path.shape[1] == 3
    assert tuple(path[0]) == (3, 3, 3)
    assert tuple(path[-1]) == (11, 15, 3)
    assert cost > 0.0
    # Path must follow the bright tube out toward x >= 13 instead of cutting directly at x == 3
    assert int(path[:, 2].max()) >= 13

    # Trivial start == end
    same_path, same_cost = trace_filament(vol, (3, 3, 3), (3, 3, 3))
    assert same_path.shape == (1, 3) and same_cost == 0.0

    # ImagePlus 3D support & bounds validation
    imp3 = ImagePlus("tube3d", vol[None, :, None, :, :], image_type=GRAY32)
    p_imp, _ = trace_filament(imp3, (3, 3, 3), (11, 15, 3), ridge_sigma=1.0)
    assert p_imp.shape[1] == 3
    with pytest.raises(ValueError, match="3-tuple"):
        trace_filament(vol, (3, 3), (11, 15))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="out of bounds"):
        trace_filament(vol, (99, 3, 3), (11, 15, 3))


def test_swc_roundtrip_from_nodes_and_skeleton_graph(tmp_path):
    # 1. Explicit SWCReconstruction round-trip
    nodes = [
        SWCNode(1, 1, 0.0, 0.0, 0.0, 2.5, -1),
        SWCNode(2, 3, 3.0, 4.0, 0.0, 1.0, 1),
        SWCNode(3, 3, 3.0, 4.0, 12.0, 0.8, 2),
        SWCNode(4, 2, 0.0, -5.0, 0.0, 0.6, 1),
    ]
    rec = SWCReconstruction(nodes=nodes, header=["ORIGINAL_SOURCE Fijera", "SCALE 1.0 1.0 1.0"])
    swc_file = tmp_path / "neuron.swc"
    written = api.write_swc(rec, swc_file)
    assert written == swc_file
    assert b"\r\n" not in swc_file.read_bytes()

    loaded = api.read_swc(swc_file)
    assert loaded.n_nodes == 4
    assert len(loaded.roots) == 1 and loaded.roots[0].sample_id == 1
    assert loaded.header == ["ORIGINAL_SOURCE Fijera", "SCALE 1.0 1.0 1.0"]
    # Edge lengths: 5.0 + 12.0 + 5.0 = 22.0
    assert math.isclose(loaded.total_length(), 22.0, rel_tol=1e-6)
    assert loaded.bounding_box() == ((0.0, -5.0, 0.0), (3.0, 4.0, 12.0))

    # 2. SkeletonGraph (3D T-junction) -> write_swc -> read_swc -> to_skeleton_mask
    t_sk = np.zeros((11, 15, 15), dtype=bool)
    t_sk[5, 7, 2:13] = True
    t_sk[5, 7:13, 7] = True
    g3 = analyze_skeleton(t_sk, voxel_size=(2.0, 1.0, 1.0))
    t_swc = tmp_path / "tjunc.swc"
    write_swc(g3, t_swc, structure_type=3, default_radius=0.75, voxel_size=(2.0, 1.0, 1.0))
    loaded_t = read_swc(t_swc)
    assert loaded_t.n_nodes == int(t_sk.sum())
    assert len(loaded_t.roots) == 1
    reconstructed = loaded_t.to_skeleton_mask(t_sk.shape, voxel_size=(2.0, 1.0, 1.0))
    assert np.array_equal(reconstructed, t_sk)

    # 3. SkeletonGraph containing a closed loop still exports a valid acyclic SWC tree
    loop_sk = np.zeros((7, 9, 9), dtype=bool)
    loop_sk[3, 2, 2:7] = True
    loop_sk[3, 6, 2:7] = True
    loop_sk[3, 2:7, 2] = True
    loop_sk[3, 2:7, 6] = True
    g_loop = analyze_skeleton(loop_sk)
    loop_swc = tmp_path / "loop.swc"
    write_swc(g_loop, loop_swc)
    loaded_loop = read_swc(loop_swc)
    assert loaded_loop.n_nodes == int(loop_sk.sum())


@pytest.mark.parametrize(
    "bad_text,match",
    [
        ("1 1 0 0 0 1\n", "7 columns"),
        ("1 1 nan 0 0 1 -1\n", "Non-finite"),
        ("1 1 0 0 0 -0.5 -1\n", "Negative SWC radius"),
        ("1 1 0 0 0 1 -1\n1 3 1 0 0 1 1\n", "Duplicate SWC sample_id"),
        ("1 1 0 0 0 1 99\n", "missing parent"),
        ("1 1 0 0 0 1 1\n", "Self-parenting"),
        ("1 1 0 0 0 1 2\n2 3 1 0 0 1 1\n", "Cycle detected"),
    ],
)
def test_read_swc_strict_validation_errors(tmp_path, bad_text, match):
    p = tmp_path / "bad.swc"
    p.write_text(bad_text, encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        read_swc(p, strict=True)
