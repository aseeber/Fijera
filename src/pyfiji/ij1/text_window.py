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
* ~~**`openFile` / `load` and the fourth constructor**~~ — **built by
  [#528](https://github.com/aseeber/PyFiji/issues/528)**, which is the ticket that made
  `File ▸ Import ▸ Text File... ` run. §THE FOURTH CONSTRUCTOR IS NOT `create` below is the
  finding that came out of it.
* **`saveContents`** (`:346-363`), which is `close`'s one reachable conditional arm — a
  `YesNoCancelDialog` over `textPanel.getLineCount()` measurements, and `TextPanel.saveAs`
  behind it. The box has been built since
  [#620](https://github.com/aseeber/PyFiji/issues/620) and this item did not move, because
  its guard needs `textPanel.rt` non-null, which nothing here can produce: the arm is
  **unreachable** rather than unbuilt and a built widget changes nothing about that. See
  §CLOSE IS A TITLE SWITCH.
* ~~**`rename`** (`:342-344`)~~ — transcribed below alongside `get_new_title` (`TextPanel.java:642-708`).
* **`itemStateChanged`** (`:296-306`) and `saveSettings` (`:401-405`), the font menu's two
  writers, both of which end in `Prefs.set`.

THE FOURTH CONSTRUCTOR IS NOT `create`, AND THAT IS NINE STATEMENTS OF DIFFERENCE
=================================================================================
[#528](https://github.com/aseeber/PyFiji/issues/528). Three of ij1's four constructors end
in `create` (`:62`, `:79`, and `:45`'s delegation to `:56`) and **the fourth does not call it
at all**:

    public TextWindow(String path, int width, int height) {   :141
        super("");                                           :142
        enableEvents(AWTEvent.WINDOW_EVENT_MASK);            :143
        textPanel = new TextPanel();                         :144
        textPanel.addKeyListener(IJ.getInstance());          :145
        add("Center", textPanel);                            :146
        if (openFile(path)) {                                :147
            WindowManager.addWindow(this);                   :148
            setSize(width, height);                          :149
            show();                                          :150
            WindowManager.setWindow(this);                   :151
        } else
            dispose();                                       :153
    }

So a window opened from a text file gets **no menu bar** (`addMenuBar`, `:105`), **no font**
(`setFont`, `:106`), **no icon**, **no focus listener**, **no `(Results)` title fold**
(`:97-104`) and **no remembered geometry** (`:108-125`). `File ▸ Save As...` is on every other
`TextWindow` in ij1 and is not on this one — which is observable, and is the sharpest reading
this ticket found: the row one submenu away that writes a text window to a file cannot be
reached from the keyboard of the window this row opens.

Two more differences that are easy to read past:

* **`new TextPanel()` and not `new TextPanel(title)`** (`:144`), so the panel's own `Results`
  popup test (`TextPanel.java:91`) is made against `""` and `self.results_popup` is false by
  construction. `vData` is null until `load` appends, and the first `appendLine` repairs it
  with `setColumnHeadings("")` — one nameless column, which is what every line of the file
  lands in undivided.
* **`setSize` happens between `addWindow` and `setWindow`** (`:148-151`) where `create` sizes
  the window before registering it (`:107`, `:127`). Nothing reads the size in between, so the
  order is recorded rather than defended.

`openFile` RETURNS `true` ON A FILE IT COULD NOT READ
=====================================================
`:230-251` has three exits and only one of them is a failure:

    :234-235   name==null              false   — the chooser was cancelled; the window is disposed
    :243-246   the read threw          TRUE    — IJ.error(e.getMessage()), and the window stays
    :248-250   it read                 true    — textPanel.setTitle(name), setTitle(name)

So an unreadable file leaves an **empty window still titled `""`**, because `:248-249` are
below the `catch`. That is not a corner: `IJ.error(String)` is the one-argument overload
(`IJ.java:823-829`), which aborts the macro *after* the two-argument body has run, so a
driven row records both the error and a window — and the window's title is the empty string,
which `WindowManager.get_non_image_titles()` reports as one.

`load` CARRIES A COUNTER NOTHING READS
=======================================
`:266-273` is `int count=0;` and then a `while (true)` over `readLine()` that never touches
it. Transcribed as the absence it is rather than written: a local nothing increments is not a
field and has no observable, and `CONTEXT.md`'s twelfth caution asks for the statement to be
named. What the loop *does* decide is the line split, and that is `java.io.BufferedReader`'s
and not Python's — see `read_lines`.
"""
from __future__ import annotations

import locale
import pathlib

from pyfiji.ij1 import text_panel

#: `:19-25` — the six preference keys `create` and `close` read and write, plus `:25`'s
#: debug location. Spelled as ij1 spells them, which is the form
#: `docs/wayfinder/ij-prefs-fixture.txt` records with a leading dot.
#:
#: **Declared and unread.** Nothing below looks one up. They are here because
#: `remembered_geometry` has to name what it cannot ask for, and because
#: `ij-prefs-fixture.txt` carries a measured value for seven of them — see the module
#: docstring.
#:
#: **The first half of that reason went false at
#: [#657](https://github.com/aseeber/PyFiji/issues/657)**, which built
#: `Prefs.getLocation`/`saveLocation`; the second did not, because this port's `Key` table
#: still has no entry for any of these six and `remembered_geometry` still answers `None`.
#: Two absences were written as one sentence and only one of them was paid.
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

#: The seam for the **fourth** constructor, `(path, width, height) -> TextWindow | None`,
#: installed beside `show_listener` by `ui/main_window.MainWindow.__init__`.
#:
#: **A second listener and not a fifth argument on the first**, because the two constructors
#: do not build the same window: §THE FOURTH CONSTRUCTOR IS NOT `create` is nine statements of
#: difference, and the file one can answer `None` — `:153`'s `dispose()`, a cancelled chooser
#: — where `open_window` always returns a window. Folding them would hide both behind an
#: argument's presence, which is `open_dialog.with_default_dir`'s ruling for ij1's own
#: overloads.
file_show_listener = None

#: `:231` — the `OpenDialog` caption `openFile` opens, and therefore the **macro key**:
#: `Macro.trimKey` (`Macro.java:159-168`), which `Macro.getValue:116` calls first, cuts a key
#: at its first space and lower-cases it, so this looks up `open` and the `path` fallback at
#: `OpenDialog.java:41` is what a driven row actually hits.
OPEN_TITLE = "Open Text File..."

#: `:239` — `IJ.showStatus("Opening: " + path)`, the prefix with its trailing space.
OPENING_STATUS = "Opening: "

#: `new FileReader(...)` reads the **platform** charset, windows-1252 on this desktop — the
#: dependency `text_panel.PLATFORM_CHARSET` records for the writing side and
#: `results_table.PLATFORM_CHARSET` for both. Unmappable bytes become U+FFFD, as Java's
#: decoder replaces them, which is what a binary file opened as text produces.
PLATFORM_CHARSET = locale.getpreferredencoding(False)


def read_lines(text):
    """`java.io.BufferedReader.readLine()` over a whole string — **not `str.splitlines()`**.

    `load` (`:266-273`) is a `while (true)` over `readLine()`, and `BufferedReader`'s javadoc
    is exact about what terminates a line: *"a line feed ('\\n'), a carriage return ('\\r'), a
    carriage return followed immediately by a linefeed, or by reaching the end-of-file"*.
    Three terminators and no more.

    **Python's `str.splitlines()` knows eight more** — `\\v`, `\\f`, `\\x1c`, `\\x1d`,
    `\\x1e`, `\\x85`, `\\u2028`, `\\u2029` — and `Text File... ` is the one row in this port
    that is pointed at an arbitrary file, so the difference is not theoretical: the reference
    cell for this row opened a **TIFF**, whose bytes contain `\\x0b` and `\\x0c` in quantity,
    and a `splitlines()` read would have produced a different row count for the same file.
    `text_panel._java_split`'s finding, one class over and on the reading side.

    The trailing terminator produces no final line, because `readLine()` answers null at
    end-of-file rather than `""` — so a file ending in a newline has as many lines as it has
    terminators, and one that does not has one more than it has terminators.
    """
    lines = []
    start = 0
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch == "\n":
            lines.append(text[start:i])
            i += 1
            start = i
        elif ch == "\r":
            lines.append(text[start:i])
            i += 2 if text[i + 1:i + 2] == "\n" else 1
            start = i
        else:
            i += 1
    if start < length:                       # no terminator before end-of-file
        lines.append(text[start:])
    return lines


def load(panel, lines):
    """load(BufferedReader), TextWindow.java:266-273 — every line, through `appendLine`.

        int count=0;
        while (true) {
            String s=in.readLine();
            if (s==null) break;
            textPanel.appendLine(s);
        }

    `count` is declared and never touched; §`load` CARRIES A COUNTER NOTHING READS.

    **`appendLine` and not `append`** (`:271`), which is the difference `ij1/text_panel.py`
    records between the two: `append` splits its argument on `\\n` and this does not, so a
    line `readLine` has already terminated becomes exactly one row even if the bytes before it
    held something Python would have split. The pair is the reason a file is read a line at a
    time rather than appended whole.

    Takes the lines rather than a reader, because `read_lines` above is where the
    `BufferedReader` contract is transcribed and a second spelling of it inside this loop is
    how the two would drift — `profiler._refuse`'s rule applied to a split.

    ij1's method is `public` and declared `throws IOException`; its one caller is `openFile`
    at `:241`, inside that method's `try`.
    """
    for s in lines:                                              # :268-270
        panel.append_line(s)                                     # :271


def open_file(panel, path):
    """openFile(String), TextWindow.java:230-251 — the chooser, the read, and **the title**.

        OpenDialog od = new OpenDialog("Open Text File...", path);
        String directory = od.getDirectory();
        String name = od.getFileName();
        if (name==null) return false;
        path = directory + name;
        IJ.showStatus("Opening: " + path);
        try {
            BufferedReader r = new BufferedReader(new FileReader(directory + name));
            load(r); r.close();
        } catch (Exception e) { IJ.error(e.getMessage()); return true; }
        textPanel.setTitle(name); setTitle(name); IJ.showStatus(""); return true;

    Returns `(opened, name)`. `opened` is ij1's boolean, which the constructor tests at
    `:147`; `name` is the string `:249` would put on the frame, and it is `None` on **both**
    arms that do not reach `:248` — the cancel and the failed read. So a caller writes

        opened, name = open_file(panel, path)
        if name is not None:
            self.setWindowTitle(name)

    and the error arm's *"true, and the window keeps its empty title"* falls out of the pair
    rather than having to be remembered. §`openFile` RETURNS `true` ON A FILE IT COULD NOT
    READ is why that arm needs saying twice.

    **`:231`'s `OpenDialog` is the two-argument constructor, so the macro arm is live**:
    `open_dialog.OpenDialog.__init__` reads `Open Text File...`'s own key first and `path`
    second (`OpenDialog.java:38-41`), and a row driven with `path=` therefore reaches
    `decodePath` and opens no window at all. That is the only reason this row's committed cell
    exists — a chooser on somebody's screen is not a thing a 419-row sweep can drive.

    **`:240`'s reader is built from `directory + name` and not from the `path` `:237` just
    composed**, which are the same string by construction and are two reads of the dialog's
    fields rather than one. `OpenDialog.getDirectory` *writes* `lastDir` on every call
    (`OpenDialog.java:205`), so ij1 moves that static twice here; transcribed as the two calls
    they are.

    **The `catch` is `Exception` and the `IJ.error` is the one-argument overload** (`:244`),
    which aborts a running macro after logging — `ij1/ij.py`'s `error` docstring is where that
    overload's abort is read, and `e.getMessage()` is the message alone with no title in front
    of it.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.open_dialog import OpenDialog

    od = OpenDialog(OPEN_TITLE, path)                            # :231
    directory = od.get_directory()                               # :232
    name = od.get_file_name()                                    # :233
    if name is None:                                             # :234
        return False, None                                       # :235
    path = directory + name                                      # :237
    IJ.show_status(OPENING_STATUS + path)                        # :239
    try:                                                         # :240
        raw = pathlib.Path(od.get_directory() + name).read_bytes()   # :241
        load(panel, read_lines(                                  # :242
            raw.decode(PLATFORM_CHARSET, errors="replace")))
    except OSError as e:                                         # :243
        IJ.error(str(e))                                         # :244
        return True, None                                        # :245
    panel.set_title(name)                                        # :248
    # `:249` setTitle(name) — the frame's, and the caller's. See the return contract above.
    IJ.show_status("")                                           # :250
    return True, name                                            # :251


def open_file_window(path, width, height):
    """`new TextWindow(String path, int width, int height)`, TextWindow.java:141-154.

    The seam `TextFileReader.run:15` reaches, and the second door into `ui/text_window.py`
    beside `open_window`. Answers the window, or `None` when `openFile` said false and `:153`
    disposed it — which is a cancelled chooser and nothing else.

    The `RuntimeError` is `open_window`'s, word for word in shape and for its reason: a caller
    that reached a window with no way to open one is a wiring fault in the application, not a
    shortfall in the port, so it is not a `NotTranscribed`.
    """
    if file_show_listener is None:
        raise RuntimeError(
            "TextWindow has no way to open a file window: "
            "text_window.file_show_listener is unset. Install ui/main_window "
            "(the application does) or build a TextWindow directly "
            "(a test does).")
    return file_show_listener(path, width, height)               # :141-154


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

    Answers `None` for every title, which is the whole of this port's behaviour: this
    function asks for none of the seven names above, so `loc` is null on every path and
    `:123`'s conjunction fails on its first term. (*"`Prefs` here has no `getLocation`"*
    until [#657](https://github.com/aseeber/PyFiji/issues/657), which built it for
    `.memory.loc`; what keeps this function answering `None` is the `Key` half of the same
    sentence, which that ticket did not touch.) See the module docstring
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


def open_string_window(title, headings, text, width, height):
    """`new TextWindow(title, headings, String, width, height)`, TextWindow.java:56-63.

        super(title);                                             :57
        textPanel = new TextPanel(title);                         :58
        textPanel.setColumnHeadings(headings);                    :59
        if (text!=null && !text.equals(""))                       :60
            textPanel.append(text);                               :61
        create(title, textPanel, width, height);                  :62

    **The second of ij1's four constructors, and the one with the most callers.**
    `grep -rn "new TextWindow(" ij/` finds **20** sites and **15** of them reach here — 12
    through `:44-46`'s four-argument form (`open_text_window` below) and 3 directly
    (`RoiProperties.java:419`, `Interpreter.java:1440` and `:2441`). The other five are the
    `ArrayList` overload `open_window` above is — `CommandLister.java:83` and
    `JavaProperties.java:48`/`:135`, which [#483](https://github.com/aseeber/PyFiji/issues/483)
    and [#648](https://github.com/aseeber/PyFiji/issues/648) built — and `Opener.java:127`
    and `:143`, which are the path constructor `file_show_listener` carries.

    So the four overloads split **15 / 3 / 2** across three seams, and the one this function
    is was the largest of the three and the last to land.

    **`:60-61` IS THE WHOLE OF THE DIFFERENCE AND IT IS A SPLIT**
    The two constructors are otherwise the same six statements, so what distinguishes them is
    which `TextPanel.append` runs: `:61`'s splits its argument on newlines and `:78`'s does
    not. `ij1/text_panel.append_rows` is those three statements, and it is called here rather
    than copied — `open_window`'s own docstring says a caller writing
    `open_window(title, headings, text.split("\\n"), ...)` would be **wrong**, and it is right:
    Java's `split` drops trailing empty fields where Python's does not, so a text ending in
    `"\\n"` differs by a row between the two spellings. `append_rows` is the one that drops
    them.

    What that leaves is a panel identical to the one `:61` builds, because
    `TextPanel.append(String)` and `append(ArrayList)` end in the same `appendWithoutUpdate`
    loop and set `unsavedLines` the same way (`TextPanel.java:204-210` against `:217-222`).
    The split happens one layer up from ij1's — here rather than inside the widget — and that
    is the seam `show_listener` is, not a divergence in the result.

    **`:60`'s guard is two tests and the second one matters**: `text.equals("")` means an
    empty text appends *nothing*, so the panel keeps the one empty row `setColumnHeadings("")`
    gives it and does not gain a second. `IJ.java:549`'s `new TextWindow("Results","",400,250)`
    is the shape that depends on it. `None` is passed on to `open_window` rather than `[]` so
    that the arm `:77`'s `text!=null` takes is the arm taken here.
    """
    lines = None                                                 # :60, both tests false
    if text is not None and text != "":                          # :60
        lines = list(text_panel.append_rows(text))               # :61
    return open_window(title, headings, lines, width, height)    # :57-59, :62


def open_text_window(title, text, width, height):
    """`new TextWindow(title, text, width, height)`, TextWindow.java:44-46.

        public TextWindow(String title, String text, int width, int height) {
            this(title, "", text, width, height);
        }

    One statement, and the `""` it passes is what makes this a **single-column window with no
    headings** — `text_panel.NO_HEADINGS_COLUMNS`, which `ij1/text_panel.py` already records
    as the one *"every single-column window — `Threads`, `Info for ...`, a text file — runs
    on"*.

    Declared as its own function rather than left to callers passing `""`, for the reason
    `open_window` exists at all: the overload a row takes is a fact about the row, and a
    caller spelling `open_string_window(title, "", text, w, h)` would be taking this
    constructor while reading as if it took the five-argument one.
    """
    return open_string_window(title, "", text, width, height)    # :45


def get_new_title(old_title):
    """`TextPanel.getNewTitle(String)`, `TextPanel.java:698-708`."""
    if old_title is None:                                        # :699-700
        return "Table2"
    title2 = old_title                                           # :701
    if title2.endswith("-1") or title2.endswith("-2"):           # :702
        title2 = title2[:-2]                                     # :703
    title3 = title2 + "-1"                                       # :704
    if title3 == old_title:                                      # :705
        title3 = title2 + "-2"                                   # :706
    return title3                                                # :707


def rename(window, new_title=None):
    """`TextWindow.rename(String)` + `TextPanel.rename(String)`,
    `TextWindow.java:342-344`, `TextPanel.java:642-684`.
    """
    from . import analyzer
    from . import macro_builtins_array_table as arr_tbl
    from .generic_dialog import GenericDialog
    from .ij import IJ
    from .window_manager import WindowManager

    if window is None:
        return
    tp = window.get_text_panel()
    if tp is None:
        return
    rt2 = tp.get_results_table()
    if rt2 is None:                                              # :644-645
        return
    title2 = new_title
    if title2 is not None and title2 == "":                      # :646-647
        title2 = None
    title1 = window.get_title()                                  # :659
    if title2 is None:                                           # :651-658
        gd = GenericDialog("Rename")
        gd.add_string_field("Title:", get_new_title(title1), 20)
        gd.show_dialog()
        if gd.was_canceled():
            return
        title2 = gd.get_next_string()
    if title1 is not None and title1 == RESULTS_TITLE:           # :660-665
        IJ.set_text_panel(None)
        analyzer.set_unsaved_measurements(False)
        analyzer.set_results_table(None)
        analyzer.reset_counter()
    elif title1 is not None:
        arr_tbl._NAMED_TABLES.pop(title1, None)
    if title2 == RESULTS_TITLE:                                  # :666-671
        WindowManager.remove_window(window)
        if hasattr(window, "deleteLater"):
            window.deleteLater()
        tp.flush()
        if show_listener is None:
            if rt2 is not analyzer.get_results_table():
                analyzer.set_results_table(rt2)
        else:
            rt2.show(RESULTS_TITLE)
    else:                                                        # :672-676
        window.set_title(title2)
        tp.set_title(title2)
        arr_tbl._NAMED_TABLES[title2] = rt2
        rt2.show(title2)
