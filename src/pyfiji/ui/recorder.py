"""SCAFFOLDING — the macro recorder's window, Qt over `ij1/recorder.py`.

Scaffolding rather than measured, `ui/fitter.py`'s distinction word for word: everything that
decides *content* is transcribed and lives next door — the five languages and their order, the
file name each one puts in the field, the help text, and every character of every line the
text area ever receives — and what is here is Qt assembling those into a window.
**The window's own pixels have no reference.** ij1's is an AWT `Frame` with a `BorderLayout`:
a `Panel` of a `Label`, a `Choice`, a second `Label`, a 15-column `TextField` and three
`Button`s in a left-aligned `FlowLayout(0, 0)` to the north, and a `TextArea` of 15 by 80
characters in the centre (`Recorder.java:60-92`), `pack()`ed and centred. The committed cell
for this row records `wins=Results|Recorder` and nothing else, so no measurement of this frame
exists or is owed — `command-effects.tsv:380` grades the window's **arrival**, which is
[#150](https://github.com/aseeber/PyFiji/issues/150)'s landing rule and all of it.

THE TEXT AREA IS THE RECORDER'S SINK AND THAT IS WHY THIS FILE EXISTS
======================================================================
`Recorder.recordingEnabled()` (`:137-141`) is `getInstance()!=null && textArea!=null`, so
**every writer in `ij1/recorder.py` is inert until this constructor runs**. The two statics it
needs are set by `recorder.opened(self, sink)` rather than here, because they are `ij1/`'s and
`ij1/` cannot import `ui/`; what this file supplies is the object they point at, and the
protocol is two methods — `append(str)` and `get_text()`.

That makes the sink a **seam a test can take without a stand-in**: a test that wants recording
builds this window under the `app` fixture and never shows it, which is what every other
window test in this suite does. A fake sink would have been easier and would have turned
`recordingEnabled()` from a claim about the window into a claim about the fixture.

`java.awt.TextArea.append` is a buffer append and nothing else, and a `QPlainTextEdit`'s
`appendPlainText` is **not** it: that method appends a *paragraph*, adding a newline of its
own. Every line ij1 records already ends in `\\n` (`record` writes `method+";\\n"`,
`recordString` is handed the newline by its caller), so `appendPlainText` would double every
one of them. `append` below therefore moves the cursor to the end and inserts, which is the
character-buffer semantics `fitter.parse_data`'s round trip needed one window over and which
`recorded-macros.tsv` needs here: the committed strings are compared line for line.

WHY THE TEXT AREA IS A `QPlainTextEdit`
=======================================
`ui/editor.py:39-42` settled this for the eight-label Editor and `ui/fitter.py` repeated it:
`QTextEdit` is a rich-text widget whose `toPlainText()` is a *rendering* of a document, and an
AWT `TextArea` is a character buffer. `TextArea.SCROLLBARS_VERTICAL_ONLY` (`:89`) is the
fourth argument and it is literal — horizontal scrolling off, which in AWT means the text
**wraps** — so the wrap mode is `WidgetWidth`, as in `ui/fitter.py` and unlike
`ui/generic_dialog.py`'s text areas.

ALL THREE BUTTONS WORK, AND THE FIRST DRAFT OF THIS FILE SAID TWO DID NOT
==========================================================================
#320 kept *Create* and *Run* out of this row's mechanism sentence because each reaches an
absence behind the window — the Script Editor and a macro interpreter — and
[#597](https://github.com/aseeber/PyFiji/issues/597)'s first draft wired both buttons to
raise that sentence on `ui/fitter.py`'s *Fit* precedent. **Both absences had expired**:
`ui/editor.Editor.create_macro` since [#495](https://github.com/aseeber/PyFiji/issues/495)
and `ij1/interpreter.Interpreter.run_with_argument` since
[#578](https://github.com/aseeber/PyFiji/issues/578). The sentence survived four tickets
because nothing had a door through which to press either button, which is the one shape no
sweep in this project can catch: `claim_audit` grades refusals the code can reach.

So the buttons are built and `recorder.BUTTON_GAPS` names what is left, which is a *language*
rather than a button — `Java` wants `NewPlugin`'s Script Editor and the three script suffixes
want engines this port does not embed. Both are reached only by picking from the `Choice`,
and both raise out of `ij1/` where the dispatch is.

**#320's filing was still right**, which is worth saying beside the two sentences that were
not: a click on `Record...` builds this window and stops, so the row's mechanism is the
window and naming anything behind it would have filed the row under something it reaches
only afterwards.
"""
from __future__ import annotations

