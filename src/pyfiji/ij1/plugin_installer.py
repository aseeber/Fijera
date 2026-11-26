"""TRANSCRIPTION — ij/plugin/PluginInstaller.java: `Plugins ▸ Install... `, and the one
static method the rest of ij1 borrows as a general-purpose fetch.

`PluginInstaller` is ij1's installer for plugins, macros and scripts — dropped on the
"ImageJ" window, opened through `Plugins ▸ Install... `, or handed to `install` by
`Opener.open` (`Opener.java:93`) and `Macro_Runner.downloadJar` (`Macro_Runner.java:338`).
[#48](https://github.com/aseeber/PyFiji/issues/48) brought the static
`download(String, String)` here alone, because `cacheSampleImages` calls it for each of the
36 samples (`URLOpener.java:169`);
[#339](https://github.com/aseeber/PyFiji/issues/339) brought `run`, `install`,
`download(File)`, `savePlugin`, `validExtension` and `errorMessage` down with it;
[#656](https://github.com/aseeber/PyFiji/issues/656) ([ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md)
section 5, Ruling R4) retires the `a plugins directory PyFiji may write into` refusal and
completes `install` (`:61-97`) and `getToolName` (`:110-138`).

HOW `install`'S DESTINATION FORK AND STANDALONE FALLBACK WORK
=============================================================
`install`'s destination fork (`:61-91`) is three-armed:

* **`:63` (`is_library`)** — a `.jar` with no underscore goes to `<plugins_dir>/jars`
  (`:64`), creating `jars/` if needed (`:67`) and falling back to `plugins_dir` if `mkdir`
  fails (`:69`).
* **`:72` (`is_tool`)** — a lower-cased path ending `tool.ijm`/`tool.txt`/`tool.class`/
  `tool.jar` goes to `<plugins_dir>/Tools/` (`:73`), creating `Tools/` if needed (`:76`)
  and falling back to `dir_ = None` if `mkdir` fails (`:77`). For macro tools (`:79`),
  `get_tool_name` (`:80`, `:110-138`) reads the `macro "...Tool..."` string constant via
  `ij1/tokenizer.py` and normalises spaces to underscores with `.ijm`. `:72` runs after
  `:63` without `else`, so a name that is both (`Arrowtool.jar`) lands in `Tools`.
* **`:85-91` (`dir_ is None`)** — everything else opens
  `SaveDialog.with_default_dir("Save Plugin, Macro or Script...", plugins_dir, name, None)`
  (`:86`), returning `False` on cancel (`:88-89`).

**The directory is `menus.plugins_path()`, `Menus.getPlugInsPath`'s counterpart** — the
plugins directory PyFiji already scans (ADR 0020, ADR 0022 §5), and nowhere else. When
running standalone with no Fiji install present (`menus.plugins_path() is None`), PyFiji
does not invent an unscanned directory: `is_library` and `is_tool` cannot form
`<plugins_dir>/jars` or `<plugins_dir>/Tools`, so `dir_` remains `None` and the install
falls through cleanly to `:86`'s `SaveDialog` with `default_dir=None` so the user chooses
where to write (or cancels cleanly).

After `save_plugin` writes the bytes (`:93-94`), a `.java` file reaches
`Compiler().run(...)` (`:95-96`, which refuses on `javac` in `ij1/compiler.py`), and
`menus.update_imagej_menus()` (`:97`) rescans `plugins_path()` and rebuilds the menu bar.

WHAT THE COMMITTED CELL GRADES
==============================
`docs/wayfinder/command-effects.tsv:410` records this row as `THREW` on both specimens with

    log=Plugin Installer: File name must end in ".txt", ".ijm", ".js", ".bsh", ".class",
        ".jar", ".zip", ".java" or ".py". \n ; threw=java.lang.RuntimeException: Macro canceled

That is `run`'s `:22-24` end to end and **it never enters `install`**. The harness drives
every row as `IJ.run(label, "path=<tmp>/o.tif")` (`docs/wayfinder/the-macro-fork.md` §2), so
`OpenDialog`'s macro arm decoded `o.tif` (`OpenDialog.java:37-45`), `.tif` is not in
`VALID_EXTENSIONS`, and `IJ.error` logged `errorMessage()` and aborted.

Two halves of that cell are ij1's and not PyFiji's, and both are recorded rather than
chased. `wins=Results|Log` is the `Log` window `IJ.log` opens, which no PyFiji command draws.
And `threw=...Macro canceled` is `Macro.abort()` **unwinding**, which it does only on a
thread whose name ends `Macro$` (`Macro.java:71-78`); PyFiji names a command thread after its
command, so `ij1/macro.abort` sets the flag and nothing raises — its own docstring is where
that divergence is argued and this module does not restate it.

WHAT IS NOT TRANSCRIBED BELOW `updateImageJMenus`
=================================================
* **`:98-106`, tool autorun after `Menus.updateImageJMenus()`.** `Macro_Runner.run`
  (`:100`, `"Tools/" + name`) passes a `"Tools/..."` relative name in `macro_runner.py`
  without `menus.plugins_path()` and `Toolbar.add_macro_tool` stops at `Toolbar.setPrefs`,
  while `.class` tools (`:101-105`) have no JVM classloader to run via `IJ.run(name)`.
  Both sit after `:97`, so omitting them leaves plugin/macro/tool installation and menu
  refresh intact without failing on an uninstalled tool path or missing classloader.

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
#: `tests/test_plugin_installer.py` drives `install` on every one of these and asserts the
#: destination directory / outcome, so the table is graded from both ends.
#:
#: Five arms, because `isMacro` splits the tool arm in two:
#:
#: * `"chooser"` — `:85`'s fall-through to `SaveDialog.with_default_dir` at `:86`;
#: * `"jars"` — `:63`'s library arm (`<plugins_dir>/jars`);
#: * `"tools"` — `:72`'s tool arm (`<plugins_dir>/Tools`);
#: * `"toolname"` — `:72`'s *and* `:79`'s, where `getToolName` at `:80` resolves the
#:   macro's `macro "...Tool..."` name before saving into `<plugins_dir>/Tools`;
#: * `"underscore"` — the one shape that never reaches the fork at all. `:55`'s rejection of
#:   a `.zip` with no underscore answers with `IJ.error` and `False`.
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

#: Derived, so the claim about the fork cannot drift from the table above: the chooser is
#: the fall-through, so it holds more shapes than the four named arms put together.
#: `tests/test_plugin_installer.py` asserts that as a strict inequality rather than quoting
#: either count.
CHOOSER_SHAPES = tuple(name for name, arm in DESTINATION_SHAPES if arm == "chooser")
NAMED_ARM_SHAPES = tuple(name for name, arm in DESTINATION_SHAPES if arm != "chooser")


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
    """

    def run(self, arg=""):
        """`PluginInstaller.run`, `:16-28` — **the arm the committed cell grades**.

            OpenDialog od = new OpenDialog("Install Plugin, Macro or Script...", arg);
            String directory = od.getDirectory();
            String name = od.getFileName();
            if (name==null) return;
            if (!validExtension(name)) { IJ.error("Plugin Installer", errorMessage()); return; }
            install(directory + name);

        `arg` is registered as `""`, so a menu click shows the chooser at `:17` and hands
        whatever the user picked to `:27`. Under `IJ.run("Install... ", "path=…")`,
        `OpenDialog`'s macro arm decodes `path` without showing a dialog (`OpenDialog.java:37-45`),
        which is how `command-effects.tsv:410` reaches `:22-24` (`validExtension` rejection).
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
        self.install(path)                                  # :27

    def install(self, path):
        """`PluginInstaller.install`, `:30-108` — completed through `:97` (`updateImageJMenus`).

        `public boolean` in ij1 and it **never throws** on extension/file/cancel errors: a
        missing file (`:50-51`), a `.zip` with no underscore (`:54-58`), a cancelled `SaveDialog`
        (`:88-89`), or a failed `save_plugin` (`:93-94`) returns `False`.

        The fork (`:61-91`) reads `menus.plugins_path()` (`Menus.getPlugInsPath()`):

        * `:63` (`is_library`) — `.jar` with no underscore -> `<plugins_dir>/jars`, falling back
          to `plugins_dir` if `mkdir` fails (`:68-69`).
        * `:72` (`is_tool`) — lower-cased path ending one of `TOOL_SUFFIXES` ->
          `<plugins_dir>/Tools/`, falling back to `dir_ = None` if `mkdir` fails (`:77`).
          Runs after `:63` without `else`, so `Arrowtool.jar` lands in `Tools`. For macro tools
          (`:79`), `get_tool_name` (`:80`) resolves the `macro "...Tool..."` name if present.
        * `:85` (`dir_ is None`) — `SaveDialog.with_default_dir("Save Plugin, Macro or Script...",
          plugins_dir, name, None)` (`:86`).

        When running standalone with no Fiji install (`menus.plugins_path() is None`),
        `plugins_dir` is `None`: the `jars`/`Tools` arms leave `dir_ = None` rather than
        inventing an unscanned directory (ADR 0020, ADR 0022 §5), so every install falls
        through to `:86` with `default_dir=None`.
        """
        from pyfiji.ij1 import menus, opener                # noqa: PLC0415
        from pyfiji.ij1.save_dialog import SaveDialog       # noqa: PLC0415

        is_url = "://" in path                              # :31
        lc_path = path.lower()                              # :32
        if is_url:                                          # :33
            path = opener.update_url(path)                  # :34
        is_tool = lc_path.endswith(TOOL_SUFFIXES)           # :35-36
        is_macro = lc_path.endswith(MACRO_EXTENSIONS)       # :37
        data = None                                         # :38
        name = path                                         # :39
        if is_url:                                          # :40
            index = path.rfind("/")                         # :41
            # `:42`'s second conjunct, `index<=path.length()-1`, is true for every index
            # `lastIndexOf` can return, so the `!=-1` test is the whole of the guard.
            # Transcribed rather than simplified: the citation has to resolve.
            if index != -1 and index <= len(path) - 1:      # :42
                name = path[index + 1:]                     # :43
            data = download(path, name)                     # :44
        else:
            name = os.path.basename(path)                   # :46-47
            data = self.download_file(path)                 # :48
        if data is None:                                    # :50
            return False                                    # :51
        if name.endswith(".txt") and "_" not in name:       # :52
            name = name[:-4] + ".ijm"                       # :53
        if name.endswith(".zip"):                           # :54
            if "_" not in name:                             # :55
                IJ.error("Plugin Installer",
                         "No underscore in file name:\n \n  " + name)   # :56
                return False                                # :57
            name = name[:-4] + ".jar"                       # :59
        dir_ = None                                         # :61
        plugins_dir = menus.plugins_path()                  # :64, :73, :86
        is_library = name.endswith(".jar") and "_" not in name  # :62
        if is_library:                                      # :63
            if plugins_dir is not None:                     # standalone: no plugins/ -> chooser
                dir_ = os.path.join(plugins_dir, JARS_SUBDIRECTORY)   # :64
                if not os.path.exists(dir_):                # :66
                    try:
                        os.mkdir(dir_)                      # :67
                    except OSError:
                        dir_ = plugins_dir                  # :69
        if is_tool:                                         # :72
            if plugins_dir is not None:                     # standalone: no plugins/ -> chooser
                dir_ = os.path.join(plugins_dir, TOOLS_SUBDIRECTORY) + os.sep  # :73
                if not os.path.exists(dir_):                # :75
                    try:
                        os.mkdir(dir_)                      # :76
                    except OSError:
                        dir_ = None                         # :77
            if dir_ is not None and is_macro:               # :79
                name2 = self.get_tool_name(data)            # :80
                if name2 is not None:                       # :81
                    name = name2                            # :82
        if dir_ is None:                                    # :85
            sd = SaveDialog.with_default_dir(
                "Save Plugin, Macro or Script...",
                plugins_dir, name, None)                    # :86
            name2 = sd.get_file_name()                      # :87
            if name2 is None:                               # :88
                return False                                # :89
            dir_ = sd.get_directory()                       # :90
        dest = os.path.join(dir_ or "", name)               # :93
        if not self.save_plugin(dest, data):                # :93
            return False                                    # :94
        if name.endswith(".java"):                          # :95
            from pyfiji.ij1.compiler import Compiler        # noqa: PLC0415

            Compiler().run(dest)                            # :96
        menus.update_imagej_menus()                         # :97
        # `:98-106` — tool autorun (`Macro_Runner` for macro tools and `IJ.run` for `.class`
        # tools) is omitted after `:97`; see the module docstring.
        return True                                         # :107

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
        is the caller.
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

        The `catch` is `IOException` and not `Exception` (`:145`), so a `SecurityException`
        from the open propagates out of `install` in ij1 — the one way that `public boolean`
        does throw. Reproduced by catching `OSError` alone.
        """
        try:
            with open(path, "wb") as handle:                # :142
                handle.write(data)                          # :143
        except OSError as e:                                # :145
            IJ.error("Plugin Installer", f"{type(e).__name__}: {e}")   # :146
            return False                                    # :147
        return True                                         # :149

    def get_tool_name(self, data):
        """`PluginInstaller.getToolName`, `:110-138`.

        Tokenizes the macro source, walks the code array for a `MACRO` token followed by a
        `STRING_CONSTANT`, reads that constant out of the symbol table, truncates it at
        `"Tool"` and replaces spaces with underscores before appending `".ijm"`.
        """
        from pyfiji.ij1 import macro_constants as mc        # noqa: PLC0415
        from pyfiji.ij1.tokenizer import Tokenizer          # noqa: PLC0415

        text = data.decode("utf-8", errors="replace")       # :111
        name = None                                         # :112
        tok = Tokenizer()                                   # :113
        pgm = tok.tokenize(text)                            # :114
        code = pgm.get_code()                               # :115
        symbol_table = pgm.get_symbol_table()               # :116
        for i in range(len(code)):                          # :117
            token = code[i] & mc.TOK_MASK                   # :118
            if token == mc.MACRO and i + 1 < len(code):     # :119
                next_token = code[i + 1] & mc.TOK_MASK      # :120
                if next_token == mc.STRING_CONSTANT:        # :121
                    address = code[i + 1] >> mc.TOK_SHIFT   # :122
                    symbol = symbol_table[address]          # :123
                    name = symbol.str                       # :124
                    break                                   # :125
        if name is None:                                    # :129
            return None                                     # :130
        index = name.find("Tool")                           # :131
        if index == -1:                                     # :132
            return None                                     # :133
        name = name[:index + 4]                             # :134
        name = name.replace(" ", "_")                       # :135
        name = name + ".ijm"                                # :136
        return name                                         # :137


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: Empty since [#656](https://github.com/aseeber/PyFiji/issues/656) (ADR 0022 Ruling R4).
#: Kept as an empty dict for `compiler.py:717`'s reason: a module that spells it empty
#: says *this class owes the queue nothing* where a missing name cannot be told from an
#: oversight.
MENU_GAPS: dict[str, str] = {}

#: The one label this class answers — `IJ_Props.txt`'s `plug-in06`, whose value is
#: `"Install... [M]",ij.plugin.PluginInstaller`, so the argument is `""` and `run` takes its
#: chooser arm.
#:
#: **`Plugins ▸ Macros ▸ Install...` is a different row**, one trailing space away and backed
#: by `ij.plugin.MacroInstaller` — `macro_installer.MENU_ROWS` is the other one, and its own
#: comment is where the pair is argued. `executer._claim` is what keeps two modules from
#: claiming one label; these two strings are not equal.
MENU_ROWS = {
    "Install... ": "",                                      # IJ_Props.txt plug-in06
}

#: The factory `executer.register` stores beside each label of `MENU_ROWS`.
MENU_COMMAND = PluginInstaller
