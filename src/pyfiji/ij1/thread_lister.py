"""TRANSCRIPTION — ij/plugin/ThreadLister.java, `Plugins > Utilities > Threads`.

92 lines, one row, and **two of the three methods are pure string formatting over values
this runtime does not have**. [#321](https://github.com/aseeber/PyFiji/issues/321) files the
row under the window it ends at and rules the content divergence rather than leaving it:

    :21   listAllThreads(pw)      a java.lang.ThreadGroup tree     NOT TRANSCRIBED, ruled
    :22   new TextWindow(...)     a non-image top-level window     the row's mechanism

THE RULING, WHICH `the-scope-floor.md` §2 LEFT TO WHOEVER TOOK THIS ROW
======================================================================
`docs/wayfinder/the-scope-floor.md` §2 named this class and `ij.plugin.JavaProperties` as
*"the fuzzy boundary, named rather than ruled"* — both *"print JVM state"*, both have a
Python analogue with different values, so *"that is a **fidelity** question ... Whoever takes
those rows decides it"*. Decided, in one sentence that covers both rows:

> **A JVM fact is a divergence and an unbuilt PyFiji arm is a gap, and a row is filed under
> the gap.**

It is not new vocabulary. `imagej.version()` already answers ij1's
`"ImageJ "+VERSION+BUILD+"; Java "+System.getProperty("java.version")` with
`"PyFiji …/1.54p; Python …"` — a fact about this process where ij1 states one about its own
([#15](https://github.com/aseeber/PyFiji/issues/15)) — and `IJ.max_memory` answers `-Xmx`
with the machine's physical memory for the same reason. So the fidelity question was settled
twice before it was asked, and what this row adds is the *third* shape: a field with **no**
analogue at all.

**Three fields of the four this class prints per thread are Python's too**, measured against
`threading.Thread`: `getName` is `name`, `isDaemon` is `daemon`, `isAlive` is `is_alive()`.
`getPriority` has no counterpart — CPython threads carry no priority — and neither does
`ThreadGroup`, so `list_group`'s own two fields (`getName`, `getMaxPriority`) and the whole
recursion at `:67-68` describe a structure that does not exist here. The formatters below
therefore take `priority=None` and **drop the term**, which is the divergence made visible in
the output rather than filled with a number nobody measured. `CONTEXT.md`'s rule about a
figure with no oracle, applied to a text window.

WHY THE ROW IS FILED UNDER THE WINDOW AND NOT UNDER THE TREE
============================================================
ADR 0018 §2's axis is what a row **waits on**. The committed cell says what this click does
and it is one window: `command-effects.tsv:399` records `wins=Results|Threads` on both
specimens, 38 ms and 42 ms, and **not one character of the text** — `after_a` is the window
list and nothing else. So the thing a user does not get is the window; the thing they would
get *differently* is the text, and a divergence is recorded (ADR 0013's precedent) rather than
refused.

**Paying the window does not make this row faithful, and the sentence says so out loud** —
`tools/command_survey.py`'s `GenericDialog.enableYesNoCancel` entry is the precedent for an
entry that states that property rather than leaving the queue's standing promise to be read
as one. `ij.process.FHT` was that precedent until
[#352](https://github.com/aseeber/PyFiji/issues/352) paid it, and what that ticket found is
worth carrying here: the warning held, and the *second* absence its sentence named had been
built in the meantime without anything noticing, because nothing refused on it.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `listAllThreads` (`:72-90`) — the walk from `Thread.currentThread().getThreadGroup()` up to
  the root and `g.enumerate(threads, false)`. A `ThreadGroup` tree, ruled above. The **walk**
  is worth reading anyway: `enumerate(..., false)` is the *non*-recursive overload on both
  calls, so `list_group` recurses itself at `:67-68` and the indent grows four spaces a level.
* `:18-19`, the `CharArrayWriter`/`PrintWriter` pair. Both formatters here return strings, so
  the sink is the caller's — `profiler.plot_defaults_dialog`'s reason for existing, one layer
  down: a string is assertable and a `PrintWriter` is not.
* `:23-24`, `catch (Exception e) {}`. **An empty catch around both statements**, so in ij1 a
  failure in either the walk or the window loses the row silently. Not reproduced: PyFiji's
  refusal is the answer here, and wrapping it would swallow the one sentence the row has.
* `:27-33`, the alt-key arm — `SwingUtilities.invokeLater` scheduling `((Object)null).toString()`
  to *"cause an exception on the EDT"*. A deliberate test hook, and unreachable here twice
  over: `IJ.alt_key_down()` is permanently false for every PyFiji gesture (`ij.py` says so at
  the accessor, and `profiler.run` carries the same note) and PyFiji has no EDT.
"""
from __future__ import annotations

import threading

from pyfiji.ij1.shortfall import NotTranscribed

