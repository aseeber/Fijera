"""TRANSCRIPTION — ij/plugin/JavaProperties.java, `Plugins > Utilities > ImageJ Properties`.

191 lines, one row, and **the refusal is at statement one**: `show("java.version")` (`:16`)
asks `System.getProperty`, and `java.version` is one of the fifteen names
`ij1/system_properties.py` has no counterpart for.

**The mechanism it is filed under changed with
[#500](https://github.com/aseeber/PyFiji/issues/500), and the change is a sharpening
rather than a move.** From [#321](https://github.com/aseeber/PyFiji/issues/321) to #500
this row sat under `IJ.getDirectory`'s unbuilt arms, because `System.getProperty` was an
absence that method had already named three times — `home` needed *"the user.home system
property"*, `temp` *"the java.io.tmpdir system property"*, `cwd` *"the user.dir system
property"* — and filing the row there added no vocabulary. #500 built all ten of those
arms and the three properties underneath them, so the old sentence's load-bearing clause
(*"the row goes on to call `IJ.getDir` on eleven titles at `:83-93`, seven of which are
unbuilt arms"*) is now false: **none of the eleven is unbuilt and this row calls every one
of them successfully.**

What is left is the thing that was always the real wall and was never named, because the
arms in front of it were cheaper to say: `doFullDump` (`:130`, `:181-189`) **enumerates**
`System.getProperties()`. A port can answer a property it has a counterpart for — three of
this row's eighteen `show` keys now resolve — and it still cannot hand back the runtime's
own table, because `ij1/system_properties.py` is three names a ticket chose and ij1's is
~60 the JVM owns. Printing the former under ij1's `All Java Properties` heading would be a
fabricated table wearing a measured one's name. **That is a refusal on a principle and not
on an absence**, which is why it does not retire the next time a property is added.

`KEYS_WITH_A_COUNTERPART` and `KEYS_WITHOUT_A_COUNTERPART` derive the three and the fifteen
from `system_properties.answers` rather than listing them, so the refusal's figures cannot
go stale the way the old sentence's seven did. `UNBUILT_ARMS_REACHED` was the derivation
they replace; it answered *which of `GET_DIR_TITLES` `IJ.getDirectory` cannot answer*, and
a derivation whose only possible answer is zero is dead vocabulary rather than a live
figure.

THE FUZZY BOUNDARY IS NOT ON THIS ROW'S PATH, AND THAT IS THE FINDING
====================================================================
`docs/wayfinder/the-scope-floor.md` §2 named this class and `ij.plugin.ThreadLister` as *"the
fuzzy boundary, named rather than ruled"* — both *"print JVM state"*, so *"that is a
**fidelity** question — how faithful must a printed property list be ... Whoever takes those
rows decides it"*. Measured, **neither row reaches the question**: this one stops at
statement one on a property table, and `ThreadLister` stops at its text window
(`ij1/thread_lister.py`). A ruling was owed and what it turns out to rule is a divergence
*below* two refusals rather than a gate on either.

Ruled anyway, because the next reader will ask: **a JVM fact is a divergence and an unbuilt
PyFiji arm is a gap, and a row is filed under the gap.** The divergence half is not new
vocabulary — `imagej.version()` answers ij1's `"Java "+System.getProperty("java.version")`
with `"Python 3.10.11"` and gives the reason in as many words, *"a blank there would read as
a missing value rather than an absent one"* ([#15](https://github.com/aseeber/PyFiji/issues/15)),
and `IJ.max_memory` answers `-Xmx` with the machine's physical memory. So where ij1 names the
JVM, PyFiji names the interpreter — **key and value together, as `version()` replaced both** —
and a field with no counterpart at all is dropped rather than blanked, which is
`thread_lister.print_thread_info`'s `Priority` term.

**#500 is that ruling arriving at the reading end**, and the two agree:
`system_properties.get_property` answers `None` for a name with no counterpart, which is
`System.getProperty`'s own null, so nothing fabricates a value on the way in either. That
module's docstring is where the rule lives now; this paragraph is where it was first
written down, one ticket before anything could read it.

WHAT THE COMMITTED CELL SAYS, WHICH IS WHY NO PART OF THE TEXT IS ASSERTED HERE
==============================================================================
`command-effects.tsv:398` records `wins=Results|Properties` on both specimens, 485 ms and
430 ms, and **not one character of the window's contents**. So the text is graded by nothing
today, and there is a second reason no reference for it can ever be committed to this
repository: `tools/redaction_sweep.py --check` greps every tracked file for absolute user
paths and account names, and `:52-54` prints `user.name`, `user.home` and `user.dir` while
`:59` prints `java.class.path`. **The one row whose whole output is a property dump is the one
row whose reference asset this repo's own ratchet forbids.** That is stated here rather than
discovered by whoever tries: the assertable part of this class is its *shape* — the key order
below, `show`'s null guard, `cores`' singular, `to_string`'s substring — and the shape is what
this module carries.

Those two facts are the argument against the tempting shortcut, and it is worth spelling
out because `ij.text.TextWindow` exists now: a `run` that opened a 400x500 window titled
`Properties` would reproduce every term the cell records, and the queue would show a row
that runs. It would also be a window whose contents nothing grades, filled from a table
this port invented, under a heading claiming it is the runtime's. That is the false green
this repository's whole method is against, and the refusal below is the alternative.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* The **values**, all of them, for the reason above. `PROPERTY_KEYS` is the order and
  `show` is the guard; nothing here reads a property.
* `:42-50`, the applet arm. `IJ.getApplet()` is permanently null here — this package has no
  such accessor — so the four applet lines and the early `TextWindow` return are unreachable.
  `ij1/thread_lister.py` carries the same absence for the same reason, at its own `:16`.
* `:118-128` and `listMonitors`/`toString` — `GUI.getScreenBounds`, `getMaxWindowBounds` and
  `GraphicsEnvironment.getScreenDevices`. `ij1/gui.py`'s docstring already rules on this
  family: *"the `getScreenBounds` family"* is not transcribed there because the composite is
  the caller's own toolkit's, and `QScreen.availableGeometry()` is measured to be the same
  rectangle. `to_string` **is** transcribed below, because its 19-character substring is a
  fact about `java.awt.Rectangle.toString` and is the one part of that block a test can grade.
* `:129`, `System.gc()`. No counterpart is written: `gc.collect()` is not a transcription of a
  JVM hint, and it sits four statements below the refusal.
* `:130`, `doFullDump()` — the whole property table, `:181-189`. **This is the refusal now**,
  where it used to be one more line named for the redaction reason above. Both reasons hold
  and they are different: the redaction rule says the output cannot be *committed*, and the
  enumeration says it cannot be *produced*.
* `:131-135`, the `IJ.getInstance()==null` fork: with no `ImageJ` frame the whole list goes to
  `IJ.log` instead of a `TextWindow`. **Worth reading, because it is the only route this class
  has to a window PyFiji could reach** — `IJ.log` exists here (`ij.py:788`) — and it is not
  the route a click takes: `Executer` runs from a live frame, and the committed cell proves it
  by recording `Properties` rather than `Log`.
"""
from __future__ import annotations

