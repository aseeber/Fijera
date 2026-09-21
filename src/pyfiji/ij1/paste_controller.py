"""TRANSCRIPTION — ij/plugin/frame/PasteController.java, `Edit ▸ Paste Control...`.

85 lines, one row, and **the whole class fits above the window it draws**: a `Label`, a
14-item `Choice`, one assignment to `ij.gui.Roi`'s paste-mode static, and a listener that
maps the `Choice`'s index onto a `ij.process.Blitter` constant.
[#330](https://github.com/aseeber/PyFiji/issues/330) builds it on
`ui/plug_in_frame.PlugInFrame`, the mechanism [#406](https://github.com/aseeber/PyFiji/issues/406)
landed, and it is the **second** row in the tree to run on that frame. Findings:
`docs/wayfinder/non-image-windows.md` §Addendum, #330.

    Edit ▸ Paste Control...      ij.plugin.frame.PasteController     Menus.java:146

**The row is in `Menus.addMenuBar` and not in `IJ_Props.txt`.** `menus.py:3238` transcribes
`:146`'s `addPlugInItem(edit, "Paste Control...", "ij.plugin.frame.PasteController", 0,
false)`, so there is no props key to cite and no shortcut to lose — which is why `MENU_ROWS`
below carries a bare `""` argument and `command-inventory.tsv:210` has an empty `props_key`.
`command-inventory.tsv:1271` is the same label on the image popup, which is
`Menus.addPopupMenu`'s copy of the Edit block and not a second row.

WHAT THE COMMITTED CELL SAYS, AND IT IS THE NARROWEST ONE A WINDOW CAN PRODUCE
=============================================================================
`command-effects.tsv:96`, identical on both specimens (96 ms and 94 ms, `OK`):

    after_a = after_b = wins=Results|Paste Control
    obs_a   = obs_b   = wins=Results>Results|Paste Control

One window gained, titled `Paste Control`, appended after the one already there. No
preference moved, nothing was logged, no pixel key changed — which is exactly `Line Width... `'s
cell one menu away (`:162`), and the reason both are gradeable at tier 1 is the same:
`wins=` is `WindowManager.getNonImageTitles()` joined by `|` (`WindowManager.java:219-230`),
an instrument that never took a screenshot. `ij1/window_manager.get_non_image_titles` is the
method the recording was made with.

**And the cell is silent about the one thing this class does to the model.** `:46`'s
`Roi.setPasteMode(Blitter.COPY)` writes a static no observable key in
`tools/command_effects.js` reads, so the reference cannot distinguish this row from one that
only drew a window. That is not a gap in the reference — it is what makes §THE ONE MODEL
STATEMENT below a reading rather than a measurement, and it is stated so nobody quotes the
green cell as evidence the static moved.

THE ONE MODEL STATEMENT IS DEAD ON THE FIRST OPEN AND LIVE ON EVERY LATER ONE
============================================================================
`:46` is `Roi.setPasteMode(Blitter.COPY)` and `Roi.java:72` is
`protected static int pasteMode = Blitter.COPY`. So on a fresh session the argument equals
the field, `Roi.setPasteMode`'s first statement is `if (transferMode==pasteMode) return;`
(`Roi.java:2163`), and the call does **nothing at all** — no assignment and no
`updateAndDraw`. It becomes a real write the moment a user has picked *Blend*, closed the
window and opened it again, because `close()` (`:80-83`) nulls `instance` and the
constructor runs whole a second time.

Two consequences, and the second is the one worth writing down:

* **A second click while the window is up does not reset the mode.** `:18-21` returns before
  `:46`, so *Blend* survives a click on a row whose window is already open, and does not
  survive closing it. One statement, two behaviours, decided by a guard fourteen lines
  above it.
* **The row's only model effect is invisible to its own cell**, so `reset_paste_mode` below
  is asserted directly by `tests/test_paste_controller.py` rather than through the reference.

WHAT IS NOT TRANSCRIBED
=======================
* **`Recorder.record("setPasteMode", …)`** (`:75-76`), behind `IJ.recording()`.
  `ij1/generic_dialog.py` rules the whole `Recorder` family out; named here because this is
  one of the sites that makes a *menu-less* action recordable, the way
  `ui/plug_in_frame.closeEvent` is for closing a window.
* **`GUI.scale(this)`** (`:48`). `ij1/gui.py` declines it: `Prefs.getGuiScale()` is 1 on the
  team's install (ADR 0001), so every `(int)(n*guiScale)` is `n`. Same ruling as
  `ij1/lut_viewer.py` and `ij1/memory_monitor.py`.
* **`Prefs`' location family**, which this class does not use at all — unlike
  `LineWidthAdjuster`, it declares no `LOC_KEY` and its `close()` saves nothing. So the
  absence `ij1/line_width_adjuster.py` has to excuse costs this row not even an excuse:
  `:80-83` is `super.close()` and one assignment.
* **`Roi.getPasteMode()`**, the *instance* method (`Roi.java:2293-2298`). It answers
  `NOT_PASTING` unless the selection is holding a clipboard, and PyFiji has no `Edit ▸ Paste`
  to give it one — `ij1/image_plus.trim_processor` already names that absence from the other
  side. The **static** `getCurrentPasteMode` is transcribed (`ij1/roi.py`), which is the half
  this row needs.
"""
from __future__ import annotations

