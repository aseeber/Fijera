"""TRANSCRIPTION — `LutWindow`, `ij/plugin/filter/LutViewer.java:131-177`.

The window `Image ▸ Color ▸ Show LUT` leaves open. Forty-seven lines, a package-private
class in the same file as its one caller, and `command-effects.tsv:173` measures it twice
over: `front=Look-Up Table` and `nwin=2>3` say a window arrived, and `img.win=1576,153,352,286`
says how big it is — 352 x 286 around a 326 x 188 image, which is the frame plus the
button panel this class adds.

WHAT IT IS, AND WHAT IT IS NOT
==============================
*"extends ImageWindow"*, like `ij.gui.HistogramWindow` and unlike `ij.plugin.frame.*`. So
`ij1/lut_viewer.py`'s docstring is right that this row's window is **not** the absence
`ij1/channels.py` and `ij1/color_picker.py` name, and the split here is the one ADR 0002
forces: this module is the fields, the button's arithmetic and `list`, and
`ui/lut_window.py` is the frame a user sees.

**One button where `HistogramWindow` has three to five**, and the class is otherwise the
same shape — `ui/histogram_window.py`'s structure is reused for the reason ij1 reuses
`ImageWindow`'s: `ImageLayout` knows nothing about what is below the canvas, so a subclass
fills `selectors` and the base class lays it out.

THE BUTTON RUNS, WHICH IS THE PART THAT WAS WAITING ON SOMETHING ELSE
=====================================================================
`list(ip)` (`:158-175`) builds a four-column `ResultsTable` and calls `rt.show("LUT")`.
That was `a displayed ResultsTable`, a mechanism this queue held until
[#493](https://github.com/aseeber/PyFiji/issues/493) built it — so `ij1/lut_viewer.py` has
recorded since then that the button is unreachable *because the window is*, and not because
the table has nowhere to go. The window is built now and so is the button.

WHAT IS DECLARED AND NOT PAID: THE PANEL'S 38 PIXELS
=====================================================
`command-effects.tsv:173` reads `img.win=1576,153,352,286`, and this port reproduces the
origin and the width and is **38 px short** in the height. That difference is `addPanel`'s
band: `:142-149` adds a `Panel` holding one `Button` and then `pack()`s, and 38 px is what
a running Fiji measured an AWT `Button` row at. `ui/lut_window.py` builds a `QPushButton`
row whose height Qt decides, and nothing in this tree joins those two numbers —
`ui/histogram_window.py` carries the same gap one window over.
`tests/test_lut_viewer.py` asserts the difference rather than skipping the key, so a day
when the two do join is a day this test fails and says so.
"""
from __future__ import annotations

#: `:145` — `new Button(" List... ")`, with the spaces. AWT pads a `Button`'s label with
#: its own insets and ij1 adds two spaces on top of them; `ij.gui.TrimmedButton` is what
#: `HistogramWindow` uses instead, and this class does not, which is a one-pixel difference
#: in the panel's width and is ij1's own inconsistency rather than this port's.
BUTTON_LABEL = " List... "

#: `:174`'s `rt.show("LUT")` — the window title the table lands in, which is **not** the
#: image window's title. `ij1/results_table.py` owns what that means.
TABLE_TITLE = "LUT"

#: `ij1/histogram_window.show_listener`'s contract one window along:
#: `(window) -> ui.LutWindow`, installed by `ui/main_window.MainWindow.__init__`. `ij1/`
#: may not import Qt (ADR 0002) and `Executer` runs a row on a thread Qt forbids building
#: widgets on (ADR 0009).
#:
#: **A listener of its own rather than `image_plus.show_listener`**, for
#: `histogram_window.show_listener`'s reason read the other way: `LutViewer.java:122`
#: constructs the window itself and never calls `ImagePlus.show()`, so none of that
#: method's machinery — the inverting-LUT branch, the 16-bit default range, the position
#: restore — runs on this path, and routing through the generic seam would run it.
show_listener = None


