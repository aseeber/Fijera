"""TRANSCRIPTION — ij/plugin/ThreadLister.java, `Plugins > Utilities > Threads`.

92 lines, one row, and **two of the three methods are pure string formatting over values
this runtime does not have**. [#321](https://github.com/aseeber/PyFiji/issues/321) files the
row under the window it ends at and rules the content divergence rather than leaving it:

    :21   listAllThreads(pw)      a java.lang.ThreadGroup tree     NOT TRANSCRIBED, ruled
    :22   new TextWindow(...)     a non-image top-level window     the row's mechanism

**THE ROW RUNS AS OF [#652](https://github.com/aseeber/PyFiji/issues/652)**, and both lines
of that table are now built: `:22`'s window landed with
[#483](https://github.com/aseeber/PyFiji/issues/483), and `:21`'s tree is **dropped** rather
than refused, under [#646](https://github.com/aseeber/PyFiji/issues/646)'s **R1** as ADR 0018's #648 addendum
writes it down. R1's
drop clause names this class's two absences in as many words — *"a field or structure with no
analogue (`Thread.getPriority`, the `ThreadGroup` tree) is dropped from the output … it is not
filled with a number nobody measured, and it does not make the row refuse"* — so this module
is the ruling's **worked example twice over**: it is the one R1 was written against, and it
is the second row to apply it.

What was in the way, the whole time, was the half of the ruling this module could not make
for itself. The `priority` drop had been built since #321; the `ThreadGroup` drop is the same
sentence one structure up, and nothing but permission separated them. §WHAT R1 CLASSIFIES
HERE is the table, graded from both ends by `tests/test_utilities_rows.py`.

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

WHY THE ROW WAS FILED UNDER THE WINDOW AND NOT UNDER THE TREE
=============================================================
ADR 0018 §2's axis is what a row **waits on**. The committed cell says what this click does
and it is one window: `command-effects.tsv:399` records `wins=Results|Threads` on both
specimens, 38 ms and 42 ms, and **not one character of the text** — `after_a` is the window
list and nothing else. So the thing a user did not get was the window; the thing they would
get *differently* is the text, and a divergence is recorded (ADR 0013's precedent) rather than
refused.

**Paying the window does not make this row faithful, and the sentence said so out loud** —
`tools/command_survey.py`'s `GenericDialog.enableYesNoCancel` entry is the precedent for an
entry that states that property rather than leaving the queue's standing promise to be read
as one. `ij.process.FHT` was that precedent until
[#352](https://github.com/aseeber/PyFiji/issues/352) paid it, and what that ticket found is
worth carrying here: the warning held, and the *second* absence its sentence named had been
built in the meantime without anything noticing, because nothing refused on it.

**That warning was right and it was not the thing that decides.** #483 paid the window and
left this row refusing, exactly as the sentence predicted; what #652 adds is that the second
absence the sentence named was never *buildable* and so could never be paid — it is a
structure CPython has not got. A refusal that waits for something that will not arrive is a
refusal waiting on a ruling, and that is the shape R1 exists to end. The queue could not say
so: a mechanism entry is a name and a pattern, and neither can tell *nobody has written this*
from *nobody has decided this*. #649's R3 and #648's R1 are the two entries before this one
that left on a ruling, and all three were invisible to the same instrument for the same
reason.

WHAT R1 CLASSIFIES HERE, 3 / 0 / 4, AND THE EMPTY MIDDLE CLASS IS A READING
===========================================================================
R1 sorts every fact a row prints into **kept** (the same fact on both runtimes, under ij1's
name), **renamed** (the runtime's own identity, under a name that says Python) and
**dropped** (no analogue). `KEPT` and `DROPPED` below are this class's table and
`RENAMED_IS_EMPTY` is the middle one, declared as an empty set with its reason rather than
left out:

    KEPT      3   Thread.getName, Thread.isDaemon, Thread.isAlive
    RENAMED   0   nothing this row prints is the runtime's identity
    DROPPED   4   Thread.getPriority, ThreadGroup.getName, ThreadGroup.getMaxPriority,
                  ThreadGroup.enumerate

**The empty middle is the finding and not an omission.** `java_properties` renames four keys
because four of the eighteen facts it prints are *about the JVM* — its version, its vendor,
its home, its class path — and a Python value under `java.version` would be a lie. This row
prints facts about **threads**, and a thread's name, daemon flag and liveness are the same
fact in both runtimes under the same name. So R1's middle class is empty here for a
structural reason: the only renameable fact is one the runtime states about itself, and
`ThreadLister` states none.

**`ThreadGroup.enumerate` is in `DROPPED` as a structure and `threading.enumerate()` is not
its rename.** They answer different questions — ij1 walks to the root group and lists it
recursively, this lists the threads `threading` knows about — and the difference is written
down at `running_threads` below, because it is the one place R1's drop changes *which
threads* appear rather than which fields do.

WHAT THE DROP COSTS THE OUTPUT, MEASURED RATHER THAN ASSERTED
==============================================================
Dropping the tree drops three things and each is visible in the window:

* **The group header lines.** ij1's text opens `Thread Group: system  Max Priority: 10` and
  a blank line, and carries one such pair per group. PyFiji's opens with a thread.
* **The indentation.** Every thread line in ij1 is indented by four spaces per enclosing
  group — never zero, because `listAllThreads:89` always calls `list_group` with the root.
  Here the indent is `""`, because the thing it counted is gone. `list_group` below still
  takes `indent` and still grows it four a level; nothing in this package calls it.
* **The ordering.** ij1's is group-major and this is `threading.enumerate()`'s, which is
  `_active`'s dict order — insertion order by thread identifier, main thread first.

**`" Not Alive"` IS ALMOST UNREACHABLE HERE AND THE EXCEPTION IS THE INTERESTING HALF.**
`:47` prints the suffix when `isAlive()` is false, and in ij1 that happens readily:
`ThreadGroup.enumerate` fills an array sized from `activeCount()`, which the JDK documents as
an *estimate*, so the array can hold a thread that has since died — and the `null` padding it
never trims is what `:43`'s guard is for. `threading.enumerate()` is `list(_active.values())
+ list(_limbo.values())` (CPython `threading.py`) and the docstring says it *"excludes …
threads that have not yet been started"*, which is **not quite what the code does**: a thread
between `Thread.start()` and its bootstrap is in `_limbo`, is returned by `enumerate()`, and
answers `is_alive()` false because `self._started` is not set yet. So the suffix is reachable
from this row, in a window a test cannot open deterministically, and the formatter keeps both
of `:43`'s and `:47`'s arms. They are graded by a unit test over explicit arguments, which is
the only oracle a race has. `None` is **not** reachable: `enumerate()` holds a lock and yields
objects, where ij1's array is padded.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `listAllThreads`'s **walk** (`:73-87`) — `Thread.currentThread().getThreadGroup()` and the
  climb to the root. Dropped with the structure it walks, R1's `DROPPED` above. The walk is
  worth reading anyway: `enumerate(..., false)` is the *non*-recursive overload on both calls,
  so `list_group` recurses itself at `:67-68` and the indent grows four spaces a level.
* `:18-19`, the `CharArrayWriter`/`PrintWriter` pair. Both formatters here return strings, so
  the sink is the caller's — `profiler.plot_defaults_dialog`'s reason for existing, one layer
  down: a string is assertable and a `PrintWriter` is not. `run` concatenates where ij1
  prints, and `:22`'s `caw.toString()` is therefore the string `list_all_threads` returns.
* `:23-24`, `catch (Exception e) {}`. **An empty catch around both statements**, so in ij1 a
  failure in either the walk or the window loses the row silently. Not reproduced, and the
  reason changed with the row: it used to be that the catch would swallow this module's one
  refusal sentence, and now it is `CONTEXT.md`'s standing one — a port that silently swallows
  an exception ij1 swallows makes every later defect in `run` unfindable, and `IJ.handleException`
  is not reachable from here either.
* `:27-33`, the alt-key arm — `SwingUtilities.invokeLater` scheduling `((Object)null).toString()`
  to *"cause an exception on the EDT"*. A deliberate test hook, and unreachable here twice
  over: `IJ.alt_key_down()` is permanently false for every PyFiji gesture (`ij.py` says so at
  the accessor, and `profiler.run` carries the same note) and PyFiji has no EDT.
"""
from __future__ import annotations

