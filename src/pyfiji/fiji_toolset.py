"""MEASURED — the toolset a teammate's Fiji actually shows, slots 13-19.

Not transcription and not scaffolding, so it declares a third provenance: these
values were **read out of the running install**, which is the strongest evidence
this project has. Fiji 2.14.0 / ij1 1.54p at `C:\\Utility\\Fiji.app`, dumped live
from `Toolbar.names` and `Toolbar.icons` while resolving
[#8](https://github.com/aseeber/PyFiji/issues/8); see
`docs/wayfinder/fiji-vs-imagej1.md` §3.

Why this module exists at all: ij1's twelve built-in tools are drawn by Java code,
but the custom slots are filled from a *toolset* — a macro file declaring tools as
icon strings. `pyfiji.ij1.toolbar.draw_icon_string` is the ij1 mechanism that
draws them; this is the Fiji *data* it draws. Keeping the two apart is the point:
`pyfiji.ij1` holds only ij1, so a citation there resolves to one ij1 source file,
and Fiji's own configuration lives out here.

The mapping is by **toolbar slot**, not by ij1 tool id — the two are different
spaces. `Toolbar.toolIndex` (Toolbar.java:1084-1103) sends `CUSTOM1`..`CUSTOM7`
(ids 15-21) to slots 13-19 via its `default: return tool-2`, so the live
`icons[15]` is the slot-13 icon. Getting this backwards puts every custom icon one
slot out.

Provenance of each field:

- **name** and **icon** verbatim from the live arrays. The leading space on five
  of the six is real, not a transcription slip: ij1 splits the macro's declared
  name on `-` and keeps the remainder, and `StartupMacros.fiji.ijm` writes
  `Tool - C037...` for five and `Tool -C037...` for Flood Fill. `draw_icon_string`
  treats it as ij1 does, an unrecognised command and therefore a no-op.
- **has_menu** measured from the pixels, not inferred from the macro file: the
  three Menu tools carry ij1's 9-pixel "more modes" triangle in
  `docs/wayfinder/toolbar-fiji-609x31.png` and the three drawing tools do not.

One tool declared in `StartupMacros.fiji.ijm` is **absent** from the live toolbar:
`Abort Macro or Plugin (or press Esc key) Action Tool`, at line 77 of that file.
It is simply not in `names[]` in the run that was measured, and why was not
established — so it is left out rather than guessed at.
"""

# slot: (name, icon string, has_menu)
MACRO_TOOLS = {
    13: ("Developer Menu Tool", " C037T0b11DT7b09eTcb09v", True),
    14: ("Stacks Menu Tool", " C037T0b11ST8b09tTcb09k", True),
    15: ("LUT Menu Tool", " C037T0b11LT6b09UTcb09T", True),
    16: ("Pencil Tool",
         " C037L494fL4990L90b0Lc1c3L82a4Lb58bL7c4fDb4L5a5dL6b6cD7b", False),
    17: ("Paintbrush Tool",
         " C037La077Ld098L6859L4a2fL2f4fL3f99L5e9bL9b98L6888L5e8dL888c", False),
    18: ("Flood Fill Tool",
         "C037B21P085373b75d0L4d1aL3135L4050L6166D57D77D68La5adLb6bcD09D94",
         False),
    # Slot 19 (CUSTOM7) is empty in the measured install. Deliberately absent
    # rather than present-and-blank, so `19 in MACRO_TOOLS` is False.
}


def icons_for_draw_toolbar(toolset=None):
    """The {slot: (icon, has_menu)} form `draw_toolbar` takes, dropping names."""
    ts = MACRO_TOOLS if toolset is None else toolset
    return {slot: (icon, has_menu) for slot, (_, icon, has_menu) in ts.items()}


def name_at(slot, toolset=None):
    """The tool's declared name, or None for an empty slot."""
    ts = MACRO_TOOLS if toolset is None else toolset
    entry = ts.get(slot)
    return entry[0] if entry else None
