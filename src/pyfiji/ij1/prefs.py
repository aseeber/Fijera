"""TRANSCRIPTION — ij/Prefs.java, as a registry rather than a bag of statics.

ij1 keeps preferences as ~90 public static fields on `Prefs` plus keys read
lazily at their call sites, and **nothing in the type says which of them survive
a restart**. Four have been caught looking persisted and not being — see
`CONTEXT.md`'s tenth caution — so this module makes the distinction structural:
a `Key` cites where its *live* load and save sites are, and `persisted` is
**computed** from both existing rather than declared by hand. A key with a load
and no save cannot claim to persist, because the type will not let it.

**The file is read now** (`load` below), which it was not before
[#30](https://github.com/aseeber/PyFiji/issues/30) — and only for the keys this registry
already names. `docs/adr/0011-preferences.md` holds the decision and
`docs/wayfinder/ij-prefs-audit.md` the per-key evidence for all 196 keys in the team's own
file.

**AND THERE ARE TWO FILES SINCE [#649](https://github.com/aseeber/PyFiji/issues/649).**
`IJ_Prefs.txt` is Fiji's and is still **never written** — `save` refuses a destination with
that name, which is ADR 0011 section 1 as code rather than as a convention. PyFiji writes
its own, `~/PyFiji/PyFiji_Prefs.txt`, in `java.util.Properties.store` format, at quit;
`load` layers it over Fiji's so a key PyFiji holds wins and the rest come from ij1's file.
`docs/adr/0022-what-pyfiji-writes.md` is the record and
[#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 is where the ruling was taken.
`save`, `save_plugin_prefs`, `store_properties` and `save_convert` are the write half, with
`SAVE_GAPS` for the statements of `Prefs.savePreferences` this port has no producer for.

TWO FILES, ONE CHAINED LOOKUP
-----------------------------
`Prefs.java:207-208` is the whole architecture and it is easy to miss:

    static Properties ijPrefs = new Properties();
    static Properties props = new Properties(ijPrefs);

`props` holds `IJ_Props.txt` — 378 keys, shipped inside `ij.jar` — with `ijPrefs`
as its *defaults chain*, so `Prefs.getInt`/`getColor`/`getString` try the shipped
file **first** and fall back to the user's. Overlap between the two on this
install is **zero keys**, measured, so the precedence is unexercised; a future
`IJ_Props.txt` key would silently win over the user's setting. PyFiji's
equivalent of `IJ_Props.txt` is its own hardcoded tables (`ij1/menus.py`), which
is why the chain collapses here to *session set > file > default*.

TWO NAMESPACES, AND THE DOT DECIDES WHICH
-----------------------------------------
    undotted    `Prefs.getInt("menu.size", 15)` reads `props`, so it sees both
                files. Written only by a named saver in `savePreferences`
                (`Prefs.java:495-520` plus seven delegates); an undotted key no
                saver owns is dropped from the file on the next save.
    dotted      `Prefs.get("zproject.method", 0)` reads `ijPrefs` under
                `"." + key` (`Prefs.java:266`) and cannot see `IJ_Props.txt` at
                all — measured. `Prefs.set` writes the same way and **throws**
                unless the key has a dot at index >= 1 (`:227-228`). Every dotted
                key round-trips automatically, because `savePluginPrefs`
                (`:674-680`) copies each one back whether or not its plugin is
                loaded. 144 of the team's 196 keys survive by that rule alone.

TWO TIMINGS, AND THEY ARE OBSERVABLY DIFFERENT
----------------------------------------------
Every `Key` cites which one it has, because the difference shows up as soon as
anything can change a setting mid-session:

    CLASS_LOAD  a static initialiser: `Roi.ROIColor` (`Roi.java:71`),
                `Toolbar.foregroundColor` (`:102`), `Analyzer` (`:40`),
                `NewImage` (`:26-30`), `ImportDialog` (`:32-37`),
                `PlotWindow` (`:52`, `:106-109`), `ParticleAnalyzer` (`:98`),
                `FileSaver` (`:24`), `Animator` (`:12`), `FloatBlitter` (`:15`).
                The file reaches the field once; the field then reaches its
                readers on every access — `Roi.java:1302` picks `ROIColor` up at
                *draw* time, so `Roi.setColor` does reach ROIs already made. What
                cannot happen is the file being consulted twice.
    CALL_SITE   read per invocation: `ZProjector.method` is an *instance* field
                initialiser (`ZProjector.java:27`) and the dialog writes the
                choice back with `Prefs.set` (`:174`), so a second Z-projection
                in one session sees the first one's answer where a second ROI
                would not see a re-read file. `CanvasResizer.java:14` is the same
                shape.

`ImageJ.java:160` calls `Prefs.load` **before `Menus` (`:162`) and `Toolbar`
(`:168`)**, so in ij1 every static initialiser runs after the file is in memory by
construction. (Not the constructor's first statement — `:148-159` precede it — but
they read no preference, which is the part that matters.) Python has
no such luck: `roi.py`'s `ROI_COLOR = prefs.get(prefs.ROICOLOR)` runs at *import*.
So `get` records what it has served and `load` raises `PrefsLoadedTooLate` if the
file arrives after a read — ij1's implicit guarantee, made loud instead of
silently serving a default.

THE BITFIELD IS NOT A SET OF SETTINGS
-------------------------------------
`prefs.options` and `options2` are packed ints loaded once (`Prefs.loadOptions`,
`:551-601`). Eleven of the 46 bits have no live load line: the load is commented
out, or there is no load at all. Their fields hold whatever the declaration says
**regardless of the file**, so a reader that reproduced the file bit by bit would
be wrong. `Bit.loaded` makes that structural — `bit()` refuses to consult the
file for a bit ij1 does not.

The team's own value is the proof. `prefs.options=549601296` differs from ij1's
default in four bits — ANTIALIASING, ANTIALIASED_TOOLS, DOUBLE_BUFFER,
SHOW_ALL_SLICE_ONLY — and not one is loaded, so all four are artifacts of
`saveOptions` and `loadOptions` disagreeing:

    549457938 - (1<<1) - (1<<12) + (1<<14) + (1<<17) == 549601296

which is ij1's default put through exactly one save. Nobody chose any of it. One
of the four is a live trap: the file has ANTIALIASED_TOOLS **off** while the
running Fiji reports `Prefs.antialiasedTools: true` (measured), so a faithful
reader would switch off the toolbar antialiasing #16 and #17 matched.
"""
from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pyfiji.ij1 import ij

CLASS_LOAD = "class-load"       # a static initialiser; the file is read once
CALL_SITE = "call-site"         # read per invocation, as the dotted keys are

#: `Prefs.PREFS_NAME`, `Prefs.java:28`.
PREFS_NAME = "IJ_Prefs.txt"

#: `Prefs.KEY_PREFIX`, `Prefs.java:41` — the dot `Prefs.get(String,…)` and
#: `Prefs.set(String,…)` put in front of every key of the dotted namespace, and the one
#: `savePluginPrefs` (`:674-680`) tests for. Declared here because `set_string` and
#: `save_plugin_prefs` below are the two statements that read it in ij1;
#: `control_panel.KEY_PREFIX` is an alias of this one rather than a second spelling.
KEY_PREFIX = "."


class PrefsLoadedTooLate(RuntimeError):
    """`load` was called after a preference had already been served.

    ij1 cannot hit this — `ImageJ.java:160` loads before the classes with
    preference static initialisers are touched. Python can, because a module body
    runs at import, so this is the guarantee ij1 gets from ordering, enforced.
    """


@dataclass(frozen=True)
class Key:
    """One preference, with its provenance attached.

    `load` and `save` are citations of the sites that *actually run* — a line
    inside a comment is not a site. `None` means there is none, and the reason
    belongs in `note`.

    `parse` is what turns the file's string into the value, and its presence is
    the audit's line: a key with no `parse` is in this registry for the evidence
    it carries, not to be read. `timing` says which of ij1's two read timings the
    key has and is meaningless without a `load` to cite it against.
    """
    name: str
    default: Any
    load: str | None = None
    save: str | None = None
    note: str = ""
    timing: str = ""
    parse: Callable[[str], Any] | None = None

    @property
    def persisted(self) -> bool:
        """A preference must be read at startup *and* written on save. Anything
        missing either end is a session variable wearing a preference's name."""
        return self.load is not None and self.save is not None

    @property
    def read_from_file(self) -> bool:
        """Whether `get` will consult the file. A key ij1 does not load cannot
        be read here either, whatever the file says."""
        return self.parse is not None and self.load is not None

    @property
    def dotted(self) -> bool:
        """Which namespace the key lives in. `Prefs.set` requires a dot at index
        >= 1 (`Prefs.java:227-228`) and stores under `"." + key`, so a key that
        appears in the file with a leading dot is reached by that API and is
        invisible to `getInt`/`getColor`."""
        return self.name.startswith(".")


@dataclass(frozen=True)
class Bit:
    """One member of `prefs.options` or `prefs.options2`.

    Not a `Key`: it has no name in the file, only a position in a shared int, and
    the thing worth knowing about it is whether `loadOptions` still reads it.
    `field` is the `Prefs` static it lands in, and `default` is that field's
    declared value — which is what ij1 uses when `loaded` is false, *ignoring the
    file*.
    """
    name: str
    position: int
    field: str
    loaded: bool
    default: bool
    note: str = ""

    @property
    def mask(self) -> int:
        return 1 << self.position


# ---------------------------------------------------------------------------
# Value parsers, transcribed rather than approximated. `Prefs.getInt` is
# `Integer.decode`, which is not `int(s)`.
# ---------------------------------------------------------------------------

def parse_int(s: str) -> int:
    """java.lang.Integer.decode, as `Prefs.getInt` calls it (`Prefs.java:769`).

    Three radix prefixes and no whitespace tolerance:

        #FF or 0xFF or 0XFF   hex          (this is how a colour is stored)
        0755                  **octal**    — so `jpeg=085` is 69, not 85
        85                    decimal

    A leading `+` or `-` is allowed before the prefix. Raises `ValueError` where
    Java raises `NumberFormatException`; the caller decides what that means,
    because `getInt` swallows it and returns its default (`:775-776`).
    """
    if not s:
        raise ValueError("empty")
    sign, body = 1, s
    if body[0] in "+-":
        sign = -1 if body[0] == "-" else 1
        body = body[1:]
    if body.startswith(("0x", "0X")):
        radix, digits = 16, body[2:]
    elif body.startswith("#"):
        radix, digits = 16, body[1:]
    elif body.startswith("0") and len(body) > 1:
        radix, digits = 8, body[1:]
    else:
        radix, digits = 10, body
    if not digits:
        raise ValueError(s)
    # int(x, radix) accepts underscores and a sign inside the digits; Java's
    # Integer.valueOf(String, int) accepts neither, so check before converting.
    legal = "0123456789abcdef"[:radix]
    if not all(c.lower() in legal for c in digits):
        raise ValueError(s)
    return sign * int(digits, radix)


def parse_double(s: str) -> float:
    """`Prefs.getDouble` is `Double.valueOf` (`Prefs.java:783`), which does trim
    and does accept `Infinity` and `NaN` — `div-by-zero=Infinity` relies on it."""
    return float(s.strip())


def parse_string(s: str) -> str:
    """`Prefs.get(String,String)` (`:265-271`) — the value, verbatim.

    Not `str.strip()`, and that is the point of having the function at all rather
    than passing `str`: the `double` overload trims because `Double.valueOf` does,
    and this one cannot, because a trailing space in a path is a trailing space in a
    path. `parse_properties` has already removed the line's own leading whitespace
    and resolved its escapes, so what arrives here is what ij1's `Properties` gives
    `getProperty`.
    """
    return s


def parse_bool(s: str) -> bool:
    """`Prefs.getBoolean` (`:799-805`) and the dotted `get` (`:291-296`) are both
    `value.equals("true")`, so anything else at all is false — not an error."""
    return s == "true"


def parse_color(s: str) -> tuple[int, int, int] | None:
    """`Prefs.getColor`, `Prefs.java:809-814`, sentinel and all:

        int i = getInt(key, 0xaaa);
        if (i == 0xaaa) return defaultColor;
        return new Color((i>>16)&0xFF, (i>>8)&0xFF, i&0xFF);

    `None` means "use the default", which is what ij1 does — and reproduces its
    one defect: `0xaaa` is a *reachable* colour, so a file saying
    `roicolor=#000AAA` is read as though the key were absent. ADR 0005 says
    Fiji's defects are reproduced rather than improved on.

    An undecodable value takes the same path, because `getInt` returns its
    default when `Integer.decode` throws.
    """
    try:
        i = parse_int(s)
    except ValueError:
        return None
    if i == 0xaaa:
        return None
    return ((i >> 16) & 0xFF, (i >> 8) & 0xFF, i & 0xFF)


# ---------------------------------------------------------------------------
# The file. A java.util.Properties reader, because that is what it is.
# ---------------------------------------------------------------------------

_PARSE_PROPS_CACHE: dict[str, dict[str, str]] = {}


def parse_properties(text: str) -> dict[str, str]:
    """`java.util.Properties.load`, enough of it for this file.

    `IJ_Prefs.txt` is written by `Properties.store` (`Prefs.savePrefs`,
    `Prefs.java:683-688`), so it is **not** an INI file and `split("=")` is wrong
    in four ways the team's own file exercises:

      * `#` `=` `:` and leading whitespace in a value are backslash-escaped —
        `roicolor=\\#FFFF00` is the colour `#FFFF00`.
      * a Windows path is double-escaped: `C\\:\\\\Users` is `C:\\Users`.
      * the separator may be `=`, `:`, or whitespace, and the first *unescaped*
        one wins.
      * a line ending in a single backslash continues onto the next.

    `\\uXXXX` is legal and handled. Lines starting `#` or `!` are comments.
    """
    cached = _PARSE_PROPS_CACHE.get(text)
    if cached is not None:
        _PARSE_PROPS_CACHE[text] = _PARSE_PROPS_CACHE.pop(text)
        return dict(cached)
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\r")
        i += 1
        s = line.lstrip(" \t\f")
        if not s or s[0] in "#!":
            continue
        while _ends_with_odd_backslash(s) and i < len(lines):
            s = s[:-1] + lines[i].rstrip("\r").lstrip(" \t\f")
            i += 1
        j, esc = 0, False
        while j < len(s):
            c = s[j]
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c in "=: \t\f":
                break
            j += 1
        key = _unescape(s[:j])
        rest = s[j:].lstrip(" \t\f")
        if rest[:1] in ("=", ":"):
            rest = rest[1:].lstrip(" \t\f")
        out[key] = _unescape(rest)
    if len(_PARSE_PROPS_CACHE) >= 64:
        del _PARSE_PROPS_CACHE[next(iter(_PARSE_PROPS_CACHE))]
    _PARSE_PROPS_CACHE[text] = dict(out)
    return out


def _ends_with_odd_backslash(s: str) -> bool:
    n = 0
    while n < len(s) and s[len(s) - 1 - n] == "\\":
        n += 1
    return n % 2 == 1


def _unescape(s: str) -> str:
    if "\\" not in s:
        return s
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\" or i + 1 >= len(s):
            out.append(c)
            i += 1
            continue
        n = s[i + 1]
        if n == "u":
            out.append(chr(int(s[i + 2:i + 6], 16)))
            i += 6
            continue
        out.append({"n": "\n", "t": "\t", "r": "\r", "f": "\f"}.get(n, n))
        i += 2
    return "".join(out)


_imagej_dir: str | None = None


def _path_sep() -> str:
    """Platform path separator: `ij.FILE_SEPARATOR` on Windows, `'/'` on POSIX."""
    return ij.FILE_SEPARATOR if ij.IJ.is_windows() else "/"


def _path_exists(p: Path) -> bool:
    """`p.exists()`, treating `OSError` (including sandbox `PermissionError`) as absent."""
    try:
        return p.exists()
    except OSError:
        return False


def imagej_dir() -> str:
    """`Prefs.getImageJDir`, `Prefs.java:380-392` — where am I installed, ending in
    a separator. Four rungs, of which **ij1 itself can only ever reach two**.

    EVIDENCE (ADR 0014 asks for a tier; this is why there is not one, which is the
    ADR's own preferred shape — derived, never assigned). A tier is derived from
    whether a **command's** observable varies across two specimens, and no menu row
    runs this: it is a mechanism, and the effect reference has no column for it. The
    ADR puts the tier line in the *module* docstring; this module's covers ~90
    preference keys, so a note about one function's evidence sits on the function.

    What *is* measured is the convention rather than the value, and the reference is
    where. `<fiji>` is not a stand-in for the install root — it is built as
    `String(IJ.getDirectory("imagej"))` with one trailing separator stripped
    (`tools/command_effects.js:349`), so all 36 `img.fi=<fiji>/samples/…` cells are
    this function's own answer on the team's running Fiji, and that strip is direct
    evidence of the trailing separator asserted below. The value itself is
    unmeasurable from the reference **by construction**, since redaction is exactly
    what removed it — which is why the value's rule is transcribed from source and
    only its shape is asserted against a measurement.

        String path = Menus.getImageJPath();     // rung 1
        if (path==null) {
            String ijPath = ImageJDir;           // rung 2
            if (ijPath==null)
                ijPath = getPluginsDirProperty();     // rung 3
            if (ijPath==null)
                ijPath = System.getProperty("user.dir");   // rung 4
            return ijPath + File.separator;
        } else
            return path;

    **Rung 1 is live as of #75, and it provably cannot change the answer.** It reads
    `Menus.ImageJPath`, which `Menus.setupPluginsAndMacrosPaths` sets
    (`Menus.java:1001-1060`, transcribed as `menus.setup_plugins_and_macros_paths`);
    before that ticket PyFiji ran no plugin scan, so the state was never produced and
    this docstring called the rung structurally absent. It is produced now — and the
    reason to say *cannot change the answer* rather than *now answers first* is that
    **every arm of that method which assigns `ImageJPath` derives it from
    `Prefs.getHomeDir()`**, which is the same field rung 2 reads:

    * `:1007`, the `endsWith("plugins")` arm — `currentDir + separator`
    * `:1023`, the ordinary arm — `ijDir + separator`, and `ijDir` *is* `currentDir`
      unless the `plugins.dir` system property is set
    * `:1027`, the fallback arm — `currentDir + separator` again
    * `:1043` sets it to `null`, so rung 1 declines and rung 2 answers

    The one arm that would differ is `:1037`'s `f.getParent()`, reached only through
    `plugins.dir`, and Python has no system properties for a launcher to set. So
    rung 1 and rung 2 agree here by construction, which is asserted directly rather
    than assumed — a future arm that broke the identity would be a finding, and the
    test is what would find it. What making the rung live buys is not a different
    answer but an honest one: the ladder is now the ladder ij1 walks.

    **Rung 2 is the one that decides, and it is a SNAPSHOT.**
    `Prefs.load` opens with `if (ImageJDir==null) ImageJDir =
    System.getProperty("user.dir")` (`:304-305`), and `ImageJ.java:160` calls
    `Prefs.load` before `Menus` (`:162`) and `Toolbar` (`:168`), so in a launched
    ImageJ this rung is never null. `ImageJDir` is assigned at exactly two lines in
    all of `Prefs.java` — that guarded `:305` and `setHomeDir`'s `:447`, which only
    `-ijpath` reaches (`ImageJ.java:741-743`, parsed before the constructor).
    **`--ijpath` exists here too now**, and `set_home_dir` below is that second
    assignment; note that it is *unguarded*, so it overwrites a capture rather than
    being blocked by one — see its own docstring, because #75's ticket had this the
    other way round.

    **That the rung caches is the whole of why this function does not call
    `os.getcwd()` on every ask**, and getting it wrong was a live divergence rather
    than a nicety. Java has no `chdir` at all: `user.dir` is fixed at JVM start, and
    `:304`'s `if (ImageJDir==null)` then freezes it again. So ij1 answers the *same
    string for a whole session* no matter what. A `return os.getcwd() + sep` would
    have let a mid-session directory change silently relocate the sample cache,
    which is a thing ij1 cannot do. The capture below is `:304-305`'s guard
    transcribed, lazily, so the same freeze happens here.

    DECLARED DIVERGENCE in *where* the capture lives, not in what it yields. ij1
    assigns inside `Prefs.load`; this assigns on first ask. The two coincide in a
    normal launch — `load` calls `prefs_path`, which asks this function, so the
    capture happens exactly where ij1's does — but PyFiji can run with `load`
    skipped (`--no-prefs`), a state ij1 has no equivalent of, and a `None` left
    behind by an absent `load` would be a crash rather than an answer. `reset`
    clears it, which is what makes a test able to model a *second launch* rather
    than a directory change within one.

    **Rungs 3 and 4 are therefore unreachable in any application launch**, and are
    transcribed as comments rather than as live branches — writing them as code
    would claim a reachability ij1 does not have. Rung 3 reads the `plugins.dir`
    system property (`:394-407`), which Python has no equivalent of either; rung 4
    is `user.dir`, the value rung 2 already arrived holding. So the ticket's
    "ending at `user.dir`" is right about the value and one rung out about the
    branch.

    A window ij1 has, and PyFiji now has as well: rung 1 cannot fire *during* the
    preferences search, because `Menus` is not constructed until
    `ImageJ.java:162`. So ij1's `getImageJDir()` can answer twice in one session —
    rung 2 first, rung 1 once `Menus` exists. **The window is real here and
    unobservable**, by the identity argued above: PyFiji's two answers agree, so a
    caller cannot tell which side of `menus.setup_plugins_and_macros_paths` it asked
    from. That the window exists at all is why `--ijpath` is applied at the entry
    point before `prefs.load` rather than later — see `set_home_dir`.

    **THE CONSEQUENCE, out loud: launch PyFiji from a different working directory
    and you get a different ImageJ directory, and therefore a different sample
    cache.** That is not a divergence — ij1 answers from `user.dir` under the same
    conditions, which is precisely the branch being transcribed. It is stated
    because the effect it has is invisible until a sample fails to be found. Note
    *launch*: within one run the answer is frozen, as ij1's is.

    Reproduced along with its defect: at a drive root `user.dir` already ends in a
    separator and ij1's bare `+ File.separator` doubles it, so a launch from `C:\\`
    answers `C:\\\\`. `command_effects.js:386` guards `FIJI_DIR.length > 3` against
    exactly that, which is corroboration rather than coincidence. ADR 0005
    reproduces Fiji's defects; `IJ.addSeparator` downstream will not add a third,
    and `prefs_path`'s `[:-1]` takes the doubling back off.

    The separator is `ij.FILE_SEPARATOR` and not a constant of this module's own.
    `Prefs` does declare its own `separator` (`:66`), but the only line reproduced
    here is `:389`'s `ijPath + File.separator`, and `Prefs.separator`'s one use is
    in `loadPreferences` (`:465`), which is deliberately not reproduced — see
    `prefs_path`. A second constant would have transcribed a field nothing here
    reads, and any test pinning the two equal is a tautology while both spell
    `ntpath.sep`.
    """
    # Imported here and not at module scope, for the reason `get_images_url` gives:
    # `menus` reaches back into this module, and a top-level import in both
    # directions is a cycle waiting for whichever is imported first. ij1 has the
    # same mutual dependency and Java tolerates it; one of the two edges has to be
    # deferred here, and this is the edge with one caller.
    from pyfiji.ij1 import menus

    path = menus.imagej_path()                                     # :382, rung 1
    if path is not None:
        return path                                                # :391
    return home_dir() + _path_sep()                                # :384-389


def home_dir() -> str:
    """`Prefs.getHomeDir`, `Prefs.java:376-378` — the ImageJ directory **without** a
    trailing separator, which is the whole of what its javadoc says it is for
    (`:374-375`: *"replaced by getImageJDir(), which, unlike this method, returns a
    path that ends with File.separator"*).

    Two callers, and they are the two halves of why the field exists:
    `imagej_dir` above reads it as rung 2, and `menus.setup_plugins_and_macros_paths`
    reads it as the directory a `plugins/` tree hangs off (`Menus.java:1003`, whose
    comment says `// "user.dir"` — ij1's own comment, stale in ij1 the moment
    `-ijpath` is passed).

    DECLARED DIVERGENCE, and it is `imagej_dir`'s already-declared one extended by
    one function. ij1 returns the raw field and so can return `null`; `Prefs.load`
    fills it at `:304-305` and `ImageJ.java:160` calls `load` before `Menus` exists,
    so ij1 never observes the null. PyFiji **can**: `--no-prefs` skips `load`, a mode
    ij1 has no equivalent of. So the capture happens here, on first ask, exactly as
    `imagej_dir`'s did before this function existed — and the consequence is that
    `setupPluginsAndMacrosPaths`' `if (currentDir==null) return;`
    (`Menus.java:1004-1005`) is unreachable rather than untranscribed. Naming it is
    the point: without the capture, `python -m pyfiji --no-prefs` would take that
    early return and answer every jar, LUT and macro row with silence.
    """
    global _imagej_dir
    if _imagej_dir is None:                                        # :304
        _imagej_dir = os.getcwd()                                  # :305
    return _imagej_dir                                             # :377


