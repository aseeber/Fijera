"""TRANSCRIPTION — ij/plugin/WandToolOptions.java, `Edit > Options > Wand Tool...`.

79 lines, one menu row (`Wand Tool...`, `IJ_Props.txt:115`). Configures the wand
tool's tolerance, connection mode (`Legacy`, `4-connected`, `8-connected`), optional
thresholding launch, and `Prefs.smoothWand`.

When `set_start(x, y)` has recorded a non-zero wand click, `dialog_item_changed`
reaches `IJ.doWand(...)`, which is not yet on `ij1/ij.py` and raises
`NotTranscribed`.
"""
from __future__ import annotations

#: `WandToolOptions.modes`, `WandToolOptions.java:13`.
MODES = ("Legacy", "4-connected", "8-connected")

#: Static state (`WandToolOptions.java:14-15, 18-19`).
_mode: str = MODES[0]
_tolerance: float = 0.0
_start_x: int = 0
_start_y: int = 0
_id: int = 0

#: `Prefs.smoothWand` (`Prefs.java:183`) — bare static boolean, never persisted.
smooth_wand: bool = False


def get_mode() -> str:
    """`WandToolOptions.getMode()`, `WandToolOptions.java:66-68`."""
    return _mode                                                                   # :67


def get_tolerance() -> float:
    """`WandToolOptions.getTolerance()`, `WandToolOptions.java:70-72`."""
    return _tolerance                                                              # :71


def set_start(x: int, y: int) -> None:
    """`WandToolOptions.setStart(int, int)`, `WandToolOptions.java:74-77`."""
    global _start_x, _start_y

    _start_x = int(x)                                                              # :75
    _start_y = int(y)                                                              # :76


class WandToolOptions:
    """`ij.plugin.WandToolOptions`, `WandToolOptions.java:12-79`."""

    def __init__(self):
        self.imp = None                                                            # :16
        self.show_checkbox = False                                                 # :17

    def run(self, arg):
        """`WandToolOptions.run(String)`, `WandToolOptions.java:21-47`."""
        global _start_x, _start_y, _id

        from pyfiji.ij1 import roi as roi_module
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.window_manager import WindowManager

        self.imp = WindowManager.current_image                                     # :22
        roi = self.imp.roi if self.imp is not None else None                       # :23
        selection = (roi is not None
                     and roi.type in (roi_module.TRACED_ROI, roi_module.POLYGON))  # :24
        if (self.imp is None or (_id != 0 and self.imp.id != _id)
                or not selection):                                                 # :25
            _start_x = _start_y = 0                                                # :26
        _id = self.imp.id if self.imp is not None else 0                           # :27
        slider_max = 255.0                                                         # :28
        depth = self.imp.bit_depth if self.imp is not None else 0                  # :29
        if depth in (16, 32):                                                      # :30
            slider_max = float(self.imp.processor().range()[1])                    # :31
            if depth == 32:                                                        # :32
                slider_max += 0.0000000001
        self.show_checkbox = (                                                     # :34
            self.imp is not None
            and depth != 24
            and WindowManager.get_frame("Threshold") is None
            and not self.imp.is_threshold()
        )
        gd = GenericDialog("Wand Tool")                                            # :35
        gd.add_slider("Tolerance: ", 0, slider_max, _tolerance)                    # :36
        gd.add_choice("Mode:", list(MODES), _mode)                                 # :37
        if self.show_checkbox:                                                     # :38
            gd.add_checkbox("Enable Thresholding", False)                          # :39
        gd.add_checkbox("Smooth if thresholded", smooth_wand)                      # :40
        if self.show_checkbox:                                                     # :41
            gd.set_insets(2, 0, 0)                                                 # :42
            gd.add_message(                                                        # :43
                'Thresholded objects are traced and "Tolerance"\n'
                + "is ignored when thresholding is enabled.")
        gd.add_dialog_listener(self)                                               # :45
        gd.show_dialog()                                                           # :46

    def dialog_item_changed(self, gd, e):
        """`WandToolOptions.dialogItemChanged(GenericDialog, AWTEvent)`, `:49-64`."""
        global _tolerance, _mode, smooth_wand

        from pyfiji.ij1 import executer
        from pyfiji.ij1.shortfall import NotTranscribed

        if gd.was_canceled:                                                        # :50
            return False                                                           # :51
        _tolerance = gd.get_next_number()                                          # :52
        _mode = gd.get_next_choice()                                               # :53
        if self.show_checkbox:                                                     # :54
            if gd.get_next_boolean():                                              # :55
                self.imp.delete_roi()                                              # :56
                executer.run("Threshold...")                                       # :57
        smooth_wand = gd.get_next_boolean()                                        # :60
        if _start_x > 0 or _start_y > 0:                                           # :61
            raise NotTranscribed(                                                  # :62
                "IJ.doWand(int, int, double, String) is not transcribed in "
                "ij1/ij.py yet (WandToolOptions.java:62)")
        return True                                                                # :63


MENU_ROWS = {"Wand Tool...": ""}
MENU_COMMAND = WandToolOptions
