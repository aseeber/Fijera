"""TRANSCRIPTION — ij/plugin/EventListener.java, `Plugins > Utilities > Monitor Events...`.

94 lines, one row, and it is the only one of that submenu's **seven refusing** rows whose whole
recorded observable PyFiji has (the eighth, `Find Commands...`, has its window and runs):
`command-effects.tsv:393` records
`wins=Results|Log; log=EventListener started \\n`, and `IJ.log` is built (`ij.py:788`). What
stops it is one statement above that line — `IJ.addEventListener(this)` (`:15`), the first of
four registries this class subscribes to and the only mechanism name
[#321](https://github.com/aseeber/PyFiji/issues/321) adds:

    :15  IJ.addEventListener          ij.IJEventListener   colour, tool, log-window events
    :16  Executer.addCommandListener  ij.CommandListener   every command a click runs
    :17  ImagePlus.addImageListener   ij.ImageListener     opened / closed / updated / saved
    :18  Roi.addRoiListener           ij.RoiListener       six ROI transitions
    :19  IJ.log("EventListener started")                   **built**

**The class is one subscription and nine sentences**, and the nine are transcribed below
because they are pure formatting and are the whole of what the row is *for*. What is absent
is not the strings — it is that nothing in PyFiji publishes an event for one to be built
from.

WHY THE MECHANISM IS THE REGISTRY AND NOT THE FOUR EMITTERS
===========================================================
Each `addXListener` in ij1 is three lines — a `Vector`, an `add`, and a `notify` loop
somewhere else. Building the four registries here without their emitters would give this row
a click that registers four objects and hears nothing, for ever: a row that reads as running
and does nothing, which is [#141](https://github.com/aseeber/PyFiji/issues/141)'s eleven-row
defect and strictly worse than a refusal (ADR 0018 §2 — `NotBuilt` is *"wait for a ticket"*
and silence is not an answer). So the gap is named at the **registry**, and the emitters are
named beside it, because a mechanism is what a row waits on and this row waits on all four
being real at once.

**The emitter side is the expensive half and it is measured**: `IJEventListener`'s five events
come out of `Toolbar` and the Log window, `ImageListener`'s four out of `ImagePlus.show`,
`close`, `updateAndDraw` and `FileSaver`, `RoiListener`'s six out of `Roi`'s own transitions,
and `CommandListener`'s one out of `Executer.runCommand` — where a listener may also **rewrite
or veto** the command it is handed (`:77` returns the command string, and returning `null`
cancels it). That last one is a control-flow contract, not a notification, and it is why
`Executer.addCommandListener` is not the cheap member of the four: `ij1/executer.py`'s `run`
would gain a filter above every command in the tree.

WHAT THE ROW WOULD DO THE DAY THE REGISTRIES LAND, WHICH IS NOT NOTHING
=======================================================================
Two of the four buses have publishers PyFiji could serve today — `ui/toolbar.py` changes the
tool and the foreground colour, and `ImagePlus.show`/`close` already exist — so this row is
the one in its submenu whose mechanism is *partly* affordable. The other two are not: nothing
here closes a Log window (`:41-47`'s `LOG_WINDOW_CLOSED` is how this class **unsubscribes**,
so with no Log window the row would never stop listening), and PyFiji has no ROI transitions
to hear.

WHAT IS NOT TRANSCRIBED
=======================
* The four registries, ruled above.
* `:27` and every other `IJ.log` **call** — the sentences are returned from the builders below
  rather than logged, so they can be asserted with no `IJ`. `run` is the only method here that
  would log, and it refuses first. `profiler.plot_defaults_dialog`'s seam, one layer down.
* `:41-47`, the unsubscribe arm's four `removeXListener` calls. Its `IJ.showStatus` sentence
  **is** transcribed (`log_window_closed_status`), because it is the one string in the class
  that is not an `IJ.log` line and a reader comparing the two doors should find both.
* `:28-33`'s `Toolbar.getForegroundColor()`/`getBackgroundColor()` reads. `colour_changed`
  takes the packed ARGB value instead, which is what `Color.getRGB()` returns — see its
  docstring for why the substring is safe.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `ij.IJEventListener`'s five constants, `IJEventListener.java:8-13` — the values ij1's
#: switch at `:23-48` dispatches on. Declared here because this class is the only member of
#: the interface PyFiji transcribes, and a reader of the switch needs the names to mean
#: something — and it is the only class in ij1 that implements the interface at all:
#: `grep -rl "implements.*IJEventListener" ij/` answers with `ij/plugin/EventListener.java`
#: and nothing else. `Toolbar`, `IJ`, `TextWindow` and `ColorPicker` name it as *notifiers*.
#:
#: **The order is not the switch's order**, which is worth reading off the interface rather
#: than off this class: `EventListener.eventOccurred` tests foreground, background, tool,
#: picker, log-window, and the constants run 0, 1, 2, 3, 4 as foreground, background,
#: **picker, log-window, tool**. A transcription that numbered them by the order the arms
#: appear in would have `TOOL_CHANGED` at 2 and be wrong by two.
FOREGROUND_COLOR_CHANGED = 0
BACKGROUND_COLOR_CHANGED = 1
COLOR_PICKER_CLOSED = 2
LOG_WINDOW_CLOSED = 3
TOOL_CHANGED = 4

#: `ij.gui.RoiListener`'s six constants (`RoiListener.java:9-14`), and **the transcription is
#: the table below rather than these**: `roi_modified` prints the *name*, and `"UNKNOWN"` for
#: anything outside the set (`:81`), so the ids matter only as the switch's keys.
ROI_EVENT_NAMES = {
    1: "CREATED",       # :84
    2: "MOVED",         # :85
    3: "MODIFIED",      # :86
    4: "EXTENDED",      # :87
    5: "COMPLETED",     # :88
    6: "DELETED",       # :89
}

#: The mechanism this row waits on — **the one name this ticket adds** to
#: `tools/command_survey.py`'s `MECHANISM_NAMES`, as `a listener registry`. One sentence
#: naming one mechanism, `profiler.NOT_TRANSCRIBED`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "a listener registry — EventListener.run subscribes to four of them before it logs a "
    "line (IJ.addEventListener :15, Executer.addCommandListener :16, "
    "ImagePlus.addImageListener :17, Roi.addRoiListener :18) and PyFiji publishes no ij1 "
    "event at all, so building the four lists without their emitters would give this row a "
    "click that registers four objects and hears nothing for ever; the nine sentences it "
    "would log are transcribed in ij1/event_listener.py and graded by "
    "tests/test_event_listener.py")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def colour_changed(which, argb):
    """`:24-33` — *"Changed foreground color to #rrggbb"*, and its background twin.

        String c = Integer.toHexString(Toolbar.getForegroundColor().getRGB());
        c = "#"+c.substring(2);
        IJ.log("Changed foreground color to "+c);

    `which` is `"foreground"` or `"background"`; `argb` is what `java.awt.Color.getRGB()`
    returns — the colour with **alpha 255 in the top byte**, so `toHexString` is always
    exactly eight characters and `substring(2)` is always the six RGB digits. That is why
    ij1 can slice a hex string without padding it, and why this takes the packed int rather
    than a triple: the safety of the slice is a property of `getRGB`, and a caller handing
    over three components would have lost it.

    Java's `toHexString` is lower case, which `%06x` reproduces.
    """
    return f"Changed {which} color to #{argb & 0xFFFFFF:06x}"          # :25-27, :30-32


def tool_changed(name):
    """`:34-37` — *"Switched to the rectangle tool"*, or no suffix if the name says `Tool`.

        String name = IJ.getToolName();
        IJ.log("Switched to the "+name+(name.endsWith("Tool")?"":" tool"));

    The test is on the **exact** suffix `Tool`, capital T. `IJ.getToolName()` is
    `Toolbar.getToolName()` (`IJ.java:1698-1699`), which answers a built-in from
    `Toolbar.getName`'s switch in **lower case** — `"rectangle"` at `Toolbar.java:825` — so
    every built-in takes the `" tool"` arm, and what does not is a macro tool whose name a
    `plugins.config` or a `.ijm` supplied, `Circle_Tool` being ij1's own example
    (`NewPlugin.java`'s `macro-tool` template). `ij1/toolbar.TOOL_NAMES` is a *different*
    list — twelve capitalised names for the strip's buttons, read only by
    `tests/test_toolbar.py` — so it is not the table this suffix test is about.
    """
    suffix = "" if name.endswith("Tool") else " tool"                  # :36
    return f"Switched to the {name}{suffix}"


def color_picker_closed():
    """`:38-40` — one fixed string, and the shortest sentence in the class."""
    return "Color picker closed"                                       # :39


def log_window_closed_status():
    """`:46` — the unsubscribe arm's `IJ.showStatus`, and **not** an `IJ.log` line.

    It cannot be: this arm runs *because* the Log window is closing, so a log line would have
    nowhere to go. The other eight sentences here are `IJ.log`'s; this one is the status bar's,
    which is the class telling you it has stopped listening.
    """
    return "Log window closed; EventListener stopped"                  # :46


def image_event(verb, title, on_edt):
    """`:52-69` — the four `ImageListener` sentences, which differ only in one word.

        IJ.log("Image opened: \\""+imp.getTitle()+"\\""+edt());

    `verb` is `opened`, `closed`, `updated` or `saved`; the title is quoted with `\\"` inside
    the string and the EDT suffix is appended. One function where ij1 has four methods,
    because the four bodies are the same statement with a different word — and the *interface*
    is what has four members, which this module does not implement (there is nothing to
    implement it against).

    `edt()` (`:71-73`) is `" (EDT)"` or `" (not EDT)"` off `EventQueue.isDispatchThread()`.
    Passed in rather than read: PyFiji has no EDT, and Qt's GUI thread is the nearest
    analogue — a divergence for whoever builds the emitters to rule, and not one this
    formatter should decide.
    """
    suffix = " (EDT)" if on_edt else " (not EDT)"                      # :72
    return f'Image {verb}: "{title}"{suffix}'                          # :53


def command_executing(command):
    """commandExecuting, EventListener.java:75-78 — logs the command and **returns it**.

        IJ.log("Command executed: \\""+command+"\\" command");
        return command;

    Two things worth keeping. The sentence says *"executed"* where the method is
    `commandExecuting` and the call happens **before** the command runs, and it ends with a
    stray `" command"` after the closing quote — both ij1's, both reproduced (ADR 0005).

    And the return value is the `CommandListener` contract rather than a formality: a listener
    may hand back a different command string, or `null` to cancel it. This one returns its
    argument, so it observes and never interferes — which is what makes it safe for
    `Executer` to call on every click and what a PyFiji `executer.run` filter would have to
    honour. Returned as a pair so a caller gets both halves of the method.
    """
    return f'Command executed: "{command}" command', command           # :76-77


def roi_modified(title, event_id):
    """roiModified, EventListener.java:80-91 — *"ROI modified: <title>, MOVED"*.

        String type = "UNKNOWN";
        switch (id) { case CREATED: type="CREATED"; ... }
        IJ.log("ROI modified: "+(img!=null?img.getTitle():"")+", "+type);

    `"UNKNOWN"` is the initialiser and there is no `default:` arm (`:81`), so an id outside
    the six prints it — reproduced by `ROI_EVENT_NAMES.get(..., "UNKNOWN")`.

    A null image prints the **empty string** and not `null` (`:90`), so the sentence reads
    `"ROI modified: , DELETED"`. `title=None` is that case.
    """
    name = ROI_EVENT_NAMES.get(event_id, "UNKNOWN")                    # :81-89
    return f"ROI modified: {title if title is not None else ''}, {name}"   # :90


class EventListener:
    """EventListener, EventListener.java:12-94. `PlugIn` **and four listener interfaces**, and
    the four are why `run` is one line long in ij1 and refuses here: the class's work is done
    by callbacks, and a callback needs something to call it.
    """

    def run(self, arg):
        """run(String), EventListener.java:14-20.

        The argument is ignored in ij1: the props entry is a bare class name, so `Executer`
        sends `""`.

        **`:19`'s log line is below the refusal by four statements and PyFiji could write
        it**, which is stated rather than left to be noticed: reordering the method to log
        first would reproduce the committed cell's whole observable and leave the row a
        no-op. The cell is the *observable*, not the behaviour.
        """
        _refuse()                                                      # :15


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_GAPS` and no `MENU_ROWS` — `profiler`'s shape.
MENU_GAPS = {
    "Monitor Events...": NOT_TRANSCRIBED_SENTENCE,   # IJ_Props.txt utilities05
}
