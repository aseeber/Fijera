"""NOT A TRANSCRIPTION — cleanroom Layer-B SpatialData bridge for images, labels, tables, points, and shapes.

Provides `to_spatialdata(...)` and `from_spatialdata(...)` with zero eager heavy
dependencies (`PySide6`, `spatialdata`, `anndata`, `dask`, `xarray`, `pandas`,
`geopandas`, and `shapely` are never imported at module load):
  * `to_spatialdata(..., as_dict=True)`: returns a zero-dependency structured
    SpatialData-schema bundle dict (`images`, `labels`, `tables`, `points`, `shapes`,
    `coordinate_system`) that round-trips losslessly through `from_spatialdata(...)`
    even when `spatialdata` is not installed.
  * `to_spatialdata(..., as_dict=False)`: lazily imports `spatialdata`
    (`Image2DModel`/`Image3DModel`, `Labels2DModel`/`Labels3DModel`, `TableModel`,
    `PointsModel`, `ShapesModel`, `SpatialData`) and returns a real `SpatialData`
    instance, raising an actionable `ImportError` if `spatialdata` is absent.
  * `from_spatialdata(...)`: reads either a real/duck-typed `SpatialData` object or
    a `to_spatialdata(..., as_dict=True)` bundle dict, returning calibrated `ImagePlus`,
    `np.ndarray` labels, measurement row dicts, points, and shapes.
"""
from __future__ import annotations

import importlib
import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "from_spatialdata",
    "to_spatialdata",
]


def _validate_name(name: Any) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"name must be a non-empty string; got {name!r}")
    return name.strip()


def _py_scalar(val: Any) -> Any:
    if isinstance(val, np.generic):
        return val.item()
    return val


def _extract_image_payload(
    image: ImagePlus | np.ndarray,
    *,
    default_title: str,
) -> dict[str, Any]:
    """Normalize an `ImagePlus` or `np.ndarray` into a canonical image bundle entry."""
    if isinstance(image, ImagePlus):
        from pyfiji.ext import annotations

        arr5d = annotations._planes_to_5d(image)
        n_t, n_z, n_c, _h, _w = arr5d.shape
        is_rgb = image.image_type == COLOR_RGB
        cal_info = annotations._calibration_info_for_imp(image)

        if n_t == 1 and n_z == 1 and n_c == 1:
            arr = arr5d[0, 0, 0]
            axes = "YX"
        elif n_t == 1 and n_z == 1:
            arr = arr5d[0, 0, :]
            axes = "CYX"
        elif n_t == 1 and n_c == 1:
            arr = arr5d[0, :, 0]
            axes = "ZYX"
        elif n_t == 1:
            arr = np.moveaxis(arr5d[0], 1, 0)  # (Z, C, Y, X) -> (C, Z, Y, X)
            axes = "CZYX"
        else:
            arr = arr5d
            axes = "TZCYX"

        if is_rgb:
            arr = np.ascontiguousarray(annotations._unpack_rgb_view(arr))
            axes = axes + "S"
        else:
            arr = np.ascontiguousarray(arr)

        pw = float(cal_info["pixel_width"])
        ph = float(cal_info["pixel_height"])
        pd = float(cal_info["pixel_depth"])
        fi = float(cal_info["frame_interval"])
        scale_map: dict[str, float] = {"y": ph, "x": pw}
        if "Z" in axes:
            scale_map["z"] = pd
        if "T" in axes:
            scale_map["t"] = fi if fi > 0.0 else 1.0

        cal_obj = image.calibration
        cal_dict: dict[str, Any] = {
            "pixel_width": pw,
            "pixel_height": ph,
            "pixel_depth": pd,
            "frame_interval": fi,
            "unit": str(cal_info["unit"]),
            "time_unit": str(cal_info["time_unit"]),
            "channel_names": list(cal_info["channel_names"]),
            "x_origin": float(cal_obj.x_origin) if cal_obj is not None else 0.0,
            "y_origin": float(cal_obj.y_origin) if cal_obj is not None else 0.0,
            "z_origin": float(cal_obj.z_origin) if cal_obj is not None else 0.0,
        }
        return {
            "data": arr,
            "axes": axes,
            "rgb": is_rgb,
            "title": image.title or default_title,
            "calibration": cal_dict,
            "scale": scale_map,
            "coordinate_system": "global",
        }

    if not isinstance(image, np.ndarray) and not hasattr(image, "__array__"):
        raise TypeError(
            f"image must be an ImagePlus or numpy.ndarray; got {type(image).__name__}"
        )

    arr = np.ascontiguousarray(np.asarray(image))
    if arr.ndim < 2 or arr.ndim > 5 or 0 in arr.shape:
        raise ValueError(
            f"image array must be non-empty 2D..5D; got shape {arr.shape}"
        )

    axes_by_ndim = {
        2: "YX",
        3: "ZYX",
        4: "CZYX",
        5: "TZCYX",
    }
    axes = axes_by_ndim[arr.ndim]
    n_c = arr.shape[0] if axes == "CZYX" else (arr.shape[2] if axes == "TZCYX" else 1)
    scale_map = {"y": 1.0, "x": 1.0}
    if "Z" in axes:
        scale_map["z"] = 1.0
    if "T" in axes:
        scale_map["t"] = 1.0

    cal_dict = {
        "pixel_width": 1.0,
        "pixel_height": 1.0,
        "pixel_depth": 1.0,
        "frame_interval": 0.0,
        "unit": "pixel",
        "time_unit": "sec",
        "channel_names": [f"Channel {i + 1}" for i in range(max(1, n_c))],
        "x_origin": 0.0,
        "y_origin": 0.0,
        "z_origin": 0.0,
    }
    return {
        "data": arr,
        "axes": axes,
        "rgb": False,
        "title": default_title,
        "calibration": cal_dict,
        "scale": scale_map,
        "coordinate_system": "global",
    }