def set_home_dir(path: str) -> None:
    """`Prefs.setHomeDir`, `Prefs.java:444-448` — what `--ijpath` assigns.

        static void setHomeDir(String path) {
            if (path.endsWith(File.separator) || path.endsWith("/"))
                path = path.substring(0, path.length()-1);
            ImageJDir = path;
        }

    **One** separator, and only from the end — so `X\\\\` becomes `X\\`, not `X`.
    Transcribed rather than smoothed into a `rstrip`, which would strip both: ADR
    0005 reproduces Fiji's arithmetic, and the doubled case is exactly the one
    `imagej_dir`'s drive-root note is about.

    Both spellings are tested because ij1 tests both: `File.separator` is `\\` on this
    platform, and the extra `endsWith("/")` is what lets a caller pass a forward-slash
    path on Windows — which is what a shell, a `Makefile` or a CI file will hand it.

    **The assignment is unguarded, and #75's ticket had this backwards.** It said the
    flag *"has to be applied before the first ask or the capture wins"*; the capture
    cannot win, because `:304`'s `if (ImageJDir==null)` guards the *capture* and this
    line overwrites whatever is there. What ordering actually buys is that nothing has
    already been **handed** the old answer: `prefs_path`'s middle rung asks
    `imagej_dir`, so `load` run before this would search the wrong directory for
    `IJ_Prefs.txt`, and `menus.setup_plugins_and_macros_paths` run before this would
    hang a `plugins/` tree off the wrong root. Hence the entry point applies it
    immediately after importing this module and before `load` — and the test that pins
    the ordering asserts *that*, through where `IJ_Prefs.txt` is found, rather than
    asserting a guard which does not exist.

    ij1 reaches this from one place: `ImageJ.main`'s `-ijpath` arm
    (`ImageJ.java:741-743`), parsed before the constructor and therefore before
    `Prefs.load`. `-ijpath` also sets `commandLine = true` (`:744`), which only
    affects whether arguments are passed to an already-running instance
    (`:757-758`) — PyFiji has no single-instance socket, so that half is not
    transcribed rather than skipped.
    """
    global _imagej_dir
    if path.endswith(ij.FILE_SEPARATOR) or path.endswith("/"):     # :445
        path = path[:-1]                                           # :446
    _imagej_dir = path                                             # :447


def prefs_path() -> Path | None:
    """`Prefs.getPrefsDir`, `Prefs.java:411-440` — all three rungs, since #46.

    ij1 looks in the current directory, then the ImageJ directory, then
    `~/.imagej`. **The middle rung used to be skipped here**, on the grounds that
    PyFiji had no ImageJ installation directory to look in. It has one now —
    `imagej_dir()` above — so the rung asks that function, and the two notions of
    *where am I installed* cannot drift apart.

    **Deriving it is faithful and inert, and both halves of that matter.** Inside
    this search `getImageJDir()` reaches rung 2 (`Menus` does not exist yet — see
    `imagej_dir` for why), which without `-ijpath` is `user.dir`: the same string
    the first rung already tested. So in ij1 too the middle rung is a re-check of
    the first unless `-ijpath` was passed, and it changes no answer here today. What
    it removes is a *silent* skip — the two notions of the ImageJ directory are now
    one function, so a later ticket that gives PyFiji a real installation directory
    moves both at once.

    `:423`'s `substring(0, length-1)` is transcribed literally — it strips the
    separator `getImageJDir` just appended, and a reader who dropped it would build
    `<dir>\\\\IJ_Prefs.txt`.

    TWO THINGS NOT REPRODUCED, both named rather than skipped:

    * **The memoisation.** ij1 caches the answer in `prefsDir` (`:413`'s
      `if (prefsDir==null)`), so its preferences directory is fixed per session the
      way `imagej_dir`'s is. This recomputes per call. Unobservable today — the one
      caller is `load`, called once — and left alone because caching it would be a
      behaviour change to an existing function that this ticket did not ask for.
      `imagej_dir`'s capture *is* transcribed, because there the divergence was
      reachable.
    * **`loadPreferences`'s second attempt**, which is that method's rather than
      this one's: `:465-474` retries on Windows at `ImageJDir + separator +
      PREFS_NAME` and **deletes the file** if it finds one. That is the middle
      rung's own file, already tested, and ADR 0011 rules out writing to — let
      alone deleting — anything Fiji reads.
    """
    # look in current directory                                    :412-419
    here = Path(os.getcwd()) / PREFS_NAME
    if _path_exists(here):
        return here
    # look in ImageJ directory                                     :420-429
    ij_dir = imagej_dir()[:-1]                                     # :423
    there = Path(ij_dir) / PREFS_NAME
    if _path_exists(there):
        return there
    # use home directory                                           :430-438
    try:
        home_root = Path.home()
    except (RuntimeError, OSError):
        return None
    if ij.IJ.is_mac_osx():                                         # :433-434
        mac_home = home_root / "Library" / "Preferences" / PREFS_NAME
        if _path_exists(mac_home):
            return mac_home
    home = home_root / PREFS_FOLDER_NAME / PREFS_NAME
    return home if _path_exists(home) else None


#: `Prefs.java:436` — what the third rung of `getPrefsDir` appends to `user.home` off a
#: Mac. ij1's macOS arm is `"/Library/Preferences"` (`:433-434`) and this is the `else`.
PREFS_FOLDER_NAME = ".imagej"


def prefs_dir() -> str:
    """`Prefs.getPrefsDir`, `Prefs.java:411-440` — **the directory, which is not what
    `prefs_path` answers**, and the distinction is the whole reason this exists.

    `prefs_path` above walks the same three rungs and returns the *file* — `None` when no
    rung holds one, because its caller is `load` and a loader with no file has nothing to
    do. `getPrefsDir` returns a **directory and never null**: its third rung is an
    unconditional `user.home + File.separator + ".imagej"` with no `exists()` test at all
    (`:430-438`), so ij1 always has a string to hand back even on a machine that has never
    saved a preference.

    `ij.get_directory("preferences")` is the reader (`IJ.java:1888-1889`), and
    `ij._UNBUILT_ARMS` named that gap in exactly these terms until
    [#500](https://github.com/aseeber/PyFiji/issues/500) — *"`prefs.prefs_path` answers a
    narrower question, the path to the file rather than to its directory"*. Two functions
    rather than one, because the two contracts differ at the end as well as in the middle:
    a shared helper would have to invent a rule for the rung where ij1 has a directory and
    no file, and inventing one is how the narrower answer would start being quoted as the
    wider.

    **The two rungs that test for a file are shared with `prefs_path` by expression and
    not by call**, deliberately. ij1 writes them twice inside one method — `:414-419` sets
    both `prefsDir` and `preferencesPath`, `:421-427` likewise — and the duplication is
    four lines. Routing one of these through the other would make a reader comparing this
    file to `Prefs.java` find a structure ij1 does not have.

    **The memoisation is not reproduced**, for the reason `prefs_path` gives: ij1 caches
    in `prefsDir` (`:413`'s `if (prefsDir==null)`) and this recomputes per call. Only a
    `chdir` can make the two differ, which is `imagej_dir`'s declared divergence and not a
    new one.

    `user.home` and `user.dir` come from `system_properties.get_property` rather than from
    `Path.home()` and `os.getcwd()`, which is what `prefs_path` uses. The strings are the
    same on this desktop; what differs is which module owns the ruling. A rung transcribing
    `System.getProperty(...)` should read the table that answers that name, so the day one
    of those divergences moves, the rung moves with it instead of being found later.
    `prefs_path` is left alone — rewriting it over this table would move its answer under
    every test that monkeypatches the working directory, which is a decision about `load`
    and not about this arm.
    """
    from pyfiji.ij1 import system_properties

    # look in current directory                                    :412-419
    cwd = system_properties.get_property("user.dir")               # :414
    if _path_exists(Path(cwd) / PREFS_NAME):                       # :415-416
        return cwd                                                 # :417
    # look in ImageJ directory                                     :420-429
    ij_dir = imagej_dir()[:-1]                                     # :422-423
    if _path_exists(Path(ij_dir) / PREFS_NAME):                    # :424-425
        return ij_dir                                              # :426
    # use home directory                                           :430-438
    home = system_properties.get_property("user.home")             # :432
    if ij.IJ.is_mac_osx():                                         # :433
        return home + "/Library/Preferences"                       # :434
    return home + _path_sep() + PREFS_FOLDER_NAME                  # :436


# ---------------------------------------------------------------------------
# PyFiji's OWN file — [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md)
# ---------------------------------------------------------------------------
# Not a transcription: ij1 has one preferences file and this is a second one, ruled in by
# [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 after ADR 0011 had ruled it out
# on the ground that *"nothing yet needs to persist anything"*. Three rows now do.
#
# The **format** is ij1's — `store_properties` below is `java.util.Properties.store`, so a
# `prefs=` cell is graded on the same key and value lines ij1 would have written — and the
# **location** deliberately is not. `IJ_Prefs.txt` stays read-only and nothing here can
# reach it: `save` refuses a destination named `IJ_Prefs.txt`, which is the one rule of
# ADR 0011 section 1 this file leaves exactly where it was.

#: The directory, under the user's home. Never `.imagej` and never inside a Fiji install —
#: ADR 0022 section 1. A plain name rather than `%APPDATA%`/XDG, because ij1's own third
#: rung is `user.home` + a folder and the point of the ruling is that the two files differ
#: in *owner* and not in shape.
FIJERA_PREFS_FOLDER_NAME = "Fijera"

#: The file. **Not `IJ_Prefs.txt`**, and the reason is `prefs_path`'s first rung: ij1 and
#: this port both look for `IJ_Prefs.txt` in the current directory before anywhere else, so
#: a Fijera launched from its own preferences folder would read its own file as Fiji's. One
#: character of distinctness buys that back, and the format is identical either way.
FIJERA_PREFS_NAME = "Fijera_Prefs.txt"

#: Legacy pre-rename home folder and filename, consulted read-only during one-way
#: migration when `~/Fijera/Fijera_Prefs.txt` does not yet exist (ADR 0022 #684 addendum).
LEGACY_PYFIJI_PREFS_FOLDER_NAME = "PyFiji"
LEGACY_PYFIJI_PREFS_NAME = "PyFiji_Prefs.txt"

#: Backward-compatible aliases pointing to the active Fijera folder and filename.
PYFIJI_PREFS_FOLDER_NAME = FIJERA_PREFS_FOLDER_NAME
PYFIJI_PREFS_NAME = FIJERA_PREFS_NAME

#: Where the suite points the file. **`reset` does not clear it**, which is the whole of its
#: safety: `prefs.reset()` is called from several hundred tests and a reset that restored the
#: real home would silently re-arm the hazard R3 forbids. `tests/conftest.py` sets it once per
#: session and `tests/test_prefs.py` asserts it is in force.
_pyfiji_prefs_dir_override: str | None = None


def set_pyfiji_prefs_dir(path: str | Path | None) -> None:
    """Point PyFiji's own preferences file somewhere else. **Tests only.**

    ADR 0022 section 4: no test may write under the real home directory, so the suite
    redirects this once and `save` has nowhere else to go.
    """
    global _pyfiji_prefs_dir_override
    _pyfiji_prefs_dir_override = None if path is None else str(path)


def pyfiji_prefs_dir() -> str:
    """The directory PyFiji's own preferences file lives in, and never `None`.

    `prefs_dir`'s third rung with PyFiji's folder name in place of `.imagej`, and **only**
    that rung: ij1's first two look for an existing `IJ_Prefs.txt` beside the working
    directory or in the ImageJ directory, which is how a *portable Fiji install* keeps its
    settings with it. PyFiji is not installed anywhere — ADR 0020 — so there is no second
    location for it to be portable to, and a search with one rung is written as one rung.
    """
    from pyfiji.ij1 import system_properties

    if _pyfiji_prefs_dir_override is not None:
        return _pyfiji_prefs_dir_override
    home = system_properties.get_property("user.home")
    return home + _path_sep() + FIJERA_PREFS_FOLDER_NAME


def pyfiji_prefs_path() -> Path:
    """The file itself. Never `None` — `pyfiji_prefs_dir` always answers, as ij1's
    `getPrefsDir` does, and whether it *exists* is `load`'s question rather than this one's."""
    return Path(pyfiji_prefs_dir()) / FIJERA_PREFS_NAME


_file: dict[str, str] = {}
_loaded_path: Path | None = None
_own_loaded_path: Path | None = None
_session: dict[str, Any] = {}
_read: list[str] = []


# ---------------------------------------------------------------------------
# IJ_Props.txt — the OTHER file, and the one the menu tree is made of
# ---------------------------------------------------------------------------
# `Prefs.PROPS_NAME`, `Prefs.java:27`. Two rungs, and ADR 0017 turns on the fact that
# the second one is ij1's own rather than a PyFiji invention: `Prefs.load` looks for a
# loose copy in the ImageJ directory first and falls back to the copy inside the
# artifact it is running from (`:307-315`). PyFiji's wheel plays `ij.jar`'s part.

#: `Prefs.PROPS_NAME`, `Prefs.java:27`.
PROPS_NAME = "IJ_Props.txt"

#: The vendored copy — rung 2, `getResourceAsStream("/IJ_Props.txt")`'s counterpart.
#: **21847 bytes, byte-identical to the entry at the root of `ij-1.54p.jar`**, asserted
#: by digest in `tests/test_menus.py` and kept that way by a `.gitattributes` rule.
#: Beside `dicom_dictionary.txt`, which set the precedent for shipping another
#: project's data table as a file rather than as a Python literal.
VENDORED_PROPS = Path(__file__).resolve().parent / PROPS_NAME

_props: dict[str, str] = {}
_props_loaded = False
_properties_path: Path | None = None
_images_url: str | None = None


def load_props() -> Path | None:
    """`Prefs.load`'s first half, `Prefs.java:306-330` — find and read `IJ_Props.txt`.

        try { // Look for IJ_Props.txt in ImageJ folder
            f = new FileInputStream(ImageJDir+"/"+PROPS_NAME);
            propertiesPath = ImageJDir+"/"+PROPS_NAME;
        } catch (FileNotFoundException e) { f = null; }
        if (f==null)
            f = ij.getClass().getResourceAsStream("/"+PROPS_NAME);
        ...
        props.load(f);
        imagesURL = props.getProperty(IJ.isJava18()?"images.location":"images.location2");

    Returns the path actually read. **The literal `"/"` is ij1's** and not
    `File.separator`, which is why this is not built with `os.path.join`: a Windows
    launch really does open `C:\\Utility\\Fiji.app/IJ_Props.txt`, and Windows accepts it.

    Rung 1 is the install's own file, so `--ijpath` moves it — which is the whole of what
    ADR 0017 means by *"a loose file still wins"*. Rung 2 cannot fail here where ij1's
    can (`:321-322` returns `PROPS_NAME+" not found in ij.jar or in "+ImageJDir`): the
    file is inside the package and a checkout missing it is a broken checkout, so an
    absent `VENDORED_PROPS` raises rather than yielding a one-menu application.

    DECLARED DIVERGENCE, in *when* rather than in what: ij1 calls this inside
    `Prefs.load`, which `ImageJ.java:160` runs before `Menus` (`:162`), so the ordering
    is guaranteed by construction. `load` below calls it at exactly that moment — but
    `props` may also load it lazily on first ask, because PyFiji has `--no-prefs` and a
    test suite, neither of which ij1 has. Same shape as `home_dir`'s capture, and the
    same reason: the alternative is an empty menu bar whenever something forgot to load.
    """
    global _props_loaded, _properties_path, _images_url
    # :308-311. `home_dir()` is `ImageJDir` — no trailing separator, which is why the
    # `"/"` here is ij1's own and not doubled.
    loose = Path(home_dir() + "/" + PROPS_NAME)
    if loose.is_file():
        _properties_path = loose                                   # :310
        source = loose
    else:
        _properties_path = None                                    # :312, f = null
        source = VENDORED_PROPS                                    # :316
    _props.clear()
    _props.update(parse_properties(source.read_text(encoding="latin-1")))   # :324
    _props_loaded = True
    # :329 — the one key in this file that is not a menu row. The ternary is
    # `IJ.isJava18()`, which is `javaVersion >= 8` and so always true; see
    # `get_images_url`, which is where the reasoning lives.
    _images_url = _props.get("images.location")
    return source


def props() -> dict[str, str]:
    """`Prefs.props`' own entries, loading them on first ask.

    The lazy load is `load_props`' declared divergence and this is where it fires. Read
    through a function rather than as a global for the reason `menus.imagej_path` is:
    ij1 reaches this state through `Prefs.getString`, so the read is a call there too.
    """
    if not _props_loaded:
        load_props()
    return _props


def properties_path() -> Path | None:
    """`Prefs.getCustomPropsPath`, `Prefs.java:740-742` — *"the custom properties
    (IJ_Props.txt) file path"*, or `None` when the vendored copy answered.

    The name was `getPropertiesPath` here until #230, which is the field's name with `get`
    in front of it and is a method `Prefs.java` has never had. The range was right the whole
    time, so no span oracle could have seen it.

    `Prefs.propertiesPath` (`:218`) is assigned at exactly one line, `:310`, and only on
    the rung that found a loose file — so `None` is ij1's own `null` and means *this
    launch read the shipped copy*, which is the observable ADR 0017's two rungs have.
    """
    if not _props_loaded:
        load_props()
    return _properties_path


def custom_prefs_path() -> Path | None:
    """`Prefs.getCustomPrefsPath`, `Prefs.java:745-748` — *"the custom preferences
    (IJ_Prefs.txt) file path"*, or `None` when the home-directory rung answered.

    **The sibling of `properties_path` above and the one that is not simply
    `prefs_path()`.** `Prefs.preferencesPath` (`:219`) is assigned at exactly two lines,
    `:418` and `:427`, which are `getPrefsDir`'s **first two** rungs — the current
    directory and the ImageJ directory. The third rung (`:430-438`) sets `prefsDir` and
    leaves `preferencesPath` alone, so a session reading `~/.imagej/IJ_Prefs.txt` has a
    *null* custom path and the Properties window omits the line. That asymmetry is the
    whole content of this accessor: `prefs_path()` answers all three rungs and this one
    answers *"was the file somewhere other than the default place"*, which is what the
    `*Custom preferences*` line at `JavaProperties.java:70-72` is asking.

    Written as the two rungs rather than as `prefs_path()` filtered by location, because
    the filter would have to re-derive the home rung's path to exclude it and would then
    answer wrongly on a machine whose current directory *is* `~/.imagej`.

    The memoisation is not reproduced, for `prefs_path`'s reason exactly: ij1 fills this
    field inside `if (prefsDir==null)`, so it is computed once per session there and per
    call here, and the one difference that could make — a `chdir` between two reads — is
    the `user.dir` divergence `system_properties` already carries.
    [#648](https://github.com/aseeber/PyFiji/issues/648).
    """
    here = Path(os.getcwd()) / PREFS_NAME                          # :414-416
    if _path_exists(here):
        return here                                                # :418
    there = Path(imagej_dir()[:-1]) / PREFS_NAME                   # :422-425
    return there if _path_exists(there) else None                  # :427


def get_string(key: str) -> str | None:
    """`Prefs.getString(String)`, `Prefs.java:763-765` — `props.getProperty(key)`.

    **The chained lookup, and this is the only place it is observable.**
    `props = new Properties(ijPrefs)` (`:208`), so `getProperty` tries `IJ_Props.txt`'s
    own entries and then falls through to the user's `IJ_Prefs.txt`. Overlap between the
    two files on this install is zero keys, measured — so the precedence is unexercised
    and a future `IJ_Props.txt` key would silently win over a user's setting. That is
    ij1's, reproduced.

    Every menu row of the tree comes through here: `addSubMenu` (`Menus.java:475`),
    `addPluginsMenu` (`:568`) and `installPlugins` (`:603`) all call
    `Prefs.getString(key)` and all three read the same two files in the same order.
    """
    p = props()
    if key in p:
        return p[key]
    return _file.get(key)


def load(path: Path | str | None = None, *, strict_gui_scale: bool = True) -> Path | None:
    """Read the preferences files — ij1's first, then PyFiji's own on top of it.

    **Two files now, and PyFiji's wins** ([ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md)
    section 2). `IJ_Prefs.txt` is read exactly as it was, then every key PyFiji's own file
    holds replaces ij1's. The layering is `Prefs.java:207-208`'s chain with the ends swapped
    and it is swapped on purpose: there the *shipped* table wins over the user's, here the
    one the user's own last session wrote wins over the one a Fiji beside us wrote. A key
    PyFiji's file does not hold still comes from `IJ_Prefs.txt`, which is ADR 0011 section
    2's key list untouched.

    The answer is still ij1's path, because that is what `loaded_path` has always meant and
    what every caller reads; `pyfiji_loaded_path` is the other half.

    Call this **first**, from the application entry point, as `ImageJ.java:160`
    does. Raises `PrefsLoadedTooLate` if anything has already read a preference,
    because that value came from a default and will not be revisited.

    `path=None` runs ij1's own search (`prefs_path`); a missing file is not an
    error, and leaves every key on its default exactly as ij1 does
    (`loadPrefs` returns false and nothing complains, `:479-487`).

    `strict_gui_scale` is PyFiji's, not ij1's. ADR 0001 pins `gui.scale` at 1.0
    and every dimension in the UI is derived at that scale, so a file asking for
    another one cannot be honoured *or* ignored quietly.
    """
    global _loaded_path, _own_loaded_path
    # `Prefs.load` reads `IJ_Props.txt` **first** (`:306-330`) and only then calls
    # `loadPreferences()` (`:332`), so the shipped file is in memory before a single
    # preference is. Kept in that order here, unconditionally, because the props file is
    # the application's own data rather than a setting: `--no-prefs` skips the half below
    # and not this one — see `__main__`.
    load_props()
    if _read:
        # dict.fromkeys, not set(): this module defines its own `set`, and
        # calling the builtin here would call `prefs.set` instead.
        raise PrefsLoadedTooLate(
            "prefs.load() after these keys were already served from their "
            f"defaults: {sorted(dict.fromkeys(_read))}. Load the file before importing "
            "anything that reads a preference at import time — ij1's ordering "
            "guarantee is ImageJ.java:160.")
    p = Path(path) if path is not None else prefs_path()
    _file.clear()
    if p is not None:
        _file.update(parse_properties(p.read_text(encoding="latin-1")))
    _loaded_path = p
    # ADR 0022 section 2 & #684 addendum — Fijera's own file, read **after** ij1's so its
    # keys win. If `~/Fijera/Fijera_Prefs.txt` does not yet exist and the test directory
    # redirect is inactive, fall back read-only to legacy `~/PyFiji/PyFiji_Prefs.txt` without
    # modifying or deleting it; the next save writes `~/Fijera/Fijera_Prefs.txt`, after which
    # the legacy file is ignored. A missing file is not an error here for `loadPrefs`' own
    # reason (`Prefs.java:479-487` returns false and nothing complains).
    own = pyfiji_prefs_path()
    candidate: Path | None = None
    if _path_exists(own):
        candidate = own
    elif _pyfiji_prefs_dir_override is None:
        from pyfiji.ij1 import system_properties

        legacy_home = system_properties.get_property("user.home")
        legacy = (
            Path(legacy_home + _path_sep() + LEGACY_PYFIJI_PREFS_FOLDER_NAME)
            / LEGACY_PYFIJI_PREFS_NAME
        )
        if _path_exists(legacy):
            candidate = legacy
    _own_loaded_path = None
    if candidate is not None:
        _file.update(parse_properties(candidate.read_text(encoding="latin-1")))
        _own_loaded_path = candidate
    # The `gui.scale` guard runs whether or not ij1's file was found, because since ADR 0022
    # **either** file can carry the key: the early return that used to sit here was written
    # when `p is None` meant nothing had been read at all. With neither file present `get`
    # serves ADR 0001's own 1.0 and the guard is inert.
    if strict_gui_scale:
        scale = get(GUI_SCALE)
        # The log is empty here by construction — the guard above raised
        # otherwise — so popping and clearing are the same thing. Popping is
        # the narrower of the two, not the load-bearing one.
        _read.pop()
        if scale != 1.0:
            from pyfiji.ij1.shortfall import NotTranscribed
            # Which file, rather than ij1's: with two files layered the key may have come
            # from either, and a message naming the one that does not hold it would send a
            # reader to edit a line that is not there.
            blamed = _own_loaded_path if (
                _own_loaded_path is not None
                and GUI_SCALE.name in parse_properties(
                    _own_loaded_path.read_text(encoding="latin-1"))) else p
            raise NotTranscribed(
                f"{blamed} sets gui.scale={scale}. ADR 0001 pins it at 1.0 and every "
                "size in the UI is derived there, so PyFiji cannot render this "
                "machine's Fiji faithfully. Pass strict_gui_scale=False to "
                "proceed at 1.0 anyway.")
    return p


def loaded_path() -> Path | None:
    """Which **ij1** file `load` read, or `None` if none was found or none was asked for."""
    return _loaded_path


def pyfiji_loaded_path() -> Path | None:
    """Which **PyFiji** file `load` layered on top, or `None` when there was none.

    `None` on every first launch and on every test that has not written one, which is why
    it is a second accessor rather than a flag on `loaded_path`: the two files answer
    different questions and a caller that wanted *"did a previous PyFiji session leave
    anything"* would otherwise have to compare paths."""
    return _own_loaded_path


def file_value(name: str) -> str | None:
    """The raw string the file holds for `name`, or `None`. Dotted keys are stored
    under their leading dot, as `ijPrefs` stores them."""
    return _file.get(name)


def file_keys() -> tuple[str, ...]:
    return tuple(sorted(_file))


