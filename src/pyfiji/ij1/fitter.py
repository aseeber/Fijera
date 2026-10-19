"""TRANSCRIPTION — ij/plugin/frame/Fitter.java, `Analyze ▸ Tools ▸ Curve Fitting...`.

328 lines, one row, and the row **runs** as of
[#588](https://github.com/aseeber/PyFiji/issues/588). It refused at statement one from #329
until then, for `memory_monitor`'s and `line_width_adjuster`'s reason: this class's `run` is
its constructor and the constructor opens `super("Curve Fitter")`, a
`ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). #406 built that frame,
#537 and #547 took the two rows either side of this one off the same entry, and this is the
third and last of `Analyze ▸ Tools`' three. Findings:
`docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ Curve Fitting...    ij.plugin.frame.Fitter    IJ_Props.txt:361
                                                                    tools04

**THIS IS THE ONE `PlugInFrame` IN THE TREE WITH NO `instance` FIELD**, and it is still the
module's sharpest source reading. `ColorThresholder.java:91-94`, `LineWidthAdjuster.java:31-34`,
`MemoryMonitor.java:29-34`, `RoiManager.java:89-92` and `SyncWindows.java:94-97` each open
with `if (instance!=null) { WindowManager.toFront(instance); return; }`. This class opens
`super("Curve Fitter"); WindowManager.addWindow(this);` and never mentions such a field —
`:36-39` declare `cf`, `fitType`, `equation` and `USER_DEFINED` and that is every static it
has. So a second click on this row builds a **second** `Curve Fitter` window and registers it
too, where every sibling raises the one that is already up.

That sentence was a reading of the Java for seven tickets and is now a *measurement* of this
port: `tests/test_fitter.py` §1 clicks the row twice and reads
`WindowManager.get_non_image_titles()` back as `("Curve Fitter", "Curve Fitter")`. No sibling
window class in this tree can produce that list, and nothing but running the row twice could
have produced the evidence.

`docs/wayfinder/imagej1-ui-inventory.md` said the opposite in as many words —
*"each class holds a private `static instance` and the constructor does `instance.toFront();
return;` before building any widgets"* — over a table this class was not in. #329 corrected it
there and `tests/test_analyze_tools_rows.py` derives the field's absence from the pinned tree,
so the sentence cannot go false again without a test saying so.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:369` records `wins=Results|Curve Fitter` on both specimens, `OK`, 69 ms
and 122 ms, and **nothing else at all** — no preference, no image term, no `log`. That is
`Line Width... `'s cell exactly (`:162`), and the two rows reach it by different routes:
`LineWidthAdjuster` has a `line.loc` it never wrote, and this class has no location key to
write. `:75` is `GUI.centerOnImageJScreen(this)` with no `Prefs.getLocation` above it and no
`close()` override below it, so the window opens centred every time and forgets where it was
put. Of the three rows of this submenu it is the only one that remembers its position
**nowhere**; `roi_manager` remembers across sessions and `sync_windows` within one.

**The window's title is `Curve Fitter`, not the row's label.** `:42`'s `super("Curve Fitter")`
has no ellipsis and is not the `Curve Fitting...` `Menus` draws, which is what
`wins=Results|Curve Fitter` is quoting.

**The cell says nothing about the fit**, and that is the shape of what this landing could and
could not grade. A click runs `:41-78` and stops; `doFit` is behind the *Fit* button and no
row of `command-effects.tsv` presses it. So the widgets are graded against ij1's source and
the arithmetic behind them is graded against `ij1/curve_fitter.py`'s regression, which
`docs/wayfinder/fractal-box-count-reference.tsv` already measures from the other side —
`FractalBoxCounter.plot:194-196` is the same `CurveFitter(x, y).doFit(STRAIGHT_LINE)` this
window's *Fit* button runs, reached from a row whose cell **does** record pixels.

WHAT THE FIT BUTTON REACHES, AND WHERE IT STOPS
===============================================
`doFit` (`:84-123`) is transcribed whole and runs for `Straight Line`. Its four exits in
ij1's order: `getData` false (`:85-88`), the `USER_DEFINED` arm (`:92-100`), an
`INITIALIZATION_FAILURE` status (`:103-108`) and a NaN residual (`:109-113`). The first and
the last are reachable here; the middle two are not, and `curve_fitter.CurveFitter.get_status`
says why in one sentence — a regression answers `SUCCESS` by construction.

`IJ.log(cf.getResultString())` at `:119` is the fit's whole visible output and it is built:
eleven lines of formula, macro code, status, iteration count, elapsed time, residual, standard
deviation, R² and the parameters, through `curve_fitter.CurveFitter.get_result_string`.

`plot(cf)` at `:120` is **two statements and neither is absent** — `cf.getPlot(100)` and
`plot.show()` — so the method is a transcription here and the refusal is one level down, in
`curve_fitter.GET_PLOT_ABSENT`. What `getPlot` wants is four `ij.gui.Plot` calls this port
has not built; `#587` built the CIRCLE marker it also wants. So a *Fit* press on this port
writes the Log entry ij1 writes and then raises by name on the plot window, in ij1's own
order, because `:119` is above `:120`.

THE THREE STATICS, AND WHICH OF THEM A CLICK CAN MOVE
=====================================================
`cf`, `fitType` and `equation` (`:36-38`) are this class's whole memory and
`docs/wayfinder/static-writers.tsv` is the census of that kind of write. **A click on the row
moves none of them** — the constructor assigns no static — and that is why the committed cell
has no term for any of them. `doFit` writes `cf` (`:89`) and `fitType` (`:121`), `getEquation`
writes `equation` (`:131`), and all three are behind buttons.

They are module statics here rather than instance fields for the reason they are statics
there: `applyFunction` (`:174-203`) reads `cf` and `fitType` from whichever window fitted
last, so two open `Curve Fitter` windows share one fit — which is observable precisely
because this is the class that lets you open two.

WHAT IS NOT TRANSCRIBED, AND WHY EACH ONE IS NOT
================================================
* **`CurveFitter.getPlot`** — named in `curve_fitter.GET_PLOT_ABSENT`, reached from
  `Fitter.plot` on every successful fit. The largest of the four and the only one a user
  meets.
* **`doCustomFit`** (`:95`) — the `*User-defined*` arm. `getEquation` above it is built, so
  the *Formula* dialog opens and the equation is stored; what is missing is the macro
  interpreter driving `ij.measure.Minimizer`, which `curve_fitter.CurveFitter.do_fit` has
  named since #428.
* **`setStatusAndEsc`** (`:90`) — not a refusal. `curve_fitter.CurveFitter.set_status_and_esc`
  stores its two arguments and says why a regression can neither post an iteration count nor
  watch for ESC.
* **`cut`, `copy` and `paste`** (`:289-324`) and the `MenuItem` arm of `actionPerformed`
  (`:235-245`) — **unreachable from this window**, and the evidence is in the file: `Fitter`
  builds no `MenuBar` and constructs no `MenuItem`, so nothing can make one the source of its
  own `ActionEvent`. The three methods are `java.awt.datatransfer` wrappers with no caller in
  the class that defines them.
* **`keyPressed`** (`:284-287`) — forwards ESC to `IJ.getInstance().keyPressed(e)`, the main
  window's key handling, which `ij1/line_width_adjuster.py` has named absent since #406.

WHAT THE FORK TABLE SAYS
========================
`macro-fork.tsv:369` gives this row **one** site —
`class-level:open-dialog@Fitter.open:206` — and reads `verdict=needs a reading`. `open` is the
*Open* button's handler, dispatched inside `actionPerformed`, so the site is behind the window
and the click still stops at `:78`. `class-level` is `tools/macro_fork.py`'s own way of saying
that: *nothing here decides whether this row reaches these sites*. The verdict is unchanged by
this landing and the reason it is unchanged is the finding — building the window moved the
site from *behind an absence* to *behind a button*, and the fork table cannot tell those
apart because neither is a click.

`CurveFitter.sortedTypes` and `CurveFitter.fitList` are what `:47-48` walks. This module's
header used to say the first of those was *"**not** declared here: a `Choice`'s item order is
a fact about the widget this module does not build"* — and #588 builds the widget, so
`curve_fitter.SORTED_TYPES` is declared beside `FIT_LIST`, where its reader can index one with
the other.
"""
from __future__ import annotations

