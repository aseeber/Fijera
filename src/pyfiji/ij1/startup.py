"""TRANSCRIPTION — ij/plugin/Startup.java, `Edit > Options > Startup...`.

113 lines, one menu row (`Startup...`, `IJ_Props.txt:114`). Reads
`<macros>/RunAtStartup.ijm` via `IJ.open_as_string`, displays it in a `Startup Macro`
dialog with a code-snippet `Choice`, and if the text changed runs it through
`Interpreter` and saves it via `IJ.saveString`.

Two branches stop on shared unbuilt mechanisms (matching `batch_processor.py`):
saving a modified startup macro reaches `IJ.saveString`, which is absent from
`ij1/ij.py`, and inserting a snippet from `Add code:` reaches `TextArea.insert`
with `getCaretPosition`, which `generic_dialog.Cell` does not carry.
"""
from __future__ import annotations

#: `Startup.NAME`, `Startup.java:12`.
NAME = "RunAtStartup.ijm"

#: `Startup.code`, `Startup.java:14-26`.
CODE = (
    "[Select from list]",
    "Black background",
    "Set default directory",
    "Debug mode",
    "10-bit (0-1023) range",
    "12-bit (0-4095) range",
    "Splash Screen",
    "Bolder selections",
    "Add to overlay",
    "Flip FITS images",
    "Calibrate conversions",
)

#: `Startup.itemStateChanged` snippet table (`Startup.java:86-105`).
SNIPPETS = {
    CODE[1]: 'setOption("BlackBackground", true);\n',
    CODE[2]: 'File.setDefaultDir(getDir("downloads"));\n',
    CODE[3]: 'setOption("DebugMode", true);\n',
    CODE[4]: 'call("ij.ImagePlus.setDefault16bitRange", 10);\n',
    CODE[5]: 'call("ij.ImagePlus.setDefault16bitRange", 12);\n',
    CODE[6]: 'run("About ImageJ...");\nwait(3000);\nclose("About ImageJ");\n',
    CODE[7]: "Roi.setDefaultStrokeWidth(2);\n",
    CODE[8]: 'setOption("Add to overlay", true);\n',
    CODE[9]: 'setOption("FlipFitsImages", false);\n',
    CODE[10]: 'setOption("CalibrateConversions", true);\n',
}


class Startup:
    """`ij.plugin.Startup`, `Startup.java:11-113`."""

    def __init__(self):
        self.gd = None                                                             # :13
        self.macro = ""                                                            # :27
        self.original_length = 0                                                   # :28

    def run(self, arg):
        """`Startup.run(String)`, `Startup.java:30-40`."""
        self.macro = self.get_startup_macro()                                      # :31
        macro2 = self.macro                                                        # :32
        if not self.show_dialog():                                                 # :33
            return                                                                 # :34
        if self.macro != macro2:                                                   # :35
            if not self._run_macro(self.macro):                                    # :36
                return                                                             # :37
            self._save_startup_macro(self.macro)                                   # :38

    def get_startup_macro(self):
        """`Startup.getStartupMacro()`, `Startup.java:42-48`."""
        from pyfiji.ij1.ij import IJ, get_directory

        macros_dir = get_directory("macros")
        path = ("" if macros_dir is None else macros_dir) + NAME
        macro_text = IJ.open_as_string(path)                                       # :43
        if macro_text is None or macro_text.startswith("Error:"):                  # :44
            return None                                                            # :45
        return macro_text                                                          # :47

    def _save_startup_macro(self, macro_text):
        """`Startup.saveStartupMacro(String)`, `Startup.java:50-52`."""
        from pyfiji.ij1.shortfall import NotTranscribed

        raise NotTranscribed(                                                      # :51
            "PyFiji has no IJ.saveString(String,String) (IJ.java:2287-2289) yet; "
            f"Startup.java:51 writes {NAME!r} in IJ.getDirectory(\"macros\")")

    def _show_dialog(self):
        return self.show_dialog()

    def show_dialog(self):
        """`Startup.showDialog()`, `Startup.java:54-71`."""
        from pyfiji.ij1.generic_dialog import TEXT_AREA_FONT, GenericDialog

        self.gd = GenericDialog("Startup Macro")                                   # :55
        text = ("Macro code contained in this text area\n"                         # :56
                "executes when ImageJ starts up.")
        self.gd.set_insets(5, 15, 0)                                               # :58
        self.gd.add_message(text, TEXT_AREA_FONT)                                  # :59
        self.gd.set_insets(5, 10, 0)                                               # :60
        self.gd.add_text_areas(self.macro, None, 15, 50)                           # :61
        self.gd.add_choice("Add code:", list(CODE), CODE[0])                       # :62
        choices = self.gd.get_choices()                                            # :63
        if choices is not None:                                                    # :64
            choice = choices[0]                                                    # :65
            choice.item_listener = lambda: self.item_state_changed(choice)         # :66
        self.gd.show_dialog()                                                      # :68
        self.macro = self.gd.get_next_text()                                       # :69
        return not self.gd.was_canceled                                            # :70

    def _run_macro(self, macro_text):
        """`Startup.runMacro(String)`, `Startup.java:73-80`."""
        from pyfiji.ij1.interpreter import Interpreter, MacroError

        interp = Interpreter()                                                     # :74
        try:
            interp.run_with_argument(macro_text, None)                             # :75
        except MacroError:
            return False                                                           # :77
        return not interp.was_error()                                              # :76-79

    def item_state_changed(self, choice):
        """`Startup.itemStateChanged(ItemEvent)`, `Startup.java:82-111`."""
        from pyfiji.ij1.shortfall import NotTranscribed

        item = choice.items[choice.selected]                                       # :84
        statement = SNIPPETS.get(item)                                             # :85-105
        if statement is not None:                                                  # :106
            raise NotTranscribed(                                                  # :108
                "PyFiji has no java.awt.TextArea.insert(String,int) and "
                "getCaretPosition (Startup.java:108) for generic_dialog.Cell")


MENU_ROWS = {"Startup...": ""}
MENU_COMMAND = Startup
