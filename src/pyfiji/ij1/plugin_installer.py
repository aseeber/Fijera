"""TRANSCRIPTION — ij/plugin/PluginInstaller.java: `Plugins ▸ Install... `, and the one
static method the rest of ij1 borrows as a general-purpose fetch.

`PluginInstaller` is ij1's installer for plugins, macros and scripts — dropped on the
"ImageJ" window, opened through `Plugins ▸ Install... `, or handed to `install` by
`Opener.open` (`Opener.java:93`) and `Macro_Runner.downloadJar` (`Macro_Runner.java:338`).
[#48](https://github.com/aseeber/PyFiji/issues/48) brought the static
`download(String, String)` here alone, because `cacheSampleImages` calls it for each of the
36 samples (`URLOpener.java:169`);
[#339](https://github.com/aseeber/PyFiji/issues/339) is the **row**, and it brings `run`,
`install`, `download(File)`, `savePlugin`, `validExtension` and `errorMessage` down with it.

THE ROW STOPS AT `ij.io.SaveDialog`, ELEVEN LINES ABOVE THE GAP IT WAS PREDICTED TO STOP AT
===========================================================================================
[#315](https://github.com/aseeber/PyFiji/issues/315) left this row pre-answered in writing:
`PluginInstaller.java:97` is the third caller of `Menus.updateImageJMenus`, `tools/mechanism
_reach.py` declares that door, and `docs/wayfinder/help-rows.md:218` says so — *"already
sited and will land on `a menu bar that gains a row after the build`"*. **The siting is
right and the landing is wrong**, and the distance is eleven lines.

`install`'s destination fork (`:61-91`) is three-armed and its **fall-through is a second
chooser**. `:63` sends a `.jar` with no underscore to `plugins/jars`; `:72` sends a name
ending `tool.ijm`/`tool.txt`/`tool.class`/`tool.jar` to `plugins/Tools`; and `:85`'s
`if (dir==null)` catches everything else with `new SaveDialog("Save Plugin, Macro or
Script...", …)` at `:86`. Both of the arms that skip it are selected by the **file's own
name** — so the arm a click takes is decided by what the user picked out of the *first*
dialog, and for every name that is neither a library jar nor a tool, `:86` is where the
click stops. `DESTINATION_SHAPES` below spells one name per shape the fork distinguishes and
`tests/test_plugin_installer.py` drives `install` on each.

So the row was `NeedsMechanism` on `ij.io.SaveDialog` — the mechanism
[#449](https://github.com/aseeber/PyFiji/issues/449) put `File ▸ Save As`' eleven
`ij.plugin.filter.Writer` rows under — and `Menus.updateImageJMenus()` at `:97` was its
**second** gap rather than its
first. That is ADR 0018 §3's rule doing its work from a new direction: the wrong gap here
would not have named a wrong *class*, it would have named the right class eleven lines too
deep, and sent a reader to a mechanism whose arrival would not move the row.

AND BOTH OF THOSE HAVE NOW BEEN BUILT, WHICH IS WHAT LEFT A RULING UNDERNEATH
=============================================================================
[#482](https://github.com/aseeber/PyFiji/issues/482) built the chooser and the row did not
move; [#529](https://github.com/aseeber/PyFiji/issues/529) built the rebuild at `:97` and the
row did not move again. **Every statement of `install` now has a counterpart in this
package** — `ij1/save_dialog.py` is `:86`'s subject, `menus.plugins_path` is the read it
takes as an argument, `save_plugin` below is `:93`, and `menus.update_imagej_menus` is `:97`.
What is in front of all three arms of the fork is therefore no longer an absence at all: it
is the question of whether PyFiji may write a file into the *measured install's* `plugins/`
folder, which ADR 0017 does not answer because ADR 0017 is about reading one.

`NOT_TRANSCRIBED_SENTENCE` below is where that is published, `DIRECTORY_ARM_SENTENCE` is the
two arms' half of it, and #529's issue is where the question is asked. **The refusal
statement is `:86` and has been since #339**, through four accounts of what is in front of it
— `ij.io.SaveDialog`, then two spellings of the menu rebuild, now a ruling — which is the
clearest specimen this tree has of ADR 0018 §3's rule that a refusal names the *first*
absence on a path and not the deepest thing on it.

WHAT THE COMMITTED CELL GRADES, AND IT IS THE ONE ARM THAT NEEDS NOTHING
=======================================================================
`docs/wayfinder/command-effects.tsv:410` records this row as `THREW` on both specimens with

    log=Plugin Installer: File name must end in ".txt", ".ijm", ".js", ".bsh", ".class",
        ".jar", ".zip", ".java" or ".py". \n ; threw=java.lang.RuntimeException: Macro canceled

That is `run`'s `:22-24` end to end and **it never enters `install`**. The harness drives
every row as `IJ.run(label, "path=<tmp>/o.tif")` (`docs/wayfinder/the-macro-fork.md` §2), so
`OpenDialog`'s macro arm decoded `o.tif` (`OpenDialog.java:37-45`), `.tif` is not in
`VALID_EXTENSIONS`, and `IJ.error` logged `errorMessage()` and aborted.

**Every one of those three statements is in this port already**, which makes the one arm the
reference measured the one arm that was never missing: `ij1/open_dialog.py`'s macro arm is
`#43`'s, `error_message` below reproduces the recorded string byte for byte, and `IJ.error`
records-and-aborts (`ij/ij.py`). The cell is therefore *reproducible* and says nothing at all
about the gap — the mirror of [#318](https://github.com/aseeber/PyFiji/issues/318), where the
only arm the reference measured was the arm an absence decided.

Two halves of that cell are ij1's and not PyFiji's, and both are recorded rather than
chased. `wins=Results|Log` is the `Log` window `IJ.log` opens, which no PyFiji command draws.
And `threw=...Macro canceled` is `Macro.abort()` **unwinding**, which it does only on a
thread whose name ends `Macro$` (`Macro.java:71-78`); PyFiji names a command thread after its
command, so `ij1/macro.abort` sets the flag and nothing raises — its own docstring is where
that divergence is argued and this module does not restate it.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* **`:86`, the `SaveDialog`.** The row's answer, and `MENU_GAPS` at the bottom of this file
  is where it is published.
* **`:64` and `:73`, the two directory arms — refused *above* their `mkdir` and not below
  it.** `tools/write_census.py:281` records both as `mkdir` under `Menus.getPlugInsPath()`.
  The reason used to be that neither arm could reach the `savePlugin` at `:93` the directory
  exists for, because `:97` stopped them, so a transcription that created `plugins/jars` and
  then refused would leave a write with no read. **#529 built `:97` and the reason changed
  without the line moving**: the `mkdir` is itself a write into the measured install, so it is
  on the far side of exactly the ruling the file below it waits on, and refusing above it is
  the only place that does not pre-empt the answer. **Declared divergence**: ij1 writes then
  stops, this stops then would have written.
* **`:80`, `getToolName`.** `ij.macro.Tokenizer`, `Program`, `Symbol` and `MacroConstants` —
  four classes of a package whose only module here is `ij1/macro.py`, which holds two static
  fields and no parser. Named rather than stubbed (`CONTEXT.md`'s twelfth caution) and
  **unreachable from `install`**, because the arm that would call it refuses at `:73` above
  it; `get_tool_name` below says so in its own docstring rather than carrying a comment that
  claims otherwise.
* **`:95-96`, the `.java` arm's `IJ.runPlugIn("ij.plugin.Compiler", …)`**, and `:98-106`, the
  tool autorun's `Macro_Runner` and `IJ.run(name)`. All three are below `savePlugin` and so
  below every refusal here. `ij1/compiler.py` is the first's target and
  `docs/adr/0018-refusal-classes.md`'s #151 addendum is where its three arms are ruled.

WHY `download` AND `url_file` STAY MODULE-LEVEL AND THE REST IS A CLASS
======================================================================
`download(String, String)` is ij1's one `static` member (`:152`) and fifteen files address it
as `plugin_installer.download`; `url_file` is the helper PyFiji needs for `URL.getFile()`.
The six members #339 adds are instance methods of a `PlugIn`, so they are methods —
`roi_scaler`'s arrangement, where `scale` is module-level and `RoiScaler.run` is not.
`valid_extension` and `error_message` are the exception: ij1 has them `private` and they read
no instance state, and the committed cell grades the second of them, so a test that had to
construct the `PlugIn` to reach it would be constructing an object to ask a question about a
string.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit
from urllib.request import urlopen

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `:153` — 50 MB, and it is a *fallback length* rather than a cap on the transfer.
#: It is only ever used when the server sends no `Content-Length`, in which case ij1
#: allocates 50 MB up front and trims to what arrived. Every one of the 36 samples
#: sends a length, so this is unreached from `Cache Sample Images ` and transcribed
#: anyway: the name `maxLength` reads like a limit and the code does not use it as one.
MAX_LENGTH = 52428800

#: `:14` — `public static final String[] validExtensions`, in ij1's order, which is the
#: order `error_message` reads back and therefore the order the committed cell records.
#: **Nine, and `.py` is the last of them**, which is why the recorded sentence ends
#: *`".java" or ".py".`* — `errorMessage`'s two special cases are the last two indices.
VALID_EXTENSIONS = (".txt", ".ijm", ".js", ".bsh", ".class", ".jar", ".zip", ".java", ".py")

#: `:35-36` — `isTool`'s four suffixes. **Tested against the lower-cased *path* and not
#: against the file's name**, so a directory component ending `tool.jar` would decide it;
#: `install` keeps that distinction rather than folding the two tests together.
TOOL_SUFFIXES = ("tool.ijm", "tool.txt", "tool.class", "tool.jar")

#: `:37` — `isMacro`, read in exactly one place: `:79`'s guard over `getToolName`. So it
#: changes nothing except for a name that is *also* a tool, which is what makes the
#: `Arrow_Tool.ijm` and `Arrow_Tool.class` shapes below two different arms.
MACRO_EXTENSIONS = (".txt", ".ijm")

#: `:64`, `:73` — the two subdirectories of `Menus.getPlugInsPath()` the fork can choose,
#: spelled because `:73` appends a separator and `:64` does not. That asymmetry is ij1's and
#: it is visible: `new File(dir, name)` at `:93` is separator-agnostic, so nothing downstream
#: reads the difference and both arms land in the right place anyway.
JARS_SUBDIRECTORY = "jars"
TOOLS_SUBDIRECTORY = "Tools"

#: One file name per shape `install`'s destination fork (`:61-91`) distinguishes, paired with
#: the arm it lands in. **Spelled and not generated**: a generator over `VALID_EXTENSIONS`
#: would reproduce whatever rule its author believed, and the rule is the thing under test.
#:
#: `tests/test_plugin_installer.py` drives `install` on every one of these and asserts the arm
#: from the refusal it gets, so the table is graded from both ends — `imagej_updater.UPDATE
#: _IMAGEJ_MENUS`' arrangement, and for the reason #319 gave: a sentence that carried the
#: census as a number would have nothing grading the number.
#:
#: Five arms, because `isMacro` splits the tool arm in two:
#:
#: * `"chooser"` — `:85`'s fall-through, and `NOT_TRANSCRIBED_SENTENCE` at `:86`;
#: * `"jars"` — `:63`'s library arm, and `DIRECTORY_ARM_SENTENCE` at `:64`;
#: * `"tools"` — `:72`'s, and the same sentence at `:73`;
#: * `"toolname"` — `:72`'s *and* `:79`'s, where `getToolName` at `:80` is met one statement
#:   before `:73`'s directory would be, so `TOOL_NAME_SENTENCE` is what that shape reports;
#: * `"underscore"` — the one shape that never reaches the fork at all. `:55`'s rejection of
#:   a `.zip` with no underscore answers with `IJ.error` and `false`, so it is **complete**
#:   here and the only shape in this table that does not refuse.
DESTINATION_SHAPES = (
    ("My_Plugin.class", "chooser"),
    ("My_Plugin.jar", "chooser"),           # `_`, so :62's isLibrary is false
    ("My_Plugin.zip", "chooser"),           # :59 renames it to My_Plugin.jar
    ("My_Macro.txt", "chooser"),            # `_`, so :52 leaves the extension alone
    ("Macro.txt", "chooser"),               # :53 renames it to Macro.ijm
    ("My_Macro.ijm", "chooser"),
    ("My_Script.js", "chooser"),
    ("My_Script.bsh", "chooser"),
    ("My_Script.py", "chooser"),
    ("My_Plugin.java", "chooser"),          # and :96's Compiler below the write
    ("commons-math.jar", "jars"),           # no `_`, so :62's isLibrary is true
    ("Arrow_Tool.class", "tools"),
    ("Arrow_Tool.jar", "tools"),            # isTool and not isLibrary
    ("Arrowtool.jar", "tools"),             # isTool **and** isLibrary — :73 overwrites :64
    ("Arrow_Tool.ijm", "toolname"),
    ("Arrow_Tool.txt", "toolname"),         # `_`, so :52 leaves it a .txt and isMacro holds
    ("Plugin.zip", "underscore"),           # :55-57, and it never reaches the fork
)

#: Derived, so the claim this module's docstring and `NOT_TRANSCRIBED_SENTENCE` both make
#: about the fork cannot drift from the table above them: the chooser is the fall-through, so
#: it holds more shapes than the four named arms put together. `tests/test_plugin_installer.py`
#: asserts that as a strict inequality rather than quoting either count.
CHOOSER_SHAPES = tuple(name for name, arm in DESTINATION_SHAPES if arm == "chooser")
NAMED_ARM_SHAPES = tuple(name for name, arm in DESTINATION_SHAPES if arm != "chooser")

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule (it was
#: `java_properties`' until [#648](https://github.com/aseeber/PyFiji/issues/648) ran that
#: row and deleted the sentence; the rule is unchanged and the sibling states it):
#: `tests/test_command_registry.py`
#: requires exactly one `command_survey.MECHANISM_NAMES` pattern to match a live refusal, so
#: a sentence that reached for a second name would file this row under somebody else's.
#:
#: **The name it files under has changed twice and the refusal statement has not moved
#: once.** It read `ij.io.SaveDialog` until [#482](https://github.com/aseeber/PyFiji/issues/482),
#: `a menu bar that gains a row after the build` until
#: [#515](https://github.com/aseeber/PyFiji/issues/515), `a menu bar rebuilt and replaced
#: after the build` until [#529](https://github.com/aseeber/PyFiji/issues/529), and `:86` the
#: whole time. Four tickets have now re-read this row and each has found something different
#: in front of it; that is what a row looks like when the thing it waits on is the *last*
#: absence on a path and the path keeps getting shorter.
#:
#: **#529 took the last transcription away and what is underneath is a ruling.** That ticket
#: built `Menus.updateImageJMenus`, which `:97` calls, and the old sentence's argument —
#: *"these arms refuse above their `mkdir` because nothing here can reach the `savePlugin` at
#: `:93` the directory is for"* — was true only while `:97` was missing. It is not any more:
#: every statement of this fork now has a counterpart, `save_plugin` below included, and a
#: faithful `Install... ` would write a file into the *measured install's* `plugins/` folder
#: and then rebuild the bar over it.
#:
#: That is the one thing in this class nobody has ruled. [ADR 0017](../../../docs/adr/0017-install-tiers.md)
#: is **read**-the-install, [ADR 0020](../../../docs/adr/0020-python-plugin-contract.md) says
#: where PyFiji's *own* plugin rows come from and not where an installed file goes, and
#: `tools/write_census.py` is the instrument that exists because a write PyFiji makes is a
#: thing somebody has to have decided. So the row stops where it stopped, at the statement
#: that asks for the destination, and the question is on
#: [#529](https://github.com/aseeber/PyFiji/issues/529) rather than answered here.
#:
#: The census is referred to and not stated, which is #319's lesson at one remove: the name is
#: what `--check` grades, and a number beside it would be graded by nothing.
NOT_TRANSCRIBED_SENTENCE = (
    "a plugins directory PyFiji may write into, which PluginInstaller.install reads three "
    "times — PluginInstaller.java:64, :73 and :86 — and writes a file under at :93. This row "
    "refuses at :86, the chooser statement, because that read is its second argument and is "
    "the same read the other two arms stop at; #482 built the chooser itself and #529 built "
    "the menu-bar rebuild at :97, so every statement of the destination fork at :61-91 now "
    "has a counterpart here and what is left in front of all three arms is a ruling rather "
    "than a transcription — docs/adr/0017-install-tiers.md reads the measured install and no "
    "decision says this project may write into it, which is the question tools/write_census.py "
    "exists to keep visible (plugin_installer.DESTINATION_SHAPES spells one name per shape "
    "the fork distinguishes)")

#: `:64` and `:73`, the two arms that never reach `:86`. Not a `MENU_GAPS` value and so not
#: matched against `MECHANISM_NAMES`: `install` raises it, a click cannot select it, and
#: `writer.py`'s split is the precedent — the row door says one sentence and the class door
#: says what the caller's argument actually reached.
#:
#: **The two arms still refuse *above* their `mkdir` and the reason is now the simpler one.**
#: It used to be that neither could reach the `savePlugin` at `:93` the directory is for, so
#: creating it would leave a write with no read — the one shape `tools/write_census.py`
#: exists to make visible. #529 removed that argument by building `:97`, and what replaces it
#: is the ruling itself: the `mkdir` is already a write under the measured install's
#: `plugins/`, so it is on the far side of the same undecided question as the file below it,
#: and refusing above it is the only place that does not pre-empt the answer.
DIRECTORY_ARM_SENTENCE = (
    "a plugins directory PyFiji may write into — this arm refuses at the statement that asks "
    "Menus for one (PluginInstaller.java:64, :73) rather than below the mkdir under it (:67, "
    ":76), because that mkdir is itself a write into the measured install and is on the far "
    "side of the ruling the row door's sentence states")

#: `:80`. Four classes of `ij.macro`, whose only module here holds two static fields.
TOOL_NAME_SENTENCE = (
    "ij.macro.Tokenizer, and with it ij.macro.Program, ij.macro.Symbol and "
    "ij.macro.MacroConstants — PluginInstaller.getToolName (PluginInstaller.java:110-138) "
    "tokenizes a macro's source to find the string constant after its macro keyword, and "
    "ij1/macro.py is this package's whole of ij.macro: two static fields and no parser")


def url_file(url_string):
    """`URL.getFile()` — the path, plus `?query` when there is one.

    Reached from `download` only when its `name` argument is non-null, which
    `cacheSampleImages` never passes (`URLOpener.java:169` hands it `null`). So no status
    line in this module fires for the sample cache; the only one the row shows is the
    `i+1/n` its own loop writes. `install`'s URL arm (`:44`) *does* pass a name, and that
    arm is reachable only from `Macro_Runner.downloadJar` — no menu row carries a `://`.
    """
    parts = urlsplit(url_string)
    return parts.path + ("?" + parts.query if parts.query else "")


def valid_extension(name):
    """`PluginInstaller.validExtension`, `:222-230` — `private` in ij1, and stateless.

        name = name.toLowerCase(Locale.US);
        for (int i=0; i<validExtensions.length; i++)
            if (name.endsWith(validExtensions[i]))
                return true;
        return false;

    **`Locale.US` and not the default locale**, which is ij1 avoiding the Turkish dotless
    `ı`: `"PLUGIN.CLASS".toLowerCase()` under `tr-TR` gives `plugın.class` and would fail
    every test here. Python's `str.lower()` is locale-independent and so already US, which
    makes this a case where the port is right without transcribing the reason — recorded
    because a reader who checks the citation will find a locale argument with no counterpart.

    ij1's `boolean valid = false` at `:224` is dead: every path returns before reading it.
    """
    name = name.lower()                                     # :223
    return name.endswith(VALID_EXTENSIONS)                  # :225-229


def error_message():
    """`PluginInstaller.errorMessage`, `:232-244` — **graded against the committed cell**.

        String s = "File name must end in ";
        for (int i=0; i<len; i++) {
            if (i==len-2)      s += "\\""+validExtensions[i]+"\\" or ";
            else if (i==len-1) s += "\\""+validExtensions[i]+"\\".";
            else               s += "\\""+validExtensions[i]+"\\", ";
        }

    `command-effects.tsv:410`'s `log` cell is `Plugin Installer: ` and then this string, so
    the assertion in `tests/test_plugin_installer.py` is against a reading of the running
    Fiji rather than against a re-reading of the source. That is the whole of what this row's
    invariant cell proves, and it proves it of three statements the port already had.

    Built as a join rather than a `+=` loop: the two special indices are the *last two*, so
    the shape is a comma-join of the first seven, then `" or "`, then a full stop. The
    equivalence is not obvious enough to leave unasserted, which is why the test compares
    against the measured string instead of against a second spelling of the rule.
    """
    head = ", ".join(f'"{ext}"' for ext in VALID_EXTENSIONS[:-1])    # :241, and :237's " or "
    return f'File name must end in {head} or "{VALID_EXTENSIONS[-1]}".'


def download(url_string, name):
    """`PluginInstaller.download(String urlString, String name)`, `:152-198`.

    Returns the bytes, or `None` after reporting through `IJ.error` — never raises,
    which is what lets the caller's `if (data==null) continue` be the whole of its
    error handling.

    `name` is a display string and a **flag**: non-null turns on the two status lines
    (`:167-168`, `:177-178`, `:191`), null suppresses them. The progress bar is
    reported either way (`:179`).

    TWO DEFECTS REPRODUCED, BOTH BECAUSE THEY ARE INVISIBLE UNTIL THEY ARE NOT

    * **A short read returns a zero-padded buffer.** ij1 allocates `new byte[len]` from
      the `Content-Length` header and breaks out of the loop when the stream ends early
      (`:170-176`), so a truncated transfer yields a full-length array with zeros on the
      end rather than an error. The caller has no way to tell. Reproduced literally.
    * **A failed fetch reports through a dialog and returns null** (`:182-188`), so
      `cacheSampleImages` skips that file and carries on. One unreachable host means one
      dialog and 35 samples, not an exception. The *text* of that dialog is a declared
      divergence — see the comment in the `except` clause, since ij1's `""+e` is a Java
      `Throwable.toString()` and Python has no equivalent taxonomy.

    `IJ.showProgress(1.0)` in the `finally` (`:188-190`) fires on both paths, which is
    what stops a failed download leaving the bar part-full.
    """
    unknown_length = False
    data = None
    n = 0
    try:
        response = urlopen(url_string)                      # :159, :163  noqa: S310
        length = response.length                            # :164
        if length is None:
            length = -1
        unknown_length = length < 0                         # :165
        if unknown_length:                                  # :166
            length = MAX_LENGTH
        if name is not None:
            IJ.show_status("Downloading " + url_file(url_string))    # :167-168
        buffer = bytearray(length)                          # :170
        while n < length:                                   # :172
            chunk = response.read(length - n)               # :173
            if not chunk:                                   # :174-175 — count<0
                break
            buffer[n:n + len(chunk)] = chunk
            n += len(chunk)                                 # :176
            if name is not None:                            # :177-178
                IJ.show_status(f"Downloading {name} "
                               f"({n // 1024}/{length // 1024}k)")
            IJ.show_progress_index(n, length)               # :179
        response.close()                                    # :181
        data = bytes(buffer)
    except Exception as e:                                   # :182  noqa: BLE001
        # `:183` is `String msg = "" + e`, which is `Throwable.toString()` — the
        # exception's **class name** and then its message. DECLARED DIVERGENCE, because
        # it cannot be reproduced exactly and it is load-bearing: Java's name is fully
        # qualified (`java.io.FileNotFoundException`) where Python's is not, and Java's
        # `FileNotFoundException` carries the URL in its message while urllib's
        # `HTTP Error 404: Not Found` does not. So the `://` test on the next line fires
        # *more often* here than in ij1 — the URL gets appended where ij1 already had
        # one. The text differs; that every failure names its URL exactly once does not.
        msg = f"{type(e).__name__}: {e}"                    # :183
        if "://" not in msg:                                # :184-185
            msg += "\n   " + url_string
        IJ.error("Plugin Installer", msg)                   # :186
        return None                                         # :187
    finally:
        IJ.show_progress(1.0)                               # :188-190
    if name is not None:
        IJ.show_status("")                                  # :191
    if unknown_length:                                      # :192-197
        data = data[:n]
    return data                                             # :198


class PluginInstaller:
    """`PluginInstaller implements PlugIn` — `PluginInstaller.java:13-246`.

    A class rather than four more module-level functions, `roi_scaler.RoiScaler`'s
    arrangement: ij1's `run`, `install`, `savePlugin`, `download(File)` and `getToolName`
    are instance members, and `Opener.open` and `Macro_Runner.downloadJar` both reach
    `install` by constructing one (`(new PluginInstaller()).install(path)`).

    No `MENU_COMMAND` and no `MENU_ROWS` at the bottom of this file: the row does not run,
    so there is nothing for `BUILT_LABELS` to be a subset of. `writer.py`'s rule.
    """

    def run(self, arg=""):
        """`PluginInstaller.run`, `:16-28` — **the arm the committed cell grades**.

            OpenDialog od = new OpenDialog("Install Plugin, Macro or Script...", arg);
            String directory = od.getDirectory();
            String name = od.getFileName();
            if (name==null) return;
            if (!validExtension(name)) { IJ.error("Plugin Installer", errorMessage()); return; }
            install(directory + name);

        Three of its five statements complete in this port and two of them are the whole of
        `command-effects.tsv:410`: the cancel at `:20-21` and the extension rejection at
        `:22-24`. The row still refuses because `install` does, one statement later, and
        because the argument this class is registered at is `""` — so a click reaches the
        chooser at `:17` and hands whatever the user picked to `:27`.

        **The two-argument `OpenDialog` is what makes `arg` load-bearing.** `arg` is the
        constructor's `path`, so `IJ.run("Install... ", "path=…")` never shows a dialog
        (`OpenDialog.java:37-45`) and a click shows one. `ij1/open_dialog.py` has both arms.
        """
        from pyfiji.ij1.open_dialog import OpenDialog        # noqa: PLC0415

        od = OpenDialog("Install Plugin, Macro or Script...", arg)   # :17
        directory = od.get_directory()                      # :18
        name = od.get_file_name()                           # :19
        if name is None:                                    # :20
            return                                          # :21
        if not valid_extension(name):                       # :22
            IJ.error("Plugin Installer", error_message())    # :23
            return                                          # :24
        path = directory + name                             # :26
        self.install(path)                                   # :27

    def install(self, path):
        """`PluginInstaller.install`, `:30-108` — transcribed down to its destination fork.

        `public boolean` in ij1 and it **never throws**: every failure is a dialog and a
        `False`. Two of those failures are here — a `download` that returned nothing
        (`:50-51`) and a `.zip` with no underscore (`:54-58`) — and both are complete,
        because both are above the fork.

        The fork itself (`:61-91`) is where the row stops, and which statement it stops at
        depends on the name — `DESTINATION_SHAPES` is the census and these are its arms:

        * a name ending one of `TOOL_SUFFIXES` whose extension is also in
          `MACRO_EXTENSIONS` meets `getToolName` at `:80`, one statement above the `:73`
          that would have chosen its directory, and reports `TOOL_NAME_SENTENCE`;
        * a `.jar` with no underscore (`:63`) or any other tool (`:72`) refuses at the
          statement that reads `Menus.getPlugInsPath()`, and reports
          `DIRECTORY_ARM_SENTENCE`;
        * everything else falls through to `:85` and refuses at `:86`, which is
          `NOT_TRANSCRIBED_SENTENCE` and the sentence `MENU_GAPS` publishes.

        `:72` is tested after `:63` and **overwrites** it, so a name that is both a library
        jar and a tool — `Arrowtool.jar` — goes to `plugins/Tools`. The two arms share one
        raise here because they share ij1's statement; the overwrite is recorded in the
        census and in the comment at the raise rather than in a `dir` nothing reads.
        """
        from pyfiji.ij1 import opener                         # noqa: PLC0415

        is_url = "://" in path                              # :31
        lc_path = path.lower()                              # :32
        if is_url:                                          # :33
            path = opener.update_url(path)                   # :34
        is_tool = lc_path.endswith(TOOL_SUFFIXES)            # :35-36
        is_macro = lc_path.endswith(MACRO_EXTENSIONS)        # :37
        data = None                                         # :38
        name = path                                         # :39
        if is_url:                                          # :40
            index = path.rfind("/")                         # :41
            # `:42`'s second conjunct, `index<=path.length()-1`, is true for every index
            # `lastIndexOf` can return, so the `!=-1` test is the whole of the guard.
            # Transcribed rather than simplified: the citation has to resolve.
            if index != -1 and index <= len(path) - 1:       # :42
                name = path[index + 1:]                      # :43
            data = download(path, name)                      # :44
        else:
            name = os.path.basename(path)                    # :46-47
            data = self.download_file(path)                  # :48
        if data is None:                                     # :50
            return False                                     # :51
        if name.endswith(".txt") and "_" not in name:         # :52
            name = name[:-4] + ".ijm"                        # :53
        if name.endswith(".zip"):                            # :54
            if "_" not in name:                              # :55
                IJ.error("Plugin Installer",
                         "No underscore in file name:\n \n  " + name)   # :56
                return False                                 # :57
            name = name[:-4] + ".jar"                        # :59
        # `:61`'s `String dir = null` has no counterpart: the three arms below each refuse at
        # their own first statement, so nothing here ever holds a directory to test at `:85`.
        # The citation is kept in the comments rather than in a variable no branch reads.
        is_library = name.endswith(".jar") and "_" not in name   # :62
        if is_tool and is_macro:                             # :72 then :79
            # `:80` is one statement above the `:73` that would have chosen the directory,
            # so this shape meets `getToolName` first and must not report the arm behind it.
            self.get_tool_name(data)                         # :80
        if is_library or is_tool:                            # :63, :72
            # `:64` and `:73`, and the refusal is above each arm's `mkdir` (`:67`, `:76`)
            # rather than below it — see this module's docstring, `DIRECTORY_ARM_SENTENCE`
            # and `write_census.py:281`. One raise for two arms because they refuse at the
            # same statement of ij1's, the read of `Menus.getPlugInsPath()`, and `:72`
            # overwrites `:63` when both hold.
            raise NotTranscribed(f"PyFiji has no {DIRECTORY_ARM_SENTENCE} yet")
        # `:85-91` — `dir` is still null, so ij1 opens its second chooser. #482 built that
        # chooser; what this arm stops on is the **argument** to it, `Menus.getPlugInsPath()`,
        # which is the identical read `:67` and `:76` refuse at one arm over. #529 then built
        # `:97`, so the raise stays at `:86` for the third ticket running and the sentence
        # under it has changed again — this time from an absence to a ruling, which is the
        # narrowest kind of progress a mechanism ticket can leave.
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")     # :86

    def download_file(self, path):
        """`PluginInstaller.download(File f)`, `:201-220` — the local-file overload.

            if (!f.exists()) { IJ.error("Plugin Installer", "File not found: "+f); return null; }
            int len = (int)f.length();
            DataInputStream dis = new DataInputStream(new BufferedInputStream(...));
            data = new byte[len]; dis.readFully(data); dis.close();

        **`readFully` and not `read`, and that is a declared divergence with a witness.**
        ij1 sizes the array from `f.length()` at `:208` and then insists on filling it, so a
        file that shrinks between those two statements raises `EOFException` inside its own
        `catch (Exception e)` at `:215` and comes back **null**. Python's `read()` comes back
        **short** instead, and `install` cannot tell a short buffer from a whole one — which
        is exactly the defect the *static* overload has on purpose (it zero-pads, `:170-176`).
        So one class holds two `download`s that disagree about a truncated read, and the port
        makes them agree in the direction ij1's static one already chose.

        Package-private in ij1 and a method here for the same reason `install` is: the class
        is the caller. **The only statement of `install` above the fork that touches a
        disk**, and the reason the fork's refusals are not reached on a missing file.
        """
        if not os.path.exists(path):                        # :202
            IJ.error("Plugin Installer", f"File not found: {path}")   # :203
            return None                                     # :204
        try:
            with open(path, "rb") as handle:                # :209-210
                data = handle.read()                        # :211-212
        except Exception as e:                               # :215  noqa: BLE001
            # `:216` is `""+e`, the same `Throwable.toString()` the static overload's
            # `except` clause declares a divergence from, for the same reason.
            IJ.error("Plugin Installer", f"{type(e).__name__}: {e}")   # :216
            return None                                     # :217
        return data                                         # :219

    def save_plugin(self, path, data):
        """`PluginInstaller.savePlugin`, `:140-150`.

            FileOutputStream out = new FileOutputStream(f);
            out.write(data, 0, data.length);
            out.close();
            catch (IOException e) { IJ.error("Plugin Installer", ""+e); return false; }

        **Transcribed although every arm of `install` refuses above it**, which is
        `java_properties.show`'s reason: the assertable part of a class that stops early is
        its shape, and this is the one piece of `install`'s tail a test can grade without a
        plugins directory. Nothing in this package calls it, and that is now the *whole* of
        what separates this row from running — see this module's docstring on what
        [#529](https://github.com/aseeber/PyFiji/issues/529) left underneath.

        The `catch` is `IOException` and not `Exception` (`:145`), so a `SecurityException`
        from the open propagates out of `install` in ij1 — the one way that `public boolean`
        does throw. Reproduced by catching `OSError` alone.
        """
        try:
            with open(path, "wb") as handle:                # :142
                handle.write(data)                          # :143
        except OSError as e:                                 # :145
            IJ.error("Plugin Installer", f"{type(e).__name__}: {e}")   # :146
            return False                                    # :147
        return True                                         # :149

    def get_tool_name(self, data):
        """`PluginInstaller.getToolName`, `:110-138` — refused, and unreachable from here.

        It tokenizes the macro source, walks the code array for a `MACRO` token followed by
        a `STRING_CONSTANT`, reads that constant out of the symbol table, truncates it at
        `"Tool"` and spells the result with underscores. Four `ij.macro` classes, and
        `ij1/macro.py` is this package's whole of that package.

        **Unreachable from `install`**, because the arm that would call it refuses at `:73`
        one statement earlier; `install` calls it anyway on that shape so the refusal a
        caller sees names the gap it would have met first rather than the one behind it.
        Named rather than stubbed, `macro_installer.install_library`'s reason and
        `CONTEXT.md`'s twelfth caution.
        """
        raise NotTranscribed(f"PyFiji has no {TOOL_NAME_SENTENCE} yet")   # :113


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt`'s `plug-in06`, whose value is
#: `"Install... [M]",ij.plugin.PluginInstaller`, so the argument is `""` and `run` takes its
#: chooser arm.
#:
#: **`Plugins ▸ Macros ▸ Install...` is a different row**, one trailing space away and backed
#: by `ij.plugin.MacroInstaller` — `macro_installer.MENU_ROWS` is the other one, and its own
#: comment is where the pair is argued. `executer._claim` is what keeps two modules from
#: claiming one label; these two strings are not equal.
MENU_GAPS = {
    "Install... ": NOT_TRANSCRIBED_SENTENCE,     # IJ_Props.txt plug-in06
}