import threading

from pyfiji.ij1 import text_window

#: `new TextWindow("Threads", caw.toString(), 420, 420)`, `:22` — the title and the window
#: size, which are the whole of what the committed cell can see. Declared since
#: [#321](https://github.com/aseeber/PyFiji/issues/321), when the refusal was still above
#: them, for `profiler.MIN_FRAMEWIDTH`'s reason: a later reader finding them absent would have
#: to guess whether that was a reading or an oversight. `run` reads all three now.
WINDOW_TITLE = "Threads"
WINDOW_WIDTH = 420
WINDOW_HEIGHT = 420

#: **R1's kept class**, three of the four fields `print_thread_info:44-47` prints per thread:
#: the java accessor's name mapped to what a `threading.Thread` answers. Each one is the same
#: fact on both runtimes, so it keeps ij1's name and ij1's place in the line — which for this
#: row means the printed text is unchanged, because none of the three is *labelled* in the
#: output (`"Thread: "` is the only caption `:44` writes and it is the line's own).
#:
#: A table of thunks rather than a list of names, for `system_properties.KEPT`'s reason: the
#: mapping is the claim, and a name on its own cannot be graded against the thing it names.
KEPT = {
    "Thread.getName": lambda t: t.name,                       # :44
    "Thread.isDaemon": lambda t: t.daemon,                    # :46
    "Thread.isAlive": lambda t: t.is_alive(),                 # :47
}

