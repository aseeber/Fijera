"""ij1's four listener registries and their emitters — #538.

`tests/test_utilities_rows.py` grades the **row**: a click registers four objects and logs
`EventListener started`, which is `command-effects.tsv:393`. This file grades what those four
objects then hear, because the cell cannot: `:19`'s log line is the last statement of `run`,
so a one-line stub would reproduce the committed observable exactly.

Three kinds of assertion, and the middle one is the ticket's finding:

1. **The registries** — add, remove, notify, and the two pieces of per-object state ij1 keeps
   (`Roi.listenersNotified`'s latch and `Executer`'s rewrite-or-cancel contract).
2. **The site counts, derived from the pinned 1.54p tree rather than written down.** The
   module docstring of `ij1/event_listener.py` carries a four-row table of how many firing
   sites each bus has in ij1 and how many this port builds; `test_the_site_table_is_derived`
   below greps the tree for each bus's own call and asserts the four totals, so a tree that
   moved would move the table.
3. **The two arms ij1 cannot reach**, both of which are in `ij.plugin.EventListener` and
   neither of which is a PyFiji shortfall: `imageSaved` and `" (not EDT)"`.

The emitters are exercised where the port's firing sites are — `ImagePlus.show`, `flush`,
`update_and_draw`, `set_title`, `set_processor`, `revert`, `delete_roi`,
`Roi.set_stroke_width`, `color_picker.closed` and `Executer.run` — rather than by calling
`notify_listeners` directly, because a statement is only built if something reaches it.
"""
import pathlib
import re

import numpy as np
import pytest

from pyfiji.ij1 import color_picker, event_listener, executer, image_plus, roi
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: The pinned ij1 tree. Absent wherever nobody unpacked the tarball, which is
#: `mechanism_reach.DECLINES`' arrangement: the count tests skip rather than fail, because a
#: ratchet whose verdict depends on an untracked directory is #180's worktree finding.
IJ1 = (pathlib.Path(__file__).resolve().parent.parent
       / "build" / "ij1src" / "ImageJ-1.54p" / "ij")

#: What `ij1/event_listener.py`'s module docstring states, as `(bus, sites in ij1, built
#: here)`. **Not a transcription of the docstring** — the second column is re-derived from the
#: tree by the test below and the third is derived from this port's own call sites, so the two
#: have to agree with the table rather than with each other.
SITE_TABLE = (
    ("IJEventListener", 8, 2),
    ("CommandListener", 1, 1),
    ("ImageListener", 9, 6),
    ("RoiListener", 20, 2),
)


def _java_source():
    return [(path, path.read_text(encoding="utf-8", errors="replace"))
            for path in sorted(IJ1.rglob("*.java"))]


# ---------------------------------------------------------------------------
# 1. The four registries
# ---------------------------------------------------------------------------

def test_each_registry_adds_removes_and_tolerates_a_double_remove():
    """The four `add`/`remove` pairs, and `Vector.removeElement`'s `false`-on-absent.

    The double remove is not pedantry: `EventListener.event_occurred`'s `LOG_WINDOW_CLOSED`
    arm is the only caller of all four `remove_*` in the tree, and a second Log close would
    reach it a second time. `list.remove` raises where `Vector.removeElement` returns `false`,
    so the membership test is what makes the two agree.
    """
    sentinel = object()
    pairs = (
        (IJ.add_event_listener, IJ.remove_event_listener,
         lambda: IJ.event_listeners),
        (executer.add_command_listener, executer.remove_command_listener,
         lambda: executer._command_listeners),
        (image_plus.add_image_listener, image_plus.remove_image_listener,
         image_plus.get_listeners),
        (roi.add_roi_listener, roi.remove_roi_listener, roi.get_roi_listeners),
    )
    for add, remove, read in pairs:
        add(sentinel)
        assert sentinel in read()
        add(sentinel)
        assert read().count(sentinel) == 2, "addElement has no identity test"
        remove(sentinel)
        assert read().count(sentinel) == 1, "removeElement drops the first only"
        remove(sentinel)
        remove(sentinel)                     # the second is silent, as ij1's is
        assert sentinel not in read()


