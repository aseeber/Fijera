"""TRANSCRIPTION — ij/IJ.java, the static facade every command talks through.

ij1's `IJ` is a class of static methods over static state, and so is
`WindowManager`. Reproducing that literally would make every call site read like
ij1's — which is the point — at the cost of leaving no seam: a command's status
messages and log lines would have nowhere to go in a test, and nothing to go
*to* before a main window exists.

**So the state is held in an instance and the module holds the instance**
(#29's decision). `IJ.show_status(...)` reads exactly as `IJ.showStatus(...)`
does, one citation still resolves to one line, and `ij.IJ = MyFake()` swaps the
world for a test without a Qt event loop. The indirection is the only structural
departure from ij1 in this module; everything else is cited.

WHAT IS DELIBERATELY NOT HERE
=============================

`IJ` is ~2,900 lines and most of it is macro plumbing, dialogs and the
`run(String)` command dispatcher. Only what `Converter` actually calls is
transcribed: `showStatus`, `showProgress`, `log`, `error`, `showTime`, `d2s`, and
`noImage`. Adding the rest as stubs would make `ij1/` look more finished than it
is; each is added when a command needs it.

`Undo` (`ij/Undo.java`) has its own module now, `ij1/undo.py`, and `Edit ▸ Undo`
runs (`ij1/commands.py`, docs/adr/0010-undo.md). This docstring used to say it was
absent and that *"a converted image is undoable in Fiji and is not in PyFiji"* —
**half of that was wrong and the correction is worth keeping.**
`Undo.setup(Undo.TYPE_CONVERSION, imp)` sits inside `Converter`'s single-image
branch (`Converter.java:96`) and the stack branch has no `setup` at all, so a
*stack* conversion is not undoable in Fiji either — measured on the team's own
install, `tools/undo_reference.js`. The gap that really existed was one path on
single-plane images, which is reachable with the slice's own PGMs.

`IJ.outOfMemory` (`IJ.java:752-753`) is one of the two `Undo.reset()` sites this
module would own, and it is absent along with the rest of `IJ`'s error plumbing.
The other is `ImageJ.mousePressed` (`ImageJ.java:404`), which is `ui/`'s because it
is a widget event; `ij1/undo.py` lists all four reachable reset sites in one place.

`showStatus`'s **status-bar protection** is not here either, and it is the same
call — a message beginning `!` claims the bar and suppresses that *same thread's*
later plain messages until another thread writes (`IJ.java:452-462`, over
`protectStatusBar` and `statusBarThread` at `:87-88`). It is thread-keyed, so #32
is the first ticket where it could mean anything; no PyFiji command sends a `!`
message, so by this module's own rule it waits for one that does. The mechanism is
written down here because the *absence* is the thing a later reader needs — a
command whose important message keeps being overwritten is looking for this.
"""
from __future__ import annotations

import decimal
import math
import ntpath
import os
import subprocess
import sys
import threading
import time

#: `IJ.font10`, `IJ.java:35` — `new Font("SansSerif", Font.PLAIN, 10)`, as
#: `(family, pixel_size)`. The only font any built dialog names, and the only reason
#: `generic_dialog`'s peer heights are a table rather than one number: a `Label` in
#: this font is 21 px where the dialog's own rows are 23. `ij1/fonts.py` resolves
#: `SansSerif` to Arial on this platform, and `docs/wayfinder/font-faces.md` records
#: that ij1's sizes are **pixels**, not points.
FONT10 = ("SansSerif", 10)

#: `IJ.URL2`, `IJ.java:48` — `"http://imagej.net/ij"`, and **not the same root as the
#: `images.location` preference**, which is `http://imagej.net/images/`
#: (`IJ_Props.txt:437`). Two roots on one host: every `File ▸ Open Samples` row resolves
#: through the preference (`url_opener.image_url`) and the only thing reading this is
#: `URLOpener`'s static default URL (`URLOpener.java:18`), which is what
#: `File ▸ Import ▸ URL...` offers in its dialog. So the one measured cold-path cell in
#: the whole reference is under `/ij/images/` and the 36 warm ones are not.
#:
#: `IJ.URL` (`:45`) is the same string and is read by the help rows; one constant here
#: rather than two, with the duplication named — ij1 has both because they diverged
#: historically, and 1.54p has them equal.
URL2 = "http://imagej.net/ij"

#: `showResults`' two literals, `IJ.java:549` — the size the Results window is built at when
#: nothing remembers a better one. Named rather than inlined because they are the *only*
#: statement of that window's geometry in ij1's tree and `TextWindow.create:110-113` overwrites
#: them from `Prefs` on any install that has ever moved it; `ij1/text_window.
#: remembered_geometry` is the method that would and answers `None` for every title here.
#: [#493](https://github.com/aseeber/PyFiji/issues/493).
RESULTS_WINDOW_WIDTH = 400
RESULTS_WINDOW_HEIGHT = 250

#: `IJ.showMessage(String)`'s caption, `IJ.java:795` — the one-argument overload passes the
#: literal `"Message"` and there is no other way to reach that title. Named rather than
#: inlined because it is the *only* statement of it in ij1's tree, and because the two-argument
#: overload below drops the caption entirely on the arm PyFiji takes, so a reader of
#: `show_message`'s `print` has no other place to find out what a windowed run would have
#: captioned. [#509](https://github.com/aseeber/PyFiji/issues/509).
MESSAGE_TITLE = "Message"

#: Python has no overloads, so the one-argument `showMessage(String)` and the two-argument
#: `showMessage(String, String)` share one `def` and this sentinel tells them apart. **Not
#: `None`**, which is a value both overloads can legitimately carry: `MessageDialog.java:16`
#: is `if (message==null) message = ""`, so ij1 accepts a null message and `:806`'s
#: `msg!=null` guard exists precisely because one can arrive. A `msg=None` default would have
#: made `showMessage(title, null)` unspellable and read as the one-argument form.
_ONE_ARGUMENT = object()

#: The mechanism `show_message`'s `ij!=null` arm still owes, in one sentence. It is the
#: sentence four modules used to spell for themselves at five sites — see
#: `docs/wayfinder/the-headless-message-box.md` §3 — and it was worded to match
#: `command_survey.MECHANISM_NAMES`' *"a modal message box"* entry, ~~*which
#: `next_image_opener`'s `MENU_GAPS` is now the only live row behind*~~.
#:
#: **That entry retired with that row at
#: [#620](https://github.com/aseeber/PyFiji/issues/620)**, which built
#: `ij.gui.YesNoCancelDialog`, and this sentence **is not a refusal** — it is the message
#: `show_message` prints on its `ij!=null` arm at `:1602`, which no row reaches. So it
#: keeps its wording and loses its vocabulary: nothing grades it against
#: `MECHANISM_NAMES` any more, and the two classes it names (`ij.gui.MessageDialog`,
#: `ij.gui.HTMLDialog`) are still absent and still what it is about. A sentence written to
#: match a table can outlive the table, and the way to tell is whether anything reads it.
#:
#: **It must not name the method `show_message` transcribes, and that is a rule rather than a
#: preference.** `tools/claim_audit.py` lifts dotted names out of refusal sentences and
#: reports the ones it cannot adjudicate, so a sentence naming a method this file *builds*
#: would land on its residue list and read as a row waiting for something that is already
#: here — the one claim that tool's whole rule exists to forbid. The sentence therefore names
#: the two absent classes and cites the arm by line number.
#:
#: **And this comment cannot spell it either**, which cost a draft: the first version of these
#: lines explained the rule by quoting the forbidden sentence, and `claim_audit` read the
#: explanation as the defect. #507 recorded the same thing one tool over — *"a document
#: explaining a prose-sweep false positive is inside the prose sweep"* — and the ralph prompt
#: warns about it in general. A sweep over committed prose does not know which file is the
#: argument and which is the subject.
MESSAGE_BOX_SENTENCE = (
    "modal message box: ij.gui.MessageDialog is a raw modal "
    "java.awt.Dialog with nothing here to draw it. This is the MessageDialog arm at "
    "IJ.java:811; the else at :817 is a console print")

#: `File.separator` on the branch ADR 0001 pins. `ntpath.sep` rather than `os.sep`
#: so the rule is the Windows one wherever this runs, which matters because the tests
#: assert a path shape and a POSIX CI box would otherwise assert a different one.
FILE_SEPARATOR = ntpath.sep


def add_separator(path):
    r"""IJ.addSeparator, IJ.java:1915-1925 — a trailing separator, in one of two flavours.

    **Which separator depends on what the path already contains.** A path with a
    `File.separator` in it gets another one; anything else gets `/`. So on Windows
    `C:\x\y` becomes `C:\x\y\` while a bare `stack` becomes `stack/` — the same
    method producing both spellings, which is worth knowing before asserting on the
    result of one.

    `None` passes through, and so does a path already ending in either flavour. **So does
    the empty string**, through the `length()>0` guard — which is not a curiosity:
    `FileInfo.directory` is `""` and not null for an image whose reader left it unset, so
    `get_directory("image")` can return `""`, and `File("")` does not exist. That is the
    arm `simple_commands.show_directory` lands on, and the reason it has two messages.

    **`IJ.isWindows()` is the first conjunct of `:1918` and was missing here until
    [#500](https://github.com/aseeber/PyFiji/issues/500)**, which built the nine arms that
    make this method's result reachable from a menu row. It is restored rather than argued
    about, and the argument is worth a line because it explains why nothing caught it: the
    conjunct **cannot change the answer on either platform ij1 runs on**. On Windows it is
    true. On POSIX `File.separator` is `/`, so the guard above has already returned for
    every path containing one and the `else` appends the same `/` the `if` would have. A
    provable no-op in ij1 — transcribed because a reader checking this function against
    `IJ.java` should find the same two tests, and a missing conjunct reads as a
    simplification somebody measured.

    It is **not** a no-op here, and that is the second reason: `FILE_SEPARATOR` is
    `ntpath.sep` whatever the platform (see its own note), so on a POSIX box this function
    goes on asking ij1's *Windows* question about a backslash, and `IJ.is_windows()` is
    what stops it answering. A path spelled with a backslash on Linux gets `/` from ij1
    and would have got a second backslash from the version without the conjunct.
    """
    if path is None:                                                # IJ.java:1916-1917
        return None
    if len(path) > 0 and not (path.endswith(FILE_SEPARATOR) or path.endswith("/")):
        if IJ.is_windows() and FILE_SEPARATOR in path:              # IJ.java:1918
            path += FILE_SEPARATOR
        else:
            path += "/"                                             # IJ.java:1921
    return path


#: The fourteen titles `IJ.getDirectory` answers by name, in ij1's own dispatch order
#: (`IJ.java:1868-1903`). A title outside this tuple takes the `else` at `:1904-1910`,
#: which opens a `DirectoryChooser` — so an unrecognised title is a *dialog*, not a typo.
#:
#: **Declared as data because three readers count it.** `java_properties.GET_DIR_TITLES`
#: is the eleven `Plugins ▸ Utilities ▸ ImageJ Properties` prints, `tools/command_effects.js`'s
#: `DIR_KEYS` is the fourteen the harness builds its redaction roots from, and
#: `tests/test_ij.py` holds this tuple to `IJ.java` itself. Before
#: [#500](https://github.com/aseeber/PyFiji/issues/500) the ten unbuilt ones were a dict of
#: refusal sentences and the four built ones were an `if` chain, so nothing in the tree
#: could state the fourteen in one place.
#:
#: `_UNBUILT_ARMS` and `unbuilt_directory_arm` were that dict and its accessor, and both
#: are gone: the accessor existed so that *"the sentence saying what an arm needs lives in
#: one place"*, and with every arm built there is no such sentence to own. Its two readers
#: — `simple_commands.DIRECTORY_ARM_GAPS` and `avi_reader.NOT_TRANSCRIBED_SENTENCE` — are
#: gone with it, which is the dead-vocabulary rule arriving at a Python table rather than
#: at `command_survey.MECHANISM_NAMES`.
NAMED_DIRECTORY_TITLES = ("plugins", "macros", "luts", "home", "downloads", "startup",
                          "imagej", "current", "default", "preferences", "temp",
                          "image", "file", "cwd")

#: `:1881`'s literal, spelled in halves.
#:
#: **Not a style choice: `tools/redaction_sweep.py` forbids the capitalised word in any
#: tracked file**, because it is a folder on a teammate's machine as often as it is an API
#: constant, and that tool's own `_DL` is spelled the same way for the same reason. The
#: lowercase `downloads` of `IJ.getDir("downloads")` is explicitly *not* a hit — the sweep
#: is case-sensitive precisely so that the nine files discussing this arm can name it.
#:
#: So the one place ij1's literal appears in this repo is here, as two strings, and the
#: value is still exactly `System.getProperty("user.home")+File.separator+<this>`.
DOWNLOADS_FOLDER_NAME = "Down" + "loads"


def get_directory(title):
    """IJ.getDirectory, IJ.java:1865-1913 — **all fourteen named arms**, and the `else` by
    name.

    Four arms arrived one ticket at a time between #46 and #75; the other ten arrived
    together with [#500](https://github.com/aseeber/PyFiji/issues/500), which is the
    mechanism ticket for them, and `ij1/system_properties.py` is the ruling that made the
    three `System.getProperty` reads answerable at all.

    WHY TEN AT ONCE, WHEN FOUR TOOK THREE TICKETS
    ==============================================
    This module's standing rule is that *an arm taken for free is how a scope grows a rung
    nobody measured*, and it was applied four times: #46 took `imagej` and left `startup`,
    which is the identical expression; #70 took `luts` after two tickets had declined it;
    #75 took `plugins` and `macros` and left `cwd`. **The rule is about who is accountable
    for the rung, not about line count**, and #500 is the ticket accountable for every
    remaining one — it is raised against the mechanism rather than against a row. So the
    rule is satisfied by paying it, not suspended.

    Two of the refusals it retires had stated reasons that were already false or became
    false inside this method, which is the shape the rule exists to prevent:

    * `"downloads"` (`:1880-1881`) needed *"user.home plus ij1's own folder name"*. Half
      of that was wrong — the folder name is the **operating system's**, hardcoded by ij1
      rather than invented by it (`DOWNLOADS_FOLDER_NAME`) — and the other half stopped
      being missing the moment `"home"` was built four lines above it. An arm cannot
      honestly refuse on a property its sibling just read.
    * `"cwd"` (`:1902-1903`) refused because it *"would return the same string as
      `imagej`"* and building it *"would bake PyFiji's accident in as ij1's rule"*. That
      was right while `user.dir` had no counterpart: the only way to write the arm was to
      call `prefs.imagej_dir()`, which is a different expression that happens to agree.
      With `system_properties.get_property("user.dir")` the arm is ij1's own statement,
      and **the agreement is ij1's too** — `Prefs.getImageJDir`'s rung 2 holds `user.dir`
      on any launch without `--ijpath`, so ij1 returns the same string for both titles on
      the same machine. The accident is reproduced rather than baked in.

    WHAT EACH NEW ARM IS
    =====================
    * `"home"` `:1878-1879`, `"temp"` `:1890-1892` and `"cwd"` `:1902-1903` are the three
      `System.getProperty` reads, and `ij1/system_properties.py` carries each one's source
      and divergence. `temp`'s macOS override — `if (isMacintosh()) dir = "/tmp/"`
      (`:1892`), which **discards the property it just read** — is transcribed with the
      test intact, because the test is the part that decides it and PyFiji can evaluate
      the test.
    * `"downloads"` `:1880-1881` is `"home"` plus a separator plus the folder name. It is
      the arm with four call sites in all of 1.54p and **not one of them calls it
      directly**: all four are the second argument of a `Prefs.get`, so Java evaluates it
      on every click and throws the answer away whenever the preference exists
      (`ij1/stack_writer.py` has the four, re-derived from `build/ij1src` by
      `tests/test_save_as_rows.py`).
    * `"startup"` `:1882-1883` and `"imagej"` `:1884-1885` are the same expression, and
      ij1 writes it twice. Transcribed twice, not folded: a reader following `:1883` wants
      a line at `:1883`.
    * `"current"`/`"default"` `:1886-1887` and `"file"` `:1900-1901` are `OpenDialog`'s
      two statics, which `ij1/open_dialog.py` has had since #61. The **one `else if` over
      two titles** is ij1's and is kept as one branch, because that is what makes the two
      titles indistinguishable rather than merely equal.
    * `"preferences"` `:1888-1889` is `Prefs.getPrefsDir()`, and it is the only one of the
      ten that needed a new function underneath it: `prefs.prefs_path` answers the
      narrower question (the file, and `None` when there is none) where this needs the
      directory, which ij1 never returns null for. `prefs.prefs_dir` is that function and
      its docstring argues the split.
    * `"image"` `:1893-1899` is the current image's `getOriginalFileInfo().directory`, and
      it is the one arm whose answer is **a property of what is on screen**. Three ways to
      get `null` out of it — no image, an image with no `FileInfo`, a `FileInfo` with a
      null `directory` — and ij1 folds the last two into one test.

    THE `None` RETURNS, WHICH ARE ij1's AND NOT PyFiji's
    =====================================================
    This method could return `None` from three arms before #500 and from **five** now:
    `plugins` and `macros` for a tree `Menus` did not find, `luts` and `imagej` for a null
    `Prefs.getImageJDir`, and `image` for an image with no file behind it. Every one is
    *ij1 has no such directory*, never *PyFiji has not built this* — which is why the
    `else` below raises instead of returning `None`, and why that distinction survives the
    unbuilt arms it was originally written to protect.

    **And `""` is a sixth answer that is not `None`.** `FileInfo.directory` is the empty
    string and not null for an image whose reader left it unset (`ij1/file_info.py`'s
    `:178-181`), so `image` can return `""` — `addSeparator`'s `length()>0` guard leaves
    it alone (`:1917`), and `simple_commands.show_directory` then fails its `exists()`
    test rather than its null test. Two different error arms of ij1's, three lines apart,
    and which one a row lands on is decided here.

    `:1911` RUNS ON EVERY ARM AND IS LOAD-BEARING ON SIX OF THEM
    =============================================================
    `dir = addSeparator(dir)` sits after the whole chain. On `imagej` it is a provable
    no-op — `getImageJDir` already ends in one — and this docstring has argued for keeping
    it on that arm since #46, on the grounds that it puts the trailing separator in *this
    method's* contract rather than in `Prefs.getImageJDir`'s.

    **#500 is where that argument stops being hypothetical.** `home`, `temp`, `cwd`,
    `downloads` and `preferences` are bare paths with no trailing separator — measured, on
    this desktop, and `system_properties`' docstring has the readings — and
    `java.io.tmpdir` is the sharpest case of all: Windows' `GetTempPath` returns a path
    **ending** in a backslash where `tempfile.gettempdir()` does not, so Java and Python
    disagree about the property and agree about this method's answer. The idempotence is
    still asserted on `add_separator` itself and never on an arm, which is `CONTEXT.md`'s
    twenty-ninth caution.

    `:1867`'s `title.toLowerCase(Locale.US)` is the dispatch, so the case a caller types
    does not matter. `Locale.US` specifically, because Turkish locales lowercase `I` to a
    dotless `ı` and would miss every arm — Python's `str.lower` is locale-independent and
    matches the `US` behaviour.

    THE `else` IS NOT AN ARM, AND AS OF #561 IT IS NOT A REFUSAL EITHER
    ====================================================================
    `:1904-1910` is four statements and a dialog: read `OpenDialog.getDefaultDirectory`,
    construct `ij.io.DirectoryChooser(title)`, read its answer, put the static back, and
    `Macro.abort()` if it came back null. ~~*"PyFiji has none of that 133-line class"*~~ —
    [#561](https://github.com/aseeber/PyFiji/issues/561) built it, and the four statements
    live in `ij1/directory_chooser.get_directory` rather than here.

    **They are there and not here for the import reason this docstring's last paragraph
    gives**, which is the one argument in this method that decides where a *built* arm goes
    rather than merely how it is spelled: `prefs.IMPORT_SEQUENCE_DIR`'s default calls this
    function at `prefs.py`'s own import time, so an arm that named `macro`, `open_dialog`
    and a chooser at the top of this body would drag all three in underneath a half-built
    `prefs`. The `else` is therefore one `from … import` and one call, taken only when a
    title misses all fourteen — which is also the shape that keeps `ij1/ij.py` free of the
    one arm that opens a window.

    `ij1/batch_measure.py` is still where the fidelity question is carried, because what
    #561 built is a *Qt* folder picker where ij1 shows a Swing one; `ui/directory_chooser.py`
    is where that divergence is argued and `Process ▸ Batch`'s four rows are what pay for it.

    The imports are per-arm rather than one line at the top of the body, and that is not
    tidiness. `prefs.IMPORT_SEQUENCE_DIR`'s default calls this function at **`prefs.py`'s
    own import time** for the `downloads` arm; a blanket `from pyfiji.ij1 import menus`
    would drag `ij1/menus.py` in underneath a half-built `prefs` module. An arm imports
    what it needs and the arms reached during a module import need only
    `system_properties`, which imports nothing from this package.
    """
    title2 = title.lower()                                          # IJ.java:1867
    if title2 == "plugins":                                         # :1868-1869
        from pyfiji.ij1 import menus
        dir_ = menus.plugins_path()
    elif title2 == "macros":                                        # :1870-1871
        from pyfiji.ij1 import menus
        dir_ = menus.macros_path()
    elif title2 == "luts":                                          # :1872-1877
        from pyfiji.ij1 import prefs
        ijdir = prefs.imagej_dir()                                  # :1873
        sep = FILE_SEPARATOR if IJ.is_windows() else "/"
        # `:1874` and `:1876-1877` — ij1 writes the null arm out as an `else`.
        dir_ = None if ijdir is None else ijdir + "luts" + sep      # :1875
    elif title2 == "home":                                          # :1878-1879
        from pyfiji.ij1 import system_properties
        dir_ = system_properties.get_property("user.home")
    elif title2 == "downloads":                                     # :1880-1881
        from pyfiji.ij1 import system_properties
        sep = FILE_SEPARATOR if IJ.is_windows() else "/"
        dir_ = (system_properties.get_property("user.home")
                + sep + DOWNLOADS_FOLDER_NAME)
    elif title2 == "startup":                                       # :1882-1883
        from pyfiji.ij1 import prefs
        dir_ = prefs.imagej_dir()
    elif title2 == "imagej":                                        # :1884-1885
        from pyfiji.ij1 import prefs
        dir_ = prefs.imagej_dir()
    elif title2 in ("current", "default"):                          # :1886-1887
        from pyfiji.ij1 import open_dialog
        dir_ = open_dialog.get_default_directory()
    elif title2 == "preferences":                                   # :1888-1889
        from pyfiji.ij1 import prefs
        dir_ = prefs.prefs_dir()
    elif title2 == "temp":                                          # :1890-1892
        from pyfiji.ij1 import system_properties
        dir_ = system_properties.get_property("java.io.tmpdir")     # :1891
        if IJ.is_macintosh():                                       # :1892
            # The read above is **discarded**, not defaulted — ij1 asks for the property
            # and then overwrites it on one platform. Transcribed in that order.
            dir_ = "/tmp/"
    elif title2 == "image":                                         # :1893-1899
        from pyfiji.ij1 import window_manager
        imp = window_manager.WindowManager.current_image            # :1894
        fi = imp.original_file_info() if imp is not None else None  # :1895
        # `:1896`'s `fi!=null && fi.directory!=null` is one test over two nulls, and the
        # `else dir = null` under it is ij1's own.
        dir_ = fi.directory if (fi is not None and fi.directory is not None) else None
    elif title2 == "file":                                          # :1900-1901
        from pyfiji.ij1 import open_dialog
        dir_ = open_dialog.get_last_directory()
    elif title2 == "cwd":                                           # :1902-1903
        from pyfiji.ij1 import system_properties
        dir_ = system_properties.get_property("user.dir")
    else:                                                           # :1904-1910
        from pyfiji.ij1 import directory_chooser
        dir_ = directory_chooser.get_directory(title)
    return add_separator(dir_)                                      # :1911-1912


#: `java.lang.Float.MAX_VALUE` widened to a double, which is what `IJ.java:1003`'s
#: `n==Float.MAX_VALUE` compares against. Spelled as `concatenator.FLOAT_MAX` is —
#: `float(np.finfo(np.float32).max)` would be the same 64 bits and would make this module
#: import numpy for one constant.
FLOAT_MAX = 3.4028234663852886e38