from pyfiji.ij1 import blitter, roi as roi_module, window_manager

#: `:17`'s `super("Paste Control")` — and it is what `command-effects.tsv:96` quotes in
#: `wins=`. **Not the row's label**, which carries an ellipsis the title does not;
#: `line_width_adjuster.WINDOW_TITLE` draws the same distinction one menu away.
WINDOW_TITLE = "Paste Control"

#: `:27`'s `add(new Label(" Transfer Mode:"))` — **leading space, ij1's own**, and the whole
#: of the window's text. A `FlowLayout` gives a `Label` no inset, so the space is the gap
#: between the window edge and the word, done in the string rather than in the layout.
TRANSFER_MODE_LABEL = " Transfer Mode:"

#: The `Choice`'s fourteen items (`:29-42`) paired with the `Blitter` constant each one
#: selects (`:58-73`), in the `Choice`'s own order — **which is the join ij1 makes by index
#: and nothing in ij1 checks.**
#:
#: `addItem` builds one table and `itemStateChanged`'s `switch (index)` is another; they are
#: kept in step by the two blocks being adjacent and by nothing else, so an item inserted in
#: one and not the other silently re-maps every mode below it. Written here as one table for
#: `contrast_adjuster.MENU_GAPS`' reason — *a table whose keys are another table's keys is
#: one table, and writing it twice is how the second copy goes stale* — and the two citations
#: are kept so a reader can check the pairing against ij1 rather than against this file.
#:
#: **Three of the fourteen names are not their constant's name**, which is why the pairing
#: has to be read rather than inferred: *Blend* is `Blitter.AVERAGE`, *Transparent-white* is
#: `COPY_TRANSPARENT` and *Transparent-zero* is `COPY_ZERO_TRANSPARENT`.
#:
#: **And this window is the one door to `Blitter.COPY_TRANSPARENT` in the whole menu.**
#: `blitter.MODES_NOT_REACHED` records `COPY_INVERTED` and `COPY_TRANSPARENT` as the two
#: `ImageCalculator.getBlitterMode` never returns; item 3 here returns one of them. So the
#: pair is *not reached by `Image ▸ Calculator...`* rather than *not reachable*, and
#: `COPY_INVERTED` is the one of the fifteen with no menu door at all.
TRANSFER_MODES = (
    ("Copy", blitter.COPY),                          # :29, :59
    ("Blend", blitter.AVERAGE),                      # :30, :60
    ("Difference", blitter.DIFFERENCE),              # :31, :61
    ("Transparent-white", blitter.COPY_TRANSPARENT),  # :32, :62
    ("Transparent-zero", blitter.COPY_ZERO_TRANSPARENT),  # :33, :63
    ("AND", blitter.AND),                            # :34, :64
    ("OR", blitter.OR),                              # :35, :65
    ("XOR", blitter.XOR),                            # :36, :66
    ("Add", blitter.ADD),                            # :37, :67
    ("Subtract", blitter.SUBTRACT),                  # :38, :68
    ("Multiply", blitter.MULTIPLY),                  # :39, :69
    ("Divide", blitter.DIVIDE),                      # :40, :70
    ("Min", blitter.MIN),                            # :41, :71
    ("Max", blitter.MAX),                            # :42, :72
)

