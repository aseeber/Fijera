"""TRANSCRIPTION — ij/plugin/tool/MacroToolRunner.java, 36 lines and four delegations.

The object a macro-tool slot holds. `Toolbar.addMacroTool` writes one into
`tools[tool]` (`Toolbar.java:1848`, `:1870`) for every tool a macro set installs, and
everything a click on that slot does goes through it: `Toolbar.mousePressed` reaches
`runMacroTool(names[tool])` and a row of a `… Menu Tool`'s popup reaches
`runMenuTool(names[tool], cmd)` (`Toolbar.java:1706`).

**It is a `PlugInTool` and this port has no other.** `ij.plugin.tool.PlugInTool`
(`PlugInTool.java`, 56 lines) is the abstract base eleven ij1 tools extend — `ArrowTool`,
`BrushTool`, `OverlayBrushTool`, `PixelInspectionTool` and the rest — and the one method
of it that matters here is the comment at `:50`: *"These methods are overridden by
MacroToolRunner."* The base's `runMacroTool`, `runMenuTool` and `getMacroProgram` are
empty bodies and `null`, so a non-macro tool in a slot silently does nothing when a macro
asks it to run. That is the behaviour `Toolbar.isMacroTool` (`:1437`) exists to tell
apart, by an `instanceof` on this class.

The base class is not transcribed and is not needed: this port has no `ij.plugin.tool.*`
tool, `Toolbar.add_macro_tool` refuses `installBuiltinTool` by name, and the eight mouse
callbacks `PlugInTool` declares are `java.awt.event.MouseListener`'s with `e.consume()`
bodies, which `ij1/awt_listener.py` would serve the day a tool here wanted them.

WHAT A CLICK ON A SLOT STILL REACHES
====================================
Both delegations end at `ij.macro.MacroRunner` — a `Thread` over a tokenised `Program`
started at the macro's own address — and PyFiji has no such object. The refusals are
`macro_installer.MacroInstaller.run_macro_tool` and `.run_menu_tool`, which is where the
sentence belongs: this class is four `if (installer!=null)` guards and nothing else, and
a refusal here would be naming a gap one frame too early.

**No row reaches either one.** `Image ▸ Stacks ▸ Tools ▸ Magic Montage Tools` installs the
seven tools and that is the whole of its cell; clicking one of the installed slots
afterwards is a click on the toolbar and not on a menu row, which is why neither arm is a
`MENU_GAPS` entry. [#615](https://github.com/aseeber/PyFiji/issues/615).
"""


class MacroToolRunner:
    """`MacroToolRunner`, `MacroToolRunner.java:5-35`.

    Four methods, each `if (installer!=null) return installer.<same name>()`. The null
    guard is live in ij1 — `addMacroTool` is public and a caller may pass null — and is
    kept rather than replaced by a non-optional constructor argument, because the four
    guards are what give a null installer its four different answers (`false`, `false`,
    `null`, `0`) rather than one exception.
    """

    __slots__ = ("installer",)

    def __init__(self, installer):
        """`MacroToolRunner(MacroInstaller)`, `:8-10`."""
        self.installer = installer                              # :9

    def run_macro_tool(self, name):
        """`runMacroTool(String)`, `:12-15` — a click on the slot itself."""
        if self.installer is not None:                          # :13
            return self.installer.run_macro_tool(name)          # :14
        return None

    def run_menu_tool(self, name, command):
        """`runMenuTool(String, String)`, `:17-20` — a row of the slot's popup."""
        if self.installer is not None:                          # :18
            return self.installer.run_menu_tool(name, command)  # :19
        return None

    def get_macro_program(self):
        """`getMacroProgram()`, `:22-27`.

        ij1 returns the tokenised `Program`; PyFiji's installer has no such object and
        `get_menus` is the one part of it anything here reads — see
        `toolbar.install_menu`, which makes the same substitution one frame up. Returning
        the installer's declarations keeps the *shape* of the accessor (it is `None` for a
        null installer and for a file that declared no `newMenu`) without pretending to a
        program.
        """
        if self.installer is not None:                          # :23
            return self.installer.get_menus()                   # :24
        return None                                             # :26

    def get_macro_count(self):
        """`getMacroCount()`, `:29-34` — `0` for a null installer, which is the one of the
        four defaults that is not `null`/`false` and the reason the guards are spelled
        out individually in ij1."""
        if self.installer is not None:                          # :30
            return self.installer.get_macro_count()             # :31
        return 0                                                # :33
