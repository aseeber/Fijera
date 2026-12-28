"""TRANSCRIPTION — ij/macro/FunctionFinder.java (Editor.java:890-891, 996-1003).

Builds the built-in macro function catalog dynamically from `macro_constants`
(`PREDEFINED_FUNCTIONS`, `NUMERIC_FUNCTIONS`, `STRING_FUNCTIONS`, `ARRAY_FUNCTIONS`,
`VARIABLE_FUNCTIONS`) annotated with `functions.BUILT_IDS`, plus namespace members
(`Overlay.*`, `Roi.*`, `RoiManager.*`, `Plot.*`, `Fit.*`, `File.*`, `Table.*`,
`Dialog.*`, `Stack.*`, `String.*`, `IJ.*`, `Array.*`, `Property.*`, `List.*`,
`Ext.*`, `Math.*`, `Image.*`, `Color.*`).

Supports headless filtering (`filter_functions`), documentation launch
(`open_description` via `BrowserLauncher`), selection insertion into an `Editor`
(`insert_selection`), and the module-level `show_listener = None` UI seam (ADR 0002).
"""
from __future__ import annotations

from dataclasses import dataclass

from pyfiji.ij1 import functions as fn_mod, macro_builtins_image_io as img_io, macro_constants as mc

#: `FunctionFinder.java:18` / `Menus.java:246`.
FUNCTIONS_URL = "https://wsr.imagej.net/developer/macro/functions.html"

#: UI seam (`ADR 0002`): installed by `ui/` or tests as `(finder) -> Any`.
show_listener = None

#: Namespace member lists not declared as tuples on `Functions` itself.
_ROI_MEMBERS = (
    "getDefaultStrokeWidth", "setDefaultStrokeWidth", "getDefaultGroup",
    "setDefaultGroup", "getGroupNames", "setGroupNames", "getDefaultColor",
    "paste", "setPolygonSplineAnchors", "setPolylineSplineAnchors",
    "remove", "selectNone", "size", "contains", "copy", "getBounds",
    "getFloatBounds", "getStrokeColor", "getFillColor", "getCoordinates",
    "getContainedPoints", "getName", "getGroup", "setGroup", "getProperty",
    "getProperties", "setFillColor", "setAntiAlias", "move", "setName",
    "setStrokeColor", "setStrokeWidth", "setMinStrokeWidth", "getStrokeWidth",
    "setProperty", "getType", "getSplineAnchors", "getFeretPoints",
    "setPosition", "getPosition", "getPointPosition", "setFontSize",
    "setJustification", "setUnscalableStrokeWidth", "translate",
)

_ROI_MANAGER_MEMBERS = (
    "associateROIsWithSlices", "restoreCentered", "useNamesAsLabels", "size",
    "selected", "select", "selectByName", "setGroup", "selectGroup",
    "selectPosition", "getName", "getIndex", "setPosition", "multiCrop",
    "scale", "rotate", "translate", "delete",
)

_PLOT_MEMBERS = (
    "create", "getValues", "showValues", "showValuesWithLabels", "setFrameSize",
    "setLimits", "setLimitsToFit", "setLogScaleX", "setLogScaleY", "getLimits",
    "freeze", "removeNaNs", "addLegend", "setLegend", "setStyle",
    "makeHighResolution", "setColor", "setBackgroundColor", "setFontSize",
    "setAxisLabelSize", "setXYLabels", "setFormatFlags", "useTemplate",
    "setOptions", "addFromPlot", "getFrameBounds", "objectCount",
    "getNumObjects", "add", "replace", "addText", "drawLabel", "enableLive",
    "update", "show", "drawLine", "drawNormalizedLine", "drawVectors",
    "drawShapes", "drawGrid", "setLineWidth", "setJustification",
    "addHistogram", "appendToStack",
)
# batch 2026-12-09 W1-W3: W2-1 transcribed `Plot.makeHighResolution`
# (Plot.java:1261), so no Plot member is absent from the port any more.
_PLOT_MEMBERS_ABSENT: frozenset[str] = frozenset()

