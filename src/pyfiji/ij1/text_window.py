"""TRANSCRIPTION — ij/text/TextWindow.java, the half of the window that is not drawn.

[#483](https://github.com/aseeber/PyFiji/issues/483). `ij.text.TextWindow` is the second
window class behind `command_survey`'s largest mechanism entry — `a non-image top-level
window`, 32 of the queue's 132 labels — after
[#406](https://github.com/aseeber/PyFiji/issues/406) built `ij.plugin.frame.PlugInFrame`.
This module is the class's **title, geometry and entry point**; `ui/text_window.py` is the
`QWidget` and `ij1/text_panel.py` is the table model it holds. Findings:
`docs/wayfinder/text-window.md`.

    Plugins ▸ Shortcuts ▸ List Shortcuts      ij.plugin.CommandLister("shortcuts")    runs

is the row #150's landing rule asks for, and §WHICH OF THE FIVE below is the argument for it
being the only one.

IT IS NOT A `PlugInFrame`, AND THREE STATEMENTS SAY SO
=======================================================
`TextWindow.java:17` is `extends Frame implements ActionListener, FocusListener,
ItemListener` — a `java.awt.Frame` directly, where `PlugInFrame.java:8` is the same base
class with `PlugIn` and `WindowListener` added. `docs/wayfinder/non-image-windows.md` §1
already recorded that this class is one of the seven under the entry's one name and is not a
subclass of the one #406 built. Three observable differences follow, and
`ui/text_window.py` carries all three rather than inheriting around them:

* **Activation has a title test.** `processWindowEvent:292` is
  `id==WINDOW_ACTIVATED && !"Log".equals(getTitle())`, so the **Log window is the one
  registered window in ij1 that does not become the front window when you click it**.
  `PlugInFrame.java:45-47` has no such guard. That is not a detail: `WindowManager.
  getFrontWindow` is what `TextWriter.saveText:18` reads, so `File ▸ Save As ▸ Text...` with
  the Log window in front saves the *previous* front window's text.
* **`focusGained` is empty** (`:407-408`) where `PlugInFrame.java:49-51` calls
  `WindowManager.setWindow`. Two AWT events, and this class answers one.
* **`close()` is fifteen lines against two** (`:308-340` against `PlugInFrame.java:38-43`),
  and four of its five arms are chosen on the window's **title**. §CLOSE IS A TITLE SWITCH.

CLOSE IS A TITLE SWITCH, AND THREE OF THE FOUR TITLES ARE NOT REACHABLE HERE
=============================================================================
`close(boolean showDialog)` dispatches on `getTitle()`:

    :315-322   "Results"   Analyzer.resetCounter(), IJ.setTextPanel(null), three Prefs writes
    :323-330   "Log"       two Prefs writes, IJ.setDebugMode(false), IJ.log("\\\\Closed"),
                           IJ.notifyEventListeners(LOG_WINDOW_CLOSED)
    :331-332   "Debug"     one Prefs write
    :333-335   else, when the panel holds a ResultsTable — saveContents(), which can refuse
    :337-339   dispose(), WindowManager.removeWindow(this), textPanel.flush()

Only the last two lines are unconditional. **PyFiji can reach exactly one of the four
arms** — the `else` at `:333`, and only with `rt` null, because no row in this port puts a
`ResultsTable` on a `TextPanel` yet. `Results`, `Log` and `Debug` are titles nothing here
constructs: `ResultsTable.show`'s window is still refused (`ij1/results_table.py:1179`),
`IJ.log` writes to `ui/main_window`'s own log and not to a `TextWindow`, and `Debug` needs
`IJ.setDebugMode`. So `ui/text_window.close` transcribes the switch in full and three of its
arms are dormant — declared rather than dropped, because the day `ResultsTable.show` lands
is the day all three wake at once.

`Prefs.getLocation` IS ABSENT, AND UNLIKE #406 IT COSTS THIS CLASS SOMETHING
============================================================================
`docs/wayfinder/non-image-windows.md` §8 recorded that `Prefs.getLocation` /
`Prefs.saveLocation` do not exist in this port and that *"it costs this row's cell nothing —
`docs/wayfinder/ij-prefs-fixture.txt` carries no `.line.loc` line"*.

**The fixture carries seven lines for this class.** `ij-prefs-fixture.txt:34,36,37,38,142,
143,144`:

    .debug.loc=289,147
    .log.height=250   .log.loc=158,96    .log.width=400
    .results.height=751   .results.loc=22,425   .results.width=1323

So on the team's install `create:123` takes its **first** arm for a window titled `Results`
or `Log` — `setSize(w,h)` and `setLocation(loc)` out of the preferences file — and never
reaches `GUI.centerOnImageJScreen` at `:129`. The `width` and `height` the constructor was
called with are discarded for those two titles, and `Debug` keeps its arguments but not its
position (`:118-121` sets `w`/`h` from the arguments and only the location from prefs).

That is the second reason `List Shortcuts` is the cheapest of the five (§WHICH OF THE FIVE):
`Keyboard Shortcuts` is **none of the three titles**, so `loc` stays null, `:123`'s
conjunction fails on its first term, and the `else` at `:126-130` is the arm ij1 itself took
on the desktop the reference was measured on. `remembered_geometry` below is where the
absence is written down, and it answers `None` for every title — which is right for
`Keyboard Shortcuts` and a **named divergence** for the other three.

WHICH OF THE FIVE, AND THE ANSWER IS IN THEIR OWN REFUSAL SENTENCES
====================================================================
Five labels name this class. #483's body nominates *"the cheapest"* and suggests `Threads`
or `Show Info...` because *"they build their text before the window"*. Three of the five had
already written down that the window is **not** all they wait on, in the sentence a click
shows the user:

    Threads         "paying it will not make this row faithful, because the text above it is
                     a java.lang.ThreadGroup tree and three of the four fields it prints per
                     thread are Python's while getPriority has no counterpart at all"
    Show Info...    "paying it will not make this row faithful, because the 360 lines that
                     build that text reach eight collaborators this package has not got"
    Text...         names TWO classes — ij.text.TextWindow at :19 and ij.plugin.frame.Editor
                     at :22 — and this ticket builds one of them
    Text File...    the window IS the whole of the row, but it is the FOURTH constructor
                     (:141-154), which opens a file through ij.io.OpenDialog and is not one
                     of the three this ticket builds
    List Shortcuts  "it is the whole of what this row waits on, because shortcut_lines()
                     below builds every line that window would draw and
                     docs/wayfinder/command-lister-reference.tsv grades all of them"

So the pick is not an estimate of cost, it is a reading of the five sentences: **one of them
says the window finishes the row and the other four say it does not.** `List Shortcuts` is
also the only one of the five whose *content* has a committed purpose-built reference, so
paying the window makes it green line by line rather than by its title alone.

`docs/wayfinder/non-image-windows.md` §1 predicted *"the entry will fall in groups of 8, 6,
3, 2, 2, 2 and 1 as each window class lands, and a fall of a different size means a sentence
was pointing at the wrong class."* **This class falls by one where its group is five, and no
sentence was pointing at the wrong class.** `tests/test_text_window.py` §6 is that
correction; `docs/wayfinder/text-window.md` §1 is the write-up.

WHAT IS NOT HERE
================
* **The menu bar** (`:156-207`) and the font family (`:218-228`, `:365-405`,
  `:381-399`'s three statics). `ui/text_window.py` is where the menu census lives and where
  the font is ruled on.
* **`openFile` / `load` and the fourth constructor** (`:141-154`, `:230-273`). The file
  arm, which is `Text File... `'s whole row. Not built, and `ij1/text_file_reader.py`'s
  sentence now names the constructor rather than the class.
* **`saveContents`** (`:346-363`), which is `close`'s one reachable conditional arm — a
  `YesNoCancelDialog` over `textPanel.getLineCount()` measurements. Its guard needs
  `textPanel.rt` non-null, which nothing here can produce; see §CLOSE IS A TITLE SWITCH.
* **`rename`** (`:342-344`), which delegates to `TextPanel.rename` — a command of its own.
* **`itemStateChanged`** (`:296-306`) and `saveSettings` (`:401-405`), the font menu's two
  writers, both of which end in `Prefs.set`.
"""
from __future__ import annotations