def get_control_panel_properties() -> dict[str, str]:
    """`Prefs.getControlPanelProperties`, `Prefs.java:718-720` — `return ijPrefs`.

    **It returns the whole table and not the panel's keys**, which is the only thing about
    this accessor worth saying: its name promises a filter its three callers each apply for
    themselves (`ControlPanel.loadProperties:406-408`, `clearProperties:437-439`, and
    nothing else in `ij/`). So `ij1/control_panel.py` does the `".Control_Panel."` test in
    its own loop, as ij1 does, rather than being handed a subset here.

    A **copy** of `_file`, where ij1 hands back the live `Properties`. The difference is
    reachable in ij1 and never taken: `clearProperties` (`:435-442`) removes keys through
    this reference — the one mutation any caller performs — and
    [ADR 0011](../../../docs/adr/0011-preferences.md) rules it out, so a port that handed
    out the table would be offering a door it has decided nobody may open. The read side is
    unaffected: `Prefs.get(key, null)` is `ijPrefs.getProperty("."+key)` (`:265-271`), which
    is `file_value` here, and both see the same strings.
    """
    return dict(_file)


def get_images_url() -> str:
    """`Prefs.getImagesURL`, `Prefs.java:365-366` — where the sample images live.

    The field it returns is filled by `Prefs.load` and by nothing else on this path:

        imagesURL = props.getProperty(IJ.isJava18()?"images.location":"images.location2");

    which is `:329`, the **last** statement of the `if (ij!=null)` block. So it is a
    read of `props` — `IJ_Props.txt` — and not of the user's `IJ_Prefs.txt`, which is
    why it is not a `Key` in the registry above: there is nothing to persist and no
    default to fall back to.

    **The ternary is transcribed as a comment and not as a branch**, for the reason
    `imagej_dir`'s rungs 3 and 4 are: `IJ.isJava18()` is `javaVersion >= 8`
    (`IJ.java:1210-1212`) and no Fiji runs on less, so `images.location2` is
    unreachable — and `IJ_Props.txt:437-438` gives the two keys the *same value*, so
    the branch is unobservable twice over. Both keys are in the vendored file, so a
    reader can see that for themselves without leaving the repo.

    **This used to read `menus.IJ_PROPS`, a hand-copied Python literal, and the read
    crossed the wrong way** — ij1 keeps `props` on `Prefs` and lets `Menus` read it.
    Since #68 the table is `_props` here, filled by `load_props` from the file, so the
    direction is ij1's and the divergence that docstring declared is gone rather than
    restated. `_images_url` is `Prefs.imagesURL` (`:212`), assigned at `:329` and by
    nothing else on this path, which is why it is a field rather than a lookup.

    `setImagesURL` (`:370-372`) has no counterpart — nothing in ij1 calls it outside
    the applet path (`loadAppletProps`, `:357-358`), which is dead code on a desktop
    install.
    """
    if not _props_loaded:
        load_props()
    return _images_url


def get(key: Key) -> Any:
    """The value in force: a session `set`, else the file, else the default.

    Records the read, so `load` can refuse to arrive afterwards.
    """
    _read.append(key.name)
    if key is SHOW_ALL_SLICE_ONLY:
        return show_all_slice_only
    if key.name in _session:
        return _session[key.name]
    if key.read_from_file:
        raw = _file.get(key.name)
        if raw is not None:
            value = key.parse(raw)
            if value is not None:      # parse_color's "use the default" sentinel
                return value
    return key.default


def set(key: Key, value: Any) -> None:
    """Change a setting for this session, in the **typed** registry.

    This is not `Prefs.set(String,String)` — that is `set_string` below, which is the
    dotted namespace and reaches the table a save copies. A `Key`'s value lives in
    `_session` and is carried to PyFiji's own file only by whichever of
    `savePreferences`' delegates owns it (ADR 0022 section 3), which is why the two
    doors are still two doors after this port gained a file."""
    _session[key.name] = value
    if key is SHOW_ALL_SLICE_ONLY:
        global show_all_slice_only
        show_all_slice_only = bool(value)


def set_string(key: str, text: str | None) -> None:
    """`Prefs.set(String,String)`, `Prefs.java:225-232` — the dotted namespace, and the
    first statement in this port that reaches a file PyFiji writes.

        if (key.indexOf('.')<1)
            throw new IllegalArgumentException("Key must have a prefix");
        if (text==null)
            ijPrefs.remove(KEY_PREFIX+key);
        else
            ijPrefs.put(KEY_PREFIX+key, text);

    **`indexOf('.')<1` and not `<0`**, so a key *beginning* with a dot is rejected too —
    `.foo` has its dot at index 0 and `ijPrefs` would end up holding `..foo`. Reproduced
    as the same test rather than as `"." in key`, which would admit it.

    `None` is Java's `null` and **removes**, which is the arm `Prefs.saveLocation`
    (`:639-642`) and `ImageJ.run:863` reach; `ValueError` is `IllegalArgumentException`,
    PyFiji's standing choice for an argument ij1 refuses (ADR 0018).

    Session-scoped until `save` runs, exactly as ij1 is: `Prefs.set` puts into `ijPrefs`
    and nothing reaches a disk until `savePreferences` copies the table out at quit. What
    changed with [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) is **which** file
    that copy lands in, and `IJ_Prefs.txt` is not it.
    """
    if key.find(".") < 1:                                           # :226-227
        raise ValueError("Key must have a prefix")
    if text is None:                                                # :228
        _file.pop(KEY_PREFIX + key, None)                           # :229
    else:
        _file[KEY_PREFIX + key] = text                              # :231


def save_location(key: str, loc: tuple[int, int] | None) -> None:
    """`Prefs.saveLocation(String,Point)`, `Prefs.java:639-642`.

        if (!doNotSaveWindowLocations)
            set(key, loc!=null?loc.x+","+loc.y:null);

    Two statements and one of them is a preference about preferences:
    `DO_NOT_SAVE_WINDOW_LOCS` is bit 8 of `options2`, and the team's file says
    `prefs.options2=2`, so the bit is clear and this port takes the writing arm on
    ADR 0001's desktop. The `null` arm is `set_string`'s removal arm, reached from
    `ImageJ.java:863` and from a caller whose window has no location to give.

    **This is the first location this port has ever written**, and what made it
    writable is not this function. `Prefs.set(String,String)` has been here since
    [#30](https://github.com/aseeber/PyFiji/issues/30); what was in the way was
    [ADR 0011](../../../docs/adr/0011-preferences.md)'s *"No PyFiji file either"*,
    which [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) superseded under
    [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3. So the six modules
    that each wrote *"`ij1/prefs.py` has no location family"* were describing the
    consequence of a decision rather than a missing transcription, and every one of
    those sentences is corrected by [#657](https://github.com/aseeber/PyFiji/issues/657)
    rather than by a later one.

    The point is a plain `(x, y)` tuple, which is `gui.center`'s choice and its
    reason: `java.awt.Point` carries nothing this needs and PyFiji has no
    equivalent class.
    """
    if not bit(DO_NOT_SAVE_WINDOW_LOCS_BIT):                        # :640
        set_string(key, f"{loc[0]},{loc[1]}" if loc is not None else None)   # :641


def get_location(key: str) -> tuple[int, int] | None:
    """`Prefs.getLocation(String)`, `Prefs.java:647-671` — ij1's own *"Returns null if
    the key is not found or the location is not valid (e.g., offscreen)."*

    Eleven statements, and the half that matters is the validation: a saved point is
    refused unless the screen containing it still has 100 px to its right and 40 px
    below it (`:658`). A user who saved a window on a monitor that is no longer
    plugged in gets the centred window rather than one off the edge of the world, and
    reproducing that is the whole reason this is not two `int(...)` calls.

        Rectangle bounds = GUI.getScreenBounds(p);
        if (bounds!=null && p.x+100<=bounds.x+bounds.width && p.y+40<=bounds.y+bounds.height)

    `gui.get_screen_bounds` is the `Point` overload, built for this caller.

    **`Tools.parseDouble` and not `Integer.parseInt`**, so `1152.0,318.0` is a legal
    stored location and `(int)` truncates it. `Tools.parseDouble` answers **NaN**
    where `prefs.parse_double` (`:245`, `Double.valueOf`) raises, so the `except` here
    is the two `Double.isNaN` tests (`:653`, `:655`) spelled in Python's grammar; a
    stored `"NaN"` parses in both languages and is caught by the explicit test beside
    it. `index==value.length()-1` (`:653`) is the trailing-comma case `"1152,"`, whose
    right-hand half is the empty string.

    **`±Infinity` is the one input where the two languages diverge and the answer does
    not.** Java's `(int)Infinity` saturates to `Integer.MAX_VALUE`, which no screen
    rectangle contains, so `:657`'s lookup answers `null` and `:671` returns `null`;
    Python's `int(inf)` raises instead. Both doors end in `None`, so the non-finite
    test below covers both arms at once rather than reproducing a saturation whose
    only consequence is the return this already makes.

    WHAT IS NOT TRANSCRIBED, AND IT IS THE SAME ABSENCE TWICE
    ========================================================
    `:659-668`, the `locKeys` first-time arm. On the **first** read of a given key in
    a session ij1 asks whether the ImageJ window is on the primary screen while the
    saved point is not, and returns `null` if so — a second, narrower offscreen guard
    for the multi-monitor case. It needs `IJ.getInstance().getLocation()`, the main
    window's own position, and this port has no seam for it: `SAVE_GAPS["ij.x"]` is
    that same absence written from the saving side. Both are
    [#657](https://github.com/aseeber/PyFiji/issues/657)'s declared residue; see
    ADR 0022's #657 addendum for why the geometry keys arrive with their windows.

    The consequence is narrow and is worth stating as a behaviour rather than as a
    gap: a point this port accepts and ij1 would have refused is one on a secondary
    monitor, read back by a session whose main window is on the primary one. It is
    *on a screen* either way — `:658` has already said so — so the divergence is a
    window appearing where the user left it in a case ij1 declines to.
    """
    # `ij1/gui.py` reaches back into this module from two of its own functions, so the
    # import is made at the call the way `gui.show_dialog`'s is and for the same reason.
    from pyfiji.ij1 import gui

    # `:648` is `ijPrefs.getProperty(KEY_PREFIX+key)` — the **table**, not
    # `Prefs.getString(String)` and not `Prefs.get(String,String)`. `get_string` above is
    # the first of those and reads a different pair of files in a different order
    # (`IJ_Props.txt` first, through `props()`), so routing this through it would have made
    # a shipped props key able to decide where a user's window opens.
    value = _file.get(KEY_PREFIX + key)                             # :648
    if value is None:                                               # :649
        return None
    index = value.find(",")                                         # :650
    if index == -1:                                                 # :651
        return None
    try:
        xloc = parse_double(value[:index])                          # :652
    except ValueError:
        return None                                                 # :653, isNaN
    if not math.isfinite(xloc) or index == len(value) - 1:          # :653
        return None
    try:
        yloc = parse_double(value[index + 1:])                      # :654
    except ValueError:
        return None                                                 # :655, isNaN
    if not math.isfinite(yloc):                                     # :655
        return None
    # `new Point((int)xloc, (int)yloc)` (`:656`). Java's `(int)` truncates toward
    # zero where Python's `//` floors, so `int()` and not `math.floor` — a window
    # saved at a negative x on a left-hand monitor is the case they differ in.
    p = (int(xloc), int(yloc))                                      # :656
    bounds = gui.get_screen_bounds(p)                               # :657
    if (bounds is not None                                          # :658
            and p[0] + 100 <= bounds[0] + bounds[2]
            and p[1] + 40 <= bounds[1] + bounds[3]):
        return p                                                    # :669
    return None                                                     # :671


def bit(b: Bit) -> bool:
    """The value in force for one member of `prefs.options`.

    Consults the file **only if ij1 does**. For the eleven bits whose load line
    is commented out or absent, the field holds its declared value however the
    file is set — which is why `Prefs.antialiasedTools` reads `true` on a machine
    whose file has that bit clear.
    """
    if not b.loaded:
        return b.default
    word = OPTIONS2 if b in OPTIONS2_BITS else OPTIONS
    return bool(get(word) & b.mask)


#: `Prefs.disableUndo` (`Prefs.java:100`) — **and it is not a preference at all.**
#:
#: A plain `public static boolean` with no load line, no save line and no bit in either
#: options word, so it never reaches `IJ_Prefs.txt` in either direction and `Key`/`Bit`
#: below would both be the wrong shape for it. The only writer in the whole of ij1 is the
#: macro function `setOption("DisableUndo", state)` (`Functions.java:4731`). ~~which PyFiji
#: has no interpreter to run~~ — **PyFiji has had an interpreter since
#: [#578](https://github.com/aseeber/PyFiji/issues/578)**, and the conclusion is unchanged
#: for a narrower reason: `setOption` is a `PREDEFINED_FUNCTION`, and
#: `functions.Functions.do_function` refuses that whole band by name. So `False` is still
#: what every session ij1 itself starts with and what every session here has, and the
#: thing standing between a macro and this field is one built-in rather than a language.
#:
#: Its one reader is `PlugInFilterRunner:108`, `Prefs.disableUndo || (flags&NO_UNDO)!=0`,
#: where it decides whether a filter's image gets a snapshot for undo. With the left term
#: fixed at `False` the flag decides it alone, which is what makes the reference's
#: `write plain` / `write no undo` pair discriminate: undo slot 1 against 0. A module
#: variable rather than a constant because ij1's is assignable and a test that wants the
#: other arm should be able to say so.
disable_undo: bool = False

#: `Prefs.keepArrowSelections` (`Prefs.java:158`) — `disable_undo`'s shape exactly, one field
#: over, and it earns its own line for the same reason: **a plain `public static boolean`
#: with no load line, no save line and no bit in either options word.** It never reaches
#: `IJ_Prefs.txt` in either direction, so `Key` and `Bit` are both the wrong shape for it.
#:
#: One writer in the whole of ij1 and it is a checkbox: `ArrowToolOptions.java:52`, from
#: *"Keep after adding to overlay"* (`:34`). That row is `Edit ▸ Options ▸ Arrow Tool...`,
#: which PyFiji does not build — so `False`, ij1's own declared value, is what every session
#: here has and what an ij1 session that never opened that dialog has.
#:
#: One reader, and it is the reason this is not simply omitted:
#: `OverlayCommands.java:157`'s four-way `if` deletes the selection after adding it to the
#: overlay, and `roi instanceof Arrow && !Prefs.keepArrowSelections` is one of the four
#: disjuncts. With the field absent, `ij1/overlay_commands.add_selection` would have had to
#: invent a constant at the call site, which is the shape `disable_undo`'s own note refuses.
#: [#288](https://github.com/aseeber/PyFiji/issues/288).
keep_arrow_selections: bool = False

#: `Prefs.verticalProfile` (`Prefs.java:128`) — `disable_undo`'s shape a third time: **a plain
#: `public static boolean` with no load line, no save line and no bit in either options word.**
#: It never reaches `IJ_Prefs.txt` in either direction, so `Key` and `Bit` are both the wrong
#: shape for it, and `False` — ij1's own declared value — is what every session has.
#:
#: Its writers and readers are the pair that makes it worth a name here rather than a literal:
#: `Profiler.doOptions:95` is the only writer a click can reach (`Functions.java:2986` is the
#: macro interpreter putting back what `:2947` saved), and it is read at `Profiler.run:19` and
#: `RoiManager.java:1306` as the left disjunct of `Prefs.verticalProfile||IJ.altKeyDown()`. So
#: it decides whether `Analyze ▸ Plot Profile` averages a rectangle's columns or its rows, from
#: a checkbox two submenus away — the shape `options.py`'s header calls a setting that leaves
#: its own submenu. [#325](https://github.com/aseeber/PyFiji/issues/325).
vertical_profile: bool = False

#: `Prefs.pointAutoMeasure` (`Prefs.java:84`) — `disable_undo`'s shape a fourth time, and the
#: first of the two that arrived for a row that only ever **prints** it.
#:
#: **`AUTO_MEASURE` is bit 9 of `prefs.options` (`Prefs.java:43`) and nothing reads or writes
#: it.** `loadOptions` has no line for this field and `saveOptions` has no term for the bit, so
#: the constant is declared and dead on both sides — which is why this is a module bool and not
#: a `Bit`: a `Bit` would claim a position in a word that never carries it.
#:
#: Its writers in ij1 are `PointToolOptions.java:115` (the *Auto-measure* checkbox) and
#: `PolygonRoi.java:102`, which clears it when a multi-point selection becomes something else;
#: its readers are `ImagePlus.java:2152` and `:2159`, deciding whether a point click measures.
#: PyFiji builds none of the four, so `False` — ij1's own declared value — is what every
#: session here has and what an ij1 session that never opened that dialog has.
#:
#: **It stays in `functions.Functions.SETTINGS_ABSENT` although it is a field here now**, and
#: the reason is sharper than the one that put it there: `saveSettings:2932` reads it and
#: `restoreSettings` has **no** line putting it back (`:2955-2987`), so the pair is asymmetric
#: in ij1 and `_settings_pairs`' `(field, read, write)` shape has nothing to hold. ij1 saves
#: three fields it never restores — this one, `Prefs.requireControlKey` (`:2933`) and
#: `Prefs.useInvertingLut` is restored, so two — and a port that wired a setter here would
#: restore a value ij1 leaves alone. [#648](https://github.com/aseeber/PyFiji/issues/648).
point_auto_measure: bool = False

#: `Prefs.pointAutoNextSlice` (`Prefs.java:86`) — the same shape and the same four ij1 sites one
#: line over, with one difference ij1's own javadoc states: *"(not saved in IJ_Prefs)"*. So
#: there is not even a dead bit constant for this one, and `Functions.saveSettings` does not
#: read it either — it is the only field on `JavaProperties`' fourteen-line `Prefs` block that
#: is purely in-memory in ij1 as well as here.
#: [#648](https://github.com/aseeber/PyFiji/issues/648).
point_auto_next_slice: bool = False

#: `Prefs.autoLivePlots` (`Prefs.java:193`) — the same shape, and the one of the two whose
#: single reader is inside the mechanism itself: `PlotWindow.java:269`,
#: `if (Prefs.autoLivePlots && bgThread==null)`, which starts the background thread that
#: re-plots on every selection change. `Profiler.doOptions:97` is its only writer.
#:
#: **So this field is written by a row PyFiji can reach and read by nothing PyFiji has** — the
#: split `options.py` states as a rule: storing the value ij1 stores is the row's job and
#: having a reader for it is the other row's. [#325](https://github.com/aseeber/PyFiji/issues/325).
auto_live_plots: bool = False

#: `Prefs.showAllSliceOnly` (`Prefs.java:104`, `public static boolean showAllSliceOnly = true;`).
#: `SHOW_ALL_SLICE_ONLY_BIT` below has `loaded=False` because its load line (`:570`) is
#: commented out in ij1, so a session starts at `true` regardless of `IJ_Prefs.txt` and
#: `RoiManager.runCommand("associate", ...)` (`RoiManager.java:2376-2379`) and
#: `OverlayCommands.toRoiManager` (`OverlayCommands.java:381`) update it in memory.
show_all_slice_only: bool = True

#: Typed `Key` for `Prefs.showAllSliceOnly` (`Prefs.java:104`, saved in `saveOptions` at
#: `:612`; load at `:570` is commented out). Kept in sync with `show_all_slice_only` by
#: `get`/`set`/`reset` and excluded from `REGISTRY` because it is not read at startup.
SHOW_ALL_SLICE_ONLY = Key(
    "showAllSliceOnly", True,
    save="Prefs.java:612 saveOptions",
    note="Prefs.java:104 (`public static boolean showAllSliceOnly = true;`). "
         "Load at :570 is commented out; updated in memory via `set(SHOW_ALL_SLICE_ONLY, ...)` "
         "and `prefs.show_all_slice_only`.",
)

#: `Prefs.useNamesAsLabels` (`Prefs.java:146`, `public static boolean useNamesAsLabels;`).
#: Plain `public static boolean` with no load line, no save line and no bit in either options
#: word, written by `RoiManager.runCommand("usenames", ...)` (`RoiManager.java:2384-2391`) and
#: read by `RoiManager.newOverlay` (`RoiManager.java:2781`).
use_names_as_labels: bool = False

#: `Prefs.blackBackground` (`Prefs.java:76`), **read through `bit()` and not as a field**,
#: because it *is* a bit: `loadOptions` sets it from bit 4 at `:560` and `saveOptions`
#: writes it back at `:606`.
#:
#: In ij1's own `defaultOptions` (`:553`), so a fresh install and the team's install both
#: read **true**. That matters more than it looks: a JVM that never calls `Prefs.load` keeps
#: the *declaration*, which is `false`, and `tools/pfr_reference.js` runs in exactly such a
#: JVM — its `-env.tsv` records `false` and its `maxima` group sweeps both values, because
#: the arm decides whether `Process ▸ Find Maxima...`'s output mask comes back with an
#: inverting LUT. Same hazard as `INTEL_BYTE_ORDER` above, one bit over, and the second
#: time it has changed a measured observable rather than a field nobody read.
BLACK_BACKGROUND_BIT = Bit(
    "BLACK_BACKGROUND", 4, "Prefs.blackBackground", loaded=True, default=True,
    note="Prefs.java:560, and in ij1's own defaultOptions at :553 — so the loaded value "
         "and the declared value DISAGREE and the loaded one wins. `MaximumFinder.run` "
         "inverts the output mask's LUT when this is false (`:229-230`), which is the "
         "only place a PyFiji observable turns on it so far.",
)

#: `Prefs.blackBackground`'s in-memory override, and it has **three** writers rather than
#: the checkbox one would expect: `Process ▸ Binary ▸ Options...`, and — the pair #154
#: needed — `Thresholder.convertStack:100` and `:139`, which set it from the dialog's fifth
#: checkbox and put the old value back nine lines later.
#:
#: That bracket is why an override slot exists at all. `bit()` answers the *file*, which is
#: `true` on the team's install, and `Thresholder` runs its whole conversion with the field
#: at whatever the checkbox said — `false` under macro options, because `getNextBoolean`
#: discards a checkbox's default ([#144](https://github.com/aseeber/PyFiji/issues/144)). The
#: reference's LUT digest is the *inverting* ramp precisely because of that, so a reader that
#: went to `bit()` directly would take the other arm of `applyThreshold:246` and produce a
#: grey ramp with nothing to say it had.
#:
#: **So every reader goes through `black_background()`**, `MaximumFinder` included. A second
#: spelling of one field is how the two drift, and here they would drift *inside one click*.
_black_background: bool | None = None


def set_black_background(value: bool) -> None:
    """`Prefs.blackBackground = …`, the assignments at `Thresholder.java:100` and `:139`.

    In memory only, for `set_auto_run_examples`' reason: ij1 would carry it into
    `IJ_Prefs.txt` on quit and PyFiji never writes that file (ADR 0011)."""
    global _black_background
    _black_background = bool(value)


def black_background() -> bool:
    """`Prefs.blackBackground` — the override if something assigned one, else the file.

    Same shape as `auto_run_examples`, and the same reason: `bit()` is a read of
    `IJ_Prefs.txt` and this is a field a command writes.
    """
    if _black_background is not None:
        return _black_background
    return bit(BLACK_BACKGROUND_BIT)


#: `Prefs.padEdges` (`Prefs.java:116`) — **and it is not a preference either, in the same
#: sense `disable_undo` above is not.**
#:
#: A plain `public static boolean` with *no initialiser*, so Java's own `false`; no load
#: line, no save line, no bit in either options word. `grep -rn padEdges` over the whole of
#: 1.54p returns **five** sites and not one of them touches `IJ_Prefs.txt`:
#: `Binary.java:62` reads it as a checkbox default, `Binary.java:97` writes it from that
#: checkbox, `Prefs.java:116` declares it, and `ByteProcessor.java:693` and `:697` are the
#: two arms of `filterEdge`'s three-way branch that read it. So it is one dialog's field,
#: consumed by one method, and it dies with the JVM.
#:
#: **That is the asymmetry `Process ▸ Binary ▸ Options...`'s measured cell records.** Its
#: dialog carries two checkboxes — *Black background*, which is `BLACK_BACKGROUND_BIT`, a
#: loaded bit of `prefs.options`, and *Pad edges when eroding*, which is this. The cell
#: (`docs/wayfinder/command-effects.tsv:296`) moves exactly one key, `.binary.count`, and
#: this is half the reason why: `padEdges` has no name in the file to move.
#:
#: A module-level `bool` and not a `Key` or a `Bit`, which is `disable_undo`'s shape and for
#: the same stated reason — both of those carriers would claim a provenance ij1 does not
#: have. Assignable, because ij1's is, and `reset()` clears it: unlike `disable_undo`, whose
#: only writer is a macro function PyFiji has no interpreter for, this one is written by a
#: **built row**, so one test's `Options...` would otherwise decide the next test's `Erode`
#: at the image border. That is `_black_background`'s argument one field over.
pad_edges: bool = False