def _extract_labels_payload(
    labels: np.ndarray | ImagePlus,
    *,
    default_scale: Mapping[str, float],
) -> dict[str, Any]:
    """Normalize a 2D or 3D integer label map (`np.ndarray` or `ImagePlus`)."""
    scale_map = dict(default_scale)
    if isinstance(labels, ImagePlus):
        from pyfiji.ext import annotations

        raw = annotations._image_to_numpy(labels, hyperstack=False)
        cal_info = annotations._calibration_info_for_imp(labels)
        scale_map["y"] = float(cal_info["pixel_height"])
        scale_map["x"] = float(cal_info["pixel_width"])
        if raw.ndim == 3:
            scale_map["z"] = float(cal_info["pixel_depth"])
    else:
        raw = np.asarray(labels)

    if raw.ndim not in (2, 3) or 0 in raw.shape:
        raise ValueError(
            f"labels must be a non-empty 2D (Y, X) or 3D (Z, Y, X) array; got shape {raw.shape}"
        )
    if raw.dtype == np.bool_:
        lbl_arr = np.ascontiguousarray(raw.astype(np.int32))
    elif np.issubdtype(raw.dtype, np.integer):
        if np.any(raw < 0):
            raise ValueError("labels must contain non-negative integer values")
        lbl_arr = np.ascontiguousarray(raw)
    else:
        raise ValueError(f"labels must have an integer dtype; got {raw.dtype}")

    axes = "YX" if lbl_arr.ndim == 2 else "ZYX"
    lbl_scale = {k: scale_map.get(k, 1.0) for k in ("z", "y", "x") if k.upper() in axes}
    return {
        "data": lbl_arr,
        "axes": axes,
        "scale": lbl_scale,
        "coordinate_system": "global",
    }


def _extract_table_rows(table: Any) -> list[dict[str, Any]]:
    """Normalize a table (list of row dicts, `ResultsTable`, `DataFrame`, or `AnnData`) into rows."""
    if isinstance(table, ResultsTable):
        from pyfiji import api

        return [dict(r) for r in api.results_to_dicts(table)]

    if hasattr(table, "X") and not isinstance(table, (Mapping, np.ndarray, Sequence)):
        from pyfiji.ext import single_cell

        return single_cell.from_anndata(table, include_spatial=True)

    to_dict = getattr(table, "to_dict", None)
    if callable(to_dict) and not isinstance(table, Mapping):
        records = list(to_dict(orient="records"))
        return [{str(k): _py_scalar(v) for k, v in rec.items()} for rec in records]

    if isinstance(table, Sequence) and not isinstance(table, (str, bytes)):
        rows: list[dict[str, Any]] = []
        for idx, item in enumerate(table):
            if not isinstance(item, Mapping):
                raise TypeError(
                    f"table row {idx} must be a mapping; got {type(item).__name__}"
                )
            rows.append({str(k): _py_scalar(v) for k, v in item.items()})
        return rows

    raise TypeError(
        "table must be a sequence of row mappings, ResultsTable, DataFrame, or AnnData; "
        f"got {type(table).__name__}"
    )


def _extract_table_payload(
    table: Any,
    *,
    region: str,
) -> dict[str, Any]:
    from pyfiji.ext import single_cell

    rows = _extract_table_rows(table)
    seen_keys: set[str] = set()
    for r in rows:
        seen_keys.update(r.keys())
    spatial_cols = single_cell._detect_spatial_columns(rows, seen_keys) if rows else None
    spatial_coords = (
        single_cell._build_spatial_matrix(rows, spatial_cols)
        if spatial_cols is not None
        else None
    )
    instance_key = "label" if "label" in seen_keys else "instance_id"
    return {
        "rows": rows,
        "region": region,
        "region_key": "region",
        "instance_key": instance_key,
        "spatial": spatial_coords,
    }