#: `:19-25` — the six preference keys `create` and `close` read and write, plus `:25`'s
#: debug location. Spelled as ij1 spells them, which is the form
#: `docs/wayfinder/ij-prefs-fixture.txt` records with a leading dot.
#:
#: **Declared and unread.** `ij1/prefs.py` has no `getLocation`/`saveLocation` pair and its
#: `Key` table has no entry for any of these, so nothing below looks one up. They are here
#: because `remembered_geometry` has to name what it cannot ask for, and because
#: `ij-prefs-fixture.txt` carries a measured value for seven of them — see the module
#: docstring.
LOC_KEY = "results.loc"                                          # :19
WIDTH_KEY = "results.width"                                      # :20
HEIGHT_KEY = "results.height"                                    # :21
LOG_LOC_KEY = "log.loc"                                          # :22
LOG_WIDTH_KEY = "log.width"                                      # :23
LOG_HEIGHT_KEY = "log.height"                                    # :24
DEBUG_LOC_KEY = "debug.loc"                                      # :25

#: `:26-27`, the two package-private font keys. `tw.font.size` is an **index into `SIZES`**
#: and not a point size, which is why `:31`'s default of 6 means 16 point.
FONT_SIZE_KEY = "tw.font.size"                                   # :26
FONT_ANTI_KEY = "tw.font.anti"                                   # :27

