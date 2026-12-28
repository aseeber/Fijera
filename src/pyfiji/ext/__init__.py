"""NOT A TRANSCRIPTION — Layer-B Python-native extension loader (ADR 0023).

Layer B (`pyfiji.ext` + `pyfiji.api`) sits strictly above Layer A (`pyfiji.ij1`):
`src/pyfiji/ij1/` never imports this package. `install(menus=None)` is idempotent,
display-free when `menus is None`, and adds zero invented menu rows on a bare install
with no third-party `entry_points` plugins installed.
"""
import importlib
import os

BIOIMAGING_SUITE_ENV_VAR = "FIJERA_BIOIMAGING_SUITE"
_TRUTHY_ENV_VALUES = frozenset({"1", "true", "yes", "on"})


def _bioimaging_suite_enabled(explicit: bool | None = None) -> bool:
    """Return True when the opt-in Layer-B bioimaging GUI suite is requested."""
    if explicit is not None:
        return bool(explicit)
    raw = os.environ.get(BIOIMAGING_SUITE_ENV_VAR, "")
    return raw.strip().lower() in _TRUTHY_ENV_VALUES

_LAZY_EXPORTS: dict[str, str] = {
    "OpticalQCResult": "pyfiji.ext.optics",
    "apply_chromatic_correction": "pyfiji.ext.optics",
    "assign_spots_to_cells": "pyfiji.ext.single_cell",
    "build_channel_montage": "pyfiji.ext.reporting",
    "build_plate_heatmap_svg": "pyfiji.ext.reporting",
    "calibrate_chromatic_shift": "pyfiji.ext.optics",
    "check_plugins": "pyfiji.ext.plugin_scaffold",
    "classify_track_motion": "pyfiji.ext.tracking",
    "colocalize_by_label": "pyfiji.ext.single_cell",
    "compare_conditions": "pyfiji.ext.assay_qc",
    "compute_msd": "pyfiji.ext.tracking",
    "correct_z_attenuation": "pyfiji.ext.optics",
    "debug_macro_session": "pyfiji.ext.doctor",
    "deconvolve_hyperstack": "pyfiji.ext.optics",
    "estimate_psf_from_beads": "pyfiji.ext.optics",
    "export_trackmate_xml": "pyfiji.ext.tracking",
    "export_tracks_csv": "pyfiji.ext.tracking",
    "fit_dose_response_4pl": "pyfiji.ext.assay_qc",
    "fit_msd": "pyfiji.ext.tracking",
    "format_citation": "pyfiji.ext.reproducibility",
    "generate_methods_text": "pyfiji.ext.reproducibility",
    "geojson_to_rois": "pyfiji.ext.annotations",
    "import_trackmate_xml": "pyfiji.ext.tracking",
    "init_plugin": "pyfiji.ext.plugin_scaffold",
    "inspect_metadata": "pyfiji.ext.readers",
    "labels_to_geojson": "pyfiji.ext.annotations",
    "line_profile": "pyfiji.ext.profiling",
    "list_scenes": "pyfiji.ext.readers",
    "load_cellpose_seg": "pyfiji.ext.annotations",
    "load_rois": "pyfiji.ext.annotations",
    "measure_objects": "pyfiji.ext.single_cell",
    "measure_rois": "pyfiji.ext.segmentation",
    "merge_channels": "pyfiji.ext.volumes",
    "object_colocalize": "pyfiji.ext.single_cell",
    "open_ome_zarr_labels": "pyfiji.ext.annotations",
    "open_ome_zarr_plate": "pyfiji.ext.readers",
    "parse_plate_metadata": "pyfiji.ext.assay_qc",
    "project_hyperstack": "pyfiji.ext.volumes",
    "record_provenance": "pyfiji.ext.reproducibility",
    "register_volume_timelapse": "pyfiji.ext.optics",
    "relate_objects": "pyfiji.ext.single_cell",
    "render_composite_rgb": "pyfiji.ext.reporting",
    "render_tracks_rgb": "pyfiji.ext.tracking",
    "rewrite_bioformats": "pyfiji.ext.doctor",
    "ripley_k_cross": "pyfiji.ext.single_cell",
    "rois_to_geojson": "pyfiji.ext.annotations",
    "save_ome_zarr_labels": "pyfiji.ext.annotations",
    "save_ome_zarr_plate": "pyfiji.ext.zarr_writer",
    "save_rois": "pyfiji.ext.annotations",
    "set_channel_display": "pyfiji.ext.writers",
    "show_notebook": "pyfiji.ext.display",
    "slice_hyperstack": "pyfiji.ext.volumes",
    "split_channels": "pyfiji.ext.volumes",
    "ssmd": "pyfiji.ext.assay_qc",
    "summarize_replicates": "pyfiji.ext.assay_qc",
    "to_anndata": "pyfiji.ext.single_cell",
    "tracks_to_results_table": "pyfiji.ext.tracking",
    "tracks_to_rois": "pyfiji.ext.tracking",
    "z_prime_factor": "pyfiji.ext.assay_qc",
}