def _extract_points_payload(points: Any) -> dict[str, Any]:
    """Normalize points (`ndarray`, `Spot`/`Emitter` sequence, `PointRoi`, or row dicts)."""
    from pyfiji.ext.smlm import Emitter
    from pyfiji.ext.tracking import Spot
    from pyfiji.ij1.roi import POINT, Roi

    if isinstance(points, Roi):
        if points.type != POINT:
            raise ValueError(f"Expected a POINT Roi for points; got Roi type {points.type}")
        xs = list(points.xs) if points.xs else [float(points.x)]
        ys = list(points.ys) if points.ys else [float(points.y)]
        coords = np.column_stack(
            [np.asarray(ys, dtype=np.float64), np.asarray(xs, dtype=np.float64)]
        )
        return {
            "coordinates": coords,
            "axes": ("y", "x"),
            "properties": {},
            "coordinate_system": "global",
        }

    if isinstance(points, np.ndarray):
        arr = np.asarray(points, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] not in (2, 3):
            raise ValueError(
                f"points array must have shape (N, 2) or (N, 3); got {arr.shape}"
            )
        axes = ("y", "x") if arr.shape[1] == 2 else ("z", "y", "x")
        return {
            "coordinates": np.ascontiguousarray(arr, dtype=np.float64),
            "axes": axes,
            "properties": {},
            "coordinate_system": "global",
        }

    if isinstance(points, Mapping) and "coordinates" in points:
        arr = np.asarray(points["coordinates"], dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] not in (2, 3):
            raise ValueError(
                f"points['coordinates'] must have shape (N, 2) or (N, 3); got {arr.shape}"
            )
        axes_val = tuple(str(a).lower() for a in points.get("axes", ("y", "x") if arr.shape[1] == 2 else ("z", "y", "x")))
        props = dict(points.get("properties") or {})
        return {
            "coordinates": np.ascontiguousarray(arr, dtype=np.float64),
            "axes": axes_val,
            "properties": props,
            "coordinate_system": str(points.get("coordinate_system", "global")),
        }

    if isinstance(points, Sequence) and not isinstance(points, (str, bytes)):
        seq = list(points)
        if not seq:
            return {
                "coordinates": np.empty((0, 2), dtype=np.float64),
                "axes": ("y", "x"),
                "properties": {},
                "coordinate_system": "global",
            }
        if all(isinstance(p, Spot) for p in seq):
            has_z = any(float(s.z) != 0.0 for s in seq)
            if has_z:
                coords = np.array([[float(s.z), float(s.y), float(s.x)] for s in seq], dtype=np.float64)
                axes = ("z", "y", "x")
            else:
                coords = np.array([[float(s.y), float(s.x)] for s in seq], dtype=np.float64)
                axes = ("y", "x")
            return {
                "coordinates": coords,
                "axes": axes,
                "properties": {
                    "id": [int(s.id) for s in seq],
                    "frame": [int(s.frame) for s in seq],
                    "intensity": [float(s.intensity) for s in seq],
                },
                "coordinate_system": "global",
            }
        if all(isinstance(p, Emitter) for p in seq):
            coords = np.array([[float(e.y), float(e.x)] for e in seq], dtype=np.float64)
            return {
                "coordinates": coords,
                "axes": ("y", "x"),
                "properties": {
                    "frame": [int(e.frame) for e in seq],
                    "photons": [float(e.photons) for e in seq],
                },
                "coordinate_system": "global",
            }
        if all(isinstance(p, Mapping) for p in seq):
            has_z = any("z" in p and p["z"] is not None for p in seq)
            if has_z:
                coords = np.array(
                    [[float(p.get("z", 0.0)), float(p["y"]), float(p["x"])] for p in seq],
                    dtype=np.float64,
                )
                axes = ("z", "y", "x")
            else:
                coords = np.array(
                    [[float(p["y"]), float(p["x"])] for p in seq],
                    dtype=np.float64,
                )
                axes = ("y", "x")
            extra_keys = [k for k in seq[0].keys() if k not in ("x", "y", "z")]
            props = {str(k): [_py_scalar(p.get(k)) for p in seq] for k in extra_keys}
            return {
                "coordinates": coords,
                "axes": axes,
                "properties": props,
                "coordinate_system": "global",
            }

    raise TypeError(
        "points must be an (N, 2|3) ndarray, PointRoi, Spot/Emitter sequence, or point mappings; "
        f"got {type(points).__name__}"
    )


def _extract_shapes_payload(shapes: Any) -> dict[str, Any]:
    """Normalize shapes (`Roi`, `Overlay`, `RoiManager`, `Sequence[Roi]`, or GeoJSON dict)."""
    from pyfiji.ext import annotations

    if isinstance(shapes, Mapping):
        if "geojson" in shapes and isinstance(shapes["geojson"], Mapping):
            return {
                "geojson": dict(shapes["geojson"]),
                "coordinate_system": str(shapes.get("coordinate_system", "global")),
            }
        if shapes.get("type") in ("FeatureCollection", "Feature", "Polygon", "MultiPolygon", "Point", "MultiPoint", "LineString"):
            return {
                "geojson": dict(shapes),
                "coordinate_system": "global",
            }
        raise ValueError(f"Unrecognized shapes mapping keys: {sorted(shapes.keys())}")

    fc = annotations.rois_to_geojson(shapes)
    return {
        "geojson": fc,
        "coordinate_system": "global",
    }


def _image_payload_to_sd_array(img_entry: Mapping[str, Any]) -> tuple[np.ndarray, tuple[str, ...], tuple[float, ...], bool]:
    """Convert normalized image entry to `(sd_array, dims, scale_vals, is_3d)` for SpatialData."""
    arr = np.asarray(img_entry["data"])
    axes = str(img_entry["axes"]).upper()
    is_rgb = bool(img_entry.get("rgb", False))
    scale_map = img_entry.get("scale") or {}

    if "T" in axes:
        t_idx = axes.index("T")
        if arr.shape[t_idx] > 1:
            raise ValueError(
                "SpatialData Image2DModel/Image3DModel does not support time series "
                f"(n_frames={arr.shape[t_idx]} > 1); slice a single time point or pass as_dict=True"
            )
        arr = np.take(arr, 0, axis=t_idx)
        axes = axes[:t_idx] + axes[t_idx + 1 :]

    if is_rgb and "S" in axes:
        s_idx = axes.index("S")
        arr = np.moveaxis(arr, s_idx, 0)
        axes = "C" + axes[:s_idx] + axes[s_idx + 1 :]
        if axes.count("C") > 1:
            # Drop singleton C from RGB hyperstack
            second_c = axes.index("C", 1)
            arr = np.take(arr, 0, axis=second_c)
            axes = axes[:second_c] + axes[second_c + 1 :]

    if "C" not in axes:
        arr = arr[np.newaxis, ...]
        axes = "C" + axes

    is_3d = "Z" in axes and arr.shape[axes.index("Z")] > 1
    if "Z" in axes and not is_3d:
        z_idx = axes.index("Z")
        arr = np.take(arr, 0, axis=z_idx)
        axes = axes[:z_idx] + axes[z_idx + 1 :]

    target_upper = ("C", "Z", "Y", "X") if is_3d else ("C", "Y", "X")
    perm = [axes.index(ax) for ax in target_upper]
    if perm != list(range(len(perm))):
        arr = np.transpose(arr, perm)

    dims = tuple(ax.lower() for ax in target_upper)
    scale_vals: tuple[float, ...]
    if is_3d:
        scale_vals = (
            float(scale_map.get("z", 1.0)),
            float(scale_map.get("y", 1.0)),
            float(scale_map.get("x", 1.0)),
        )
    else:
        scale_vals = (
            float(scale_map.get("y", 1.0)),
            float(scale_map.get("x", 1.0)),
        )
    return np.ascontiguousarray(arr), dims, scale_vals, is_3d