#: `:30` — `int[] sizes`. Fourteen point sizes, and the *Make Text Larger* / *Make Text
#: Smaller* items at `:181-182` step the index through them (`changeFontSize:365-379`).
SIZES = (9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 36, 48, 60, 72)

#: `:31` — `int fontSize = (int)Prefs.get(FONT_SIZE, 6)`, so the default is `SIZES[6]`, 16
#: point. The fixture carries no `.tw.font.size` line, so 6 is what Fiji uses on the team's
#: install too — which is the one of this class's preference reads whose absence costs
#: nothing, and the reason is that the default and the measured value agree.
DEFAULT_FONT_SIZE_INDEX = 6

#: `:98` and `:110`, `:114`, `:118` — the three titles this class special-cases, in the two
#: places it does it. `create` asks about them twice for two different purposes: `:98-104`
#: decides whether the window gets a *Results* menu, and `:110-122` decides which preference
#: triple holds its geometry. `Debug` is in the second list and not the first.
RESULTS_TITLE = "Results"                                        # :98, :110
LOG_TITLE = "Log"                                                # :114, :292
DEBUG_TITLE = "Debug"                                            # :118

#: `:99` — `title2.endsWith("(Results)")`, and `:101`'s `length()-9` is this string's length.
#: Spelled once so the suffix and the slice cannot drift.
RESULTS_SUFFIX = "(Results)"

#: `ij1/line_width_adjuster.show_listener`'s contract, installed by
#: `ui/main_window.MainWindow.__init__`: a callable the transcription layer reaches the
#: screen through, because `ij1/` may not import Qt (ADR 0002) and `Executer` runs a row on a
#: thread Qt forbids building widgets on (ADR 0009).
#:
#: **One listener for every caller**, unlike the per-module listeners `line_width_adjuster`
#: and `paste_controller` declare, because this window is not a row's window: five labels
#: build one and [#493](https://github.com/aseeber/PyFiji/issues/493) made `ResultsTable.show`
#: the sixth — twice, in fact, since its `"Results"` arm reaches here through
#: `IJ._show_results` and its other arm reaches here directly. The signature is
#: `(title, headings, lines, width, height) -> TextWindow`.
show_listener = None


def is_results_title(title):
    """`create`'s `:98-104` — **the test that can rename the window.**

        isResultsTable = title2.equals("Results");
        if (!isResultsTable && title2.endsWith("(Results)")) {
            isResultsTable = true;
            title2 = title2.substring(0, title2.length()-9);
            setTitle(title2);
            textPanel.title = title2;
        }

    Returns `(title, is_results_table)`. Three things worth separating:

    * **A window titled `Everything (Results)` is displayed as `Everything `** — with the
      space. `:101`'s `length()-9` counts `RESULTS_SUFFIX`'s nine characters and **not** the
      separator before it, so the stripped title keeps a trailing space that nothing anywhere
      trims. `ResultsTable.show:1117` builds the suffix as `windowTitle + "(Results)"` with no
      space of its own, so the space is whatever the caller's own title ended with — which for
      every ij1 caller is the one in `"Everything (Results)"`-shaped titles a user typed.
      This is measurable and it matters: `wins=` is `WindowManager.getNonImageTitles()`, so a
      committed cell for any row that goes through the suffix records a title with a trailing
      space in it. Transcribed as ij1 wrote it; `tests/test_text_window.py` §4 is the pin.
    * The suffix is a caller's way of asking for the Results *menu* without asking for the
      Results *title*, and the title a user sees and the title the registry reports are both
      the stripped one.
    * **`TextPanel(title)`'s own Results test happened four lines earlier and on the
      unstripped string** (`TextPanel.java:91`), so the panel's popup is built from
      `Everything (Results)` and its `title` field is then overwritten with `Everything ` at
      `:103`. Two tests, one string, one rewrite between them; `ij1/text_panel.py` records
      the first and this records the second.

    `TextWindow.java` asks this of `getTitle()` (`:97`) and not of the constructor's `title`
    argument, and the two are the same string because `super(title)` ran at `:57`. `create`'s
    *other* three title tests at `:110-118` use the **argument**, which is the unstripped
    one — so `Foo (Results)` is renamed for the screen and still looks up nothing in the
    preferences, while a window actually titled `Results` looks up `results.loc`. Recorded
    because the asymmetry is ij1's and is invisible unless both are read together.
    """
    if title == RESULTS_TITLE:                                   # :98
        return title, True
    if title.endswith(RESULTS_SUFFIX):                           # :99
        return title[:-len(RESULTS_SUFFIX)], True                # :100-103
    return title, False


