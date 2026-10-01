"""SCAFFOLDING — the Color Picker window, Qt over `ij1/color_picker.py`.

Scaffolding rather than measured, and `ui/line_width_adjuster.py`'s distinction applies word
for word: everything that decides *content* is transcribed and lives next door — the 110x322
palette, the hex the field opens on, which colours the two swatches show — and what is here is
Qt assembling those into a window. **The window's own pixels have no reference.** ij1's is an
AWT `Dialog` holding a `Canvas` and a read-only `TextField` in a `BoxLayout` inside a
`BorderLayout` (`ColorPicker.java:36-51`) and `pack()`ed, and nothing has captured what that
comes out as at scale 1.0 on Windows; a dialog's pixels against Fiji's are
[#201](https://github.com/aseeber/PyFiji/issues/201)'s shape, not
[#499](https://github.com/aseeber/PyFiji/issues/499)'s.

**THE PALETTE IS THE ONE THING HERE THAT IS NOT SCAFFOLDING, AND IT IS NEXT DOOR.** The
`ColorGenerator`'s 110x322 picture is `ij1/color_picker.palette()` — 326 `fill`s, 11
`drawLine`s and one whole-array ramp store, every one of them an `ij1/image_processor` call
against `ColorPicker.java:89-233`. So this file paints an image it did not compute, which is
the same split `ui/canvas.py` has with a real image and the reason `tests/test_plug_in_dialog.py`
can grade the picture with no widget at all.

WHY THE CANVAS IS A `QWidget` AND NOT A `QLabel` WITH A PIXMAP
==============================================================
`ColorCanvas.paint` (`:275-277`) is one statement — `g.drawImage(ip.createImage(), 0, 0,
(int)(ip.getWidth()*scale), (int)(ip.getHeight()*scale), null)` — and `getPreferredSize`
(`:267-269`) answers the *unscaled* `width, height` the constructor was given. A `QLabel`
would size itself from the pixmap and make the second of those two facts unobservable; a
`QWidget` with an explicit `sizeHint` keeps ij1's two sizes as the two different things they
are, which is what `ij1/color_picker.palette`'s docstring says comes apart above a gui scale
of 1.0.

THE FIELD'S CARET IS AT THE END OF THE NAME AND NOT AT THE END OF THE TEXT
==========================================================================
`:44-46` is `new TextField(hexColor+" ", 7)`, `setEditable(false)`, `select(hexColor.length(),
hexColor.length())` — a zero-width selection, which in AWT is a caret, placed **before** the
trailing space the constructor added. `ij1/color_picker.initial_hex` returns both strings for
that reason, and `setCursorPosition` is Qt's zero-width `select`.

`new TextField(String, 7)` is seven **columns**, an AWT width in `charWidth('0')` rather than
in pixels; `ui/line_width_adjuster.py` carries the whole account of why that arithmetic is
done from the font's advance and is not an approximation of AWT's.
"""
import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from pyfiji.ij1 import color_picker, gui, imagej, prefs
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_dialog import PlugInDialog

#: `:44`'s `new TextField(hexColor+" ", 7)` — seven columns. See the module docstring.
TEXT_FIELD_COLUMNS = 7


class ColorCanvas(QWidget):
    """`ColorCanvas`, ColorPicker.java:237-413 — reduced to the two methods the constructor
    reaches.

    `extends Canvas implements MouseListener, MouseMotionListener` in ij1, and **neither
    listener is here**: `ij1/color_picker.py`'s module docstring names the whole mouse family
    as one absence, `Toolbar.setForegroundColor`, and says why a handler that read the pixel
    under the pointer and could not store it would be worse than none.

    What is left is `getPreferredSize` (`:267-269`) and `paint` (`:275-277`), which is the
    part of this class the row's own cell depends on: the window `pack()`s to the canvas's
    preferred size, so the sizes are the constructor's and not Qt's.
    """

    def __init__(self, plane, scale, parent=None):
        """`new ColorCanvas(width, height, this, cg, scale)`, ColorPicker.java:39.

        ij1 takes the width and the height as arguments even though it also takes the
        processor they were used to build; they are the same two numbers (`:33-34`, `:37`), so
        this takes the plane and reads them off it. `setSize(width, height)` (`:263`) is the
        `setFixedSize` below.

        `cp` — the back-reference at `:259` — is not taken: its only reader is
        `cp.colorField.setText(...)` inside `mousePressed` (`:328`), which is the absent
        family.
        """
        super().__init__(parent)
        self._plane = plane
        self._scale = float(scale)
        #: The buffer `QImage` is a view onto, kept alive for exactly as long as the image.
        #: `ui/canvas.py` carries the whole account of why a `QImage` over a numpy buffer
        #: needs the array to outlive it. `Format_RGB32` is `0xffRRGGBB` in a native-endian
        #: word and the plane is already packed that way, so there is no per-pixel pass —
        #: and the alpha byte `ColorProcessor.setColor(int)` leaves at zero is the byte
        #: `Format_RGB32` ignores, which is why the two kinds of fill in
        #: `ij1/color_picker.py` look the same on screen and differ in the pixels.
        self._buffer = np.ascontiguousarray(plane.pixels, dtype=np.uint32)
        self._image = QImage(self._buffer.data, plane.width, plane.height,
                             self._buffer.strides[0], QImage.Format_RGB32)
        self.setFixedSize(plane.width, plane.height)           # :263, setSize(width, height)

    def sizeHint(self):
        """`getPreferredSize()`, ColorPicker.java:267-269 — `new Dimension(width, height)`.

        The **unscaled** size, which is what `pack()` reads; `paint` below multiplies by the
        scale and does not tell the layout. See the module docstring.
        """
        return QSize(self._plane.width, self._plane.height)

    def paintEvent(self, event):
        """`paint(Graphics)`, ColorPicker.java:275-277.

            g.drawImage(ip.createImage(), 0, 0,
                        (int)(ip.getWidth()*scale), (int)(ip.getHeight()*scale), null);

        `update(Graphics)` (`:271-273`) is `paint(g)` — AWT's *"clear the background first"*
        default overridden away, which Qt does not have, so the override has no counterpart
        and its absence is the same statement.
        """
        del event
        painter = QPainter(self)
        painter.drawImage(0, 0, self._image.scaled(
            int(self._plane.width * self._scale),
            int(self._plane.height * self._scale)))            # :276
        painter.end()