class LutWindow:
    """LutWindow, `LutViewer.java:131-177` — the fields and the button's two methods.

    **The frame is not here**, which is `ij1/histogram_window.HistogramWindow`'s split and
    its reason: `ij1/image_window.py` carries ij1's `ImageWindow` geometry, `ui/` carries
    the widget, and this class is what a `ui/` subclass holds.

    `ip` is the **source image's** processor and not the picture's — `LutViewer.run:122`
    passes the `ip` its `run(ImageProcessor)` was handed, so `list` reads the LUT off the
    image the user clicked on rather than off the 326 x 188 RGB picture the row produced.
    That distinction is the whole reason the field exists: the picture has no
    `IndexColorModel` at all.
    """

    def __init__(self, imp, ip):
        #: `super(imp, ic)` — `ImageWindow.imp`, the picture the frame shows.
        self.imp = imp                                        # :137, super(imp, ic)
        #: `:134`, `:138` — the field `actionPerformed` reads back at `:155`.
        self.ip = ip                                          # :138

    def action_performed(self, source):
        """`actionPerformed`, `:152-156` — one source, one test, one call.

            Object b = e.getSource();
            if (b==button) list(ip);

        The identity test is kept rather than collapsed because ij1 keeps it: a window with
        one button still asks which button it was, and a second control added later would
        fall through rather than run this one.
        """
        if source == BUTTON_LABEL:                            # :154-155
            return self.list(self.ip)                         # :155
        return None

    def list(self, ip):
        """`list(ImageProcessor)`, `:158-175` — the LUT as a four-column `ResultsTable`.

            IndexColorModel icm = (IndexColorModel)ip.getColorModel();
            int size = icm.getMapSize();
            ... rt.setValue("Index"|"Red"|"Green"|"Blue", i, ...) ... rt.show("LUT");

        `icm.getReds(r)` fills a caller's array where `Plane.palette` is the same three
        columns in one — ADR 0007's rule that a colour model is data here and a bundle of
        accessors there. `ip.getColorModel()` is that field, and it is the **source
        image's**: the picture `:121` built is RGB and has none.

        **`&255` on every component**, because Java's `byte` is signed and a LUT entry
        above 127 would otherwise come back negative. The port's palette is already
        unsigned, so the mask is in the citation rather than in the code — and it is worth
        the sentence, since a reader checking this against ij1 will look for it.
        """
        from pyfiji.ij1.results_table import ResultsTable

        palette = ip.palette                                  # :159-166
        size = len(palette)                                   # :160
        rt = ResultsTable()                                   # :167
        for i in range(size):                                 # :168
            rt.set_value("Index", i, i)                       # :169
            rt.set_value("Red", i, int(palette[i][0]))        # :170
            rt.set_value("Green", i, int(palette[i][1]))      # :171
            rt.set_value("Blue", i, int(palette[i][2]))       # :172
        rt.show(TABLE_TITLE)                                  # :174
        return rt


def open_window(imp, ip):
    """`new LutWindow(imp, new ImageCanvas(imp), ip)` — `LutViewer.java:122`.

    **No batch arm, and that is a reading of ij1's own guard rather than an omission.**
    `ImageWindow.java:146` sends a window to the batch table instead of the screen when
    `Interpreter.isBatchMode()` *or* when there is no ImageJ instance **and the window is a
    `HistogramWindow`** — the class is named in the condition. A `LutWindow` with no
    instance therefore takes the `else` arm and shows, so this port raises where it has no
    screen rather than quietly keeping the picture, which is `text_window.open_window`'s
    sentence and the rule for every window class but the one ij1 exempted.

    Batch mode is the half that is shared, and it is transcribed: `Interpreter.isBatchMode()`
    is the first disjunct and it does not care which class the window is.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    window = LutWindow(imp, ip)                               # :122
    if macro.is_batch_mode():                                 # ImageWindow.java:146
        WindowManager.set_temp_current_image(window.imp)      # ImageWindow.java:147
        # `Interpreter.addBatchModeImage(imp)` at `:148` is `ij1/macro.py`'s absence;
        # nothing in this port keeps a batch-mode image list.
        return window
    if show_listener is None:
        raise RuntimeError(
            "lut_window.show_listener is unset. Install ui/main_window before running a "
            "row that opens a Look-Up Table window, or set it to a stand-in: ij1/ cannot "
            "reach the screen on its own (ADR 0002)")
    return show_listener(window)