def _build_real_spatialdata(
    bundle: Mapping[str, Any],
    *,
    name: str,
    raw_table: Any,
) -> Any:
    """Lazily import `spatialdata` and construct a real `SpatialData` object."""
    try:
        sd = importlib.import_module("spatialdata")
        sd_models = importlib.import_module("spatialdata.models")
    except ImportError as exc:
        raise ImportError(
            "SpatialData integration requires the optional `spatialdata` package, which is not "
            "installed. Install it with:\n"
            "    pip install spatialdata\n"
            "Or pass as_dict=True for a zero-dependency SpatialData-schema bundle."
        ) from exc

    sd_transforms = None
    try:
        sd_transforms = importlib.import_module("spatialdata.transformations")
    except ImportError:
        sd_transforms = None

    scale_cls = getattr(sd_transforms, "Scale", None) if sd_transforms is not None else None
    coord_sys = str(bundle.get("coordinate_system", "global"))

    # 1. Images
    sd_images: dict[str, Any] = {}
    for img_key, img_entry in bundle["images"].items():
        sd_arr, dims, scale_vals, is_3d = _image_payload_to_sd_array(img_entry)
        model_cls = sd_models.Image3DModel if is_3d else sd_models.Image2DModel
        spatial_axes = ("z", "y", "x") if is_3d else ("y", "x")
        parse_kwargs: dict[str, Any] = {"dims": dims}
        if callable(scale_cls):
            parse_kwargs["transformations"] = {
                coord_sys: scale_cls(scale_vals, axes=spatial_axes)
            }
        sd_images[img_key] = model_cls.parse(sd_arr, **parse_kwargs)

    # 2. Labels
    sd_labels: dict[str, Any] = {}
    for lbl_key, lbl_entry in bundle["labels"].items():
        lbl_arr = np.asarray(lbl_entry["data"])
        is_3d = lbl_arr.ndim == 3
        model_cls = sd_models.Labels3DModel if is_3d else sd_models.Labels2DModel
        dims = ("z", "y", "x") if is_3d else ("y", "x")
        lbl_scale_map = lbl_entry.get("scale") or {}
        scale_vals = tuple(float(lbl_scale_map.get(ax, 1.0)) for ax in dims)
        parse_kwargs = {"dims": dims}
        if callable(scale_cls):
            parse_kwargs["transformations"] = {
                coord_sys: scale_cls(scale_vals, axes=dims)
            }
        sd_labels[lbl_key] = model_cls.parse(lbl_arr, **parse_kwargs)

    # 3. Tables
    sd_tables: dict[str, Any] = {}
    for tbl_key, tbl_entry in bundle["tables"].items():
        region_name = str(tbl_entry.get("region") or ("labels" if sd_labels else name))
        region_key = str(tbl_entry.get("region_key", "region"))
        instance_key = str(tbl_entry.get("instance_key", "label"))

        if raw_table is not None and hasattr(raw_table, "X") and not isinstance(raw_table, (Mapping, Sequence, np.ndarray)):
            adata = raw_table
        else:
            from pyfiji.ext import single_cell

            rows_for_ad: list[dict[str, Any]] = []
            for idx, r in enumerate(tbl_entry["rows"]):
                rc = dict(r)
                rc.setdefault(region_key, region_name)
                if instance_key not in rc:
                    rc[instance_key] = idx + 1
                rows_for_ad.append(rc)
            adata = single_cell.to_anndata(rows_for_ad)

        sd_tables[tbl_key] = sd_models.TableModel.parse(
            adata,
            region=region_name,
            region_key=region_key,
            instance_key=instance_key,
        )

    # 4. Points
    sd_points: dict[str, Any] = {}
    if bundle["points"]:
        points_model = getattr(sd_models, "PointsModel", None)
        if points_model is None:
            raise ImportError("spatialdata.models.PointsModel is unavailable")
        try:
            pd_mod = importlib.import_module("pandas")
        except ImportError:
            pd_mod = None
        for pt_key, pt_entry in bundle["points"].items():
            coords = np.asarray(pt_entry["coordinates"], dtype=np.float64)
            pt_axes = tuple(pt_entry["axes"])
            pt_cols: dict[str, Any] = {}
            for ax_i, ax_name in enumerate(pt_axes):
                pt_cols[ax_name] = coords[:, ax_i]
            for pk, pv in (pt_entry.get("properties") or {}).items():
                pt_cols[str(pk)] = pv
            pt_payload: Any = pd_mod.DataFrame(pt_cols) if pd_mod is not None else pt_cols
            sd_points[pt_key] = points_model.parse(pt_payload)

    # 5. Shapes
    sd_shapes: dict[str, Any] = {}
    if bundle["shapes"]:
        shapes_model = getattr(sd_models, "ShapesModel", None)
        if shapes_model is None:
            raise ImportError("spatialdata.models.ShapesModel is unavailable")
        gpd_mod = None
        shapely_geom = None
        try:
            gpd_mod = importlib.import_module("geopandas")
            shapely_geom = importlib.import_module("shapely.geometry")
        except ImportError:
            gpd_mod = None
            shapely_geom = None
        for sh_key, sh_entry in bundle["shapes"].items():
            fc = sh_entry["geojson"]
            if gpd_mod is not None and shapely_geom is not None and isinstance(fc, Mapping) and "features" in fc:
                geoms = [
                    shapely_geom.shape(feat["geometry"])
                    for feat in fc["features"]
                    if isinstance(feat, Mapping) and feat.get("geometry") is not None
                ]
                gdf = gpd_mod.GeoDataFrame(geometry=geoms)
                sd_shapes[sh_key] = shapes_model.parse(gdf)
            else:
                sd_shapes[sh_key] = shapes_model.parse(fc)

    sd_kwargs: dict[str, Any] = {
        "images": sd_images,
        "labels": sd_labels,
        "tables": sd_tables,
    }
    if sd_points:
        sd_kwargs["points"] = sd_points
    if sd_shapes:
        sd_kwargs["shapes"] = sd_shapes
    return sd.SpatialData(**sd_kwargs)