from pyfiji.ij1 import system_properties
from pyfiji.ij1.shortfall import NotTranscribed

#: `show(...)`'s keys in `run`'s own order — `:16-23` then `:52-61`, with `line.separator`
#: between them at `:25-40` and excluded because it is not a `show` call: it is read directly
#: and reformatted as `<cr>`/`<lf>` (see `LINE_SEPARATOR_NAMES`).
#:
#: **`mrj.version` is `IJ.isMacintosh()`-only** (`:18`) and is the one conditional member, so
#: an 18-key list is 17 keys on this desktop. Kept in the tuple with its condition beside it
#: rather than filtered, because the order is the transcription and a reader comparing this to
#: `JavaProperties.java` should find every line.
PROPERTY_KEYS = (
    ("java.version", None),             # :16
    ("java.vendor", None),              # :17
    ("mrj.version", "isMacintosh"),     # :18
    ("os.name", None),                  # :19
    ("os.version", None),               # :20
    ("os.arch", None),                  # :21
    ("file.separator", None),           # :22
    ("path.separator", None),           # :23
    # `:51` is `list.add("")` — the blank line the applet arm shares, and the split between
    # the two blocks.
    ("user.name", None),                # :52
    ("user.home", None),                # :53
    ("user.dir", None),                 # :54
    ("user.country", None),             # :55
    ("file.encoding", None),            # :56
    ("java.home", None),                # :57
    ("java.compiler", None),            # :58
    ("java.class.path", None),          # :59
    ("java.ext.dirs", None),            # :60
    ("java.io.tmpdir", None),           # :61
)

#: `:29-38` — `line.separator` is printed as its characters' names, not its bytes, and the
#: mapping is *not* symmetric with the test order: `'\\r'` is `<cr>` and **everything else** is
#: `<lf>`, so a one-character separator that is neither prints `<lf>`. Transcribed as ij1's
#: `if/else` rather than as a dict lookup for exactly that reason.
LINE_SEPARATOR_NAMES = {"\r": "<cr>", "\n": "<lf>"}