class ColorPickerWindow(PlugInDialog):
    """`Image ▸ Color ▸ Color Picker...`, and the first window built on
    `ui/plug_in_dialog.PlugInDialog`.

    ij1's layout, top to bottom (`:36-49`): a `BorderLayout` holding one `Panel` whose
    `BoxLayout` stacks the `ColorCanvas` over the read-only hex `TextField`.
    `ColorPicker.java:24-58` is the constructor this is the second half of —
    `ij1/color_picker.ColorPicker.run` is the first half and the door a click opens.
    """

    def __init__(self, parent=None):
        super().__init__(color_picker.WINDOW_TITLE, parent)    # :25, super("CP")

        # `:30`'s `Prefs.getGuiScale()`, read above `instance = this` in ij1 and above the
        # registration here for the same reason: `:33-34`'s two sizes are computed from it.
        scale = prefs.get(prefs.GUI_SCALE)                     # :30
        WindowManager.add_window(self)                         # :32
        # `:35`'s `addKeyListener(IJ.getInstance())` is the main window's key handling, which
        # `ij1/color_picker.py` names as absent.

        self.canvas = ColorCanvas(color_picker.palette(), scale, self)   # :37-39
        name, text = color_picker.initial_hex()                # :43-44
        self.field = QLineEdit(text, self)                     # :44
        self.field.setFont(ij_font(imagej.UI_FONT_SIZE))       # :47, GUI.scale(colorField)
        self.field.setReadOnly(True)                           # :45
        self.field.setCursorPosition(len(name))                # :46, select(len, len)
        advance = self.field.fontMetrics().horizontalAdvance("0")
        self.field.setFixedWidth(advance * TEXT_FIELD_COLUMNS
                                 + self.field.textMargins().left()
                                 + self.field.textMargins().right() + 8)

        # `:36`'s `setLayout(new BorderLayout())` and `:40-42`'s `Panel` with a vertical
        # `BoxLayout`, which is one box of two widgets however many containers AWT needs to
        # express it. `:49`'s `add(panel)` is a `BorderLayout.CENTER`, so the panel fills the
        # dialog and the two nestings collapse into this one layout.
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.canvas, 0, Qt.AlignHCenter)         # :42
        box.addWidget(self.field, 0, Qt.AlignHCenter)          # :48

        self.adjustSize()                                      # :51, pack()
        self._center()                                         # :52-56
        self.setFixedSize(self.size())                         # :50, setResizable(false)
        # `:57`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, ColorPicker.java:56.

        `GUI.centerOnImageJScreen(win)` is `center(win, IJ.getInstance())` (`GUI.java:38-40`),
        i.e. `gui.center` against the screen the **main window** is on. Identical to
        `ui/line_width_adjuster.LineWidthAdjusterWindow._center` and
        `ui/paste_controller.PasteControllerWindow._center`, and identical for their reason;
        `_imagej_screen` is shared with `ui/generic_dialog.place` rather than copied.

        **`:52-55` reads a saved location first and this port always takes the else-arm**, the
        same absence `ij1/line_width_adjuster.py` records: `ij1/prefs.py` has no location
        family, so `Prefs.getLocation("cp.loc")` is `null` here on every open. `LOC_KEY` in
        the ij1 module carries the evidence that it costs this row's cell nothing, and #499
        adds the mechanism: the reference never reached `close()`, so it never wrote the key
        either.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- PlugInDialog.close's override, :60-65 -----------------------------
    def close(self):
        """`close()`, ColorPicker.java:60-65 — the `PlugInDialog` idiom.

            super.close();
            instance = null;
            Prefs.saveLocation(LOC_KEY, getLocation());
            IJ.notifyEventListeners(IJEventListener.COLOR_PICKER_CLOSED);

        `super.close()` first (`:61`) — hide plus `WindowManager.removeWindow` — then the
        statics. `ij1/color_picker.closed` is the statics half and it is the one statement
        that outlives the window: `instance = null`, which is what makes the row work a second
        time. The last two are the ij1 module's two named absences.
        """
        super().close()                                        # :61
        color_picker.closed()                                  # :62