def to_spatialdata(
    image: ImagePlus | np.ndarray,
    *,
    labels: np.ndarray | ImagePlus | None = None,
    table: Any = None,
    points: Any = None,
    shapes: Any = None,
    name: str = "image",
    as_dict: bool = False,
) -> Any:
    """Export an image (plus optional labels, table, points, and shapes) to SpatialData.

    When `as_dict=True`, returns a zero-dependency SpatialData-schema bundle dict
    (`{"images", "labels", "tables", "points", "shapes", "coordinate_system"}`) that
    round-trips losslessly through `from_spatialdata(...)` without `spatialdata` installed.
    When `as_dict=False`, lazily imports `spatialdata` and returns a `SpatialData` object.
    """
    img_name = _validate_name(name)
    img_entry = _extract_image_payload(image, default_title=img_name)

    labels_dict: dict[str, Any] = {}
    if labels is not None:
        labels_dict["labels"] = _extract_labels_payload(
            labels, default_scale=img_entry["scale"]
        )

    tables_dict: dict[str, Any] = {}
    if table is not None:
        tables_dict["table"] = _extract_table_payload(
            table, region="labels" if labels_dict else img_name
        )

    points_dict: dict[str, Any] = {}
    if points is not None:
        points_dict["points"] = _extract_points_payload(points)

    shapes_dict: dict[str, Any] = {}
    if shapes is not None:
        shapes_dict["shapes"] = _extract_shapes_payload(shapes)

    bundle: dict[str, Any] = {
        "images": {img_name: img_entry},
        "labels": labels_dict,
        "tables": tables_dict,
        "points": points_dict,
        "shapes": shapes_dict,
        "coordinate_system": "global",
    }

    if as_dict:
        return bundle

    return _build_real_spatialdata(bundle, name=img_name, raw_table=table)


def _select_key(
    mapping: Mapping[str, Any],
    requested: str | None,
    kind: str,
) -> str | None:
    if requested is not None:
        if requested not in mapping:
            raise KeyError(
                f"{kind} key {requested!r} not found; available keys: {sorted(mapping.keys())}"
            )
        return requested
    if not mapping:
        return None
    return next(iter(mapping.keys()))


def _unwrap_multiscale_element(elem: Any) -> Any:
    """Unwrap a SpatialData multiscale DataTree (`scale0/image`) to its finest DataArray."""
    if isinstance(elem, Mapping):
        if "data" in elem:
            return elem
        if "scale0" in elem:
            elem = elem["scale0"]
            if isinstance(elem, Mapping) and "image" in elem:
                return elem["image"]
            return elem
    else:
        children = getattr(elem, "children", None)
        if isinstance(children, Mapping) and "scale0" in children:
            s0 = children["scale0"]
            data_vars = getattr(s0, "data_vars", None)
            if isinstance(data_vars, Mapping) and "image" in data_vars:
                return data_vars["image"]
            try:
                return s0["image"]
            except Exception:
                return s0
        if hasattr(elem, "__getitem__") and not isinstance(elem, np.ndarray):
            try:
                s0 = elem["scale0"]
                try:
                    return s0["image"]
                except Exception:
                    return s0
            except Exception:
                pass
    return elem


def _materialize_array(obj: Any) -> np.ndarray:
    """Materialize a DataArray, Dask array, or NumPy array without importing dask/xarray."""
    raw = getattr(obj, "data", getattr(obj, "values", obj))
    compute_fn = getattr(raw, "compute", None)
    if callable(compute_fn):
        raw = compute_fn()
    return np.ascontiguousarray(np.asarray(raw))