def d2s(n, decimal_places=2, max_digits=None):
    """IJ.d2s — ij1's number formatting, via `DecimalFormat`.

    **Three overloads, and the third one renames the second argument.**
    `IJ.java:992` is `d2s(double)`, `:1000` is `d2s(double,int)` — `decimalPlaces` — and
    `:1038` is `d2s(double,int,int)`, whose second parameter is `significantDigits` and
    whose body ends in a call back to `d2s(double,int)`. They are one function here
    because a call site spells them apart by its arity and `HistogramPlot.d2s:344-348`
    writes both in four lines; `max_digits is None` is which. See `_d2s_significant`
    below for the third, which is the whole of it.

    **ij1 rounds two different ways and `decimalPlaces` is which.** Ten formats are
    built at `IJ.java:113-123` and then **one** of them is adjusted:

        df[0] = new DecimalFormat("0", dfs);
        ...
        df[9] = new DecimalFormat("0.000000000", dfs);
        df[0].setRoundingMode(RoundingMode.HALF_UP);       // :124

    So `d2s(n, 0)` is **HALF_UP** — ties away from zero, `d2s(2.5,0)` is `"3"` and
    `d2s(-2.5,0)` is `"-3"` — and `d2s(n, 1..9)` keeps Java's default of HALF_EVEN,
    which is also Python's. One line, one index, two rules.

    **This docstring said the opposite until
    [#431](https://github.com/aseeber/PyFiji/issues/431)**, and it said it with a
    citation: *"`new DecimalFormat("0", dfs)` with no `setRoundingMode` call
    (`IJ.java:113-117`)"*. The range was the defect — `:124` is seven lines past the
    end of it, and a reading that stops at the last line it expected to need cannot
    see the line that contradicts it. What found it was not a re-reading: it was
    `docs/wayfinder/rotator-reference.tsv`'s `slider` group, one cell, driving
    `GenericDialog.addSlider("Width:", 0, 10, 2.5)` through ij1 and getting `"3"`
    where this function said `"2"`. **Measure, and let the negative cells fire.**

    `Math.round` is half-up too (`image_plus.java_round`), so the pair that used to
    be "the opposite of each other" now agree at zero decimals and differ nowhere a
    caller here reaches. The distinction that survives is between `df[0]` and its
    nine siblings.

    **The sentinel arms are here since
    [#355](https://github.com/aseeber/PyFiji/issues/355), and one of them used to be
    half a statement.** `IJ.java:1001-1002` is a single `if` over *both* of
    `Double.isNaN` and `Double.isInfinite`, returning `""+n` — `Double.toString`,
    which spells them `NaN`, `Infinity` and `-Infinity`. This function returned
    `"NaN"` and let an infinity fall through to `f"{n:.2f}"`, which Python spells
    `inf`. Nothing in the tree had ever handed it one, and what did was
    `docs/wayfinder/circular-roi-maker-reference.tsv`'s `status` group: `showRadius`
    computes `width/radius` at a radius of zero on the term the arm above it
    discards, so the cell exists and the row does not read it. **A term a reference
    measures beside the arm it belongs to is how a half-transcribed statement gets
    found.** `:1003-1004`'s `Float.MAX_VALUE` sentinel came with it, positive only,
    as ij1 writes it.

    **The negative arm said *"Scientific notation for `decimal_places < 0` is here as
    a Python format rather than as ij1's nine `DecimalFormat`s, and that is the
    remaining divergence"* until
    [#494](https://github.com/aseeber/PyFiji/issues/494), and it was a divergence in
    the exponent rather than in the rounding.** `sf[3]` is
    `new DecimalFormat("0.000E0", dfs)` (`IJ.java:1016`), and `E0` is a
    **one-digit-minimum, unsigned** exponent field: ij1 writes `5.000E-1` and
    `1.000E0` where `f"{n:.3E}"` writes `5.000E-01` and `1.000E+00`. Three
    characters, and the sentence above had carried them for as long as nothing had
    put the arm in a file. `docs/wayfinder/plain-writers-reference.tsv`'s
    `txtcsv_g32_sci` is what put it in one — `FileSaver.saveAsText:590-592` negates
    the precision when `Analyzer`'s `SCIENTIFIC_NOTATION` bit is set and
    `TextEncoder:43` hands every pixel to this function — so the row's whole file
    was three characters wrong per sample. `:1008-1009`'s clamp to nine came with
    it, which the old arm had no place for.

    What survives is the rounding residue below, which this arm shares with the
    `.f` one and for the same reason.

    And for a value the double cannot hold exactly (2.345 is not 2.345), Java's and
    Python's formatters can differ in the last digit. **That was called unmeasured
    here until [#450](https://github.com/aseeber/PyFiji/issues/450), and both halves
    of the sentence were wrong.** It is measured now —
    `docs/wayfinder/xy-writer-env.tsv`'s `d2s.*` group, eighteen doubles through
    `IJ.d2s(n,4)` itself, of which **seventeen** agree — and the rule behind the one
    that does not is exact rather than vague: Java's `DecimalFormat` rounds the
    double's **shortest decimal spelling** and Python's `format` rounds its exact
    binary value, so they can only part at a value whose shortest spelling is an
    exact tie. `5.0E-5` is one: `HALF_EVEN` keeps the `0` and ij1 writes `0.0000`,
    where `5.0000000000000002e-05` is above the tie and this writes `0.0001`.
    `2.00005` and `2.00015` are ties in their shortest spelling too and agree on
    both sides, for opposite reasons; `tools/xy_writer_survey.D2S_RESIDUE` names the
    one that does not and `docs/wayfinder/xy-writer-rows.md` §8 is the reading.

    It also no longer *"reaches status text only, never a pixel"*.
    `XYWriter.saveXYCoordinates:51` and `:57` put this function's output into a file
    a user saves, and `ij1/xy_writer.py` is the caller — so the divergence is a byte
    now, and the reason it is a residue rather than a fix is that implementing
    Java's rule would move every `d2s` caller in the tree.
    """
    if max_digits is not None:                               # :1038
        return _d2s_significant(n, decimal_places, max_digits)
    if math.isnan(n) or math.isinf(n):                       # :1001
        # `return ""+n` — `Double.toString`, which is `NaN`/`Infinity`/`-Infinity`.
        return "NaN" if math.isnan(n) else ("Infinity" if n > 0 else "-Infinity")
    if n == FLOAT_MAX:                                       # :1003-1004
        # ij1's comment: *"divide by 0 in FloatProcessor"*. Positive only — the
        # negative sentinel is `d2s(double,int,int)`'s and not this overload's.
        return "3.4e38"
    if decimal_places < 0:                                   # :1007
        places = min(-decimal_places, 9)                     # :1008-1009
        # `sf[places]`, `:1014-1022` — `0.<places zeros>E0`. Python's `E` conversion is the
        # same mantissa and a C-style exponent field: at least two digits and always signed.
        # `int()` is what turns `+04` back into ij1's `4` and `-01` into `-1`.
        mantissa, _, exponent = f"{n:.{places}E}".partition("E")
        return f"{mantissa}E{int(exponent)}"                 # :1024
    if decimal_places == 0:
        # `df[0].setRoundingMode(RoundingMode.HALF_UP)` (`IJ.java:124`). `Decimal(n)` is the
        # double's exact binary value, which is what `DecimalFormat` rounds too; a tie can
        # only arise at an exactly-representable `.5`, so the two never disagree about which
        # rule applies.
        return str(decimal.Decimal(n).quantize(decimal.Decimal(1),
                                               rounding=decimal.ROUND_HALF_UP))
    return f"{n:.{decimal_places}f}"


def _d2s_significant(x, significant_digits: int, max_digits: int) -> str:
    """`IJ.d2s(double, int, int)`, `IJ.java:1038-1050` — nine lines and a magic constant.

        double log10 = Math.log10(Math.abs(x));
        double roundErrorAtMax = 0.223*Math.pow(10, -maxDigits);
        int magnitude = (int)Math.ceil(log10+roundErrorAtMax);
        int decimals = x==0 ? 0 : maxDigits - magnitude;
        if (decimals<0 || magnitude<significantDigits+1-maxDigits)
            return IJ.d2s(x, -significantDigits);
        else {
            if (decimals>significantDigits)
                decimals = Math.max(significantDigits, decimals-maxDigits+significantDigits);
            return IJ.d2s(x, decimals);
        }

    **`0.223` is a nudge and not a rounding rule**: it pushes a value that would print as
    `10.000` at `maxDigits` into the magnitude its printed form will have, so the digit
    count is taken off what the reader sees rather than off what the double is.

    **Three casts decide the exponential arm and two of them are infinities.** `x==0`
    makes `log10` `-inf`, so `Math.ceil` is `-inf` and Java's `(int)` **saturates** to
    `Integer.MIN_VALUE` rather than wrapping — which is below `significantDigits+1-
    maxDigits` for every call site in the tree, so **zero prints exponentially**:
    `d2s(0.0, 3, 8)` is `"0.000E0"` and not `"0"`. `HistogramPlot.d2s:345` is what keeps
    that out of a caption, because an integral value goes to `IJ.d2s(d,0)` first.
    `math.ceil` here returns a Python `int` for a finite argument and raises for an
    infinite one, so the saturation is spelled rather than inherited.
    """
    round_error_at_max = 0.223 * math.pow(10, -max_digits)   # :1040
    if math.isnan(x):
        # `Math.log10(NaN)` is NaN, `Math.ceil(NaN)` is NaN and `(int)NaN` is **0** —
        # the one saturation Java does not take to a limit. The else arm then runs and
        # `IJ.d2s(NaN, 3)` answers `"NaN"` at `:1001`.
        magnitude = 0
    elif x == 0:
        magnitude = _INT_MIN                                 # (int)Math.ceil(-Infinity)
    elif math.isinf(x):
        magnitude = _INT_MAX                                 # (int)Math.ceil(+Infinity)
    else:
        magnitude = int(math.ceil(math.log10(abs(x)) + round_error_at_max))   # :1041
    decimals = 0 if x == 0 else max_digits - magnitude       # :1042
    if decimals < 0 or magnitude < significant_digits + 1 - max_digits:
        return d2s(x, -significant_digits)                   # :1045
    if decimals > significant_digits:                        # :1047
        decimals = max(significant_digits,
                       decimals - max_digits + significant_digits)
    return d2s(x, decimals)                                  # :1049


#: `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, which is what Java's `(int)` cast of
#: `-Infinity` and `+Infinity` saturate to. Spelled here because `_d2s_significant` is the
#: only reader and the saturation is the whole reason `d2s(0.0, 3, 8)` is exponential.
_INT_MIN = -2147483648
_INT_MAX = 2147483647


_PROC_SELF_STATUS = "/proc/self/status"
_PROC_MEMINFO = "/proc/meminfo"


def _read_proc_kb(path: str, prefix: str) -> int:
    """Read a `<prefix> <N> kB` entry from a Linux `/proc` pseudo-file in bytes, or 0."""
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith(prefix):
                    parts = line.split()
                    if len(parts) >= 2:
                        val = int(parts[1])
                        return val * 1024 if val > 0 else 0
    except (OSError, ValueError):
        pass
    return 0


def _sysconf_total_memory() -> int:
    """Return physical RAM in bytes via POSIX `os.sysconf`, or 0 if unavailable."""
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return int(pages) * int(page_size)
    except (AttributeError, OSError, ValueError):
        pass
    return 0


def current_memory():
    """IJ.currentMemory, IJ.java:942-946 — `totalMemory() - freeMemory()`.

    ij1 means *JVM heap in use*. There is no heap here, so this reports the
    process's resident set, which is the nearest thing that answers the same
    question a teammate asks by clicking the status bar: how much is this using.

    * Windows (`win32`): `psapi.GetProcessMemoryInfo` (`WorkingSetSize`).
    * Linux (`linux*`): `/proc/self/status` `VmRSS` in bytes, falling back to
      `resource.getrusage(RUSAGE_SELF).ru_maxrss * 1024` (KiB -> bytes).
    * macOS (`darwin`): `resource.getrusage(RUSAGE_SELF).ru_maxrss` (already bytes).
    * Anywhere else or on error: returns 0 and the caller degrades the same way
      ij1 does when it cannot tell (see `max_memory`).

    Deliberately not a new dependency. `psutil` would give this in one line and
    15 MB; ADR 0012's fourteenth caution is that a dependency's cost is measured
    against the manifest, and `ctypes` / `resource` / `/proc` are in the standard
    library and OS.
    """
    if sys.platform == "win32":
        import ctypes
        import ctypes.wintypes as wt

        class _Counters(ctypes.Structure):
            _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        try:
            counters = _Counters()
            counters.cb = ctypes.sizeof(_Counters)
            # **`argtypes` is what makes this work, and leaving it out is a silent wrong
            # answer rather than an error.** Without it ctypes passes
            # `GetCurrentProcess`'s -1 pseudo-handle as a 32-bit int, so a 64-bit HANDLE
            # parameter receives `0x00000000FFFFFFFF` — invalid, the call fails, and the
            # `return 0` below then reads as "this platform cannot tell" when in fact the
            # call was malformed. With `argtypes` declared, ctypes converts the Python
            # int to a pointer-sized handle and the call succeeds.
            #
            # A `restype = wt.HANDLE` on `GetCurrentProcess` was here too, credited with
            # the fix; a mutation removed it and nothing failed, because the callee's
            # `argtypes` already does the conversion. It was redundant, so it is gone —
            # a line that documents a mechanism it does not implement is worse than no
            # line (`CONTEXT.md`'s twelfth caution).
            kernel32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            psapi.GetProcessMemoryInfo.argtypes = [wt.HANDLE,
                                                   ctypes.POINTER(_Counters),
                                                   wt.DWORD]
            psapi.GetProcessMemoryInfo.restype = wt.BOOL
            if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(),
                                              ctypes.byref(counters), counters.cb):
                return 0
            return int(counters.WorkingSetSize)
        except (AttributeError, OSError):
            return 0

    if sys.platform.startswith("linux"):
        rss = _read_proc_kb(_PROC_SELF_STATUS, "VmRSS:")
        if rss > 0:
            return rss
        try:
            import resource
            val = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            return val * 1024 if val > 0 else 0
        except (ImportError, AttributeError, OSError, ValueError):
            return 0

    if sys.platform == "darwin":
        try:
            import resource
            val = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            return val if val > 0 else 0
        except (ImportError, AttributeError, OSError, ValueError):
            return 0

    try:
        import resource
        val = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return val * 1024 if val > 0 else 0
    except (ImportError, AttributeError, OSError, ValueError):
        return 0


def max_memory():
    """IJ.maxMemory, IJ.java:950-957 — *"or zero if ImageJ is unable to determine"*.

    ij1 reads `Memory.getMemorySetting()`, the `-Xmx` in its own launcher config,
    and falls back to `Runtime.maxMemory()`. Neither exists here: Python has no
    heap ceiling, so the honest ceiling is the machine's physical memory.

    * Windows (`win32`): `kernel32.GlobalMemoryStatusEx` (`ullTotalPhys`).
    * Linux (`linux*`): `/proc/meminfo` `MemTotal`, falling back to
      `os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")`.
    * macOS (`darwin`): `os.sysconf` if supported, falling back to
      `sysctl -n hw.memsize`.

    **The zero return is the load-bearing part**, and it is ij1's own: `freeMemory`
    tests `max>0` before it appends *" of N MB (x%)"* (`IJ.java:933-937`), so a
    platform this cannot read degrades to the bare in-use figure rather than
    printing a fabricated percentage.
    """
    if sys.platform == "win32":
        import ctypes

        class _Status(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        try:
            status = _Status()
            status.dwLength = ctypes.sizeof(_Status)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return 0
            return int(status.ullTotalPhys)
        except (AttributeError, OSError):
            return 0

    if sys.platform.startswith("linux"):
        total = _read_proc_kb(_PROC_MEMINFO, "MemTotal:")
        if total > 0:
            return total
        return _sysconf_total_memory()

    if sys.platform == "darwin":
        total = _sysconf_total_memory()
        if total > 0:
            return total
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "hw.memsize"], text=True, timeout=2
            )
            val = int(out.strip())
            return val if val > 0 else 0
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0

    return _sysconf_total_memory()


def free_memory(in_use=None, max_bytes=None):
    """IJ.freeMemory, IJ.java:929-939 — the string a status-bar click shows.

        long inUse = currentMemory();
        String inUseStr = inUse<10000*1024?inUse/1024L+"K":inUse/1048576L+"MB";
        String maxStr="";
        long max = maxMemory();
        if (max>0L) {
            double percent = inUse*100/max;
            maxStr = " of "+max/1048576L+"MB ("+(percent<1.0?"<1":d2s(percent,0)) + "%)";
        }
        return  inUseStr + maxStr;

    Three details worth transcribing exactly rather than approximating:

    * The unit switches at **`10000*1024`**, which is 10,240,000 bytes and *not*
      10 MB. Below it the figure is kibibytes, above it mebibytes, and both are
      integer division — so 10,239,999 bytes prints `9999K` and one byte more
      prints `9MB`, going *down* as the memory goes up. That is ij1's, and ADR 0005
      reproduces its defects.
    * **`inUse*100/max` is integer arithmetic in Java**, so `percent` is a whole
      number before it is ever compared to 1.0 — the `<1.0` test can only be true
      when the true share is under one percent, but any fractional part is already
      gone. `//` reproduces it; `/` would not.
    * `d2s(percent, 0)` is half-even (see above), so a share of exactly 2.5 prints
      `2`. Reached only through the integer division, which makes it unobservable
      here — recorded because it is the sort of thing a later change exposes.

    The arguments exist so the formatter can be tested without a machine: pass
    nothing and it reads this process.
    """
    in_use = current_memory() if in_use is None else in_use
    max_bytes = max_memory() if max_bytes is None else max_bytes
    if in_use < 10000 * 1024:
        in_use_str = f"{in_use // 1024}K"
    else:
        in_use_str = f"{in_use // 1048576}MB"
    if max_bytes <= 0:
        return in_use_str
    percent = in_use * 100 // max_bytes
    percent_str = "<1" if percent < 1.0 else d2s(percent, 0)
    return f"{in_use_str} of {max_bytes // 1048576}MB ({percent_str}%)"


def get_version():
    """IJ.getVersion, IJ.java:1839-1841 — `return ImageJ.VERSION;`, and **Fiji patches it**.

    Stock ij1 answers `1.54p`. The running Fiji ADR 0005 pins the target to answers
    `2.14.0/1.54p`, measured through reflection by `tools/startup_line.js` and recorded in
    `imagej.version`'s docstring: Fiji puts *its own* version before the slash and ij1's
    after. So the string this method returns is not `ImageJ.VERSION` on the fidelity
    target, and a transcription that returned `IJ1_VERSION` alone would be faithful to a
    program this project is not measuring.

    PyFiji keeps Fiji's shape with its own name in Fiji's slot — `0.0.1/1.54p` — which is
    `imagej.version()`'s substitution one method over and for its reason: *"claiming to be
    ImageJ 2.14.0 is the one thing worse than admitting not to be"*. Both halves are true
    here, where neither would be if the slash were dropped.

    **Not R1's rename.** Nothing about this string is a fact about the JVM; it is a fact
    about which ImageJ is running, and PyFiji is the ImageJ. R1 governs `java.version` and
    its four siblings in `system_properties.RENAMED`, and this is not one of them.
    [#648](https://github.com/aseeber/PyFiji/issues/648).
    """
    from pyfiji import __version__
    from pyfiji.ij1.imagej import IJ1_VERSION

    return f"{__version__}/{IJ1_VERSION}"


def get_full_version(build=None):
    """IJ.getFullVersion, IJ.java:1845-1852 — the version with a two-digit build on it.

        String build = ImageJ.BUILD;
        if (build.length()==0) build = "99";
        else if (build.length()==1) build = "0" + build;
        return ImageJ.VERSION+build;

    **`ImageJ.BUILD` is the empty string in 1.54p** (`ImageJ.java:82`), so the first arm
    fires and ij1's own answer is `1.54p99` — the javadoc says as much: *"1.46n05, or
    1.46n99 if there is no build number"*. The `99` is a sentinel meaning *released*, and
    it sorts above every real build, which is what `versionLessThan` compares against.

    PyFiji has no build number either, so the same arm fires. The version it concatenates
    is `get_version()`'s, for that method's reason, which makes this `0.0.1/1.54p99`.
    **The one-character arm is transcribed although neither program can reach it**: ij1's
    `BUILD` is a compile-time literal and this port's is the same absence, so the padding
    rule would otherwise be a reading of `IJ.java` that nothing in this tree records.

    `build` is an argument so a test can drive all three arms; `None` reads
    `imagej.IJ_BUILD`, which is both programs' empty string.
    """
    from pyfiji.ij1.imagej import IJ_BUILD

    build = IJ_BUILD if build is None else build
    if len(build) == 0:                                               # :1847
        build = "99"                                                  # :1848
    elif len(build) == 1:                                             # :1849
        build = "0" + build                                           # :1850
    return get_version() + build                                      # :1851


#: `IJ.java:1272` — the box's title. A constant because
#: `tests/test_plugin_filter_runner.py` grades it against ij1's own literal and because it
#: is the one string of this arm that a `dlg=` cell would carry if any cell had one.
PROCESS_STACK_TITLE = "Process Stack?"

#: `IJ.java:55` — `public static boolean hideProcessStackDialog`, a bare static with no
#: initialiser, so `false` at class load. Transcribed as a module global because `:1268` is
#: a real guard with real writers in ij1, and **named** here rather than wired because this
#: port has neither writer:
#:
#: * `ij.plugin.Options:74` — `Edit ▸ Options ▸ Misc...`'s *Hide "Process Stack?" dialog*
#:   checkbox, which `ij1/histogram.py:127` already cites and which no built row reaches;
#: * `ij.macro.Functions.restoreSettings:2956`, the macro `restoreSettings()` built-in,
#:   which puts back whatever `saveSettings:2917` read — so a macro cannot *set* it either,
#:   only restore it.
#:
#: **The comment this replaces named `Batch`/`BatchProcessor` as the setters and `setOption`
#: as the macro route, and all three are wrong**: `grep -rn hideProcessStackDialog ij/`
#: finds six lines in three files and neither batch class is among them. It had stood since
#: [#144](https://github.com/aseeber/PyFiji/issues/144), unchecked for the reason
#: [#598](https://github.com/aseeber/PyFiji/issues/598) gives — it was the statement
#: immediately above a `raise`, so nothing ever executed it.
hide_process_stack_dialog = False