#: The eleven titles `:83-93` passes to `IJ.getDir`, in ij1's order. A datum rather than a
#: derivation: the order is the window's and only this file can say it.
GET_DIR_TITLES = ("imagej", "home", "plugins", "macros", "luts", "current",
                  "cwd", "temp", "default", "image", "preferences")

#: Which of `PROPERTY_KEYS` `ij1/system_properties.py` has a counterpart for — **derived**,
#: so it moves the day that table does.
#:
#: Three of eighteen today, and the three are not a coincidence: they are exactly the names
#: `IJ.getDirectory` reads, which is the only reason PyFiji answers any system property at
#: all ([#500](https://github.com/aseeber/PyFiji/issues/500)). The other fifteen are what
#: this row's refusal is about.
#:
#: **This replaces `UNBUILT_ARMS_REACHED`**, which derived the opposite thing from
#: `ij.unbuilt_directory_arm`: *which of `GET_DIR_TITLES` `IJ.getDirectory` could not
#: answer*. That was seven when #321 wrote it and is zero now, and a derivation that can
#: only ever answer zero is dead vocabulary rather than a live figure — so the question
#: moved one level down, from the arms to the properties underneath them, where there is
#: still something to count. `ij._UNBUILT_ARMS`' docstring said *"One reader today"* until
#: this module became its second; both readers are gone and the accessor with them.
KEYS_WITH_A_COUNTERPART = tuple(
    key for key, _condition in PROPERTY_KEYS
    if system_properties.answers(key))

#: The other fifteen, derived the same way and in `run`'s own order.
KEYS_WITHOUT_A_COUNTERPART = tuple(
    key for key, _condition in PROPERTY_KEYS
    if not system_properties.answers(key))

#: The mechanism this row waits on, and it is at statement one. One sentence naming one
#: mechanism, `profiler.NOT_TRANSCRIBED`'s rule: the ruling above lives in this docstring
#: and never in the refusal, because `tests/test_command_registry.py` requires exactly one
#: `MECHANISM_NAMES` pattern to match a live refusal.
#:
#: **Re-aimed by #500 and the old sentence was wrong in two different ways.** It read *"the
#: system-property table this row is a dump of — ... System.getProperty is the absence
#: IJ.getDirectory('home'), ('cwd') and ('temp') are already declared for (ij._UNBUILT_ARMS);
#: the row goes on to call IJ.getDir on eleven titles at :83-93, seven of which are unbuilt
#: arms"*. The second clause is simply false now — none of the eleven is unbuilt — and the
#: first was **never the sharpest truth**: `System.getProperty` for a single name is not the
#: wall, because a port can answer a name it has a counterpart for, and three of this row's
#: eighteen now are. What no table of counterparts can produce is `doFullDump`'s
#: **enumeration** (`:130`, `:181-189`): `System.getProperties()` hands back the JVM's own
#: ~60 entries and `ij1/system_properties.py` holds three names a ticket chose, so printing
#: it under ij1's `All Java Properties` heading would be a fabricated table wearing a
#: measured one's name. That is a refusal on a principle rather than on an absence, and it
#: does not retire when the next property is added.
#:
#: The counts are derived, not typed: a figure in a refusal sentence is the figure a reader
#: quotes, and `tests/test_java_properties.py` holds all three of these to the tables.
NOT_TRANSCRIBED_SENTENCE = (
    "the JVM's own property table, which JavaProperties.doFullDump enumerates at "
    "JavaProperties.java:181-189 -- System.getProperties() is ~60 entries the runtime "
    "owns, where ij1/system_properties.py is a hand-chosen counterpart table of "
    f"{len(system_properties.property_names())} names, so printing it under ij1's "
    "\"All Java Properties\" heading (:183) would be a fabricated table wearing a measured "
    f"one's name; the same table answers {len(KEYS_WITH_A_COUNTERPART)} of the "
    f"{len(PROPERTY_KEYS)} keys run() shows one at a time and none of the other "
    f"{len(KEYS_WITHOUT_A_COUNTERPART)}, the first of which is show(\"java.version\") at "
    ":16 and is where the click stops")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract — see `thread_lister._refuse` for the reason repeated.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def show(properties, key):
    """show, JavaProperties.java:175-179 — one line, or nothing at all.

        void show(String property) {
            String p = System.getProperty(property);
            if (p!=null)
                list.add("  " + property + ": " + p);
        }

    A formatter over a mapping rather than a method reading `System`, so it is assertable
    with no property table — which is the whole of what this module can be graded on today.
    Returns `None` for an absent key, which is ij1's *"add nothing"*: a caller collecting
    lines must get the same nothing rather than a blank line.

    **The two leading spaces are ij1's and are load-bearing for the window's shape**: every
    line of this report but the blanks and the `All Java Properties` heading (`:183`) carries
    them, which is what makes the dump read as indented under its headings.
    """
    value = properties.get(key)                                       # :176
    if value is None:                                                 # :177
        return None
    return f"  {key}: {value}"                                        # :178