def _collect_sd_transform_maps(
    tr: Any,
    scale_out: dict[str, float],
    trans_out: dict[str, float],
) -> None:
    """Recursively compose axis scales and translations from SpatialData transforms.

    Maintains the exact per-axis affine mapping ``physical = scale * pixel + trans`` as
    transforms are applied in sequence order:
    - ``Scale(s)`` updates ``scale *= s`` and ``trans *= s`` (when a prior translation exists).
    - ``Translation(t)`` updates ``trans += t``.
    """
    if tr is None:
        return
    if isinstance(tr, Mapping):
        if "transformations" in tr and isinstance(tr["transformations"], Sequence):
            for sub in tr["transformations"]:
                _collect_sd_transform_maps(sub, scale_out, trans_out)
        tr_axes = tr.get("axes")
        if "scale" in tr and tr["scale"] is not None and tr_axes is not None:
            for ax, v in zip(tr_axes, tr["scale"], strict=False):
                al = str(ax).lower()
                sv = float(v)
                scale_out[al] = scale_out.get(al, 1.0) * sv
                if al in trans_out:
                    trans_out[al] = trans_out[al] * sv
        if "translation" in tr and tr["translation"] is not None and tr_axes is not None:
            for ax, v in zip(tr_axes, tr["translation"], strict=False):
                al = str(ax).lower()
                trans_out[al] = trans_out.get(al, 0.0) + float(v)
        return

    sub_transforms = getattr(tr, "transformations", None)
    if isinstance(sub_transforms, Sequence) and not isinstance(sub_transforms, (str, bytes)):
        for sub in sub_transforms:
            _collect_sd_transform_maps(sub, scale_out, trans_out)

    tr_axes = getattr(tr, "axes", None)
    scale_vals = getattr(tr, "scale", None)
    if scale_vals is not None and tr_axes is not None:
        for ax, v in zip(tr_axes, scale_vals, strict=False):
            al = str(ax).lower()
            sv = float(v)
            scale_out[al] = scale_out.get(al, 1.0) * sv
            if al in trans_out:
                trans_out[al] = trans_out[al] * sv
    trans_vals = getattr(tr, "translation", None)
    if trans_vals is not None and tr_axes is not None:
        for ax, v in zip(tr_axes, trans_vals, strict=False):
            al = str(ax).lower()
            trans_out[al] = trans_out.get(al, 0.0) + float(v)


def _extract_transforms_from_sd_element(
    elem: Any, dims: tuple[str, ...]
) -> tuple[dict[str, float], dict[str, float]]:
    """Read SpatialData `Scale` / `Translation` / `Sequence` transforms and coordinate spacing."""
    scale_out: dict[str, float] = {}
    trans_out: dict[str, float] = {}

    attrs = getattr(elem, "attrs", None)
    if isinstance(attrs, Mapping):
        transforms = attrs.get("transform") or attrs.get("transformations")
        if isinstance(transforms, Mapping) and transforms:
            tr = transforms.get("global") or next(iter(transforms.values()))
            _collect_sd_transform_maps(tr, scale_out, trans_out)

    coords = getattr(elem, "coords", None)
    if coords is not None and (isinstance(coords, Mapping) or hasattr(coords, "get")):
        get_coord = getattr(coords, "get", None)
        for d in dims:
            dl = d.lower()
            if dl not in ("x", "y", "z", "t"):
                continue
            cobj = get_coord(d) if callable(get_coord) else None
            if cobj is None:
                continue
            vals = np.asarray(getattr(cobj, "values", cobj))
            if vals.ndim == 1 and vals.size >= 2 and np.issubdtype(vals.dtype, np.number):
                fvals = vals.astype(np.float64)
                diffs = np.diff(fvals)
                if dl not in scale_out and np.all(np.isfinite(diffs)) and np.all(diffs > 0.0):
                    scale_out[dl] = float(diffs[0])
                if dl not in trans_out and dl in ("x", "y", "z") and math.isfinite(float(fvals[0])) and float(fvals[0]) != 0.0:
                    trans_out[dl] = float(fvals[0])
    return scale_out, trans_out


def _extract_scale_from_sd_element(elem: Any, dims: tuple[str, ...]) -> dict[str, float]:
    """Read SpatialData `Scale` transformation or coordinate spacing if present."""
    scale_out, _ = _extract_transforms_from_sd_element(elem, dims)
    return scale_out


def _extract_sd_channel_names_and_units(
    elem: Any,
    dims: tuple[str, ...],
) -> tuple[list[str] | None, str | None, str | None, dict[str, float]]:
    """Extract channel names, spatial/time units, and fallback origins from a SpatialData element."""
    attrs = getattr(elem, "attrs", None)
    attrs_map = dict(attrs) if isinstance(attrs, Mapping) else {}
    cal_sub = attrs_map.get("pyfiji_calibration")
    cal_map = dict(cal_sub) if isinstance(cal_sub, Mapping) else {}

    unit: str | None = None
    raw_unit = attrs_map.get("unit") or attrs_map.get("units") or cal_map.get("unit")
    if isinstance(raw_unit, str) and raw_unit.strip():
        unit = raw_unit.strip()

    time_unit: str | None = None
    raw_tunit = attrs_map.get("time_unit") or cal_map.get("time_unit")
    if isinstance(raw_tunit, str) and raw_tunit.strip():
        time_unit = raw_tunit.strip()

    coords = getattr(elem, "coords", None)
    get_coord = getattr(coords, "get", None) if coords is not None else None
    if unit is None and callable(get_coord):
        for axis_key in ("x", "X", "y", "Y", "z", "Z"):
            cobj = get_coord(axis_key)
            cattrs = getattr(cobj, "attrs", None) if cobj is not None else None
            if isinstance(cattrs, Mapping):
                u = cattrs.get("units") or cattrs.get("unit")
                if isinstance(u, str) and u.strip():
                    unit = u.strip()
                    break

    channel_names: list[str] | None = None
    raw_ch = attrs_map.get("channel_names") or cal_map.get("channel_names")
    if isinstance(raw_ch, (list, tuple)) and raw_ch and all(isinstance(v, str) for v in raw_ch):
        channel_names = [str(v) for v in raw_ch]
    if channel_names is None and callable(get_coord):
        for c_key in ("c", "C"):
            c_obj = get_coord(c_key)
            if c_obj is not None:
                c_vals = np.asarray(getattr(c_obj, "values", c_obj)).tolist()
                if isinstance(c_vals, list) and c_vals and all(isinstance(v, str) for v in c_vals):
                    channel_names = [str(v) for v in c_vals]
                    break

    origins: dict[str, float] = {}
    for ax in ("x", "y", "z"):
        k = f"{ax}_origin"
        if k in cal_map and cal_map[k] is not None:
            origins[ax] = float(cal_map[k])
    return channel_names, unit, time_unit, origins