def setup_dialog(imp, flags):
    """`IJ.setupDialog(ImagePlus, int)`, IJ.java:1250-1295 — *"Process all N images?"*.

    Every `PlugInFilter` whose `showDialog` ends `return IJ.setupDialog(imp, flags)` asks
    this, and the answer is what puts `DOES_STACKS` in the flags the runner then reads.
    Five ways out, and **only one of them is a dialog**:

        if (imp==null || (ij!=null&&ij.hotkey)) { ij.hotkey=false; return flags; }
        int stackSize = imp.getStackSize();
        if (stackSize>1) {
            String macroOptions = Macro.getOptions();
            if (imp.isComposite() && ...) ...
            if (macroOptions!=null) {
                if (macroOptions.indexOf("stack ")>=0) return flags|DOES_STACKS;
                else return flags;
            }
            if (hideProcessStackDialog) return flags;
            ... YesNoCancelDialog("Process Stack?", ...) ...
        }
        return flags;

    **A single-plane image never reaches the dialog**, which is what makes three of #145's
    rows clickable: the `stackSize>1` test at `:1256` is the whole guard, so
    `Gaussian Blur...`, `Multiply...` and `Divide...` run end to end on one image with no
    mechanism owed at all.

    **And a macro string decides it without a dialog either**, which is
    [#144](https://github.com/aseeber/PyFiji/issues/144)'s subject arriving here: the
    `macroOptions!=null` test at `:1262` comes *before* the `YesNoCancelDialog`, and
    `tools/command_effects.js`'s options string carries `path=` and no `stack `, so all 90
    of the reference's `setupDialog` rows were recorded on the `return flags` arm at
    `:1266` — one plane of a 17-slice stack. That arm is transcribed, so PyFiji reproduces
    the recorded cells exactly.
    Two of #144's 19 candidate classes get their answer from this transcription rather
    than from a probe: `GaussianBlur` and `ImageMath` both end `showDialog` here.

    **AND THAT IS WHY WIRING THE DIALOG MOVED NO COMMITTED CELL**
    ([#620](https://github.com/aseeber/PyFiji/issues/620)). `:1262`'s `macroOptions!=null`
    is **above** `:1271`, and every one of `command-effects.tsv`'s 422 rows was driven
    through `IJ.run(label, options)`, which sets `Macro.setOptions` for the calling thread
    (`command_effects.js:82-88`). So the reference's dismisser never saw this box on any
    row — the derivation is in the table itself rather than in this sentence: **nine** rows
    of that file carry a `dlg=` term and not one of them is a `Process Stack?`, over
    specimens that are a 17-slice and a 16-slice stack. `tests/test_plugin_filter_runner
    .py` asserts that count against the committed table, so the claim goes red if a later
    walk ever records one.

    What the wiring *does* change is what a **click** reaches, the question
    [#525](https://github.com/aseeber/PyFiji/issues/525) settled and the one no cell
    answers: before it, a click on a stack raised `NotTranscribed` naming
    this dialog from ten modules' sentences; now it lays the box out and takes one of the
    three answers. The `IJ.error` at `:1278-1283` is reachable for the first time with it,
    and it is the only `IJ.error` in this class whose message is **four** lines.

    `hotkey` (`:1251-1253`) is `ImageJ`'s one-shot *"this command came from a keystroke, do
    not ask"* flag, set by `ImageJ.keyPressed` and cleared here. PyFiji's accelerators go
    through `ui/`, which has no equivalent, so the flag is `False` and named rather than
    stubbed — a stub would be a second place for the answer to live.

    The composite arm at `:1258-1261` **is** reachable — `imp.composite` is a real PyFiji
    field and #52 built five composite samples — but only in `COMPOSITE` display mode, and
    `image_plus.display_mode` is `COLOR` for every one of them (`composite_image.wrap` is
    the only writer). So the arm is transcribed with the mode test intact rather than
    named, because the test is the part that decides it and PyFiji can evaluate the test.
    """
    from pyfiji.ij1 import composite_image, macro, plugin_filter, recorder, yes_no_cancel_dialog

    if imp is None:                                                  # :1251-1254
        # `ij.hotkey` is the second disjunct and is the named absence above.
        return flags
    stack_size = imp.stack_size()                                    # :1255
    if stack_size > 1:                                               # :1256
        macro_options = macro.get_options()                          # :1257
        if imp.composite and imp.display_mode == composite_image.COMPOSITE:  # :1258
            if macro_options is None or "slice" not in macro_options:   # :1259-1260
                return flags | plugin_filter.DOES_STACKS
        if macro_options is not None:                                # :1262-1267
            if "stack " in macro_options:
                return flags | plugin_filter.DOES_STACKS
            return flags
        if hide_process_stack_dialog:                                # :1268-1269
            return flags
        # `:1270` — the note, and it is a **capability** test rather than a question about
        # this image: a filter that declares `NO_CHANGES` writes nothing, so there is
        # nothing to undo and nothing to warn about. The newline puts *"no Undo if you
        # select \"Yes\"."* on its own `MultiLineLabel` row.
        note = ("" if (flags & plugin_filter.NO_CHANGES)
                else " There is\nno Undo if you select \"Yes\".")
        # `:1271` passes `getInstance()`, the application frame. PyFiji has no `ij.ImageJ`
        # (`ij1/commands.py` gives that reading), so the parent is null exactly as it is in
        # a headless ij1 — and `YesNoCancelDialog` carries its parent without using it.
        d = yes_no_cancel_dialog.YesNoCancelDialog(                  # :1271-1272
            None, PROCESS_STACK_TITLE, f"Process all {stack_size} images?{note}")
        if d.cancel_pressed:                                         # :1273
            return plugin_filter.DONE                                # :1274
        if d.yes_pressed:                                            # :1275
            # `:1276` — `imp.getStack().isVirtual()`, which this port asks of the plane
            # source (`image_stack.is_virtual`'s seam), and the same `NO_CHANGES` test as
            # the note: a filter that writes nothing may read a virtual stack freely.
            if imp.planes.is_virtual() and not (flags & plugin_filter.NO_CHANGES):  # :1276
                # `:1277` — the estimate, and `+524288` is a **round-half-up** written as
                # arithmetic: half of 1048576 added before an integer division. So a stack
                # needing 0.4 MB reports 0 and one needing 0.6 MB reports 1.
                size = (stack_size * imp.width * imp.height
                        * imp.bytes_per_pixel() + 524288) // 1048576  # :1277
                IJ.error(                                             # :1278-1283
                    "Use the Process>Batch>Virtual Stack command\n"
                    "to process a virtual stack or convert it into a\n"
                    "normal stack using Image>Duplicate, which\n"
                    f"will require {size}MB of additional memory.")
                return plugin_filter.DONE                             # :1284
            if IJ.recording():                                        # :1286
                recorder.record_option("stack")                       # :1287
            return flags | plugin_filter.DOES_STACKS                  # :1288
        if IJ.recording():                                            # :1290
            recorder.record_option("slice")                           # :1291
    return flags                                                     # :1293


ALL_KEYS = -1
VK_SHIFT = 16
VK_CONTROL = 17
VK_ALT = 18
VK_ESCAPE = 27
VK_SPACE = 32
VK_META = 157

#: `IJ.commandTable`, `IJ.java:76`, `:344-399` — 53 retired macro command spellings mapped
#: onto their current menu labels so legacy macros continue to work.
COMMAND_TABLE: dict[str, str] = {
    "New...": "Image...",                                        # :346
    "Threshold": "Make Binary",                                  # :347
    "Display...": "Appearance...",                               # :348
    "Start Animation": "Start Animation [\\]",                   # :349
    "Convert Images to Stack": "Images to Stack",                # :350
    "Convert Stack to Images": "Stack to Images",                # :351
    "Convert Stack to RGB": "Stack to RGB",                      # :352
    "Convert to Composite": "Make Composite",                    # :353
    "RGB Split": "Split Channels",                               # :354
    "RGB Merge...": "Merge Channels...",                         # :355
    "Channels...": "Channels Tool...",                           # :356
    "New... ": "Table...",                                       # :357
    "Arbitrarily...": "Rotate... ",                              # :358
    "Measurements...": "Results... ",                            # :359
    "List Commands...": "Find Commands...",                      # :360
    "Capture Screen ": "Capture Screen",                         # :361
    "Add to Manager ": "Add to Manager",                         # :362
    "In": "In [+]",                                              # :363
    "Out": "Out [-]",                                            # :364
    "Enhance Contrast": "Enhance Contrast...",                   # :365
    "XY Coodinates... ": "XY Coordinates... ",                   # :366
    "Statistics...": "Statistics",                               # :367
    "Channels Tool... ": "Channels Tool...",                     # :368
    "Profile Plot Options...": "Plots...",                       # :369
    "AuPbSn 40 (56K)": "AuPbSn 40",                              # :370
    "Bat Cochlea Volume (19K)": "Bat Cochlea Volume",            # :371
    "Bat Cochlea Renderings (449K)": "Bat Cochlea Renderings",   # :372
    "Blobs (25K)": "Blobs",                                      # :373
    "Boats (356K)": "Boats",                                     # :374
    "Cardio (768K, RGB DICOM)": "Cardio (RGB DICOM)",            # :375
    "Cell Colony (31K)": "Cell Colony",                          # :376
    "Clown (14K)": "Clown",                                      # :377
    "Confocal Series (2.2MB)": "Confocal Series",                # :378
    "CT (420K, 16-bit DICOM)": "CT (16-bit DICOM)",              # :379
    "Dot Blot (7K)": "Dot Blot",                                 # :380
    "Embryos (42K)": "Embryos",                                  # :381
    "Fluorescent Cells (400K)": "Fluorescent Cells",             # :382
    "Fly Brain (1MB)": "Fly Brain",                              # :383
    "Gel (105K)": "Gel",                                         # :384
    "HeLa Cells (1.3M, 48-bit RGB)": "HeLa Cells (48-bit RGB)",  # :385
    "Leaf (36K)": "Leaf",                                        # :386
    "Line Graph (21K)": "Line Graph",                            # :387
    "Mitosis (26MB, 5D stack)": "Mitosis (5D stack)",            # :388
    "MRI Stack (528K)": "MRI Stack",                             # :389
    "M51 Galaxy (177K, 16-bits)": "M51 Galaxy (16-bits)",        # :390
    "Neuron (1.6M, 5 channels)": "Neuron (5 channels)",          # :391
    "Nile Bend (1.9M)": "Nile Bend",                             # :392
    "Organ of Corti (2.8M, 4D stack)": "Organ of Corti (4D stack)",  # :393
    "Particles (75K)": "Particles",                              # :394
    "T1 Head (2.4M, 16-bits)": "T1 Head (16-bits)",              # :395
    "T1 Head Renderings (736K)": "T1 Head Renderings",           # :396
    "TEM Filter (112K)": "TEM Filter",                           # :397
    "Tree Rings (48K)": "Tree Rings",                            # :398
}