def remembered_geometry(title):
    """`create`'s `:108-125` — **the arm this port cannot take, and the fixture proves it.**

        Point loc=null; int w=0, h=0;
        if (title.equals("Results"))    { loc=Prefs.getLocation(LOC_KEY);     w=...; h=...; }
        else if (title.equals("Log"))   { loc=Prefs.getLocation(LOG_LOC_KEY); w=...; h=...; }
        else if (title.equals("Debug")) { loc=Prefs.getLocation(DEBUG_LOC_KEY); w=width; h=height; }
        if (loc!=null && w>0 && h>0) { setSize(w,h); setLocation(loc); }

    Answers `None` for every title, which is the whole of this port's behaviour: `Prefs`
    here has no `getLocation` and no `Key` for any of the seven names above, so `loc` is null
    on every path and `:123`'s conjunction fails on its first term. See the module docstring
    for what that costs — nothing for `Keyboard Shortcuts` and the entire geometry of
    `Results` and `Log` on the team's install.

    Takes the **unstripped** title, which is `create`'s argument rather than `getTitle()`.
    `is_results_title` says why the two differ and when.

    Returns `None` rather than raising, because a caller that has to branch on *"is there a
    remembered geometry"* is exactly `create`'s `:123` and reproducing its shape is what lets
    `ui/text_window.py` transcribe the `if`/`else` instead of the `else` alone.

    **The non-`None` shape is `(w, h, (x, y))`** — `:124`'s `setSize(w, h)` then `:125`'s
    `setLocation(loc)`, in that order. Declared although nothing can produce it, because
    `ui/text_window._create` unpacks it and a contract stated only at the unpack site is one
    the day `Prefs.getLocation` lands has to guess at.
    """
    # `:110-122` — the three arms, each of which would read two or three of the keys
    # declared above. Nothing to read them with; see the docstring.
    del title
    return None                                                  # :108, loc stays null


def is_text_window(frame):
    """`frame instanceof TextWindow`, ResultsTable.java:1100 — as a protocol test.

    [#493](https://github.com/aseeber/PyFiji/issues/493). `ResultsTable.show`'s non-Results arm
    asks `WindowManager.getFrame(title)` for whatever is registered under a title and then asks
    whether it is one of *these*, because the registry holds every non-image window there is —
    a `PlugInFrame`, the command finder, a `TextWindow` — and only the third has a
    `getTextPanel()` to append into.

    **A bare `isinstance` would have to import `ui`**, and `ij1/` does not import `ui/`: that
    is the direction ADR 0009 fixes and `text_window.show_listener` exists to keep. So the test
    is the one this port already uses for a registered window — `window_manager.py` says the
    protocol is `get_title()` and `to_front()`, and this adds the third member the arm needs.

    **It is not a weaker test than ij1's.** `grep -rn "TextPanel getTextPanel" ij/` finds two
    declarations and only one of them is on a window: `TextWindow.java:255` and `IJ.java:730`,
    the second a static on a class no registry holds. So among *frames*, a `getTextPanel` is a
    `TextWindow` in both languages. What it admits that `instanceof` would not is a test
    double, which is the point: the suite builds `ui/text_window.TextWindow` directly and a
    listener returns it.
    """
    return callable(getattr(frame, "get_text_panel", None))


def open_window(title, headings, lines, width, height):
    """`new TextWindow(title, headings, ArrayList, width, height)`, TextWindow.java:73-80.

    The seam every caller in `ij1/` reaches the screen through, and the one
    `CommandLister.showList:83` takes. `lines` is a list of strings — ij1's `ArrayList`
    overload — and `ui/text_window.TextWindow` is what the listener builds.

    **Three of ij1's four constructors end in the same `create`** (`:62`, `:79`, and `:45`'s
    delegation to `:56`), so the only thing the overloads decide is how the panel is filled:
    `:61` appends a `String` through `TextPanel.append` and `:78` appends a list through
    `TextPanel.append(ArrayList)`. `ij1/text_panel.py` records that those two are not the
    same method — one splits on newlines and one does not. This function takes the list form
    because it is the one the row that lands here uses; a text form would be
    `open_window(title, headings, text.split("\\n"), ...)` and would be **wrong**, which is
    exactly why it is not offered.

    The `RuntimeError` is `paste_controller.run`'s, word for word in shape: a caller that
    reached a window with no way to open one is a wiring fault in the application, not a
    shortfall in the port, so it is not a `NotTranscribed`.
    """
    if show_listener is None:
        raise RuntimeError(
            "TextWindow has no way to open a window: "
            "text_window.show_listener is unset. Install ui/main_window "
            "(the application does) or build a TextWindow directly "
            "(a test does).")
    return show_listener(title, headings, lines, width, height)  # :73-80
