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

from pyfiji.ij1 import color_picker, gui, imagej, prefs, recorder, toolbar
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_dialog import PlugInDialog

#: `:44`'s `new TextField(hexColor+" ", 7)` — seven columns. See the module docstring.
TEXT_FIELD_COLUMNS = 7


#: `:241-246` — unscaled hit boxes inside the 110x322 palette canvas.
_YBASE = color_picker.YBASE
FLIPPER_RECT = (86, _YBASE + 268, 18, 18)                      # :241
RESET_RECT = (84, _YBASE + 293, 21, 18)                        # :242
FOREGROUND1_RECT = (9, _YBASE + 266, 45, 10)                   # :243
FOREGROUND2_RECT = (9, _YBASE + 276, 23, 25)                   # :244
BACKGROUND1_RECT = (33, _YBASE + 302, 45, 10)                  # :245
BACKGROUND2_RECT = (56, _YBASE + 277, 23, 25)                  # :246


def _rect_contains(rect: tuple[int, int, int, int], x: int, y: int) -> bool:
    rx, ry, rw, rh = rect
    return rx <= x < rx + rw and ry <= y < ry + rh


class ColorCanvas(QWidget):
    """`ColorCanvas`, ColorPicker.java:237-413 — palette display and mouse interaction."""

    def __init__(self, plane, scale, parent=None, cp=None):
        """`new ColorCanvas(width, height, this, cg, scale)`, ColorPicker.java:39."""
        super().__init__(parent)
        self._plane = plane
        self._scale = float(scale)
        self._cp = cp if cp is not None else parent
        self.background = False                                # :255
        #: The buffer `QImage` is a view onto, kept alive for exactly as long as the image.
        self._buffer = np.ascontiguousarray(plane.pixels, dtype=np.uint32)
        self._image = QImage(self._buffer.data, plane.width, plane.height,
                             self._buffer.strides[0], QImage.Format_RGB32)
        self.setFixedSize(plane.width, plane.height)           # :263, setSize(width, height)
        self.setMouseTracking(True)

    def _palette_xy(self, event) -> tuple[int, int]:
        pos = event.position()
        scale = self._scale if self._scale > 0 else 1.0
        x = int(pos.x() / scale)
        y = int(pos.y() / scale)
        return (
            max(0, min(self._plane.width - 1, x)),
            max(0, min(self._plane.height - 1, y)),
        )

    def _pixel_rgb(self, x: int, y: int) -> tuple[int, int, int]:
        packed = int(self._plane.pixels[y, x])
        return ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)

    def _set_drawing_color(
        self, x: int, y: int, set_background: bool, *, record: bool = True
    ) -> tuple[int, int, int]:
        """`ColorCanvas.setDrawingColor(int, int, boolean)`, `ColorPicker.java:355-370`."""
        rgb = self._pixel_rgb(x, y)
        if set_background:
            toolbar.set_background_color(rgb)
            if record and IJ.recording():
                recorder.set_background_color(rgb)
        else:
            toolbar.set_foreground_color(rgb)
            if record and IJ.recording():
                recorder.set_foreground_color(rgb)
        return rgb

    def _refresh_swatches_and_field(self) -> tuple[int, int, int]:
        """Refresh fg/bg swatches in `ColorCanvas` z-order and update hex readout (`:319-330`)."""
        w, h = color_picker.COLOR_WIDTH, color_picker.COLOR_HEIGHT
        plane = self._plane
        if self.background:
            plane = color_picker.refresh_foreground(plane, w, h)
            plane = color_picker.refresh_background(plane, w, h)
            active = toolbar.get_background_color()
        else:
            plane = color_picker.refresh_background(plane, w, h)
            plane = color_picker.refresh_foreground(plane, w, h)
            active = toolbar.get_foreground_color()
        self._plane = plane
        arr = np.asarray(plane.pixels, dtype=np.uint32)
        if self._buffer.shape == arr.shape:
            np.copyto(self._buffer, arr)
        field = getattr(self._cp, "field", None) if self._cp is not None else None
        if field is not None and hasattr(field, "setText"):
            field.setText(color_picker.color_to_string(active))
        self.update()
        return active

    @staticmethod
    def _show_color_status(msg: str, rgb: tuple[int, int, int] = (0, 0, 0)) -> None:
        """`ColorCanvas.showStatus(String, int)`, `ColorPicker.java:391-399`."""
        if len(msg) > 1:
            IJ.show_status(msg)
            return
        r, g, b = (int(v) for v in rgb)
        name = color_picker.color_to_string((r, g, b))
        IJ.show_status(f"red={r:03d}, green={g:03d}, blue={b:03d} ({name}) {msg}")

    @staticmethod
    def _over_control(x: int, y: int) -> bool:
        return (
            _rect_contains(FLIPPER_RECT, x, y)
            or _rect_contains(RESET_RECT, x, y)
            or _rect_contains(BACKGROUND1_RECT, x, y)
            or _rect_contains(BACKGROUND2_RECT, x, y)
            or _rect_contains(FOREGROUND1_RECT, x, y)
            or _rect_contains(FOREGROUND2_RECT, x, y)
        )

    def mousePressEvent(self, event):
        """`ColorCanvas.mousePressed(MouseEvent)`, `ColorPicker.java:279-330`."""
        if event.button() != Qt.LeftButton:
            return
        if toolbar.get_tool_id() == toolbar.DROPPER:           # :282-283
            toolbar.set_tool(toolbar.RECTANGLE)
        x, y = self._palette_xy(event)                         # :284-285
        alt = bool(event.modifiers() & Qt.AltModifier)
        if _rect_contains(FLIPPER_RECT, x, y):                 # :289-295
            bg = toolbar.get_background_color()
            toolbar.set_background_color(toolbar.get_foreground_color())
            toolbar.set_foreground_color(bg)
            if IJ.recording():
                recorder.set_foreground_color(toolbar.get_foreground_color())
                recorder.set_background_color(toolbar.get_background_color())
        elif _rect_contains(RESET_RECT, x, y):                 # :296-301
            toolbar.set_foreground_color((255, 255, 255))
            toolbar.set_background_color((0, 0, 0))
            if IJ.recording():
                recorder.set_foreground_color((255, 255, 255))
                recorder.set_background_color((0, 0, 0))
        elif _rect_contains(BACKGROUND1_RECT, x, y) or _rect_contains(BACKGROUND2_RECT, x, y):
            self.background = True                             # :302-303
        elif _rect_contains(FOREGROUND1_RECT, x, y) or _rect_contains(FOREGROUND2_RECT, x, y):
            self.background = False                            # :307-308
        else:                                                  # :312-317
            use_bg = self.background or alt
            self._set_drawing_color(x, y, use_bg, record=True)
            if alt and not self.background:
                self._refresh_swatches_and_field()
                self._show_color_status(" ", toolbar.get_background_color())
                return
        color = self._refresh_swatches_and_field()             # :319-329
        self._show_color_status(" ", color)

    def mouseMoveEvent(self, event):
        """`ColorCanvas.mouseMoved(MouseEvent)` (`:332-346`) + live drag pick."""
        x, y = self._palette_xy(event)                         # :333-334
        if (event.buttons() & Qt.LeftButton) and not self._over_control(x, y):
            alt = bool(event.modifiers() & Qt.AltModifier)
            use_bg = self.background or alt
            rgb = self._set_drawing_color(x, y, use_bg, record=False)
            self._refresh_swatches_and_field()
            self._show_color_status(" ", rgb)
            return
        if _rect_contains(FLIPPER_RECT, x, y):                 # :335-336
            self._show_color_status("Click to flip foreground and background colors")
        elif _rect_contains(RESET_RECT, x, y):                 # :337-338
            self._show_color_status("Click to reset foreground to white, background to black")
        elif not self.background and (
                _rect_contains(BACKGROUND1_RECT, x, y)
                or _rect_contains(BACKGROUND2_RECT, x, y)):    # :339-340
            self._show_color_status("Click to switch to background selection mode ")
        elif self.background and (
                _rect_contains(FOREGROUND1_RECT, x, y)
                or _rect_contains(FOREGROUND2_RECT, x, y)):    # :341-342
            self._show_color_status("Click to switch to foreground selection mode")
        else:                                                  # :343-344
            self._show_color_status("", self._pixel_rgb(x, y))

    def leaveEvent(self, event):
        """`ColorCanvas.mouseExited(MouseEvent)`, `ColorPicker.java:401-404`."""
        del event
        IJ.show_status("")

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