#: **R1's renamed class is empty on this row**, and the empty set is declared rather than
#: omitted — `system_properties.RENAMED` has four members because four of `JavaProperties`'
#: eighteen keys are facts the *runtime states about itself*. Nothing `ThreadLister` prints is
#: one: a thread's name, daemon flag and liveness are the same fact in CPython and in the JVM.
#: See the module docstring, §WHAT R1 CLASSIFIES HERE.
#:
#: `tests/test_utilities_rows.py` asserts it is empty, so the line can only be removed by a
#: ticket that finds a rename here and says why, which is what an empty authored set is for.
RENAMED_IS_EMPTY = {}

#: **R1's dropped class**, name -> why. Four members: one field and three faces of one
#: structure. Dropped from the output, not filled and not refused — ADR 0018's #648 addendum
#: names the first two of these in the ruling itself.
DROPPED = {
    "Thread.getPriority": (
        "a thread's scheduling priority, 1 to 10, which the JVM maps onto the host "
        "scheduler's own range -- `:45` prints it on every line. CPython has no such "
        "attribute and no way to set one: `threading.Thread` exposes name, daemon, ident, "
        "native_id and is_alive and nothing about scheduling, because the GIL makes the "
        "question the platform's rather than the interpreter's. Dropped since "
        "#321, which is the half of R1 this module could make for itself."),
    "ThreadGroup.getName": (
        "the group's own name, `:62`'s `\"Thread Group: \"` line. A ThreadGroup is a JVM "
        "construct for bulk operations over threads -- CPython has no grouping of threads "
        "at all, so there is no name to print and the line goes with the structure."),
    "ThreadGroup.getMaxPriority": (
        "the ceiling a group imposes on its threads' priorities, `:63`. Dropped twice over: "
        "the group has no counterpart and neither does the priority it caps."),
    "ThreadGroup.enumerate": (
        "the walk -- `:59-60`'s two non-recursive `enumerate` calls, `:67-68`'s recursion "
        "over the subgroups, and `listAllThreads:78-86`'s climb to the root group that "
        "starts it. What goes with it is the indentation, which counted enclosing groups "
        "and now has nothing to count. `running_threads` below is NOT this method renamed: "
        "`threading.enumerate()` answers a different question and the difference in which "
        "threads appear is written down there."),
}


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

    **NOTHING IN THE LIVE PATH CALLS THIS, AND IT IS KEPT.** R1 drops the whole structure
    (`DROPPED["ThreadGroup.enumerate"]`), so `list_all_threads` below reaches
    `print_thread_info` directly and this function has no caller outside the tests. It is kept
    rather than deleted because it is a **transcription of nineteen lines of ij1** and
    deleting it would make the port's account of `ThreadLister.java` stop at `:48` — the
    reading that the group line is *dropped* is only legible beside the thing that would have
    drawn it. A dropped structure with no transcription behind it is indistinguishable from a
    structure nobody read, which is the failure `DROPPED`'s reasons exist to prevent and which
    a deleted function would reintroduce one layer down.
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

    **Not a transcription of anything, and not `ThreadGroup.enumerate` renamed** — the two
    answer different questions, which is the one place R1's drop changes *which threads*
    appear rather than which fields do:

    * ij1 climbs to the **root** group and lists it recursively, so it reports every thread
      the JVM has, including the ones the VM started before `main` — `Reference Handler`,
      `Finalizer`, `Signal Dispatcher`, the common `ForkJoinPool` workers, AWT's `EventQueue`.
    * `threading.enumerate()` is `list(_active.values()) + list(_limbo.values())`, a registry
      `threading` fills from `Thread.start()` and `current_thread()`. **A thread started by a C
      extension through `PyThread_start_new_thread` is not in it** unless it has called into
      Python and acquired a dummy — so the window under-reports where ij1 over-reports, and
      the direction of the error is worth having written down. PySide6's own worker threads
      are the live instance of this on the application's path.

    So R1's `DROPPED` entry for `ThreadGroup.enumerate` is honest in both halves: the walk is
    dropped, and what fills the window is a different enumeration rather than a translated one.

    `priority` is `None` on every tuple, and that is the finding rather than a placeholder: a
    CPython thread has no priority to read. `KEPT` above is the other three fields and this
    function is where they are read, so the table and the tuple cannot drift.

    `threading`'s order is `_active`'s dict order — insertion by thread identifier, the main
    thread first because it registers at import. Not sorted, because ij1 does not sort either
    and an order invented here would be a fact nobody measured.
    """
    return tuple((KEPT["Thread.getName"](t),                              # :44
                  None,                                                   # :45, DROPPED
                  KEPT["Thread.isDaemon"](t),                             # :46
                  KEPT["Thread.isAlive"](t))                              # :47
                 for t in threading.enumerate())


def list_all_threads():
    """listAllThreads, ThreadLister.java:72-90 — **under R1, and that is four statements out.**

        current_thread_group = Thread.currentThread().getThreadGroup();   :78
        root_thread_group = current_thread_group;                         :81
        parent = root_thread_group.getParent();                           :82
        while(parent != null) { ... }                                     :83-86
        list_group(out, root_thread_group, "");                           :89

    Every statement above is about the `ThreadGroup` tree, which R1 drops. What the method
    *produces* is the window's text, and that survives: the threads this process has, one
    `print_thread_info` line each, at indent `""` because the thing the indent counted is gone.

    Returns the string ij1 writes into `:19`'s `PrintWriter`, so `run` can hand it to the
    `TextWindow` constructor exactly as `:22`'s `caw.toString()` does. The empty-process case
    is `""` and cannot happen — `threading.enumerate()` always holds the main thread — but the
    concatenation is written so that it would be, because `:60`'s `!text.equals("")` guard in
    `ij1/text_window.open_string_window` is the arm that would then be taken and a reader
    should be able to see which.
    """
    out = ""
    for thread in running_threads():                                      # :89, flattened
        out += print_thread_info(*thread)
    return out


class ThreadLister:
    """ThreadLister, ThreadLister.java:13-92. `PlugIn`, one row, and no state at all —
    every method is static in ij1 bar `run` itself.
    """

    def run(self, arg):
        """run(String), ThreadLister.java:15-37 — two statements, under R1.

            CharArrayWriter caw = new CharArrayWriter();                  :18
            PrintWriter pw = new PrintWriter(caw);                        :19
            try {
                listAllThreads(pw);                                       :21
                new TextWindow("Threads", caw.toString(), 420, 420);      :22
            } catch (Exception e) {}                                      :23-24

        `IJ.getApplet()!=null` (`:16-17`) is false here and always will be — PyFiji is not an
        applet and `ij1/` has no `getApplet` — so the guard is a named absence rather than a
        transcribed branch, which is `image_plus.show`'s treatment of `Prefs.useInvertingLut`.
        The argument is ignored in ij1 too: the props entry is a bare class name, so
        `Executer` sends `""` and no arm reads it.

        `:18-19`'s writer pair and `:23-24`'s empty catch are in the module docstring's
        §WHAT IS NOT TRANSCRIBED, each for its own reason.

        Returns the window, which ij1 drops (`:22` is a bare `new TextWindow(...)`). Returned
        here for `java_properties.run`'s reason: `ij1/` has no other handle on it and a test
        needs one.

        **`:22` is the four-argument `String` constructor** (`TextWindow.java:44-46`), not the
        `ArrayList` one `JavaProperties.java:135` takes, so it reaches
        `text_window.open_text_window` and the text is split by `TextPanel.append(String)`'s
        rules. That matters by exactly one row: `list_all_threads` ends every line in `"\\n"`,
        Java's `split` drops the trailing empty field and Python's does not, so a port that
        handed the lines over as a list would show a blank last row ij1 does not have.
        """
        text = list_all_threads()                                         # :18-19, :21
        return text_window.open_text_window(                              # :22
            WINDOW_TITLE, text, WINDOW_WIDTH, WINDOW_HEIGHT)


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **A `MENU_ROWS` entry as of
#: [#652](https://github.com/aseeber/PyFiji/issues/652)**, where it was a `MENU_GAPS` one from
#: [#321](https://github.com/aseeber/PyFiji/issues/321): `MENU_ROWS` is the table of labels a
#: click *runs*, and this one now does.
#:
#: The argument is `""` — `IJ_Props.txt` `utilities13` is a bare class name, so `Executer`
#: sends the empty string and `run` ignores it, as ij1's does.
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label; this one holds one.
MENU_ROWS = {
    "Threads": "",                              # IJ_Props.txt utilities13
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = ThreadLister