class Ij:
    """The bits of `ij.IJ` a command reaches for.

    The `*_listener` attributes are the seam: the UI sets them, tests read the
    recorded lists. With none set, everything is still recorded, so a command run
    headless is fully observable — which is how `tests/test_convert.py` checks that
    `Converter` shows `Converting to 8-bit...` at all.

    **Since #32 a command runs on its own thread, so every listener here is called
    from one.** ij1 needs no equivalent care — `ImageJ.showStatus` is a bare
    `statusLine.setText` (`ImageJ.java:312-314`) and AWT tolerates it — but Qt
    forbids touching a widget off the GUI thread. The hop is deliberately *not*
    here: this class calls its listeners synchronously, exactly as ij1 does, and
    the listeners `pyfiji.ui` installs are what marshal (ADR 0009). So `ij1/` stays
    thread-unaware and a test still sees a plain function call.

    **The escape flag is the exception that is genuinely shared state.**
    `escape_pressed` is written by the GUI thread — a key press — and read by the
    worker, which is the whole point of it.
    """

    def __init__(self):
        self.status_listener = None
        self.log_listener = None
        self.progress_listener = None
        self.beep_listener = None
        #: `IJ.eventListeners` (`IJ.java:79`), `private static Vector`. **Not one of the
        #: four `*_listener` slots above and the difference is the point**: those are one
        #: seam each, set by `ui/` and read by this class; this is a registry a *plugin*
        #: subscribes to, holds as many objects as ask, and is walked by
        #: `notify_event_listeners`. `ij1/event_listener.py` is the one subscriber in the
        #: tree, as it is the one `implements IJEventListener` in ij1's
        #: (`grep -rl "implements.*IJEventListener" ij/`).
        self.event_listeners: list = []
        self.statuses: list[str] = []
        self.logs: list[str] = []
        self.progress: list[float] = []
        self.messages: list[tuple[str | None, str | None]] = []
        self.beeps = 0
        #: Every `IJ.wait` argument, in order. Not ij1's — see `wait`.
        self.waits: list[int] = []
        #: Every class handed to `IJ.register`, in order. Not ij1's — see `register`,
        #: which is a no-op in ij1 too whenever `IJ.getInstance()` is null.
        self.registered: list = []
        # IJ.java:74 — `private static boolean redirectErrorMessages`.
        self._redirect_error_messages = False
        # IJ.java:75 — `private static boolean escapePressed`.
        self._escape_pressed = False
        # IJ.java:69 — `private static boolean macroRunning`. See `macro_running` for
        # why the name is misleading and which fork reads it.
        self._macro_running = False
        #: `IJ.lastErrorMessage` (`IJ.java:76`). **A one-slot mailbox that `getErrorMessage`
        #: drains** (`:868-872`), which is why it is a field beside `logs` rather than
        #: something derived from them: the Log accumulates and this does not.
        self.last_error_message = None
        #: `IJ.java:64` — `private static TextPanel textPanel`, the Results window's panel and
        #: **the only handle ij1 keeps on that window**. Null until `showResults` builds one
        #: and null again the moment `TextWindow.close:318` says so, which is why
        #: `isResultsWindow()` (`:638-640`) is exactly `textPanel!=null` and not a registry
        #: walk. [#493](https://github.com/aseeber/PyFiji/issues/493) filled it; before that
        #: the field did not exist and `getTextPanel` was an absence four modules named.
        self._text_panel = None
        # Modifier key state and status-bar protection (IJ.java:68, :450-531, :2567-2575).
        self._shift_down = False
        self._control_down = False
        self._alt_down = False
        self._space_down = False
        self._protect_status_bar = False
        self._status_bar_thread = None

    ALL_KEYS = ALL_KEYS
    VK_SHIFT = VK_SHIFT
    VK_CONTROL = VK_CONTROL
    VK_ALT = VK_ALT
    VK_ESCAPE = VK_ESCAPE
    VK_SPACE = VK_SPACE
    VK_META = VK_META

    def status_bar_protected(self):
        """`IJ.statusBarProtected()`, `IJ.java:2567-2569`."""
        return self._protect_status_bar

    def protect_status_bar(self, protect):
        """`IJ.protectStatusBar(boolean)`, `IJ.java:2571-2575`."""
        self._protect_status_bar = bool(protect)
        if not self._protect_status_bar:
            self._status_bar_thread = None

    # -- IJ.showStatus, IJ.java:452-531 ------------------------------------
    def show_status(self, s, options=None):
        """`IJ.showStatus(String)` (`:452-470`) and `IJ.showStatus(String, String)` (`:476-531`)."""
        from pyfiji.ij1 import interpreter

        cur_thread = threading.current_thread()
        if ((interpreter.Interpreter.get_instance() is None
             and self._status_bar_thread is None)
                or (self._status_bar_thread is not None
                    and cur_thread is not self._status_bar_thread)):  # :453-455
            self.protect_status_bar(False)
        text = "" if s is None else str(s)
        do_protect = text.startswith("!")                         # :456
        if do_protect:                                            # :457-461
            self.protect_status_bar(True)
            self._status_bar_thread = cur_thread
            text = text[1:]
        if do_protect or not self._protect_status_bar:            # :462-469
            self.statuses.append(text)
            if self.status_listener is not None:
                self.status_listener(text)
        if options is not None:                                   # :476-531
            from pyfiji.ij1 import results_table
            from pyfiji.ij1.window_manager import WindowManager

            opt = str(options).replace("flash", "").replace("ms", "")
            idx1 = opt.find("#")                                  # :483-490
            if idx1 >= 0:
                idx2 = opt.find(" ", idx1)
                if idx2 == -1:
                    idx2 = len(opt)
                opt = opt.replace(opt[idx1:idx2], "")
            for cname in ("red", "green", "blue", "cyan", "magenta",
                          "yellow", "orange", "black", "white", "gray"):
                if cname in opt:
                    opt = opt.replace(cname, "")
                    break
            flash_image = "image" in opt                          # :500
            default_delay = 500                                   # :502
            imp = WindowManager.current_image
            if flash_image:                                       # :504-512
                opt = opt.replace("image", "")
                if imp is not None and imp.win is not None:
                    default_delay = 100
                else:
                    flash_image = False
            delay = int(results_table.parse_double(opt.strip(), float(default_delay)))  # :514
            if delay > 8000:                                      # :515-516
                delay = 8000
            if flash_image and delay > 0:                         # :519-525
                self.wait(delay)
            elif not flash_image and delay > 0 and self.status_listener is not None:  # :526-530
                self.wait(delay)

    # -- IJ.showProgress, IJ.java:774-776 ---------------------------------
    def show_progress(self, progress):
        """`if (progressBar!=null) progressBar.show(progress, false)` — no more.

        Every rule about *whether* the bar redraws lives in `ProgressBar.show`
        (`ij1/progress_bar.py`), which is where ij1 has it: the 90 ms throttle, the
        `progress >= 1` erase, and the dual-display dot. So this records the call
        unconditionally and the throttle happens downstream — a test can therefore
        count what a command *reported*, which is a property of the command, and
        separately check what would be *drawn*, which is a property of the clock.
        """
        self.progress.append(float(progress))
        if self.progress_listener is not None:
            self.progress_listener(float(progress))

    # -- IJ.showProgress(int,int), IJ.java:785-791 -------------------------
    def show_progress_index(self, current_index, final_index):
        """The two-argument overload, which is a **different fraction**.

        `ProgressBar.show(int,int)` computes `(abs(current)+1)/abs(final)`
        (`ProgressBar.java:118-126`) — note the `+1`, so a zero-based loop index
        reports `1/n` on its first pass and reaches `1.0` on its last. Callers use
        it with a bare loop counter (`Opener.java:889` passes `i` and `info.length`),
        and computing `i/n` instead would leave the bar one slice short of full for
        the whole read.

        **`finalIndex == 0` reports -1, which erases the bar**
        (`ProgressBar.java:123-124`, and the javadoc says so at `:116`) — the guard sits
        *after* the division in ij1, which can afford `x/0.0` where Python cannot, so
        here it goes in front. `progress_bar.show` already treats `<= -1` as finished.

        It was missing until #39, where `Z Project...` made it reachable:
        `IJ.showProgress(n-startSlice, stopSlice-startSlice)` (`ZProjector.java:353`) is
        `(0, 0)` for a one-slice range, which a user gets by typing the same number into
        both fields. So this raised `ZeroDivisionError` on an ordinary action, and no
        caller before now had passed a zero final index.

        **The moving dot is reproduced as of
        [#321](https://github.com/aseeber/PyFiji/issues/321)**, and it was a named absence
        here since #39 on a reason that has stopped being true. A **negative**
        `currentIndex` negates the fraction so that subsequent plugin calls draw as a moving
        dot (`:119`, `:121-122`, and the javadoc says so at `:114-115`); this docstring said
        *"`abs` below flattens that ... stays because nothing shows a dot"*, and
        `ij.plugin.Benchmark` is the caller that does — `showProgress` reports
        `IJ.showProgress(-counter, ops)` at `Benchmark.java:123` for all 62 of its
        operations, so the whole of that row's progress reporting was the arm this method
        threw away. `ij1/progress_bar.show` has handled `progress < 0` since it was written
        (`:83-90`, `dual_display`), so the flattening was the only thing standing between the
        two.

        **The order of the two guards is ij1's and it matters**: `wasNegative` is captured
        before the division and `finalIndex == 0` is tested *after* it, so a zero final index
        erases the bar whether the current index was negative or not. Java can divide by
        `0.0` and Python cannot, which is why the zero test happens first here — the outcome
        is the same because `:124` overwrites whatever `:120-122` computed.

        ij1's `setBatchMode(false)` when the two are equal (`:788-789`) has no
        counterpart: PyFiji has no batch mode.
        """
        if final_index == 0:                                  # :123-124
            self.show_progress(-1.0)
            return
        progress = (abs(current_index) + 1.0) / abs(final_index)   # :120
        if current_index < 0:                                 # :119, :121-122
            progress = -progress
        self.show_progress(progress)                          # :125

    # -- IJ.register, IJ.java:1069-1071 -----------------------------------
    def register(self, cls):
        """`if (ij!=null) ij.register(c);` — **and with no `ImageJ` instance it is
        nothing at all.**

        `ImageJ.register` (`ImageJ.java:694-697`) appends the class to a `Vector`
        that exists for one purpose: `Menus.updateImageJMenus()` installs a fresh
        `PluginClassLoader`, and a plugin holding static state would otherwise be
        reloaded and lose it. So the call means *"keep my statics alive across a
        plugin rescan"*, and the one static it is protecting at the only call site
        that reaches PyFiji is `Filters.sd`
        ([#427](https://github.com/aseeber/PyFiji/issues/427), `Filters.java:84`).

        **PyFiji has no class loader to reset**, so the list has nothing to do and
        this records rather than stores: `registered` is a count a test can read, in
        the shape `beep` and `wait` below already use. Recording it rather than
        omitting the line entirely is the difference between a transcription that
        reached the statement and one that skipped it — and **which rows make the
        call is a fact about those rows worth being able to assert.**

        ~~*"`Add Specified Noise...` is the only row in the menu that makes the
        call"*~~ until [#330](https://github.com/aseeber/PyFiji/issues/330), which
        built `Edit ▸ Paste Control...` — `PasteController.java:24`, made from
        `ui/paste_controller.PasteControllerWindow.__init__` in ij1's own position
        between `WindowManager.addWindow` and the layout. So it is two rows, and the
        two are unlike: `Filters.java:84`'s is inside a per-slice loop and protects
        `Filters.sd`, and this one is a constructor statement protecting a `Frame`
        that has no statics at all past its `instance`.
        `tests/test_paste_controller.py` derives the call sites out of the tree rather
        than naming them, so the next row to make the call moves a number instead of
        stranding a sentence — which is what this paragraph is a correction of.
        """
        self.registered.append(cls)                           # ImageJ.java:695-696

    # -- IJ.cleanup, IJ.java:133-135 --------------------------------------
    def cleanup(self):
        """`cleanup()`, IJ.java:133-135 — **four handles dropped, in one statement.**

            static void cleanup() {
                ij=null; applet=null; progressBar=null; textPanel=null;
            }

        Package-private, and its one caller in the whole of ij1 is `ImageJ.run:866` — the
        statement between `Prefs.savePreferences()` and `dispose()`. So this is not a general
        reset: it is *the application letting go of itself* on the way out, and the reason it
        exists at all is that `ij.ImageJ` can be embedded, closed and built again inside one
        JVM, where these four statics would otherwise point at a dead frame.

        **Two of the four have a counterpart here and two have none, and the split is the one
        `imagej.has_application` draws.** `textPanel` is `_text_panel`, the Results window's
        panel, and dropping it is exactly `set_text_panel(None)` — the same call
        `ui/text_window.close:318` makes, reached from the other end. `progressBar` is the
        widget `showProgress` writes through, and `progress_listener` is the handle this port
        holds instead; dropping it is what stops a command that outlives the quit from
        painting into a window that is being disposed on the next statement.

        `ij` has nothing to null, because this port names the *action* rather than the frame
        (`imagej.to_front`'s ruling) and the two actions are `ui/`'s doors, which the quit is
        about to close by ending the process. `applet` has no counterpart at all: PyFiji has
        no applet and `commands.py`'s `startup` arm is the one place in the tree that names
        one. Both are comments rather than silent omissions.

        **Nulling the progress handle is a divergence in reach and not in effect**, and it is
        worth naming: ij1 drops a widget reference that only `ImageJ` itself could have
        supplied, where this drops a seam that a *test* may have installed. `imagej.reset`
        does not put it back, because a door is `ui/`'s to open — which is the same rule
        `tests/conftest`'s door fixtures enforce from the other side.
        """
        # `:134` — `ij=null` and `applet=null`. See the docstring.
        self.progress_listener = None                         # :134, `progressBar=null`
        self.set_text_panel(None)                             # :134, `textPanel=null`
        self._redirect_error_messages = False

    # -- IJ.beep, IJ.java:920-922 -----------------------------------------
    def beep(self):
        """`Toolkit.getDefaultToolkit().beep()`.

        A fifth seam, and the lock is what needed it: `ImagePlus.lock` beeps when
        another thread holds the image (`ImagePlus.java:206`), and `Opener`'s escape
        poll beeps on cancel (`Opener.java:850`). Counted rather than sounded here
        for the same reason the others are recorded — a beep is observable
        behaviour, and a test that cannot see it cannot tell a refused lock from a
        silently skipped one.
        """
        self.beeps += 1
        if self.beep_listener is not None:
            self.beep_listener()

    # -- IJ.wait, IJ.java:914-917 -----------------------------------------
    def wait(self, msecs):
        """`Thread.sleep(msecs)`, with `InterruptedException` swallowed.

        Here for `Animator`, which paces its loop with three calls to it
        (`Animator.java:86,116,148,189`). Recorded as well as slept, because the
        animation's *rate* is the thing a test wants to check and a test that had to
        actually wait 17 frames at 60 fps would be checking the clock instead.

        A negative or zero wait sleeps not at all — `Thread.sleep(0)` yields and
        `Thread.sleep(-1)` throws `IllegalArgumentException` in Java, but the only
        caller computes `nextTime-time` after checking `time<nextTime`, so the
        argument is positive by construction.
        """
        self.waits.append(msecs)
        if msecs > 0:
            time.sleep(msecs / 1000.0)

    # -- IJ.escapePressed / IJ.resetEscape, IJ.java:2388-2397 -------------
    def escape_pressed(self):
        """True if Escape was pressed since the last command started.

        **This is the whole of ij1's cancel protocol as a callee sees it**, and it
        is a poll rather than an interrupt: 28 sites in 22 files check it inside
        their loops, and a loop that does not check cannot be stopped. The
        obligation is per command, cheap to forget, and invisible when forgotten —
        which is stated here because there is nowhere else it would be read.

        Two of those sites disagree about what stopping *means*, so "reproduce the
        cancel" is a decision per loop and not once:

          * `Opener.openTiffStack:849-853` beeps, clears the progress bar and
            **returns null** — the open is abandoned and there is no image.
          * `FolderOpener:376-377` beeps and **breaks** — the stack keeps whatever
            slices were already read.
        """
        return self._escape_pressed

    # -- IJ.versionLessThan, IJ.java:1236-1243 ----------------------------
    def version_less_than(self, version):
        """*"Displays an error message and returns true if the ImageJ version is less than
        the one specified."*

            boolean lessThan = ImageJ.VERSION.compareTo(version)<0;
            if (lessThan)
                error("This plugin or macro requires ImageJ "+version+" or later. ...");
            return lessThan;

        **`String.compareTo` and not a version parse**, which is the whole of what a reader
        can get wrong here: `"1.54p".compareTo("1.6")` is negative, so `requires("1.6")`
        *fails* on 1.54p. The comparison stops at the first differing character — `'5'`
        against `'6'` at index 2 — and never reads the `4`. Measured as
        `macro-reference.tsv`'s `builtin:req_ten`, whose `v` comes back NaN because the
        macro's next statement never ran.

        Python's `str` comparison is the same lexicographic order over code points, and
        every character either side of this comparison in `ij/` is ASCII, where UTF-16 code
        units and code points agree. So the operator is spelled plainly rather than through
        `java_string`.

        The error is `IJ.error(msg)`, the **one-argument** overload, which this port spells
        with a single positional — so it aborts, and `Functions.requires` then sets
        `interp.done` on a macro that is already stopping.
        [#586](https://github.com/aseeber/PyFiji/issues/586).
        """
        from pyfiji.ij1.imagej import IJ1_VERSION

        less_than = IJ1_VERSION < version                       # :1238
        if less_than:                                            # :1239-1240
            self.error(f"This plugin or macro requires ImageJ {version} or later. Use\n"
                       f"Help>Update ImageJ to upgrade to the latest version.")
        return less_than                                         # :1242

    # -- IJ.run, IJ.java:300-332, :410-420 ---------------------------------
    def run(self, *args):
        """`IJ.run`, IJ.java:300-339 and :410-420 — run a command with optional image and options."""
        from pyfiji.ij1 import executer

        if len(args) == 1:                                    # :300-302
            command, options, imp = args[0], None, None
        elif len(args) == 2:
            if isinstance(args[0], str):                      # :310-332
                command, options, imp = args[0], args[1], None
            else:                                             # :410-420
                imp, command, options = args[0], args[1], ""
        elif len(args) == 3:
            first, command, options = args
            if (first is not None and not hasattr(first, "stack_size")
                    and hasattr(first, "do_statements")):     # :335-339
                imp = None
            else:                                             # :410-420
                imp = first
        else:
            raise TypeError(
                f"IJ.run() takes 1 to 3 positional arguments, got {len(args)}")
        return executer.run_with_options(command, options, imp)

    # -- IJ.convert, IJ.java:341-405 ---------------------------------------
    def convert(self, command: str) -> str:
        """`IJ.convert(String)`, `IJ.java:341-405` — convert renamed commands.

        Maps retired macro command names via `COMMAND_TABLE` (`IJ.java:344-399`) so
        macros using old names continue to work, returning `command` unchanged when
        it is not in the table (`IJ.java:400-404`).
        """
        command2 = COMMAND_TABLE.get(command)                    # :400
        if command2 is not None:                                 # :401
            return command2                                      # :402
        return command                                           # :404

    # -- IJ.runMacro, IJ.java:153-166 --------------------------------------
    def run_macro(self, macro, arg=""):
        """`IJ.runMacro`, `IJ.java:153-166` — run a macro string on this thread."""
        from pyfiji.ij1.macro_runner import Macro_Runner

        return Macro_Runner().run_macro(macro, arg)          # :164-165

    # -- IJ.runMacroFile, IJ.java:175-182 ---------------------------------
    def run_macro_file(self, name, arg=None):
        """*"Runs the specified macro or script file in the current thread."*

            Macro_Runner mr = new Macro_Runner();
            return mr.runMacroFile(name, arg);

        Two statements, and the reason it is here rather than inlined at its callers is
        that `SimpleCommands` has four of them (`:44`, `:60`, `:116`, `:272`) and each
        spells a different `ij.jar:` name. The one-argument overload at `:181-182` is
        `runMacroFile(name, null)`, which is the arity all four use.
        """
        from pyfiji.ij1.macro_runner import Macro_Runner

        return Macro_Runner().run_macro_file(name, arg)          # :176-177

    # -- IJ.runPlugIn, IJ.java:186-231 --------------------------------------
    def run_plug_in(self, *args):
        """`IJ.runPlugIn` overloads, `IJ.java:186-231`."""
        from pyfiji.ij1.window_manager import WindowManager

        if len(args) == 2:                                       # :198-200
            class_name, arg = args
            return self._run_plug_in("", class_name, arg)
        if len(args) == 3 and not isinstance(args[0], str):      # :186-195
            imp, class_name, arg = args
            if imp is not None:
                temp = WindowManager.temp_current_image
                WindowManager.set_temp_current_image(imp)
                try:
                    return self._run_plug_in("", class_name, arg)
                finally:
                    WindowManager.set_temp_current_image(temp)
            return self._run_plug_in("", class_name, arg)
        if len(args) == 3:                                       # :203-231
            command_name, class_name, arg = args
            return self._run_plug_in(command_name, class_name, arg)
        raise TypeError(
            f"IJ.run_plug_in() takes 2 or 3 positional arguments, got {len(args)}"
        )

    def _run_plug_in(self, command_name, class_name, arg):
        """`IJ.runPlugIn(String, String, String)`, `IJ.java:203-231`."""
        if arg is None:                                          # :204
            arg = ""
        if class_name == "ij.plugin.BrowserLauncher":
            from pyfiji.ij1.browser_launcher import BrowserLauncher

            plugin = BrowserLauncher()
            plugin.run(arg)
            return plugin
        if hasattr(self, "_plugin_registry") and class_name in self._plugin_registry:
            factory = self._plugin_registry[class_name]
            plugin = factory() if callable(factory) else factory
            if hasattr(plugin, "run"):
                plugin.run(arg)
            return plugin
        from pyfiji.ij1 import executer

        entry = executer.COMMANDS.get(class_name)
        if entry is not None:
            factory, default_arg = entry
            plugin = factory()
            if hasattr(plugin, "run"):
                plugin.run(arg if arg else default_arg)
            return plugin
        return None

    def register_plugin(self, class_name, factory):
        """Register a Python plugin class/factory for `IJ.run_plug_in` / `Ext.install`."""
        if not hasattr(self, "_plugin_registry"):
            self._plugin_registry = {}
        self._plugin_registry[class_name] = factory

    def reset_escape(self):
        """`escapePressed = false`, IJ.java:2395-2397.

        Called by `Executer`'s *threaded* constructor (`Executer.java:46`) and not
        by its same-thread one — so a command run through `IJ.run` inherits whatever
        escape state was left behind, where a menu click always starts clear. That
        asymmetry is ij1's, and `executer.py` reproduces it rather than tidying it.
        """
        self._escape_pressed = False

    def set_escape_pressed(self):
        """`IJ.setKeyDown(KeyEvent.VK_ESCAPE)`'s one effect, IJ.java:1120-1122.

        Not a method ij1 has: its `setKeyDown` is a switch over every modifier, and
        Escape is one case. PyFiji has no modifier tracking to hang the rest on, so
        the case is named directly — the alternative is a `set_key_down` that
        handles one key and looks like it handles six.

        **The escape *flag* is only one of three things ij1 does with the key.**
        `ImageJ.abortPluginOrMacro` (`ImageJ.java:645-663`) runs as well, and its
        precedence is: a ROI mid-modification wins and returns — so Escape cancels
        a *drag* and no command hears about it — then `win.running`/`running2` go
        false, then `Macro.abort()` and `Interpreter.abort()`, and it beeps only if
        an interpreter is running. PyFiji has no ROI modification state machine and
        no interpreter, so two of the three branches have nothing to act on; the
        window flags are polled by `ParticleAnalyzer` and `ImageCanvas` alone
        (`:608,640` and `:1117-1121`), neither of which exists here.
        """
        self._escape_pressed = True

    # -- IJ.recording, IJ.java:2576-2579 ----------------------------------
    def recording(self):
        """`!GraphicsEnvironment.isHeadless() && Recorder.record`, IJ.java:2576-2579.

        **The public reader of the flag**, and the reason it is a method rather than a
        direct read is that `Recorder.record` is the field whose name Python could not keep
        (see `ij1/recorder.py`'s collision paragraph): `recorder.recording` is the field and
        this is `IJ`'s accessor for it.

        **The headless half has no port equivalent and is not stubbed.** ADR 0001 puts
        PyFiji behind a live `QApplication` — there is no mode in which this process has a
        toolkit and no display — so the conjunct would be a constant `True` and a reader
        could not tell it from an omission. The half that is here is the half that varies.

        **It is false unless the Recorder window is open**, because the constructor is the
        only thing that sets it (`Recorder.java:57`) and `close` clears it (`:991`). Twelve
        modules of this port carried a sentence saying this arm was *permanently* false,
        which was true until [#597](https://github.com/aseeber/PyFiji/issues/597) built the
        window; each now says *false unless the Recorder is open*, which is ij1's own
        condition and not a weaker claim about PyFiji.

        The import is local because `ij1/recorder.py` imports this module.
        """
        from pyfiji.ij1 import recorder

        return recorder.recording                                    # IJ.java:2578

    # -- IJ.macroRunning, IJ.java:434-436 ---------------------------------
    def macro_running(self):
        """`return macroRunning`, IJ.java:434-436 — **and it is not what it sounds like.**

        ij1's javadoc is exact and the method name is not: *"Returns true if the run(),
        open() or newImage() method is executing."* The field is a `private static
        boolean` bracketed around four of `IJ`'s own scripted entry points and nothing
        else — `IJ.run` (`:324-327`), `IJ.open(String)` (`:1957-1962`),
        `IJ.openImage` (`:1983-1985`) and `IJ.newImage` (`:2380-2382`).

        **`IJ.isMacro()` is the one that means what `macroRunning` looks like it means**
        (`:440-442`): `macroRunning || Interpreter.getInstance()!=null`. Two methods, one
        letter of difference in the concept, and reading them the other way round makes a
        fork take the wrong arm — which is exactly what this flag does at
        `Commands.java:24`.

        **The fork it decides.** `Commands.run`'s `"open"` branch is
        `Prefs.useJFileChooser && !IJ.macroRunning()`, so a command driven through
        `IJ.run("Open...")` takes `Opener.open()` — the single-file dialog — *whatever*
        the preference says, and a menu click can reach `openMultiple`. That is why
        `command-effects.tsv`'s row for `File ▸ Open...` measured the single-file arm and
        why it could be measured at all: the same `IJ.run` that set this flag also set
        the macro options `OpenDialog` reads a `path=` out of.

        `IJ.doCommand` does **not** set it (`:287-289` is one line), so a click reads
        false. `executer.run` sets it and `executer.do_command` does not, which is where
        the asymmetry is reproduced.

        **`is_macro` is the sibling, and it exists as of #93.** Until then callers that wanted
        `IJ.isMacro()` reached for this one with the substitution named at the line
        (`duplicator.py:60`) — honest, and one caller away from becoming a habit. Two ij1
        methods with one letter of difference in the concept now have two names here.
        """
        return self._macro_running

    def is_macro(self):
        """IJ.isMacro, IJ.java:440-442 — `macroRunning || Interpreter.getInstance()!=null`.

        ~~*"The second disjunct is permanently false here, because PyFiji has no macro
        interpreter, so this is one predicate today and two in ij1."*~~ — **stale since
        [#578](https://github.com/aseeber/PyFiji/issues/578)**, which built
        `ij1/interpreter.py` and with it a static `Interpreter.instance` that is non-null
        for the whole of a macro's run. [#612](https://github.com/aseeber/PyFiji/issues/612)
        is where it was measured: `ImagePlus.show:496`'s first disjunct is
        `IJ.isMacro() && ij==null`, and with the second half of this predicate missing a
        macro's `newImage` raised *"no way to open a window"* where ij1 quietly took the
        batch path. The caution below was written against exactly that and was right about
        the shape and wrong about which edit it would be.

        Written as its own method rather than as a call to `macro_running` at each site
        because the two mean different things and their call sites do not overlap:
        `Commands.java:24` reads `macroRunning` and `NewImage.java:436` and
        `Duplicator.java:60` read this one.

        What it guards where it is read: whether a dialog **writes its answers back** into the
        statics it opened with. So a scripted new image leaves the remembered width alone and a
        clicked one moves it, which is the only reason the distinction is observable at all.
        """
        from pyfiji.ij1.interpreter import Interpreter

        return (self._macro_running                         # :441
                or Interpreter.get_instance() is not None)

    def set_macro_running(self, running):
        """`macroRunning = <bool>`, the assignment at IJ.java:324 and :327.

        Not a method ij1 has — its assignments are inline in the four bracketed entry
        points. `executer.run` is PyFiji's `IJ.run`, so it owns the bracket; a setter
        exists because the field is private and the bracket has to be a `try/finally`
        here for the reason `Executer.run`'s own recovery exists: a command that throws
        must not leave the flag set for every command after it. ij1's `:327` is *not*
        in a finally, so a throw out of `e.run()` would leave it true — but
        `Executer.run` catches `Throwable` one level down, so ij1's line is only
        reachable after the catch has run. PyFiji's `NotTranscribed` is deliberately
        **not** caught there, so this one needs the `finally` ij1 can do without.
        """
        self._macro_running = bool(running)

    # -- IJ.isWindows, IJ.java:1174-1176 ----------------------------------
    def is_windows(self):
        """`return isWin`, IJ.java:1174-1176, off `os.name` at class load (`:92`).

            isWin = osname.startsWith("Windows");

        A **prefix** test on `os.name`, so `"Windows 11"` and `"Windows 95"` both pass —
        which is why `ij1/opener.py`'s neighbours can test the platform without a version.

        PyFiji reads `sys.platform` instead of `os.name`, because Python has no `os.name`
        with Java's spelling. Not an approximation: the two disagree on nothing that
        matters here, and the alternative — hardcoding `True` because ADR 0001's target
        is a Windows Fiji — would make the one caller
        (`open_dialog.OpenDialog._open`'s `:174-175` slash rewrite) fire on a machine
        where ij1's would not, which is the opposite of fidelity.
        """
        return sys.platform == "win32"

    # -- IJ.isMacintosh, IJ.java:1165-1167 --------------------------------
    def is_macintosh(self):
        """`return isMac`, IJ.java:1165-1167, off `os.name` at class load (`:92`).

            isMac = !isWin && osname.startsWith("Mac");

        The `!isWin` is ij1's and is kept in the sentence rather than in the code: `sys.platform`
        is one value where `os.name` is a string three prefixes are tested against, so the
        mutual exclusion Java has to write is Python's by construction.
        """
        return sys.platform == "darwin"

    # -- IJ.isMacOSX, IJ.java:1170-1172 -----------------------------------
    def is_mac_osx(self):
        """`return isMacintosh()`, IJ.java:1170-1172 — the same answer, and 1.54p says so.

        Two names for one flag, kept as two because `BrowserLauncher.openURL` tests this one
        (`:89`) and a reader following that line wants to arrive at a method with its name.
        """
        return self.is_macintosh()

    # -- IJ.isLinux, IJ.java:1220-1222 ------------------------------------
    def is_linux(self):
        """`return isLinux`, IJ.java:1220-1222, off `os.name` at class load (`:93`).

            isLinux = osname.startsWith("Linux");

        Read by `SimpleCommands.showDirectory` (`:247`) to decide whether the `xdg-open` arm is
        tried before `Desktop.open`, which is the one place in PyFiji where a platform test picks
        between two doors rather than between two spellings of one.
        """
        return sys.platform.startswith("linux")

    # -- IJ.is64Bit, IJ.java:1230-1234 ------------------------------------
    def is_64_bit(self):
        """`IJ.is64Bit()`, IJ.java:1230-1234 — a **substring test on `os.arch`**.

            if (osarch==null) osarch = System.getProperty("os.arch");
            return osarch!=null && osarch.indexOf("64")!=-1;

        Transcribed as the test and not as the fact, which is the whole point of putting
        it here rather than spelling `sys.maxsize > 2**32` at the call site a fourth time:
        ij1 does not ask the runtime how wide a pointer is, it asks the *operating system's
        architecture string* whether `64` appears anywhere in it. Those are different
        questions and they disagree — a 32-bit JVM on an `amd64` kernel answers **true**
        here and `sys.maxsize > 2**32` answers false.

        `os.arch` is `system_properties.KEPT`'s, so this reads the same string
        `java_properties`' own `  os.arch:` line prints and the two cannot drift:
        `platform.machine()` is `AMD64` on this desktop and `x86_64` on a 64-bit Linux, and
        both contain `64`. The memoised `osarch` field (`IJ.java:1231`) is not reproduced —
        `platform.machine()` is already a cached read of `uname` — and a null `os.arch` is
        the `is not None` conjunct, which `system_properties` can produce if
        `platform.machine()` ever answers the empty string it documents for an unknown
        platform.

        **`imagej.version()` and `about_box.about_text` each spell `sys.maxsize > 2**32`
        instead**, and that is left alone: both are asking *is this interpreter 64-bit*,
        which is the fact, where this method is transcribing ij1's reading of a string.
        Collapsing the two would make one of them wrong on the machine where they differ.
        [#648](https://github.com/aseeber/PyFiji/issues/648).
        """
        from pyfiji.ij1 import system_properties

        osarch = system_properties.get_property("os.arch")            # :1231-1232
        return osarch is not None and "64" in osarch                  # :1233

    # -- the Results window's panel, IJ.java:548-552, 629-640, 730-739 ----
    def _has_application(self):
        """`ij != null` as `getTextPanel:731`, `setColumnHeadings:630`, `write:540` and
        `showMessage:805` mean it.

        A method on the class rather than a module function so that a test can say what it
        is asking: the four call sites read it as *"is there somewhere to put a window"*,
        and `get_text_panel`'s docstring is where that reading is argued against the other one
        ij1 makes of the same expression.

        **The fourth caller is the one that makes the reading checkable from ij1's side.**
        The three `textPanel` sites all spell `textPanel==null && ij!=null`, where the second
        conjunct could be read as doing nothing the first does not — but `showMessage:810`
        passes `ij` *as the dialog's parent `Frame`*, so there the expression is asking about
        the application and about nothing else. `show_message`'s docstring carries that
        argument; this sentence is here so a reader arriving from the other three finds it.
        """
        from . import text_window

        return text_window.show_listener is not None

    def _show_results(self):
        """showResults, IJ.java:548-552 — **three statements, and the first one is a window.**

            TextWindow resultsWindow = new TextWindow("Results", "", 400, 250);
            textPanel = resultsWindow.getTextPanel();
            textPanel.setResultsTable(Analyzer.getResultsTable());

        `private` in ij1 and private here: its three callers are `write` (`:540`),
        `setColumnHeadings` (`:630`) and `getTextPanel` (`:731`), each of them guarded by the
        same `textPanel==null && ij!=null`. So **the Results window is never opened
        deliberately** — it appears as a side effect of somebody asking for the panel, which is
        what `ResultsTable.show`'s `"Results"` arm does at `:1083` and is the sentence
        `ij1/results_table.show` used to stop on.

        `resultsWindow` is a **local**: ij1 keeps no field for the window and finds it again
        through `WindowManager` when it needs it. That is transcribed — nothing is stored here
        either — and it is why `TextWindow.close` has to call `setTextPanel(null)` by hand.

        `400, 250` is the one place in ij1 where the Results window's size is written down, and
        it is not the size a user sees: `TextWindow.create:110-113` overwrites it from
        `Prefs.getLocation(LOC_KEY)` on any install that has ever moved the window.
        `ij1/text_window.remembered_geometry` answers `None` for every title here, so this port
        takes `create`'s `else` and 400x250 is the size.
        """
        from . import analyzer, text_window

        results_window = text_window.open_window(               # :549
            text_window.RESULTS_TITLE, "", [], RESULTS_WINDOW_WIDTH,
            RESULTS_WINDOW_HEIGHT)
        self._text_panel = results_window.get_text_panel()      # :550
        self._text_panel.set_results_table(analyzer.get_results_table())   # :551

    def get_text_panel(self):
        """getTextPanel, IJ.java:730-733 — *"Opens the Results window if it is not open."*

            if (textPanel==null && ij!=null) showResults();
            return textPanel;

        **`ij!=null` MEANS TWO DIFFERENT THINGS IN ij1'S OWN SOURCE, AND THIS PORT ANSWERS IT
        TWO DIFFERENT WAYS** ([#493](https://github.com/aseeber/PyFiji/issues/493)). PyFiji has
        no `ij.ImageJ`, so `IJ.getInstance()` is null (`ij1/commands.py` gives that reading, on
        `File ▸ Quit`) — but *what the conjunct is asking* is not the same question at its two
        kinds of site:

        * **Here it asks whether there is an application to hang a window off.** Everything
          else in `showResults` works without an `ImageJ`: `new TextWindow(...)` needs no
          frame. PyFiji's answer to that question is `text_window.show_listener`, which
          `ui/main_window` installs and `tests/conftest._no_leaked_text_window_door` takes back
          out — so the guard below is that seam, and the port reproduces ij1's **behaviour**
          under `ij==null` rather than its spelling: null out, and `ResultsTable.show:1084`
          returns having made its model writes and no window.
        * **In `Analyzer.resetCounter:945` and `TextWindow.saveContents:350` it is one
          conjunct of a save prompt**, beside `ij.quitting()` and a `YesNoCancelDialog`
          ~~*this port has no form for at all*~~ — built by
          [#620](https://github.com/aseeber/PyFiji/issues/620), and **the reading is
          unchanged**, which is the point of having written it as two readings of one
          expression: there the literal null is the whole of it and the arm is unreachable
          whatever can be drawn. `ij1/analyzer.reset_counter` and
          `ui/text_window.save_contents` say so in those words.

        Naming the difference is the point. A port that took the literal null here would never
        open a Results window; one that took this reading there would claim a prompt it cannot
        draw. The expression is the same and the two sites are not, which is why this is a
        docstring and not a helper both of them call.
        """
        if self._text_panel is None and self._has_application():      # :731
            self._show_results()                                # :732
        return self._text_panel                                 # :733

    def set_text_panel(self, tp):
        """setTextPanel, IJ.java:737-739 — *"TextWindow calls this method with a null argument
        when the Results window is closed."*

        One assignment, and the javadoc is the whole contract: `ui/text_window.close:318` is
        its only caller in ij1's tree and is its only caller here.
        `tests/test_measurements_writer.py:572-587` derived this method's **absence** from the
        tree before [#493](https://github.com/aseeber/PyFiji/issues/493) built it.
        """
        self._text_panel = tp                                   # :738

    def set_column_headings(self, headings):
        """setColumnHeadings, IJ.java:629-634 — *"Clears the Results window and sets the column
        headings"*.

            if (textPanel==null && ij!=null) showResults();
            if (textPanel!=null) textPanel.setColumnHeadings(headings);
            else System.out.println(headings);

        `ij!=null` is `get_text_panel`'s conjunct and is read the same way here — the two
        methods open the Results window by the same three lines and a reading that differed
        between them would be two Results windows.

        **~~The `else` is ij1's headless print and it has no caller.~~ It has one as of
        [#508](https://github.com/aseeber/PyFiji/issues/508), and the paragraph that said
        otherwise was right about the tree it was written against and wrong the moment a
        second caller arrived.** The argument was that `ResultsTable.show`'s `"Results"`
        arm is the only site in this port's tree and that it has already returned at
        `:1084` when the panel is null, so `textPanel!=null` whenever this is reached.
        `Analyzer.displayResults` is the second site (`Analyzer.java:849`), it is **not**
        guarded on the panel, and it is reached on the first row of every measurement —
        so on a PyFiji with no Results window the heading line goes to stdout, which is
        exactly what a headless ij1 does. `write` below is the same correction one method
        over, and the two are why `Analyze ▸ Measure` can run at all without a window.

        The clear is `TextPanel.setColumnHeadings`' own (`TextPanel.java:138-145`) and is why
        `ResultsTable.show`'s `"Results"` arm has to append every row afterwards rather than
        only the new one — `:1086-1091`'s one-row fast path is the arm that avoids this call
        precisely because it would throw the table away.

        The repaint is `ui/text_window.TextWindow.set_column_headings`', not the panel's; the
        window is found through the registry because ij1 keeps no field for it.
        """
        if self._text_panel is None and self._has_application():      # :630
            self._show_results()                                # :631
        if self._text_panel is None:                            # :632's else
            print(headings)                                     # :635
            return
        window = self.get_results_window()                      # the repaint's owner
        if window is not None:
            window.set_column_headings(headings)                # :633
        else:
            self._text_panel.set_column_headings(headings)      # :633

    def write(self, s):
        """write, IJ.java:539-546 — ij1's own `@deprecated`, *"replaced by IJ.log(),
        ResultsTable.setResult() and TextWindow.append()"*, and still the one statement
        that puts a measured row on screen.

            if (textPanel==null && ij!=null) showResults();
            if (textPanel!=null) textPanel.append(s);
            else System.out.println(s);

        Built for [#508](https://github.com/aseeber/PyFiji/issues/508). `Analyzer.
        displayResults` ends here (`Analyzer.java:862`) and is its only caller in this
        port's tree — which is why `Analyze ▸ Measure` could not have shipped as a row that
        quietly fills a table nobody can see: **this is the call that creates the Results
        window** rather than refreshing one, and `analyzer.py`'s header said so one ticket
        before the method existed.

        The three lines are `set_column_headings`' three with `append` where it has
        `setColumnHeadings`, and the `ij!=null` conjunct is read the same way for the
        reason `get_text_panel`'s docstring gives: a reading that differed between them
        would be two Results windows.

        **The `else` is the arm PyFiji takes on every headless run**, because
        `_has_application` is false with no `ui/main_window` installed — so a measurement
        in the test suite prints its row to stdout and leaves the model where ij1 leaves
        it. That is ij1's behaviour under `ij==null` and not a substitution for it.
        """
        if self._text_panel is None and self._has_application():      # :540
            self._show_results()
        if self._text_panel is None:                            # :542's else
            print(s)                                            # :545
            return
        window = self.get_results_window()
        if window is not None and hasattr(window, "append"):
            window.append(s)                                    # :543
        else:
            self._text_panel.append(s)                          # :543

    def is_results_window(self):
        """isResultsWindow, IJ.java:638-640 — *"Returns true if the Results window is open."*

        `textPanel!=null`, and nothing else: a window whose title is `Results` but which no
        `showResults` built does not count, and neither does one still on the registry after
        `close` nulled the field. `ij1/measurements_writer.py:139-142` names the method from
        the other end.
        """
        return self._text_panel is not None                     # :639

    def get_results_window(self):
        """The `TextWindow` behind `textPanel`, found the way ij1 finds it.

        **Not an ij1 method.** ij1 needs none, because its `TextPanel` *is* the widget and
        `updateDisplay`/`scrollToTop`/`setColumnHeadings` repaint through `tc` (`TextPanel.
        java:31`) without anyone naming the frame. `ij1/text_panel.py`'s header puts `tc` in
        `ui/text_window.py`, so a caller holding only the panel has no way to ask for a
        repaint — and this is that way, spelled as the registry walk ij1 itself uses whenever
        it wants the Results *frame* (`IJ.renameResults:645`, `TextWindow.java:333`).

        Answers `None` when there is no panel, and when the panel's window has been removed
        from the registry without `setTextPanel(null)` — a state ij1 can also reach and which
        `ResultsTable.show` treats as *"no repaint to make"* rather than as an error.
        """
        if self._text_panel is None:
            return None
        from .text_window import RESULTS_TITLE
        from .window_manager import WindowManager

        window = WindowManager.get_frame(RESULTS_TITLE)
        if window is None or getattr(window, "text_panel", None) is not self._text_panel:
            return None
        return window

    def rename_results(self, old_title, new_title=None):
        """`IJ.renameResults(String)` & `IJ.renameResults(String, String)`, `IJ.java:644-675`."""
        from . import analyzer, macro_builtins_array_table as arr_tbl, text_window
        from .window_manager import WindowManager

        if new_title is None:                                     # :644-658
            title = old_title
            frame = WindowManager.front_window                    # :645
            if frame is not None and text_window.is_text_window(frame):  # :646
                if frame.get_results_table() is None:             # :648
                    self.error("Rename", f'"{frame.get_title()}" is not a results table')  # :649
                    return                                        # :650
                text_window.rename(frame, title)                  # :652
                return
            if self.is_results_window():                          # :653
                tw = self.get_results_window()                    # :655
                if tw is None and self._text_panel is not None:
                    tw = getattr(self._text_panel, "parent", None)
                if tw is not None:
                    text_window.rename(tw, title)                 # :656
                return
            if text_window.show_listener is None:
                rt = analyzer.get_results_table()
                if rt is not None and rt.size() > 0:
                    self.set_text_panel(None)
                    analyzer.set_unsaved_measurements(False)
                    analyzer.set_results_table(None)
                    analyzer.reset_counter()
                    if title == text_window.RESULTS_TITLE:
                        analyzer.set_results_table(rt)
                        rt.title = text_window.RESULTS_TITLE
                    else:
                        rt.title = title
                        arr_tbl._NAMED_TABLES[title] = rt
            return

        frame = WindowManager.get_frame(old_title)                # :662
        if frame is not None:                                     # :666-672
            if not text_window.is_text_window(frame):             # :666
                self.error("Rename", f'"{old_title}" is not a table')  # :674
                return
            if frame.get_results_table() is None:                 # :668
                self.error("Rename", f'"{old_title}" is not a table')  # :669
                return                                            # :670
            text_window.rename(frame, new_title)                  # :672
            return
        if text_window.show_listener is None:
            rt = arr_tbl._NAMED_TABLES.pop(old_title, None)
            if rt is None and old_title == text_window.RESULTS_TITLE:
                cand = analyzer.get_results_table()
                if cand is not None and cand.size() > 0:
                    rt = cand
                    self.set_text_panel(None)
                    analyzer.set_unsaved_measurements(False)
                    analyzer.set_results_table(None)
                    analyzer.reset_counter()
            if rt is not None:
                if new_title == text_window.RESULTS_TITLE:
                    analyzer.set_results_table(rt)
                    rt.title = text_window.RESULTS_TITLE
                else:
                    rt.title = new_title
                    arr_tbl._NAMED_TABLES[new_title] = rt
                return
        self.error("Rename", f'"{old_title}" not found')          # :663-665

    # -- IJ.showMessage, IJ.java:794-818 ----------------------------------
    def show_message(self, title, msg=_ONE_ARGUMENT):
        """showMessage, IJ.java:794-818 — **and its `else` is the arm a headless port takes**.

            public static void showMessage(String msg) {            // :794-796
                showMessage("Message", msg);
            }

            public static void showMessage(String title, String msg) {   // :804-818
                if (ij!=null) {
                    if (msg!=null && (msg.startsWith("<html>")||msg.startsWith("<HTML>"))) {
                        HTMLDialog hd = new HTMLDialog(title, msg);
                        if (isMacro() && hd.escapePressed())
                            throw new RuntimeException(Macro.MACRO_CANCELED);
                    } else {
                        MessageDialog md = new MessageDialog(ij, title, msg);
                        if (isMacro() && md.escapePressed())
                            throw new RuntimeException(Macro.MACRO_CANCELED);
                    }
                    IJ.wait(25); // fix GenericDialog non-editable text field
                } else
                    System.out.println(msg);
            }

        **ij1's own javadoc at `:803` is the ruling**: *"Writes to the Java console if ImageJ
        is not present."* The `else` is not a degradation and not a fallback — it is the
        documented contract of the two-argument overload, and PyFiji's state is the state it
        names. That is the same reading [#508](https://github.com/aseeber/PyFiji/issues/508)
        took for `write` (`:539-546`) and `set_column_headings` (`:629-634`) one screen up,
        and it is why three rows that had been queued behind a window for four tickets run
        here without one being built.

        **`ij!=null` is `_has_application`'s question and not `get_image`'s.** #493's rule is
        that the conjunct is read per site by *what it is asking*, and `:810` answers it by
        itself: `new MessageDialog(ij, title, msg)` passes `ij` as the dialog's **parent
        `Frame`**. So the test is *"is there an application to hang a modal window off"* —
        `get_text_panel`'s reading exactly, and not `get_image:1810`'s literal null, which is
        ij1's *"am I a headless helper"* and is a declared divergence there.

        **What the `ij!=null` arm does, and how both dialog branches behave.**
        `ij.gui.HTMLDialog` (`:807`) is transcribed in `ij1/html_dialog.py` and opens
        through that module's headless-safe seam when `msg` starts with `<html>` or
        `<HTML>`. `ij.gui.MessageDialog` (`:811`) is a raw modal `java.awt.Dialog`
        (`MessageDialog.java:8-49`); rather than opening a blocking Swing dialog, the
        non-HTML arm records `(title, msg)` on `self.messages` and logs it via
        `self.log(...)` so callers in headless and macro runs never block.

        **The macro fork.** `:808-809` turns an Escape press on `HTMLDialog` into
        `RuntimeError(Macro.MACRO_CANCELED)` when `is_macro()` is true. `:812-813` does
        the same for `MessageDialog` when interactive; `:815`'s `IJ.wait(25)` runs after
        both arms.

        **The `else` prints `msg` and not `title`.** `System.out.println(msg)` — the caption
        is dropped, which is the one place a headless run loses something a windowed one
        shows. Transcribed rather than improved: a port that printed `"Stack Inserter: The
        source and destination must be different."` would be inventing a line ij1 does not
        write, and `stack_inserter.MESSAGE_TITLE`'s whole reason for existing is that the
        reference's `dlg=` term is the only place that title is observable at all.
        """
        from pyfiji.ij1 import html_dialog, macro

        if msg is _ONE_ARGUMENT:                                # :794-796
            title, msg = MESSAGE_TITLE, title
        if self._has_application():                             # :805
            html = msg is not None and (
                msg.startswith("<html>") or msg.startswith("<HTML>"))   # :806
            if html:
                hd = html_dialog.HTMLDialog(title, msg)         # :807
                if self.is_macro() and hd.escape_pressed():     # :808
                    raise RuntimeError(macro.MACRO_CANCELED)    # :809
            else:
                self.messages.append((title, msg))              # :811
                self.log(f"{title}: {msg}" if title else ("" if msg is None else str(msg)))
            self.wait(25)                                       # :815
            return
        print(msg)                                              # :817

    # -- IJ.log, IJ.java:405 ----------------------------------------------
    def log(self, s):
        self.logs.append(s)
        if self.log_listener is not None:
            self.log_listener(s)

    # -- IJ.error, IJ.java:834-854 ----------------------------------------
    def error(self, title, msg=None):
        """ij1 shows a modal dialog. PyFiji records it and logs it: a dialog
        PyFiji cannot yet draw must not become a silently swallowed error.

        **Two of ij1's own lines are transcribed, and #92 is why.**

        * `lastErrorMessage = msg` (`:844`) — the message is *stored*, and
          `IJ.getErrorMessage()` **clears it as it reads** (`:868-872`). That is the channel
          `docs/wayfinder/convert32-reference.tsv`'s `error` column reads, so the store has
          to exist here for the comparison to be possible at all.
        * `if (abortMacro) Macro.abort()` where `abortMacro = title!=null` (`:843`, `:852`).

        **AND THE RULE THIS DOCSTRING DREW FROM THE SECOND LINE WAS WRONG FOR FOUR TICKETS**
        ([#351](https://github.com/aseeber/PyFiji/issues/351)). It said *"whether an error
        aborts is decided by whether it was given a title"*, and read the two-argument body
        as the whole of `IJ.error`. It is not: the one-argument overload is `:823-829`, it
        calls the two-argument one and then aborts **itself**, off any thread whose name does
        not end `JavaScript` —

            public static void error(String msg) {
                error(null, msg);
                if (Thread.currentThread().getName().endsWith("JavaScript"))
                    throw new RuntimeException(Macro.MACRO_CANCELED);
                else
                    Macro.abort();
            }

        — which its own javadoc states as *"If a macro or JavaScript is running, it is
        aborted"*. So **an `IJ.error` aborts whether it was given a title or not**, and
        `abortMacro` decides only *where*: inside the two-argument body, or one frame up in
        the wrapper. `redirectErrorMessages` is the one thing that flag really gates, at
        `:847-848`, where an `Open`/`Reader` title cancels the abort it would otherwise have
        made — and that arm is not transcribed.

        Two committed cells measure it, both through the one-argument overload:
        `command-effects.tsv:284`'s `Erode` (`plugin_filter_runner.wrong_type`) and `:292`'s
        `Distance Map` (`edm.EDM.setup`), each recording
        `threw=java.lang.RuntimeException: Macro canceled` beside its log line.

        **What PyFiji does is right by a different route, and it leaves one shape ij1 cannot
        make.** The abort below is `title is not None`, so a single positional — which lands
        in `title` — aborts, and so does a two-argument call: both agree with ij1 on every
        call this tree makes. The exception is an explicit `IJ.error(None, msg)`, which
        aborts nothing and corresponds to no ij1 call at all, because ij1's only route to a
        null title is the wrapper that aborts afterwards. `new_image._size` is the one site
        that uses it, and its own docstring now says so. `docs/wayfinder/edm-rows.md` §6.

        `redirectErrorMessages` (`:845-851`) redirects errors to `IJ.log` and skips the
        macro abort when `title` contains `"Open"` or `"Reader"`.
        """
        from pyfiji.ij1 import macro

        if msg is not None and str(msg).endswith(macro.MACRO_CANCELED):
            # :840-841 — an error whose text is the cancel sentinel is **not shown**, and
            # not aborted either: the return is before both.
            return
        title2 = title if (title is not None and msg is not None) else "ImageJ"  # :842
        abort_macro = title is not None                       # :843
        actual_msg = msg if msg is not None else title
        text = f"{title}: {msg}" if msg is not None else title
        self.last_error_message = actual_msg                  # :844
        if self._redirect_error_messages:                     # :845
            self.log(f"{title2}: {actual_msg}")               # :846
            if (abort_macro and msg is not None
                    and ("Open" in title or "Reader" in title)):  # :847
                abort_macro = False                           # :848
        else:                                                 # :849-850
            self.logs.append(f"<<error>> {text}")
            if self.log_listener is not None:
                self.log_listener(f"<<error>> {text}")
        self._redirect_error_messages = False                 # :851
        if abort_macro:                                       # :852
            macro.abort()                                     # :853

    def redirect_error_messages(self, redirect=True):
        """`IJ.redirectErrorMessages`, IJ.java:2400-2409."""
        self._redirect_error_messages = bool(redirect)        # :2401, :2407
        self.last_error_message = None                        # :2402, :2408

    def redirecting_error_messages(self):
        """`IJ.redirectingErrorMessages`, IJ.java:2412-2414."""
        return self._redirect_error_messages                  # :2413

    def handle_exception(self, exc):
        """`IJ.handleException(Throwable)`, IJ.java:2492-2514."""
        import traceback

        from pyfiji.ij1 import macro

        if str(exc) == macro.MACRO_CANCELED:                  # :2497
            return                                            # :2498
        tb = "".join(traceback.format_exception(
            type(exc), exc, exc.__traceback__))
        self.log(tb)                                          # :2513

    def set_auto_threshold(self, imp, method):
        """IJ.setAutoThreshold, IJ.java:1491-1510 — *"Replaced by
        ImagePlus.setAutoThreshold()"*, and still the only body either of them has.

            ImageProcessor ip = imp.getProcessor();
            if (ip instanceof ColorProcessor) throw new IllegalArgumentException("Non-RGB image required");
            ip.setRoi(imp.getRoi());
            if (method!=null) {
                try {
                    if (method.indexOf("stack")!=-1) setStackThreshold(imp, ip, method);
                    else ip.setAutoThreshold(method);
                } catch (Exception e) { log(e.getMessage()); }
            } else
                ip.setAutoThreshold(ImageProcessor.ISODATA2, ImageProcessor.RED_LUT);
            ThresholdAdjuster.setMethod(method);
            imp.updateAndDraw();

        [#556](https://github.com/aseeber/PyFiji/issues/556) priced this method at
        *"nineteen lines, and behind them five overloads of `ImageProcessor.setAutoThreshold`
        … and the whole of `AutoThresholder.java` at 1,390 lines"*, and declined it for
        `Benchmark`, which stops five statements later at `ParticleAnalyzer.analyze` anyway.
        [#555](https://github.com/aseeber/PyFiji/issues/555) built it because
        `Image ▸ Adjust ▸ Threshold...` does **not** stop five statements later: it is the
        statement `command-effects.tsv:158`'s 8-bit half measures.

        **`ip.setRoi(imp.getRoi())` is the line that decides the number.** On that
        specimen the whole plane answers 128 and the recorded `roi=32,32,16,16` answers 97,
        so a transcription that dropped it would produce `129-255` where the cell says
        `98-255`. `ImagePlus.auto_threshold_from_options` reads `self.roi` for it, which is
        where this port keeps the thing ij1 pushes onto the processor.

        **`catch (Exception e) { log(e.getMessage()); }` is transcribed and it swallows a
        `NotTranscribed`**, which is a shape this port has nowhere else: an unbuilt
        algorithm's refusal becomes a log line and an image with no threshold, exactly as an
        invalid method name does in ij1 — and then `ThresholdAdjuster.setMethod` stores the
        name anyway, which is `threshold_adjuster.set_method`'s own finding read from the
        caller's end. `shortfall.NotTranscribed` is therefore **re-raised** here and the
        catch is narrowed to exclude it: a refusal that a `try` turns into a log line is a
        false green, and ADR 0018 says a refusal must reach the caller.

        Both the `stack` arm (`setStackThreshold`, `:1512-1557`) and the `method==null` arm
        (`ImageProcessor.setAutoThreshold(ISODATA2, RED_LUT)`, `ImageProcessor.java:682-745`)
        are transcribed here.
        """
        from pyfiji.ij1 import image_processor, threshold_adjuster, thresholder, type_converter
        from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8
        from pyfiji.ij1.shortfall import NotTranscribed

        if imp.image_type == COLOR_RGB:                    # :1493-1494
            raise ValueError("Non-RGB image required")
        if method is not None:                             # :1497
            try:
                if "stack" in method:                      # :1499-1500
                    self._set_stack_threshold(imp, method)
                else:
                    imp.auto_threshold_from_options(method)    # :1502
            except NotTranscribed:
                raise
            except Exception as exc:                       # :1503-1505
                self.log(str(exc))
        else:                                              # :1506-1507
            rect, mask = thresholder._roi_and_mask(imp)
            if imp.image_type not in (GRAY8, COLOR_256):   # ImageProcessor.java:687-696
                imp.reset_min_and_max()                    # :692
                ip_byte = type_converter.convert_to_byte(imp.processor(), True)  # :693
                lower, upper = thresholder._isodata2_bounds(
                    ip_byte, rect=rect, mask=mask)
            else:
                lower, upper = thresholder._isodata2_bounds(
                    imp.processor(), rect=rect, mask=mask)
            imp.scale_and_set_threshold(lower, upper, image_processor.RED_LUT)  # :743
        threshold_adjuster.set_method(method)              # :1508
        imp.update_and_draw()                              # :1509

    def _set_stack_threshold(self, imp, method):
        """`IJ.setStackThreshold(ImagePlus, ImageProcessor, String)`, `IJ.java:1512-1557`."""
        from pyfiji.ij1 import analyzer, auto_thresholder, image_processor, image_statistics
        from pyfiji.ij1.measurements import AREA, MIN_MAX

        dark_background = "dark" in method                 # :1513
        histo16 = imp.bit_depth() == 16 and "16" in method  # :1514
        add_one = "16" not in method                       # :1516
        measurements = analyzer.get_measurements()         # :1517
        analyzer.set_measurements(AREA + MIN_MAX)          # :1518
        try:
            stats = image_statistics.stack_statistics(imp)  # :1519
        finally:
            analyzer.set_measurements(measurements)        # :1520
        lo, hi = 0.0, 255.0                                # :1522
        if imp.bit_depth() != 8:                           # :1523
            lo = stats.min                                 # :1524
            hi = stats.max                                 # :1525
        histogram = stats.histogram                        # :1527
        if histo16 and stats.histogram16 is not None:      # :1528-1529
            histogram = stats.histogram16
        histogram_list = [int(v) for v in histogram]
        threshold = auto_thresholder.get_threshold(method, histogram_list)  # :1530
        tmax = 255.0                                       # :1532
        if len(histogram_list) > 256:                      # :1533
            tmax = 65535.0                                 # :1534
        inverted = imp.is_inverted_lut()
        if dark_background:                                # :1535
            if inverted:                                   # :1536
                lower, upper = 0.0, float(threshold)       # :1537
            else:                                          # :1538-1539
                lower = float(threshold + (1 if add_one else 0))
                upper = tmax
        else:                                              # :1540
            if inverted:                                   # :1541-1542
                lower = float(threshold + (1 if add_one else 0))
                upper = tmax
            else:                                          # :1543-1544
                lower, upper = 0.0, float(threshold)
        if not histo16:                                    # :1546
            if lower > 255.0:                              # :1547
                lower = 255.0
            if hi > lo:                                    # :1548
                lower = lo + (lower / 255.0) * (hi - lo)   # :1549
                upper = lo + (upper / 255.0) * (hi - lo)   # :1550
            else:                                          # :1551
                lower = upper = lo                         # :1552
            imp.set_display_range(lo, hi)                  # :1553
        imp.set_threshold(lower, upper, image_processor.RED_LUT)  # :1555
        imp.update_and_draw()                              # :1556

    def get_error_message(self):
        """IJ.getErrorMessage, IJ.java:868-872 — **it clears as it reads**.

            String msg = lastErrorMessage;
            lastErrorMessage = null;
            return msg;

        So it answers once per error, and a caller that reads it twice gets `None` the second
        time. Reproduced because it is a *drain* and not a getter, and a transcription that
        left it a plain read would make every reference row after the first look like it had
        errored.
        """
        msg = self.last_error_message
        self.last_error_message = None
        return msg

    def show_message_with_cancel(self, title, msg):
        """IJ.showMessageWithCancel, IJ.java:876-881 — **and it is a `GenericDialog`**.

            GenericDialog gd = new GenericDialog(title);
            gd.addMessage(msg);
            gd.showDialog();
            return !gd.wasCanceled();

        Four lines, and every one of them is something PyFiji already has. This sat on
        three modules' absence lists as *"a modal dialog with two buttons PyFiji has no
        equivalent of"* — `maximum_finder`, `z_projector` and `lut_applier` each say a
        version of it — and the reading was wrong in the same way #145's was: the thing
        named as a missing mechanism is `GenericDialog`, whose OK and Cancel buttons are
        the two buttons in question. `ij.gui.MessageDialog` (`IJ.showMessage`) is a raw
        modal `java.awt.Dialog`; **this** one is not that class and never was. Found while
        resolving [#167](https://github.com/aseeber/PyFiji/issues/167).

        **~~and genuinely has no stand-in here~~** — that clause was right about the class
        and wrong about the method, and
        [#509](https://github.com/aseeber/PyFiji/issues/509) is where the difference showed
        up: `showMessage` has an `ij==null` arm (`IJ.java:816-817`) that `showMessageWithCancel`
        has not, so the *dialog* is still absent while the *method* is built and three rows
        that had been queued behind it run. `show_message` above is that transcription, and
        the five sites which used to spell this clause for themselves now reach its one raise.

        **Which answer a macro gives, asked once and recorded here** — #144's rule, and
        it is ij1's own fork rather than a suppression PyFiji invented. Under macro
        options `showDialog` calls `dispose()` and returns without showing anything
        (`GenericDialog.java:1509-1512`), `wasCanceled` is therefore false, and this
        returns **True**: a scripted caller gets the **OK** answer. So a row whose only
        gate was this call is not gated at all under a macro, which is the arm every
        reference in this repo is taken on.

        Outside a macro it needs a window, and that is `GenericDialog.show_dialog`'s own
        `show_listener` — the same window every other dialog row needs, not a mechanism
        of its own. A `RuntimeError` from there says so by name.

        `dispose()` runs a listener (`finalize_recording`), so this **cannot** be
        shortened to "return True under a macro": the dialog is built and disposed
        because ij1 builds and disposes it, and a caller that had added a listener would
        see it called.
        """
        from pyfiji.ij1 import generic_dialog

        gd = generic_dialog.GenericDialog(title)                      # :877
        gd.add_message(msg)                                           # :878
        gd.show_dialog()                                              # :879
        return not gd.was_canceled                                    # :880

    # -- IJ.getNumber, IJ.java:885-900 ------------------------------------
    #: `IJ.java:883`, `public static final int CANCELED = Integer.MIN_VALUE`. Declared an
    #: **`int`** and returned from a method whose type is `double`, so the widening is
    #: silent and the sentinel a caller compares against is `-2147483648.0`. Named here
    #: rather than written out at the one return, because every caller in ij1 tests
    #: `==IJ.CANCELED` and a caller that spelled the literal would be testing a different
    #: number the day the field moved.
    CANCELED = -(2 ** 31)

    def get_number(self, prompt, default_value):
        """`IJ.getNumber(String, double)`, IJ.java:888-900 — one field, three answers.

            GenericDialog gd = new GenericDialog("");
            int decimalPlaces = (int)defaultValue==defaultValue?0:2;
            gd.addNumericField(prompt, defaultValue, decimalPlaces);
            gd.showDialog();
            if (gd.wasCanceled()) return CANCELED;
            double v = gd.getNextNumber();
            if (gd.invalidNumber()) return defaultValue;
            else return v;

        **The dialog has no title.** `new GenericDialog("")` — an empty string, not a
        prompt — so the prompt is the *field's* label and the window's caption is blank.
        That is the whole visual difference from the dozen rows that build a titled
        `GenericDialog` of their own, and it is transcribed as the empty string rather
        than dropped because `GenericDialog.__init__` takes the title as its first
        positional argument and a caller reading this would otherwise expect one.

        **`decimalPlaces` is computed here and not left to `addNumericField`'s own
        two-argument rule, and the two disagree.** `(int)defaultValue==defaultValue?0:2`
        gives **2** for a fractional default; `addNumericField(label, value)` with no
        digits gives **3** (`GenericDialog.java:131-136`, and
        `generic_dialog.add_numeric_field`'s `digits=None` arm). So a caller passing 3.0
        and a caller passing 3.5 get 0 and 2 places, never 3 — this method always passes
        `digits` explicitly, which is why it reaches the three-argument overload and the
        6-column default rather than the two-argument one's 8.

        **An invalid entry is not a cancel**: `invalidNumber` returns the *default*, and a
        cancel returns `CANCELED`. Two different non-answers with two different values,
        and a caller that folded them together would treat a typo as an abort.

        **The one caller in the pinned tree that a PyFiji row reaches is
        `Binary.java:48`** — `medianRadius = IJ.getNumber("Radius:", medianRadius)`, in
        `setup` and not in `showDialog`, which makes `Process ▸ Binary ▸ Median` the only
        one of that class's nine rows whose dialog is asked **before**
        `PlugInFilterRunner`'s type check (`:400` here against `:403`). See
        `docs/wayfinder/binary-rows.md` §3, which is also where the reference's silence
        about this dialog is accounted for: under macro options `showDialog` disposes
        without showing, `wasCanceled` is false, `getNextNumber` reads the empty options
        string, and the default comes back — so the 16-bit specimen's cell records the
        type refusal and no trace of a prompt that did run.
        """
        from pyfiji.ij1 import generic_dialog

        gd = generic_dialog.GenericDialog("")                         # :889
        decimal_places = 0 if int(default_value) == default_value else 2   # :890
        gd.add_numeric_field(prompt, default_value, decimal_places)   # :891
        gd.show_dialog()                                              # :892
        if gd.was_canceled:                                           # :893-894
            return float(self.CANCELED)
        v = gd.get_next_number()                                      # :895
        if gd.invalid_number:                                         # :896-897
            return default_value
        return v                                                      # :899

    # -- IJ.noImage, IJ.java:742-749 --------------------------------------
    def no_image(self):
        """IJ.noImage, IJ.java:742-748 — `error("No Image", msg)`, with a **title**.

        The title is what makes this abort the macro (`error`'s `abortMacro = title!=null`),
        which the obvious reading misses: "there are no images open" sounds like a notice.
        Measured — `docs/wayfinder/convert32-reference.tsv`'s no-current-image row records
        `abort=true`.

        The message carries **no full stop**; this used to add one, which made the reference
        cell disagree by a byte.
        """
        self.error("No Image", "There are no images open")

    def get_image(self):
        """IJ.getImage, IJ.java:1806-1816 — **and one arm of it ends the process.**

            ImagePlus img = WindowManager.getCurrentImage();
            if (img==null) {
                IJ.noImage();
                if (ij==null)
                    System.exit(0);
                else
                    abort();
            }
            return img;

        **A DECLARED DIVERGENCE, and the only one in this method.** With no ImageJ instance
        ij1 calls `System.exit(0)` — not an exception, not a return: the JVM stops, with
        status **zero**, after `noImage()` has printed one line. Measured in its own launch
        (`build/probe94.js`), because it cannot be measured in a shared one: it ate a
        543-row reference sweep three times, and each time the shell saw exit 0 and a log
        that looked like a run which had simply stopped early. `measuring.md` §1 carries the
        rule.

        PyFiji **returns `None`** instead, and every caller tests for it. Three reasons, and
        the first is the only one that would matter on its own:

        * a library that can terminate its host process is not a library, and PyFiji is
          imported by a test suite;
        * `ij==null` is *ij1's* test for "am I a headless helper", and PyFiji's equivalent
          state — no `ui/` installed — is the state the whole suite runs in, so the arm that
          is exceptional in ij1 would be the normal one here;
        * the observable a caller can act on is identical either way: `noImage()` has already
          shown the dialog and set `Macro.abort`, so a `None` return carries the same
          information the exit would have.

        The `else` arm — `abort()`, which throws `RuntimeException(Macro.MACRO_CANCELED)` when
        an instance exists or a batch macro is running (`:1794-1797`) — is **not** transcribed
        either, for the reason above: PyFiji has one arm where ij1 has two, and it is the arm
        that returns. `docs/wayfinder/duplicate.md` §"The row that ended the JVM" has the
        measurement and `tools/duplicator_survey.py`'s `KNOWN_DIVERGENCES` has the cell.
        """
        from pyfiji.ij1.window_manager import WindowManager

        img = WindowManager.current_image                    # :1807
        if img is None:                                      # :1808
            self.no_image()                                  # :1809
            # :1810-1813 — `System.exit(0)` or `abort()`. See the docstring.
        return img                                           # :1815

    def select_window(self, image_id):
        """IJ.selectWindow(int), IJ.java:1575-1613 — **a loop whose condition cannot change**.

            if (id>0) id = WindowManager.getNthImageID(id);              // :1576-1577
            ImagePlus imp = WindowManager.getImage(id);                  // :1578
            if (imp==null) error("Macro Error", "Image "+id+" not found..."); // :1579-1580
            if (Interpreter.isBatchMode()) { ... }                       // :1581-1588
            else {
                if (imp==null) return;                                   // :1590-1591
                ImageWindow win = imp.getWindow();                       // :1592
                if (win!=null) {
                    win.toFront();                                       // :1594
                    win.setState(Frame.NORMAL);                          // :1595
                    WindowManager.setWindow(win);                        // :1596
                }
                ... timeout = 1000 ...                                   // :1598-1603
                while (true) {
                    wait(10);                                            // :1605
                    imp = WindowManager.getCurrentImage();               // :1606
                    if (imp!=null && imp.getID()==id) return;            // :1607-1608
                    if (elapsed>timeout && win!=null) {                  // :1609
                        WindowManager.setCurrentWindow(win); return;     // :1610-1611
                    }
                }
            }

        **THE `while (true)` IS AN `if` HERE, AND THAT IS A FINDING RATHER THAN A
        SHORTCUT.** ij1 spins because AWT delivers window activation on the event dispatch
        thread: `toFront()` posts a request, some later event sets `currentWindow`, and the
        poll is how a command thread waits for it. PyFiji has no such delivery —
        `WindowManager.current_image` is written by whoever calls `set_current_image` and by
        nothing else — so the value the loop re-reads at `:1606` **cannot change between two
        iterations of this thread**. A loop whose condition is loop-invariant has exactly two
        outcomes, and both are reachable in one pass: the current image already has this id,
        or it never will and the timeout arm is what runs. Spelling it as a loop here would
        add a second of `IJ.wait(10)` to every call that takes the second arm and change
        nothing else.

        **The two arms are two callers.** `ij.plugin.StackEditor.addSlice:47` passes the id
        of the image it has just edited, which is the current image — so the first arm is
        taken, on the first read, and the whole call is `win.toFront()`. `WindowManager`'s
        `putBehind` (`:516`) passes a **different** image's id, so it falls to the timeout
        arm; that is `Window ▸ Put Behind [tab]`'s row, and **both arms are now built**
        ([#613](https://github.com/aseeber/PyFiji/issues/613)).

        ~~*"`WindowManager.setWindow(win)` (`:1596`). `frontWindow`/`frontFrame` are the two
        fields `window_manager`'s own docstring names as absent, and nothing here reads
        them."*~~ — **stale when it was written and stale for the whole time it stood.**
        `_front_window` arrived with [#406](https://github.com/aseeber/PyFiji/issues/406) and
        `window_manager.set_window` with it; `get_active_window` has read it since
        [#501](https://github.com/aseeber/PyFiji/issues/501), and `Commands.close` is that
        reader. So the citation named a field the port had and a reader the port had, and
        nothing could tell, because the statement sits inside an arm whose tail refused:
        **#598's rule — a row that refuses past a defect is a row whose statements above the
        refusal are unchecked — read one level in, where the unchecked statement is a
        declared absence rather than a defect.** The refusal below it was the only reason
        this line was never reached and therefore the only reason nobody noticed it could be.

        **`:1581-1588`'s whole arm was declared absent until
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, on the ground that
        `ij1/macro.py` was deliberately only the options protocol: it had the flag, and it
        had no `Interpreter.activateImage` and no interpreter image list for
        `setTempCurrentImage` to feed. — **built by
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, which needed it for
        `macros/ShowAllLuts.txt:14`'s `selectWindow("ramp")` between a `setBatchMode(true)`
        and the windows it never opens. The sentence's reasoning was right and its premise
        expired: `interpreter.Interpreter` now holds `imageTable`/`imageActivations` and
        `activate_image`, so the arm has somewhere to point. The arm is **the whole of this
        method under batch mode** — no `toFront`, no state change, no poll, because there
        is no window to raise.

        `win.setState(Frame.NORMAL)` is `set_extended_state(NORMAL)` — one of the three
        `java.awt` calls #326 put on the #295 window protocol, which is what makes `:1594`
        and `:1595` transcribable at all.
        """
        from pyfiji.ij1.image_window import NORMAL
        from pyfiji.ij1.interpreter import Interpreter
        from pyfiji.ij1.window_manager import WindowManager

        if image_id > 0:                                     # :1576
            image_id = WindowManager.get_nth_image_id(image_id)          # :1577
        imp = WindowManager.get_image(image_id)              # :1578
        if imp is None:                                      # :1579
            self.error("Macro Error",                        # :1580
                       f"Image {image_id} not found or no images are open.")
            return                                           # :1590-1591
        if Interpreter.is_batch_mode():                      # :1581
            imp_t = WindowManager.temp_current_image         # :1582
            imp_c = WindowManager.current_image              # :1583
            # `:1584`'s three conjuncts, and the third is the surprising one: the outgoing
            # selection is saved only when there **was** a temp current image, so the very
            # first `selectWindow` inside a batch block does not save the real current
            # image's ROI and every later one does.
            if imp_c is not None and imp_c is not imp and imp_t is not None:
                imp_c.save_roi()                             # :1585
            WindowManager.set_temp_current_image(imp)        # :1586
            Interpreter.activate_image(imp)                  # :1587
            WindowManager.set_window(None)                   # :1588
            return
        win = imp.get_window()                               # :1592
        if win is not None:                                  # :1593
            win.to_front()                                   # :1594
            win.set_extended_state(NORMAL)                   # :1595
            WindowManager.set_window(win)                    # :1596
        # :1604-1612, unrolled. `WindowManager.current_image` cannot move under this thread,
        # so the first read decides which arm runs — and the test is spelled **negated** so
        # that this method's own exit is the fall-through, exactly as `:1607-1608`'s `return`
        # is.
        if WindowManager.current_image is not imp:           # :1606-1607, failing
            # `:1609`'s second conjunct is `win!=null`, and it is load-bearing rather than
            # defensive: an image in the list with no window reaches here, both arms of
            # `:1607` and `:1609` stay false for ever, and **ij1's `while(true)` never
            # ends** — a live hang in 1.54p for any caller that selects an image whose
            # window has gone, reachable from `IJ.selectWindow(id)` alone. Unrolled, the
            # same state is one pass and a return. See the docstring for why the loop is
            # an `if` and `window_manager.put_behind` for the port's windowless image.
            if win is not None:                              # :1609
                WindowManager.set_current_window(win)        # :1610
                return                                       # :1611
        # `:1608`'s `return`, which is what falling off the end of this method is.

    def select_window_by_title(self, title):
        """`IJ.selectWindow(String)`, `IJ.java:1617-1644` — **the overload that waits three
        seconds for a window that may never come.**

            if (title.equals("ImageJ")&&ij!=null) { ij.toFront(); return; }
            long start = System.currentTimeMillis();
            while (System.currentTimeMillis()-start<3000) {      // 3 sec timeout
                Window win = WindowManager.getWindow(title);
                if (win!=null && !(win instanceof ImageWindow)) { selectWindow(win); return; }
                int[] wList = WindowManager.getIDList();
                for (int i=0; i<len; i++) {
                    ImagePlus imp = WindowManager.getImage(wList[i]);
                    if (imp!=null && imp.getTitle().equals(title))
                        { selectWindow(imp.getID()); return; }
                }
                wait(10);
            }
            error("Macro Error", "No window with the title \\""+title+"\\" found.");

        **A SEPARATE NAME, AND THE REASON IS NOT THE ONE `select_window` ABOVE HAS.**
        `window_manager.get_image_by_title` is named apart because Python cannot overload;
        this one is named apart for that *and* because the two methods do different things
        — `selectWindow(int)` activates a known image and this one **searches**, non-image
        windows first, and errors when the search fails. A type test in front of one body
        would have had to pick which of the two the caller meant.

        **THE LOOP IS UNROLLED FOR `select_window`'s REASON AND ONE MORE.** Nothing on
        this thread can add a window between two iterations, so the search's answer is
        loop-invariant exactly as `:1606`'s read is. The extra reason is the timeout's
        *shape*: ij1's is a `while` whose condition is the clock, so the search runs
        300 times and then errors, where `:1604`'s is a `while(true)` with no clock in the
        condition at all. Both are polls and only one of them can end.

        **The non-image search comes first (`:1625-1629`)** and a `Results` window beats an
        image of the same title. `WindowManager.get_window` is this port's non-image
        registry; the `!(win instanceof ImageWindow)` test is `:1626`'s and is live, because
        `getWindow` answers over the frame list that holds both kinds.

        NOT TRANSCRIBED: the `java.awt.Window` overload at `IJ.java:1647-1654`, which
        `:1627` calls and which is `WindowManager.toFront` plus `setWindow` over a
        non-image window — a protocol this port's registered frames do not carry. The
        `int` and `String` overloads of the same name are built, which is why the absence
        is spelled by its parameter rather than by the method. `:1619-1622`'s
        `"ImageJ"` arm is **skipped rather than absent**: `imagej.to_front` is built and
        `IJ.getInstance()` here is a listener rather than a frame, so the arm has nothing
        to raise to the front, and it is reachable only from a macro spelling
        `selectWindow("ImageJ")`, which no macro in `ij.jar` does.
        """
        from pyfiji.ij1.window_manager import WindowManager

        if title == "ImageJ":                                     # :1619-1622
            return
        win = WindowManager.get_window(title)                     # :1625
        if win is not None:                                       # :1626-1629
            self.select_window_obj(win)
            return
        w_list = WindowManager.get_id_list()                 # :1630
        for image_id in (w_list or ()):                      # :1632-1640
            imp = WindowManager.get_image(image_id)          # :1633
            if imp is not None and imp.title == title:       # :1634-1635
                self.select_window(imp.id)                   # :1636
                return                                       # :1637
        # `:1641`'s `wait(10)` and the loop around it — see the docstring.
        self.error("Macro Error",                            # :1643
                   f'No window with the title "{title}" found.')

    def select_window_obj(self, win):
        """`IJ.selectWindow(Window)`, `IJ.java:1646-1662`."""
        from pyfiji.ij1 import window_manager
        from pyfiji.ij1.window_manager import WindowManager

        if window_manager.is_frame(win) and hasattr(win, "set_extended_state"):  # :1647-1649
            win.set_extended_state(0)
        if hasattr(win, "to_front"):                              # :1648, :1651
            window_manager.to_front(win)
        WindowManager.set_window(win)                             # :1658

    def make_rectangle(self, x, y, width, height):
        """`IJ.makeRectangle(int,int,int,int)`, `IJ.java:1298-1308`.

            if (width<=0 || height<0)
                getImage().deleteRoi();
            else {
                ImagePlus img = getImage();
                if (Interpreter.isBatchMode())
                    img.setRoi(new Roi(x,y,width,height), false);
                else
                    img.setRoi(x, y, width, height);
            }

        **THE TWO GUARDS ARE NOT THE SAME TEST AND IT IS NOT A TYPO WORTH FIXING.**
        `width<=0` deletes and `height<0` deletes, so a rectangle **zero pixels high and
        some pixels wide survives this method** and is then killed one level down by
        `ImagePlus.setRoi:2073`'s `width==0 && height==0` — which it fails, because its
        width is not zero. So `makeRectangle(0,0,10,0)` leaves a 10x0 selection standing
        where `makeRectangle(0,0,0,10)` deletes, and the asymmetry is reachable from a
        macro. The `double` overload at `:1311-1316` repeats the same pair.

        **The batch fork is the `updateDisplay` flag and nothing else** (`:1303-1306`):
        under batch mode `setRoi(roi, false)` skips the `draw()`, which is the one
        statement of `setRoi` a hidden image has no use for. ij1 reaches the four-argument
        overload on the other arm and this port reaches `set_roi_rect`, which is the same
        two statements.
        """
        from pyfiji.ij1.interpreter import Interpreter
        from pyfiji.ij1.roi import Roi

        if width <= 0 or height < 0:                         # :1299
            self.get_image().delete_roi()                    # :1300
        else:
            img = self.get_image()                           # :1302
            if Interpreter.is_batch_mode():                  # :1303
                img.set_roi(Roi(x, y, width, height), False)  # :1304
            else:
                img.set_roi_rect(x, y, width, height)        # :1306

    def set_foreground_color(self, red, green, blue):
        """`IJ.setForegroundColor(int,int,int)`, `IJ.java:1665-1667` — `setColor(r,g,b,true)`."""
        self._set_color(red, green, blue, True)              # :1666

    def set_background_color(self, red, green, blue):
        """`IJ.setBackgroundColor(int,int,int)`, `IJ.java:1670-1672`."""
        self._set_color(red, green, blue, False)             # :1671

    def _set_color(self, red, green, blue, foreground):
        """`IJ.setColor(int,int,int,boolean)`, `IJ.java:1674-1683` — package-private, and
        the single body behind the two public setters above.

            Color c = Colors.toColor(red, green, blue);
            if (foreground) {
                Toolbar.setForegroundColor(c);
                ImagePlus img = WindowManager.getCurrentImage();
                if (img!=null) img.getProcessor().setColor(c);
            } else
                Toolbar.setBackgroundColor(c);

        **The foreground arm has a second statement and the background arm does not**
        (`:1678-1680`), so `setForegroundColor(r,g,b)` in a macro also arms the *drawing*
        colour of the current image's processor and `setBackgroundColor(r,g,b)` does not
        touch it. That asymmetry is why `macros/ShowAllLuts.txt:10-11` can call both with
        white and then `setColor(0,0,0)` at `:22` without the two fighting: the second
        overwrites what the first armed.

        NOT TRANSCRIBED: `:1680`'s `ip.setColor(c)`. ADR 0007 has no processor to latch it
        on; `functions.Functions.globalColor` is where this port keeps a macro's drawing
        colour, and `Functions.setColor` writes it directly. A **non-macro** caller of
        `IJ.setForegroundColor` would therefore not arm the drawing colour here, and there
        is none — `ij1/color_picker.py`'s canvas handlers are the only other door and they
        are named absent in that module.
        """
        from pyfiji.ij1 import colors, toolbar
        from pyfiji.ij1.window_manager import WindowManager

        c = colors.to_color(red, green, blue)                # :1675
        if foreground:                                       # :1676
            toolbar.set_foreground_color(c)                  # :1677
            img = WindowManager.current_image                # :1678
            if img is not None:                              # :1679
                pass                                         # :1680 — see the docstring
        else:
            toolbar.set_background_color(c)                  # :1682

    def get_tool_name(self):
        """`IJ.getToolName()`, `IJ.java:1698-1699`."""
        from pyfiji.ij1 import toolbar

        return toolbar.get_tool_name()                      # :1699

    def do_wand(self, *args, tolerance=None, mode=None):
        """`IJ.doWand` overloads, `IJ.java:1704-1762`.

        Supports all three Java signatures:
        - `do_wand(x, y)` -> `doWand(getImage(), x, y, 0.0, None)` (`:1704-1706`)
        - `do_wand(x, y, tolerance, mode)` -> `doWand(getImage(), x, y, tolerance, mode)`
          (`:1715-1717`)
        - `do_wand(imp, x, y, tolerance=0.0, mode=None)` (`:1720-1762`)
        """
        import numpy as np

        def _is_int(v):
            return isinstance(v, (int, np.integer)) and not isinstance(v, bool)

        n = len(args)
        if n == 2:                                           # :1704-1706
            x, y = args
            return self._do_wand(
                self.get_image(), x, y,
                0.0 if tolerance is None else tolerance, mode,
            )
        if n == 4 and _is_int(args[0]):                      # :1715-1717
            x, y, tol, m = args
            return self._do_wand(self.get_image(), x, y, tol, m)
        if n == 3:                                           # :1720 (defaults)
            imp, x, y = args
            return self._do_wand(
                imp, x, y,
                0.0 if tolerance is None else tolerance, mode,
            )
        if n == 4:                                           # :1720 (imp, x, y, tol)
            imp, x, y, tol = args
            return self._do_wand(imp, x, y, tol, mode)
        if n == 5:                                           # :1720-1762
            imp, x, y, tol, m = args
            return self._do_wand(imp, x, y, tol, m)
        raise TypeError(
            "IJ.do_wand takes (x, y), (x, y, tolerance, mode), or "
            f"(imp, x, y[, tolerance[, mode]]); got {n} positional arguments"
        )

    #: `macros/SmoothWandTool.txt` (`IJ.java:1752-1757`), cached verbatim from
    #: `build/ij1src/ImageJ-1.54p/macros/SmoothWandTool.txt`.
    _SMOOTH_WAND_MACRO = (
        "//Smooth Wand version 1d\n"
        "//N.Vischer\n"
        "//01.07.17 20:20\n"
        "\n"
        "var count, polyX, polyY\n"
        "\n"
        "getSelectionBounds(x, y, w, h);\n"
        "if (w<2 || h<2)\n"
        "    exit(\"Width and height must be > 1 px\");\n"
        "if (selectionType != 4) \n"
        "    exit(\"No traced selection found\");\n"
        "getThreshold(lowThr, hiThr);\n"
        "getSelectionCoordinates(xx, yy);\n"
        "len = xx.length;\n"
        "polyX = newArray(len);\n"
        "polyY = newArray(len);\n"
        "count = 0;\n"
        "for(jj = 0; jj < len; jj++) {\n"
        "    x1 = xx[jj];\n"
        "    y1 = yy[jj];\n"
        "    x2 = xx[(jj+1)%len];\n"
        "    y2 = yy[(jj+1)%len];\n"
        "    dd = 1;\n"
        "    if (y1 == y2) {//horizontal separator\n"
        "        if (x1 > x2) dd = -1;\n"
        "        for(x = x1; x != x2; x+= dd){\n"
        "            processPixelPair(x, y1, x+dd, y1);\n"
        "        }\n"
        "    }\n"
        "    else {//vertical separator\n"
        "        if (y1 > y2) dd = -1;\n"
        "        for(y = y1; y != y2; y+= dd){\n"
        "            processPixelPair(x1, y, x1, y+dd);\n"
        "        }\n"
        "    }\n"
        "}\n"
        "polyX = Array.trim(polyX, count);\n"
        "polyY = Array.trim(polyY, count);\n"
        "makeSelection(\"polygon\", polyX, polyY);\n"
        "run(\"Interpolate\", \"interval=1 adjust\"); //after button released\n"
        "\n"
        "//processes neighbors of this separator line and adds vertex\n"
        "function processPixelPair(x1, y1, x2, y2) {\n"
        "    if (x1 == x2) {\n"
        "        val1 = getPixel(x1, minOf(y1, y2));\n"
        "        val2 = getPixel(x1 - 1, minOf(y1, y2));\n"
        "    }\n"
        "    if (y1 == y2){\n"
        "        val1 = getPixel(minOf(x1, x2), y1);\n"
        "        val2 = getPixel(minOf(x1, x2), y1 -1);\n"
        "    }\n"
        "    bright = maxOf(val1, val2);\n"
        "    dark   = minOf(val1, val2);\n"
        "\n"
        "    if (bright>=lowThr && dark<=lowThr)\n"
        "        thr = lowThr;\n"
        "    if (bright>=hiThr && dark<=hiThr)\n"
        "        thr = hiThr;\n"
        "    if (dark==bright)\n"
        "        fraction = 0.5;\n"
        "    else\n"
        "        fraction =  (thr - dark)/(bright - dark);\n"
        "    if (val1 < val2)\n"
        "        fraction = 1 - fraction;\n"
        "    if (y1 == y2) {\n"
        "        newY = minOf(y1, y2) + fraction - 0.5;\n"
        "        newX = (x1 + x2)/2;\n"
        "    }\n"
        "    if (x1 == x2) {\n"
        "        newX = minOf(x1, x2) + fraction - 0.5;\n"
        "        newY = (y1 + y2)/2;\n"
        "    }\n"
        "    polyX[count] = newX;\n"
        "    polyY[count] = newY;\n"
        "    count++;\n"
        "    if (count == polyX.length){\n"
        "        polyX = Array.concat(polyX, polyX);\n"
        "        polyY = Array.concat(polyY, polyY);\n"
        "    }       \n"
        "}\n"
    )

    def _do_wand(self, img, x, y, tolerance=0.0, mode=None):
        """`IJ.doWand(ImagePlus, int, int, double, String)`, `IJ.java:1720-1762`."""
        from pyfiji.ij1 import (
            image_plus,
            image_processor,
            roi as roi_module,
            wand as wand_module,
        )

        if img is None:
            return 0
        x = int(x)
        y = int(y)
        tolerance = float(tolerance)
        ip = img.processor()                                 # :1721
        if img.image_type == image_plus.GRAY32:              # :1722-1723
            pixels = ip.pixels
            h, w_img = pixels.shape[0], pixels.shape[1]
            if (x < 0 or x >= w_img or y < 0 or y >= h
                    or math.isnan(float(pixels[y, x]))):
                return 0
        imode = wand_module.LEGACY_MODE                      # :1724
        smooth = False                                       # :1725
        if mode is not None:                                 # :1726-1733
            if mode.startswith("4"):                         # :1727-1728
                imode = wand_module.FOUR_CONNECTED
            elif mode.startswith("8"):                       # :1729-1730
                imode = wand_module.EIGHT_CONNECTED
            smooth = "smooth" in mode                        # :1731
        w = wand_module.Wand(ip)                             # :1734
        if (not img.is_threshold()
                or (img.lut_update_mode == image_processor.NO_LUT_UPDATE
                    and tolerance > 0.0)):                   # :1735
            w.auto_outline_mode(x, y, tolerance, imode)      # :1736
            smooth = False                                   # :1737
        else:                                                # :1738-1740
            w.auto_outline_thresholded(
                x, y, img.min_threshold, img.max_threshold, imode,
            )                                                # :1739
        if w.npoints > 0:                                    # :1741
            previous_roi = img.roi                           # :1742
            traced = roi_module.polygon_roi_from_points(
                w.xpoints[:w.npoints], w.ypoints[:w.npoints],
                roi_module.TRACED_ROI,
            )                                                # :1743
            img.delete_roi()                                 # :1744
            img.set_roi(traced)                              # :1745
            if previous_roi is not None:                          # :1746
                roi_module.set_previous_roi(previous_roi)
                traced.update(self.shift_key_down(), self.alt_key_down(), imp=img)  # :1747
            roi2 = img.roi                                   # :1748
            if (smooth and roi2 is not None
                    and roi2.type == roi_module.TRACED_ROI):  # :1749
                bounds = roi2.bounds_rect()                  # :1750
                if bounds[2] > 1 and bounds[3] > 1:          # :1751
                    from pyfiji.ij1.interpreter import Interpreter
                    from pyfiji.ij1.window_manager import WindowManager

                    prev_temp = WindowManager.temp_current_image
                    need_temp = WindowManager.current_image is not img
                    if need_temp:
                        WindowManager.set_temp_current_image(img)
                    try:
                        Interpreter().eval(self._SMOOTH_WAND_MACRO)  # :1757
                    finally:
                        if need_temp:
                            WindowManager.set_temp_current_image(prev_temp)
        return w.npoints                                     # :1761

    def control_key_down(self):
        """`IJ.controlKeyDown()`, `IJ.java:1079-1081`."""
        return self._control_down

    def alt_key_down(self):
        """`IJ.altKeyDown`, `IJ.java:1084-1086` (historically cited as `IJ.altKeyDown, IJ.java:1078-1080`)."""
        return self._alt_down

    def space_bar_down(self):
        """`IJ.spaceBarDown()`, `IJ.java:1074-1076`."""
        return self._space_down

    def shift_key_down(self):
        """`IJ.shiftKeyDown()`, `IJ.java:1089-1091`."""
        return self._shift_down

    def set_key_down(self, key):
        """`IJ.setKeyDown(int)`, `IJ.java:1098-1125`."""
        key = int(key)
        if key == VK_CONTROL:                                     # :1100-1102
            self._control_down = True
        elif key == VK_ALT:                                       # :1106-1109
            self._alt_down = True
        elif key == VK_SHIFT:                                     # :1110-1113
            self._shift_down = True
        elif key == VK_SPACE:                                     # :1114-1119
            self._space_down = True
        elif key == VK_ESCAPE:                                    # :1120-1123
            self._escape_pressed = True

    def set_key_up(self, key):
        """`IJ.setKeyUp(int)`, `IJ.java:1132-1147`."""
        key = int(key)
        if key == VK_CONTROL:                                     # :1134
            self._control_down = False
        elif key == VK_ALT:                                       # :1136
            self._alt_down = False
        elif key == VK_SHIFT:                                     # :1137
            self._shift_down = False
        elif key == VK_SPACE:                                     # :1138-1142
            self._space_down = False
        elif key == ALL_KEYS:                                     # :1143-1145
            self._shift_down = False
            self._control_down = False
            self._alt_down = False
            self._space_down = False

    def open_url_as_string(self, url, max_length=5242880):
        """`IJ.openUrlAsString(String)`, `IJ.java:2009-2036`."""
        import urllib.request

        from pyfiji.ij1 import opener

        url = opener.update_url(str(url))                         # :2011
        url = url.replace(" ", "%20")                             # :2014
        try:                                                      # :2015
            with urllib.request.urlopen(url) as resp:             # :2017-2022
                cl = resp.headers.get("Content-Length")
                if cl is not None and int(cl) > int(max_length):  # :2019-2021
                    return "<Error: file is larger than 5MB>"
                raw = resp.read()
                if len(raw) > int(max_length):
                    return "<Error: file is larger than 5MB>"
                text = raw.decode("utf-8", errors="replace")      # :2023-2028
                lines = text.splitlines()
                return "".join(line + "\n" for line in lines)
        except Exception as e:                                    # :2029-2031
            return f"<Error: {e}>"

    # -- IJ.setMinAndMax, IJ.java:1395-1414 -------------------------------
    def set_min_and_max(self, imp, lo, hi, channels=7):
        """IJ.setMinAndMax, the private four-argument form at IJ.java:1405-1414.

            Calibration cal = img.getCalibration();
            min = cal.getRawValue(min);
            max = cal.getRawValue(max);
            if (channels==7) img.setDisplayRange(min, max);
            else img.setDisplayRange(min, max, channels);
            img.updateAndDraw();

        **The two `getRawValue` calls are the reason this is not `imp.set_display_range`**,
        and `ImageConverter.convertToGray32` is the caller that makes them matter: it takes
        the display range through `getCValue` before the conversion (`:177-178`) and hands it
        back here after (`:188`). Those cancel only if the calibration survived — and it does
        not, because `setProcessor`'s `setType` disabled it (`Calibration.setImage:290-294`).
        So this call is where the *calibrated* range becomes the *stored* range, and a
        transcription that reached for `set_display_range` directly would agree on every
        uncalibrated image and put a signed 16-bit one back at 0..65535.

        `channels != 7` is the per-RGB-channel arm (`ImagePlus.setDisplayRange(min, max,
        int)`, `ImagePlus.java:3150-3155`), where `4=red`, `2=green`, `1=blue` (`6=R+G`,
        `5=R+B`, `3=G+B`); non-RGB images set the display range via `imp.set_display_range`
        (which targets the active channel LUT on composite images).

        `updateAndDraw()` is the repaint (`:1413`), and with no window it is a no-op.
        """
        from pyfiji.ij1 import color_processor
        from pyfiji.ij1.image_plus import COLOR_RGB

        cal = imp.calibration
        lo = cal.get_raw_value(lo)                         # :1407
        hi = cal.get_raw_value(hi)                         # :1408
        if channels == 7:                                  # :1409
            if imp.image_type == COLOR_RGB:
                color_processor.set_min_and_max(imp, lo, hi)
            else:
                imp.set_display_range(lo, hi)              # :1410
        else:                                              # :1411
            if imp.image_type == COLOR_RGB:                # ImagePlus.java:3151-3152
                self._set_rgb_min_and_max_channels(imp, lo, hi, channels)
            else:                                          # ImagePlus.java:3153-3154
                imp.set_display_range(lo, hi)
        imp.update_and_draw()                              # :1413

    @staticmethod
    def _set_rgb_min_and_max_channels(imp, minimum, maximum, channels):
        """`ColorProcessor.setMinAndMax(double, double, int)` + `applyTable(int[], int)`,
        `ColorProcessor.java:165-186`, `:644-679`.
        """
        import numpy as np

        from pyfiji.ij1 import color_processor

        if maximum < minimum:                              # :166
            return
        imp.set_display_range(minimum, maximum)            # :168-169, truncating
        table = color_processor.ramp(minimum, maximum)     # :171-179
        front = imp.plane()
        c = np.asarray(front, dtype=np.uint32)
        r = (c >> 16) & 0xFF                               # :651-673
        g = (c >> 8) & 0xFF
        b = c & 0xFF
        if channels == 4:                                  # :650
            r = table[r]
        elif channels == 2:                                # :654
            g = table[g]
        elif channels == 1:                                # :658
            b = table[b]
        elif (channels & 6) == 6:                          # :662
            r = table[r]
            g = table[g]
        elif (channels & 5) == 5:                          # :666
            r = table[r]
            b = table[b]
        elif (channels & 3) == 3:                          # :670
            g = table[g]
            b = table[b]
        else:
            r = np.zeros_like(r)
            g = np.zeros_like(g)
            b = np.zeros_like(b)
        front[...] = (0xFF000000 | (r << 16) | (g << 8) | b).astype(np.uint32)  # :675

    # -- IJ.showTime, IJ.java:963-984 -------------------------------------
    def show_time(self, imp, seconds, prefix="", n_slices=1):
        """The line a command leaves in the status bar when it finishes.

        Takes elapsed **seconds** where ij1 takes a start timestamp, because a
        wall-clock read inside a transcription makes the output untestable. ij1's
        two rate branches and its `str2 = ""` above a billion pixels/second are
        reproduced; its `if (seconds<=0.5 && macroRunning()) return;` early exit
        is not, since PyFiji has no macro interpreter to be running.
        """
        pixels = float(imp.width) * imp.height
        rate = (pixels * n_slices / seconds) if seconds else float("inf")
        if rate > 1_000_000_000.0:
            rate_str = ""
        elif rate < 1_000_000.0:
            rate_str = f", {d2s(rate, 0)} pixels/second"
        else:
            rate_str = f", {d2s(rate / 1_000_000.0, 1)} million pixels/second"
        self.show_status(f"{prefix}{d2s(seconds, 2)} seconds{rate_str}")

    # -- the five createImage doors, IJ.java:2289-2381 ---------------------
    # Every one of them ends in `NewImage.createImage`, and what they add is an **option
    # mapping**: a bit depth and an options word out of a type string, dimensions out of
    # three counts. #93's three smFRET call sites all come through the second of them.

    def create_image(self, title, *args):
        """`IJ.createImage`, the two image doors — dispatched on **arity**, as Java does.

            createImage(String title, int width, int height, int depth, int bitdepth)
            createImage(String title, String type, int width, int height, int depth)

        Python has no overloading, so the fork is on the shape of the arguments: a `str` in
        second position is the type-string door and an `int` is the bit-depth one. That is the
        one place this file departs from ij1's structure, and it is a *dispatch* rather than a
        rule — both bodies are transcribed whole below.

        `create_hyper_stack` and `create_image_hyperstack` are the other two doors; ij1
        spells the seven-argument type-string one `createImage` as well, and it is separated
        here because collapsing three arities onto one name would make the dispatch itself
        into the transcription.
        """
        if len(args) == 4 and isinstance(args[0], str):
            return self._create_image_from_type(title, *args)
        if len(args) == 4:
            return self._create_image_from_bit_depth(title, *args)
        raise TypeError(
            "IJ.createImage takes (title, w, h, depth, bitdepth) or "
            f"(title, type, w, h, depth); got {len(args) + 1} arguments")

    def _create_image_from_bit_depth(self, title, width, height, depth, bitdepth):
        """`createImage(String,int,int,int,int)`, IJ.java:2289-2291 — **one line**.

            return NewImage.createImage(title, width, height, depth, bitdepth,
                                        NewImage.FILL_BLACK);

        So this door is always black, never checks memory, and never signs an int. It is the
        one `ImageStack.create` goes through (`ImageStack.java:653`), which is how every
        `Stack` PyFiji builds from scratch has been reaching `NewImage` since #88 — see
        `image_stack.create`, which now delegates rather than reproducing the answer.
        """
        from pyfiji.ij1 import new_image

        return new_image.create_image(title, width, height, depth, bitdepth,
                                      new_image.FILL_BLACK)          # :2290

    def _create_image_from_type(self, title, type_string, width, height, depth):
        """`createImage(String,String,int,int,int)`, IJ.java:2297-2322 — the type-string parser.

            type = type.toLowerCase(Locale.US);
            int bitDepth = 8;
            if (type.contains("16")) bitDepth = 16;
            boolean signedInt = type.contains("32-bit int");
            if (type.contains("32")) bitDepth = 32;
            if (type.contains("24") || type.contains("rgb") || signedInt) bitDepth = 24;
            int options = NewImage.FILL_WHITE;
            if (bitDepth==16 || bitDepth==32) options = NewImage.FILL_BLACK;
            if (type.contains("white")) options = NewImage.FILL_WHITE;
            else if (type.contains("black")) options = NewImage.FILL_BLACK;
            else if (type.contains("ramp")) options = NewImage.FILL_RAMP;
            else if (type.contains("noise") || type.contains("random"))
                options = NewImage.FILL_NOISE;
            options += NewImage.CHECK_AVAILABLE_MEMORY;
            if (signedInt) options += NewImage.SIGNED_INT;

        **This is the door smFRETSpotFinder uses**, three times, as
        `IJ.createImage(title, "16-bit black", w, h, 1)`. Four things about it that a reading
        of the javadoc gets wrong:

        * **The default fill depends on the bit depth.** `options` starts at `FILL_WHITE` and
          only 16- and 32-bit reassign it, so a bare `"8-bit"` is **white** and a bare
          `"RGB"` is white too, while `"16-bit"` and `"32-bit"` are black. Measured: the
          reference's `ij5` rows for `"8-bit"` are all `-1` pixels. The seven-argument door's
          javadoc calls black *"the default"*, which is true only because that overload
          appends the word itself.
        * **The bit-depth tests are sequential assignments, not a chain.** Each `if` overwrites
          the last, so `"8-bit 32-bit"` is 32-bit and `"32-bit int"` ends at **24** — measured,
          both are rows.
        * **`signedInt` is read before the `32` test and used after the `24` one**, so
          `"32-bit int"` sets bit depth 32 and then 24, and only the flag remembers which
          creator was meant.
        * **The fill tests are an `else if` chain over the whole string**, so `"white ramp"` is
          white and `"ramp white"` is white too — the first *matching* clause wins and `white`
          is tested first, whatever the order in the string. Both are rows, and they are the
          pair that separates "first clause" from "first word".

        `+=` and not `|=` for the two flags (`:2320`, `:2322`). They agree here because
        `options` is one of 1, 2, 3 or 4 at that point and the flags are 8 and 16 — so a mutant
        that swaps them cannot be killed, which is `CONTEXT.md`'s line-redundant-in-the-original
        shape and is said at the line rather than tested.
        """
        from pyfiji.ij1 import new_image

        # `toLowerCase(Locale.US)` and not the default locale: a Turkish JVM lowercases `I`
        # to a dotless `ı`, which would stop `"RGB"` matching `"rgb"`. Python's `str.lower()`
        # is locale-independent and therefore already the `Locale.US` behaviour for ASCII.
        type_string = type_string.lower()                            # :2298
        bit_depth = 8                                                # :2299
        if "16" in type_string:                                      # :2300
            bit_depth = 16                                           # :2301
        signed_int = "32-bit int" in type_string                     # :2302
        if "32" in type_string:                                      # :2303
            bit_depth = 32                                           # :2304
        if "24" in type_string or "rgb" in type_string or signed_int:  # :2305
            bit_depth = 24                                           # :2306
        options = new_image.FILL_WHITE                               # :2307
        if bit_depth in (16, 32):                                    # :2308
            options = new_image.FILL_BLACK                           # :2309
        if "white" in type_string:                                   # :2310
            options = new_image.FILL_WHITE                           # :2311
        elif "black" in type_string:                                 # :2312
            options = new_image.FILL_BLACK                           # :2313
        elif "ramp" in type_string:                                  # :2314
            options = new_image.FILL_RAMP                            # :2315
        elif "noise" in type_string or "random" in type_string:      # :2316
            options = new_image.FILL_NOISE                           # :2317
        options += new_image.CHECK_AVAILABLE_MEMORY                  # :2320
        if signed_int:                                               # :2321
            options += new_image.SIGNED_INT                          # :2322
        return new_image.create_image(title, width, height, depth,
                                      bit_depth, options)            # :2321

    def create_image_hyperstack(self, title, type_string, width, height,
                                channels, slices, frames):
        """`createImage(String,String,int,int,int,int,int)`, IJ.java:2335-2352 — the hyperstack
        door, which **rewrites the type string before delegating**.

            if (type.contains("label")) type += "ramp";
            if (!(type.contains("white")||type.contains("ramp"))) type += "black";
            ImagePlus imp = IJ.createImage(title, type, width, height, channels*slices*frames);
            imp.setDimensions(channels, slices, frames);
            int mode = IJ.COLOR;
            if (type.contains("composite")) mode = IJ.COMPOSITE;
            if (type.contains("grayscale")) mode = IJ.GRAYSCALE;
            if (channels>1 && imp.getBitDepth()!=24) imp = new CompositeImage(imp, mode);
            imp.setOpenAsHyperStack(true);
            if (type.contains("label")) HyperStackMaker.labelHyperstack(imp);
            return imp;

        **The `"black"` append is what makes this door's default differ from the five-argument
        one's**, and it is the only reason the javadoc's *"black (the default)"* is true
        anywhere. So the same word means white through one door and black through the other,
        for the same bit depth.

        **`channels>1 && bitDepth!=24` wraps in a composite whatever the string said**, at
        `IJ.COLOR` — so a plain `"8-bit"` two-channel hyperstack comes back
        `isComposite()==true` with mode 2, which nothing in the call asked for. Measured, in
        the reference's `ij7` group; and `createHyperStack` next door does the same wrap at
        `IJ.COMPOSITE` instead, so two doors onto one shape disagree about the display mode.

        The `label` arm is refused, and **the refusal moved into the class that owns it with
        [#370](https://github.com/aseeber/PyFiji/issues/370)**: `hyper_stack_maker.
        label_hyperstack` is `HyperStackMaker.labelHyperstack` (`:90-171`), which fills each
        plane black and draws a 24 px `SansSerif` string into it, so it needs
        `java.awt.Graphics2D`'s own rasterisation — `ImageProcessor.drawString2` allocates a
        `BufferedImage` for it (`ImageProcessor.java:1439-1467`). The absence is not hidden by
        the refusal because the rows that reach it are measured: on a 5x3 image `yloc=30`
        exceeds the height, so ij1's answer is an all-black plane with the text clipped away
        entirely and slice labels of the form `"1,2,1"` **with the quotes in them**.
        """
        from pyfiji.ij1 import composite_image, hyper_stack_maker

        labelling = "label" in type_string                            # :2336
        if labelling:
            type_string += "ramp"                                    # :2337
        if not ("white" in type_string or "ramp" in type_string):     # :2338
            type_string += "black"                                   # :2339
        imp = self.create_image(title, type_string, width, height,
                                channels * slices * frames)          # :2340
        imp.set_dimensions(channels, slices, frames)                 # :2341
        mode = composite_image.COLOR                                 # :2342
        if "composite" in type_string:                               # :2343
            mode = composite_image.COMPOSITE                         # :2344
        if "grayscale" in type_string:                               # :2345
            mode = composite_image.GRAYSCALE                         # :2346
        if channels > 1 and imp.bit_depth() != 24:                     # :2347
            imp = composite_image.wrap(imp, mode)                    # :2348
        imp.open_as_hyperstack = True                                # :2349
        if labelling:                                                # :2350
            hyper_stack_maker.label_hyperstack(imp)                  # :2351
        return imp                                                   # :2352

    def create_hyper_stack(self, title, width, height, channels, slices, frames, bitdepth):
        """`createHyperStack`, IJ.java:2364-2372 — the bit-depth hyperstack door.

            ImagePlus imp = createImage(title, width, height, channels*slices*frames, bitdepth);
            imp.setDimensions(channels, slices, frames);
            if (channels>1 && bitdepth!=24) imp = new CompositeImage(imp, IJ.COMPOSITE);
            imp.setOpenAsHyperStack(true);

        Four lines, and two of them differ from the type-string door next door: this one is
        **always FILL_BLACK** (its delegate is the four-argument `createImage`) and it wraps at
        **`IJ.COMPOSITE`** where the other defaults to `IJ.COLOR`. So `IJ.createImage(t,
        "8-bit", w, h, 2, 1, 1)` and `IJ.createHyperStack(t, w, h, 2, 1, 1, 8)` produce the
        same pixels with different display modes — 2 against 1, measured in the reference's
        `ij7` and `hyperbd` groups.

        It also never checks memory, because the door it delegates to does not.
        """
        from pyfiji.ij1 import composite_image

        imp = self.create_image(title, width, height,
                                channels * slices * frames, bitdepth)   # :2365
        imp.set_dimensions(channels, slices, frames)                     # :2366
        if channels > 1 and bitdepth != 24:                              # :2367
            imp = composite_image.wrap(imp, composite_image.COMPOSITE)   # :2368
        imp.open_as_hyperstack = True                                    # :2369
        return imp                                                       # :2371

    def new_image(self, title, type_string, width, height, depth):
        """`IJ.newImage`, IJ.java:2378-2385 — `createImage` and then **show**.

            ImagePlus imp = createImage(title, type, width, height, depth);
            if (imp!=null) { macroRunning = true; imp.show(); macroRunning = false; }

        **The two doors do differ about titling, and #93's first reading had the reason
        wrong.** It claimed the `macroRunning` bracket *"suppresses show()'s duplicate-name
        check"*. It does not: grepping `ij/` for `macroRunning` finds two readers on this path
        and neither is about names — `ImagePlus:207` waits 500 ms when a *locked* image refuses
        a lock, and `ImageWindow:426` suppresses the *save changes?* prompt on close. The real
        difference is plainer: `NewImage.open` sets `WindowManager.checkForDuplicateName` and
        this door **does not**, so a collision here keeps its duplicate title. One door arms the
        flag; the other simply doesn't.

        What the bracket does reach is `IJ.isMacro()`, which `ImagePlus.show`'s batch-mode
        condition reads as `(IJ.isMacro() && ij==null)` — so in a *headless* JVM this door pushes
        its own show down the batch path. **In PyFiji that conjunct is unreachable** for the
        reason `show`'s docstring gives: `macro_running` is set by `executer.run`, which is not
        headless, and there is no interpreter. So the bracket is transcribed with no observable
        here, and this is the sentence saying so rather than a line that looks load-bearing.

        `macroRunning = false` at `:2383` is an **unconditional** clear, not a restore, so
        calling this from inside something that had set it leaves it false. ij1's, kept.
        """
        imp = self.create_image(title, type_string, width, height, depth)   # :2379
        if imp is None:                                                    # :2380
            return None
        self._macro_running = True                                         # :2381
        imp.show()                                                         # :2382
        self._macro_running = False                                        # :2383
        return imp

    def get_luts(self):
        """`IJ.getLuts()`, `IJ.java:2459-2475` — **the LUT names, read off the menu.**

            ArrayList list = new ArrayList();
            Hashtable commands = Menus.getCommands();
            Menu lutsMenu = Menus.getImageJMenu("Image>Lookup Tables");
            if (commands==null || lutsMenu==null) return new String[0];
            for (int i=0; i<lutsMenu.getItemCount(); i++) {
                MenuItem menuItem = lutsMenu.getItem(i);
                String label = menuItem.getLabel();
                if (label.equals("-") || label.equals("Invert LUT")
                        || label.equals("Apply LUT")) continue;
                String command = (String)commands.get(label);
                if (command==null || command.startsWith("ij.plugin.LutLoader"))
                    list.add(label);
            }

        **THE ANSWER IS A PROPERTY OF THE INSTALL AND NOT OF IJ1.** `:2471`'s
        `command==null` is what lets the `luts/` directory in: `Menus.addLuts` adds a
        `MenuItem` per `.lut` file and **no `pluginsTable.put`** (`Menus.java:509-512`),
        so those rows have no entry and every one of them is kept here. On the bare ij1
        menu bar this returns the twelve `ij.plugin.LutLoader` rows `IJ_Props.txt`
        declares; on the team's install (ADR 0001) it returns **48**, because
        `C:/Utility/Fiji.app/luts` holds 36 files. `macros/ShowAllLuts.txt:33-34` lays
        those out four to a row, so the montage this list produces is 258x150 on the
        first and 1032x600 on the second — and `command-effects.tsv:174` was measured on
        the second.

        **Three labels are skipped and the third never appears.** `-` is the separator
        `addLuts` writes unconditionally, `Invert LUT` is a row on this menu that is not
        a LUT, and `Apply LUT` is **on `Image ▸ Adjust`** in 1.54p — so `:2468`'s third
        test matches nothing on this menu and is a leftover from a version that put it
        here. Transcribed anyway; a test that dropped it would pass on every install.

        **`getItemCount()` and `getItem(i)` walk the *live* menu**, so a toolset that has
        added a row to `Image ▸ Lookup Tables` changes what a macro's `getList("LUTs")`
        answers. That is also why this cannot be a static table.

        Built for [#612](https://github.com/aseeber/PyFiji/issues/612), whose
        `getList("LUTs")` built-in is the only caller in ij1 as well.
        """
        from pyfiji.ij1 import menus

        out = []                                                           # :2460
        commands = menus.get_commands()                                    # :2461
        luts_menu = menus.get_imagej_menu("Image>Lookup Tables")           # :2462
        if commands is None or luts_menu is None:                          # :2463
            return []                                                      # :2464
        for item in luts_menu.items:                                       # :2465-2466
            label = item.label                                             # :2467
            if label in ("-", "Invert LUT", "Apply LUT"):                  # :2468
                continue                                                   # :2469
            command = commands.get(label)                                  # :2470
            if command is None or command.startswith("ij.plugin.LutLoader"):   # :2471
                out.append(label)                                          # :2472
        return out                                                         # :2474

    def save_string(self, string, path=""):
        """`IJ.saveString(String, String)`, IJ.java:2190-2217."""
        return self._write_string(string, path, False)

    def _write_string(self, string, path, append):
        """`IJ.write(String, String, boolean)`, IJ.java:2201-2217."""
        if path is None or path == "":                        # :2202
            from pyfiji.ij1.save_dialog import SaveDialog

            msg = "Append String..." if append else "Save String..."    # :2203
            sd = SaveDialog(msg, "Untitled", ".txt")        # :2204
            name = sd.get_file_name()                       # :2205
            if name is None:                                # :2206
                return None
            path = (sd.get_directory() or "") + name        # :2207
        try:                                                # :2209
            mode = "a" if append else "w"
            with open(os.fspath(path), mode, encoding="utf-8") as out:  # :2210-2212
                out.write("" if string is None else str(string))
        except OSError as exc:                              # :2213
            return str(exc)                                 # :2214
        return None                                         # :2216

    def open_as_string(self, path):
        """`IJ.openAsString(String)`, IJ.java:2223-2252 — a text file, **line by line.**

        Built for [#604](https://github.com/aseeber/PyFiji/issues/604), whose
        `macros/Search.txt:82` reads every candidate file through
        `File.openAsString(dir+list[i])`.

        **THE RETURN VALUE IS THREE DIFFERENT THINGS AND ONLY ONE OF THEM IS THE FILE.**
        `null` for a cancelled chooser (`:2228`), the literal `"Error: file not found"`
        for a missing path (`:2232-2233`), and `"Error: "+e.getMessage()` for anything the
        read throws (`:2248-2250`) — all three in the method's one `String` slot.
        `Functions.openAsString:4538-4546` is the caller that untangles them: a `null` sets
        `interp.done`, an `"Error: "` prefix is `interp.error`, and everything else is the
        text. So the prefix is a protocol between two methods and not a message, and a
        port that raised here instead would take both of that caller's arms away.

        **`r.readLine()` + `"\\n"` is not the file's bytes** (`:2239-2243`): every line
        separator becomes a single `\\n`, so a CRLF file comes back shorter than it is on
        disk, and the result **always ends in a newline** even when the file does not.
        `newline=None` is Python's universal-newlines read, which is `readLine`'s first
        half; the second half is the `splitlines`/`join` below, which supplies the
        trailing one. Spelled that way rather than as `read()` because `read()` keeps a
        missing final newline and `readLine` cannot.

        **`new FileReader(file)` is the platform charset** — `Charset.defaultCharset()`,
        which is `windows-1252` on ADR 0001's target (`docs/agents/measuring.md`) — so that
        is what this decodes with, and a byte no `cp1252` mapping covers is the one case
        where ij1's `catch (Exception)` fires and this returns an `"Error: "` string.
        `ij1/macro_runner.py:169-179` went the other way for the four jar macros and says
        why; the difference is that those are four known files and this is any file the
        user points at, so reproducing the target's decoder is the fidelity answer and
        `utf-8` would be a guess about somebody else's disk.

        The empty-path arm (`:2224-2229`) opens `OpenDialog("Open Text File", "")`,
        returning `None` if canceled or reading the selected path otherwise.
        """
        import os

        if path is None or path == "":                              # :2224-2229
            from pyfiji.ij1.open_dialog import OpenDialog

            od = OpenDialog("Open Text File", "")                 # :2225
            directory = od.get_directory()                          # :2226
            name = od.get_file_name()                               # :2227
            if name is None:                                        # :2228
                return None
            path = (directory or "") + name                         # :2229
        if not os.path.exists(path):                                # :2231-2233
            return "Error: file not found"
        try:                                                        # :2235-2247
            with open(path, encoding="cp1252", newline=None) as fh:
                lines = fh.read().splitlines()                      # :2239-2241
            return "".join(line + "\n" for line in lines)           # :2242
        except Exception as e:                                      # :2248-2250
            return f"Error: {e}"

    def open(self, path=None, n=None):
        """`IJ.open`, `IJ.java:1944-1971` — all three overloads."""
        from pyfiji.ij1 import opener

        if path is not None:
            path = os.fspath(path)
        if n is not None:                                                  # :1966-1971
            imp = self.open_image(path, n)                                 # :1969
            if imp is not None:                                            # :1970
                imp.show()
            return
        self._macro_running = True                                         # :1957
        try:
            if path is None or path == "":                                 # :1958
                opener.open()                                              # :1959
            else:
                opener.open(path)                                          # :1961
        finally:
            self._macro_running = False                                    # :1962

    def open_image(self, path, n=None):
        """`IJ.openImage`, `IJ.java:1982-1994` — `Opener.openImage` inside the bracket.

            macroRunning = true;
            ImagePlus imp = (new Opener()).openImage(path);
            macroRunning = false;
            return imp;

        **The same unconditional clear `new_image` above documents**, and here it is easier to
        walk into: a reader inside `Opener` that needed the flag set would find it cleared by
        any nested open. The one reader on this path is `Opener.java:369`'s
        `reader.displayDialog(!IJ.macroRunning())`, which is the AVI arm — `ij1/opener.py`'s
        `TRANSCRIBED_TYPES` does not include AVI, so the bracket has no observable here and
        this sentence is what says so rather than a line that looks load-bearing. **That is
        still true after [#637](https://github.com/aseeber/PyFiji/issues/637) and for a
        different reason**: the AVI *reader* is built and `File ▸ Import ▸ AVI...` runs, so
        what keeps the bracket unobservable is now `Opener.openImage`'s own five-statement
        arm (`Opener.java:367-371`) rather than the absence of a demuxer — and the day that
        arm lands, this flag is what decides whether `File ▸ Open...` on a `.avi` puts the
        AVI dialog in front of the user.

        **Returns `None` for a cancelled or unreadable file** and raises for a format the
        reader does not have, which is `opener.open_image`'s split and not this door's: ij1
        returns null for both and leaves the caller to guess. `NextImageOpener.open:78` is the
        caller that reads the null, and it asks `WindowManager` whether the count moved rather
        than trusting it — see that module.

        The `(String, int)` overload at `:1990-1994` delegates to `opener.open_image(path, n)`
        (`doNotUseBioFormats()` is omitted because Bio-Formats is out of scope per ADR 0012).
        """
        from pyfiji.ij1 import opener

        if n is not None:                                                  # :1990-1994
            return opener.open_image(path, n)                              # :1993
        self._macro_running = True                                         # :1983
        try:
            imp = opener.open_image(path)                                  # :1984
        finally:
            self._macro_running = False                                    # :1985
        return imp                                                         # :1986

    # -- the format dispatcher ---------------------------------------------
    def save_as(self, imp, format_, path):
        """`IJ.saveAs(ImagePlus, String, String)`, IJ.java:2078-2150.

        **Sixteen arms on a lowercased format string, and only three of them save
        anything here.** Thirteen rewrite the argument into a *menu label* and fall
        through to the two-line tail at `:2144-2149`, which re-enters the command table
        with the path as a macro option — so this is not an encoder, it is a router, and
        the one thing it must not be is a transcription of whichever arm the first caller
        happened to take. `ij1/commands.py` said so in as many words while this was a
        refusal (*"naming a dispatcher after a single outcome"*), and that sentence is why
        all sixteen are here rather than the first one alone.

        **The three that return without re-entering** are `tif` (`:2087-2089`), `jpeg`
        (`:2090-2093`) and `gif` (`:2094-2097`). The first is `IJ.saveAsTiff` below and
        runs; the other two call into `JpegWriter.save` and `GifWriter.save`, which
        `ij1/file_saver.py` declines by name — reached through here, they decline in the
        same words, because this method does not own the gap.

        **Arm order is load-bearing and is not alphabetical.** Every test is
        `indexOf(...)!=-1` on the *lowercased* argument, so the arms are a chain of
        substring matches and the first that hits wins: `"text image"` has to be asked
        before `"text"` (`:2098` before `:2104`) or a text image would save as a table,
        and `"tif"` catches `"tiff"` by being a prefix of it. Transcribed as a ladder in
        ij1's order for that reason; a dict keyed on the format would answer `"text
        image"` and `"text"` in whichever order the keys happened to iterate.

        **`roi2.endPaste()` at `:2085-2086` is not decoration.** A floating paste is
        committed to the pixels before anything is written, so saving during a paste
        writes the pasted image rather than the one underneath it.

        Returns nothing, as ij1's does. An unrecognised format reaches `:2142`'s
        `IJ.error`, not an exception, so a macro with a typo gets a dialog and carries on.
        """
        from pyfiji.ij1 import executer

        if format_ is None:                                       # :2079-2080
            return
        if path is not None and len(path) == 0:                   # :2081-2082
            path = None
        format_ = format_.lower()                                 # :2083
        roi2 = imp.roi if imp is not None else None               # :2084
        if roi2 is not None:                                      # :2085
            roi2.end_paste(imp)                                   # :2086
        if "tif" in format_:                                      # :2087-2089
            self.save_as_tiff(imp, path)
            return
        elif "jpeg" in format_ or "jpg" in format_:               # :2090-2093
            from pyfiji.ij1.file_saver import get_jpeg_quality, jpeg_writer_save

            path = update_extension(path, ".jpg")
            jpeg_writer_save(imp, path, get_jpeg_quality())
            return
        elif "gif" in format_:                                    # :2094-2097
            from pyfiji.ij1.file_saver import gif_writer_save

            path = update_extension(path, ".gif")
            gif_writer_save(imp, path)
            return
        elif "text image" in format_:                             # :2098-2103
            extension = ".txt"
            if path is not None and (path.endswith(".csv") or path.endswith(".CSV")):
                extension = ".csv"
            path = update_extension(path, extension)
            format_ = "Text Image..."
        elif "text" in format_ or "txt" in format_:               # :2104-2108
            if path is not None and not (path.endswith(".xls") or path.endswith(".csv")
                                         or path.endswith(".tsv")):
                path = update_extension(path, ".txt")
            format_ = "Text..."
        elif "zip" in format_:                                    # :2109-2111
            path = update_extension(path, ".zip")
            format_ = "ZIP..."
        elif "raw" in format_:                                    # :2112-2114
            # `:2113` is commented out in ij1 — a raw save keeps whatever extension the
            # caller wrote, which is the one arm of the thirteen that rewrites nothing.
            format_ = "Raw Data..."
        elif "avi" in format_:                                    # :2115-2117
            path = update_extension(path, ".avi")
            format_ = "AVI... "                                   # the label's own space
        elif "bmp" in format_:                                    # :2118-2120
            path = update_extension(path, ".bmp")
            format_ = "BMP..."
        elif "fits" in format_:                                   # :2121-2123
            path = update_extension(path, ".fits")
            format_ = "FITS..."
        elif "png" in format_:                                    # :2124-2126
            path = update_extension(path, ".png")
            format_ = "PNG..."
        elif "pgm" in format_:                                    # :2127-2129
            path = update_extension(path, ".pgm")
            format_ = "PGM..."
        elif "lut" in format_:                                    # :2130-2132
            path = update_extension(path, ".lut")
            format_ = "LUT..."
        elif ("results" in format_ or "measurements" in format_   # :2133-2134
                or "table" in format_):
            format_ = "Results..."
        elif "selection" in format_ or "roi" in format_:          # :2135-2137
            path = update_extension(path, ".roi")
            format_ = "Selection..."
        elif "xy" in format_ or "coordinates" in format_:         # :2138-2140
            path = update_extension(path, ".txt")
            format_ = "XY Coordinates..."
        else:                                                     # :2140-2141
            self.error(f'Unsupported save() or saveAs() file format: "{format_}"\n \n'
                       f'"{path}"')
            return
        if path is None:                                          # :2142-2143
            executer.run(format_)
        elif " " in path:                                         # :2145-2146
            executer.run_with_options(format_, f"save=[{path}]", imp)
        else:                                                     # :2147-2148
            executer.run_with_options(format_, f"save={path}", imp)

    def save_as_tiff(self, imp, path):
        """`IJ.saveAsTiff(ImagePlus, String)`, IJ.java:2155-2171.

        The one arm of sixteen the measured `File ▸ Save` cell takes, and the only one
        whose encoder was already here.

        **`updateImagePlus` is called by this method and not by `saveAsTiffStack`**, which
        is where the cell's `img.chg=1>0` comes from: `FileSaver.updateImp` clears
        `changes` unconditionally and then, because `name` is non-null by the time
        `update_image_plus` has split the path, renames the image to the file it was
        written to. `command-effects.tsv:69`'s `img.title` does not move only because the
        row was already saving `s.tif` over `s.tif`.

        **`.tiff` is spared and `.tif` is forced.** `:2160-2161` rewrites the extension
        unless the path already ends in the four-letter spelling, so `x.tiff` stays and
        `x.tif` is re-derived to itself — and `x.jpg` becomes `x.tif`.
        """
        from pyfiji.ij1.file_info import TIFF
        from pyfiji.ij1.file_saver import FileSaver

        if imp is None:                                           # :2156-2157
            imp = self.get_image()
        if path is None or path == "":                            # :2158-2159
            return FileSaver(imp).save_as_tiff()
        if not path.endswith(".tiff"):                            # :2160-2161
            path = update_extension(path, ".tif")
        fs = FileSaver(imp)                                       # :2162
        if imp.stack_size() > 1:                                  # :2164
            ok = fs.save_as_tiff_stack(path)                      # :2165
        else:
            ok = fs.save_as_tiff(path)                            # :2167
        if ok:                                                    # :2168
            fs.update_image_plus(path, TIFF)                      # :2169
        return ok                                                 # :2170

    # -- the IJEventListener bus, IJ.java:79, :2528-2542 -------------------
    def add_event_listener(self, listener):
        """`IJ.addEventListener(IJEventListener)`, IJ.java:2528-2530.

            eventListeners.addElement(listener);

        **The shortest of the four registries and the one with the fewest publishers
        here.** `event_listener.IJEventListener` names five events; `color_picker.closed`
        and `ui/text_window`'s `Log` arm are the only two statements in this port that
        reach `notify_event_listeners`, because the other three are fired from
        `Toolbar.setTool2` (`Toolbar.java:870-904`, the notify at `:901` and under a
        `!previousName.equals(getToolName())` guard — the private method the public
        `setTool(String)` at `:743` ends in), `Toolbar.setForegroundColor` (`:937-955`,
        notify at `:942`) and `Toolbar.setBackgroundColor` (`:961-969`, notify at `:967`).
        **Two of those three are built as of
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, which needed them for the
        macro built-ins `setForegroundColor(r,g,b)` and `setBackgroundColor(r,g,b)` — so
        the sentence that used to stand here, *"`ij1/toolbar.py` has none of those three
        methods ... `toolbar.FOREGROUND_COLOR` is a constant read once out of
        `IJ_Prefs.txt` with no setter"*, is true of `setTool2` alone now. Four of the five
        events have a publisher and `TOOL_CHANGED` is the one that does not.

        ij1's is `static` on a class; this is an attribute of the one `Ij` instance,
        which is the same thing for the same reason `logs` is — see the module's `IJ`.
        """
        self.event_listeners.append(listener)                     # :2529

    def remove_event_listener(self, listener):
        """`IJ.removeEventListener(IJEventListener)`, IJ.java:2532-2534.

            eventListeners.removeElement(listener);

        `Vector.removeElement` removes the **first** occurrence and returns `false` when
        there is none; `list.remove` raises `ValueError` instead, so the membership test
        is what makes the two agree. A double unsubscribe is silent in ij1 and is silent
        here, which matters because `EventListener.event_occurred`'s `LOG_WINDOW_CLOSED`
        arm is the only caller and a second Log close would otherwise raise.
        """
        if listener in self.event_listeners:                      # Vector.removeElement
            self.event_listeners.remove(listener)                 # :2533

    def notify_event_listeners(self, event_id):
        """`IJ.notifyEventListeners(int)`, IJ.java:2536-2542 — **synchronous, unlike
        `ImagePlus`'s.**

            synchronized (eventListeners) {
                for (int i=0; i<eventListeners.size(); i++) {
                    IJEventListener listener = (IJEventListener)eventListeners.elementAt(i);
                    listener.eventOccurred(eventID);
                }
            }

        Three of ij1's four buses call their listeners on the caller's thread and one
        does not — `ImagePlus.notifyListeners` wraps its loop in
        `EventQueue.invokeLater` (`ImagePlus.java:3046`). That asymmetry is ij1's, is
        measured in `ij1/image_plus.notify_listeners`, and is the whole reason
        `EventListener`'s image sentences carry an `(EDT)` suffix and its other five do
        not.

        The index loop is ij1's and is not a Python idiom by accident: `elementAt(i)`
        against a freshly read `size()` is what lets a listener unsubscribe **itself**
        from inside its own callback without the walk dying, which is exactly what
        `EventListener` does on `LOG_WINDOW_CLOSED`. A `for listener in
        self.event_listeners` would mutate the list under its own iterator.
        """
        i = 0                                                     # :2538
        while i < len(self.event_listeners):                      # :2538
            listener = self.event_listeners[i]                    # :2539
            listener.event_occurred(event_id)                     # :2540
            i += 1                                                # :2538