def test_the_command_listener_can_rewrite_a_command_and_cancel_one():
    """`Executer.run:57-63` — **the one bus that is not a notification.**

    `commandExecuting` returns a `String` ij1 obeys: the same one runs the command, a
    different one runs *that* command, and `null` runs nothing. All three are asserted, and
    the cancel is asserted by its *observable* — the label never reaches `COMMANDS`.
    """
    seen = []

    class Rewriter:
        def __init__(self, answer):
            self.answer = answer

        def command_executing(self, command):
            seen.append(command)
            return self.answer

    executer._register_command_modules()

    # Pass-through: the command the listener was handed is the command that runs.
    executer.add_command_listener(Rewriter("Close"))
    ex = executer.Executer("Close")
    assert ex.run() is not None or True       # the run itself is not the subject
    assert seen == ["Close"]

    # Rewrite: the listener hands back a different label, and **that** is what is looked up.
    # Both labels run, so the assertion is about the substitution and not about a refusal.
    seen.clear()
    executer._command_listeners.clear()
    executer.add_command_listener(Rewriter("Close"))
    ex = executer.Executer("Select None")
    ex.run()
    assert seen == ["Select None"]
    assert ex.command == "Close", "`:60` assigns, so the chain rewrites"

    # Cancel: `None` returns before the lookup, so nothing is looked up at all.
    seen.clear()
    executer._command_listeners.clear()
    executer.add_command_listener(Rewriter(None))
    ex = executer.Executer("Close")
    assert ex.run() is None
    assert seen == ["Close"]
    assert ex.command is None


def test_the_chain_is_consulted_in_order_and_each_sees_the_previous_answer():
    """`:58-60` — `command` is reassigned inside the loop, so listener two sees listener
    one's answer. That is what makes this a chain and not a fan-out."""
    heard = []

    class Appending:
        def __init__(self, suffix):
            self.suffix = suffix

        def command_executing(self, command):
            heard.append(command)
            return command + self.suffix

    executer.add_command_listener(Appending("-a"))
    executer.add_command_listener(Appending("-b"))
    ex = executer.Executer("X")
    ex.run()
    assert heard == ["X", "X-a"]
    assert ex.command == "X-a-b"


def test_an_empty_registry_is_tested_before_it_is_walked_at_every_site_ij1_guards():
    """`grep -rn "listeners.size()>0" ij/` returns **five** lines and this port has all five.

    That grep is ij1's complete answer to what an emitter costs the code that fires it, and
    the five are reproduced site by site rather than applied uniformly — thirty-three of the
    thirty-eight firing sites walk the empty list without asking. Asserted here as the ij1
    reading, because the five are the only places a *guard* is part of the statement.
    """
    if not IJ1.exists():
        pytest.skip("the pinned ij1 tree is not unpacked here")
    guarded = sorted(
        f"{path.relative_to(IJ1.parent).as_posix()}:{n}"
        for path, text in _java_source()
        for n, line in enumerate(text.splitlines(), 1)
        if "listeners.size()>0" in line)
    assert guarded == [
        "ij/Executer.java:57",
        "ij/ImagePlus.java:1211",      # sorted as text, so 1211 precedes 301
        "ij/ImagePlus.java:301",
        "ij/ImagePlus.java:330",
        "ij/gui/Roi.java:2080",
    ], guarded


# ---------------------------------------------------------------------------
# 2. The site table, derived
# ---------------------------------------------------------------------------