def _reconstruct_image_from_entry(entry: Any, key: str) -> ImagePlus:
    from pyfiji.ext import volumes

    if isinstance(entry, Mapping) and "data" in entry:
        arr = np.asarray(entry["data"])
        axes = str(entry.get("axes", "")).upper() or None
        is_rgb = bool(entry.get("rgb", False))
        title = str(entry.get("title") or key)
        raw_cal = entry.get("calibration")
        cal_map = dict(raw_cal) if isinstance(raw_cal, Mapping) else {}
        ch_names = cal_map.pop("channel_names", None)
        x_origin = cal_map.pop("x_origin", None)
        y_origin = cal_map.pop("y_origin", None)
        z_origin = cal_map.pop("z_origin", None)

        vol_cal = {
            k: v
            for k, v in cal_map.items()
            if k in ("pixel_width", "pixel_height", "pixel_depth", "frame_interval", "unit", "time_unit")
            and v is not None
        }
        imp = volumes.numpy_to_image_axes(
            arr,
            title=title,
            rgb=is_rgb,
            axes=axes,
            calibration=vol_cal if vol_cal else None,
            channel_names=ch_names,
        )
        if x_origin is not None:
            imp.calibration.x_origin = float(x_origin)
        if y_origin is not None:
            imp.calibration.y_origin = float(y_origin)
        if z_origin is not None:
            imp.calibration.z_origin = float(z_origin)
        return imp

    elem = _unwrap_multiscale_element(entry)
    arr = _materialize_array(elem)
    raw_dims = getattr(elem, "dims", None)
    if raw_dims is not None:
        dims = tuple(str(d) for d in raw_dims)
        axes_str = "".join(d.upper() for d in dims)
    else:
        dims = ()
        axes_by_ndim = {2: "YX", 3: "CYX", 4: "CZYX", 5: "TZCYX"}
        if arr.ndim not in axes_by_ndim:
            raise ValueError(f"Unsupported SpatialData image shape {arr.shape}")
        axes_str = axes_by_ndim[arr.ndim]

    eff_dims = dims or tuple(axes_str.lower())
    scale_map, trans_map = _extract_transforms_from_sd_element(elem, eff_dims)
    ch_names, unit, time_unit, fallback_origins = _extract_sd_channel_names_and_units(elem, eff_dims)

    cal = Calibration()
    if "x" in scale_map and scale_map["x"] > 0:
        cal.pixel_width = scale_map["x"]
    if "y" in scale_map and scale_map["y"] > 0:
        cal.pixel_height = scale_map["y"]
    if "z" in scale_map and scale_map["z"] > 0:
        cal.pixel_depth = scale_map["z"]
    if "t" in scale_map and scale_map["t"] >= 0:
        cal.frame_interval = scale_map["t"]
    if unit is not None:
        cal.set_unit(unit)
    if time_unit is not None:
        cal.set_time_unit(time_unit)

    # SpatialData Translation maps physical = pixel * scale + translation, whereas
    # ImageJ Calibration maps physical = (pixel - origin) * scale -> origin = -translation / scale.
    if "x" in trans_map:
        cal.x_origin = -float(trans_map["x"]) / float(cal.pixel_width)
    elif "x" in fallback_origins:
        cal.x_origin = fallback_origins["x"]
    if "y" in trans_map:
        cal.y_origin = -float(trans_map["y"]) / float(cal.pixel_height)
    elif "y" in fallback_origins:
        cal.y_origin = fallback_origins["y"]
    if "z" in trans_map:
        cal.z_origin = -float(trans_map["z"]) / float(cal.pixel_depth)
    elif "z" in fallback_origins:
        cal.z_origin = fallback_origins["z"]

    return volumes.numpy_to_image_axes(
        arr,
        title=key,
        rgb=False,
        axes=axes_str,
        calibration=cal,
        channel_names=ch_names,
    )


def _reconstruct_labels_from_entry(entry: Any) -> np.ndarray:
    if isinstance(entry, Mapping) and "data" in entry:
        return np.ascontiguousarray(np.asarray(entry["data"]))
    elem = _unwrap_multiscale_element(entry)
    return _materialize_array(elem)


def _reconstruct_table_from_entry(entry: Any) -> list[dict[str, Any]]:
    if isinstance(entry, Mapping) and "rows" in entry:
        return [dict(r) for r in entry["rows"]]
    return _extract_table_rows(entry)