import re

import numpy as np

from pyfiji.ij1 import curve_fitter

#: `:42`'s `super("Curve Fitter")`. **Not `Curve Fitting...`**: the row's label carries an
#: ellipsis and the window's title carries neither that nor the gerund, which is why
#: `command-effects.tsv:369` reads `wins=Results|Curve Fitter`. `memory_monitor.WINDOW_TITLE`
#: is the same distinction and `sync_windows.WINDOW_TITLE` is the one row of this submenu
#: where it does not arise.
WINDOW_TITLE = "Curve Fitter"

#: `:49`, the item `:47-48`'s loop does **not** produce. The `Choice` holds
#: `CurveFitter.fitList` in `sortedTypes` order and then this literal, so the widget offers
#: one more entry than the fit table has and its index is `USER_DEFINED`'s arm at `:92`.
USER_DEFINED_ITEM = "*User-defined*"

#: `:39`, `static final int USER_DEFINED = -1` — the `fitType` the item above selects, and the
#: one value of that field which is not an index into `curve_fitter.FIT_LIST`.
#:
#: **It is `CurveFitter.getFitCode`'s miss rather than a constant that is looked up**:
#: `:248` hands the `Choice`'s selected item to `getFitCode`, which answers `-1` for a string
#: in no fit list (`CurveFitter.java:802`). So the two values agree by arithmetic and
#: `tests/test_fitter.py` §2 asserts they do.
USER_DEFINED = -1

#: `:38`, the `static String equation` the *Formula* dialog opens with (`getEquation:127`).
#: A **static**, so it outlives the window that edited it; `equation` below is that field and
#: this is only its initialiser.
DEFAULT_EQUATION = "y = a + b*x + c*x*x"