__all__ = [
    "OpticalQCResult",
    "apply_chromatic_correction",
    "assign_spots_to_cells",
    "build_channel_montage",
    "build_plate_heatmap_svg",
    "calibrate_chromatic_shift",
    "check_plugins",
    "classify_track_motion",
    "colocalize_by_label",
    "compare_conditions",
    "compute_msd",
    "correct_z_attenuation",
    "debug_macro_session",
    "deconvolve_hyperstack",
    "entry_points",
    "estimate_psf_from_beads",
    "export_trackmate_xml",
    "export_tracks_csv",
    "fit_dose_response_4pl",
    "fit_msd",
    "format_citation",
    "generate_methods_text",
    "geojson_to_rois",
    "import_trackmate_xml",
    "init_plugin",
    "inspect_metadata",
    "install",
    "labels_to_geojson",
    "line_profile",
    "list_scenes",
    "load_cellpose_seg",
    "load_rois",
    "measure_objects",
    "measure_rois",
    "merge_channels",
    "object_colocalize",
    "open_ome_zarr_labels",
    "open_ome_zarr_plate",
    "parse_plate_metadata",
    "project_hyperstack",
    "record_provenance",
    "register_volume_timelapse",
    "relate_objects",
    "render_composite_rgb",
    "render_tracks_rgb",
    "rewrite_bioformats",
    "ripley_k_cross",
    "rois_to_geojson",
    "save_ome_zarr_labels",
    "save_ome_zarr_plate",
    "save_rois",
    "set_channel_display",
    "show_notebook",
    "slice_hyperstack",
    "split_channels",
    "ssmd",
    "summarize_replicates",
    "to_anndata",
    "tracks_to_results_table",
    "tracks_to_rois",
    "z_prime_factor",
]


def __getattr__(name: str):
    if name == "entry_points":
        mod = importlib.import_module("pyfiji.ext.entry_points")
        globals()["entry_points"] = mod
        return mod
    mod_name = _LAZY_EXPORTS.get(name)
    if mod_name is not None:
        mod = importlib.import_module(mod_name)
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module 'pyfiji.ext' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def install(menus=None, *, entry_points_provider=None, include_bioimaging_suite=None) -> list[str]:
    """Install all Layer-B extensions (entry-point plugins and optional built-in modules).

    Safe to call headlessly (`menus=None`, without Qt) or during `MainWindow` menu
    construction (`menus=pyfiji.ij1.menus`, immediately after `plugins.install(menus)`
    and before `executer.register_menu_rows()`). Idempotent across repeated calls.

    When `include_bioimaging_suite=True` or `FIJERA_BIOIMAGING_SUITE=1`, also lazily
    registers the opt-in Layer-B bioimaging GUI suite (`pyfiji.ext.bioimaging_plugins`).
    On a bare install with neither opt-in set, `invented == 0` is strictly preserved.

    Returns the list of command labels installed during this call.
    """
    installed: list[str] = []
    ep_mod = globals().get("entry_points")
    if ep_mod is None:
        ep_mod = importlib.import_module("pyfiji.ext.entry_points")
        globals()["entry_points"] = ep_mod
    installed.extend(
        ep_mod.install(menus=menus, entry_points_provider=entry_points_provider)
    )

    try:
        from . import auto_threshold
        res = auto_threshold.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        from . import readers
        res = readers.install()
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        from . import writers
        res = writers.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        display = importlib.import_module("pyfiji.ext.display")
        res = display.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    try:
        scripting = importlib.import_module("pyfiji.ext.scripting")
        res = scripting.install(menus=menus)
        if isinstance(res, (list, tuple)):
            installed.extend(str(label) for label in res)
    except ImportError:
        pass

    if _bioimaging_suite_enabled(include_bioimaging_suite):
        try:
            bio_mod = importlib.import_module("pyfiji.ext.bioimaging_plugins")
            install_suite = getattr(bio_mod, "install_bioimaging_suite", None)
            if callable(install_suite):
                res = install_suite(menus=menus)
                if isinstance(res, (list, tuple)):
                    installed.extend(str(label) for label in res)
        except ImportError:
            pass

    return installed