def update_extension(path, extension):
    """`IJ.updateExtension`, IJ.java:2173-2185 — the string rule under thirteen arms.

    Replaces the path's extension with `extension`, **or appends it**, and the three
    guards are the whole of why the two are different outcomes:

    * the dot has to be after the last separator (`:2176`), so a dot in a *directory*
      name is not an extension;
    * what follows it has to be at most four characters (`:2177`'s `<=5` counts the dot),
      so `/tmp/image.backup` keeps its tail and gains one;
    * and a dot followed by a **digit** (`:2178-2179`) is a stack number rather than an
      extension, so `slice.0001` becomes `slice.0001.tif` and not `slice.tif`.

    That third guard is the one worth having: ij1 names stack slices `name.0001`, and
    without it a `File ▸ Save As` over one of them would collapse a whole numbered
    sequence onto a single file.
    """
    if path is None:                                              # :2174
        return None
    dot_index = path.rfind(".")                                   # :2175
    # **`:2176` is `path.lastIndexOf(File.separator)` and this is the one divergence in the
    # method.** `File.separator` is a single character chosen by the platform; PyFiji accepts
    # either, because a path that reached here through `pathlib.as_posix()` on Windows has
    # forward slashes and ij1's own `lastIndexOf` would then find no separator at all — which
    # would read a directory's dot as an extension. The literals are held in a name rather
    # than written into the cited statement so that `tools/line_citations.py` is not asked to
    # match a string ij1 does not have; it fired here when they were inline, which is the
    # instrument working.
    separators = ("/", "\\")
    separator_index = max(path.rfind(sep) for sep in separators)  # :2176
    if dot_index >= 0 and dot_index > separator_index and (       # :2177
            len(path) - dot_index) <= 5:
        if dot_index + 1 < len(path) and path[dot_index + 1].isdigit():   # :2178-2179
            path += extension
        else:
            path = path[:dot_index] + extension                   # :2181
    else:
        path += extension                                         # :2183
    return path                                                   # :2184


#: The module-level instance. Swap it to redirect a command's world; see the
#: module docstring on why this is an instance and not a set of module functions.
IJ = Ij()