#: `:32-33`, the six `(x, y)` pairs `:66-67` writes into the `TextArea` through
#: `IJ.d2s(v, 2)`. The window's whole initial content, and the input a *Fit* press with no
#: editing fits.
DEMO_DATA = ((0.0, 0.0), (1.0, 0.9), (2.0, 4.5), (3.0, 8.0), (4.0, 18.0), (5.0, 24.0))

#: `:52-61`, the three `Button` labels in construction order. **`" Fit "` carries a space at
#: each end** and the other two do not, which is ij1 padding one button wider rather than
#: setting a minimum size — the same trick `ij1/frame_commands.py` records for its own row,
#: and a label `tests/test_fitter.py` §4 reads back off the pinned Java rather than trusting
#: this tuple.
BUTTONS = (" Fit ", "Open", "Apply")

#: `:62`, `new Checkbox("Show settings", false)` — the *showSettings* flag `doFit` passes to
#: `CurveFitter.doFit(int, boolean)`. It has no `ItemListener`: nothing reads it until a
#: *Fit* press asks, which is why `:62-63` is two statements where the `Choice` above is six.
SETTINGS_CHECKBOX = "Show settings"

#: `:68`, `new TextArea("",15,30,TextArea.SCROLLBARS_VERTICAL_ONLY)` and `:69`'s font. The
#: rows and columns are AWT's character grid, which `generic_dialog.text_area_size` turns into
#: pixels for the peer #545 measured; the font is **Monospaced 12**, the one monospaced widget
#: in any window this port builds, and it is the reason the `(x, y)` pairs line up.
TEXT_AREA_ROWS = 15
TEXT_AREA_COLUMNS = 30
TEXT_AREA_FONT = ("Monospaced", 12)

#: `:151`, `new StringTokenizer(text, " \t\n\r,")` — the delimiter set `parse_data` splits on.
#: A `StringTokenizer` never returns an empty token, so a run of delimiters is one separator
#: and a leading or trailing one is dropped; `_tokenize` below is that behaviour and not
#: `str.split`, which would hand back empties for both.
DELIMITERS = " \t\n\r,"


# ---------------------------------------------------------------------------
# The three statics, Fitter.java:36-38
# ---------------------------------------------------------------------------

#: `:36`, `static CurveFitter cf` — the last fit any `Curve Fitter` window performed.
#: `applyFunction` is its only reader and `doFit:89` its only writer.
cf = None

#: `:37`, `static int fitType = -1`. Written at `:121`, **after** the plot, so a fit whose
#: plot raised leaves it where it was — which on this port is every fit, and is why
#: `apply_function`'s `fitType < 0` guard is reachable after a successful regression.
#: That is ij1's own ordering and not a consequence of the absence: `:120` is `plot(cf)` and
#: `:121` is `this.fitType = fitType`, so an exception from either `getPlot` or `Plot.show`
#: skips the assignment in Fiji too.
fit_type = -1

#: `:38`, `static String equation` — the *Formula* dialog's current text, `getEquation:131`'s
#: write. See `DEFAULT_EQUATION`.
equation = DEFAULT_EQUATION


def reset_statics():
    """Put the three statics back where a fresh JVM would have them.

    `sync_windows.reset_statics`' shape and its reason: a Java static is per-JVM and a pytest
    process is not, so a test that fitted once would leave `cf` holding its data for every
    test after it — and `apply_function`'s first guard is the arm that fires when `cf` is
    null, which is the only state no later test could restore by itself.
    """
    global cf, fit_type, equation

    cf = None                                                 # :36
    fit_type = -1                                             # :37
    equation = DEFAULT_EQUATION                               # :38


#: What `ui/` installs so that this class can open its window — the same seam as
#: `sync_windows.show_listener` and `roi_manager.show_listener`, installed by
#: `ui/main_window.MainWindow.__init__`.
#:
#: **Called with the fitter and returns the window**, which is `roi_manager`'s shape rather
#: than `sync_windows`': the object exists before the frame does because `Fitter`'s methods
#: are the window's handlers, and ij1 reaches that arrangement by the window *being* the
#: object. Here the two are separate and the `Fitter` is the half `claim_audit` credits
#: `ij.plugin.frame.Fitter` with.
show_listener = None


# ---------------------------------------------------------------------------
# The arithmetic behind the widgets
# ---------------------------------------------------------------------------

def choice_items():
    """`:47-49` — every item of the `Choice`, in the order the loop adds them.

        for (int i=0; i<CurveFitter.fitList.length; i++)
            fit.addItem(CurveFitter.fitList[CurveFitter.sortedTypes[i]]);
        fit.addItem("*User-defined*");

    Twenty-six items: twenty-five fit names permuted by `sortedTypes` and then a literal that
    is in no fit list. The loop bound is `fitList.length` and the index is `sortedTypes[i]`,
    so a `sortedTypes` shorter than `fitList` would be an `ArrayIndexOutOfBoundsException` in
    ij1 and an `IndexError` here — which is the assertion `tests/test_fitter.py` §2 makes
    against the pinned file rather than against this function.
    """
    return tuple(curve_fitter.FIT_LIST[curve_fitter.SORTED_TYPES[i]]
                 for i in range(len(curve_fitter.FIT_LIST))) + (USER_DEFINED_ITEM,)   # :47-49