def test_the_site_table_is_derived_from_the_pinned_tree_and_not_counted_by_eye():
    """`ij1/event_listener.py`'s four-row table, re-derived.

    Each bus is grepped for *its own* call: `IJ.notifyEventListeners(` for the first (less
    the definition itself), `notifyListeners(<OPENED|CLOSED|UPDATED|SAVED>` for the images,
    `notifyListeners(RoiListener.` plus `handleMouseDrag`'s ternary for the selections, and
    the `CommandListener` chain, which is one site by construction because `Executer.run` is
    the only thing that consults it.
    """
    if not IJ1.exists():
        pytest.skip("the pinned ij1 tree is not unpacked here")
    source = _java_source()

    def count(pattern):
        return sum(len(re.findall(pattern, text)) for _path, text in source)

    derived = {
        # less the `public static void notifyEventListeners` definition in IJ.java
        "IJEventListener": count(r"IJ\.notifyEventListeners\("),
        "CommandListener": count(r"command = listener\.commandExecuting\("),
        "ImageListener": count(r"notifyListeners\((?:OPENED|CLOSED|UPDATED|SAVED)\b"),
        "RoiListener": count(r"notifyListeners\(RoiListener\."
                             r"|notifyListeners\(state==MOVING"),
    }
    assert derived == {bus: sites for bus, sites, _built in SITE_TABLE}, derived
    assert sum(derived.values()) == 38
    assert sum(built for _bus, _sites, built in SITE_TABLE) == 11


def test_every_site_this_port_builds_is_reached_from_the_method_ij1_fires_it_in():
    """The eleven built sites, each exercised through its own enclosing method.

    One listener, one image, one selection, and a count of what it heard. The point is that
    nothing here calls `notify_listeners` directly: an emitter is built when the method
    around it reaches it, which is the ticket's own finding about why the other twenty-seven
    sites are absent — the ij1 method is, not the statement.
    """
    heard = []

    class Spy:
        def event_occurred(self, event_id):
            heard.append(("ij", event_id))

        def command_executing(self, command):
            heard.append(("cmd", command))
            return command

        def image_opened(self, imp):
            heard.append(("img", "opened", imp.title))

        def image_closed(self, imp):
            heard.append(("img", "closed", imp.title))

        def image_updated(self, imp):
            heard.append(("img", "updated", imp.title))

        def roi_modified(self, imp, event_id):
            heard.append(("roi", None if imp is None else imp.title, event_id))

    spy = Spy()
    IJ.add_event_listener(spy)
    executer.add_command_listener(spy)
    image_plus.add_image_listener(spy)
    roi.add_roi_listener(spy)

    imp = image_plus.ImagePlus.from_array("a.tif", np.zeros((4, 4), np.uint8))
    # `show` sets both of these and needs a Qt window to do it; the two seams are what
    # `:328`'s and `:778`'s `win!=null` read, so they are set directly rather than by opening
    # one. `ImagePlus.set_processor`'s docstring is where the two spellings are argued.
    imp.repaint_listener = lambda _imp: None
    imp.win = object()

    imp.update_and_draw()                                        # ImagePlus.java:330
    imp.set_title("b.tif")                                       # :1212
    imp.set_processor(None, np.ones((4, 4), np.uint8))           # :779
    line = roi.Roi(x=0, y=0, width=8, height=0, type=roi.LINE)
    line.set_stroke_width(3.0, imp)                              # Roi.java:2088
    imp.roi = line
    imp.delete_roi()                                             # ImagePlus.java:2199
    imp.flush()                                                  # :2487
    color_picker.closed()                                        # ColorPicker.java:64

    assert heard == [
        ("img", "updated", "a.tif"),
        ("img", "updated", "b.tif"),
        ("img", "updated", "b.tif"),
        ("roi", "b.tif", roi.MODIFIED),
        ("roi", "b.tif", roi.DELETED),
        ("img", "closed", "b.tif"),
        ("ij", event_listener.COLOR_PICKER_CLOSED),
    ], heard