_FIT_MEMBERS = (
    "doFit", "doWeightedFit", "getEquation", "nEquations", "showDialog",
    "logResults", "f", "plot", "nParams", "p", "rSquared",
)

_EXT_MEMBERS = ("install",)

_IMAGE_MEMBERS = (
    "width", "height", "copy", "paste", "title", "name", "removeScale",
)

_COLOR_MEMBERS = (
    "set", "foreground", "background", "setForeground", "setBackground",
    "setForegroundValue", "setBackgroundValue", "toString", "toArray",
    "setLut", "getLut", "wavelengthToColor",
)

_CORE_TABLES = (
    ("predefined", mc.PREDEFINED_FUNCTIONS),
    ("numeric", mc.NUMERIC_FUNCTIONS),
    ("string", mc.STRING_FUNCTIONS),
    ("array", mc.ARRAY_FUNCTIONS),
    ("variable", mc.VARIABLE_FUNCTIONS),
)


@dataclass(frozen=True)
class FunctionEntry:
    """One entry in the `FunctionFinder` catalog."""

    name: str
    category: str
    function_id: int | None
    built: bool
    namespace: str | None = None
    url_anchor: str = ""


def _namespace_specs(program=None):
    """Return `(namespace, fn_id, members, absent_set)` for every macro namespace."""
    Functions = fn_mod.Functions
    ext_members = list(_EXT_MEMBERS)
    if program is not None:
        reg = getattr(program, "extensionRegistry", None)
        if reg:
            for key in reg:
                if key not in ext_members:
                    ext_members.append(key)

    file_members = (
        *Functions.FILE_MEMBERS,
        "setDefaultDirectory", "getDefaultDirectory",
    )
    return (
        ("Overlay", mc.OVERLAY, img_io.OVERLAY_MEMBERS, frozenset(img_io.OVERLAY_MEMBERS_ABSENT)),
        ("Roi", mc.ROI, _ROI_MEMBERS, frozenset()),
        ("RoiManager", mc.ROI_MANAGER2, _ROI_MANAGER_MEMBERS, frozenset()),
        ("Plot", fn_mod._PLOT, _PLOT_MEMBERS, _PLOT_MEMBERS_ABSENT),
        ("Fit", fn_mod._FIT, _FIT_MEMBERS, frozenset()),
        ("File", mc.FILE, file_members, frozenset(Functions.FILE_MEMBERS_ABSENT)),
        ("Table", mc.TABLE, Functions.TABLE_MEMBERS, frozenset(Functions.TABLE_MEMBERS_ABSENT)),
        ("Dialog", mc.DIALOG, Functions.DIALOG_MEMBERS, frozenset(Functions.DIALOG_MEMBERS_ABSENT)),
        ("Stack", mc.STACK, Functions.STACK_MEMBERS, frozenset(Functions.STACK_MEMBERS_ABSENT)),
        ("String", mc.STRING, Functions.STRING_MEMBERS, frozenset(Functions.STRING_MEMBERS_ABSENT)),
        ("IJ", mc.IJ_CALL, Functions.IJ_MEMBERS, frozenset(Functions.IJ_MEMBERS_ABSENT)),
        ("Array", mc.ARRAY_FUNC, Functions.ARRAY_MEMBERS, frozenset(Functions.ARRAY_MEMBERS_ABSENT)),
        ("Property", mc.PROPERTY, Functions.PROPERTY_MEMBERS, frozenset()),
        ("List", mc.LIST, Functions.LIST_MEMBERS, frozenset(Functions.LIST_MEMBERS_ABSENT)),
        ("Ext", mc.EXT, tuple(ext_members), frozenset()),
        ("Math", mc.MATH, Functions.MATH_MEMBERS, frozenset(Functions.MATH_MEMBERS_ABSENT)),
        ("Image", mc.IMAGE, _IMAGE_MEMBERS, frozenset()),
        ("Color", mc.COLOR, _COLOR_MEMBERS, frozenset()),
    )