#: `:43`'s `pasteMode.select("Copy")` — the item the window opens on, named rather than taken
#: as `TRANSFER_MODES[0]` because ij1 selects it **by string** and a reordering of the items
#: would move the index and not this.
#:
#: It is the widget half of §THE ONE MODEL STATEMENT, and the two halves agree by
#: construction rather than by reading: `:43` puts the `Choice` on *Copy* and `:46` puts the
#: static on `Blitter.COPY` three statements later, so a window that opens over a session
#: whose mode is *Blend* shows *Copy* **and** has made it true. The widget is never seeded
#: from `Roi.getCurrentPasteMode()` at all — which is why a user who sets *Blend*, closes the
#: window and reopens it finds the mode silently back at *Copy*.
INITIAL_ITEM = "Copy"

#: `:14`, `private static Frame instance` — **held opaquely, never called into**, exactly as
#: `line_width_adjuster.instance` is, and a module global for its reason: `Executer` builds a
#: fresh object per click, so a class attribute would be shadowed by whichever instance wrote
#: it last.
#:
#: **Cleared by `closed()` below**, which is `:82`. Without that clearing a click after the
#: user shut the window would raise a hidden widget and the row would go silent — ADR 0018
#: §3's refusal, and #321's bug on `Find Commands...`.
instance = None

#: What `ui/` installs so this class can open its window — the same seam as
#: `line_width_adjuster.show_listener`, installed by `ui/main_window.MainWindow.__init__`.
#: Called with no arguments and **returns the window**, which becomes `instance` above;
#: `Menus.java:146` passes no argument, so there is no initial state a click can carry.
show_listener = None


def reset_paste_mode():
    """`:46`, `Roi.setPasteMode(Blitter.COPY)` — the constructor's one statement about the
    model, and **the only one of this class's statements the row's cell cannot see.**

    A function rather than a literal at the call site because the reading in the module
    docstring lives on it: the argument equals `Roi.java:72`'s initial value, so
    `roi.set_paste_mode`'s `if (transferMode==pasteMode) return;` (`Roi.java:2163`) makes this
    a **no-op on the first open of the window in a session** and a real write on every open
    after a user has changed the mode. Two behaviours from one statement, and the guard that
    decides between them is in another class.

    It sits **below** the widgets in ij1 (`:27-45` build them, `:46` is this) and below the
    singleton return at `:18-21`, so `ui/paste_controller.PasteControllerWindow.__init__`
    makes the call at the same point in the same order. Placed in `ij1/` because the statement
    is about `ij.gui.Roi` and not about a widget — `line_width_adjuster.apply_width` is the
    same split one row over.
    """
    roi_module.set_paste_mode(blitter.COPY)                        # :46


def item_state_changed(index):
    """`itemStateChanged(ItemEvent)`, PasteController.java:55-78 — the fourteen-way switch.

        int index = pasteMode.getSelectedIndex();          // :56
        int mode = Blitter.COPY;                           // :57
        switch (index) { case 0: mode = Blitter.COPY; ... case 13: mode = Blitter.MAX; }
        Roi.setPasteMode(mode);                            // :74
        if (IJ.recording())                                // :75
            Recorder.record("setPasteMode", pasteMode.getSelectedItem());
        ImagePlus imp = WindowManager.getCurrentImage();   // :77

    Takes the index rather than reading a widget, which is the seam
    `line_width_adjuster.item_state_changed` uses: the `Choice` is in `ui/` and the decision
    is here. Returns the mode it wrote, so the pairing in `TRANSFER_MODES` is assertable
    without reading a module global — ij1 puts the same value in a local and drops it.

    **`:57`'s `int mode = Blitter.COPY` is a default no input reaches**, because the `Choice`
    has exactly fourteen items and `getSelectedIndex` cannot answer outside them. Transcribed
    as the `COPY` fallback below rather than as a `KeyError`, because that is what ij1 does
    with an index it does not recognise and because the day a fifteenth item is added it is
    the arm that runs.

    **`:77` is a dead local.** ij1 fetches the front image into `imp` and the method ends.
    The redraw a reader would expect it to be for happens one line earlier and inside
    `Roi.setPasteMode`, which fetches the front image again (`Roi.java:2165-2167`) — so the
    statement is vestigial rather than load-bearing, and it is named here for
    `blitter._region`'s reason: *"named here so a reader of the Java does not go looking for
    the use"*.
    """
    mode = blitter.COPY                                            # :57
    if 0 <= index < len(TRANSFER_MODES):                           # :58-73
        mode = TRANSFER_MODES[index][1]
    roi_module.set_paste_mode(mode)                                # :74
    # `:75-76` — `Recorder.record("setPasteMode", ...)`. See the module docstring.
    # `:77` — `ImagePlus imp = WindowManager.getCurrentImage();`, a dead local.
    return mode