#: `Prefs.transparentIndex` (`Prefs.java:214`) — **not a preference either**, in
#: `disable_undo`'s and `pad_edges`' sense, and the first of that family to select an *arm*
#: rather than a value.
#:
#: `static int transparentIndex = -1`, with no `public`, no initialiser line in `loadOptions`
#: and no bit in either options word, exactly like `pad_edges` above. `grep -rn
#: transparentIndex ij/` over 1.54p returns **twenty-two lines in four files**, two of them
#: comments, and not one of them touches `IJ_Prefs.txt`: the declaration and its two
#: accessors (`:708-716`),
#: `Options.java:146-147` writing it from *Edit ▸ Options ▸ Input/Output*'s number field,
#: and then `GifWriter` and `PNG_Writer` reading it. So it is one dialog's field consumed by
#: two writers, and it dies with the JVM.
#:
#: **It selects an arm of `File ▸ Save As ▸ PNG...` that nothing in this port can reach yet**,
#: which is why the accessors land with the writer rather than with a row:
#: `PNG_Writer.java:57` takes `writeImageWithTransparency` whenever this is in `0..255` and
#: the image is 8-bit, and the default sends every click past it. `Edit ▸ Options ▸
#: Input/Output` is `ij.plugin.Options`' `io` argument and is not built, so `-1` is what
#: every row reads and `set_transparent_index` has no caller outside the tests that grade the
#: arm. Said plainly because a getter with one hard-coded answer would have been the easier
#: thing to write and would have been a silence.
#:
#: `GifWriter.java:14` is the sharp difference from `pad_edges`: that class reads this field
#: into a `static` of its own at class-initialisation time, so a `Gif...` in the same JVM
#: answers with whatever the value was when the class first loaded and a later `Options...`
#: does not reach it.
#:
#: **There is a second reader as of [#606](https://github.com/aseeber/PyFiji/issues/606)**,
#: and it declines the `static`: `gif_writer.GifWriter.__init__` reads this *per instance*,
#: with the divergence named at the field rather than implied. ij1's caching is unobservable
#: from any committed cell — nothing in the reference writes this preference and then saves
#: a GIF — and a port that cached it would be *less* observable than ij1 for a test that
#: wanted to drive the transparent arm, which ADR 0018 does not allow when the difference
#: cannot be measured. The sentence above about having no second reader was true for one
#: landing and is the reason this paragraph exists rather than a bump.
_transparent_index: int = -1


def set_transparent_index(index: int) -> None:
    """`Prefs.setTransparentIndex`, `Prefs.java:707-711`.

    Two statements, and the guard is ij1's: `if (index<-1 || index>255) index = -1;` — so an
    out-of-band value **disables transparency** rather than clamping to the nearest legal
    index. 256 and -2 both mean *off*, and the dialog that writes this
    (`Options.java:146-147`) has no validation of its own, so a user typing 300 gets the
    feature turned off and no message.
    """
    global _transparent_index
    if index < -1 or index > 255:                                   # Prefs.java:709
        index = -1
    _transparent_index = int(index)                                 # :710


def get_transparent_index() -> int:
    """`Prefs.getTransparentIndex`, `Prefs.java:713-716` — the field, or `-1` for disabled."""
    return _transparent_index


#: `Prefs.autoRunExamples`'s in-memory override, set by `ImageJ.itemStateChanged`
#: (`ImageJ.java:347`). `None` means *nobody has toggled it*, so `bit()`'s answer stands.
#: A separate slot rather than editing the loaded word, because `options2` is a **read** of
#: the file and this is a *field assignment* — ij1 sets the field and rewrites the word only
#: in `savePreferences`, which PyFiji does not do (ADR 0011).
_auto_run_examples: bool | None = None


def set_auto_run_examples(value: bool) -> None:
    """`Prefs.autoRunExamples = …`, the assignment at `ImageJ.java:347`.

    In memory only. ij1 would carry it into `IJ_Prefs.txt` on quit; PyFiji never writes that
    file, so a toggle survives the launch and not the process — which is the same shape every
    other preference has here."""
    global _auto_run_examples
    _auto_run_examples = value


def auto_run_examples() -> bool:
    """`Prefs.autoRunExamples`, whichever of the two writers spoke last: the load
    (`Prefs.java:592`) or the checkbox (`ImageJ.java:347`)."""
    if _auto_run_examples is not None:
        return _auto_run_examples
    return bit(AUTO_RUN_EXAMPLES_BIT)


def get_threads() -> int:
    """Prefs.getThreads, Prefs.java:690-699 — and the answer is a machine property.

        if (threads==0) {
            threads = getInt(THREADS, 0);
            int processors = Runtime.getRuntime().availableProcessors();
            if (threads<1 || threads>processors)
                threads = processors;
        }
        return threads;

    So a stored 0, a stored 99 on an 8-core box and no stored key at all all give the
    core count, and only a value in `1..processors` survives. The caching into the static
    is ij1's and is why `measuring.md` §3 says an ambient value cannot be read twice in
    one JVM; PyFiji has no such static, because `set` already gives a session override and
    `os.cpu_count()` cannot change under a running process.

    `os.cpu_count()` is `Runtime.availableProcessors()`'s counterpart and `or 1` covers
    its documented `None`, which Java's cannot return.
    """
    import os
    processors = os.cpu_count() or 1
    threads = int(get(THREADS))
    if threads < 1 or threads > processors:
        threads = processors
    return threads


def reset() -> None:
    """Back to defaults with no file — a fresh launch on a machine with no prefs.
    Tests rely on this, and on it clearing the read log so `load` can be called.

    **`_imagej_dir` goes too, and that is what makes "a fresh launch" true rather
    than approximate**: ij1 captures `user.dir` once per JVM (`Prefs.java:304-305`),
    so the only honest way to model a second launch from somewhere else is to clear
    the capture. Without this, a test that changed directory would be modelling a
    thing ij1 cannot do.

    **And `menus`' three paths go with it, as of #75**, for the same reason one step
    on: `imagej_dir`'s rung 1 reads `Menus.ImageJPath`, so a `--ijpath` left behind by
    one test would answer another test's `imagej_dir()` with a directory it never
    asked for. In ij1 those three fields are back at their static default on a fresh
    JVM and `addMenuBar` re-nulls them at `Menus.java:1002` besides, so clearing them
    is what "a fresh launch" already meant — it just had nothing to clear before.
    """
    from pyfiji.ij1 import menus

    _session.clear()
    _file.clear()
    _read.clear()
    global _loaded_path, _imagej_dir, _props_loaded, _properties_path, _images_url
    global _auto_run_examples, _black_background, pad_edges, _transparent_index
    global _own_loaded_path, show_all_slice_only, use_names_as_labels
    _loaded_path = None
    # PyFiji's own file goes with ij1's, for the same reason: "a fresh launch" means
    # neither file has been read. **`_pyfiji_prefs_dir_override` deliberately does not**,
    # and that asymmetry is ADR 0022 section 4 — the override is the suite's guarantee that
    # nothing writes under the real home, and a `reset` that cleared it would hand the next
    # `save` the user's own directory. See `set_pyfiji_prefs_dir`.
    _own_loaded_path = None
    _imagej_dir = None
    # The checkbox's in-memory override, for the same reason as everything else here: a
    # toggle in one test would otherwise decide how `Help ▸ Examples` renders in the next.
    _auto_run_examples = None
    # And `Prefs.blackBackground`'s, which is the one an *unfinished command* can leave
    # behind: `Thresholder.convertStack` restores it at `:139`, and a cancel or a refusal
    # between `:100` and there does not. So this line is not only test hygiene — it is what
    # keeps one row's abandoned bracket out of the next launch's masks.
    _black_background = None
    # `Prefs.padEdges` back to the `false` Java's own static default gives it. No `None`
    # sentinel here, because there is no file behind it to fall through to: this field's
    # declared value *is* its only value on a fresh JVM. See its declaration for the five
    # sites and for why `Process ▸ Binary ▸ Options...` can change it and never save it.
    pad_edges = False
    show_all_slice_only = True
    use_names_as_labels = False
    # `Prefs.transparentIndex` back to its declared `-1`, and here the hygiene is sharper
    # than `pad_edges`': this field selects a whole *arm* of `PNG_Writer.writeImage` rather
    # than a pixel at an edge, so a test that set it and did not clear it would make the next
    # test's `PNG...` write a palette PNG with a `tRNS` chunk in it and nothing in that test
    # would name the cause.
    _transparent_index = -1
    # **`IJ_Props.txt` goes too, and for the same reason the capture does**: which of
    # its two rungs answers depends on `--ijpath`, so a props table left behind by a
    # test that pointed at an install would be the *install's* menu rows in a test that
    # pointed nowhere. Cleared rather than reloaded, so the next ask re-runs the search.
    _props.clear()
    _props_loaded = False
    _properties_path = None
    _images_url = None
    menus.clear_paths()
    # **And the built menu bar, since #68.** A tree is a function of both files and of
    # `--ijpath`, so leaving one behind would let a test that pointed at an install answer
    # `menus.get_commands()` for a test that pointed nowhere. `addMenuBar` re-initialises
    # every one of these fields at `Menus.java:99-107` anyway, so this is that block —
    # what makes it belong in `reset` is that the *next* build has to be able to see a
    # different props file.
    menus.reset_menu_bar()


def read_log() -> tuple[str, ...]:
    """Which keys have been served since the last `reset`. The ordering guard's
    evidence, and what its error message names."""
    return tuple(_read)


# ---------------------------------------------------------------------------
# The write half — `Prefs.savePreferences` into PyFiji's own file (ADR 0022)
# ---------------------------------------------------------------------------
# `java.util.Properties.store` first, because the format is the part of ij1 this port
# reproduces exactly. `parse_properties` above is `Properties.load`; these two are its
# inverse, and the pair is what lets a `prefs=` cell be graded on the same lines ij1
# would have written.


def save_convert(s: str, escape_space: bool) -> str:
    """`java.util.Properties.saveConvert(String,boolean,boolean)`, the OpenJDK 8 private
    helper `store0` calls for every key and every value.

        case ' ': if (escapeSpace || x == 0) write "\\ " else write " "
        case '\\t' -> "\\t"   '\\n' -> "\\n"   '\\r' -> "\\r"   '\\f' -> "\\f"
        case '=' ':' '#' '!'  -> escaped
        case '\\\\'           -> "\\\\\\\\"
        default: < 0x20 or > 0x7e  -> "\\uXXXX"

    `escape_space` is `true` for a key and `false` for a value, which is the asymmetry:
    `a b=c d` round-trips as `a\\ b=c d`, because `Properties.load` ends a key at the first
    unescaped space and ends a value nowhere. The third Java argument,
    `escapeUnicode`, is **always true on this path** — `store(OutputStream,String)` is
    `store0(…, true)` (`Properties.java:826`) — so the file is pure ASCII and the
    `encoding="latin-1"` `parse_properties` reads with can never meet a byte above 0x7e
    that this writer produced.

    `tools/prefs_audit._escape_value` was the only model of this in the tree and its own
    docstring scoped it to *"enough to round-trip through `parse_properties`"*; it now
    calls this, so there is one spelling.
    """
    out = []
    for i, c in enumerate(s):
        if c == " ":
            out.append("\\ " if (escape_space or i == 0) else " ")
        elif c == "\t":
            out.append("\\t")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\f":
            out.append("\\f")
        elif c in "=:#!":
            out.append("\\" + c)
        elif c == "\\":
            out.append("\\\\")
        elif ord(c) < 0x20 or ord(c) > 0x7E:
            out.append(f"\\u{ord(c):04x}")
        else:
            out.append(c)
    return "".join(out)


def store_properties(props: dict[str, str], comments: str, when: str) -> str:
    """`java.util.Properties.store(OutputStream, String)`, `Prefs.savePrefs`'s one
    statement (`Prefs.java:683-688`) seen from the other side.

    Two comment lines then `key=value` per entry, no spaces around the `=`.

    **`when` is an argument where Java calls `new Date()`**, and that is the one
    divergence this function has: `store0` writes `"#" + new Date().toString()` as its
    second line, so ij1's file differs on every save even when nothing in it changed.
    Passing the stamp in makes the bytes a function of the arguments, which is what lets a
    test assert the whole file rather than every line but one. `save` below is the caller
    that supplies the real clock.

    **The key order is sorted, where `Properties` iterates a hash table.** `Properties`
    extends `Hashtable` and `store0` walks `entrySet()`, so ij1's order is the hash order
    of the key strings and nothing in Python reproduces it. It is also unobservable in a
    `prefs=` cell, which is a diff of keys and values — so the choice is between a
    deterministic file and an arbitrary one, and sorted is the one a reviewer can read.
    Declared here rather than left to be inferred: the committed
    `docs/wayfinder/ij-prefs-fixture.txt` *looks* sorted only because
    `tools/prefs_audit.py --fixture` sorts it, and it is not evidence about ij1's order.
    """
    lines = ["#" + comments, "#" + when]
    for key in sorted(props):
        lines.append(save_convert(key, True) + "=" + save_convert(props[key], False))
    return "\n".join(lines) + "\n"


def save_plugin_prefs(props: dict[str, str]) -> None:
    """`Prefs.savePluginPrefs(Properties)`, `Prefs.java:673-681`.

        Enumeration e = ijPrefs.keys();
        while (e.hasMoreElements()) {
            String key = (String) e.nextElement();
            if (key.indexOf(KEY_PREFIX) == 0)
                prefs.put(key, ijPrefs.getProperty(key));
        }

    **The round-trip rule, and it is the statement `Open as Panel` needs.** Every key whose
    stored name begins with a dot is copied back whether or not its plugin is loaded, which
    is how 144 of the team's 196 keys survive a save (ADR 0011). `Control_Panel.@Main` and
    `Control_Panel.Help.Examples` are two of them and nothing else writes either.

    It copies from `_file`, which after `load` is ij1's file with PyFiji's own layered over
    it — so the first quit of a PyFiji launched beside a configured Fiji inherits that
    install's whole dotted namespace. That is `savePluginPrefs` reproduced and not a copy
    of the user's file: ij1 does exactly this to its own on every quit. ADR 0022 section 3
    records what it costs.
    """
    for key, value in _file.items():                                # :675-677
        if key.find(KEY_PREFIX) == 0:                               # :678
            props[key] = value                                      # :679


#: The statements of `Prefs.savePreferences` (`Prefs.java:491-534`) that `save` below does
#: **not** execute, each with the ij1 line and what is in the way. ADR 0022 section 3's rule
#: is that PyFiji writes only keys with a transcribed save site, so this dict is the other
#: half of that sentence: a reader who wants to know why PyFiji's file has no `roicolor` in
#: it reads the entry rather than diffing two files. `tests/test_prefs.py` grades the
#: partition — every key ij1's method writes is either produced by `save` or accounted for
#: here, and nothing is in both.
SAVE_GAPS = {
    "roicolor": "Tools.c2hex(Roi.getColor()) (:499) — ij.util.Tools has no counterpart "
                "in this port, and roi.get_color does",
    "showcolor": "Tools.c2hex(ImageCanvas.getShowAllColor()) (:500) — neither half is "
                 "here: ij1/image_canvas.py has no showAllColor and ij.util.Tools is absent",
    "fcolor": "Tools.c2hex(Toolbar.getForegroundColor()) (:501) — toolbar.get_foreground_color "
              "is built and ij.util.Tools.c2hex is not",
    "bcolor": "Tools.c2hex(Toolbar.getBackgroundColor()) (:502) — toolbar.get_background_color "
              "is built and ij.util.Tools.c2hex is not",
    "prefs.options": "saveOptions(prefs) (:510) — Prefs.java:603-635 packs 31 live static "
                     "fields into one word and this port keeps the word rather than the "
                     "fields: prefs.bit() reads each bit back out of what was loaded, so "
                     "there is nothing here to pack",
    "prefs.options2": "saveOptions(prefs) (:510), the second word, for prefs.options' reason",
    "recent00": "Menus.savePreferences(prefs) (:515)'s second loop (Menus.java:1695-1701), "
                "the File > Open Recent rows, read off openRecentMenu.getItemCount() — "
                "PyFiji builds no Open Recent submenu, so the live menu the loop counts is "
                "not there to count. menus.save_preferences is the transcription and this "
                "is the statement of it that is named rather than built",
    "menu.size": "Menus.savePreferences(prefs) (:515)'s last statement (Menus.java:1702), "
                 "the one undotted key that method writes outside its two loops. The value "
                 "is the static Menus.fontSize, which Menus.setFontSize (:1647) writes and "
                 "AppearanceOptions.java:94 is the only caller of; this port keeps neither "
                 "— menus.menu_font_size reads prefs.MENU_SIZE itself — so a save here "
                 "would echo the key it had just loaded rather than record a session",
    "ij.x": "ij.savePreferences(prefs) (:513-514) — the main window's own location "
            "(ImageJ.java:719-723, IJ_X and IJ_Y off getLocation()). **The reason moved at "
            "#657 and the entry did not**: that ticket built Prefs.saveLocation and "
            "Prefs.getLocation, so what is in the way here is no longer the location family "
            "but the main window's own position, for which ij1/ has no seam — "
            "gui.max_window_bounds and its two siblings answer about screens and none of "
            "them answers where the application put itself. It is the same absence "
            "prefs.get_location declares from the reading side, where :659-668's locKeys arm "
            "needs IJ.getInstance().getLocation() and is the one clause of that method this "
            "port does not make. imagej.save_window_locations is the sibling that answers "
            "titles and writes nothing, and its five windows wait on their own keys under "
            "ADR 0022's #657 addendum",
    "plot.options": "PlotWindow.savePreferences(prefs) (:519) — no counterpart in "
                    "ij1/plot_window.py, which carries the Keys and not the saver",
    "threads": "if (threads>1) prefs.put(THREADS, …) (:507) — `Prefs.threads` is a static "
               "`getThreads` fills lazily and this port deliberately does not keep "
               "(`get_threads`'s own docstring is the ruling), so there is no field to "
               "test: ij1 writes the core count only in a session that asked for it, and "
               "a value computed here would be a machine fact nobody set",
}


def save(path: Path | str | None = None, *, when: str | None = None) -> Path:
    """`Prefs.savePreferences()`, `Prefs.java:491-534` — into **PyFiji's own file**.

    [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) is the ruling and
    [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 is where it was taken. ADR
    0011 section 1 is untouched in the half that matters: `IJ_Prefs.txt` is still never
    written, and the guard below is that sentence as code rather than as a convention.

    ij1's statement order, with each statement either built or named in `SAVE_GAPS`:

        :495      new Properties()                      a fresh dict — see below
        :496-498  dir.image, if non-null                open_dialog.get_default_directory *
        :499-502  the four colours                      SAVE_GAPS — ij.util.Tools.c2hex
        :503      jpeg                                  file_saver.get_jpeg_quality
        :504      fps                                   animator.get_frame_rate
        :505      div-by-zero                           blitter.divide_by_zero
        :506      noise.sd                              filters.get_sd
        :507      threads, if >1                        the module field
        :508-509  the macOS and Linux assignments       unreachable on this desktop
        :510      saveOptions(prefs)                    SAVE_GAPS — the two packed words
        :511      savePluginPrefs(prefs)                save_plugin_prefs above
        :512-514  ij.savePreferences(prefs)             SAVE_GAPS — the window locations
        :515      Menus.savePreferences(prefs)          menus.save_preferences — the
                                                        pluginNN receipts; its other two
                                                        statements are SAVE_GAPS
        :516      ParticleAnalyzer.savePreferences      particle_analyzer.save_preferences
        :517      Analyzer.savePreferences              analyzer.save_preferences
        :518      ImportDialog.savePreferences          import_dialog.save_preferences
        :519      PlotWindow.savePreferences            SAVE_GAPS — no counterpart
        :520      NewImage.savePreferences              new_image.save_preferences
        :521-526  getPrefsDir + mkdir                   pyfiji_prefs_dir, created here
        :527-532  the Edit>Options>Reset delete arm      options.NOT_TRANSCRIBED["reset"]
        :533-534  savePrefs(prefs, path)                store_properties above

    **\\* `:496`'s producer was one statement short and nobody could have seen it from
    here.** `OpenDialog.getDefaultDirectory`'s preference arm (`:236-237`) had been a
    declared shortfall since [#61](https://github.com/aseeber/PyFiji/issues/61) on a reason
    that was false by then — see that function — so `dir.image` would have been dropped
    from every file this method wrote, silently and consistently with ij1's own
    `if (dir!=null)`. A save is the first thing in this port that reads *every* producer at
    once, which is why building it found a gap in one of them; nothing that reads a
    preference one at a time has that view.

    **`new Properties()` at `:495` is the statement that decides what a save loses**, and
    it is reproduced: the dict starts empty, so an undotted key no delegate re-puts is gone
    from the file. ij1's own save is lossy in exactly that way and ADR 0011 measured it;
    PyFiji's is lossier, by the entries in `SAVE_GAPS`, and the layering is what
    makes that affordable — a key PyFiji's file does not hold still comes from
    `IJ_Prefs.txt` on the next `load`.

    **`catch (Throwable)` at `:535-542` is not reproduced.** ij1 swallows a failed save
    into a `TextWindow` and a four-second `IJ.wait`, so a user whose disk is full is told
    once and the quit continues. Here an `OSError` propagates to `imagej.run`'s caller,
    which is ADR 0018's narrowing of a swallowing `catch`: a save that silently did nothing
    is the one outcome this ticket exists to make impossible.
    """
    from pyfiji.ij1 import (
        analyzer,
        animator,
        blitter,
        file_saver,
        filters,
        import_dialog,
        menus,
        new_image,
        open_dialog,
        particle_analyzer,
    )

    props: dict[str, str] = {}                                      # :495
    directory = open_dialog.get_default_directory()                 # :496
    if directory is not None:                                       # :497
        props[DIR_IMAGE.name] = directory                           # :498
    # `:499-502` — the four colours. `SAVE_GAPS`.
    props[JPEG.name] = str(file_saver.get_jpeg_quality())           # :503
    props[FPS.name] = _java_double(animator.frame_rate())           # :504
    props[DIV_BY_ZERO_VALUE.name] = _java_double(blitter.divide_by_zero())   # :505
    props[NOISE_SD.name] = _java_double(filters.get_sd())           # :506
    # `:507` — `if (threads>1)`. `SAVE_GAPS`.
    # `:508-509` — `if (IJ.isMacOSX())` and `if (!IJ.isLinux())`. Two assignments to fields
    # `saveOptions` reads, and `saveOptions` is in `SAVE_GAPS`, so both are inert here.
    # `:510` — `saveOptions(prefs)`. `SAVE_GAPS`.
    save_plugin_prefs(props)                                        # :511
    # `:512-514` — `ij.savePreferences(prefs)`. `SAVE_GAPS`.
    menus.save_preferences(props)                                   # :515
    particle_analyzer.save_preferences(props)                       # :516
    analyzer.save_preferences(props)                                # :517
    import_dialog.save_preferences(props)                           # :518
    # `:519` — `PlotWindow.savePreferences(prefs)`. `SAVE_GAPS`.
    new_image.save_preferences(props)                               # :520
    p = Path(path) if path is not None else pyfiji_prefs_path()     # :521-522
    # **ADR 0011 section 1, as code.** The one file this port may not write, refused at the
    # only statement that could write one. A name test and not a path test on purpose: a
    # path test would pass for an `IJ_Prefs.txt` anywhere but the three rungs, and it is the
    # *file* Fiji reads, wherever a portable install put it.
    if p.name == PREFS_NAME:
        raise ValueError(
            f"{p} is named {PREFS_NAME}, which is the file Fiji reads. ADR 0011 section 1 "
            "keeps it read-only and ADR 0022 did not reopen that: Fijera writes "
            f"{FIJERA_PREFS_NAME} under {FIJERA_PREFS_FOLDER_NAME} and nothing else.")
    p.parent.mkdir(parents=True, exist_ok=True)                     # :523-526
    # `:527-532` — the `resetPreferences` arm, which deletes the file instead of writing
    # it. `Edit > Options > Reset... ` is `options.NOT_TRANSCRIBED["reset"]` and nothing in
    # this port sets the flag, so there is no second arm to branch on.
    if when is None:
        import time
        when = time.asctime()
    p.write_text(store_properties(props, SAVE_COMMENTS, when),      # :533-534
                 encoding="latin-1")
    return p


#: `prefs.store(bos, "ImageJ "+ImageJ.VERSION+" Preferences")`, `Prefs.java:686` — with
#: PyFiji's name in it, because this is PyFiji's file. The shape is ij1's so that a reader
#: comparing the two sees one word differ; `imagej.version()` is the same rename one class
#: over, and the reason is the same (ADR 0022 section 1: the format is ij1's and the owner
#: is not).
SAVE_COMMENTS = "Fijera Preferences"


def _java_double(value: float) -> str:
    """`Double.toString(double)` for the three keys `savePreferences` writes that way.

    Java prints `60.0` where Python's `str` prints `60.0` and `1e28` where Python prints
    `1e+28`; the three values here are a frame rate, a divide-by-zero sentinel and a
    standard deviation, all of them small finite decimals or an infinity. `Infinity` is
    the one that differs — Python's `str(float("inf"))` is `inf` — and it is the
    **default** `div-by-zero` carries, so it is the value a first save writes.
    """
    if value != value:                      # NaN, Double.toString's own spelling
        return "NaN"
    if value == float("inf"):
        return "Infinity"
    if value == float("-inf"):
        return "-Infinity"
    return repr(float(value))


# ---------------------------------------------------------------------------
# Persisted and read: a live load, a live save, and a parser.
# ---------------------------------------------------------------------------

ROICOLOR = Key(
    "roicolor", (255, 255, 0),
    load="Roi.java:71 via Prefs.getColor, Prefs.java:809",
    save="Prefs.java:499",
    timing=CLASS_LOAD,
    parse=parse_color,
    note="Roi.ROIColor is a static initialiser, so ij1 reads the file once at "
         "class load; Roi.java:1302 then picks the field up at draw time, so "
         "Roi.setColor does reach ROIs already made. The team's own file records "
         "the default (roicolor=#FFFF00), measured back as #FFFF00.",
)

