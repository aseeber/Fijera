"""TRANSCRIPTION — ij/plugin/JavaProperties.java, `Plugins > Utilities > ImageJ Properties`.

191 lines, one row, and **the row runs as of
[#648](https://github.com/aseeber/PyFiji/issues/648)**. It refused at statement one for
327 tickets — `show("java.version")` (`:16`) asks `System.getProperty`, and `java.version`
was one of the fifteen names `ij1/system_properties.py` had no counterpart for — and what
unlocked it is a **ruling** rather than a mechanism: [#646](https://github.com/aseeber/PyFiji/issues/646)'s
R1, now [ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s #648 addendum.

RULING R1, WHICH THIS ROW IS THE FIRST TO APPLY
===============================================
> A row whose content is a fact about the running JVM **runs**, and reports the same kind
> of fact about the running PyFiji process, in ij1's order, spacing and window. A key that
> means the same fact on both runtimes keeps ij1's **name**. A runtime-identity fact takes
> the Python analogue under a name that says **Python**; it is never a Python value under
> a Java name. A fact with no analogue is **dropped**.

**The refusal that stood here was right about the fabrication and wrong about where it
was.** Its sentence said that `doFullDump` (`:130`, `:181-189`) enumerates
`System.getProperties()` and that *"printing [a hand-chosen table] under ij1's `All Java
Properties` heading would be a fabricated table wearing a measured one's name"*. Every
clause of that is true, and the conclusion it drew — that the row cannot run — followed
only because the heading was treated as fixed. R1 changes the heading. `FULL_DUMP_HEADING`
is `All Python Properties`, the table underneath it is this process's, and nothing claims
to be the JVM's; the fabrication was the four characters `Java`, not the fifteen rows.

That is worth stating as a shape and not only as this row's history, because it is the
**ninth** distinct way this tree has recorded for a mechanism filing to be wrong, after
#637's granularity: a refusal can name a real impossibility and still be refusing the
wrong thing, when the impossibility is a property of the *presentation* the port chose to
hold fixed. Nothing in `tools/mechanism_reach.py` could have found it — the sites were
real, the enumeration was real, and the sentence was accurate.

WHAT R1 CLASSIFIES, AND IT IS GRADED FROM BOTH ENDS
===================================================
Eighteen `show` keys (`PROPERTY_KEYS`), two `IJ.` lines (`RUNTIME_LINE_RENAMES` and
`RUNTIME_LINES_DROPPED`) and the dump's heading. The three-way split for the keys lives in
`ij1/system_properties.py` — `KEPT`, `RENAMED`, `DROPPED` — because that is where the
thunks are and a classification kept apart from the values it classifies is two tables to
hold in step. `tests/test_utilities_rows.py` grades it from both ends, which is R1's last
clause: every kept name really means the same fact, and every dropped one really has no
analogue.

Eleven keys keep ij1's name, four are renamed, three are dropped:

    java.version    -> python.version          os.name         kept
    java.vendor     -> python.implementation   os.version      kept
    mrj.version        dropped                 os.arch         kept
    java.home       -> python.home             file.separator  kept
    java.compiler      dropped                 path.separator  kept
    java.class.path -> python.path             user.name       kept
    java.ext.dirs      dropped                 user.home       kept
                                               user.dir        kept
                                               user.country    kept
                                               file.encoding   kept
                                               java.io.tmpdir  kept

**`java.io.tmpdir` keeps its Java name and that is not an oversight.** R1 renames a
*runtime-identity* fact, and a temporary directory is the operating system's: the `java.`
prefix is a spelling accident of the JVM's property namespace rather than a claim about
Java, which is exactly what distinguishes it from `java.home`. The same reading is why
`file.separator` and `path.separator` keep theirs while `java.class.path` does not.

WHAT THE COMMITTED CELL SAYS, AND WHY NO REFERENCE FOR THE TEXT CAN EVER BE COMMITTED
=====================================================================================
`command-effects.tsv:398` records `wins=Results|Properties` on both specimens, 485 ms and
430 ms, and **not one character of the window's contents**. So the text is graded by the
shape below and not by ij1's output, and there is a second reason no reference for it can
ever be committed to this repository: `tools/redaction_sweep.py --check` greps every
tracked file for absolute user paths and account names, and `:52-54` prints `user.name`,
`user.home` and `user.dir` while `:59` prints `java.class.path`. **The one row whose whole
output is a property dump is the one row whose reference asset this repo's own ratchet
forbids.** Stated here rather than discovered by whoever tries.

That is what `tests/test_utilities_rows.py` grades instead: the key order, the two-space
indent, `show`'s null guard, `cores`' singular, `to_string`'s substring, the blank-line
positions, and the line *count* — every one of which is a fact about `JavaProperties.java`
and none of which carries a value off this machine.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `:42-50`, the applet arm. `IJ.getApplet()` is permanently null here — this package has no
  such accessor — so the four applet lines and the early `TextWindow` return are
  unreachable. `ij1/thread_lister.py` carries the same absence for the same reason, at its
  own `:16`. **The `list.add("")` at `:51` is kept**, because it is outside the `if` and is
  the blank line that splits the two `show` blocks.
* `:64-66`, `userDir`, `userHome` and `osName`. Three `System.getProperty` reads into
  locals that **no statement below them uses** — dead in ij1, and so not written here. A
  reader diffing this file against `JavaProperties.java` should find them missing and this
  bullet.
* `:129`, `System.gc()`. No counterpart is written: `gc.collect()` is not a transcription
  of a JVM hint, and ij1's own statement is advisory — `Runtime.gc()`'s javadoc says the
  VM *"makes a best effort"*. `ij1/about_box.py:128` declines the same statement for the
  same reason, which makes this the second site and the rule rather than the exception.
* The inner loop of `listMonitors` (`:146-147`), `gd.getConfigurations()`. An AWT
  `GraphicsDevice` can carry several `GraphicsConfiguration`s and a Qt `QScreen` is one
  screen with one geometry; `ij1/gui.screen_device_bounds` argues the flattening and says
  why ij1's own de-duplication at `:149` makes the two agree. That de-duplication **is**
  transcribed, in `list_monitors` below, because it also catches two devices reporting one
  rectangle.

THE FUZZY BOUNDARY `the-scope-floor.md` §2 NAMED IS NOW CLOSED FROM BOTH SIDES
==============================================================================
`docs/wayfinder/the-scope-floor.md` §2 named this class and `ij.plugin.ThreadLister` as
*"the fuzzy boundary, named rather than ruled"* — both *"print JVM state"*, so *"that is a
**fidelity** question — how faithful must a printed property list be ... Whoever takes
those rows decides it"*. [#321](https://github.com/aseeber/PyFiji/issues/321) ruled the
half it could reach (*a JVM fact is a divergence and an unbuilt PyFiji arm is a gap, and a
row is filed under the gap*) and measured that **neither row reached the question**. R1 is
the other half — what to do with a field that has **no** analogue — and this row is where
it lands first. `ij1/thread_lister.py` states #321's sentence and is still the place to
read it; `ij1/system_properties.py` is where R1 lives as data.

**The label is `Plugins > Utilities`' and not `Help`'s**, which `the-scope-floor.md` §2 has
wrong — it cites the row as `Help > ImageJ Properties`. `IJ_Props.txt` `utilities12` is the
only entry that names this class and `docs/wayfinder/command-inventory.tsv` has the row at
one path; ij1's `Help` menu has no such row.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import (
    gui,
    ij as ij_module,
    menus,
    open_dialog,
    prefs,
    system_properties,
    text_window,
)
from pyfiji.ij1.ij import IJ

#: `show(...)`'s keys in `run`'s own order — `:16-23` then `:52-61`, with `line.separator`
#: between them at `:25-40` and excluded because it is not a `show` call: it is read directly
#: and reformatted as `<cr>`/`<lf>` (see `LINE_SEPARATOR_NAMES`).
#:
#: **`mrj.version` is `IJ.isMacintosh()`-only** (`:18`) and is the one conditional member, so
#: an 18-key list is 17 keys on this desktop. Kept in the tuple with its condition beside it
#: rather than filtered, because the order is the transcription and a reader comparing this to
#: `JavaProperties.java` should find every line. R1 drops it everywhere in any case, so the
#: condition decides nothing here and is kept for the same reason: it is ij1's statement.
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

#: R1's rename applied to the two lines of `:73-81` that are **not** property keys, because
#: the block prints `IJ.` method names rather than `System.getProperty` names and so is
#: outside `system_properties`' three classes. `ij1 label -> (pyfiji label, thunk)`.
#:
#: One member, and the thunk is `python.version`'s — so the window's `IJ.pythonVersion` line
#: and its `python.version` line are the same string by construction, as ij1's
#: `IJ.javaVersion` and `java.version` lines are two readings of one property.
#:
#: **ij1's value is an `int` and PyFiji's is the dotted string**, which is the rename being
#: honest rather than tidy: `IJ.javaVersion()` returns `8`, `11`, `17` — a *major* version,
#: because every Java API gate is a major-version gate (`IJ.java:1195-1220` is six of them) —
#: and Python's gates are on minor versions, so `3` would be a number that distinguishes
#: nothing and `sys.version_info.minor` would be a number under a name that does not say
#: which 3 it is minor to.
RUNTIME_LINE_RENAMES = {
    "IJ.javaVersion": ("IJ.pythonVersion",                           # :75
                       lambda: system_properties.get_property("python.version")),
}

#: R1's drop applied to the same block. `ij1 label -> why`.
#:
#: `IJ.isJava18()` is `javaVersion >= 8` (`IJ.java:1210-1212`) — a **capability gate** and not
#: a fact: its whole purpose is to ask whether a JVM API is present. The nearest Python thing
#: is a `sys.version_info` comparison, and there is no boundary this port branches on, so a
#: renamed line would have to invent the question before it could answer it. `true` under the
#: Java name is the fabrication R1 forbids by name; `prefs.get_images_url`'s docstring already
#: records this port's standing reading of the predicate (permanently true on every JVM ij1
#: 1.54p runs on), and that reading is about `images.location` and not about a line in a
#: window.
#:
#: The other seven lines of `:73-81` are kept under their own names and are not here:
#: `getVersion` and `getFullVersion` are ImageJ facts rather than runtime ones
#: (`ij.get_version` argues it), and the five platform tests are the operating system's.
RUNTIME_LINES_DROPPED = {
    "IJ.isJava18()": (                                               # :76
        "a JVM capability gate -- javaVersion >= 8 (IJ.java:1210-1212) -- whose purpose is "
        "to ask whether a Java API is present; PyFiji branches on no Python version "
        "boundary, so a renamed line would invent the question to answer it, and true "
        "under the Java name is the fabrication R1 forbids"),
}

#: `:183` — the dump's heading, **and the four characters R1 changed.** ij1's is
#: `All Java Properties`; the module docstring argues that the heading was the whole of what
#: made the old refusal right.
FULL_DUMP_HEADING = "All Python Properties"

#: `:135` — `new TextWindow("Properties", "", list, 400, 500)`. The title is the one term the
#: committed cell records (`wins=Results|Properties`); the two numbers are the window's and
#: `ij1/text_window.remembered_geometry` is why they survive to `resize()` rather than being
#: overridden out of a preferences file — `Properties` is none of the three titles
#: `TextWindow.create:110-122` looks up.
WINDOW_TITLE = "Properties"
WINDOW_WIDTH = 400
WINDOW_HEIGHT = 500

#: `:139` — `listMonitors`' cap. Ten rectangles and the eleventh is dropped silently; ij1
#: allocates the array to this length at `:140` and the `n<max` conjunct at `:149` is what
#: enforces it.
MAX_MONITORS = 10


def _java_boolean(value):
    """Java's `""+boolean`, which is `true`/`false` and not Python's `True`/`False`.

    Fourteen of this row's lines concatenate a boolean into a string (`:76-81`, `:100-113`),
    which is the most any one class in this port does, and that is why this is a named helper
    where `fht.py:922`, `file_saver.py:363`, `recorder.py:1049` and `interpreter.py:2199` each
    spell the conditional inline. Not exported: the inline form is still right for a module
    with one or two sites, and a package-wide helper would be a refactor of nine files that
    this ticket did not ask for.
    """
    return "true" if value else "false"


def _java_str(value):
    """Java's `""+null`, which is the four characters `null`.

    `save_dialog._java_str` is the same function one module over and its docstring is where
    the `String.valueOf` reasoning is argued; it is private there, so this is a second copy
    rather than an import. Eight of this row's lines can reach it — `Menus.getPlugInsPath`,
    `getMacrosPath`, `OpenDialog.getDefaultDirectory` and the five `IJ.getDir` titles that
    answer `null` on an install without them — and on this desktop three of them do.
    """
    return "null" if value is None else str(value)


def show(properties, key):
    """show, JavaProperties.java:175-179 — one line, or nothing at all.

        void show(String property) {
            String p = System.getProperty(property);
            if (p!=null)
                list.add("  " + property + ": " + p);
        }

    A formatter over a mapping rather than a method reading `System`, so it is assertable
    with no property table. `JavaProperties._show` below is the method, and it is private
    for exactly that reason: ij1's name belongs to the formatter here, because the formatter
    is the part a test can hold to ij1's literal.

    Returns `None` for an absent key, which is ij1's *"add nothing"*: a caller collecting
    lines must get the same nothing rather than a blank line. **R1 reaches this method
    through its argument and not through its body** — a dropped key is a key the mapping has
    not got, which is the same `null` ij1 gets for a property its JVM has not got, so the
    line disappears by ij1's own rule rather than by a PyFiji branch.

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

    **`line.separator` is not in `PROPERTY_KEYS` and is not R1's business**, which is worth
    saying now that the other eighteen are classified: ij1 reads it with a bare
    `System.getProperty` at `:25` and this port reads `os.linesep`, the same fact under the
    runtime's own spelling, and the *printed* name is a literal in the format string on both
    sides rather than a property key. So the line keeps ij1's name because ij1's name is not
    a key — nothing was classified.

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
    line at `:99`.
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

    Its two callers are `:127`'s `Max window bounds` and `list_monitors` below.
    """
    if rect is None:                                                  # :162
        return ""
    x, y, width, height = rect
    return f"x={x},y={y},width={width},height={height}"               # :164


def list_monitors(bounds_list, out):
    """listMonitors, JavaProperties.java:138-159 — the de-duplicated screen list, or nothing.

        GraphicsDevice[] gs = ge.getScreenDevices();
        for (j...) for (i...) {
            Rectangle bounds = gc[i].getBounds();
            if (bounds!=null && !bounds.equals(bounds2) && n<max) { str[n++] = toString(bounds); bounds2 = bounds; }
        }
        if (n>1) for (i...) list.add("  Monitor"+(i+1)+": " + str[i]);

    `bounds_list` is the flattened device/configuration walk, which `ij1/gui
    .screen_device_bounds` supplies and argues; `out` is appended to rather than returned,
    which is ij1's arrangement — the method takes the `ArrayList` as its second argument.

    **Three things only reading this method says**, and all three are reproduced:

    1. **`bounds2` is the *previous* rectangle and not a set.** `:149` compares against the
       one before it, so A, B, A survives as three entries and A, A, B as two. ij1's own
       comment calls this de-duplication and it is not one; the window on a machine whose
       devices interleave would show a repeat.
    2. **The cap drops the eleventh silently** (`n<max`, `:149`), and `max` is the array's
       length at `:140`. No message, no ellipsis.
    3. **`n>1` means a single monitor prints nothing at all** (`:155`), not even
       `Monitor1:` — so on this desktop the block is empty and the `Max window bounds` line
       is the last before the dump. That is why `Screen size:` at `:121` exists as a separate
       line: the two blocks answer the one-screen and many-screen cases.
    """
    strings = [None] * MAX_MONITORS                                   # :140
    n = 0                                                             # :141
    bounds2 = None                                                    # :142
    for bounds in bounds_list:                                        # :143-148
        if bounds is not None and bounds != bounds2 and n < MAX_MONITORS:   # :149
            strings[n] = to_string(bounds)                            # :150
            n += 1
            bounds2 = bounds                                          # :151
    if n > 1:                                                         # :155
        for i in range(n):                                            # :156
            out.append(f"  Monitor{i + 1}: {strings[i]}")             # :157


class JavaProperties:
    """JavaProperties, JavaProperties.java:11-191. `PlugIn`, one row, one instance field.

    `list` (`:13`) is the `ArrayList` every method appends to and the window is built from.
    Spelled `lines` here, because `list` is a builtin and because the thing a reader wants
    from the name is that it is the window's text; ij1's field name is in this sentence so
    the rename is findable.
    """

    def __init__(self):
        self.lines = []                                               # :13

    def run(self, arg):
        """run(String), JavaProperties.java:15-136 — the whole report, under R1.

        The argument is ignored in ij1 too: the props entry is a bare class name, so
        `Executer` sends `""` and no arm reads it.

        Returns the window, which ij1 drops (`:135` is a bare `new TextWindow(...)`).
        Returned here because `ij1/` has no other handle on it and a test needs one, which
        is `command_lister.show_list`'s arrangement and its reason. `None` on the
        `IJ.getInstance()==null` arm, where ij1 opens no window either.
        """
        self._show("java.version")                                    # :16
        self._show("java.vendor")                                     # :17
        if IJ.is_macintosh():                                         # :18
            self._show("mrj.version")
        self._show("os.name")                                         # :19
        self._show("os.version")                                      # :20
        self._show("os.arch")                                         # :21
        self._show("file.separator")                                  # :22
        self._show("path.separator")                                  # :23

        self.lines.append(line_separator_line(os.linesep))            # :25-40
        # `:42-50`, the applet arm — see the module docstring. `:51` is outside it.
        self.lines.append("")                                         # :51

        self._show("user.name")                                       # :52
        self._show("user.home")                                       # :53
        self._show("user.dir")                                        # :54
        self._show("user.country")                                    # :55
        self._show("file.encoding")                                   # :56
        self._show("java.home")                                       # :57
        self._show("java.compiler")                                   # :58
        self._show("java.class.path")                                 # :59
        self._show("java.ext.dirs")                                   # :60
        self._show("java.io.tmpdir")                                  # :61

        self.lines.append("")                                         # :63
        # `:64-66` are three dead locals; the module docstring says so.
        path = prefs.properties_path()                                # :67
        if path is not None:                                          # :68
            self.lines.append(f"  *Custom properties*: {path}")       # :69
        path = prefs.custom_prefs_path()                              # :70
        if path is not None:                                          # :71
            self.lines.append(f"  *Custom preferences*: {path}")      # :72
        self.lines.append(f"  IJ.getVersion: {ij_module.get_version()}")          # :73
        self.lines.append(                                                        # :74
            f"  IJ.getFullVersion: {ij_module.get_full_version()}")
        self._runtime_line("IJ.javaVersion")                                      # :75
        # `:76`, `IJ.isJava18()` — dropped by R1, `RUNTIME_LINES_DROPPED`.
        self.lines.append(f"  IJ.isLinux: {_java_boolean(IJ.is_linux())}")        # :77
        self.lines.append(                                                        # :78
            f"  IJ.isMacintosh: {_java_boolean(IJ.is_macintosh())}")
        self.lines.append(f"  IJ.isMacOSX: {_java_boolean(IJ.is_mac_osx())}")     # :79
        self.lines.append(f"  IJ.isWindows: {_java_boolean(IJ.is_windows())}")    # :80
        self.lines.append(f"  IJ.is64Bit: {_java_boolean(IJ.is_64_bit())}")       # :81
        self.lines.append("")                                                     # :82

        for title in GET_DIR_TITLES:                                  # :83-93
            self.lines.append(
                f'  IJ.getDir("{title}"): '
                f"{_java_str(ij_module.get_directory(title))}")
        self.lines.append("")                                         # :94

        self.lines.append(                                                        # :96
            f"  Menus.getPlugInsPath: {_java_str(menus.plugins_path())}")
        self.lines.append(                                                        # :97
            f"  Menus.getMacrosPath: {_java_str(menus.macros_path())}")
        self.lines.append(f"  Prefs.getImageJDir: {prefs.imagej_dir()}")          # :98
        self.lines.append(                                                        # :99
            f"  Prefs.getThreads: {prefs.get_threads()}{cores(os.cpu_count())}")
        for label, value in self._prefs_block():                       # :100-113
            self.lines.append(f"  Prefs.{label}: {_java_boolean(value)}")
        self.lines.append(f"  Prefs dir: {prefs.prefs_dir()}")                    # :114
        self.lines.append(                                                        # :115
            f"  Current dir: {_java_str(open_dialog.get_default_directory())}")
        self.lines.append(f"  Sample images dir: {prefs.get_images_url()}")       # :116
        self.lines.append(f"  Memory in use: {ij_module.free_memory()}")          # :117

        screens = gui.screen_device_bounds()                          # :126, hoisted
        s1 = screens[0] if screens else None                          # :118
        s2 = gui.screen_bounds()                                      # :119
        if s1 == s2:                                                  # :120
            self.lines.append(f"  Screen size: {s1[2]}x{s1[3]}")      # :121
        else:                                                         # :122
            self.lines.append(                                        # :123
                f"  Size of primary screen: {s1[2]}x{s1[3]}")
            self.lines.append(                                        # :124
                f'  Size of "ImageJ" screen: {s2[2]}x{s2[3]}')
        self.lines.append(                                            # :127
            f"  Max window bounds: {to_string(gui.max_window_bounds())}")
        list_monitors(screens, self.lines)                            # :128
        # `:129`, `System.gc()` — see the module docstring.
        self.do_full_dump()                                           # :130
        if not IJ._has_application():                                 # :131
            for line in self.lines:                                   # :132-133
                IJ.log(line)
            return None
        return text_window.open_window(                               # :135
            WINDOW_TITLE, "", self.lines, WINDOW_WIDTH, WINDOW_HEIGHT)

    def _prefs_block(self):
        """`:100-113` — the fourteen `Prefs` booleans, in ij1's order, as `(label, value)`.

        **Fourteen lines and thirteen fields**: `useInvertingLut` is printed **twice**,
        at `:108` and `:110`, with `intelByteOrder` between them. That is ij1's and it is
        reproduced rather than tidied (ADR 0005) — the duplicate is almost certainly a copy
        of `:108` that was meant to become something else, and a port that printed thirteen
        lines would differ from ij1 in a way a user can see.

        A method rather than a constant because four of the thirteen are read through
        `prefs.bit()` and one through `prefs.get()`, and binding those at class-definition
        time would freeze a session's preferences into the class — `functions
        ._settings_pairs`' reason, one module over.

        **Three of the thirteen are printed and not obeyed here**, which their `Bit` notes in
        `ij1/prefs.py` say at the line: `open100Percent` and `blackCanvas` have no reader in
        `ui/image_window`, and `requireControlKey` has no bare-letter accelerator arm to
        close because PyFiji's shortcuts are Qt's (ADR 0002). The window reports the
        preference, which is what ij1's window does; whether a preference changes anything is
        the row that reads it, and this row reads none of them.
        """
        return (
            ("open100Percent", prefs.bit(prefs.ONE_HUNDRED_PERCENT_BIT)),    # :100
            ("blackBackground", prefs.black_background()),                   # :101
            ("useJFileChooser", prefs.bit(prefs.JFILE_CHOOSER_BIT)),         # :102
            ("weightedColor", prefs.get(prefs.WEIGHTED_COLOR)),              # :103
            ("blackCanvas", prefs.bit(prefs.BLACK_CANVAS_BIT)),              # :104
            ("pointAutoMeasure", prefs.point_auto_measure),                  # :105
            ("pointAutoNextSlice", prefs.point_auto_next_slice),             # :106
            ("requireControlKey", prefs.bit(prefs.REQUIRE_CONTROL_BIT)),     # :107
            ("useInvertingLut", prefs.bit(prefs.USE_INVERTING_LUT_BIT)),     # :108
            ("antialiasedTools", prefs.bit(prefs.ANTIALIASED_TOOLS_BIT)),    # :109
            ("useInvertingLut", prefs.bit(prefs.USE_INVERTING_LUT_BIT)),     # :110, ij1's repeat
            ("intelByteOrder", prefs.bit(prefs.INTEL_BYTE_ORDER_BIT)),       # :111
            ("noPointLabels", prefs.bit(prefs.NO_POINT_LABELS_BIT)),         # :112
            ("disableUndo", prefs.disable_undo),                             # :113
        )

    def _show(self, java_key):
        """`show(String)`'s body, JavaProperties.java:175-179, with R1 in front of it.

        Private, because the module-level `show` above holds ij1's name in this file: that
        one is the formatter a test can hold to ij1's literal and this one is the statement
        that reaches the runtime. `thread_lister`'s formatters are split from their walk the
        same way and for the same reason.

        **R1 is one line and it is the `printed_name` lookup.** A dropped key returns `None`
        and this appends nothing, which is `:177`'s own `p!=null` arm reached by a different
        route; a renamed key is shown under the Python name, which is R1's *key and value
        together*. Nothing here decides which of the three a key is —
        `ij1/system_properties.py` does, once.
        """
        name = system_properties.printed_name(java_key)               # R1
        if name is None:
            return
        value = system_properties.get_property(name)                  # :176
        line = show({name: value} if value is not None else {}, name)
        if line is not None:                                          # :177
            self.lines.append(line)                                   # :178

    def _runtime_line(self, ij1_label):
        """One of `:73-81`'s `IJ.` lines, renamed by R1 if `RUNTIME_LINE_RENAMES` says so.

        Appends nothing when the thunk answers `None`, which is `show`'s null rule applied
        one block down: the line is a fact about the runtime and a runtime that will not
        say has no line, not a blank one.
        """
        label, thunk = RUNTIME_LINE_RENAMES[ij1_label]
        value = thunk()
        if value is not None:
            self.lines.append(f"  {label}: {value}")

    def do_full_dump(self):
        """doFullDump, JavaProperties.java:181-189 — the table, under R1's heading.

            list.add("");
            list.add("All Java Properties");
            Properties props = System.getProperties();
            for (Enumeration en=props.keys(); en.hasMoreElements();)
                list.add("  "+key+": "+(String)props.get(key));

        **This is the statement the old refusal was about**, and the module docstring argues
        why changing four characters of `:183` is what makes it honest rather than a
        loophole. `system_properties.properties()` is the enumeration and its docstring
        carries the one divergence: the order is `PROPERTY_KEYS`' where ij1's is a
        `Hashtable`'s, which is to say ij1's is no order at all.

        The heading carries **no** leading spaces and the entries carry two, which is `:183`
        against `:187` and is what makes the dump read as indented under its heading.
        """
        self.lines.append("")                                         # :182
        self.lines.append(FULL_DUMP_HEADING)                          # :183
        props = system_properties.properties()                        # :184
        for key in props:                                             # :185-186
            self.lines.append(f"  {key}: {props[key]}")               # :187


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **A `MENU_ROWS` entry as of
#: [#648](https://github.com/aseeber/PyFiji/issues/648)**, where it was a `MENU_GAPS` one for
#: the whole of this module's history: `MENU_ROWS` is the table of labels a click *runs*.
#:
#: The argument is `""` — `IJ_Props.txt` `utilities12` is a bare class name, so `Executer`
#: sends the empty string and `run` ignores it, as ij1's does.
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label; this one holds one.
MENU_ROWS = {
    "ImageJ Properties": "",                         # IJ_Props.txt utilities12
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = JavaProperties
