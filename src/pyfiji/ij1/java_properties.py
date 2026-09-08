"""TRANSCRIPTION — ij/plugin/JavaProperties.java, `Plugins > Utilities > ImageJ Properties`.

191 lines, one row, and **the refusal is at statement one**: `show("java.version")` (`:16`)
asks `System.getProperty`, which is a table PyFiji has not got and which this package has
already named as absent three times over — `ij._UNBUILT_ARMS` says `home` needs *"the
user.home system property"*, `temp` *"the java.io.tmpdir system property"* and `cwd` *"the
user.dir system property"*. So [#321](https://github.com/aseeber/PyFiji/issues/321) files the
row under `IJ.getDirectory`'s unbuilt arms, a mechanism the queue has carried since
[#158](https://github.com/aseeber/PyFiji/issues/158), and adds no vocabulary.

**And this row reaches seven of those ten arms, which is more than any other row in the
tree**: `:83-93` calls `IJ.getDir` on eleven titles and `_UNBUILT_ARMS` holds seven of them —
`home`, `current`, `cwd`, `temp`, `default`, `image`, `preferences`. `UNBUILT_ARMS_REACHED`
below derives that from `ij._UNBUILT_ARMS` rather than stating it, so the figure cannot go
stale the way a sentence would; the four it does reach and gets — `imagej`, `plugins`,
`macros`, `luts` — are the four #75 and #70 built.

**The three other rows on that mechanism name one arm each** — `Home` names `home`, `Image`
names `image`, `temp` names `temp` (`simple_commands.DIRECTORY_ARM_GAPS`, the
`File ▸ Show Folder` rows) — so this row is the only one of the four whose sentence has to
speak about a *set*.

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
* `:130`, `doFullDump()` — the whole property table, `:181-189`. Named rather than written for
  the redaction reason above, and it is the one block of the window whose length is the
  *runtime's* rather than this file's: every other line is spelled here, and this one
  enumerates `System.getProperties()`.
* `:131-135`, the `IJ.getInstance()==null` fork: with no `ImageJ` frame the whole list goes to
  `IJ.log` instead of a `TextWindow`. **Worth reading, because it is the only route this class
  has to a window PyFiji could reach** — `IJ.log` exists here (`ij.py:788`) — and it is not
  the route a click takes: `Executer` runs from a live frame, and the committed cell proves it
  by recording `Properties` rather than `Log`.
"""
from __future__ import annotations

from pyfiji.ij1 import ij as ij_module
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

#: Which of those eleven `IJ.getDirectory` cannot answer — **derived**, from
#: `ij.unbuilt_directory_arm`, so it moves the day an arm is built. Seven today, where the
#: three other rows refusing on that mechanism name a single arm each.
#:
#: `simple_commands.DIRECTORY_ARM_GAPS` is the first reader of that accessor and this is the
#: second; `ij._UNBUILT_ARMS`' own docstring said *"One reader today"* until this module.
UNBUILT_ARMS_REACHED = tuple(
    title for title in GET_DIR_TITLES
    if ij_module.unbuilt_directory_arm(title) is not None)

#: The mechanism this row waits on, and it is at statement one. One sentence naming one
#: mechanism, `profiler.NOT_TRANSCRIBED`'s rule: the ruling above lives in this docstring and
#: never in the refusal, because `tests/test_command_registry.py` requires exactly one
#: `MECHANISM_NAMES` pattern to match a live refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "the system-property table this row is a dump of — JavaProperties.run's first statement "
    "is show(\"java.version\") at :16, and System.getProperty is the absence "
    "IJ.getDirectory('home'), ('cwd') and ('temp') are already declared for "
    "(ij._UNBUILT_ARMS); the row goes on to call IJ.getDir on eleven titles at :83-93, seven "
    "of which are unbuilt arms, where the three other rows on that mechanism name one arm "
    "each")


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