#: `new TextWindow("Threads", caw.toString(), 420, 420)`, `:22` — the title and the window
#: size, which are the whole of what the committed cell can see. Declared even though the
#: refusal is above them, for `profiler.MIN_FRAMEWIDTH`'s reason: a later reader finding them
#: absent would have to guess whether that was a reading or an oversight.
WINDOW_TITLE = "Threads"
WINDOW_WIDTH = 420
WINDOW_HEIGHT = 420

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the *content*
#: ruling above is stated in this module's docstring and never inside the refusal, which is
#: `profiler.NOT_TRANSCRIBED`'s rule and #324's before it.
NOT_TRANSCRIBED_SENTENCE = (
    "java.lang.ThreadGroup tree to fill the non-image top-level window ij.text.TextWindow "
    "with — #483 built the window ThreadLister.run constructs at :22 as "
    "TextWindow(\"Threads\", text, 420, 420), and this sentence said before it landed that "
    "paying it would not make the row faithful; what is left is the text above it, where "
    "three of the four fields it prints per thread are Python's and getPriority has no "
    "counterpart at all; this module's docstring is the ruling and tests/test_thread_lister.py "
    "measures which fields survive")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def print_thread_info(name, priority, daemon, alive, indent=""):
    """print_thread_info, ThreadLister.java:41-48 — one thread's line, returned.

        out.print(indent + "Thread: " + t.getName() +
                "  Priority: " + t.getPriority() +
                (t.isDaemon()?" Daemon":"") +
                (t.isAlive()?"":" Not Alive") + "\\n");

    A formatter over values rather than a method on a thread, which is what makes the
    divergence measurable: `priority=None` drops the `"  Priority: N"` term and every other
    term is unchanged. See the module docstring for the ruling.

    `if (t == null) return;` (`:43`) is `name is None`, and it returns the **empty string**
    rather than `None`: ij1's method writes nothing to the writer, and a caller joining
    strings must get the same nothing.

    Note the trailing `"\\n"` is inside `print`, not a `println` — so the line ends exactly
    once. `list_group` below is the one that ends twice, and that asymmetry is ij1's.
    """
    if name is None:                                                      # :43
        return ""
    line = f"{indent}Thread: {name}"                                      # :44
    if priority is not None:
        # `:45`. Dropped rather than defaulted where the runtime has no priority — the
        # module docstring's ruling. Java prints an int, so the value is formatted as one.
        line += f"  Priority: {int(priority)}"
    if daemon:                                                            # :46
        line += " Daemon"
    if not alive:                                                         # :47
        line += " Not Alive"
    return line + "\n"                                                    # :47


def list_group(name, max_priority=None, threads=(), groups=(), indent=""):
    """list_group, ThreadLister.java:51-69 — one group's header, its threads, its subgroups.

        out.println(indent + "Thread Group: " + g.getName() +
            "  Max Priority: " + g.getMaxPriority() + "\\n");
        for (...) print_thread_info(out, threads[i], indent + "    ");
        for (...) list_group(out, groups[i], indent + "    ");

    `threads` is a sequence of `(name, priority, daemon, alive)` — `print_thread_info`'s
    arguments — and `groups` is a sequence of this function's own leading four, which is what
    `:67-68`'s recursion is: ij1 recurses because `g.enumerate(groups, false)` is the
    *non*-recursive overload on both calls (`:59-60`), so the tree is walked here and not by
    the JVM. Both argument lists are in the order their line prints them, so a `*group` splat
    reads as the header does.

    **The header ends with two newlines and that is ij1's**: `println` appends one and the
    concatenated `"\\n"` is already there (`:62-63`). So a group is followed by a blank line
    and a thread is not.

    `if (g == null) return;` (`:53`) is the `name is None` guard, and it returns `""` for
    `print_thread_info`'s reason.

    `max_priority=None` drops the `"  Max Priority: N"` term, the module docstring's ruling —
    and here it drops the *only* field of the header that is not the group's name, so a
    PyFiji group line is `"Thread Group: "` and a name. `ThreadGroup` has no Python
    counterpart at all, which is why nothing in this package calls this function with a
    group that came from the runtime.

    `name` is positional and `max_priority` is not, which is the same asymmetry: a caller
    always has a name to print and never has a priority.
    """
    if name is None:                                                      # :53
        return ""
    header = f"{indent}Thread Group: {name}"                              # :62
    if max_priority is not None:
        header += f"  Max Priority: {int(max_priority)}"                  # :63
    out = header + "\n" + "\n"                                            # :62, println
    inner = indent + "    "
    for thread in threads:                                                # :65-66
        out += print_thread_info(*thread, indent=inner)
    for group in groups:                                                  # :67-68
        out += list_group(*group, indent=inner)
    return out


def running_threads():
    """This process's threads as `print_thread_info` argument tuples, in `threading`'s order.

    **Not a transcription of anything** — ij1's enumeration is `ThreadGroup.enumerate` and
    this is `threading.enumerate()`, which is the divergence the module docstring rules, made
    callable so that a test can show what the formatters would print here. Nothing in this
    package's live path calls it: `run` refuses above the window, so the text is never built.

    `priority` is `None` on every tuple, and that is the finding rather than a placeholder: a
    CPython thread has no priority to read.
    """
    return tuple((t.name, None, t.daemon, t.is_alive())
                 for t in threading.enumerate())


class ThreadLister:
    """ThreadLister, ThreadLister.java:13-92. `PlugIn`, one row, and no state at all —
    every method is static in ij1 bar `run` itself.
    """

    def run(self, arg):
        """run(String), ThreadLister.java:15-37.

        `IJ.getApplet()!=null` (`:16-17`) is false here and always will be — PyFiji is not an
        applet and `ij1/` has no `getApplet` — so the guard is a named absence rather than a
        transcribed branch, which is `image_plus.show`'s treatment of `Prefs.useInvertingLut`.
        The argument is ignored in ij1 too: the props entry is a bare class name, so
        `Executer` sends `""` and no arm reads it.
        """
        _refuse()                                                         # :21-22


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it is a `MENU_GAPS` entry rather than a `MENU_ROWS`
#: one: `MENU_ROWS` is the table of labels a click *runs*, and this one does not.
#: `profiler.MENU_GAPS` and `gel_analyzer`'s are the precedent for a module that declares
#: gaps and no rows.
MENU_GAPS = {
    "Threads": NOT_TRANSCRIBED_SENTENCE,        # IJ_Props.txt utilities13
}