def demo_text():
    """`:65-67` — the string `:71`'s `textArea.append(text)` puts in the empty text area.

        String text = "";
        for (int i=0; i<dx.length; i++)
            text += IJ.d2s(dx[i],2)+"  "+IJ.d2s(dy[i],2)+"\\n";

    **Two spaces between the columns and a trailing newline on every row**, including the
    last — so the area's content ends in `\\n` and `parse_data` sees a trailing delimiter,
    which a `StringTokenizer` drops and `str.split` would not. `IJ.d2s(v, 2)` is two decimals
    always, so `0.9` is `0.90` and the columns are ragged only where the integer part is.
    """
    from pyfiji.ij1.ij import d2s

    text = ""                                                 # :65
    for x, y in DEMO_DATA:                                    # :66
        text += d2s(x, 2) + "  " + d2s(y, 2) + "\n"           # :67
    return text


def zap_gremlins(text):
    """`zapGremlins(String)`, `:265-280` — control characters out, **and a count ij1 drops**.

        if (c!='\\n' && c!='\\t' && (c<32||c>127)) { count++; chars[i] = ' '; }

    Three readings the condition rewards:

    * **`c>127` is in it**, so this is not a control-character filter — every non-ASCII
      character goes too, and a text area holding `1,5  2,5` with a non-breaking space
      between the columns loses the space rather than the digits.
    * **`\\r` is not exempt** where `\\n` and `\\t` are, so a file opened through the *Open*
      button on Windows has its carriage returns turned into spaces before the tokenizer sees
      them. `DELIMITERS` holds both, so the result is the same either way — which is why the
      asymmetry is invisible and worth writing down.
    * **`count` is incremented and never read** (`:268`, `:272`, `:276`). ij1 uses it only to
      decide whether to build a new `String`, so the number of gremlins is computed and
      thrown away. The `if (count>0)` at `:276` is an allocation guard and not a behaviour,
      and returning the rebuilt string unconditionally would be observably identical.

    Returned rather than mutated, because Python strings are what Java's `char[]` round trip
    comes out as.
    """
    chars = list(text)                                        # :266-267
    for i, c in enumerate(chars):                             # :269
        if c != "\n" and c != "\t" and (ord(c) < 32 or ord(c) > 127):   # :271
            chars[i] = " "                                    # :273
    return "".join(chars)                                     # :277


def _tokenize(text):
    """`new StringTokenizer(text, DELIMITERS)` as a list — **not `str.split`**.

    A `StringTokenizer` treats a run of delimiters as one separator and never yields an
    empty token, which is what makes `demo_text`'s trailing newline free and what makes
    `"1, 2"` two tokens rather than three. `re.split` over a character class with a `+` is
    that, modulo the empty strings a leading or trailing delimiter still produces, which the
    filter drops.
    """
    return [t for t in re.split("[" + re.escape(DELIMITERS) + "]+", text) if t]   # :151


class DataError(Exception):
    """What `get_data` raises instead of `return false`, carrying `IJ.showStatus`' text.

    ij1's `getData` writes the message to the status bar and answers `false`, and `doFit:85-88`
    beeps and returns `false` in turn. Two booleans up a call chain is how a Java method
    reports *which* of two failures happened by writing the answer somewhere else first; a
    Python transcription that returned `False` would have to carry the string in a field for
    a test to read it, which is the arrangement ij1 has and the one `IJ.showStatus` makes
    unobservable.

    So the status line is still written — `get_data` does that before raising — and the
    exception is what carries the same text back to the caller. `doFit` catches it at the
    statement ij1 tests the boolean at, so the control flow is `:85-88`'s and the evidence is
    not in a global.
    """


def parse_data(text):
    """`getData`'s arithmetic, `:149-170` — the half that is not the text area.

        text = zapGremlins(text);
        StringTokenizer st = new StringTokenizer(text, " \\t\\n\\r,");
        int nTokens = st.countTokens();
        if (nTokens<4 || (nTokens%2)!=0) { ... return false; }
        int n = nTokens/2;
        ... x[i] = Tools.parseDouble(xString); y[i] = Tools.parseDouble(yString);
        if (Double.isNaN(x[i]) || Double.isNaN(y[i])) { ... return false; }

    **`nTokens<4` is two pairs and not one**, which is ij1's own message — *"min. two (x,y)
    pairs needed"* — and it is the gate that keeps `CurveFitter.getSD`'s `n-1` divisor off
    zero for every fit this window can start.

    **The pairs are read off a flat token list, not off lines.** A row with three numbers on
    it is not an error; it shifts every pair after it, and six numbers on one line is three
    pairs. That is what a `StringTokenizer` over whitespace *and commas* means, and it is why
    `demo_text`'s two-space column separator is a formatting choice rather than a format.

    Returns the two arrays; raises `DataError` with ij1's own status text where ij1 returns
    `false`. The bad-number message keeps ij1's **two** spaces after the colon (`:166`), which
    is a typo in the Java and is reproduced because a test that matched one space would be
    asserting a repair.
    """
    from pyfiji.ij1.results_table import parse_double

    text = zap_gremlins(text)                                 # :149
    tokens = _tokenize(text)                                  # :151
    n_tokens = len(tokens)                                    # :152
    if n_tokens < 4 or (n_tokens % 2) != 0:                   # :153
        raise DataError("Data error: min. two (x,y) pairs needed")               # :154
    n = n_tokens // 2                                         # :157
    x = np.zeros(n, dtype=np.float64)                         # :158
    y = np.zeros(n, dtype=np.float64)                         # :159
    for i in range(n):                                        # :160
        x_string = tokens[2 * i]                              # :161
        y_string = tokens[2 * i + 1]                          # :162
        x[i] = parse_double(x_string)                         # :163
        y[i] = parse_double(y_string)                         # :164
        if np.isnan(x[i]) or np.isnan(y[i]):                  # :165
            raise DataError(                                  # :166
                f"Data error:  Bad number at {i}: {x_string} {y_string}")
    return x, y                                               # :170