def line_separator_line(separator):
    """`:25-40` — `line.separator` named rather than printed.

        ch1 = s.charAt(0);
        if (ch1=='\\r') str1 = "<cr>"; else str1 = "<lf>";
        if (s.length()==2) { ch2 = s.charAt(1); if (ch2=='\\r') str2="<cr>"; else str2="<lf>"; }
        list.add("  line.separator: " + str1 + str2);

    Two characters at most are read, and **the else-arms are unconditional**: any character
    that is not `'\\r'` prints `<lf>`, so this is ij1's `if/else` and not a lookup. On this
    desktop `os.linesep` is `"\\r\\n"` and the line reads `  line.separator: <cr><lf>`.

    `s.charAt(0)` on an empty separator throws `StringIndexOutOfBoundsException` in ij1,
    caught by nothing here — `run`'s caller has no try. Reproduced as an `IndexError` for the
    same reason `image_processor` reproduces ij1's own arithmetic defects (ADR 0005): a
    separator of `""` cannot happen on any platform either program runs on.
    """
    first = LINE_SEPARATOR_NAMES.get(separator[0], "<lf>")             # :29-32
    second = ""
    if len(separator) == 2:                                            # :33
        second = LINE_SEPARATOR_NAMES.get(separator[1], "<lf>")        # :35-38
    return f"  line.separator: {first}{second}"                        # :40


def cores(count):
    """cores, JavaProperties.java:167-173 — `" (1 core)"` or `" (N cores)"`.

        int cores = Runtime.getRuntime().availableProcessors();
        if (cores==1) return " (1 core)"; else return " ("+cores+" cores)";

    The count is an argument because `Runtime.availableProcessors` is
    `os.cpu_count()` here and the *format* is what is being transcribed — the singular at
    exactly one, the leading space, and the parentheses. Appended to `Prefs.getThreads`'s
    line at `:99`, which is below the refusal.
    """
    if count == 1:                                                    # :169
        return " (1 core)"                                            # :170
    return f" ({count} cores)"                                        # :172


def to_string(rect):
    """toString(Rectangle), JavaProperties.java:161-165 — a rectangle without its class name.

        String s = r.toString();
        return s.substring(19, s.length()-1);

    `java.awt.Rectangle.toString` is
    `"java.awt.Rectangle[x=0,y=0,width=2560,height=1392]"`, and **19 is the length of
    `"java.awt.Rectangle["`** — so the substring is the bracketed body and the trailing `]`
    goes with the `-1`. Transcribed by rebuilding that body from the four numbers, because
    PyFiji has no `java.awt.Rectangle` whose `toString` could be sliced: a slice of a
    different class's repr would be a magic number with nothing behind it.

    `if (r==null) return "";` (`:162`) is `rect is None`.

    Its one caller is `:127`'s `Max window bounds`, below the refusal. Transcribed anyway
    because the 19 is a reading of the JDK that a later reader would otherwise have to take
    again.
    """
    if rect is None:                                                  # :162
        return ""
    x, y, width, height = rect
    return f"x={x},y={y},width={width},height={height}"               # :164


class JavaProperties:
    """JavaProperties, JavaProperties.java:11-191. `PlugIn`, one row, and one instance field
    (`list`, `:13`) that the refusal never reaches.
    """

    def run(self, arg):
        """run(String), JavaProperties.java:15-136 — and it stops on its first statement.

        The argument is ignored in ij1 too: the props entry is a bare class name, so
        `Executer` sends `""` and no arm reads it.
        """
        _refuse()                                                     # :16


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_GAPS` and no `MENU_ROWS`, `profiler`'s shape:
#: `MENU_ROWS` is the table of labels a click *runs*.
#:
#: **The label is `Plugins > Utilities`' and not `Help`'s**, which
#: `docs/wayfinder/the-scope-floor.md` §2 has wrong — it cites the row as
#: `Help > ImageJ Properties`. `IJ_Props.txt` `utilities12` is the only entry that names this
#: class and `docs/wayfinder/command-inventory.tsv` has the row at one path,
#: `Plugins > Utilities > ImageJ Properties`; ij1's `Help` menu has no such row. A misplaced
#: submenu in a document nothing joins to the inventory, recorded here because the same
#: paragraph is what left this row's ruling open.
MENU_GAPS = {
    "ImageJ Properties": NOT_TRANSCRIBED_SENTENCE,   # IJ_Props.txt utilities12
}
