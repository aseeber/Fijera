# Napari & SpatialData Interoperability

Fijera exchanges calibrated images, label masks, ROIs, and feature tables with Napari,
SpatialData, xarray, AnnData, and QuPath GeoJSON using pure-Python adapters that work even
when optional third-party packages are not installed.

See also the [Python API Guide](../python-api.md) and [API Reference](../api-reference.md).

## Napari Layer Round-Trips

`api.to_napari_layer` produces standard `(data, metadata, layer_type)` tuples carrying
physical scale, contrast limits, colormap, and channel names; `api.from_napari_layer`
reconstructs a calibrated `ImagePlus` from any Napari layer tuple.

```python
import numpy as np
from fijera import api

vol = np.zeros((4, 32, 32), dtype=np.uint16)
vol[1:3, 10:22, 12:24] = 1500
imp = api.from_numpy(vol, title="dapi_zstack", axes="ZYX")
api.set_calibration(imp, pixel_width=0.25, pixel_height=0.25, pixel_depth=1.0, unit="um")

data, meta, layer_type = api.to_napari_layer(imp)
assert layer_type == "image"
assert tuple(meta["scale"]) == (1.0, 0.25, 0.25)

restored = api.from_napari_layer(data, meta, layer_type="image", title="restored_zstack")
assert restored.calibration.pixel_depth == 1.0
assert restored.calibration.pixel_width == 0.25
```

## SpatialData Containers, Optional `xarray` & QuPath GeoJSON

`api.to_spatialdata(..., as_dict=True)` packages an `ImagePlus`, segmentation labels,
feature table, and ROI shapes into a SpatialData-compatible container preserving physical
units, channel names, and affine translations. When `xarray` is installed, `api.from_xarray`
also accepts lowercase OME-NGFF / SpatialData dimension names such as `("c", "y", "x")`.

```python
import importlib.util
import numpy as np
from fijera import api

# Multi-channel calibrated image (C, Y, X)
arr = np.arange(2 * 16 * 16, dtype=np.uint16).reshape(2, 16, 16)
imp = api.from_numpy(arr, title="multichannel_ngff", axes="CYX")
api.set_calibration(imp, pixel_width=0.5, pixel_height=0.5, unit="um")

if importlib.util.find_spec("xarray") is not None:
    import xarray as xr

    da = xr.DataArray(arr, dims=("c", "y", "x"), coords={"c": ["DAPI", "GFP"]})
    imp = api.from_xarray(da, title="multichannel_ngff")
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.5, unit="um")

# SpatialData container round-trip preserving units, channel names, and translations
labels = np.zeros((16, 16), dtype=np.int32)
labels[4:12, 4:12] = 1
rows = api.measure_objects(imp.plane(c=1), labels)
sdata = api.to_spatialdata(imp, labels=labels, table=rows, as_dict=True)
unpacked = api.from_spatialdata(sdata)
assert unpacked["image"].calibration.unit == imp.calibration.unit
assert unpacked["labels"].shape == (16, 16)

# Export ROIs to QuPath-compatible GeoJSON
rois = api.labels_to_rois(labels)
geojson = api.rois_to_geojson(rois, classification="Nucleus")
assert geojson["type"] == "FeatureCollection"
assert len(geojson["features"]) == 1
```