GROUP_NAMES = Key(
    ".group.names", None,
    load="Roi.java:81 via Prefs.get(NAMES_KEY, null), Prefs.java:265-270",
    save="Roi.java:1870, Prefs.set(NAMES_KEY, groupNamesString) at "
         "Prefs.java:226-233 — not Prefs.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_string,
    note="The 255 ROI group names, one comma-delimited string — `Roi.groupNamesString`, "
         "read once at class load and written back by `Roi.saveGroupNames`.\n"
         "\n"
         "**The first key in this registry that is both dotted and read.** `Prefs.set` "
         "stores under `KEY_PREFIX + key` (`Prefs.java:41, :232`), so the file's line is "
         "`.group.names` and the name ij1's source spells is `group.names`; the fourteen "
         "read keys before it are all undotted, and the dotted keys before it carry "
         "evidence rather than a parser. `dotted` above is the property that says which "
         "namespace it lives in.\n"
         "\n"
         "**The second key here whose writer is not the quit-time save**, which is why "
         "`save` cites `Roi.java:1870` and not `Prefs.java:5xx`: a group rename reaches "
         "the file the moment `saveGroupNames` runs. `gui.scale` is the other — "
         "`Prefs.setGuiScale` calls `set` at `Prefs.java:730` — so the pair is a "
         "*shape* rather than a one-off, and every other key in the registry is written "
         "by `Prefs.savePreferences` or a delegate it calls at quit. It still "
         "reaches nothing here — `set` is session-scoped by ADR 0011 — and the whole path "
         "is below `Edit ▸ Options ▸ Roi Defaults...`' refusal anyway "
         "([#302](https://github.com/aseeber/PyFiji/issues/302)).\n"
         "\n"
         "Absent from the team's own file (`docs/wayfinder/ij-prefs-fixture.txt` has "
         "`.bioformats.groupFiles` and `.bioformats.ungroupFiles` and no `.group.names`), "
         "so the value in force on this desktop is the `None` ij1's own default gives — "
         "and `Roi.getGroupName` answers `None` for all 255 groups until something names "
         "one.",
)

SHOW_ALL_COLOR = Key(
    "showcolor", (0, 255, 255),
    load="ImageCanvas.java:50 via Prefs.getColor",
    save="Prefs.java:500",
    timing=CLASS_LOAD,
    parse=parse_color,
    note="The ROI Manager's Show All outline colour. Team's file: #00FFFF, the "
         "default. Nothing draws it yet.",
)

FCOLOR = Key(
    "fcolor", (255, 255, 255),
    load="Toolbar.java:102 via Prefs.getColor",
    save="Prefs.java:501",
    timing=CLASS_LOAD,
    parse=parse_color,
    note="The foreground colour the toolbar's dropper icon shows "
         "(ij1/toolbar.py's fg). Team's file: #FFFFFF, the default.",
)

BCOLOR = Key(
    "bcolor", (0, 0, 0),
    load="Toolbar.java:103 via Prefs.getColor",
    save="Prefs.java:502",
    timing=CLASS_LOAD,
    parse=parse_color,
    note="The background colour of the same icon. Team's file: #000000, the "
         "default.",
)

MENU_SIZE = Key(
    "menu.size", 15,
    load="Menus.java:93, default IJ.isWindows()?15:0 at Menus.java:80",
    save="Menus.java:1702",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The menu font size in PIXELS, and the single most fidelity-relevant "
         "key in the file: every menu measurement PyFiji asserts is at 15. The "
         "team's file says 15, which is ij1's own Windows default — measured "
         "back as Menus.getFontSize: 15 — so nothing moves today. A teammate who "
         "changed it moves every drop-down. 0 means 'platform default', which "
         "menus.menu_font_size turns into 13.",
)

GUI_SCALE = Key(
    "gui.scale", 1.0,
    load="Prefs.java:333, inside Prefs.load itself",
    save="Prefs.java:730 via Prefs.set — a DOTTED write of an UNDOTTED key",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="ADR 0001 pins this at 1.0 and PyFiji derives every size there, so "
         "`load` raises NotTranscribed rather than honour another value. Absent "
         "from the team's file; measured back as Prefs.getGuiScale: 1. Note the "
         "asymmetry: it is read undotted at :333 and written by setGuiScale "
         "through Prefs.set (:730), which stores `.gui.scale` — so a scale set "
         "from the GUI lands under a key the loader cannot see.",
)

FPS = Key(
    "fps", 7.0,
    load="Animator.java:12, a static field initialiser",
    save="Prefs.java:504, via Animator.getFrameRate()",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="The animation rate, and **the first behaviour key PyFiji reads** — ADR 0011 "
         "predicted `.zproject.method` would be, since it is milestone 2's dialog "
         "default, but #38 landed before the dialog did. `.zproject.method` arrived in "
         "#39 and is below. The team's file says 60.0 against ij1's 7.0 default: one of "
         "only five behaviour keys their file moves off ij1's, and the only one whose "
         "divergence is a rate rather than a flag or a bitfield — so a PyFiji reading "
         "nothing animates 8.6x slower than their Fiji. Undotted, so "
         "it is one of the keys `Prefs.getDouble` reads straight rather than through "
         "the dotted `ijPrefs` chain. Calibration.fps overrides it per image when "
         "non-zero (Animator.java:100-101) and a fresh import's is 0, so the "
         "preference is what runs. Clamped up to 1.0 if below 0.1 (:102-105).",
)

ZPROJECT_METHOD = Key(
    ".zproject.method", 0.0,
    load="ZProjector.java:27, an instance field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — every dotted key round-trips",
    timing=CALL_SITE,
    parse=parse_double,
    note="Which of `Z Project...`'s six methods the dialog opens on, and **the "
         "first dotted key in this registry** — so it is the first to exercise the "
         "namespace split in this module's docstring: `Prefs.get(key,double)` "
         "(`:276-287`) reads `ijPrefs` under `\".\"+key` and cannot see "
         "`IJ_Props.txt` at all, which is why the name here carries its leading "
         "dot. The team's file says **1**, `Max Intensity`, against ij1's default "
         "of `AVG_METHOD` — so a PyFiji reading nothing would offer Average where "
         "their Fiji offers Max, and it is one of only five behaviour keys their "
         "file moves. A `double` because that is the overload ij1 calls; "
         "`ZProjector` casts to int, so a hand-edited `1.7` selects Max there "
         "too.\n"
         "\n"
         "**And the first key any command writes.** `ZProjector.java:174` calls "
         "`Prefs.set(METHOD_KEY, method)` on *every* run, which is why "
         "`timing=CALL_SITE`: a second projection in one session opens on the "
         "first one's answer. DECLARED DIVERGENCE — `set` below is session-scoped "
         "because ADR 0011 rules out writing the file, so PyFiji never commits a "
         "method over the team's own value where their Fiji does on quit. That is "
         "the safer direction and still a difference. It is what made `halt(0)` "
         "load-bearing rather than hygiene while #35 measured the six methods; "
         "`docs/agents/measuring.md` carries the hazard.",
)

#: `FolderOpener.java:569`'s own second argument, built at import so that the one
#: expression ij1 writes is the one expression this registry holds.
#:
#: **`"stack/"` with a forward slash**, which is ij1's literal and not a separator this
#: module chose: `IJ.getDir("downloads")` has already ended the parent in `File.separator`
#: (`IJ.java:1911`), so the string ij1 builds genuinely mixes the two.
#: `StackWriter.DEFAULT_FOLDER_NAME` is the sibling and it is `"stack2/"`.
IMPORT_SEQUENCE_DEFAULT_DIR = ij.get_directory("downloads") + "stack/"

IMPORT_SEQUENCE_DIR = Key(
    ".import.sequence.dir", IMPORT_SEQUENCE_DEFAULT_DIR,
    load="FolderOpener.java:569, inside showDialog",
    save="FolderOpener.java:162, Prefs.set(DIR_KEY, directory) after a successful open",
    timing=CALL_SITE,
    parse=parse_string,
    note="The folder `File ▸ Import ▸ Image Sequence...` opens on, and **the first "
         "key here whose value is a string** — so it is the first to use the "
         "`Prefs.get(key,String)` overload (`:265-271`), which differs from the "
         "`double` one by not swallowing an unparseable value: there is nothing to "
         "parse, so any bytes in the file are the answer.\n"
         "\n"
         "The team's file says `C:\\...\\` and **that directory no longer exists**, "
         "which is not a defect in the reference — it is what puts `---` in the "
         "measured dialog's Count field. `File.list()` on a missing directory returns "
         "null, `showDialog` falls back to the literal `\"---\"` (`:570-575`), and "
         "`Tools.parseDouble(\"---\")` is NaN so `nFiles` keeps the whole list "
         "(`:618-620`). Three lines apart in ij1 and visible as one string on screen.\n"
         "\n"
         "**The default was `\"\"` and a DECLARED DIVERGENCE until "
         "[#500](https://github.com/aseeber/PyFiji/issues/500), and the divergence is "
         "closed rather than restated.** The note read *\"ij1's default is "
         "`IJ.getDir(\\\"downloads\\\")+\\\"stack/\\\"` ... `IJ.getDir` resolves a "
         "per-user folder and PyFiji has no transcription of it, so a default that "
         "guessed would be a path this repo invented\"*. #500 transcribed the arm, so "
         "the value is no longer a guess — it is `IJ.getDir(\"downloads\")+\"stack/\"`, "
         "the same expression, evaluated at this module's import the way Java evaluates "
         "it at the `Prefs.get` call. A divergence whose stated reason has gone is the "
         "shape `ij.get_directory`'s own rule exists to stop, and this one had been "
         "named in two places (`ij1/ij.py` carried a paragraph saying it *\"stays "
         "declared rather than being closed here\"*) for exactly as long as the arm was "
         "missing.\n"
         "\n"
         "It is still unreachable with the team's file present, so nothing a reference "
         "measured moves; what changes is a dialog field on a machine that has never "
         "run the row.\n"
         "\n"
         "**Written after a successful open, not by the dialog** (`:162`) — unlike "
         "`.zproject.method`, which is written on every run before the work. So the "
         "session-scoped `set` this module provides is a smaller divergence here: "
         "nothing writes it until an import succeeds, and a cancelled import never "
         "had a value to lose.\n"
         "\n"
         "**Written as of #41, and by one door only.** The guard is `arg==null && "
         "!isMacro` (`:161-162`), and both scripted entry points fail it: a path "
         "passed as the argument makes `arg` non-null, and `IJ.run` sets macro "
         "options. So only a real click reaches the write — which is why #41's "
         "reference run read the key at entry and at exit and found it unchanged, "
         "and why that reading is an assertion rather than a precaution.",
)

SAVE_SEQUENCE_DIR = Key(
    ".save.sequence.dir", ij.get_directory("downloads") + "stack2/",
    load="StackWriter.java:189, inside showDialog",
    save="StackWriter.java:209, Prefs.set(DIR_KEY, directory) once the dialog is read",
    timing=CALL_SITE,
    parse=parse_string,
    note="The folder `File ▸ Save As ▸ Image Sequence... ` writes to, and the sibling of "
         "`.import.sequence.dir` one submenu over — **two keys, two folders under one "
         "parent**: the reading row defaults to `stack/` and the writing row to "
         "`stack2/` (`FolderOpener.java:569` against `StackWriter.java:189`).\n"
         "\n"
         "Here since [#500](https://github.com/aseeber/PyFiji/issues/500), which built "
         "the `IJ.getDir(\"downloads\")` arm both defaults are composed from. Before it "
         "`ij1/stack_writer.py` held the key name as a bare module constant with a "
         "comment saying why it was *not* a `Key`: *\"nothing here reads or writes it, "
         "because `:189` cannot be executed, and a declared key with no reader would be "
         "a claim about this port's preference model\"*. Both halves of that reason are "
         "gone — `:189` runs and `:209` writes — so the key is in the registry and the "
         "module constant is not.\n"
         "\n"
         "**The write at `:209` is what the committed cell measures**, and it is the "
         "whole of what that cell holds besides the throw: "
         "`docs/wayfinder/command-effects.tsv:76` records "
         "`prefs=(+.save.sequence.dir=<home>/...)` on both specimens, the `+` meaning "
         "the key was *added*. So the reference ran on a machine where this key did not "
         "exist, took the default, wrote it back, and then failed on the folder it names "
         "— which is why this key's default is the one value in this registry a reference "
         "cell directly witnesses.\n"
         "\n"
         "**Unguarded by `IJ.isMacro()`, unlike `staticFileType` three lines below** "
         "(`:214`). The write happens on a macro run and a click alike, which is the "
         "reason the cell has it at all: every other state `showDialog` moves is behind "
         "that guard and the reference's macro arm skipped it.",
)

AVI_READER_PATH = Key(
    ".avi.reader.path", ij.get_directory("downloads") + "movie.avi",
    load="AVI_Reader.java:513, inside showDialog",
    save="AVI_Reader.java:534, Prefs.set(PATH_KEY, path) once the dialog is read",
    timing=CALL_SITE,
    parse=parse_string,
    note="The **file** `File ▸ Import ▸ AVI...` offers, and the only key in this registry "
         "whose default names a file rather than a folder — `IJ.getDir(\"downloads\")` "
         "plus `movie.avi` (`AVI_Reader.java:513`), where its two `sequence.dir` siblings "
         "append a folder name.\n"
         "\n"
         "Here since [#500](https://github.com/aseeber/PyFiji/issues/500), which built the "
         "arm all three defaults are composed from. Before it `ij1/avi_reader.py` held the "
         "key name as a bare module constant, for the same reason "
         "`stack_writer.DIR_KEY` did: `:513` could not be executed, so nothing read or "
         "wrote it.\n"
         "\n"
         "**Unlike `.save.sequence.dir`, no committed cell witnesses this one.** "
         "`docs/wayfinder/command-effects.tsv:58` records no `prefs=` term at all, because "
         "the measuring machine already *had* `avi.reader.path` and `Prefs.set` wrote back "
         "the value that was there — the row's whole recorded effect is the "
         "`FileNotFoundException` the stored path produced two statements later. So the "
         "default here is transcribed from ij1's source and the *write* is what the cell "
         "is evidence for, which is the inverse of the sibling key one submenu over.",
)

RESULTS_EXTENSION = Key(
    ".options.ext", ".csv",
    load="Prefs.java:722-724, Prefs.defaultResultsExtension — the whole method is the read",
    save="Prefs.java:674-680, savePluginPrefs — every dotted key round-trips",
    timing=CALL_SITE,
    parse=parse_string,
    note="The extension `File ▸ Save As ▸ Results...` offers, and **the only key in this "
         "registry whose ij1 reader is a one-line public method rather than a field "
         "initialiser or a dialog**: `defaultResultsExtension()` is `return "
         "get(\"options.ext\", \".csv\")` and nothing else, so its two call sites read the "
         "file at the moment of the click. `MeasurementsWriter.java:39` is one — the "
         "chooser's third argument — and `Analyzer.java` the other.\n"
         "\n"
         "Here since [#482](https://github.com/aseeber/PyFiji/issues/482), which built "
         "`ij1/save_dialog.py` and so reached the statement that needs it. It sits on the "
         "arm `:38`'s `path.equals(\"\")` guards, which is the arm a **click** takes and a "
         "macro with `path=` does not — so the key is read by the row and not by the "
         "reference cell, and `docs/wayfinder/save-dialog.md` §4 says which of the two the "
         "committed cell graded.\n"
         "\n"
         "`.csv` and not `.txt` is ij1's own default, and it is the one that decides "
         "`ResultsTable.saveAs`'s delimiter (`ResultsTable.java:1346`) — so a hand-edited "
         "`options.ext` moves the *bytes* of the saved table and not only its name.",
)

#: `PlotWindow.PREFS_WIDTH` / `PREFS_HEIGHT`, `PlotWindow.java:27-28` — the plot frame's
#: default size, and the two of `Edit ▸ Options ▸ Plots...`' nine settings that round-trip.
#:
#: Read in `PlotWindow`'s static initialiser (`:108-109`) and written by
#: `PlotWindow.savePreferences` (`:781-782`), so `persisted` is true of both and it is *true*.
#: That is worth saying out loud because it is not true of `PLOT_OPTIONS` below, which
#: `persisted` also calls true — see that key's note for the one place this registry's own
#: property is too coarse. [#325](https://github.com/aseeber/PyFiji/issues/325).
PLOT_WIDTH = Key(
    "pp.width", 600,
    load="PlotWindow.java:108, in the static initialiser",
    save="PlotWindow.java:781, PlotWindow.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`PlotWindow.WIDTH` is 600 (`:24`) and is the default the read passes. **The "
         "static initialiser has a guard PyFiji cannot take**: `:111-113` puts both back to "
         "600x340 when `plotWidth>screen.width && plotHeight>screen.height`, and "
         "`IJ.getScreenSize` is not transcribed — so a file whose pp.width and pp.height "
         "both exceed the monitor is read here where ij1 would discard it. An `&&`, so one "
         "oversized dimension is kept by ij1 too; `ij1/plot_window.py` carries the absence.",
)

PLOT_HEIGHT = Key(
    "pp.height", 340,
    load="PlotWindow.java:109, in the static initialiser",
    save="PlotWindow.java:782, PlotWindow.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`PlotWindow.HEIGHT` is 340 (`:25`). Half of the one guard `PLOT_WIDTH`'s note "
         "names, and the reference's own plot is 696x405 including its margins "
         "(`command-effects.tsv`, `Plot Profile`: `img.w=696; img.h=405`) — so the two keys "
         "are the *frame* and not the window, which is what `Plot.getMinimumSize` at "
         "`Plot.java:518-519` says by adding four margins to them.",
)

PLOT_FONT_SIZE = Key(
    "pp.fontsize", 14,
    load="PlotWindow.java:52, a static field initialiser",
    save="PlotWindow.java:783, via PlotWindow.getDefaultFontSize()",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`FPS`'s shape exactly — a field initialiser rather than a line in the static "
         "block, so it is read whenever the class loads and not in the block's order. "
         "`PlotWindow.FONT_SIZE` is 14 (`:26`). The third and last of the nine settings "
         "`Edit ▸ Options ▸ Plots...` writes that survives a restart.",
)

#: `PlotWindow.OPTIONS`, `PlotWindow.java:66` — six named bits, and **the one written is not
#: the one read.**
#:
#: `SAVE_X_VALUES=1, AUTO_CLOSE=2, LIST_VALUES=4, INTERPOLATE=8, NO_GRID_LINES=16,
#: NO_TICKS=32` (`:67-72`). The static initialiser reads the word once and masks exactly one
#: bit out of it — `autoClose = (options&AUTO_CLOSE)!=0` (`:106-107`) — and
#: `savePreferences` builds a **fresh local** word containing exactly one bit, and it is a
#: different one: `if (!interpolate) options |= INTERPOLATE` (`:784-786`). Nothing else in
#: `PlotWindow.java` reads or writes either the field or the key.
#:
#: So the round trip is empty in both directions. `interpolate` is written and never read
#: back, `autoClose` is read from a bit nothing writes, and the other four bits are named
#: constants no statement mentions again. `AUTO_CLOSE` is 2 while the read's own default is
#: `SAVE_X_VALUES` = 1, so a machine with no prefs file and a machine whose last session
#: unticked *Interpolate* (word = 8) both start with `autoClose` false — the same answer the
#: declaration gives.
#:
#: **`Key.persisted` says true here and means nothing**, which is this registry's own
#: property meeting a key it was not shaped for: `persisted` asks whether the key has a load
#: site and a save site, and this one has both while carrying zero settings across a
#: restart. The property is right about the file and wrong about the settings, and the
#: distinction only exists because the load and the save disagree about *which bits*.
#:
#: A bitfield with bits on one side only is not new here — `Bit.loaded` is that record and
#: `INERT_DIFFERENCES` names four of `prefs.options`'. What is new is that this key has
#: **nothing in the middle**: `prefs.options` also has bits that round-trip, so a setting can
#: survive it. `docs/wayfinder/profiler-rows.md` §4 and
#: [#325](https://github.com/aseeber/PyFiji/issues/325).
#:
#: **Not `Bit`s**, deliberately. `bit()` above picks its word off membership in
#: `OPTIONS_BITS`/`OPTIONS2_BITS`, so a `Bit` for `AUTO_CLOSE` would be masked against
#: `prefs.options` — silently, and against a real bit of it (`INTERPOLATE`, position 1's
#: neighbourhood). These six are `PlotWindow`'s own private constants and they live in
#: `ij1/plot_window.py` where ij1 declares them.
PLOT_OPTIONS = Key(
    "pp.options", 1,
    load="PlotWindow.java:106, in the static initialiser",
    save="PlotWindow.java:786, PlotWindow.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The default the read passes is `SAVE_X_VALUES` (1), not 0 — so an install with "
         "no file reads 1 and masks `AUTO_CLOSE` (2) out of it to false. DECLARED "
         "DIVERGENCE on the write half and it is ADR 0011's: PyFiji never runs "
         "`Prefs.savePreferences`, so the one bit ij1 commits at quit is one PyFiji leaves "
         "alone. That divergence costs nothing measurable here, because the bit ij1 writes "
         "is one ij1 never reads.",
)

#: `Grid.OPTIONS`, `Grid.java:13` — `Analyze ▸ Tools ▸ Grid...`'s type, colour and three
#: flags, packed into one comma-separated string.
#:
#: **Three of the dialog's four settings and not four.** `getSettings` (`Grid.java:261-277`)
#: reads `type`, `color` and a flag field out of this key and takes `areaPerPoint` from
#: `Grid.saveAreaPerPoint`, a `private static double` that starts at `0.0` and never reaches a
#: file — so the one number in the dialog is the one setting that does not survive a JVM, and
#: `showDialog:167`'s `areaPerPoint==0.0` is the test that notices.
#:
#: **The flag field is read by `contains` and written with trailing spaces** (`:271-273`,
#: `:281`), and `"-"` stands in for no flags at all — which is load-bearing rather than
#: cosmetic: `Tools.split` is a `StringTokenizer` and drops empty tokens, so without the dash
#: the string would end in `","`, split to **two** fields, and fail `:265`'s `length>=3` guard.
#: The colour and type of a no-flag session would then be silently dropped.
#:
#: **`CALL_SITE`, and `Prefs.get` is reached once per click** — `getSettings` is called from
#: `showDialog:151` and only when `Macro.getOptions()` is null, so a scripted click reads
#: neither this key nor the static beside it. That is the `.zproject.method` timing and not
#: `.gel.options`' static-initialiser one.
#:
#: DECLARED DIVERGENCE, and it is `GEL_OPTIONS`': `set` below is session-scoped by ADR 0011,
#: so PyFiji never commits this over the team's file where Fiji does on quit.
#:
#: **A click reaches both ends of this key since
#: [#548](https://github.com/aseeber/PyFiji/issues/548)**, which built `ij.gui.ShapeRoi` and
#: made `Analyze > Tools > Grid...` run. This note used to say the row stopped at that class
#: before `saveSettings` could run, and `claim_audit` is what caught the sentence — twice,
#: because the first rewrite quoted the old wording and a quoted claim is still a claim.
#: What now gates the write is ij1's own
#: `!isMacro` (`Grid.java:44-45`, `:150-151`), so a **scripted** click reads neither this key
#: nor the static beside it and a hand-driven one reads and writes both.
#: `tools/grid_survey.py` drives both directly, which is how the key is graded either way.
GRID_OPTIONS = Key(
    ".grid.options", "Lines,Cyan,-",
    load="Grid.java:262, inside getSettings",
    save="Grid.java:284, inside saveSettings",
    timing=CALL_SITE,
    parse=parse_string,
    note="The default `\"Lines,Cyan,-\"` is passed at the read site, so an install with no "
         "file gets a Lines grid in cyan with no flags — which is also what a fresh instance's "
         "own field initialisers say (`Grid.java:29,32-35`), so the two cannot be told apart "
         "by a first click. Measured whole in `docs/wayfinder/grid-reference.tsv`'s "
         "`settings` group, which drives `getSettings` over eight stored strings and "
         "`saveSettings` over four field states.",
)

#: `GelAnalyzer.OPTIONS`, `GelAnalyzer.java:17` — the three `Analyze ▸ Gels` flags packed
#: into one integer, and **the whole of what `Gel Analyzer Options...` leaves behind**.
#:
#: `OD=1, PERCENT=2, OUTLINE=4, INVERT=8` (`:20`), read back at `:31-34` into four booleans.
#: The default is `PERCENT+INVERT` = **10**, so a click that accepts the dialog's own
#: defaults writes 10 — and the reference's cell says **0**
#: (`docs/wayfinder/command-effects.tsv`, row 363: `+.gel.options=0`). That is not a
#: contradiction and it is worth naming here rather than in the module: under macro options
#: `showDialog` disposes without showing and every `getNextBoolean` reads **false**
#: (`generic_dialog.show_dialog`), so `:160-162`'s three `|=` never fire.
#: `docs/wayfinder/the-macro-fork.md` — the measured arm is the one with every box clear,
#: and the *default* arm is the one no cell covers.
#:
#: **A `double` because that is the overload ij1 calls**, cast at the read (`:30`) — the
#: `ZPROJECT_METHOD` shape, and it has the same consequence: a hand-edited `9.7` selects
#: `OD+INVERT` here too.
#:
#: DECLARED DIVERGENCE, and it is `ZPROJECT_METHOD`'s: `set` below is session-scoped by
#: ADR 0011, so PyFiji never commits these three over the team's file where Fiji does on
#: quit. What is *not* shared with `ZPROJECT_METHOD` is the timing — see below.
GEL_OPTIONS = Key(
    ".gel.options", 10.0,
    load="GelAnalyzer.java:30, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — every dotted key round-trips",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="Which of `Gel Analyzer Options...`'s three checkboxes are ticked, packed into "
         "one int. **`CLASS_LOAD` and not `CALL_SITE`, which is the difference from "
         "`.zproject.method` and is observable**: `GelAnalyzer.java:30-36` are *static* "
         "field initialisers, so the file is read once per JVM, while `:165-167` write "
         "the statics on every OK. A second `Gel Analyzer Options...` in one session "
         "therefore opens on the **first one's answer** and never re-reads the file — "
         "the `simple_commands.choice_index` shape at the level of a preference. "
         "`ZProjector` re-reads its key at every call site (`z_projector.py:162`) and "
         "cannot do this.\n"
         "\n"
         "Read by `plotLanes` (`:275`, `:297-303`, the uncalibrated-OD arm) and by "
         "`PlotsCanvas.labelPeaks` (`:593`, percentages against raw areas); neither row "
         "is built, so today the key is written and nothing in PyFiji reads it back "
         "except the dialog that wrote it. Recorded rather than deferred because the "
         "write is the row's entire observable.",
)