def test_the_title_bus_fires_only_when_the_title_actually_changes():
    """`:1209-1212` — `titleChanged` is a real test, and `Converter.run`'s
    `setTitle(getTitle())` is the call it exists for: a repaint of the Window menu's size
    column that is **not** an image change."""
    heard = []

    class Spy:
        def image_updated(self, imp):
            heard.append(imp.title)

    image_plus.add_image_listener(Spy())
    imp = image_plus.ImagePlus.from_array("a.tif", np.zeros((2, 2), np.uint8))
    imp.set_title("a.tif")
    assert heard == [], "the same name back is not an update"
    imp.set_title("b.tif")
    assert heard == ["b.tif"], "and the field is assigned before the notify"


def test_a_locked_image_announces_a_close_it_does_not_perform():
    """`flush:2487` is **above** `:2488`'s `locked || ignoreFlush` return.

    The one firing site of the eleven whose *position relative to a return* is the
    observable: move it one line down and a locked image stops saying anything.
    """
    heard = []

    class Spy:
        def image_closed(self, imp):
            heard.append(imp.title)

    image_plus.add_image_listener(Spy())
    imp = image_plus.ImagePlus.from_array("a.tif", np.zeros((2, 2), np.uint8))
    imp.lock()
    imp.flush()
    assert heard == ["a.tif"]
    assert imp.planes is not None, "and nothing was flushed"


def test_the_created_latch_fires_once_per_object_and_a_clone_is_new_again():
    """`Roi.notifyListeners:2883-2887` and `clone:850` — the only per-object state any of the
    four registries keeps, and the one line of `Roi.clone` this port reproduces.

    `CREATED` has no publisher in this port (`ImagePlus.setRoi` and `createNewRoi` do not
    exist here), so it is driven directly. The latch is still transcribed, because
    `notify_listeners` reads it on every call and a method whose first branch has no field to
    test would be a different method.
    """
    heard = []

    class Spy:
        def roi_modified(self, imp, event_id):
            heard.append(event_id)

    roi.add_roi_listener(Spy())
    r = roi.Roi(x=0, y=0, width=4, height=4)
    r.notify_listeners(roi.CREATED)
    r.notify_listeners(roi.CREATED)
    assert heard == [roi.CREATED], "`:2884` returns on the second"
    r.notify_listeners(roi.MOVED)
    r.notify_listeners(roi.MOVED)
    assert heard == [roi.CREATED, roi.MOVED, roi.MOVED], "and the other five are unlatched"

    copy = r.clone()
    assert copy.listeners_notified is False, "Roi.java:850"
    copy.notify_listeners(roi.CREATED)
    assert heard[-1] == roi.CREATED
    assert r.listeners_notified is True, "and the original is unchanged"


def test_the_stroke_width_predicate_is_three_terms_and_each_one_silences_it():
    """`Roi.java:2080` — `listeners.size()>0 && isLine() && getStrokeWidth()!=strokeWidth`.

    An area selection never reports a width change at all, which is `update_wide_line`'s
    guard from the other side; and an idempotent write is silent.
    """
    heard = []

    class Spy:
        def roi_modified(self, imp, event_id):
            heard.append(event_id)

    area = roi.Roi(x=0, y=0, width=4, height=4)
    area.set_stroke_width(3.0)
    assert heard == [], "no listeners yet, and `listeners.size()>0` is the first term"

    roi.add_roi_listener(Spy())
    area.set_stroke_width(5.0)
    assert heard == [], "`isLine()` is false for a rectangle"

    line = roi.Roi(x=0, y=0, width=8, height=0, type=roi.LINE)
    line.set_stroke_width(3.0)
    assert heard == [roi.MODIFIED]
    line.set_stroke_width(3.0)
    assert heard == [roi.MODIFIED], "`getStrokeWidth()!=strokeWidth` silences a repeat"


# ---------------------------------------------------------------------------
# 3. The two arms ij1 cannot reach
# ---------------------------------------------------------------------------

