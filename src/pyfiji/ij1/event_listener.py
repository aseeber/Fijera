"""TRANSCRIPTION — ij/plugin/EventListener.java, `Plugins > Utilities > Monitor Events...`.

94 lines, one row, and **the row runs as of
[#538](https://github.com/aseeber/PyFiji/issues/538)**. It was the only one of that submenu's
seven refusing rows whose whole recorded observable PyFiji already had
(`command-effects.tsv:393` records `wins=Results|Log; log=EventListener started \\n` and
`IJ.log` is built), and what stopped it was the four statements above that line:

    :15  IJ.addEventListener          ij.IJEventListener   colour, tool, log-window events
    :16  Executer.addCommandListener  ij.CommandListener   every command a click runs
    :17  ImagePlus.addImageListener   ij.ImageListener     opened / closed / updated / saved
    :18  Roi.addRoiListener           ij.RoiListener       six ROI transitions
    :19  IJ.log("EventListener started")

All four registries are now in the classes ij1 keeps them in — `ij.Ij.event_listeners`,
`executer._command_listeners`, `image_plus._listeners`, `roi._listeners` — and so are the
firing sites of each, at every ij1 statement whose enclosing method this port has. `run`
below subscribes and logs; the nine sentences this module has carried since #321 stop being
formatters nothing calls.

WHY THE MECHANISM WAS NAMED AT THE REGISTRY, AND WHAT THAT BOUGHT
=================================================================
#321 named the gap `a listener registry` rather than naming four emitters, on the argument
that four lists with no publishers would be *"a click that registers four objects and hears
nothing, for ever"* — [#141](https://github.com/aseeber/PyFiji/issues/141)'s eleven-row defect
and worse than a refusal under ADR 0018 §2. That ruling held and is what this landing had to
satisfy: **eleven of ij1's thirty-eight firing sites are built with the four lists**, so the
click hears something on all four buses. The count by bus is the honest shape of it, and it
is lopsided. Every figure here is derived and not counted by eye —
`tests/test_event_listener.py` greps the pinned 1.54p tree for each bus's own call and
asserts the four totals, so a tree that moved would move this table:

    bus                sites in ij1   sites built here   what the rest are waiting on
    IJEventListener         8               2            Toolbar.setTool / set*Color
    CommandListener         1               1            --
    ImageListener           9               6            draw(x,y,w,h), setFileInfo,
                                                         CompositeImage.reset
    RoiListener            20               2            drag and arrow-key handlers, the
                                                         PolygonRoi family, ImagePlus.setRoi
                          ---             ---
                           38              11

Each absent site is absent for the same reason: **the ij1 method that fires it is not
transcribed here**, not the statement inside it. That is a different fact from the one #321
recorded and it is the finding this ticket leaves behind — an emitter is never the unit of
work, the method around it is, and a registry lands when the methods that fire it already did.

THREE THINGS THE EMITTERS MEASURE THAT READING THE REGISTRIES WOULD NOT
=======================================================================
**1. Two of ij1's own arms are dead, and both are in this class.**
`ImagePlus.notifyListeners`' `SAVED` case (`ImagePlus.java:3062-3065`) has
`listener.imageSaved(imp)` commented out and dispatches only to an `ij.ImageListenerAdapter`
— and `grep -rn "ImageListenerAdapter" ij/` over the whole 1.54p tree answers with that
class's own file and those two lines and nothing else, so the adapter has no subclass. This
class `implements ImageListener`, which declares three methods and has
`//default void imageSaved(ImagePlus imp) { }` commented out at `ImageListener.java:15`. So
`imageSaved` (`:67-69`) **overrides nothing and is never called**: `Image saved: "..."` is a
sentence ij1 cannot print. The row's observable is eight sentences, not nine.

**2. `edt()` is a constant, and the emitter is what makes it one.** `ImagePlus
.notifyListeners` runs its loop inside `EventQueue.invokeLater`, so the four image callbacks
run **on** the dispatch thread by construction and `EventQueue.isDispatchThread()` is true
every time `edt()` asks. `" (not EDT)"` is the second string ij1 cannot print. `edt` below is
that measurement, and it is the ruling `image_event` left to *"whoever builds the emitters"*.

**3. The four buses disagree about threading and about cost.** Three call their listeners on
the caller's thread and `ImagePlus`'s defers; and `grep -rn "listeners.size()>0" ij/` over
the whole tree returns **five** lines, which is ij1's complete answer to what an emitter
costs the code that fires it: `ImagePlus.java:301` and `:330` (the two a filter reaches once
per slice), `:1211` (a rename), `Roi.java:2080` (the Line Width widget, dragged), and
`Executer.java:57` — the chain above every command in the application. Thirty-three of the
thirty-eight sites walk the empty list without asking. The guard is reproduced at each of the
five and added at none of the others, because where ij1 thought the cost was worth a test is
itself the measurement.

WHAT IS NOT TRANSCRIBED
=======================
* `:28-33`'s `Toolbar.getForegroundColor()`/`getBackgroundColor()` reads. `colour_changed`
  takes the packed ARGB value instead, which is what `Color.getRGB()` returns — see its
  docstring for why the substring is safe. Nothing in this port calls `eventOccurred` with a
  colour id, because nothing in this port has a colour **setter**; `ij1/color_picker.py`'s
  docstring is where that absence lives.
* `:67-69`'s `imageSaved`, which ij1 cannot reach. Not an omission and not a stub: the
  method is absent because the interface it would implement does not declare it, which is
  exactly `ij.ImageListener`'s own shape. `image_event`'s `saved` verb is kept, because the
  **formatter** has four verbs in ij1 and only the dispatch is dead.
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

def edt():
    """`EventListener.edt()`, EventListener.java:71-73 — and **its answer never varies.**

        private String edt() {
            return EventQueue.isDispatchThread()?" (EDT)":" (not EDT)";
        }

    Private, and called from exactly the four `ImageListener` methods. Every one of those
    runs inside the `Runnable` that `ImagePlus.notifyListeners` hands to
    `EventQueue.invokeLater` (`ImagePlus.java:3046`), and a `Runnable` the event queue runs
    is by construction running on the event dispatch thread — so `isDispatchThread()` is
    true every time this is asked and **`" (not EDT)"` is a string ij1 cannot print.**

    That is the ruling `image_event`'s docstring left to *"whoever builds the emitters"*,
    and it is a reading of ij1 rather than a convenience for a port with no EDT: the
    constant is ij1's, derived from where its emitter puts the callback. PyFiji calls the
    same callbacks inline (ADR 0009 §4; `ImagePlus.notify_listeners` is where the divergence
    is stated), which would make the question unanswerable if it had to be asked — so it is
    answered the one way ij1 ever answers it, here, in the method that asks.

    `image_event` keeps both arms because `edt()` has both. This returns the boolean rather
    than the string so the formatter stays the only place a string is built, which is
    `colour_changed`'s arrangement with `Color.getRGB`.
    """
    return True                                                        # :72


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
    the four are why `run` is five statements long: the class's work is done by callbacks.

        public class EventListener implements PlugIn, IJEventListener, ImageListener,
                                              RoiListener, CommandListener

    **The four interfaces are not four equal things.** `CommandListener.commandExecuting`
    returns a value ij1 obeys; the other three return `void`. So this one object is three
    observers and one filter, and `Executer.run` consults it *before* deciding what to run —
    which is why `command_executing` below returns a pair and the others return a string.

    `ImageListener` declares three methods here and the class writes four (`:52-69`); the
    fourth, `imageSaved`, overrides nothing and is dispatched to by nothing. The module
    docstring has the grep. It is absent below rather than present and dead, because a method
    that implements no interface and has no caller is not a transcription of anything.
    """

    def run(self, arg):
        """run(String), EventListener.java:14-20 — four subscriptions and a log line.

            IJ.addEventListener(this);
            Executer.addCommandListener(this);
            ImagePlus.addImageListener(this);
            Roi.addRoiListener(this);
            IJ.log("EventListener started");

        The argument is ignored in ij1: the props entry is a bare class name, so `Executer`
        sends `""`.

        **Clicking the row twice subscribes twice**, in ij1 and here: `addElement` has no
        identity test and `getInstance` has no counterpart in this class — unlike every
        `PlugInFrame` in the tree, which is what makes this row the one in its submenu with
        no window to bring to the front. A second click therefore doubles every line the
        session logs. Reproduced rather than guarded: ADR 0005, and a guard would be the
        kind of improvement that makes the port diverge in the user's favour.

        The committed cell is `command-effects.tsv:393` — `wins=Results|Log;
        log=EventListener started \\n` — and it is the **last** statement that produces it,
        so a click whose four subscriptions silently did nothing would grade identically.
        That is why `tests/test_event_listener.py` asserts the four registries' contents
        after the click and not only the line: #150's landing rule asks for the cell, and
        the cell cannot tell this row from a one-line stub.
        """
        from pyfiji.ij1 import executer, image_plus, roi
        from pyfiji.ij1.ij import IJ

        IJ.add_event_listener(self)                                    # :15
        executer.add_command_listener(self)                            # :16
        image_plus.add_image_listener(self)                            # :17
        roi.add_roi_listener(self)                                     # :18
        IJ.log("EventListener started")                                # :19

    def event_occurred(self, event_id):
        """eventOccurred, EventListener.java:22-49 — the `IJEventListener` switch.

        Five arms, and **the fifth is not a report — it is this class's whole exit**
        (`:41-47`): a closing Log window makes it unsubscribe from all four registries and
        say so on the status bar. There is no other way a `Monitor Events...` session stops,
        which is what makes `ui/text_window.close`'s `Log` arm the one statement in this port
        that can end one.

        `:38-40`'s `COLOR_PICKER_CLOSED` and `:41-47`'s `LOG_WINDOW_CLOSED` are the two arms
        with a publisher here; `:24-33`'s two colour arms and `:34-37`'s tool arm have none,
        because `ij1/toolbar.py` has no `setTool` and no colour setter. The two colour arms
        are built anyway, because everything they need exists — an arm is not absent because
        nothing reaches it today. The tool arm is the one of the three that also needs a
        **reader** this port lacks, and it refuses by name inside a row that runs, which is
        the shape #527 established: the row's answer is the method's, per arm.

        **There is no `default:` arm**, so an id outside the five does nothing at all — not
        an error and not a log line. `elif` chains reproduce that for free; it is stated
        because `roi_modified` twelve lines down has the same shape and the *opposite*
        answer, printing `"UNKNOWN"` for an id it does not know.
        """
        from pyfiji.ij1 import executer, image_plus, roi, toolbar
        from pyfiji.ij1.ij import IJ

        if event_id == FOREGROUND_COLOR_CHANGED:                       # :24
            # `:25`'s `Toolbar.getForegroundColor().getRGB()`. `toolbar.FOREGROUND_COLOR` is
            # an `(r, g, b)` triple where ij1 has a `java.awt.Color`, so the pack to the
            # ARGB int `getRGB` returns is done here — `colour_changed` wants that int and
            # its docstring says why.
            IJ.log(colour_changed("foreground",                        # :27
                                  _packed_rgb(toolbar.FOREGROUND_COLOR)))
        elif event_id == BACKGROUND_COLOR_CHANGED:                     # :28
            IJ.log(colour_changed("background",                        # :32
                                  _packed_rgb(toolbar.BACKGROUND_COLOR)))
        elif event_id == TOOL_CHANGED:                                 # :34
            # `:35`'s `IJ.getToolName()` is `Toolbar.getToolName()` (`IJ.java:1698-1699`),
            # and neither exists in this port: `ij1/toolbar.py` has `TOOL_NAMES`, which
            # `tool_changed` below is at pains to say is a *different* list — twelve
            # capitalised button names against the lower-case answers of `Toolbar.getName`'s
            # switch (`Toolbar.java:825`), which is what the suffix test reads. So the arm
            # refuses by name rather than guessing a spelling the `"Tool"` test would
            # mis-answer. It is also unreachable: the three `IJEventListener` ids with no
            # publisher here are this one and the two colours, and this is the only one of
            # the three whose *body* needs something the port lacks.
            raise NotTranscribed(
                "IJ.getToolName (IJ.java:1698-1699), which is Toolbar.getToolName and "
                "answers a built-in tool's name in lower case off Toolbar.getName's switch "
                "(Toolbar.java:825) — ij1/toolbar.py has the twelve capitalised button "
                "names of TOOL_NAMES and not that switch, and tool_changed's suffix test "
                "reads the lower-case spelling")
        elif event_id == COLOR_PICKER_CLOSED:                          # :38
            IJ.log(color_picker_closed())                              # :39
        elif event_id == LOG_WINDOW_CLOSED:                            # :41
            IJ.remove_event_listener(self)                             # :42
            executer.remove_command_listener(self)                     # :43
            image_plus.remove_image_listener(self)                     # :44
            roi.remove_roi_listener(self)                              # :45
            IJ.show_status(log_window_closed_status())                 # :46

    def image_opened(self, imp):
        """imageOpened, EventListener.java:52-54 — `IJ.log("Image opened: \\""+...)`."""
        from pyfiji.ij1.ij import IJ

        IJ.log(image_event("opened", imp.title, edt()))                # :53

    def image_closed(self, imp):
        """imageClosed, EventListener.java:57-59."""
        from pyfiji.ij1.ij import IJ

        IJ.log(image_event("closed", imp.title, edt()))                # :58

    def image_updated(self, imp):
        """imageUpdated, EventListener.java:62-64.

        **The noisiest of the four by a long way**, because six of this port's firing sites
        send `UPDATED` and two send anything else. `ImagePlus.set_title`'s docstring is the
        one worth reading beside this: a rename is an `Image updated:` line.
        """
        from pyfiji.ij1.ij import IJ

        IJ.log(image_event("updated", imp.title, edt()))               # :63

    # `:67-69`'s `imageSaved` is absent: `ij.ImageListener` does not declare it
    # (`ImageListener.java:15` has it commented out) and `ImagePlus.notifyListeners`' SAVED
    # arm dispatches only to an `ImageListenerAdapter`, which has no subclass in the tree.
    # The module docstring has the grep. `image_event`'s `saved` verb stays, because the
    # formatter has four and only the dispatch is dead.

    def command_executing(self, command):
        """commandExecuting, EventListener.java:75-78 — **and it is in the control flow.**

        `command_executing` below this class is the formatter and returns the pair; this is
        the interface method `Executer.run` calls, and what it returns decides what runs. It
        returns its argument, so this listener observes and never interferes — which is what
        makes it safe for `Executer` to consult on every click.
        """
        from pyfiji.ij1.ij import IJ

        sentence, passed_through = command_executing(command)          # :76-77
        IJ.log(sentence)                                               # :76
        return passed_through                                          # :77

    def roi_modified(self, imp, event_id):
        """roiModified, EventListener.java:80-91.

        `imp` is ij1's `img` parameter and may be `None`: `Roi.notifyListeners` reads its
        own `imp` back reference, which this port's value-object `Roi` does not carry, so
        the firing site passes one when it has one and `Roi.set_stroke_width` has none.
        `:90`'s null test prints the empty string for exactly that case.
        """
        from pyfiji.ij1.ij import IJ

        IJ.log(roi_modified(None if imp is None else imp.title,        # :90
                            event_id))


def _packed_rgb(colour):
    """`java.awt.Color.getRGB()` over an `(r, g, b)` triple — alpha 255 in the top byte.

    NOT ij1's: ij1 has a `Color` and asks it. ADR 0007 makes a colour three ints here, so
    the pack has to live somewhere, and it lives next to its one caller rather than inside
    `colour_changed` — that function's whole argument is that it takes **what `getRGB`
    returns**, and folding the pack into it would make the eight-character guarantee its
    own claim instead of `java.awt.Color`'s.
    """
    r, g, b = colour
    return (0xFF << 24) | (r << 16) | (g << 8) | b


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it **runs** as of
#: [#538](https://github.com/aseeber/PyFiji/issues/538) — `MENU_ROWS` where this module
#: carried `MENU_GAPS` from #321 to #538.
MENU_ROWS = {
    "Monitor Events...": "",   # IJ_Props.txt utilities05
}

MENU_COMMAND = EventListener