#: `GelAnalyzer.VSCALE` / `HSCALE`, `GelAnalyzer.java:18-19`. Both default 1.0 and both are
#: **re-defaulted to 1.0 twice** — once in `showDialog` (`:163-164`) and again at the top of
#: `plotLanes` (`:319-320`) — so a file saying `0.0` cannot make a zero-height plot. The
#: second guard is unreachable from any click that went through the dialog and is
#: transcribed anyway, for `show_directory`'s reason: a port that drops ij1's redundant
#: guard has to be able to say it was redundant.
GEL_VSCALE = Key(
    ".gel.vscale", 1.0,
    load="GelAnalyzer.java:35, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="How tall `Plot Lanes` draws each lane: `plotHeight` is `plotWidth/2`, floored at "
         "250, then multiplied by this (`GelAnalyzer.java:325-328`). The reference wrote "
         "`1.0` on both specimens, which is ij1's own default arriving through the dialog "
         "rather than from the file — the key did not exist in the team's `IJ_Prefs.txt` "
         "before the row ran, which is what the `+` in `+.gel.vscale=1.0` records.",
)

GEL_HSCALE = Key(
    ".gel.hscale", 1.0,
    load="GelAnalyzer.java:36, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="How wide `Plot Lanes` draws, applied *after* the screen clamp "
         "(`GelAnalyzer.java:321-324`), so a factor above 1 can put the plot wider than "
         "the screen the clamp two lines up was protecting. Same `+.gel.hscale=1.0` cell "
         "as its vertical twin and the same reason.",
)

BINARY_COUNT = Key(
    ".binary.count", 1,
    load="Binary.java:23, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and Binary.java:75 writes it the moment "
         "the Binary Options dialog is answered, before the operation is even chosen",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="*Count (1-8)*, the number of background neighbours an erode needs before it "
         "eats the centre pixel — `ByteProcessor.filter`'s `binaryCount` "
         "(`ByteProcessor.java:648`, `:667`). **The only preference the nine "
         "`Process ▸ Binary` rows this class backs touch at all**, and the whole of "
         "`Process ▸ Binary ▸ Options...`'s measured effect: "
         "`docs/wayfinder/command-effects.tsv:296` records "
         "`prefs=(+.binary.count=1)` on both specimens and nothing else. A `+` because "
         "the key was not in the team's `IJ_Prefs.txt` — `grep binary "
         "docs/wayfinder/ij-prefs-fixture.txt` finds nothing — so the 1 in that cell is "
         "ij1's own default written straight back out.\n"
         "\n"
         "**Its neighbour in the same dialog is not a preference and cannot become one.** "
         "`Prefs.padEdges` (`pad_edges` above) is a bare static with no load line and no "
         "save line, so the two checkboxes either side of it in `Binary Options` — "
         "*Black background*, a loaded bit, and *Pad edges when eroding*, nothing — "
         "survive a restart differently. That asymmetry is why the measured cell shows "
         "one key moving and not three.\n"
         "\n"
         "**A `CLASS_LOAD` read, so the file reaches this row only on a fresh JVM**: "
         "`Binary.java:23` is `static int count = (int)Prefs.get(COUNT_KEY, 1)`, an "
         "initialiser on the class and not on the instance, where `RESIZER_ZERO` below "
         "is per click. Editing `IJ_Prefs.txt` between two clicks of `Erode` changes "
         "nothing until ij1 restarts.\n"
         "\n"
         "Out of `REGISTRY` for `ENLARGER_DISTANCE`'s reason: that tuple is the audited "
         "set `tests/test_prefs.py` names key by key, and a dotted per-plugin preference "
         "joins it only when a ticket audits it there.",
)

RESIZER_ZERO = Key(
    ".resizer.zero", False,
    load="CanvasResizer.java:14, an **instance** field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and CanvasResizer.java:49 writes it "
         "the moment the dialog is answered",
    timing=CALL_SITE,
    parse=parse_bool,
    note="Whether `Image ▸ Adjust ▸ Canvas Size...` fills the new border with zero or "
         "with the toolbar's background colour. An instance initialiser like "
         "`ENLARGER_DISTANCE` below, so a fresh `CanvasResizer` per click reads the file "
         "afresh and no JVM restart is needed to change this row's default.\n"
         "\n"
         "**The team's file says `true` and ij1's default is `false`**, which is the one "
         "thing about this key worth measuring: `docs/wayfinder/ij-prefs-fixture.txt:141` "
         "carries `.resizer.zero=true`, so the checkbox at `CanvasResizer.java:40` opens "
         "**ticked** on that desktop while `Prefs.get(\"resizer.zero\", false)`'s own "
         "default is clear. `docs/wayfinder/ij-prefs-audit.md:27` records the pair.\n"
         "\n"
         "**And the reference's cell is the row writing the other arm back.** "
         "`docs/wayfinder/command-effects.tsv:161` records "
         "`prefs=(~.resizer.zero=true>false)` on both specimens: `IJ.run` suppresses the "
         "dialog, `getNextBoolean` under macro options answers *is this label in the "
         "options string* and it is not, and `:49` saves that `false`. So the one "
         "preference this row moves is moved by the instrument and not by a user — "
         "`docs/wayfinder/macro-fork.tsv:161`'s `structural:checkbox@CanvasResizer.run:40` "
         "is the site, verdict `one arm of two`. A `~` and not a `+` because the key was "
         "already in the file.\n"
         "\n"
         "Out of `REGISTRY` for `ENLARGER_DISTANCE`'s reason: that tuple is the audited "
         "set `tests/test_prefs.py` names key by key, and a dotted per-click plugin "
         "preference joins it only when a ticket audits it there.",
)

LABEL_FORMAT = Key(
    ".label.format", 0.0,            # NUMBER, StackLabeler.java:13
    load="StackLabeler.java:14, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and StackLabeler.java:164 writes it from "
         "inside dialogItemChanged",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="Which of `Image ▸ Stacks ▸ Label...`'s six formats the dialog opens on — `0`, "
         "`0000`, `00:00`, `00:00:00`, `Text` or `Label` (`StackLabeler.java:12`).\n"
         "\n"
         "**A `double` key holding an index**, which is why the default here is `0.0` and "
         "`stack_labeler.label_format` casts: `Prefs.get(String,double)` is the accessor "
         "(`Prefs.java:753-760`) and `:14` writes `(int)` round it, so a file holding "
         "`.label.format=2.9` selects `00:00` and not `00:00:00`. The `parse_double` here "
         "is that accessor and the cast lives at the call site, as ij1 has it.\n"
         "\n"
         "**Written from a dialog *listener*, which is rare and is load-bearing for this "
         "row.** `dialogItemChanged:164` is the method's last statement, so under a click "
         "the key is rewritten on every keystroke the dialog receives, and under macro "
         "options `finalizeRecording` calls the listener once and writes it once. It is "
         "also **below** `:158`, the statement `stack_labeler.MENU_GAPS` refuses at — so a "
         "PyFiji click leaves this key exactly where it found it where ij1's moves it, "
         "which is the one difference in `command-effects.tsv:191`'s prefs cell that this "
         "port can state rather than reproduce.\n"
         "\n"
         "`docs/wayfinder/command-effects.tsv:191` is the measurement: 96 keys before the "
         "click and 97 after, the new one `+.label.format=0`, identical on both specimens. "
         "So the team's file carried none before the reference ran and this default is the "
         "value in force on that desktop — and it is also what "
         "`docs/wayfinder/stack-labeler-env.tsv`'s `format.initial` reads under `jjs`, "
         "where `prefs.keysBefore` is 0 and the file is never loaded at all.\n"
         "\n"
         "Out of `REGISTRY` for `ENLARGER_DISTANCE`'s reason: that tuple is the audited set "
         "`tests/test_prefs.py` names key by key, and a dotted per-click plugin preference "
         "joins it only when a ticket audits it there.",
)

ENLARGER_DISTANCE = Key(
    ".enlarger.distance", 15.0,
    load="RoiEnlarger.java:16, an **instance** field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and RoiEnlarger.java:33 writes it early",
    timing=CALL_SITE,
    parse=parse_double,
    note="How far `Edit ▸ Selection ▸ Enlarge...` grows a selection, in pixels. "
         "**The only key in this registry whose load is an instance initialiser rather "
         "than a static one**, and the difference is observable in the opposite direction "
         "to `new.*`'s: a fresh `RoiEnlarger` is constructed per click "
         "(`ij.Executer` → `IJ.runPlugIn`), so an edit to `IJ_Prefs.txt` reaches this row "
         "on the very next click where a `CLASS_LOAD` key needs a JVM restart.\n"
         "\n"
         "It is also written **before the click's own answer is stored**: `run:33-34` "
         "saves `defaultDistance`, which `showDialog:92` has already overwritten with the "
         "dialog's number, and only then does `:39` assign the same value again. Two "
         "writes of one field either side of a `Prefs.set`, which is why the measured cell "
         "records the dialog's 15.0 and not the constructor's.\n"
         "\n"
         "`docs/wayfinder/command-effects.tsv:118` is the measurement: 96 keys before the "
         "click and 98 after, the two new ones `+.enlarger.distance=15.0` and "
         "`+.enlarger.pixels=false`, identical on both specimens. So the team's file "
         "carried neither before the reference ran and this default is the value in force "
         "on that desktop.",
)

ENLARGER_PIXELS = Key(
    ".enlarger.pixels", False,
    load="RoiEnlarger.java:17, an instance field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and RoiEnlarger.java:34 writes it early",
    timing=CALL_SITE,
    parse=parse_bool,
    note="Whether *Enlarge by* is read as pixels or as the calibrated unit. "
         "**Its checkbox exists only on a calibrated image** (`RoiEnlarger.java:72-75` "
         "adds it under `if (scaled)`), so on an uncalibrated one `showDialog:90`'s "
         "`getNextBoolean` never runs and `:93` stores the value the constructor read — "
         "the key round-trips through a dialog that never showed it. That is what the "
         "reference measured: both ADR 0014 specimens are uncalibrated, and the cell's "
         "`+.enlarger.pixels=false` is this default written straight back out.\n"
         "\n"
         "The *other* consumer of the same boolean is `dialogItemChanged:101`, which reads "
         "`cal.scaled() ? gd.getNextBoolean() : true` — **`true`, not this key** — so the "
         "listener and the dialog disagree about an uncalibrated image on purpose: the "
         "listener only needs a unit to convert *with*, and there is none.",
)

AP_OPTIONS = Key(
    "ap.options", 64,               # CLEAR_WORKSHEET, ParticleAnalyzer.java:50
    load="ParticleAnalyzer.java:98, a static field initialiser",
    save="Prefs.java:516, ParticleAnalyzer.savePreferences — ParticleAnalyzer.java:1241",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The nine checkboxes of `Analyze ▸ Analyze Particles...`, packed into one int. "
         "**Not dotted, and that is the whole reason it is reachable at all.** "
         "`Prefs.set(String,…)` refuses a key without a dot and stores under `\".\"+key` "
         "(`Prefs.java:226-233`), while `Prefs.getInt` reads the bare name "
         "(`ParticleAnalyzer.java:98`); this key is round-tripped by neither, but by "
         "`ParticleAnalyzer.savePreferences`' own `prefs.put(OPTIONS, …)` at `:1241`, "
         "called from `Prefs.savePreferences` at `Prefs.java:516`. So it sits in the "
         "file's undotted block beside `measurements` and `fps` rather than in the "
         "`savePluginPrefs` block with `.enlarger.distance` above.\n"
         "\n"
         "**The team's file and ij1's default select different arms**, which is "
         "[#370](https://github.com/aseeber/PyFiji/issues/370)'s finding one menu over and "
         "the only thing about this key a click can see: "
         "`docs/wayfinder/ij-prefs-fixture.txt:151` is `ap.options=264257`, and "
         "264257 = 262144+2048+64+1 = `OVERLAY | ADD_TO_MANAGER | CLEAR_WORKSHEET | "
         "SHOW_RESULTS`, where the field initialiser's default is `CLEAR_WORKSHEET` alone. "
         "Four of the nine boxes open ticked on that desktop and one opens ticked on a "
         "fresh install. `particle_analyzer.checkbox_states` is where the nine are "
         "derived and `tests/test_analyze_rows.py` grades both words.\n"
         "\n"
         "Out of `REGISTRY` for `ENLARGER_DISTANCE`'s reason: that tuple is the audited set "
         "`tests/test_prefs.py` names key by key, and a plugin's own options word joins it "
         "only when a ticket audits it there.",
)

BS_BACKGROUND = Key(
    ".bs.background", True,
    load="RankFilters.java:35 and BackgroundSubtracter.java:50, static field initialisers",
    save="Prefs.java:674-680, savePluginPrefs — every dotted key round-trips",
    timing=CLASS_LOAD,
    parse=parse_bool,
    note="**One key, two classes, and neither of them owns it.** "
         "`BackgroundSubtracter.java:50` reads it into `staticLightBackground` and "
         "`:119` writes it back from the dialog; `RankFilters.java:35` reads the same "
         "name into its own `lightBackground` field and **never writes it** — so "
         "`Process ▸ Filters ▸ Top Hat...` opens with whatever `Subtract Background...` "
         "last agreed to, and cannot change it. Shared by name and by nothing else "
         "([#328](https://github.com/aseeber/PyFiji/issues/328)).\n"
         "\n"
         "It decides nothing for a *click* on either row, which is the part worth "
         "recording: `RankFilters.showDialog:138` offers the checkbox at "
         "`lastLightBackground`, a separate static defaulting to `false` (`:41`), and "
         "`dialogItemChanged:185` overwrites the field from that checkbox before `run` "
         "reads it. So the preference reaches the pixels only through the API door, "
         "`rank(ip, radius, TOP_HAT, ...)`, where the caller passes the boolean itself. "
         "Measured as `true` on a preference-free JVM — the reference's env table records "
         "it as `prefs.bsBackground` for exactly this reason, since a run that had loaded "
         "the team's file would have measured the team's background polarity.",
)

DIV_BY_ZERO_VALUE = Key(
    "div-by-zero", float("inf"),
    load="FloatBlitter.java:14-18, a static initialiser BLOCK",
    save="Prefs.java:505, from FloatBlitter.divideByZeroValue",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="What `Process ▸ Image Calculator...`'s Divide writes where the divisor is "
         "zero, on 32-bit pixels only — and **the first key here that reaches a pixel "
         "value** rather than a size, a colour or a dialog default (#86).  Settable from "
         "`Edit ▸ Options ▸ Misc...`.\n"
         "\n"
         "**The default disables the feature it names.** The static block reads it with "
         "`Float.POSITIVE_INFINITY` as the fallback and `DIVIDE` branches on "
         "`!Float.isInfinite(divideByZeroValue)` (`FloatBlitter.java:51`) — so at the "
         "default the special case is *off* and float division runs IEEE-style, giving "
         "`-Infinity`, `Infinity` and `NaN`, all three measured at `(0,0)`, `(6,0)` and "
         "`(3,0)` of the reference's `a32 / b32` rows. Any *finite* value turns the arm "
         "on. The team's file says `div-by-zero=Infinity`, which is ij1's own default, so "
         "nothing moves on their install — and `docs/wayfinder/image-calculator.md` names "
         "the other arm as the reference's one unmeasured branch.\n"
         "\n"
         "**And one specific stored value is silently rewritten into the sentinel.** "
         "`:16-17` is `if (divideByZeroValue==Float.MAX_VALUE) divideByZeroValue = "
         "Float.POSITIVE_INFINITY`, so a file holding `3.4028235E38` behaves exactly like "
         "one holding `Infinity`. `blitter.divide_by_zero` carries that line, and it is "
         "why the two spellings cannot be told apart from the pixels.\n"
         "\n"
         "Undotted, so `Prefs.getDouble` reads it straight rather than through the dotted "
         "`ijPrefs` chain. `parse_double` is `Tools.parseDouble`, which accepts "
         "`Infinity` and `NaN` — this key is why that acceptance matters rather than "
         "being trivia. And the load site is a `static {}` **block** rather than a field "
         "initialiser, the first of those here: the value is fixed for the life of the "
         "JVM, so a teammate who changes it in `Misc...` does not change a running "
         "session's division.",
)

NOISE_SD = Key(
    "noise.sd", 25.0,
    load="Filters.java:11, a static field initialiser",
    save="Prefs.java:506, from Filters.getSD()",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="The standard deviation `Process ▸ Noise ▸ Add Specified Noise...` opens with, "
         "and **the second key here that reaches a pixel value** after DIV_BY_ZERO_VALUE "
         "([#427](https://github.com/aseeber/PyFiji/issues/427)). Undotted, so "
         "`Prefs.getDouble` reads it straight.\n"
         "\n"
         "**It is not a dialog default, it is a session's memory of the last answer.** "
         "`Filters.java:81` assigns `sd = gd.getNextNumber()` into the same static the "
         "initialiser filled, so typing 7 into the dialog changes what the *next* click "
         "offers — and `Prefs.java:506` writes that static out on exit through "
         "`Filters.getSD()` (`:91-93`), the accessor the class exists to expose. So this "
         "is one of the few settings a user changes without visiting "
         "`Edit ▸ Options` at all.\n"
         "\n"
         "**`Process ▸ Noise ▸ Add Noise` does not read it.** That row is "
         "`ip.noise(25.0)` (`Filters.java:65`), a literal — so the two rows agree only "
         "on a fresh install, and a file holding `noise.sd=40` makes the two neighbouring "
         "menu items do different things with no visible reason. The literal and the "
         "default being the same number is what hides it; `filters-reference.tsv`'s "
         "`sd` group sets the static and drives both rows, which is the only way to tell "
         "them apart.\n"
         "\n"
         "A `CLASS_LOAD` read, like DIV_BY_ZERO_VALUE's — a `private static double` "
         "initialiser rather than a `static {}` block, but fixed for the life of the JVM "
         "just the same until the dialog overwrites it. **Not in `REGISTRY`**, and for the "
         "same reason as that key and `.javac.target`: that tuple is the startup-read set, "
         "and a plugin class's initialiser runs the first time the plugin does.",
)

THREADS = Key(
    "threads", 0,
    load="Prefs.java:691-699, Prefs.getThreads() — lazily, into a static",
    save="Prefs.java:507, and only `if (threads>1)`",
    timing=CALL_SITE,
    parse=parse_int,
    note="How many threads a `PlugInFilter` or a 3D filter splits a stack across, and "
         "**the first key here whose default is not a value but a machine property** "
         "(#88). `getThreads()` reads `getInt(THREADS, 0)` and then\n"
         "`if (threads<1 || threads>processors) threads = processors`, so 0 — the "
         "state of every install that has never opened `Edit ▸ Options ▸ Memory & "
         "Threads...` — means `Runtime.availableProcessors()`, which is **24** on this "
         "desktop and something else on the next one. `get_threads` below is that "
         "function rather than this key's value, and nothing should read the key "
         "directly.\n"
         "\n"
         "Absent from the team's file, and the absence is structural rather than "
         "incidental: `savePreferences` writes it only `if (threads>1)`, and `threads` "
         "stays at its field initialiser 0 until something calls `getThreads()`. So a "
         "Fiji that has never run a threaded filter never writes the key, and a Fiji "
         "that has writes whatever its own core count was.\n"
         "\n"
         "**It reaches no pixel, and that is measured rather than assumed.** "
         "`Filters3D.filter` uses it as the divisor of `dec = ceil(depth/n_cpus)` "
         "(`Filters3D.java:99-102`), so it decides which slices each thread takes — and "
         "`docs/wayfinder/filters3d-reference.tsv`'s `threads` group runs the same "
         "filter at 1, 2, 3, 5, 9 and 24 and gets byte-identical stacks, on three "
         "specimens and three statistics. What it *does* reach is the progress bar: "
         "`filter3D` reports progress only from the chunk starting at 0 and against "
         "that chunk's own end (`StackProcessor.java:289`), so more threads make the "
         "bar finish sooner and stop. `GaussianBlur.java:277` is the other reader; #87 "
         "left it unread because its transcription is single-threaded, and this key is "
         "where that gap closes.",
)

JAVAC_TARGET = Key(
    ".javac.target", 8.0,
    load="Compiler.java:29, a static field initialiser",
    save="Prefs.java:674-680, savePluginPrefs — and Compiler.java:291 writes it inside "
         "validateTarget, which showDialog calls **before** the dialog is shown as well as "
         "after it is answered",
    timing=CLASS_LOAD,
    parse=parse_double,
    note="The `-source`/`-target` level `Edit ▸ Options ▸ Compiler...` offers, and the "
         "whole of that row's measured effect: `docs/wayfinder/command-effects.tsv:130` "
         "records `prefs=(+.javac.target=8)` on both specimens and nothing else, with the "
         "file going 96 keys to 97. A `+` because the key was not in the team's file — "
         "`grep javac docs/wayfinder/ij-prefs-fixture.txt` finds nothing — so the 8 in that "
         "cell is ij1's own default written straight back out, exactly as "
         "`BINARY_COUNT`'s 1 is.\n"
         "\n"
         "**A `CLASS_LOAD` read whose class is loaded by a click**, which is a third timing "
         "this pair of constants cannot express and is worth saying rather than filing under "
         "either. `BINARY_COUNT`'s note says a `CLASS_LOAD` key reaches its row *only on a "
         "fresh JVM*, and that is right about the *second* click; boot comes first and the "
         "first click does not, because `IJ.runPlugIn` loads `ij.plugin.Compiler` when one of its two "
         "rows is first clicked. `ij1/compiler.py`'s `_target` is `None` until something "
         "asks, for that reason and for a harder one: `executer.command_modules` imports "
         "every module of the package at boot to read its row declarations, so a "
         "module-level read here would trip `PrefsLoadedTooLate`.\n"
         "\n"
         "**`parse_double` where `BINARY_COUNT` one screen up says `parse_int`, and the two "
         "keys are the same shape.** Both are `(int)Prefs.get(KEY, <int literal>)` at load "
         "and `Prefs.set(KEY, <int>)` at save, so both are written to the file as `8` and `1` "
         "rather than as `8.0` and `1.0`, and both are read back through "
         "`Prefs.get(String,double)` — `Tools.parseDouble`. `ZPROJECT_METHOD` argued that "
         "case first and this follows it: *a double because that is the overload ij1 calls*. "
         "The disagreement is reachable only from a hand-edited file — `8.9` is 8 here and a "
         "`ValueError` under `parse_int` — and it is named rather than resolved, because "
         "re-deciding `.binary.count` is nine rows away from this one.\n"
         "\n"
         "ADR 0011 keeps `set` session-scoped, so the value in force for the rest of the "
         "session is ij1's and the line ij1 would add to `IJ_Prefs.txt` on quit is the half "
         "PyFiji declines.",
)

# ---------------------------------------------------------------------------
# In the registry for the evidence, not read: no `parse`.
# ---------------------------------------------------------------------------

USE_INVERTING_LUT = Key(
    "prefs.options bit USE_INVERTING_LUT", False,
    load="Prefs.java:567",
    save="Prefs.java:609",
    timing=CLASS_LOAD,
    note="Bit 1<<11, Prefs.java:45 — read through `bit(USE_INVERTING_LUT_BIT)` "
         "rather than as a key, since it has no name of its own in the file. "
         "Changes exported pixels: after a 16->8-bit conversion "
         "ImageConverter.java:51-54 inverts both the LUT and the data. Clear in "
         "the team's value and measured back as Prefs.useInvertingLut: false. "
         "The only persisted preference known to reach milestone 1's pixels.",
)

DO_SCALING = Key(
    "scale.conversions", True,
    note="Load commented out at ImageConverter.java:14; line 15 hard-codes true. "
         "Never PERSISTED, which this note used to spell as never written -- and "
         "#189 measured the difference. Options.java:186 assigns the static every "
         "time Edit > Options > Conversions is accepted, so the value is "
         "session-scoped rather than fixed, and a sweep that drives that row "
         "leaves it changed for every row after: the effect reference's `8-bit` "
         "cell is the measured consequence (tools/static_writers.py). Reading "
         "`scale.conversions` out of IJ_Prefs.txt would still reproduce a "
         "preference ij1 does not have, which is why the key is absent from the "
         "team's file. Measured back as ImageConverter.getDoScaling: true.",
)

CALIBRATE_CONVERSIONS = Key(
    "prefs.options2 bit CALIBRATE_CONVERSIONS", False,
    note="Both ends commented out — load Prefs.java:600, save Prefs.java:633 — "
         "while the bit constant (Prefs.java:62) and the public field "
         "(Prefs.java:197) survive. useInvertingLut sits beside it and persists "
         "normally, so 'options here don't persist' is not available as a "
         "shortcut: it is these two specifically.",
)