# ---------------------------------------------------------------------------
# ij.plugin.frame.Fitter
# ---------------------------------------------------------------------------

class Fitter:
    """Fitter, Fitter.java:24-328. A `PlugInFrame`, one row, and the only one of ij1's
    window classes that holds no `instance` field — so this is the one command in the tree
    whose second click opens a second window.

    **The window is `ui/fitter.FitterWindow` and this object is its model**, which is
    `ij1/roi_manager.py`'s arrangement and not ij1's: there the class *is* the frame. What
    lives here is every method of the Java class that is not widget assembly, and the window
    forwards its four controls to `action_performed` and `item_state_changed` exactly as AWT
    delivers them.
    """

    def __init__(self):
        """The fields `:26-34` declares, at ij1's initialisers.

        `fit`, `doIt`, `open`, `apply`, `settings` and `textArea` are the widgets and live on
        the window. `fitTypeStr` (`:29`) starts at `CurveFitter.fitList[0]` — **not** at the
        first item of the `Choice`, which is the same string only because `sortedTypes[0]` is
        `STRAIGHT_LINE`; `dx`/`dy` (`:32-33`) are `DEMO_DATA`; `x`/`y` (`:34`) are null until
        `getData` fills them.
        """
        #: `:29`, `String fitTypeStr = CurveFitter.fitList[0]`. Written by
        #: `item_state_changed` and read by nothing — see that method.
        self.fit_type_str = curve_fitter.FIT_LIST[0]          # :29
        #: `:34`, `double[] x,y` — `get_data`'s output, `None` until it runs.
        self.x = None                                         # :34
        self.y = None                                         # :34
        #: The frame, assigned by `run`. ij1 has no such field because it *is* the frame.
        self.window = None

    # -- the door, Fitter.java:41-78 ---------------------------------------
    def run(self, arg):
        """The constructor, Fitter.java:41-78, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `sync_windows.SyncWindows.run`'s reason: the
        door `executer` opens, and a failure inside an object's initialisation is one a caller
        cannot catch as a row's answer.

        **No `instance` guard above it**, which is the whole of what makes this row different
        from its two neighbours: `:41-43` is `super(...)`, `WindowManager.addWindow(this)` and
        nothing else, so every click builds a window. `sync_windows.SyncWindows.run` opens
        with four statements this method does not have.

        `:43`'s `WindowManager.addWindow`, `:74`'s `pack()`, `:75`'s
        `GUI.centerOnImageJScreen` and `:77`'s `IJ.register` are the window's, in ij1's order;
        `:76`'s `show()` is `ui/main_window._build_plug_in_frame`'s, for the reason that file
        gives.
        """
        if show_listener is None:
            raise RuntimeError(
                "Fitter.run has no way to open a window: fitter.show_listener is unset. "
                "Install ui/main_window (the application does) or build a FitterWindow "
                "directly (a test does).")
        self.window = show_listener(self)                     # :41-78
        return self.window

    # -- the registered-window protocol, forwarded -------------------------
    def get_title(self):
        """`java.awt.Frame.getTitle()`, which ij1 answers because this object *is* the frame.

        `roi_manager.RoiManager.get_title`'s shape and its reason: a `Fitter` built and not
        run has no window and ij1's would still answer `"Curve Fitter"`, because
        `super(title)` ran either way.
        """
        return WINDOW_TITLE if self.window is None else self.window.get_title()

    def to_front(self):
        """`java.awt.Window.toFront()`. **Nothing in ij1 calls it on this class**, because
        the call site every sibling has is the `instance` guard this class lacks
        (`SyncWindows.java:95`'s `WindowManager.toFront(instance)`). Forwarded anyway, for
        `roi_manager`'s reason: `Window ▸ Show All` reaches any registered window, and the
        window this one holds is registered.
        """
        if self.window is not None:
            self.window.to_front()

    # -- the fit, Fitter.java:84-123 ---------------------------------------
    def get_data(self):
        """`getData()`, `:146-171` — the text area's three calls plus `parse_data`.

            textArea.selectAll();
            String text = textArea.getText();
            text = zapGremlins(text);
            textArea.select(0,0);

        **`selectAll()` above `getText()` does nothing to the string** — `TextArea.getText()`
        returns the whole content whatever is selected — and `select(0,0)` below it puts the
        caret at the top with an empty selection. So the pair is a *visible* side effect of
        pressing *Fit*: the area flashes selected and then scrolls home. Transcribed because
        it is the only thing a *Fit* press does to the window itself, and because a reader
        who dropped it would be dropping ij1's one piece of feedback that the button was
        pressed at all.

        Raises `DataError` where ij1 answers `false`; see that class.
        """
        self.window.select_all()                              # :147
        text = self.window.get_text()                         # :148
        self.window.select(0, 0)                              # :150
        self.x, self.y = parse_data(text)                     # :149, :151-170
        return True                                           # :170

    def do_fit(self, fit_type_code):
        """`doFit(int)`, `:84-123` — ij1's own *"Fit data in the textArea, show result in log
        and create plot."*

        The four exits, in order, and which of them this port can take:

        * `:85-88` — `getData()` false, `IJ.beep()`, return false. **Reachable**, and it is
          the only exit a user reaches by typing.
        * `:92-100` — the `USER_DEFINED` arm. `getEquation` is built; `doCustomFit` is not,
          and the module docstring names it.
        * `:103-108` — `Minimizer.INITIALIZATION_FAILURE`. **Unreachable** for a straight
          line: `curve_fitter.CurveFitter.get_status` answers `SUCCESS` by construction.
        * `:109-113` — a NaN sum of residuals. **Reachable**: `doRegression:877-880` writes
          `NaN` into the last slot when `f(params, x)` is NaN, and `_jdiv`'s zero-divisor
          cases put one there for data this window's own gate admits.

        **`cf` and `fitType` are assigned at different ends of the method** — `:89` and
        `:121` — with the log and the plot between them, so a plot that raises leaves the
        fitter stored and the fit type stale. See `fit_type`'s own comment.

        `settings.getState()` is passed through to `CurveFitter.doFit(int, boolean)` and is
        read there only inside the minimizer arm (`:224`), so a *Show settings* tick changes
        nothing about a straight-line fit in ij1 either.

        **ij1's `try`/`catch` at `:91` and `:115-118` is deliberately not transcribed**, and
        this is the one place in the method where that is a choice rather than a reading. Its
        body is `IJ.handleException(e); return false;` and it covers `:92-113` — so on this
        port it would catch the `*User-defined*` arm's own refusal and turn it into a `false`,
        which is a shortfall reported as a fit that did not converge. ij1's catch exists for a
        *fit* that throws, and the one fit this class can run is a regression that cannot.
        The plot is outside it in ij1 too (`:120` is below `:118`), so the absence a *Fit*
        press actually meets was never inside the guard.
        """
        from pyfiji.ij1.ij import IJ

        global cf, fit_type

        try:
            self.get_data()                                   # :85
        except DataError as error:
            IJ.show_status(str(error))                        # :154, :166
            IJ.beep()                                         # :86
            return False                                      # :87
        cf = curve_fitter.CurveFitter(self.x, self.y)         # :89
        cf.set_status_and_esc("Optimization: Iteration ", True)                  # :90
        if fit_type_code == USER_DEFINED:                     # :92
            eqn = self.get_equation()                         # :93
            if eqn is None:                                   # :94
                return False
            raise NotImplementedError(                        # :95
                "CurveFitter.doCustomFit(equation, null, showSettings) compiles the formula "
                "with ij.macro.Interpreter and minimizes it with ij.measure.Minimizer "
                "(CurveFitter.java:264-300); curve_fitter.CurveFitter.do_fit has named that "
                "minimizer since #428 and the macro half with it")
        cf.do_fit(fit_type_code, self.window.show_settings())  # :102
        if cf.get_status() == 1:                              # :103, INITIALIZATION_FAILURE
            IJ.beep()                                         # :104
            IJ.show_status(cf.get_status_string())            # :105
            IJ.log("Curve Fitting Error:\n" + cf.get_status_string())            # :106
            return False                                      # :107
        if np.isnan(cf.get_sum_residuals_sqr()):              # :109
            IJ.beep()                                         # :110
            IJ.show_status("Error: fit yields Not-a-Number")  # :111
            return False                                      # :112
        IJ.log(cf.get_result_string())                        # :119
        self.plot(cf)                                         # :120
        fit_type = fit_type_code                              # :121
        return True                                           # :122

    def get_equation(self):
        """`getEquation()`, `:125-133` — a one-field `GenericDialog` over the `equation` static.

            GenericDialog gd = new GenericDialog("Formula");
            gd.addStringField("Formula:", equation, 38);
            gd.showDialog();
            if (gd.wasCanceled()) return null;
            equation = gd.getNextString();

        **38 columns**, which is wider than any other string field this port builds and is the
        width an equation needs. The static is both the default and the destination, so a
        cancelled dialog leaves the previous formula and a second *Fit* offers it again.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog

        global equation

        gd = GenericDialog("Formula")                         # :126
        gd.add_string_field("Formula:", equation, 38)          # :127
        gd.show_dialog()                                      # :128
        if gd.was_canceled():                                 # :129
            return None                                       # :130
        equation = gd.get_next_string()                       # :131
        return equation                                       # :132

    @staticmethod
    def plot(fitter, eight_bit_calibration_plot=False):
        """`plot(CurveFitter)` and `plot(CurveFitter, boolean)`, `:135-142`.

            Plot plot = cf.getPlot(eightBitCalibrationPlot?256:100);
            plot.show();

        Two overloads and one body, folded into a default argument because the one-argument
        form **is** `plot(cf, false)` — unlike `OpenDialog`'s two constructors, which
        `ij1/open_dialog.py` keeps apart because they read different options.

        A transcription and not a refusal: both statements exist, and what is absent is
        `CurveFitter.getPlot` itself. `curve_fitter.GET_PLOT_ABSENT` is the sentence, raised
        from the method that is missing rather than from the method that calls it, which is
        #301's finding — a `def` whose body is a call reads as a transcription to
        `claim_audit.refusing_functions`, and that is the correct reading here.

        `Calibrator.java:215` is the two-argument caller — `Fitter.plot(curveFitter,
        bitDepth==8)` — and `ij1/calibrator.CALIBRATE_ABSENT` has named it since #86.
        """
        plot = fitter.get_plot(256 if eight_bit_calibration_plot else 100)       # :140
        plot.show()                                           # :141

    # -- the other two buttons, :174-228 -----------------------------------
    def apply_function(self):
        """`applyFunction()`, `:174-203` — ij1's own *"create a duplicate of an image where the
        fit function is applied to the pixel values"*.

        Three guards and then a float image:

        * `cf==null || fitType<0` (`:175-178`) — `IJ.error("No function available")`. On this
          port the *second* disjunct is the live one after a successful regression, because
          `doFit`'s plot raises above `:121`. In Fiji only an unfitted session reaches it.
        * `img==null` (`:180-183`) — `IJ.noImage()`.
        * `img.getTitle().matches("y\\\\s=.*")` (`:184-187`) — ij1's own comment is *"title
          looks like a fit function"*, i.e. **the plot window this class just made**, whose
          title is `CurveFitter.getFormula()`. `String.matches` is a *whole-string* match, so
          `y = a+bx` matches and `my y = a+bx` does not.

        The transform is `getPixelValue` per pixel (`:197`) and not `get(x,y)`, so a
        calibrated 8- or 16-bit image is transformed in its **own units** —
        `image_processor.pixel_values` is that array and `ij1/image_processor.py` wrote the
        reading down for the three other callers it already had.

        `new FloatProcessor(width, height, data, ip.getColorModel())` (`:201`) is a `Plane`
        with `image_type=GRAY32`, the source's `palette`, and **neither** a calibration table
        nor a display range: the four-argument constructor takes a colour model and nothing
        else, so `Plane.like` would be wrong here — it carries `c_table` across, and a float
        image built from a density-calibrated 8-bit one must not inherit the table whose
        values it has already applied.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.image_plus import ImagePlus
        from pyfiji.ij1.image_processor import GRAY32, pixel_values
        from pyfiji.ij1.window_manager import WindowManager

        if cf is None or fit_type < 0:                        # :175
            IJ.error("No function available")                 # :176
            return                                            # :177
        img = WindowManager.current_image                     # :179
        if img is None:                                       # :180
            IJ.no_image()                                     # :181
            return                                            # :182
        if re.fullmatch(r"y\s=.*", img.title) is not None:                       # :184
            IJ.error("First select the image to be transformed")                 # :185
            return                                            # :186
        p = cf.get_params()                                   # :188
        ip = img.processor()                                   # :193
        # `:195-200` — the double loop, as the array `pixel_values` already is. The cast to
        # `float32` is `:198`'s `(float)`, which happens per pixel in ij1 and once here.
        data = np.asarray(cf.f(p, pixel_values(ip).astype(np.float64)),
                          dtype=np.float32)                   # :197-198
        # `:201`. ADR 0007's store is the array and `Plane` is the view over one of its
        # slices, so the constructor takes the pixels and the type and `image_plus.ImagePlus`
        # builds the `ArrayPlanes` — which is where `new FloatProcessor(w, h, data, cm)`'s
        # fourth argument goes: `palette` is `getColorModel()` and is carried across, and
        # `c_table` and the display range are **not**, because the four-argument constructor
        # does not take them.
        imp2 = ImagePlus(img.title + "-transformed",                             # :201-202
                         data.reshape(1, 1, 1, *data.shape), GRAY32,
                         luts=[img.luts[0].copy()])
        imp2.show()                                                              # :202

    def open(self):
        """`open()`, `:205-228` — the *Open* button, and the row's one `macro-fork` site.

            OpenDialog od = new OpenDialog("Open Text File...", "");
            ...
            while (true) { String s=r.readLine(); if (s==null ||(s.length()>100)) break;
                           textArea.append(s+"\\n"); }

        **The 100-character line is a terminator, not a skip.** A file whose fourth line is
        long stops the read there and the first three lines are in the area — ij1's way of
        refusing to paste an image into a text widget, and a silent truncation a reader
        expecting *"ignore long lines"* would get backwards.

        **`textArea.selectAll()` then `setText("")`** (`:212-213`) clears the area *before*
        the file is opened, so a cancelled read leaves it empty — except that `:209-210`
        returns on a null name before either runs, so a cancelled **dialog** leaves it alone.
        Two cancels, two behaviours, four statements apart.

        The default path is `""` and not `null`, which is `OpenDialog(title, path)`'s
        two-argument form with an empty default rather than the one-argument form; see
        `ij1/open_dialog.py` on why those are different methods.

        `readLine()` splits on `\\n`, `\\r` or `\\r\\n` and drops the terminator, which
        `splitlines()` is — and the `+"\\n"` puts a Unix newline back whatever the file had.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.open_dialog import OpenDialog

        od = OpenDialog("Open Text File...", "")              # :206
        directory = od.get_directory()                        # :207
        name = od.get_file_name()                             # :208
        if name is None:                                      # :209
            return                                            # :210
        path = directory + name                               # :211
        self.window.select_all()                              # :212
        self.window.set_text("")                              # :213
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:  # :215
                for line in handle.read().splitlines():       # :216-217
                    if len(line) > 100:                       # :218
                        break                                 # :219
                    self.window.append(line + "\n")           # :220
        except OSError as error:                              # :224
            IJ.error(str(error))                              # :225
            return                                            # :226

    # -- the two listeners, :230-263 ---------------------------------------
    def item_state_changed(self, selected_item):
        """`itemStateChanged(ItemEvent)`, `:230-232` — `fitTypeStr = fit.getSelectedItem()`.

        **One statement, and the field it writes has no reader.** `fitTypeStr` is declared at
        `:29`, assigned here, and never read anywhere in the file: `actionPerformed:248` goes
        back to `fit.getSelectedItem()` rather than using it. So the `Choice`'s
        `ItemListener` is dead weight in ij1 and is transcribed as dead weight, because a
        port that dropped it would be dropping the evidence — `docs/wayfinder/static-writers
        .tsv` is the census of writes with no reader and this is an *instance* field with the
        same property.
        """
        self.fit_type_str = selected_item                     # :231

    def action_performed(self, source):
        """`actionPerformed(ActionEvent)`, `:234-263` — the three buttons.

            if (e.getSource()==doIt) { final int fitType = CurveFitter.getFitCode(
                    fit.getSelectedItem());
                Thread thread = new Thread(new Runnable() { public void run() {
                    doFit(fitType); } }, "CurveFitting");
                thread.setPriority(Thread.currentThread().getPriority());
                thread.start();
            } else if (e.getSource()==apply) applyFunction();
            else open();

        **The `else` is `open()` and not a third test**, so any source that is neither *Fit*
        nor *Apply* opens a file chooser. With three buttons that is the *Open* button; with
        the `MenuItem` arm above it returning early (`:235-245`) nothing else can get here.

        **The fit runs on its own thread and the other two do not.** ij1's header says why in
        one line — *"2013-10-01: fit not in EventQueue, setStatusAndEsc, error if nonnumeric
        data"* — and `CurveFitter.setStatusAndEsc`'s javadoc says the rest: ESC cannot be
        checked from the event thread. `ui/fitter.FitterWindow` starts that thread;
        `getFitCode` is read **here**, on the event thread, which is what `final int fitType`
        captures and why a `Choice` change during a long fit cannot alter the fit in flight.

        `catch (Exception ex) {IJ.log(""+ex);}` at `:262` wraps all three arms, and it
        catches **nothing from the fit**: the `Thread.start()` it guards returns immediately
        and everything the fit raises happens after the catch has gone out of scope. So the
        one arm with a handler is the one that cannot fail, which is the opposite of what the
        shape suggests.
        """
        from pyfiji.ij1.ij import IJ

        try:
            if source == BUTTONS[0]:                          # :247
                fit_type_code = curve_fitter.get_fit_code(    # :248
                    self.window.selected_fit())
                # `:249-257`. The thread is started by the window, for the reason
                # `ui/fitter.py` gives: ij1 touches its `TextArea` from the fit thread and
                # Qt forbids touching a widget from one, so the split is where the
                # transcription stops and the toolkit begins. The fit type is read **here**,
                # which is ij1's `final int fitType` and the whole point of the capture.
                self.window.start_fit(fit_type_code)          # :249-257
            elif source == BUTTONS[2]:                        # :258
                self.apply_function()                         # :259
            else:                                             # :260
                self.open()                                   # :261
        except Exception as error:                            # :262
            IJ.log("" + str(error))                           # :262


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:361`'s `tools04`, a bare class name and
#: therefore an argument of `""`. `MENU_ROWS` and not `MENU_GAPS` as of
#: [#588](https://github.com/aseeber/PyFiji/issues/588).
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Curve Fitting...": "",                           # IJ_Props.txt:361 tools04
}

#: The class that label runs — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = Fitter