import ast
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import fonts as ij1_fonts, gui, imagej, prefs, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame

#: Non-intrusive Layer-B export actions added in Wave 2 without altering IJ1's
#: `Record:` combobox entries (`recorder.MODES`) or primary buttons (`recorder.BUTTONS`).
EXPORT_FIJERA_PYTHON = "Export Fijera Python"
EXPORT_PIPELINE_YAML = "Export Pipeline YAML"
EXPORT_BUTTONS = (EXPORT_FIJERA_PYTHON, EXPORT_PIPELINE_YAML)

_OPEN_RE = re.compile(r'^open\s*\(\s*("(?:\\.|[^"\\])*")\s*\)\s*;?$')
_RUN_RE = re.compile(
    r'^run\s*\(\s*("(?:\\.|[^"\\])*")(?:\s*,\s*("(?:\\.|[^"\\])*"))?\s*\)\s*;?$'
)
_SAVE_AS_RE = re.compile(
    r'^saveAs\s*\(\s*("(?:\\.|[^"\\])*")\s*,\s*("(?:\\.|[^"\\])*")\s*\)\s*;?$'
)


def _unquote_macro_literal(raw: str) -> str:
    """Decode a double-quoted ImageJ macro string literal safely."""
    try:
        return str(ast.literal_eval(raw))
    except Exception:
        return raw[1:-1]


def _fallback_macro_to_pipeline_yaml(macro_code: str, name: str = "recorded_macro") -> str:
    """Fallback Layer-B `--pipeline` YAML export when `macro_to_pipeline_yaml` is absent."""
    from pyfiji.ext.pipeline import _dump_yaml_lines

    steps: list[dict[str, object]] = []
    step_idx = 0
    for raw_line in macro_code.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        step_idx += 1
        sid = f"step_{step_idx}"
        m_open = _OPEN_RE.match(line)
        if m_open:
            steps.append({
                "id": sid,
                "op": "open",
                "params": {"path": _unquote_macro_literal(m_open.group(1))},
            })
            continue
        m_run = _RUN_RE.match(line)
        if m_run:
            cmd = _unquote_macro_literal(m_run.group(1))
            params: dict[str, object] = {"command": cmd}
            if m_run.group(2) is not None:
                params["options"] = _unquote_macro_literal(m_run.group(2))
            steps.append({"id": sid, "op": "ij.run", "params": params})
            continue
        m_save = _SAVE_AS_RE.match(line)
        if m_save:
            steps.append({
                "id": sid,
                "op": "save",
                "params": {
                    "format": _unquote_macro_literal(m_save.group(1)).lower(),
                    "path": _unquote_macro_literal(m_save.group(2)),
                },
            })
            continue
        steps.append({
            "id": sid,
            "op": "ij.macro",
            "params": {"code": line},
        })
    if not steps:
        steps.append({
            "id": "step_1",
            "op": "ij.macro",
            "params": {"code": macro_code.strip() or "// empty macro"},
        })
    spec = {
        "name": name or "recorded_macro",
        "steps": steps,
    }
    return "\n".join(_dump_yaml_lines(spec)) + "\n"


def _export_file_name(current_name: str, suffix: str) -> str:
    """Replace any existing extension on `current_name` with `suffix` (e.g. `.py`, `.yaml`)."""
    base = (current_name or "").strip() or "Macro"
    dot = base.rfind(".")
    stem = base[:dot] if dot > 0 else base
    return stem + suffix


