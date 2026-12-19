"""TRANSCRIPTION — ij/io/SaveDialog.java, 269 lines, and the half every reference cell took.

`OpenDialog`'s sibling, and the class eighteen menu labels stopped at. The two are not
symmetrical, and the differences are the finding rather than the transcription:

  * **Both constructors return before anything is built when `isMacro()` answers**
    (`:28-29`, `:48-49`). `OpenDialog`'s macro arm is an `if` around the dialog
    (`OpenDialog.java:46`); this one is an early `return` from the constructor, so the
    object a macro gets back has had `title` and `ext` written and nothing else. That is
    why `tools/command_effects.js` could record a cell for all eighteen of these rows with
    no person at the keyboard: its one options string is `path=…` (`command_effects.js:517`,
    whose comment cites `SaveDialog.java:63` by line), so `isMacro()` returns true at the
    second statement and no chooser exists on any of the eighteen paths.
  * **The two constructors differ by three statements, not by their argument lists.**
    `:30` reads `OpenDialog.getDefaultDirectory()` and `:38-39` writes it back on success;
    `:32` and `:37` put the title on the status bar and clear it. The four-argument
    constructor (`:45-56`) does **none** of that — a caller who supplies the directory
    neither reads nor moves the application's idea of where the user is. `OpenDialog` has
    the same asymmetry between its two (`open_dialog.with_default_dir` says so), and in
    both classes it is invisible from the signature.
  * **`:40` and `:55` have no null guard, and Java prints `null`.** The last statement of
    each constructor is `IJ.showStatus(title+": "+dir+name)`, reached on the GUI arm
    whatever the dialog returned. Cancel a save and the status bar reads
    `Save as Tiff: C:\\Users\\…\\null` — `name` is null, `dir` is not, and string
    concatenation renders the first as four characters. `OpenDialog` clears its status at
    `:52` instead and never prints either field. Transcribed as `_java_str` rather than
    repaired, because a status line is the one place this class is observable without a
    filesystem.
  * **The two siblings repair the same Windows bug differently.** `OpenDialog.open:174-175`
    rewrites every `/` to `\\` before handing a directory to `FileDialog`;
    `SaveDialog.save:196-202` instead asks for `getCanonicalPath()`, and only when
    `new File(defaultDir)` **is an existing directory** — so a forward-slashed path to a
    folder that does not exist reaches AWT unrepaired here and repaired there. Same bug,
    same author, two answers, and the stored directory both classes read is one string.
  * **`setExtension` splits on the last dot and `noExtension` on the first** (`:84` against
    `:240`). They are eight lines apart and are the two halves of one decision, so a name
    like `a.bcdefgh` is *extensionless* to the second and *extended* to the first: the
    dialog appends `.tif` to it, where `image.tif` keeps its own. The digit rule at
    `:86-87` is the third arm — `image.001` gains `.tif` rather than losing `.001`.

WHICH ARM IS BUILT, AND WHY THE ANSWER IS ALREADY MEASURED
==========================================================
`:33` and `:51` fork on `Prefs.useJFileChooser`, the **same bit** `OpenDialog.java:48`
reads. [#61](https://github.com/aseeber/PyFiji/issues/61) measured it on the target
install — clear, at three moments of one launch (`docs/wayfinder/open-dialog-env.tsv`) —
and drove `File ▸ Open...` through the click path to a `java.awt.FileDialog`, which
Windows named from the other side as class `#32770` with a `SHELLDLL_DefView` child: the
shell's own common dialog. `prefs.JFILE_CHOOSER_BIT`'s note carries the reading and the
`ImageJ.java:208-214` override that did **not** fire.

That measurement is about the bit, not about `OpenDialog`, and this class reads the same
bit in the same process. So the built arm here is `save` (`:189-236`) and `j_save`
(`:96-104`) refuses by name, exactly as `open_dialog.j_open` does — and for the same
reason, which is that `JFileChooser` is Java painting its own widgets and a port
reproducing it would be showing a *third* dialog rather than either of ij1's two.
`ui/save_dialog.py` is the Qt half, and it is small for the reason that module's docstring
gives: neither toolkit draws a native file dialog, so the two converge on one window.

WHAT THIS CLASS DOES **NOT** CARRY
==================================
`Macro.abort()` at `:122`, `:132`, `:173` and `:232` is not transcribed. Its
consumers are `IJ.run`'s `testAbort` and the macro interpreter, and the cancel that reaches
PyFiji is `name` staying `None` — which is what `FileSaver.getPath`'s `:75-76` tests and
what every one of the eighteen callers reads.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import generic_dialog, macro, open_dialog, opener, prefs, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `ui/save_dialog.install` points this at the function that puts a real file dialog on
#: screen. `None` in a test and in a headless run, and `_save` below then says so by name
#: rather than failing inside Qt — `open_dialog.show_listener` is the same seam and the two
#: are installed together by `ui/main_window`.
show_listener = None


def set_extension(name, extension):
    """SaveDialog.setExtension, SaveDialog.java:81-93 — the whole static, and three arms.

        if (name==null || extension==null || extension.length()==0) return name;
        int dotIndex = name.lastIndexOf(".");
        if (dotIndex>=0 && (name.length()-dotIndex)<=5) {
            if (dotIndex+1<name.length() && Character.isDigit(name.charAt(dotIndex+1)))
                name += extension;
            else
                name = name.substring(0, dotIndex) + extension;
        } else if (!name.endsWith(extension))
            name += extension;

    **The digit arm is the one a partial copy drops**: a name whose dot is followed by a
    digit *gains* the extension instead of having its own replaced, so `image.001` becomes
    `image.001.tif` and not `image.tif`. ij1's own comment is absent and the rule is only
    visible in the `isDigit`.

    **Lived in `new_plugin.py` from #221 to this ticket**, because `NewPlugin.createMacro`
    calls it (`NewPlugin.java:94`, `:97`) and there was no `save_dialog.py` to put it in.
    That module's docstring said *"when one arrives this moves and this docstring goes with
    it"*, and this is that move; `new_plugin.set_extension` is now this function under its
    old name so the two callers cannot drift.
    """
    if name is None or extension is None or len(extension) == 0:      # :82-83
        return name
    dot_index = name.rfind(".")                                       # :84
    if dot_index >= 0 and (len(name) - dot_index) <= 5:               # :85
        if dot_index + 1 < len(name) and name[dot_index + 1].isdigit():   # :86
            name += extension                                         # :87
        else:
            name = name[:dot_index] + extension                       # :89
    elif not name.endswith(extension):                                # :90
        name += extension                                             # :91
    return name


def no_extension(name):
    """SaveDialog.noExtension, SaveDialog.java:238-242 — and it splits on the **first** dot.

        if (name==null) return false;
        int dotIndex = name.indexOf(".");
        return dotIndex==-1 || (name.length()-dotIndex)>5;

    `setExtension` eight lines above uses `lastIndexOf`. The pair is asked in that order —
    `if (noExtension(name)) name = setExtension(name, ext)` at `:208-211` and `:136-140` —
    so the disagreement is reachable in one statement: `a.bcdefgh` has its first dot at 1
    and its last dot at 1, `9-1` is `8`, and both answer *"no extension"*, giving
    `a.bcdefgh.tif`. `my.file.tif` disagrees with itself — first dot at 2 says
    extensionless, last dot at 7 says `.tif` — and survives only because `setExtension`
    replaces `.tif` with `.tif`.

    **A null name answers `false`** (`:239`), which is what makes a cancelled dialog skip
    the whole `:208-228` block: `getFile()` returned null and there is nothing to extend.
    """
    if name is None:                                      # :239
        return False
    dot_index = name.find(".")                            # :240
    return dot_index == -1 or (len(name) - dot_index) > 5  # :241


def _java_str(s):
    """`String.valueOf` for one field of `:40`'s concatenation — `None` is four characters.

    Not a helper ij1 has. `IJ.showStatus(title+": "+dir+name)` is Java string
    concatenation over two fields that are null until a dialog fills them, and Java writes
    `null` where Python would raise. The three statuses this class sets are the only thing
    it does that a caller can observe without a filesystem, so the rendering is reproduced
    rather than guarded around.
    """
    return "null" if s is None else s


def j_save(title, default_dir, default_name):
    """SaveDialog.jSave, SaveDialog.java:96-104 — **not built**, and measured unreachable.

    The Swing arm, three methods deep and each fork real:

      * `jSave` (`:96-104`) saves the look and feel, calls `Java2.setSystemLookAndFeel` and
        forks on `EventQueue.isDispatchThread()`;
      * `jSaveDispatchThread` (`:108-142`) builds the `JFileChooser` in place, and — unlike
        anything on the reading side — puts a **second** modal window up when the chosen
        file exists (`JOptionPane.showConfirmDialog`, `:125-129`);
      * `jSaveInvokeAndWait` (`:146-186`) posts the same body through
        `EventQueue.invokeAndWait` and swallows every exception it throws (`:185`).

    Refused rather than approximated for `open_dialog.j_open`'s reason: `JFileChooser` is
    Java drawing its own widgets, so reproducing it is a surface in the class of the native
    menu bar. #61 forced the bit the other way in one launch and got a `SunAwtDialog` with
    **no child window at all**, which is what that looks like from Win32.
    """
    raise NotTranscribed(
        f"SaveDialog.jSave({title!r}) — the Swing arm (SaveDialog.java:96-104, forking "
        "again at :99-102 into jSaveDispatchThread :108-142 or jSaveInvokeAndWait "
        ":146-186). #61 measured Prefs.useJFileChooser clear on this install "
        "(docs/wayfinder/open-dialog-env.tsv), so this is the arm Fiji does not take; "
        "reproducing JFileChooser's own widgets is a surface, not a branch")


def _replace_file_dialog(name):
    """SaveDialog.save's `:217-227` — the macOS-only *Replace File?* box.

    Reached when `noExtension` changed the name, the changed name exists on disk, and
    `IJ.isMacOSX() && !IJ.isMacro()` (`:212`). Builds a `GenericDialog("Replace File?")`
    with two messages, sets the OK label to `"Replace"`, shows it, and returns `None`
    when canceled (reading `was_canceled` also calls `macro.abort()`).

    Note: `SaveDialog.java:218` constructs `new Font("SansSerif", Font.BOLD, 12)`.
    `generic_dialog.Cell.font` only stores/reads `font[1]` (the point size), so
    `Font.BOLD` is not encoded in the 2-tuple `("SansSerif", 12)`.
    """
    font = ("SansSerif", 12)                                         # :218 (Font.BOLD not encoded in Cell.font)
    gd = generic_dialog.GenericDialog("Replace File?")               # :219
    gd.add_message(                                                  # :220
        f'"{name}" already exists.\nDo you want to replace it?',
        font,
    )
    gd.add_message(                                                  # :221-222
        'To avoid this dialog, enable\n"Show all filename extensions"\nin Finder Preferences.',
    )
    gd.set_ok_label("Replace")                                       # :223
    gd.show_dialog()                                                 # :224
    return None if gd.was_canceled else name                         # :225-226


class SaveDialog:
    """`SaveDialog`'s two constructors, `isMacro`, and the three readers.

    Four instance fields and no more (`:16-19`): `dir`, `name`, `title`, `ext`. `title`
    is the macro key *and* the dialog's caption *and* what a recorder would log, which is
    why `isMacro` can be an instance method with no arguments — it reads the field the
    constructor wrote one statement earlier.

    **There is no `wasCanceled`.** A cancel is `name` staying `None`, and every one of the
    eighteen callers reads it that way; `FileSaver.getPath` (`FileSaver.java:75-76`) is the
    one that shows it plainest.
    """

    def __init__(self, title, default_name, extension):
        """SaveDialog(title, defaultName, extension), SaveDialog.java:25-41.

        The statement order is the finding and is worth reading rather than summarising:

            this.title = title; ext = extension;            # :26-27
            if (isMacro()) return;                          # :28-29
            String defaultDir = OpenDialog.getDefaultDirectory();   # :30
            defaultName = setExtension(defaultName, extension);     # :31
            IJ.showStatus(title);                           # :32
            jSave(...) or save(...)                         # :33-36
            IJ.showStatus("");                              # :37
            if (name!=null && dir!=null)                    # :38
                OpenDialog.setDefaultDirectory(dir);        # :39
            IJ.showStatus(title+": "+dir+name);             # :40

        `:38`'s guard is **two** conjuncts where `OpenDialog.java:53` has one, and the
        second can only fail on a dialog that returned a name with no directory — which
        `ui/save_dialog.split_picked` cannot produce and a `FileDialog` can, for a file
        chosen at a drive root on some platforms. Transcribed as the pair it is.

        `:37` is not in a `finally`, so a dialog that threw leaves the title on the status
        bar. Same shape as `OpenDialog.java:52` and `opener.open_url`'s `:477`, and the
        same ruling: it is ij1's.
        """
        self.dir = None                                   # :16
        self.name = None                                  # :17
        self.title = title                                # :26
        self.ext = extension                              # :27
        if self.is_macro():                               # :28
            return                                        # :29
        default_dir = open_dialog.get_default_directory()  # :30
        default_name = set_extension(default_name, extension)   # :31
        IJ.show_status(title)                             # :32
        if prefs.bit(prefs.JFILE_CHOOSER_BIT):            # :33
            j_save(title, default_dir, default_name)      # :34
        else:
            self._save(title, default_dir, default_name)  # :36
        IJ.show_status("")                                # :37 — NOT a finally
        if self.name is not None and self.dir is not None:      # :38
            open_dialog.set_default_directory(self.dir)   # :39
        IJ.show_status(f"{title}: {_java_str(self.dir)}{_java_str(self.name)}")   # :40

    @classmethod
    def with_default_dir(cls, title, default_dir, default_name, extension):
        """SaveDialog(title, defaultDir, defaultName, extension), SaveDialog.java:45-56.

        **A different method, not the constructor above with one more argument**, and the
        three differences are the kind a summary loses: it never reads
        `OpenDialog.getDefaultDirectory()`, never writes it back, and never puts the title
        on the status bar ahead of the dialog. So a caller who names the directory moves
        nothing in the application, and the only status this constructor sets is `:55`'s
        `title+": "+dir+name` — the one with no null guard.

        A `classmethod` rather than a fourth-with-a-default parameter, for the reason
        `open_dialog.with_default_dir` gives: the overloads are **not** one method with an
        optional argument, and folding them would hide three differences behind an
        argument's presence. `ij1/plugin_installer.py`'s `:86` is the caller that wants
        this one.
        """
        self = cls.__new__(cls)
        self.dir = None                                   # :16
        self.name = None                                  # :17
        self.title = title                                # :46
        self.ext = extension                              # :47
        if self.is_macro():                               # :48
            return self                                   # :49
        default_name = set_extension(default_name, extension)   # :50
        if prefs.bit(prefs.JFILE_CHOOSER_BIT):            # :51
            j_save(title, default_dir, default_name)      # :52
        else:
            self._save(title, default_dir, default_name)  # :54
        IJ.show_status(f"{title}: {_java_str(self.dir)}{_java_str(self.name)}")   # :55
        return self

    def is_macro(self):
        """SaveDialog.isMacro, SaveDialog.java:58-79 — pure string work, and the live half.

            String macroOptions = Macro.getOptions();
            if (macroOptions!=null) {
                String path = Macro.getValue(macroOptions, title, null);
                if (path==null) path = Macro.getValue(macroOptions, "path", null);
                ... macro-variable lookup ...
                if (path!=null) { Opener o = new Opener();
                    dir = o.getDir(path); name = o.getName(path); return true; }
            }
            return false;

        **The title is tried first and `path` second** (`:61-63`), and the title key is
        **one word**: `Macro.getValue` trims its key at the first space and lower-cases it
        (`Macro.java:159-168`). Every `SaveDialog` title in ij1 begins with `Save`, so all of
        them — `Save As`, `Save as Tiff`, `Save Selection...`, `Save Coordinates as Text...`,
        `Save as Text`, `Save as AVI...`, `Save Plugin, Macro or Script...` — look up the
        single key **`save`**, and a macro cannot steer one of these choosers without
        steering every one it opens.

        Every cell in `docs/wayfinder/command-effects.tsv` for these rows took the *second*
        key, because `command_effects.js`'s one options string is `path=…`; had it been
        `save=…` the answer would have been identical, which is a coincidence worth knowing
        rather than relying on.

        **`:64-70` is `OpenDialog.lookupPathVariable`'s body, inlined.** The two are the
        same seven lines — the dot test, the existence test, the `&` strip and the
        interpreter read — and `open_dialog.lookup_path_variable` already transcribes them
        with the proof that the inner branch cannot fire without an interpreter. Called
        rather than copied, with ij1's duplication recorded here: if the two ever diverge
        it is ij1 that diverged, and this citation is where a reader would find out.

        **The `File.exists()` at `:64` is a filesystem read inside a string method**, and
        it is the one statement of this class that is not pure. A path with no dot that
        *does* exist skips the variable lookup entirely; one that does not is tried as a
        macro variable's name. Reproduced because a caller passing `results` — a plausible
        title with no dot — takes different arms depending on whether a folder called
        `results` sits in the process's working directory.
        """
        macro_options = macro.get_options()               # :59
        if macro_options is not None:                     # :60
            path = macro.get_value(macro_options, self.title, None)   # :61
            if path is None:                              # :62
                path = macro.get_value(macro_options, "path", None)   # :63
            if (path is not None and "." not in path                  # :64
                    and not os.path.exists(path)):
                path = open_dialog.lookup_path_variable(path)         # :66-69
            if path is not None:                          # :71
                self.dir = opener.get_dir(path)           # :73
                self.name = opener.get_name(path)         # :74
                return True                               # :75
        return False                                      # :78

    def _save(self, title, default_dir, default_name):
        """SaveDialog.save, SaveDialog.java:189-236 — the AWT arm, **the built one**.

        Eleven statements, and three of them are not about choosing a file:

          * **`:196-202`, the Windows repair, and it is not `OpenDialog`'s.** The reading
            side rewrites `/` to `\\` unconditionally (`OpenDialog.java:174-175`); this one
            asks the filesystem whether the directory exists and takes
            `getCanonicalPath()` if it does, swallowing the `IOException` if it does not
            (`:199-201`). So a forward-slashed directory that has been deleted since the
            last save reaches `FileDialog.setDirectory` unrepaired here and repaired
            there, and the stored string both arms read is one `OpenDialog` static.
          * **`:208-228`, the extension repair**, which is where `noExtension` and
            `setExtension` disagree and where `.raw` clears `ext` outright (`:209-210`) so
            that a raw save keeps whatever the user typed.
          * **`:229`, `IJ.debugMode` logging `origName+"->"+name`**, the only place the
            repair is observable from outside. Omitted: PyFiji has no `IJ.debugMode`, which
            is the same ruling `fractal_box_counter.py:114` and `fft_filter.py:125` made
            for their own log lines, and the line writes where nothing reads.

        `:230` reads the directory back **after** the name repair and `:231-232` aborts the
        macro on a cancel; `:233-235` disposes the dialog and, only when `IJ.getInstance()`
        was null, the `Frame` `:191` made for it. The owner choice is `ui/`'s business for
        `generic_dialog._parent`'s reason, so the parent is not picked here.
        """
        if show_listener is None:
            raise NotTranscribed(
                f"SaveDialog({title!r}) reached the AWT arm (SaveDialog.java:189-236) "
                "with no dialog installed — ui/save_dialog.install has not run, so there "
                "is nothing to put on screen. A test wanting no window should substitute "
                "the listener rather than reach this")
        if default_dir is not None:                       # :195
            if IJ.is_windows() and "/" in default_dir:    # :196
                if os.path.isdir(default_dir):            # :198
                    try:
                        default_dir = os.path.realpath(default_dir)   # :200
                    except OSError:                       # :201
                        pass
        picked = show_listener(title, default_dir, default_name)      # :205-206
        if picked is None:                                # getFile() was null
            directory, self.name = None, None             # :206, :230
        else:
            directory, self.name = picked                 # :206, :230
        orig_name = self.name                             # :207
        if no_extension(self.name):                       # :208
            if self.ext == ".raw":                        # :209
                self.ext = None                           # :210
            self.name = set_extension(self.name, self.ext)            # :211
            dialog = (self.name is not None and self.name != orig_name    # :212
                      and IJ.is_mac_osx() and not IJ.is_macro())
            if dialog:                                    # :213
                if os.path.exists(str(directory) + str(self.get_file_name())):   # :214-215
                    self.name = _replace_file_dialog(self.name)   # :217-227
        # `:229`, `if (IJ.debugMode) IJ.log(origName+"->"+name)`. Named in the docstring
        # above; PyFiji has no `IJ.debugMode`, so the guard is permanently false.
        self.dir = directory                              # :230

    def get_directory(self):
        """SaveDialog.getDirectory, SaveDialog.java:245-248 — **and it writes**.

        `OpenDialog.setLastDirectory(dir)` on every call, including a call that returns
        `None`. The same unconditional write `OpenDialog.getDirectory` makes
        (`OpenDialog.java:205`), and the same consequence: reading the directory twice is
        not free, and a cancelled save has already overwritten `getLastDirectory()` with
        null by the time anyone asks.
        """
        open_dialog.set_last_directory(self.dir)          # :246
        return self.dir                                   # :247

    def get_file_name(self):
        """SaveDialog.getFileName, SaveDialog.java:251-258 — guarded, where the sibling is not.

        `lastName` moves **only when `name` is non-null** (`:252`, `:255`). So after a
        cancel `getLastDirectory()` holds null and `getLastName()` still holds the previous
        file — the asymmetry `open_dialog.get_file_name` records in the same two adjacent
        methods, inherited here unchanged.
        """
        if self.name is not None:                         # :252
            if IJ.recording() and self.dir is not None:   # :253
                recorder.record_path(self.title, self.dir + self.name)   # :254
            open_dialog.set_last_name(self.name)          # :255
        return self.name                                  # :257

    @staticmethod
    def get_path(imp, extension):
        """SaveDialog.getPath, SaveDialog.java:260-267 — the static, and the cancel is null.

            String title = imp!=null?imp.getTitle():"Untitled";
            SaveDialog sd = new SaveDialog("Save As", title, extension);
            if (sd.getFileName()==null) return null;
            else return sd.getDirectory()+sd.getFileName();

        The dialog's **title is the literal `"Save As"`** where `FileSaver.getPath`'s is
        `"Save as "+type` (`FileSaver.java:71-81`) — six characters apart on screen and the
        **same key** to a macro, because `is_macro` above trims both to `save`. Both reach
        this class; only this one is a static, and its callers are outside `ij.io`.

        `getFileName()` is called twice on the success path and `getDirectory()` once,
        which is three writes to `OpenDialog`'s statics for one saved file.
        """
        title = imp.title if imp is not None else "Untitled"          # :261
        sd = SaveDialog("Save As", title, extension)                  # :262
        if sd.get_file_name() is None:                                # :263
            return None                                               # :264
        return sd.get_directory() + sd.get_file_name()                # :266