WEIGHTED_COLOR = Key(
    "prefs.options bit WEIGHTED", False,
    load="Prefs.java:562",
    save="Prefs.java:607",
    timing=CLASS_LOAD,
    note="Bit 1<<8, Prefs.java:44 — and **the only one of the four settings "
         "`Edit ▸ Options ▸ Conversions...` writes that persists at all**, which is "
         "why it is here as a loaded key while DO_SCALING and "
         "CALIBRATE_CONVERSIONS carry a `load` of None.\n"
         "\n"
         "**The field is a shadow and the weights are the value.** `Prefs.java:562-564` "
         "reads the bit and then calls `ColorProcessor.setWeightingFactors(0.299, 0.587, "
         "0.114)` if it is set; `Options.java:188` writes the bit and `:192-195` sets the "
         "same three factors, or restores thirds. Nothing reads `Prefs.weightedColor` to "
         "decide an arithmetic — `ColorProcessor`'s statics are what every RGB conversion "
         "reads — so the bit is a persisted *record* of a state held elsewhere. Its two "
         "other readers agree: `JavaProperties.java:103` prints it, and "
         "`Functions.java:2961-2963` **recomputes** it from the live factors after a macro "
         "has changed them rather than trusting it.\n"
         "\n"
         "That is why `color_processor.weighting_factors()` is the store and this is not "
         "a second one — the split DO_SCALING's note argues against. The team's file has "
         "the bit clear.",
)

FULL_RANGE_16BIT_INVERSIONS = Key(
    "prefs.fullRange16bitInversions", False,
    note="Declared at Prefs.java:195 and **never loaded and never saved** — no bit "
         "constant, no key, and nothing commented out either. That is "
         "OPEN_GRAYSCALE_JPEGS_AS_RGB's shape and not CALIBRATE_CONVERSIONS's, and the "
         "difference is the whole reason both notes spell it out: a commented-out pair "
         "is a preference somebody switched off, and no pair at all is a field that was "
         "never one. Grepped: six appearances in 1.54p — the declaration, two writers "
         "(`Options.java:189`'s *Full range 16-bit inversions* checkbox and "
         "`Functions.java:4792`'s `setOption` macro function), one reader, and the "
         "checkbox's own default at `Options.java:181` plus the comment above the "
         "reader.\n"
         "\n"
         "**The one reader is `ShortProcessor.java:583`, inside `invert()`**: with the "
         "field set a 16-bit inversion is taken about the full 0..65535, and clear it is "
         "taken about the image's own range. So this setting reaches pixels — and since "
         "[#427](https://github.com/aseeber/PyFiji/issues/427) it reaches PyFiji's too. "
         "`short_processor.invert` is that method and `Edit ▸ Invert` is the row; "
         "`image_processor.invert` is where this key is read, beside "
         "`DEFAULT_16BIT_RANGE`, which is the other half of the `if` arm's `range`. Both "
         "arms are measured — `filters-reference.tsv`'s `invert16` group drives the same "
         "specimens with the field set and clear, which is the only way to see the "
         "branch at all.\n"
         "\n"
         "Until that ticket the key existed so that "
         "`Edit ▸ Options ▸ Conversions...` wrote what ij1 writes and the arithmetic it "
         "selects was refused **by name** at the site that would read it, in "
         "`options.NOT_TRANSCRIBED['full']`. That entry is gone; `options.py`'s docstring "
         "records the retirement, because a named shortfall being retired is the evidence "
         "that naming it was worth doing.\n"
         "\n"
         "So a fresh Fiji cannot have this true — like OPEN_GRAYSCALE_JPEGS_AS_RGB, "
         "`False` here is a property of the application rather than a reading of one "
         "JVM, and the only ways to see the other branch are the dialog and a macro.",
)

AUTO_CONTRAST = Key(
    "prefs.autocontrast", False,
    note="Declared at Prefs.java:154 and never loaded or saved at all — no bit "
         "constant, no key, nothing commented out either. Read and written by "
         "Edit > Options > Appearance (AppearanceOptions.java:36,120) and "
         "settable from macros (Functions.java:4767), so four corroborating "
         "traces and no persistence. When true, every slice change of a "
         "single-channel non-RGB stack runs stretchHistogram(ip, 0.35) "
         "(ImagePlus.java:2012), which moves the display range and therefore "
         "the pixels a conversion would export.",
)

OPEN_GRAYSCALE_JPEGS_AS_RGB = Key(
    "prefs.openGrayscaleJpegsAsRGB", False,
    note="Declared at Prefs.java:199 and **never loaded and never saved** — no bit "
         "constant, no key, and nothing commented out either, which is what "
         "separates it from CALIBRATE_CONVERSIONS. Grepped: the field has exactly "
         "three appearances in 1.54p — the declaration, its one reader "
         "(Opener.java:788) and one writer, Functions.java:4794's `setOption` "
         "macro function. So `false` is not a measurement of one JVM but a "
         "property of the application: a fresh Fiji cannot have it true, and the "
         "only way to see the other branch is a macro. When true, three "
         "File > Open Samples rows stay 24-bit — Dot Blot, TEM Filter and "
         "Centipede Drawing (45KB) — so the default is load-bearing for their "
         "recorded img.bd and img.px.",
)

DEFAULT_16BIT_RANGE = Key(
    "16-bit range", 0,
    note="ImagePlus.default16bitDisplayRange (ImagePlus.java:98), reachable only "
         "through setDefault16bitRange (:3193). Edit > Options > Appearance's "
         "'16-bit range:' choice routes through ContrastAdjuster.set16bitRange "
         "(:1005-1013), which touches no Prefs at all. Legal values are 0, 8, "
         "10, 12, 14, 15, 16; anything else falls back to 0. Non-zero opens "
         "every 16-bit image at 0..2**n-1 instead of autoscaled "
         "(ImagePlus.java:3160-3161), so it changes what a conversion exports.",
)

DIR_IMAGE = Key(
    "dir.image", "",
    load="Prefs.java:455, inside getDefaultDirectory",
    save="Prefs.java:496-498, from OpenDialog.getDefaultDirectory()",
    timing=CALL_SITE,
    parse=parse_string,
    note="The folder `File ▸ Open...` opens on. Read only through "
         "`OpenDialog.getDefaultDirectory`'s second arm (`OpenDialog.java:236-237` -> "
         "`Prefs.getDefaultDirectory` -> here), and written by `savePreferences` from "
         "whatever that getter last returned — so the dialog's own "
         "`setDefaultDirectory` (`:54`) is what decides the next launch's value.\n"
         "\n"
         "**Read here and never written**, which is ADR 0011's rule and matters more "
         "for this key than for any other in the registry: it is the one key the *user* "
         "moves simply by opening a file, so a PyFiji that wrote it would rewrite a "
         "teammate's committed line on any run that happened to open something. The "
         "session-scoped `set` this module provides is the whole divergence, and it is "
         "invisible in practice because ij1 only persists it inside "
         "`savePreferences()`, which PyFiji does not call and which every measuring "
         "script deliberately bypasses through `halt(0)`.\n"
         "\n"
         "Its value is one teammate's absolute path, so it is **not** in "
         "`docs/wayfinder/ij-prefs-fixture.txt` as itself: the fixture carries "
         "`C\\:\\\\fixture\\\\dir\\\\` in its place. #61's measurement records the "
         "real one only as a shape — `set:len=26,sep=true` — for the same reason.",
)

# ---------------------------------------------------------------------------
# `File ▸ New ▸ Image...`'s five, added by [#93](https://github.com/aseeber/PyFiji/issues/93).
# They are the first keys in this registry that are read by a **static field initialiser** and
# written by a class of its own rather than by `saveOptions`/`savePluginPrefs`, and they are
# also the first group where every member is `persisted` — a whole dialog's state round-tripping
# with both ends live.
#
# **All five read at class-load and the file cannot be re-read**, which is the property that
# makes them different in use from `.zproject.method` next door: `NewImage`'s statics are
# `private static int staticWidth = Prefs.getInt(WIDTH, 512)` (`NewImage.java:26-30`), so the
# value in force is whatever the file said when the class was first touched, and a later write
# to the file changes nothing until the JVM restarts. `timing=CLASS_LOAD` is that fact.
#
# **And one of them can stop the row from opening at all.** `showDialog`'s clamp
# (`:405-406`) is `if (staticFillWith<OLD_FILL_WHITE||staticFillWith>FILL_NOISE) staticFillWith
# = FILL_WHITE` — and `FILL_WHITE` is **4**, while the `Fill with:` choice list has four
# entries. So an out-of-range `new.fill` is clamped to an index that throws
# `ArrayIndexOutOfBoundsException` at `:410`, and the static is left at 4 so every later open
# throws too. Measured, in `docs/wayfinder/new-image-dialog.tsv`'s `fillclamp` group, at
# -1, 4, 5 and 9. A guard that turns a bad preference into a guaranteed exception.
# ---------------------------------------------------------------------------

NEW_TYPE = Key(
    "new.type", 0,
    load="NewImage.java:29, a static field initialiser",
    save="Prefs.java:520, via NewImage.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="Which of `8-bit`, `16-bit`, `32-bit`, `RGB` the dialog opens on, as an index "
         "into `NewImage.TYPES`. Default `GRAY8`, and the team's file does not carry the "
         "key, so their Fiji opens on 8-bit.\n"
         "\n"
         "**Its clamp is harmless where `new.fill`'s is not** (`:403-404`): an out-of-range "
         "value becomes `GRAY8`, which is 0 and a legal index. The two clamps are three "
         "lines apart and only one of them is safe — which is why both are measured rather "
         "than one being taken as evidence about the other.",
)

NEW_FILL = Key(
    "new.fill", 1,
    load="NewImage.java:30, a static field initialiser",
    save="Prefs.java:520, via NewImage.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="Which of `White`, `Black`, `Ramp`, `Noise` the dialog opens on, as the raw "
         "**choice index** — 0..3 — and not as one of `NewImage`'s `FILL_*` constants. The "
         "default is `FILL_BLACK`, which is **1**, and that is the one value where the two "
         "vocabularies coincide: index 1 and `FILL_BLACK` are both 1, so the default reads "
         "correctly under either reading and every other value does not.\n"
         "\n"
         "`openImage` passes the index as the whole options word (`:451`), and `getFill`'s "
         "`OLD_FILL_WHITE` alias at zero is what makes index 0 mean white — see "
         "`new_image.get_fill`.\n"
         "\n"
         "**Out of range, this key throws rather than defaulting.** See the block comment "
         "above: the clamp targets `FILL_WHITE`, which is 4, and the choice list has four "
         "entries. `docs/wayfinder/new-image-dialog.tsv` has the four rows.",
)

NEW_WIDTH = Key(
    "new.width", 512,
    load="NewImage.java:26, a static field initialiser",
    save="Prefs.java:520, via NewImage.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The `Width:` field's initial value. Not clamped at load — `showDialog` clamps "
         "only after the user has answered (`:432-434`), and it **errors** rather than "
         "coercing: a width below 1 gives *Width and height must be >0* and returns false, "
         "so the row does nothing. So a hand-edited `new.width=0` opens a dialog offering 0 "
         "and refuses whatever the user does not change.",
)

NEW_HEIGHT = Key(
    "new.height", 512,
    load="NewImage.java:27, a static field initialiser",
    save="Prefs.java:520, via NewImage.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The `Height:` field's initial value, and `new.width`'s twin in every respect — "
         "including sharing the one error message, which names both and says which neither.",
)

NEW_SLICES = Key(
    "new.slices", 1,
    load="NewImage.java:28, a static field initialiser",
    save="Prefs.java:520, via NewImage.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The `Slices:` field's initial value. **Clamped up rather than refused** "
         "(`:431`): `if (gslices<1) gslices = 1`, so 0 and -5 both become one plane where a "
         "width of 0 is an error. Two fields of one dialog, two answers to the same kind of "
         "bad input — measured in `docs/wayfinder/new-image-dialog.tsv`'s `clamp` group.",
)

#: `ij.io.ImportDialog`'s seven, `ImportDialog.java:32-37` and `:59` — `File ▸ Import ▸
#: Raw...`'s whole dialog, one key per field. Built by
#: [#510](https://github.com/aseeber/PyFiji/issues/510), which is the ticket that made the
#: row run; `tools/prefs_audit.py:60-66` has pinned all seven against `ImportDialog`'s own
#: line numbers since #30, so these are the *reading* side of a claim the audit already made.
#:
#: **Not in `REGISTRY`**, for `JPEG_QUALITY`'s reason: that tuple is the keys ij1 reads at
#: **startup**, and `ij.io.ImportDialog` is loaded the first time something imports a raw
#: file. `Raw.run` is the only door on this install.

RAW_TYPE = Key(
    "raw.type", 0,
    load="ImportDialog.java:32, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="An **index into `ImportDialog.types`** (`:54-56`), not a type code — so its "
         "meaning depends on a fourteen-element list whose order is the `Choice`'s. "
         "`showDialog` clamps it at `:81-82` (`if (choiceSelection>=types.length) "
         "choiceSelection = 0`), which is one-sided: a hand-edited `raw.type=-1` is **not** "
         "clamped and indexes from the end of the array in Java as it would in Python, "
         "where ij1 throws `ArrayIndexOutOfBoundsException` and PyFiji would silently "
         "choose `1-bit Bitmap`. `import_dialog.show_dialog` reproduces the clamp and "
         "`raw.TYPES` is the list.",
)

RAW_WIDTH = Key(
    "raw.width", 512,
    load="ImportDialog.java:33, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The `Width:` field's initial value — and **overwritten before the dialog is "
         "built under a macro** (`:75-80`), which `new.width` has no equivalent of: "
         "`if (Macro.getOptions()!=null) width = height = 512`. So a scripted `Raw...` "
         "ignores the file entirely and `docs/wayfinder/command-effects.tsv:49`'s 512x512 "
         "is that line and not this key.",
)

RAW_HEIGHT = Key(
    "raw.height", 512,
    load="ImportDialog.java:34, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`raw.width`'s twin, including the macro overwrite.",
)

RAW_OFFSET = Key(
    "raw.offset", 0,
    load="ImportDialog.java:35, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="Bytes to the first image. **Held as a `long` and saved as an `int`**: the field "
         "is `static long` (`:35`) and `savePreferences` writes `sOffset>2147483647?0:"
         "(int)sOffset` (`:296`), so an offset past 2 GB survives the session and resets "
         "to 0 on the next launch. The value below `file_opener.TRUSTED_OFFSET` is also "
         "what makes `validateFileInfo` skip the file-length test, which is why the "
         "measured cell can read a 224-byte file as a 512x512 plane.",
)

RAW_N = Key(
    "raw.n", 1,
    load="ImportDialog.java:36, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`Number of images:`, and the one field that changes which `FileOpener` method "
         "runs: above 1 the open goes to `openStack` (`FileOpener.java:72-73`) and "
         "`validateFileInfo` stops dividing the expected size by four (`:560`).",
)

RAW_GAP = Key(
    "raw.gap", 0,
    load="ImportDialog.java:37, a static field initialiser",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="Bytes between images, read only by the stack loop — `skip = fi.getGap()` after "
         "the first slice (`FileOpener.java:269`). Saved with `raw.offset`'s 2 GB clamp "
         "(`:298`), and `getFileInfo` writes it into **both** `gapBetweenImages` and "
         "`longGap` (`:252-253`) where the offset goes into one or the other.",
)

RAW_OPTIONS = Key(
    "raw.options", 0,
    load="ImportDialog.java:59, inside a static initialiser block",
    save="Prefs.java:521, via ImportDialog.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="A packed word holding two of the dialog's four checkboxes — `WHITE_IS_ZERO` (1) "
         "and `INTEL_BYTE_ORDER` (2) (`:27-29`, `:58-62`). **`OPEN_ALL` (4) is declared "
         "and never stored**: `savePreferences` builds the word from the first two alone "
         "(`:299-304`), so `Open all files in folder` resets every launch where the other "
         "two persist. Not a `prefs.Bit` — those model the two global `prefs.options` "
         "words, whose members each carry their own `loaded` flag; this is an ordinary "
         "integer key one class reads.",
)

HYPERSTACK_NEW = Key(
    ".hyperstack.new", "8-bit Color 400 300 3 4 5 1",
    load="HyperStackMaker.java:19, inside run — every dispatch, not a field initialiser",
    save="HyperStackMaker.java:50, Prefs.set(\"hyperstack.new\", defaults2) after a "
         "click-driven run",
    timing=CALL_SITE,
    parse=parse_string,
    note="A whole dialog in one string — `New Hyperstack...`'s type, display mode, width, "
         "height, channels, slices, frames and `Label images`, split on whitespace by "
         "`Tools.split` and parsed field by field (`HyperStackMaker.java:22-33`). **The "
         "only key here whose value is a widget layout rather than a value**, which is why "
         "a short string is the one thing that discards the whole of it (`:23-24`) and a "
         "malformed one degrades field by field through six `Tools.parseDouble` "
         "defaults.\n"
         "\n"
         "Dotted, and by `Prefs.set`'s own rule rather than by ij1's spelling: the key is "
         "written `\"hyperstack.new\"` at both call sites and `KEY_PREFIX` puts it in "
         "`ijPrefs` under `.hyperstack.new` (`Prefs.java:226-233`, `:265-271`). So it is "
         "invisible to `getInt`/`getColor` and to `IJ_Props.txt`, like "
         "`.zproject.method`.\n"
         "\n"
         "**The default is `HyperStackMaker.defaults` (`:10`) and is spelled in both "
         "places**, because ij1 passes the class's own field as `get`'s second argument "
         "and this registry serves the default itself. "
         "`tests/test_hyper_stack_maker.py` asserts the two spellings agree, so the "
         "duplication cannot drift.\n"
         "\n"
         "The team's file does not carry it (`docs/wayfinder/prefs-reference.txt`), so "
         "their Fiji opens this dialog on the shipped string — 400x300, 3/4/5, and "
         "`Label images` **ticked**, which is the arm "
         "`docs/wayfinder/command-effects.tsv:5` does not record. DECLARED DIVERGENCE, "
         "shared with `.zproject.method`: `set` below is session-scoped because ADR 0011 "
         "rules out writing the file, so PyFiji never commits a remembered hyperstack over "
         "the team's own value where their Fiji does on quit.",
)

MEASUREMENTS = Key(
    "measurements", 19,
    load="Analyzer.java:39, a static field initialiser",
    save="Analyzer.java:987, via Prefs.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`Analyzer.systemMeasurements`, the twenty-four-bit word every measuring "
         "command in ij1 reads — which numbers `Analyze ▸ Measure` takes, "
         "whether they are limited to the threshold, whether the row carries a label, "
         "and whether the selection is added to the overlay. It sits three lines above "
         "`PRECISION` in the same class and had no entry here until "
         "[#327](https://github.com/aseeber/PyFiji/issues/327), which is the shape "
         "this registry exists to prevent: a key PyFiji cites is a key PyFiji records, "
         "and one of a pair of adjacent initialisers is easy to miss precisely because "
         "the other is present.\n"
         "\n"
         "**The default is neither a round number nor `ALL_STATS`**: it is "
         "`AREA+MEAN+MIN_MAX` = 19 (`Analyzer.java:39`), three bits of twenty-four, "
         "and it is what decides that a fresh install measures into the columns "
         "`Area`, `Mean`, `Min` and `Max` — four headings from three bits, because "
         "`MIN_MAX` is one bit and two columns. The team`s file is silent on this key, "
         "so the default is the whole story for them, and it is the word "
         "`docs/wayfinder/command-effects.tsv` recorded `Measure` writing.\n"
         "\n"
         "`Analyze ▸ Set Measurements...` is the writer (`Analyzer.java:203-215`); "
         "PyFiji refuses that row on one absent widget, so the file`s value stands for "
         "a whole session unless something calls `analyzer.set_measurements`.",
)

PRECISION = Key(
    "precision", 3,
    load="Analyzer.java:42, a static field initialiser",
    save="Analyzer.java:989, via Prefs.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`Analyzer.precision`, and this key is that initialiser`s **input**: "
         "`ij1/analyzer.py` reads it once at import and holds the field, which is what "
         "`Analyzer.setPrecision` moves and `Analyzer.getPrecision` hands back. This "
         "note read *PyFiji has no Analyzer, so this key IS that initialiser* until "
         "[#327](https://github.com/aseeber/PyFiji/issues/327). Its one reader here is "
         "`ResultsTable.init` "
         "(`ResultsTable.java:88-94`), which raises a new table's precision to it *only "
         "if it is higher* than the table's own 3, so a file saying 1 leaves a new table "
         "at 3 and a file saying 5 moves it. That decides how many decimals every "
         "fractional cell of a saved CSV carries. The team's file says 3, ij1's default, "
         "which is why `docs/wayfinder/smfret-reference/hel1_spotf_spots.csv` is at three "
         "places — and why `tools/results_table_reference.js` sets the precision "
         "explicitly on every table rather than inheriting it.\n"
         "\n"
         "`Analyze ▸ Set Measurements...` is the writer (`Analyzer.java:230-236`), "
         "and `:1003-1008` is the clamp behind it — which clamps at both ends where "
         "`ResultsTable.setPrecision` one call away clamps only above. PyFiji refuses "
         "that row on one absent widget, so the file's value stands for a whole "
         "session unless something calls `analyzer.set_precision`.",
)

MATH_MACRO = Key(
    ".math.macro", "v=v+50*sin(d/10)",
    load="ImageMath.java:27, a static field initialiser",
    save="ImageMath.java:257, Prefs.set(MACRO_KEY, macro) — not Prefs.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_string,
    note="`Process ▸ Math ▸ Macro...`'s expression, and **the one preference in this "
         "registry a menu row writes on every successful click**. `ImageMath.MACRO_KEY` "
         "is the four characters `math.macro`; the leading dot is `Prefs.get`'s and "
         "`Prefs.set`'s own `if (key.indexOf('.')!=0) key = \".\"+key` (`Prefs.java:239`, "
         "`:265`), so the name on disk and in `command-effects.tsv:315`'s "
         "`prefs=(+.math.macro=v=v+50*sin(d/10))` carries it. `GROUP_NAMES` is the other "
         "key spelled with the dot and for the same reason.\n"
         "\n"
         "**Not in `REGISTRY`**, which is `JPEG`'s reason: that tuple is the *startup*-read "
         "set and `ij.plugin.filter.ImageMath` is loaded the first time somebody opens the "
         "`Process ▸ Math` submenu. `image_math.default_macro()` defers the read for the "
         "same reason `file_saver.get_jpeg_quality` does — and here the deferral is also "
         "#89's hazard, because merely resolving the class in a reference run would have "
         "touched `ijPrefs` before the run recorded it.\n"
         "\n"
         "The default is a **literal in ij1's source** and the measured one: "
         "`tools/image_math_reference.js` recorded 0 preference keys before and after, so "
         "`defaultMacro` came back as `Prefs.get`'s fallback rather than as a file value.",
)

JPEG = Key(
    "jpeg", 85,
    load="FileSaver.java:24, a static initialiser block",
    save="Prefs.java:503, via Prefs.savePreferences",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="`FileSaver.jpegQuality`, and the load site is a **block** rather than a field "
         "initialiser — `static {setJpegQuality(ij.Prefs.getInt(ij.Prefs.JPEG, "
         "DEFAULT_JPEG_QUALITY));}` — so the value passes through the clamp at "
         "`FileSaver.java:827-832` on the way in and a file saying `jpeg=150` yields 100. "
         "`Prefs.getInt` is `Integer.decode`, so `jpeg=085` would be **69**; see "
         "`parse_int`, whose docstring uses this very key for the octal case.\n"
         "\n"
         "**Two readers, and only one of them saves a pixel.** `FileSaver.saveAsJpeg(path)` "
         "(`:388-392`) passes it to `JpegWriter.save`, which PyFiji does not build; "
         "`FileSaver.saveAsJpeg()` (`:375-382`) spends it on the *dialog's title* — "
         "`\"JPEG (\"+getJpegQuality()+\")\"` — which is the argument `getPath` hands "
         "`ij.io.SaveDialog`. So on the arm `File ▸ Save As ▸ Jpeg...` actually "
         "takes, this preference decides what a chooser is called and nothing else, and it "
         "is the only one of the eleven `Writer` rows whose dialog argument is not a "
         "literal ([#449](https://github.com/aseeber/PyFiji/issues/449)).\n"
         "\n"
         "The team's file says 85, ij1's own default — `docs/wayfinder/ij-prefs-audit.md` "
         "line 200 — so the title reads `Save as JPEG (85)` there, and a JVM that never "
         "read the file gets the same number by a different route. Measured both ways: "
         "`docs/wayfinder/writer-env.tsv`'s `jpeg.quality` is the bare-JVM reading and it "
         "is 85 with `prefs.keysAfterJpegq` at 0.\n"
         "\n"
         "**Not in `REGISTRY`**, which is `NOISE_SD`'s reason exactly: that tuple is the "
         "**startup**-read set, and `ij.io.FileSaver` is loaded the first time something "
         "saves. Nothing on ij1's launch path touches it — `Writer.run`, `IJ.saveAs` and "
         "smFRETanalyzer's twelve call sites are what do — so this key is read on a click "
         "and not at launch, and `file_saver.get_jpeg_quality` defers the read for the "
         "same reason rather than filling a module-level slot at import.",
)