def _reconstruct_points_from_entry(entry: Any) -> dict[str, Any]:
    if isinstance(entry, Mapping) and "coordinates" in entry:
        return {
            "coordinates": np.ascontiguousarray(np.asarray(entry["coordinates"], dtype=np.float64)),
            "axes": tuple(entry.get("axes", ("y", "x"))),
            "properties": {str(k): list(v) for k, v in (entry.get("properties") or {}).items()},
            "coordinate_system": str(entry.get("coordinate_system", "global")),
        }

    # Duck-typed DaskDataFrame or pandas DataFrame or column dict
    compute_fn = getattr(entry, "compute", None)
    df = compute_fn() if callable(compute_fn) else entry
    if isinstance(df, Mapping):
        cols = {str(k): list(v) for k, v in df.items()}
    else:
        col_names = list(getattr(df, "columns", ()))
        cols = {}
        for c in col_names:
            c_obj = df[c]
            cols[str(c)] = c_obj.tolist() if hasattr(c_obj, "tolist") else list(c_obj)

    axes: tuple[str, ...]
    if "z" in cols:
        coords = np.column_stack(
            [
                np.asarray(cols["z"], dtype=np.float64),
                np.asarray(cols["y"], dtype=np.float64),
                np.asarray(cols["x"], dtype=np.float64),
            ]
        )
        axes = ("z", "y", "x")
    else:
        coords = np.column_stack(
            [
                np.asarray(cols["y"], dtype=np.float64),
                np.asarray(cols["x"], dtype=np.float64),
            ]
        )
        axes = ("y", "x")
    props = {k: v for k, v in cols.items() if k not in ("x", "y", "z")}
    return {
        "coordinates": coords,
        "axes": axes,
        "properties": props,
        "coordinate_system": "global",
    }


def _reconstruct_shapes_from_entry(entry: Any) -> Any:
    from pyfiji.ext import annotations

    if isinstance(entry, Mapping):
        if "geojson" in entry:
            return annotations.geojson_to_rois(entry["geojson"])
        if entry.get("type") in ("FeatureCollection", "Feature"):
            return annotations.geojson_to_rois(entry)

    geo_iface = getattr(entry, "__geo_interface__", None)
    if isinstance(geo_iface, Mapping):
        return annotations.geojson_to_rois(geo_iface)
    return entry


def from_spatialdata(
    sdata: Any,
    *,
    image_key: str | None = None,
    labels_key: str | None = None,
    table_key: str | None = None,
) -> dict[str, Any]:
    """Extract PyFiji objects from a real/duck-typed `SpatialData` object or `as_dict=True` bundle.

    Returns a dictionary containing:
      * `"image"`: calibrated `ImagePlus` (or `None` if no images present)
      * `"labels"`: `np.ndarray` label map (or `None`)
      * `"table"`: `list[dict[str, Any]]` measurement rows (or `None`)
      * `"points"`: normalized points dict (or `None`)
      * `"shapes"`: reconstructed `list[Roi]` (or `None`)
      * `"image_key"`, `"labels_key"`, `"table_key"`, `"coordinate_system"`
    """
    if isinstance(sdata, Mapping):
        images_map = sdata.get("images") or {}
        labels_map = sdata.get("labels") or {}
        tables_map = sdata.get("tables") or {}
        points_map = sdata.get("points") or {}
        shapes_map = sdata.get("shapes") or {}
        coord_sys = str(sdata.get("coordinate_system", "global"))
    elif sdata is not None and any(
        hasattr(sdata, attr) for attr in ("images", "labels", "tables", "points", "shapes")
    ):
        images_map = getattr(sdata, "images", None) or {}
        labels_map = getattr(sdata, "labels", None) or {}
        tables_map = getattr(sdata, "tables", None) or {}
        points_map = getattr(sdata, "points", None) or {}
        shapes_map = getattr(sdata, "shapes", None) or {}
        coord_sys = "global"
    else:
        raise TypeError(
            "Expected a SpatialData object or to_spatialdata(..., as_dict=True) dict; "
            f"got {type(sdata).__name__}"
        )

    sel_img_key = _select_key(images_map, image_key, "images")
    sel_lbl_key = _select_key(labels_map, labels_key, "labels")
    sel_tbl_key = _select_key(tables_map, table_key, "tables")
    sel_pt_key = next(iter(points_map.keys())) if points_map else None
    sel_sh_key = next(iter(shapes_map.keys())) if shapes_map else None

    imp = _reconstruct_image_from_entry(images_map[sel_img_key], sel_img_key) if sel_img_key is not None else None
    lbl_arr = _reconstruct_labels_from_entry(labels_map[sel_lbl_key]) if sel_lbl_key is not None else None
    tbl_rows = _reconstruct_table_from_entry(tables_map[sel_tbl_key]) if sel_tbl_key is not None else None
    pts_val = _reconstruct_points_from_entry(points_map[sel_pt_key]) if sel_pt_key is not None else None
    shp_val = _reconstruct_shapes_from_entry(shapes_map[sel_sh_key]) if sel_sh_key is not None else None

    return {
        "image": imp,
        "labels": lbl_arr,
        "table": tbl_rows,
        "points": pts_val,
        "shapes": shp_val,
        "image_key": sel_img_key,
        "labels_key": sel_lbl_key,
        "table_key": sel_tbl_key,
        "coordinate_system": coord_sys,
    }