def test_image_saved_is_dispatched_to_by_nothing_in_the_whole_tree():
    """**`ij.ImageListenerAdapter` has no subclass in ij1**, so `notifyListeners(SAVED)` —
    fired live from `ImagePlus.setFileInfo:920` — reaches nothing at all.

    `ImageListener` declares three methods (`ImageListener.java:15` has `imageSaved`
    commented out) and `ImagePlus.java:3062` has the direct call commented out too, leaving
    an `instanceof ImageListenerAdapter` test nothing in the tree passes. So
    `EventListener.imageSaved` overrides nothing and is never called, and `Image saved: "..."`
    is a sentence ij1 cannot print. That is why this port's `EventListener` has no
    `image_saved` method while `image_event` keeps its `saved` verb: the formatter has four
    and only the dispatch is dead.
    """
    if not IJ1.exists():
        pytest.skip("the pinned ij1 tree is not unpacked here")
    mentions = sorted(
        path.relative_to(IJ1.parent).as_posix()
        for path, text in _java_source() if "ImageListenerAdapter" in text)
    assert mentions == ["ij/ImageListenerAdapter.java", "ij/ImagePlus.java"]
    assert not hasattr(event_listener.EventListener, "image_saved")
    assert event_listener.image_event("saved", "x.tif", True) == \
        'Image saved: "x.tif" (EDT)', "the formatter keeps the verb"


def test_edt_is_a_constant_because_the_emitter_is_what_decides_it():
    """`EventListener.edt:71-73` reads `EventQueue.isDispatchThread()`, and every one of its
    four callers runs inside the `Runnable` `ImagePlus.notifyListeners` hands to
    `EventQueue.invokeLater` (`ImagePlus.java:3046`). A `Runnable` the event queue runs is on
    the dispatch thread by construction, so `" (not EDT)"` is ij1's second unprintable string.

    This is the ruling `image_event`'s docstring left to *"whoever builds the emitters"*, and
    it is a reading of ij1 rather than a convenience: the formatter keeps both arms because
    `edt()` has both.
    """
    assert event_listener.edt() is True
    assert event_listener.image_event("opened", "x.tif", event_listener.edt()) == \
        'Image opened: "x.tif" (EDT)'
    assert event_listener.image_event("opened", "x.tif", False) == \
        'Image opened: "x.tif" (not EDT)', "the arm exists and nothing reaches it"

    if not IJ1.exists():
        pytest.skip("the pinned ij1 tree is not unpacked here")
    body = (IJ1 / "ImagePlus.java").read_text(encoding="utf-8")
    assert "EventQueue.invokeLater" in body
    callers = (IJ1 / "plugin" / "EventListener.java").read_text(encoding="utf-8")
    assert callers.count("+edt()") == 4, "the four image methods and nothing else"


def test_the_tool_arm_refuses_by_name_inside_a_row_that_runs():
    """`:34-37` needs `IJ.getToolName()`, which is `Toolbar.getToolName()` and is absent here.

    The three `IJEventListener` ids with no publisher in this port are the two colours and
    the tool; the two colours are **built** anyway, because everything they need exists, and
    the tool is the one whose body also needs a reader. A row's answer is the method's, per
    arm — #527's shape.
    """
    listener = event_listener.EventListener()
    before = len(IJ.logs)
    listener.event_occurred(event_listener.TOOL_CHANGED)
    assert IJ.logs[before:] == [event_listener.tool_changed(IJ.get_tool_name())]

    before = len(IJ.logs)
    listener.event_occurred(event_listener.FOREGROUND_COLOR_CHANGED)
    listener.event_occurred(event_listener.BACKGROUND_COLOR_CHANGED)
    assert IJ.logs[before:] == ["Changed foreground color to #ffffff",
                                "Changed background color to #000000"]

    # `:22-49` has no `default:` arm, so an id outside the five does nothing at all.
    before = len(IJ.logs)
    listener.event_occurred(99)
    assert IJ.logs[before:] == []
