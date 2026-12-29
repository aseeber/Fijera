# 3D Bioimaging, Skeletons & Astigmatic SMLM

Fijera provides pure-NumPy 3D volumetric pipelines — Lee (1994) 3D skeletonization, 3D
skeleton topology and `.swc` neuromorphology export, retrospective BaSiC illumination
correction, 3D astigmatic SMLM, and sharded OME-NGFF v0.5 Zarr storage.

See also the [Cookbook](../cookbook.md) and [API Reference](../api-reference.md).

## 3D Skeletonization, Topology & `.swc` Export

`api.skeletonize_3d` thins a 3D binary mask to a 26-connected centerline using Lee (1994),
`api.analyze_skeleton` extracts physical branch lengths with anisotropic `voxel_size`, and
`api.write_swc` / `api.read_swc` exchange standard 7-column neuromorphology trees.

```python
import tempfile
from pathlib import Path
import numpy as np
from fijera import api

# Thick 3D T-junction volume (Z, Y, X)
vol = np.zeros((13, 17, 17), dtype=bool)
vol[5:8, 7:10, 2:15] = True
vol[5:8, 7:15, 7:10] = True

skel = api.skeletonize_3d(vol)
graph = api.analyze_skeleton(skel, voxel_size=(1.0, 0.5, 0.5))
assert graph.n_trees == 1
assert graph.n_endpoints == 3
assert graph.n_junctions == 1

with tempfile.TemporaryDirectory() as tmp:
    swc_path = Path(tmp) / "neurite.swc"
    api.write_swc(graph, swc_path, voxel_size=(1.0, 0.5, 0.5))
    loaded = api.read_swc(swc_path)
    assert loaded.n_nodes > 0
    assert len(loaded.roots) == 1
```

## Retrospective BaSiC Shading Correction

`api.correct_shading_basic` recovers multiplicative vignetting and optional darkfield
directly from multi-tile or time-lapse stacks without blank reference frames.

```python
import numpy as np
from fijera import api

rng = np.random.default_rng(0)
yy, xx = np.meshgrid(np.linspace(-1, 1, 32), np.linspace(-1, 1, 32), indexing="ij")
flat_true = 1.0 - 0.25 * (xx * xx + yy * yy)
flat_true /= flat_true.mean()

tiles = np.stack([
    (100.0 + rng.normal(0.0, 2.0, (32, 32))) * flat_true
    for _ in range(12)
], axis=0)

res = api.correct_shading_basic(tiles, working_size=32, max_reweight_iter=6)
assert abs(float(res.flatfield.mean()) - 1.0) < 1e-4
assert float(np.corrcoef(res.flatfield.ravel(), flat_true.ravel())[0, 1]) > 0.98
```

## 3D Astigmatic SMLM & Sharded OME-NGFF v0.5 Zarr

Calibrate elliptical defocus curves from a bead z-stack with `api.calibrate_astigmatism`,
localize 3D emitters with `api.localize_emitters_3d`, and persist 3D volumes into sharded
OME-NGFF v0.5 stores (`zarr_format=3`, `shards=...`).

```python
import math
import tempfile
from pathlib import Path
import numpy as np
from fijera import api

def render_spot(img, x0, y0, sx, sy, photons=6000.0):
    yy, xx = np.mgrid[: img.shape[0], : img.shape[1]].astype(np.float64)
    img += (photons / (2.0 * math.pi * sx * sy)) * np.exp(
        -0.5 * (((xx - x0) / sx) ** 2 + ((yy - y0) / sy) ** 2)
    )

z_pos = np.linspace(-300.0, 300.0, 13)
beads = np.full((len(z_pos), 32, 32), 10.0, dtype=np.float64)
for i, zv in enumerate(z_pos):
    sx = 1.15 * math.sqrt(1.0 + ((zv + 150.0) / 300.0) ** 2)
    sy = 1.15 * math.sqrt(1.0 + ((zv - 150.0) / 300.0) ** 2)
    render_spot(beads[i], 16.0, 16.0, sx, sy)

cal = api.calibrate_astigmatism(beads, z_pos, sigma_psf=1.2, fit_radius=4)
test_frame = np.full((32, 32), 10.0, dtype=np.float64)
render_spot(
    test_frame,
    16.2,
    15.8,
    1.15 * math.sqrt(1.0 + ((120.0 + 150.0) / 300.0) ** 2),
    1.15 * math.sqrt(1.0 + ((120.0 - 150.0) / 300.0) ** 2),
)
emitters = api.localize_emitters_3d(test_frame, cal, sigma_psf=1.2, fit_radius=4)
assert len(emitters) == 1
assert abs(emitters[0].z - 120.0) < 20.0

with tempfile.TemporaryDirectory() as tmp:
    zarr_path = Path(tmp) / "beads.ome.zarr"
    imp = api.from_numpy(beads.astype(np.float32), title="beads", axes="ZYX")
    api.save_ome_zarr(
        imp,
        zarr_path,
        zarr_format=3,
        chunks=(4, 16, 16),
        shards=(8, 32, 32),
    )
    assert (zarr_path / "zarr.json").is_file()
```