REGISTRY: tuple[Key, ...] = (
    ROICOLOR, GROUP_NAMES, SHOW_ALL_COLOR, FCOLOR, BCOLOR, MENU_SIZE, GUI_SCALE,
    USE_INVERTING_LUT,
    DO_SCALING, CALIBRATE_CONVERSIONS, WEIGHTED_COLOR,
    FULL_RANGE_16BIT_INVERSIONS, AUTO_CONTRAST,
    OPEN_GRAYSCALE_JPEGS_AS_RGB, DEFAULT_16BIT_RANGE, DIR_IMAGE,
    NEW_TYPE, NEW_FILL, NEW_WIDTH, NEW_HEIGHT, NEW_SLICES,
    MEASUREMENTS, PRECISION,
)

# ---------------------------------------------------------------------------
# The two bitfields. Only the members PyFiji cites are listed — the point of the
# table is `loaded`, not completeness, and `docs/wayfinder/ij-prefs-audit.md`
# carries all 46 bits with the same flag.
# ---------------------------------------------------------------------------

#: Prefs.loadOptions:552-553, with IJ.isMacOSX() false on the target platform:
#: ANTIALIASING + AVOID_RESLICE_INTERPOLATION + ANTIALIASED_TOOLS +
#: MULTI_POINT_MODE + RUN_SOCKET_LISTENER + BLACK_BACKGROUND.
OPTIONS_DEFAULT = (1 << 1) | (1 << 29) | (1 << 12) | (1 << 23) | (1 << 22) | (1 << 4)

#: Prefs.loadOptions:584 — USE_FILE_CHOOSER, again on the non-Mac branch.
OPTIONS2_DEFAULT = 1 << 1

OPTIONS = Key(
    "prefs.options", OPTIONS_DEFAULT,
    load="Prefs.java:554 loadOptions",
    save="Prefs.java:620 saveOptions",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The packed word itself. Read as a key so `bit` can mask it; never "
         "interpreted bit by bit without consulting `loaded`.",
)

OPTIONS2 = Key(
    "prefs.options2", OPTIONS2_DEFAULT,
    load="Prefs.java:585 loadOptions",
    save="Prefs.java:634 saveOptions",
    timing=CLASS_LOAD,
    parse=parse_int,
    note="The team's value is 2, which is ij1's own default. Every live bit in "
         "it is at default.",
)

MULTI_POINT_MODE_BIT = Bit(
    "MULTI_POINT_MODE", 23, "Prefs.multiPointMode", loaded=True, default=False,
    note="Prefs.java:575. In ij1's own defaultOptions, so multi-point is what a "
         "fresh ij1 shows and what the team sees; ij1/toolbar.py draws that icon "
         "and used to draw the single-point one, which was a bug against both.",
)

AVOID_RESLICE_INTERPOLATION_BIT = Bit(
    "AVOID_RESLICE_INTERPOLATION", 29, "Prefs.avoidResliceInterpolation",
    loaded=True, default=False,
    note="Prefs.java:581. **In ij1's own defaultOptions (Prefs.java:552), so the "
         "shipped answer is true**, and docs/wayfinder/prefs-reference.txt:16 "
         "measures the team's as true too.\n"
         "\n"
         "**No Edit > Options dialog owns it.** Grepping the pinned tree for the "
         "field finds exactly two sites outside `Prefs` itself, and both are "
         "`ij.plugin.Slicer`: `:29` reads it into the `nointerpolate` field "
         "initialiser and `:328` writes it back from the dialog's own *Avoid "
         "interpolation* checkbox, under `!macroRunning`. So this bit's whole user "
         "interface is one row's dialog -- the only entry in this table of which that "
         "is true -- and `ij1/slicer.py` is its one reader here.\n"
         "\n"
         "**Its declared default and its shipped default disagree in the direction "
         "that decides a jjs oracle**, which `INTEL_BYTE_ORDER` has from the other "
         "side. `Prefs.java:142` is a bare `public static boolean` -- Java's false -- "
         "and `loadOptions` is the only writer, so a JVM that never loaded a prefs "
         "file answers **false** where this table answers the shipped true. "
         "`tools/slicer_reference.js` plants the static per case rather than reading "
         "it, and the divergence reaches no measured cell for a third reason: "
         "`Slicer.showDialog:278` forces `nointerpolate = false` whenever "
         "`Macro.getOptions()` is non-null, so every macro-driven click overwrites "
         "the field initialiser before it is read. It decides a *human* click, which "
         "is the one this port must still get right.",
)

KEEP_UNDO_BUFFERS_BIT = Bit(
    "KEEP_UNDO_BUFFERS", 30, "Prefs.keepUndoBuffers", loaded=True, default=False,
    note="Prefs.java:582. Clear in the team's value, measured back as false, so "
         "their Fiji does trimProcessor() the outgoing image on a window switch "
         "(WindowManager.java:43). See ij1/window_manager.py and ADR 0010.",
)

USE_INVERTING_LUT_BIT = Bit(
    "USE_INVERTING_LUT", 11, "Prefs.useInvertingLut", loaded=True, default=False,
    note="Prefs.java:567. See the USE_INVERTING_LUT key for what it changes.",
)

INTEL_BYTE_ORDER_BIT = Bit(
    "INTEL_BYTE_ORDER", 13, "Prefs.intelByteOrder", loaded=True, default=False,
    note="Prefs.java:568, `Edit ▸ Options ▸ Input/Output...`'s *\"Save TIFF and raw in "
         "Intel byte order\"* checkbox (`Options.java:125`, `:158`). **The first "
         "preference here that decides the BYTES OF A FILE PyFiji writes** — "
         "`TiffEncoder`'s `littleEndian` field is initialised from it per instance "
         "(`TiffEncoder.java:27`) and picks `II` or `MM` plus the order of every 16-bit "
         "and 32-bit sample; `ImageWriter` reads `fi.intelByteOrder` for the same. Only "
         "`div-by-zero` (#86) reaches pixel data at all, and that one changes a value "
         "where this one changes the layout of every value.\n"
         "\n"
         "**Its declared default and its loaded default disagree, and the loaded one "
         "wins** — the second bit here of which that is true, after "
         "`AUTO_RUN_EXAMPLES`, and the first where the difference is observable in a "
         "file. `Prefs.java:94` is `public static boolean intelByteOrder = true;` and "
         "`loadOptions` overwrites it from bit 13, which is **not** in ij1's own "
         "`defaultOptions` (`:552-553`) and is **clear** in the team's word. So a "
         "running Fiji — theirs or a fresh one — writes **big-endian** TIFFs, and the "
         "little-endian arm needs the checkbox ticked. `default=False` here is the "
         "loaded value for that reason.\n"
         "\n"
         "**And the declaration is reachable, which is what makes this a hazard rather "
         "than trivia.** `loadOptions` runs only inside `Prefs.load`, so any JVM that "
         "never loads the preferences file keeps `true`. #89's reference generator hit "
         "exactly that: under `jjs`, resolving `Java.type(\"ij.io.Opener\")` is what "
         "loads them — its static initialiser calls `Menus.getCommands()`, which calls "
         "`IJ.init()` at `Menus.java:1343-1344` — so the byte order a measuring script "
         "sees depends on whether it has touched `Opener` yet. Both values are "
         "recorded in `docs/wayfinder/tiff-writer-env.tsv` and the sweep sets the field "
         "explicitly per row. See `docs/agents/measuring.md` §3.",
)

ANTIALIASED_TOOLS_BIT = Bit(
    "ANTIALIASED_TOOLS", 12, "Prefs.antialiasedTools", loaded=False, default=True,
    note="THE TRAP. In ij1's defaultOptions (Prefs.java:552) but saveOptions has "
         "no term for it, so the first save clears the bit — the team's file has "
         "it clear. loadOptions never reads it and Prefs.java:92 declares the "
         "field `true` with the comment 'always true'; nothing but "
         "JavaProperties' Show Info dump ever reads the field. Measured: "
         "Prefs.antialiasedTools: true against a file bit of 0. Reproducing the "
         "file here would switch off what #16 and #17 matched.",
)

ANTIALIASING_BIT = Bit(
    "ANTIALIASING", 1, "Prefs.antialiasedText", loaded=False, default=False,
    note="Load commented at Prefs.java:556 with :557 forcing false. In "
         "defaultOptions, so a fresh ij1 sets the bit and the first save clears "
         "it again. Prefs.java:70 calls the field 'No longer used'.",
)

DOUBLE_BUFFER_BIT = Bit(
    "DOUBLE_BUFFER", 14, "Prefs.doubleBuffer", loaded=False, default=True,
    note="Saved (Prefs.java:610) and never loaded; the field is declared true "
         "and read by nothing at all, so the bit is set in every saved file and "
         "means nothing. Prefs.java:96 calls it 'No longer used'.",
)

SHOW_ALL_SLICE_ONLY_BIT = Bit(
    "SHOW_ALL_SLICE_ONLY", 17, "Prefs.showAllSliceOnly", loaded=False, default=True,
    note="Load commented at Prefs.java:570; saved at :612. The field IS read "
         "(ImageCanvas.java:331, ImagePlus.java:3259) and the RoiManager dialog "
         "writes it, so this bit is the one of the four whose file value happens "
         "to agree with the declared field — right by accident, which is the "
         "reason to key off `loaded` and not off agreement.",
)

DONT_SAVE_HEADERS_BIT = Bit(
    "DONT_SAVE_HEADERS", 26, "Prefs.dontSaveHeaders", loaded=False, default=False,
    note="Load commented at Prefs.java:578; saved at :616. `Edit ▸ Options ▸ "
         "Input/Output...`'s *\"Save column headers\"* checkbox (`Options.java:135`, "
         "`:162`) writes the field, and `ResultsTable.java:70` reads it once per table "
         "into `saveColumnHeaders` — so a CSV written by `results_table.save_as` carries "
         "a header row at every process start however `IJ_Prefs.txt` is set, which is "
         "what `docs/wayfinder/smfret-reference/hel1_spotf_spots.csv` has. #122 measured "
         "the field `false` under `jjs` (`results-table-env.tsv`), which says the "
         "declaration and not the file.",
)

DONT_SAVE_ROW_NUMBERS_BIT = Bit(
    "DONT_SAVE_ROW_NUMBERS", 27, "Prefs.dontSaveRowNumbers", loaded=False, default=False,
    note="`DONT_SAVE_HEADERS`'s twin one bit over — load commented at Prefs.java:579, "
         "saved at :617, written by the checkbox beside it (`Options.java:137`, `:164`). "
         "Its reader is `ResultsTable.saveAs` at `:1376-1377`, which clears "
         "`showRowNumbers` for the duration of the write and restores it after. So this "
         "bit can only *remove* a row-number column the table already wanted, and being "
         "unloaded it never does.",
)

JFILE_CHOOSER_BIT = Bit(
    "JFILE_CHOOSER", 5, "Prefs.useJFileChooser", loaded=True, default=False,
    note="Prefs.java:561. **The bit that decides which file dialog `File ▸ Open...` "
         "shows**, read by `OpenDialog.java:48` and `:74`, `SaveDialog.java:33` and "
         "`:51`, `DirectoryChooser.java:19` and `Commands.java:24`. The team's word has "
         "it CLEAR, measured false at three moments of one launch "
         "(`docs/wayfinder/open-dialog-env.tsv`), and PyFiji therefore builds the AWT "
         "arm.\n"
         "\n"
         "**And the override PyFiji does not reproduce.** `ImageJ.java:208-214` sets "
         "this field `true` on Windows at startup, and every conjunct of its condition "
         "holds on the target desktop — `IJ.isWindows()`, a 625x116 frame so "
         "`height>108`, and `jFileChooserSettingChanged` clear. It measures **false "
         "anyway**, so the override did not fire. `frame.isResizable()` reads `true` and "
         "`setResizable(false)` (`:200`) is the only such call in the file, so the "
         "enclosing `if (mode!=NO_SHOW)` (`:198`) was false: Fiji does not construct "
         "ij1's frame the way ij1's own `main` does. That is a Fiji-versus-ij1 finding "
         "(`docs/wayfinder/fiji-vs-imagej1.md`) and not a rule of ij1, which is why the "
         "bit is transcribed as loaded-and-believed with no Windows special case. The "
         "arm was measured; the reason is explanatory. See "
         "`docs/wayfinder/open-dialog.md`.",
)

USE_FILE_CHOOSER_BIT = Bit(
    "USE_FILE_CHOOSER", 1, "Prefs.useFileChooser", loaded=True, default=False,
    note="Prefs.java:587, in `options2`. **DEAD in 1.54p, and it is one character away "
         "from the bit above** — which is the whole reason it is in this table. #61's "
         "first trap was that `Prefs.useFileChooser` and `Prefs.useJFileChooser` are "
         "different preferences in different words with OPPOSITE values on the team's "
         "install: this one measures **true** and the other **false**, so confusing "
         "them picks the wrong dialog with confidence.\n"
         "\n"
         "Dead as measured, not as read. Grepped over all of `ij/`: the field's only "
         "appearances are its declaration (`Prefs.java:150`), the load (`:587`), the "
         "save (`:623`) and `Options.java:124`/`:157` — the *\"Use file chooser to "
         "import sequences\"* checkbox that displays and sets it. Nothing consumes it. "
         "A scan of all 545 jars in the team's install for the identifier finds it in "
         "only two classes outside ij1, `bUnwarpJ_` and `Trainable_Segmentation`, "
         "neither of which is ij1's `Prefs` field. So the checkbox on screen remembers "
         "an answer and changes nothing — `FolderOpener` names no chooser at all.\n"
         "\n"
         "It reads true because ij1 puts it in `options2`'s own default on every "
         "non-Mac platform (`Prefs.java:584`), so a fresh Fiji has it set. A "
         "preference that defaults ON and is read by nothing is the sharpest form of "
         "#33's lesson, and this note is where a later reader meets it.",
)

REVERSE_NEXT_PREVIOUS_ORDER_BIT = Bit(
    "REVERSE_NEXT_PREVIOUS_ORDER", 5, "Prefs.reverseNextPreviousOrder", loaded=True,
    default=False,
    note="Prefs.java:58 for the constant, `:164` for the field, `:591` for the load, "
         "`:625` for the save, in `options2`. **The declaration carries no initialiser**, "
         "so the field's own default is Java's `false` and the loaded default agrees with "
         "it: `defaultOptions` on a non-Mac platform is `USE_FILE_CHOOSER` alone (`:584`), "
         "which is bit 1, and the team's `prefs.options2=2` is exactly that bit. Both "
         "readings say false.\n"
         "\n"
         "It is here because [#303](https://github.com/aseeber/PyFiji/issues/303) built "
         "the two rows that read it. `Animator.run` consults it at `:63` and `:71` and it "
         "is the **only** consumer in the whole of ij1 outside the checkbox that sets it "
         "(`Options.java:44`/`:80`, *\"Reverse CZT order of \\\">\\\" and \\\"<\\\"\"*) and "
         "one save-and-restore pair in `ImagePlus.java:2175-2178`. With the bit clear "
         "`Next Slice [>]` takes `nextSlice()` and with it set it takes `changeSlice(1)` — "
         "two different methods, and on a plain stack the visible difference is that "
         "`changeSlice` stops a running animation first (`Animator.java:329-330`) where "
         "`nextSlice` steps under it.\n"
         "\n"
         "The reference read the clear arm, which is what makes the measured cell "
         "`img.slice=1>2` a reading of `nextSlice` and not of `changeSlice`: "
         "`docs/wayfinder/empty-cells.tsv`'s `Previous Slice [<]` row already says so in "
         "as many words, and it says it about the sibling row rather than about this bit.",
)

AUTO_RUN_EXAMPLES_BIT = Bit(
    "AUTO_RUN_EXAMPLES", 6, "Prefs.autoRunExamples", loaded=True, default=False,
    note="Prefs.java:58 for the constant, `:592` for the load, in `options2`. **The "
         "field's declared default and its loaded default disagree, and the loaded one "
         "wins.** `Prefs.java:166` is `public static boolean autoRunExamples = true;`, so "
         "a reader who stopped at the declaration would have `Help ▸ Examples ▸ Autorun "
         "Examples` checked; `loadOptions` then overwrites it with "
         "`(options2&AUTO_RUN_EXAMPLES)!=0`, and `defaultOptions` on a non-Mac platform is "
         "`USE_FILE_CHOOSER` alone (`:584`) — bit 1, not bit 6. So a file with no "
         "`options2` key leaves this **false**, which is what the team's file and "
         "`docs/wayfinder/ij-fixture` both have and what "
         "`docs/wayfinder/command-inventory.tsv` measures as `checkbox:off`.\n"
         "\n"
         "The one preference on this map that decides how a *row* renders rather than "
         "what a command does: `Menus.getExamplesMenu` reads it at `:401` while building "
         "the tree, so it is the only `CheckboxMenuItem` state in the whole menu bar that "
         "is not `addCheckboxItem`'s hard-coded false. Read through "
         "`bit(AUTO_RUN_EXAMPLES_BIT)` for #70.",
)

NON_BLOCKING_DIALOGS_BIT = Bit(
    "NON_BLOCKING_DIALOGS", 12, "Prefs.nonBlockingFilterDialogs", loaded=True,
    default=False,
    note="Prefs.java:61 for the constant, `:191` for the field, `:598` for the load, in "
         "`options2`. **The one bit on this map that decides whether a menu row can be "
         "clicked at all**, which is [#145](https://github.com/aseeber/PyFiji/issues/145).\n"
         "\n"
         "`GUI.newNonBlockingDialog(title, imp)` (`GUI.java:286-293`) returns a "
         "`NonBlockingGenericDialog` when this is set and a plain `GenericDialog` "
         "otherwise, and four `ij/plugin/filter/` classes build their dialog through it — "
         "`Convolver`, `GaussianBlur`, `ImageMath`, `RankFilters`, 27 menu rows between "
         "them. PyFiji builds the plain form and not the subclass, so the else-arm is the "
         "arm those rows can take and this bit is what says they take it.\n"
         "\n"
         "It reads **false** on the team's install and by ij1's own default, and the two "
         "agree for once: `defaultOptions` on a non-Mac platform is `USE_FILE_CHOOSER` "
         "alone (`:584`), which is bit 1, and the team's `prefs.options2=2` is exactly "
         "that bit. `docs/wayfinder/prefs-reference.txt:46` records "
         "`Prefs.nonBlockingFilterDialogs: false` read off the running Fiji. So a fresh "
         "install, the team's install and the declaration all say false — which is why "
         "#145 could lift three rows without building the subclass, and why a session "
         "that sets `Edit ▸ Options ▸ Misc ▸ Non-blocking filter dialogs` moves them back "
         "behind `gui.new_non_blocking_dialog`'s named absence rather than silently "
         "changing behaviour.",
)

#: **The four [#648](https://github.com/aseeber/PyFiji/issues/648) added, and all four arrived
#: for one reader.** `JavaProperties.java:100-113` prints fourteen `Prefs` statics in a row and
#: three of these were the only members of that block with no counterpart here at all; the
#: fourth, `NO_POINT_LABELS`, is the block's one *unloaded* bit and so is the one whose printed
#: value is the declaration rather than the file. A bit that is only ever printed is still a
#: bit, and `JFILE_CHOOSER_BIT` above is the precedent for one with no named accessor: readers
#: ask `bit()`.
ONE_HUNDRED_PERCENT_BIT = Bit(
    "ONE_HUNDRED_PERCENT", 3, "Prefs.open100Percent", loaded=True, default=False,
    note="Prefs.java:559, `Edit > Options > Appearance...`'s *\"Open images at 100%\"* "
         "checkbox (`AppearanceOptions.java` through `Options.java`). **Not** in ij1's "
         "defaultOptions (`:552-553`), so a fresh ij1 and this port agree at false, and "
         "the declaration (`Prefs.java:74`, a bare `public static boolean`) agrees with "
         "the loaded default -- which is the quiet case `INTEL_BYTE_ORDER`'s note is "
         "about the absence of.\n"
         "\n"
         "Its reader in ij1 is `ImageWindow.java:214`, where it forces magnification 1.0 "
         "on a window that would otherwise be shrunk to fit. PyFiji's `ui/image_window` "
         "does not consult it, so this bit is **printed and not obeyed** here -- which is "
         "stated rather than hidden, because a reader of the Properties window would "
         "otherwise take the line as evidence the behaviour is wired.",
)

BLACK_CANVAS_BIT = Bit(
    "BLACK_CANVAS", 7, "Prefs.blackCanvas", loaded=True, default=False,
    note="Prefs.java:565, `Edit > Options > Appearance...`'s *\"Black canvas\"* checkbox. "
         "Not in defaultOptions, declaration and loaded default agree at false. Read by "
         "`ImageWindow.java:184` for the frame's background colour and by "
         "`ImageCanvas.java` for the border; PyFiji's canvas draws neither, so this one "
         "is printed and not obeyed as well.",
)

REQUIRE_CONTROL_BIT = Bit(
    "REQUIRE_CONTROL", 10, "Prefs.requireControlKey", loaded=True, default=False,
    note="Prefs.java:566, `Edit > Options > Misc...`'s *\"Require control key for "
         "shortcuts\"*. Not in defaultOptions; declaration and loaded default agree at "
         "false. **Its reader is the one place in ij1 where a preference decides whether "
         "a keystroke is a command at all** -- `ImageJ.keyPressed:481`, "
         "`if (!Prefs.requireControlKey || e.isControlDown() ...)`. PyFiji's accelerators "
         "are Qt's and carry their modifier in the shortcut itself (ADR 0002), so there "
         "is no bare-letter arm here for this bit to close.",
)

NO_POINT_LABELS_BIT = Bit(
    "NO_POINT_LABELS", 15, "Prefs.noPointLabels", loaded=False, default=False,
    note="**Saved at Prefs.java:611 and never loaded** -- `loadOptions` has no line for "
         "the field, so this joins `ANTIALIASED_TOOLS`, `ANTIALIASING`, `DOUBLE_BUFFER`, "
         "`SHOW_ALL_SLICE_ONLY`, `DONT_SAVE_HEADERS` and `DONT_SAVE_ROW_NUMBERS` in the "
         "unloaded set, and the declaration (`Prefs.java:98`, bare, so false) is what "
         "every session reads however the file is set. `PointToolOptions.java:77` and "
         "`:119` are the checkbox that writes the bit into the saved word, and "
         "`PointRoi.java:134`, `ImagePlus.java:2156`/`:2167` and `RoiDecoder.java:311` "
         "read the field -- so ticking *Label points* changes this session and the next "
         "session reads false again. An ij1 defect reproduced rather than repaired "
         "(ADR 0005); it is `ANTIALIASED_TOOLS`' trap in the other direction, because "
         "there the declaration is `true` and here it is `false`.",
)

DO_NOT_SAVE_WINDOW_LOCS_BIT = Bit(
    "DO_NOT_SAVE_WINDOW_LOCS", 8, "Prefs.doNotSaveWindowLocations", loaded=True,
    default=False,
    note="Prefs.java:59 (the mask), :177 (the field) and :594 (the load) -- bit 8 of "
         "**options2**, and `Edit > Options > Misc...`'s *\"Save window locations\"* "
         "checkbox inverted (`MiscOptions` writes the negation). Not in ij1's "
         "`defaultOptions` for either word, the declaration is a bare "
         "`public static boolean` and therefore false, and the team's file says "
         "`prefs.options2=2` -- so the bit is clear three ways over and "
         "`save_location` takes its writing arm on ADR 0001's desktop.\n"
         "\n"
         "**It is the first bit in this table with a live reader that writes.** The "
         "three before it (`ONE_HUNDRED_PERCENT`, `BLACK_CANVAS`, `REQUIRE_CONTROL`) "
         "are printed and not obeyed; this one gates `Prefs.saveLocation:640`, which "
         "[#657](https://github.com/aseeber/PyFiji/issues/657) built, so clearing it "
         "in a session stops `.memory.loc` being written exactly as it does in ij1. "
         "A reader who sets it should expect that and not a printed line.",
)

OPTIONS_BITS: tuple[Bit, ...] = (
    MULTI_POINT_MODE_BIT, KEEP_UNDO_BUFFERS_BIT, USE_INVERTING_LUT_BIT,
    INTEL_BYTE_ORDER_BIT, BLACK_BACKGROUND_BIT,
    ANTIALIASED_TOOLS_BIT, ANTIALIASING_BIT, DOUBLE_BUFFER_BIT,
    SHOW_ALL_SLICE_ONLY_BIT, JFILE_CHOOSER_BIT,
    DONT_SAVE_HEADERS_BIT, DONT_SAVE_ROW_NUMBERS_BIT,
    ONE_HUNDRED_PERCENT_BIT, BLACK_CANVAS_BIT, REQUIRE_CONTROL_BIT,
    NO_POINT_LABELS_BIT,
)

#: **No longer empty, as of #61.** `bit()` picks the word off membership here, so a
#: bit of `options2` that was not in this tuple would be masked against `options` —
#: silently, and with an answer that is sometimes right. `USE_FILE_CHOOSER` at
#: position 1 would have read `ANTIALIASING`'s bit out of the wrong word.
OPTIONS2_BITS: tuple[Bit, ...] = (USE_FILE_CHOOSER_BIT, REVERSE_NEXT_PREVIOUS_ORDER_BIT,
                                  AUTO_RUN_EXAMPLES_BIT, NON_BLOCKING_DIALOGS_BIT,
                                  DO_NOT_SAVE_WINDOW_LOCS_BIT)

#: The four bits of the team's `prefs.options` that differ from ij1's default,
#: none of which is loaded. Their arithmetic is asserted in the test suite:
#: OPTIONS_DEFAULT with these four applied is exactly 549601296.
INERT_DIFFERENCES: tuple[Bit, ...] = (
    ANTIALIASING_BIT, ANTIALIASED_TOOLS_BIT, DOUBLE_BUFFER_BIT,
    SHOW_ALL_SLICE_ONLY_BIT,
)