def closed():
    """The statics half of `close()`, PasteController.java:80-83.

        public void close() {
            super.close();
            instance = null;
        }

    Two statements and no third: `super.close()` is `ui/plug_in_frame.PlugInFrame.close` —
    hide plus `WindowManager.removeWindow` — and `:82` is the one that outlives the window.
    `line_width_adjuster.closed` has the same body and three named absences beside it
    (`Prefs.saveLocation`, the `Recorder` bracket, the worker's `done`/`notify`); this class
    has none of them, which is the whole difference between the two `PlugInFrame` rows this
    port now runs.

    It is also what makes `:46` reachable a second time — see `reset_paste_mode`.
    """
    global instance

    instance = None                                                # :82


class PasteController:
    """PasteController, PasteController.java:10-85. A `PlugInFrame`, one row, and the smallest
    complete one in the menu: fourteen `Choice` items over a single static.

    `extends PlugInFrame implements PlugIn, ItemListener` (`:10`), so the constructor is the
    command and `PlugInFrame.run(String)` is empty (`PlugInFrame.java:27-28`). A `run` method
    rather than an `__init__` for `line_width_adjuster.LineWidthAdjuster.run`'s reason: it is
    the door `executer` opens.
    """

    def run(self, arg):
        """The constructor, PasteController.java:16-53, entered as `Executer` enters it.

            public PasteController() {
                super("Paste Control");                       // :17
                if (instance!=null) {                         // :18
                    WindowManager.toFront(instance);          // :19
                    return;                                   // :20
                }
                WindowManager.addWindow(this);                // :22
                instance = this;                              // :23
                IJ.register(PasteController.class);           // :24
                ... the layout, the Label, the Choice ...     // :25-45
                Roi.setPasteMode(Blitter.COPY);               // :46
                GUI.scale; pack; centerOnImageJScreen; setResizable(false); show();  // :48-52
            }

        `arg` is never read; `Menus.java:146` registers a bare class name, so it is `""`.

        **The instance test happens after the frame in ij1 and before it here**, which is
        `ij1/line_width_adjuster.run`'s divergence word for word: `:17`'s `super(...)` builds
        a whole `java.awt.Frame` that `:18-21` then abandons unshown and unregistered. The
        divergence is checkable rather than arguable — the abandoned frame is never `show()`n,
        never reaches `WindowManager.addWindow` and never gets a title on screen, and
        `command-effects.tsv` drives each row once per specimen, so no cell distinguishes the
        two orders.

        `IJ.register` (`:24`) **is** made and it is made in `ui/`, between `:22`'s
        `WindowManager.addWindow` and the layout — ij1's own order, kept rather than pulled up
        here, because a call placed on this side would have to run either before `:22` or
        after `:46` and there is no third position. It is the **second** row in this port to
        reach `IJ.register`; `ij.IJ.register`'s docstring said `Add Specified Noise...` was
        the only one until this ticket. The list it appends to is a count `ij.IJ.registered`
        reports, because PyFiji has no `PluginClassLoader` for a rescan to reset.
        """
        global instance

        # `:17` — `super("Paste Control")` is `ui/plug_in_frame.PlugInFrame.__init__`, made by
        # the listener below rather than here; see the docstring on the reordering.
        if instance is not None:                                   # :18
            window_manager.to_front(instance)                      # :19
            return                                                 # :20
        if show_listener is None:
            raise RuntimeError(
                "PasteController.run has no way to open a window: "
                "paste_controller.show_listener is unset. Install ui/main_window "
                "(the application does) or build a PasteControllerWindow directly "
                "(a test does).")
        # `:22`, `:24-52` — `WindowManager.addWindow(this)`, `IJ.register`, the `FlowLayout`,
        # the `Label`, the fourteen-item `Choice`, `:46`'s `reset_paste_mode()`, `pack`, the
        # centring and `show()`, all of which the window does for itself. `:23`'s
        # `instance = this` is the assignment below: ij1 stores the frame it *is*, and this
        # stores the frame the listener made.
        instance = show_listener()                                 # :22-52


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **No props key**: `Menus.java:146` hard-codes the row in
#: `addMenuBar`, so unlike `line_width_adjuster.MENU_ROWS` there is no `IJ_Props.txt` line to
#: cite and no trailing space to preserve.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of [#330](https://github.com/aseeber/PyFiji/issues/330).
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Paste Control...": "",                           # Menus.java:146
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = PasteController