def build_function_catalog(program=None, *, built_only: bool = False) -> list[FunctionEntry]:
    """Build the macro function catalog from `macro_constants`, `BUILT_IDS`, and namespaces."""
    built_ids = fn_mod.BUILT_IDS
    entries: list[FunctionEntry] = []

    for category, table in _CORE_TABLES:
        for name, fn_id in table:
            is_built = fn_id in built_ids
            if built_only and not is_built:
                continue
            entries.append(FunctionEntry(
                name=name,
                category=category,
                function_id=fn_id,
                built=is_built,
                namespace=None,
                url_anchor=name,
            ))

    for ns, ns_id, members, absent in _namespace_specs(program=program):
        ns_built = ns_id in built_ids
        for member in members:
            is_built = ns_built and (member not in absent)
            if built_only and not is_built:
                continue
            full_name = f"{ns}.{member}"
            entries.append(FunctionEntry(
                name=full_name,
                category="namespace",
                function_id=ns_id,
                built=is_built,
                namespace=ns,
                url_anchor=full_name,
            ))

    return entries


class FunctionFinder:
    """`ij.macro.FunctionFinder` (`FunctionFinder.java:17-228`)."""

    def __init__(
        self,
        editor=None,
        *,
        built_only: bool = False,
        program=None,
        open_ui: bool = True,
    ) -> None:
        self.editor = editor                                      # :28
        self.built_only = built_only
        self.entries: list[FunctionEntry] = build_function_catalog(
            program=program, built_only=built_only,
        )
        self.catalog = self.entries
        self.filtered_entries: list[FunctionEntry] = list(self.entries)
        self.selected: str | None = None
        self.closed: bool = False
        self.window = None
        if open_ui and show_listener is not None:
            self.window = show_listener(self)

    def filter_functions(
        self,
        query: str = "",
        *,
        built_only: bool | None = None,
    ) -> list[FunctionEntry]:
        """`populateList(String)`, `FunctionFinder.java:94-108` — case-insensitive substring."""
        substring = (query or "").strip().lower()                  # :95
        only_built = self.built_only if built_only is None else built_only
        matches = [
            entry for entry in self.entries
            if (not only_built or entry.built)
            and (not substring or substring in entry.name.lower())
        ]                                                         # :102-104
        self.filtered_entries = matches
        return matches

    def filter_names(
        self,
        query: str = "",
        *,
        built_only: bool | None = None,
    ) -> list[str]:
        """Return matching function names for `query`."""
        return [entry.name for entry in self.filter_functions(query, built_only=built_only)]

    def open_description(self, name: str | None = None) -> str:
        """`actionPerformed` Info button (`FunctionFinder.java:204-213`) -> `BrowserLauncher`."""
        from pyfiji.ij1.browser_launcher import BrowserLauncher

        target = self.selected if name is None else name
        url = FUNCTIONS_URL
        if target:
            anchor = target.split("(", 1)[0].strip()               # :208-211
            if anchor:
                url = f"{FUNCTIONS_URL}#{anchor}"
        BrowserLauncher().run(url)                                # :213
        return url

    def insert_selection(self, editor=None, name: str | None = None) -> str | None:
        """`edPaste(String)`, `FunctionFinder.java:110-126` — insert into editor at caret."""
        target_editor = self.editor if editor is None else editor
        text = self.selected if name is None else name
        if target_editor is None or not text:
            return None
        if hasattr(target_editor, "get_text_area"):
            ta = target_editor.get_text_area()
            if ta is not None and hasattr(ta, "textCursor"):
                cursor = ta.textCursor()
                cursor.insertText(text)                           # :121
                ta.setTextCursor(cursor)
                return text
        if hasattr(target_editor, "insert_text"):
            target_editor.insert_text(text)
            return text
        return None

    def ed_paste(self, arg: str) -> str | None:
        """`edPaste(String)` alias (`FunctionFinder.java:110`)."""
        return self.insert_selection(self.editor, arg)

    def close(self) -> None:
        """`close()`, `FunctionFinder.java:137-139`."""
        if self.closed:
            return
        self.closed = True
        win = self.window
        self.window = None
        if win is not None and hasattr(win, "dispose_finder"):
            try:
                win.dispose_finder()
            except RuntimeError:
                pass