class RecorderWindow(PlugInFrame):
    """`Plugins ▸ Macros ▸ Record...`, the constructor's widget half.

    `Recorder.java:49-113` is the constructor and `ij1/recorder.Recorder.run` is the door.
    `:51-54`'s `instance` guard is the door's — it has to run *before* `super`, which Python
    cannot do from inside `__init__` — and everything from `:55`'s `WindowManager.addWindow`
    to `:112` is here in ij1's order, with `:109`'s `show()` left to
    `ui/main_window._build_plug_in_frame`.

    **It holds no recorder state.** The thirteen statics are `ij1/recorder.py`'s module
    globals; what is on this object is widgets. That is `ui/fitter.py`'s arrangement and it is
    load-bearing here rather than tidy: `Recorder.record`, `commandName` and `commandOptions`
    are read by `GenericDialog` and by `Executer` on threads that have never heard of this
    window, exactly as ij1's statics are.
    """

    def __init__(self, parent=None):
        super().__init__(recorder.WINDOW_TITLE, parent)          # :50, super("Recorder")

        # `:55-59` and `:111-112`, the statics — next door, because they are next door's.
        # The sink is `self`, whose `append`/`get_text` are below.
        recorder.opened(self, self)

        # -- the north panel, :60-87 ---------------------------------------
        panel = QWidget(self)                                    # :60
        row = QHBoxLayout(panel)                                 # :60, FlowLayout(LEFT, 0, 0)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)                                        # :60, the two zeros
        row.addWidget(self._label("  Record:", panel))           # :61

        self.mode = QComboBox(panel)                             # :62
        self.mode.setAccessibleName("Recorder language mode")
        self.mode.addItems(list(recorder.MODES))                 # :63-64
        # `:66-68` — `Prefs.get("recorder.mode", modes[MACRO])` with ij1's `Plugin`
        # migration, which is `recorder.stored_mode` so a test can ask the question without
        # a window. `prefs.get_string` and not `prefs.get`: the latter takes a registered
        # `Key` and this one is a plain string by `ij1/recorder.py`'s own ruling, which the
        # `prefs.set` absence below is the other half of.
        self.mode.setCurrentText(
            recorder.stored_mode(prefs.get_string(recorder.MODE_KEY)))
        self.mode.setFont(ij_font(imagej.UI_FONT_SIZE))
        row.addWidget(self.mode)                                 # :69

        row.addWidget(self._label("  Name:", panel))             # :70
        self.file_name = QLineEdit(recorder.DEFAULT_NAME, panel)     # :71
        self.file_name.setAccessibleName("Recorded file name")
        self.file_name.setFont(ij_font(imagej.UI_FONT_SIZE))
        # `:71`'s `new TextField(defaultName, 15)` — fifteen columns of the peer's own
        # character width, `ui/line_width_adjuster.py`'s arithmetic for the same AWT idiom.
        self.file_name.setMinimumWidth(
            15 * self.file_name.fontMetrics().horizontalAdvance("0"))
        self._set_file_name()                                    # :72
        # **After `setFileName`, which is ij1's order and is not cosmetic**: `:72` is what
        # first sets `scriptMode` from the `Choice`, so a recorder opened with a stored
        # preference of `Python` is in script mode before its first command. `:58` set it
        # false and this line is allowed to set it back.
        self.mode.currentTextChanged.connect(self._item_state_changed)   # :65
        row.addWidget(self.file_name)                            # :73
        row.addWidget(self._label("  ", panel))                  # :74

        self.buttons = {}
        for label in recorder.BUTTONS:                           # :75-87
            button = QPushButton(label, panel)
            button.setFont(ij_font(imagej.UI_FONT_SIZE))
            # `:76`, `:81`, `:86` — one `ActionListener` for all three, told apart by
            # `e.getSource()` (`:884-891`). The label is the identity because
            # `recorder.BUTTONS` is the tuple both sides index, and because AWT's
            # `getActionCommand()` for a `Button` *is* its label.
            button.clicked.connect(
                lambda _checked, name=label: self.action_performed(name))
            self.buttons[label] = button
            row.addWidget(button)                                # :77, :82, :87
            # `:78-79` and `:83-84` add a one-space `Label` between the buttons on every
            # platform but macOS. ADR 0001's arm is Windows, so both are added.
            if label != recorder.BUTTONS[-1]:
                row.addWidget(self._label(" ", panel))

        # -- the centre, :89-92 --------------------------------------------
        self.text_area = QPlainTextEdit(self)                    # :89
        self.text_area.setAccessibleName("Recorded commands")
        self.text_area.setLineWrapMode(QPlainTextEdit.WidgetWidth)   # :89, the 4th argument
        self.text_area.setFont(ij_font(recorder.TEXT_AREA_FONT[1],
                                       ij1_fonts.MONO_FONT_FAMILIES))        # :90
        # `:91`'s `if (IJ.isLinux()) textArea.setBackground(Color.white)` is ADR 0001's
        # Windows arm, so there is nothing to set.
        # `:93-104`'s `KeyAdapter` runs `runCode()` on Ctrl+R, bound below via `QShortcut`.

        # -- Layer-B export bar (non-intrusive; leaves IJ1 `mode` & `buttons` intact) --
        export_panel = QWidget(self)
        export_row = QHBoxLayout(export_panel)
        export_row.setContentsMargins(0, 0, 0, 0)
        export_row.setSpacing(4)
        export_row.addWidget(self._label("  Export:", export_panel))
        self.export_buttons = {}
        for label in EXPORT_BUTTONS:
            button = QPushButton(label, export_panel)
            button.setFont(ij_font(imagej.UI_FONT_SIZE))
            button.clicked.connect(
                lambda _checked=False, name=label: self.action_performed(name)
            )
            self.export_buttons[label] = button
            export_row.addWidget(button)
        export_row.addStretch(1)
        self.last_exported = None
        self.last_export_editor = None

        layout = QVBoxLayout(self)                               # :60, BorderLayout
        layout.addWidget(panel)                                  # :88, add("North", panel)
        layout.addWidget(self.text_area)                         # :92, add("Center", ...)
        layout.addWidget(export_panel)

        self._run_shortcut = QShortcut(QKeySequence("Ctrl+R"), self)   # :93-104
        self._run_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._run_shortcut.activated.connect(self._run_code)

        # `:105`'s `GUI.scale(this)` is ADR 0001's 1.0 scale, so it is the identity.
        self._pack()                                             # :106
        self._center()                                           # :107
        IJ.register(recorder.Recorder)                           # :110
        # `:108-109`'s `if (showFrame) show()` is `ui/main_window._build_plug_in_frame`.

    def _label(self, text, parent):
        """`new Label(s)`, Recorder.java:61, :70, :74, :79, :84.

        Five of them and three carry nothing but spaces, which is AWT's way of putting a gap
        in a `FlowLayout` whose own gaps are zero (`:60`). Transcribed as labels rather than
        as Qt spacing, because the two are different widths and the window's width is their
        sum.
        """
        label = QLabel(text, parent)
        label.setFont(ij_font(imagej.UI_FONT_SIZE))
        return label

    # -- geometry, :106-107 ------------------------------------------------
    def _pack(self):
        """`pack()`, Recorder.java:106 — over AWT's character grid, not Qt's content hint.

        `ui/fitter.py._pack`'s reasoning applies unchanged and its last paragraph applies
        more sharply: a `java.awt.TextArea` is sized from its `(rows, columns)` and ignores
        its content, so a window packed around a `QPlainTextEdit`'s `sizeHint` would be the
        size of the *empty* string rather than of fifteen rows by eighty columns.

        `generic_dialog.text_area_size` is again the function **not** to call: its tables are
        keyed on a pixel size and were swept for `SansSerif`, this area is `Monospaced 12`
        (`:90`), and `docs/wayfinder/awt-peer-metrics.tsv` has no Monospaced row. So the
        per-character width and row height are Qt's for the font this area actually has,
        inside AWT's formula and its measured `+20` pad, and this frame's size is a
        scaffolding figure like every other pixel in this file. The gap is one sweep of
        `tools/awt_dialog_peers.js`, which is the same sentence `ui/fitter.py` leaves.

        `setResizable` is never called (`Recorder.java` has no such statement), so this
        window stays user-resizable and there is no `setFixedSize` below the `adjustSize`.
        """
        from pyfiji.ij1.generic_dialog import PEER_TEXTAREA_PAD

        metrics = self.text_area.fontMetrics()
        self.text_area.setMinimumSize(
            recorder.TEXT_AREA_COLUMNS * metrics.horizontalAdvance("0") + PEER_TEXTAREA_PAD,
            recorder.TEXT_AREA_ROWS * metrics.height() + PEER_TEXTAREA_PAD)
        self.adjustSize()                                        # :106

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, Recorder.java:107.

        **Unconditional**, `ui/fitter._center`'s shape: no `Prefs.getLocation` above it and
        no location saved by `close` (`:989-995` writes no preference), which is why
        `command-effects.tsv:380` has no `prefs` term. `ij1/recorder.py`'s cell paragraph is
        where that reading is written down.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- the sink, :33 and :89 ---------------------------------------------
    def append(self, text):
        """`textArea.append(String)`, the statement every writer in `ij1/recorder.py` ends in.

        **Not `appendPlainText`**, which appends a *paragraph* and would double the newline
        every recorded line already carries; see the module docstring. Moving the cursor to
        the end and inserting is `java.awt.TextArea.append`'s own semantics, including the
        part where it does not scroll and does not move the user's selection — ij1 relies on
        the second of those in `runCode` (`:930-954`), which reads a selection the recorder
        has been appending to all along.
        """
        cursor = self.text_area.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text)

    def get_text(self):
        """`textArea.getText()`, Recorder.java:793, :937, :998.

        `toPlainText()` and not `toHtml()`, which is the whole reason this is a
        `QPlainTextEdit`. `recorder.get_text()` is the gated reader — it answers `""` when
        recording is disabled (`:998`) — and this one is the widget.
        """
        return self.text_area.toPlainText()

    def selected_mode(self):
        """`mode.getSelectedItem()`, Recorder.java:468, :800-802, :899.

        `recorder.java_mode()` is the one caller in `ij1/`, and it reads the live `Choice`
        rather than `script_output` because *BeanShell or Java* is a different question from
        *not Macro*.
        """
        return self.mode.currentText()

    # -- the listeners, :884-896 -------------------------------------------
    def _item_state_changed(self, _text):
        """itemStateChanged, Recorder.java:893-896.

        Two statements and **the second is a named absence**: re-derive the file name (which
        is what sets `scriptMode`), then `Prefs.set("recorder.mode", …)`. The write is not
        here because `prefs.set` takes a registered `Key` and `recorder.MODE_KEY` is a plain
        string — `ij1/recorder.py`'s own ruling, that a preference no PyFiji code path reads
        joins that registry when a ticket audits it there, and this ticket reads it without
        writing it. So a language picked here is in force for the session and forgotten at
        exit, where ij1 remembers it.

        That divergence costs this row nothing it could have been graded on: the reference
        never picked a language, which is why `command-effects.tsv:380` has no `prefs` term
        at all, and it is the one path in this window with no committed cell behind it.
        """
        self._set_file_name()                                    # :894
        # :895 — Prefs.set(MODE_KEY, mode.getSelectedItem()); see above.

    def _set_file_name(self):
        """setFileName, Recorder.java:898-913 — the widget half; the statics are next door."""
        self.file_name.setText(recorder.set_file_name(self.mode.currentText()))

    def action_performed(self, name):
        """actionPerformed, Recorder.java:884-891 — the three buttons, by label.

        **All three work in `Macro` mode**, which is not what this ticket's first draft said:
        `recorder.BUTTON_GAPS`' own comment records that the reading #320 left — *Create*
        wants the Script Editor, *Run* wants an interpreter — had been stale since #495 and
        #578 respectively, and survived only because nothing had pressed either button. What
        still raises is reached by picking a language from the `Choice`, and it raises out of
        `ij1/` where the dispatch is, not here.
        """
        if name == "Create":                                     # :885-886
            self._create_macro()
        elif name == "Run":                                      # :887-888
            self._run_code()
        elif name == EXPORT_FIJERA_PYTHON:
            self.export_fijera_python()
        elif name == EXPORT_PIPELINE_YAML:
            self.export_pipeline_yaml()
        else:                                                    # :889-890
            recorder.show_help()

    # -- Layer-B export helpers (lazy `pyfiji.ext.scripting` calls; ADR 0023) --
    def to_fijera_python(self, macro_code: str | None = None) -> str:
        """Translate recorded macro text to `fijera.api` Python via `pyfiji.ext.scripting`."""
        from pyfiji.ext import scripting

        code = self.text_area.toPlainText() if macro_code is None else macro_code
        return scripting.macro_to_python(code)

    def to_pipeline_yaml(self, macro_code: str | None = None) -> str:
        """Translate recorded macro text to `--pipeline` YAML via `pyfiji.ext.scripting`."""
        from pyfiji.ext import scripting

        code = self.text_area.toPlainText() if macro_code is None else macro_code
        converter = getattr(scripting, "macro_to_pipeline_yaml", None)
        if callable(converter):
            return str(converter(code))
        stem = _export_file_name(self.file_name.text(), "").rstrip(".")
        return _fallback_macro_to_pipeline_yaml(code, name=stem or "recorded_macro")

    def _open_exported_in_editor(self, out_name: str, content: str):
        """Open exported text in an Editor when `ij1.editor.show_listener` is wired."""
        from pyfiji.ij1 import editor as ij1_editor

        self.last_exported = (out_name, content)
        self.last_export_editor = None
        if ij1_editor.show_listener is None:
            return None
        ed = ij1_editor.open_editor(24, 80, 0, ij1_editor.get_options(out_name))
        ed.create_macro(out_name, content)
        self.last_export_editor = ed
        return ed

    def export_fijera_python(self) -> tuple[str, str] | None:
        """Export recorded commands as `fijera.api` Python code (opening Editor if wired)."""
        text = self.text_area.toPlainText()
        if not text.strip():
            IJ.error("Recorder", recorder.NOTHING_RECORDED)
            return None
        py_code = self.to_fijera_python(text)
        out_name = _export_file_name(self.file_name.text(), ".py")
        self._open_exported_in_editor(out_name, py_code)
        return out_name, py_code

    def export_pipeline_yaml(self) -> tuple[str, str] | None:
        """Export recorded commands as a `--pipeline` YAML spec (opening Editor if wired)."""
        text = self.text_area.toPlainText()
        if not text.strip():
            IJ.error("Recorder", recorder.NOTHING_RECORDED)
            return None
        yaml_text = self.to_pipeline_yaml(text)
        out_name = _export_file_name(self.file_name.text(), ".yaml")
        self._open_exported_in_editor(out_name, yaml_text)
        return out_name, yaml_text

    def _create_macro(self):
        """`createMacro`'s widget half, Recorder.java:793, :798-799, :839.

        Four widget reads and one `Editor`; everything between them is next door. The
        `Editor` is built through `ij1/editor.py`'s own `show_listener` seam rather than
        constructed here, so a test that has not installed one gets that seam's error rather
        than a half-made window.
        """
        from pyfiji.ij1 import editor as ij1_editor

        made = recorder.create_macro(self.text_area.toPlainText(),      # :793
                                     self.file_name.text(),             # :798
                                     self.mode.currentText())
        if made is None:
            return
        name, text = made
        # `:799`, `new Editor(name)` — which is `Editor(24, 80, 0, getOptions(name))`
        # (`Editor.java:129-131`), so the **name decides the menu bar**: `getOptions` turns a
        # `.ijm` into `MENU_BAR|RUN_BAR` and a `.txt` into `MENU_BAR` alone. Spelled out
        # rather than hidden behind a one-argument helper, because the name passed here is
        # the one `create_macro` just rewrote and the rewrite is what chooses the bar.
        ed = ij1_editor.open_editor(24, 80, 0, ij1_editor.get_options(name))
        ed.create_macro(name, text)                                  # :839

    def _run_code(self):
        """`runCode`'s widget half, Recorder.java:927-957.

        The selection arithmetic is `recorder.selection_to_run` and the two widget calls it
        is wrapped in are here: the caret positions go out and, when ij1 widens a collapsed
        caret to its line, the widened selection is written **back** into the area
        (`:952-953`) so the user can see what ran. That write-back is the one part of this
        method that is not arithmetic, and dropping it would make a Ctrl+R look like it did
        nothing.
        """
        from pyfiji.ij1.interpreter import MacroCanceled, MacroError

        text = self.text_area.toPlainText()
        cursor = self.text_area.textCursor()
        span = recorder.selection_to_run(text, cursor.selectionStart(),
                                         cursor.selectionEnd())      # :930-954
        if span is None:
            IJ.error("Run", recorder.NOTHING_SELECTED)               # :933
            return
        start, end = span
        cursor.setPosition(start)                                    # :952
        cursor.setPosition(end, cursor.MoveMode.KeepAnchor)          # :953
        self.text_area.setTextCursor(cursor)
        try:
            recorder.run_code(text[start:end], self.file_name.text())    # :955-965
        except MacroError as exc:
            IJ.error("Macro Error", exc.detail())
            return
        except MacroCanceled:
            return

    # -- PlugInFrame's two overrides ---------------------------------------
    def close(self):
        """close, Recorder.java:989-995.

        `super.close()` first (`:990`) — `PlugInFrame.close` hides and deregisters — and then
        the four statics, next door. The order matters for the cell: the window leaves
        `WindowManager`'s list before `instance` is cleared, so a `get_non_image_titles()`
        taken from a close handler sees neither.
        """
        super().close()                                          # :990
        recorder.closed()                                        # :991-994

    def window_activated(self):
        """windowActivated, Recorder.java:1025-1027 — **the one method that overrides.**

        `PlugInFrame.windowActivated` is the same statement, so this override changes nothing
        and ij1 writes it anyway; `ij1/recorder.py`'s docstring records that it is the only
        one, because a reader comparing this class to `frame_commands` would otherwise read
        the override list as identical.
        """
        WindowManager.set_window(self)                           # :1026
