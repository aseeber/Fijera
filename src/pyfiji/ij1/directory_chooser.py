"""TRANSCRIPTION — ij/io/DirectoryChooser.java, the folder chooser.

132 lines, no row of its own, and **four labels behind it**: `Process ▸ Batch`'s four rows
all end here, one by calling it and three through a `Button` (`ij1/batch_measure.py`,
`ij1/batch_converter.py`, `ij1/batch_processor.py`). It is the one arm of `IJ.getDirectory`
that is a *dialog* rather than a path expression — `IJ.java:1904-1910`, the `else` under
fourteen named titles — which is why `ij1/ij.py`'s `get_directory` could build all fourteen
at #500 and still refuse.

THE CLASS IS WRITTEN TWICE AND PyFiji HAS ONE COPY, WHICH IS ADR 0009's RESULT AND NOT A FOLD
=============================================================================================
`getDirectoryUsingJFileChooser` (`:37-66`) and `getDirectoryUsingJFileChooserOnThisThread`
(`:69-94`) are **the same twenty-four statements twice**, differing only in that the first
wraps its body in `EventQueue.invokeAndWait(new Runnable(){...})` and the second does not.
The constructor picks between them on `EventQueue.isDispatchThread()` (`:27-30`), because a
Swing dialog must be built on the EDT and `invokeAndWait` from the EDT deadlocks.

That fork has no counterpart here, and the reason is measured rather than assumed:
`ui/generic_dialog`'s docstring records that Qt's `AutoConnection` **delivers a same-thread
emit directly and queues a cross-thread one**, so one `marshal().directory_dialog.emit(...)`
is `invokeAndWait` when it has to be and a direct call when it must not be. The one place
the difference is still visible is `ui/directory_chooser._show`'s undeliverable-emit guard,
which is `ui/open_dialog`'s and is there because a same-thread emit nobody received is the
one failure that would otherwise wait forever.

So `_choose` below is one body where ij1 has two, and this docstring is the citation for
both. That is the opposite of the `"startup"`/`"imagej"` ruling in `ij1/ij.py` — *"ij1
writes it twice. Transcribed twice, not folded: a reader following `:1883` wants a line at
`:1883`"* — and the difference is that there the two copies are **reachable on different
inputs** and here they are reachable on different *threads*, a distinction PyFiji's seam
removes rather than reproduces.

WHAT THE PLATFORM DRAWS, AND WHY THIS ONE IS NOT `OpenDialog`'s FREE RIDE
=========================================================================
`ui/open_dialog.py`'s main fidelity result is that `java.awt.FileDialog` and
`QFileDialog.getOpenFileName` **converge on one window** because neither toolkit draws it:
both end in the shell's `#32770` common dialog. **That argument does not carry here**, and
`ij1/batch_measure.py` has had the fidelity question standing open against this class since
#340: ij1's chooser is `javax.swing.JFileChooser` under `Java2.setSystemLookAndFeel()`
(`:39`, `:71`) — Java painting its own widgets in a Windows theme — where Qt's
`getExistingDirectory` with native dialogs on is the shell's folder picker. The two are
**different windows**, and nothing in this tree measures the difference.

So this module's divergence is declared rather than discharged, and it is declared at the
one place a row can see it: `ui/directory_chooser.run_choose`. The committed cell's term is
`dlg=JDialog[Choose a Folder]` (`command-effects.tsv:341`) — a *title on a modal window*,
which is what this port reproduces; its pixels are the part that has no reference and could
not get one, for the reason `ui/open_dialog.py` gives under **platform** — *"a shell file
dialog draws this machine's own folder listing and its address bar spells the default
directory, so the capture would be a redaction leak arriving in the shape of a reference
asset, and `tools/redaction_sweep.py` cannot read a PNG"*.

`setApproveButtonText("Select")` (`:55`, `:85`) goes with it: Qt's static convenience call
has no approve-button label, and relabelling it would mean constructing a `QFileDialog` with
`DontUseNativeDialog` — which would trade a one-word difference for a whole non-native
window. `APPROVE_BUTTON_TEXT` below is the name of what is not drawn.

THE THREE PIECES OF STATE A CHOOSER BUILT FOR ONE ROW WOULD HAVE SKIPPED
========================================================================
`ij1/batch_measure.py` priced this class at *"a ticket's worth of decisions"* and named
three; all three are here.

  * **The macro arm has no `path=` fallback** (`:22-24`). `Macro.getValue(options, title,
    null)` looks the *title* up as a key and defaults to null, where `OpenDialog`'s reads
    `Macro.getValue(options, title, path)` with a real default and `SaveDialog`'s falls back
    on `"path"`. So a macro that does not name the title gets a real dialog — which is why
    the reference harness, driving this row by `IJ.run`, spent `ms_a=1208` here against
    `53`/`52`/`60` for its three siblings.

    **And the key is not the title.** `Macro.getValue` trims at the first space *and* the
    first colon and lower-cases (`Macro.java:159-168`), so a chooser's macro key is its
    title's **first word**: `choose` for `"Choose a Folder"`, `input` and `output` for
    `BatchProcessor`'s two. That is `trimKey`'s general rule arriving at a window title
    rather than at a dialog label, and it carries the same hazard ij1's javadoc warns plugin
    authors about — two chooser titles sharing a first word would be one macro key.
  * **`IJ.getDirectory` saves and restores `OpenDialog.defaultDirectory` around the whole
    construction** (`IJ.java:1905`, `:1908`), and the chooser *writes* that static on a
    successful pick (`:60`, `:90`). So the write is undone one frame up, and the only caller
    for whom it survives is one that constructs this class directly — of which ij1 has
    sixteen outside `IJ`. Both halves are transcribed, in their own methods, because a
    reader who sees only one of them would conclude the opposite about each.
  * **`Recorder.recordPath` on the way out** (`:122`), guarded by `IJ.recording() &&
    !IJ.isMacOSX()`. Wired to `recorder.record_path(self.title, self.directory)` when a
    Recorder window is open.

THE SWALLOW IS TRANSCRIBED AND IT IS NARROWED BY EXACTLY ONE EXCEPTION
======================================================================
`:64` and `:92` are `catch (Exception e) {}` around the entire chooser. It is not decoration:
`invokeAndWait` wraps anything the `Runnable` throws in an `InvocationTargetException`, so a
`JFileChooser` that fails leaves `directory` null and the caller reads a **cancel**. That is
observable — `IJ.getDirectory` then calls `Macro.abort()` — and `_choose` reproduces it.

`NotTranscribed` is re-raised through it, and that is a deliberate departure rather than an
oversight. A refusal swallowed here would come back as a cancelled dialog: the row would
return quietly, `command_survey` would report it running, and the ratchet that exists to
catch exactly this would read green. ADR 0018 §2's rule that a row says why rather than
doing nothing, met from inside a `try`.

NOT TRANSCRIBED
===============
* `System.setProperty("apple.awt.fileDialogForDirectories", ...)` (`:100`, `:113`) inside
  `getDirectoryUsingFileDialog` — an Apple AWT peer hint with no Python/Qt counterpart;
  `ij1/system_properties.py` answers reads and has no setter, and Qt's native folder picker
  is already `QFileDialog.getExistingDirectory`.
* `chooser.setDragEnabled(true)` and `new DragAndDropHandler(chooser)` (`:46-47`, `:76-77`)
  — dropping a folder *onto* the chooser. `ij1/drag_and_drop.py` is `ij.plugin.DragAndDrop`,
  the application-window target, and this is a different class of ij1's that this port has no
  line of; a native folder picker accepts a drop from the shell either way.
* `IJ.debugMode`'s three `IJ.log` lines (`:51-52`, `:81-82`, `:103-104`, `:119-120`).
  `ij1/ij.py` has no `debugMode`, so there is no flag to be false.
"""
from __future__ import annotations

from pyfiji.ij1 import ij as ij_module, macro, open_dialog, prefs, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `chooser.setApproveButtonText("Select")`, `:55` and `:85` — the word the OK button of a
#: `JFileChooser` says here instead of *Open*. Declared and **not drawn**: see the module
#: docstring's second section. `ui/directory_chooser.run_choose` is where the absence is.
APPROVE_BUTTON_TEXT = "Select"

#: `JFileChooser.DIRECTORIES_ONLY`, the mode `:45` and `:75` set — and the whole of what makes
#: this a *folder* chooser rather than `OpenDialog`'s. Swing's three are `FILES_ONLY = 0`,
#: `DIRECTORIES_ONLY = 1`, `FILES_AND_DIRECTORIES = 2`; the value is declared rather than the
#: line cited, because `javax.swing` is not in `build/ij1src` and a line number nothing in
#: this repository can open is a citation a reader cannot check.
#:
#: Qt's counterpart is the **choice of static call** (`getExistingDirectory`) and not a flag,
#: so this constant has no reader in `ui/` and is here because the mode is the class's one
#: idea — `ij1/open_dialog.py` and `ij1/save_dialog.py` differ from it by nothing else.
DIRECTORIES_ONLY = 1

#: `:152-167` — `Recorder.recordPath` at `:121-122` is wired in `get_directory`.


#: `ui/directory_chooser.install` points this at the function that puts a real folder
#: dialog on screen. `None` in a test and in a headless run, and `_choose` below then says so
#: by name rather than failing inside Qt — the same seam shape `open_dialog.show_listener`
#: and `generic_dialog.show_listener` have.
show_listener = None


def set_default_directory(directory):
    """DirectoryChooser.setDefaultDirectory, DirectoryChooser.java:127-130 — **and it tests.**

        if (dir==null || (new File(dir)).isDirectory())
            OpenDialog.setDefaultDirectory(dir);

    A static with a guard, where `OpenDialog.setDefaultDirectory` has none: a path that is not
    a folder is **dropped silently** here and stored there. So the two statics that look like
    one are not, and which of them a caller reaches decides whether a bad string survives.

    ij1 has no caller for this method anywhere in 1.54p — `grep -rn "DirectoryChooser.setDefaultDirectory"
    ij/` answers with this declaration alone — which is the same shape `ij1/sync_windows.py`
    recorded for three of its own at #552. It is transcribed because it is the class's only
    public surface besides the constructor and `getDirectory`, and a reader who found it
    missing could not tell a reading from an oversight.

    `batch_converter.is_directory`'s `ValueError` guard is reused for `File.isDirectory()`'s
    *false for a name the filesystem cannot hold*, which is the same argument one class over:
    the string here is whatever a caller passed and is not under this code's control.
    """
    from pyfiji.ij1.batch_converter import is_directory

    if directory is None or is_directory(directory):              # :128
        open_dialog.set_default_directory(directory)              # :129


class DirectoryChooser:
    """DirectoryChooser, DirectoryChooser.java:12-132.

    **The constructor is the dialog**, which is the shape `OpenDialog` and `SaveDialog` share
    and the reason all three read their answer back through a getter: `new
    DirectoryChooser(title)` blocks until the user is done and `getDirectory()` then reports.

    Two fields (`:13-14`): `directory` and `title` (recorded via `recorder.record_path` at `:122`).
    """

    def __init__(self, title):
        """DirectoryChooser(String), DirectoryChooser.java:17-34.

            this.title = title;
            if (IJ.isMacOSX() && !Prefs.useJFileChooser)
                getDirectoryUsingFileDialog(title);
            else {
                String macroOptions = Macro.getOptions();
                if (macroOptions!=null)
                    directory = Macro.getValue(macroOptions, title, null);
                if (directory==null) {
                    IJ.showStatus(title);
                    if (EventQueue.isDispatchThread()) ... else ...
                    IJ.showStatus("");
                }
            }

        **`IJ.showStatus(title)` brackets the dialog** (`:26`, `:31`) and the second call
        clears it. It is the one piece of application state this class writes on *every* path
        through the chooser, including a cancelled one, and it is the reason a cancelled
        `Process ▸ Batch ▸ Measure...` leaves the status bar empty rather than holding
        whatever was there before the click.

        **The macro arm's `null` default is the whole of its behaviour** and it is why this
        guard is written as ij1 writes it: `directory` is tested for null *after* the macro
        read rather than inside it, so a macro that does name the title skips the dialog and
        one that does not falls through to it with nothing lost. `SaveDialog`'s equivalent
        has a `path=` fallback and `OpenDialog`'s has a real default, so this is the one of
        the three that cannot be answered by a recorded macro that forgot the key.
        """
        self.directory = None                                     # :13
        self.title = title                                        # :18
        # `:19-20` in Java routes macOS to AWT's `apple.awt.fileDialogForDirectories` hack
        # (`_get_directory_using_file_dialog`, transcribed below for provenance). In Qt,
        # `QFileDialog.getExistingDirectory` is already the native folder picker on macOS,
        # Linux, and Windows alike, so all platforms take the macro + `_choose` seam.
        macro_options = macro.get_options()                       # :22
        if macro_options is not None:                             # :23
            self.directory = macro.get_value(                     # :24
                macro_options, title, None)
        if self.directory is None:                                # :25
            IJ.show_status(title)                                 # :26
            # `:27-30`'s `EventQueue.isDispatchThread()` fork is one call here; the
            # module docstring is the citation for both of ij1's bodies.
            self._choose(title)                                   # :28, :30
            IJ.show_status("")                                    # :31

    def _get_directory_using_file_dialog(self, title):
        """getDirectoryUsingFileDialog, DirectoryChooser.java:97-115 — the macOS FileDialog arm.

            boolean saveUseJFC = Prefs.useJFileChooser;
            Prefs.useJFileChooser = false;
            System.setProperty("apple.awt.fileDialogForDirectories", "true");
            String dir = OpenDialog.getDefaultDirectory();
            ...
            OpenDialog od = new OpenDialog(title, dir, null);
            String odDir = od.getDirectory();
            if (odDir==null)
                directory = null;
            else {
                directory = odDir + od.getFileName() + "/";
                OpenDialog.setDefaultDirectory(directory);
            }
            System.setProperty("apple.awt.fileDialogForDirectories", "false");
            Prefs.useJFileChooser = saveUseJFC;

        `DirectoryChooser.__init__` routes all platforms through `_choose` because Qt's
        `QFileDialog.getExistingDirectory` is already the native folder picker on macOS,
        Linux, and Windows alike; this method transcribes `:97-115` for direct callers and
        provenance.

        `System.setProperty("apple.awt.fileDialogForDirectories", ...)` (`:100`, `:113`) is
        an Apple AWT peer hint with no Python/Qt counterpart (`ij1/system_properties.py`
        has no setter), and `IJ.debugMode` (`:103-104`) has no flag here.
        `Prefs.useJFileChooser` is restored in a `finally` so an exception from `OpenDialog`
        cannot leave bit 5 cleared.
        """
        save_use_jfc = prefs.bit(prefs.JFILE_CHOOSER_BIT)         # :98
        prefs.set(                                                # :99
            prefs.OPTIONS,
            prefs.get(prefs.OPTIONS) & ~prefs.JFILE_CHOOSER_BIT.mask,
        )
        # :100 (`System.setProperty("apple.awt.fileDialogForDirectories", "true")`):
        # Apple AWT peer hint with no Python/Qt counterpart.
        try:
            dir_ = open_dialog.get_default_directory()            # :101
            # :102-104: `IJ.debugMode` log omitted — `ij1/ij.py` has no `debugMode`.
            od = open_dialog.OpenDialog.with_default_dir(         # :105
                title, dir_, None)
            od_dir = od.get_directory()                           # :106
            if od_dir is None:                                    # :107
                self.directory = None                             # :108
            else:                                                 # :109
                od_name = od.get_file_name()                      # :110
                self.directory = (                                # :110
                    od_dir + ("null" if od_name is None else od_name) + "/"
                )
                open_dialog.set_default_directory(self.directory)  # :111
        finally:
            # :113 (`System.setProperty("apple.awt.fileDialogForDirectories", "false")`):
            # Apple AWT peer hint with no Python/Qt counterpart.
            word = prefs.get(prefs.OPTIONS)                       # :114
            if save_use_jfc:                                      # :114
                prefs.set(prefs.OPTIONS, word | prefs.JFILE_CHOOSER_BIT.mask)
            else:
                prefs.set(prefs.OPTIONS, word & ~prefs.JFILE_CHOOSER_BIT.mask)

    def _choose(self, title):
        """getDirectoryUsingJFileChooser*, DirectoryChooser.java:37-66 **and** :69-94.

            JFileChooser chooser = new JFileChooser();
            chooser.setDialogTitle(title);
            chooser.setFileSelectionMode(JFileChooser.DIRECTORIES_ONLY);
            chooser.setDragEnabled(true);
            chooser.setTransferHandler(new DragAndDropHandler(chooser));
            String defaultDir = OpenDialog.getDefaultDirectory();
            if (defaultDir!=null) { ... chooser.setCurrentDirectory(new File(defaultDir)); }
            chooser.setApproveButtonText("Select");
            if (chooser.showOpenDialog(null)==JFileChooser.APPROVE_OPTION) {
                File file = chooser.getSelectedFile();
                directory = file.getAbsolutePath();
                directory = IJ.addSeparator(directory);
                OpenDialog.setDefaultDirectory(directory);
            }

        One body for ij1's two — see the module docstring's first section for why that is
        ADR 0009's result rather than a fold.

        **`getAbsolutePath()` and then `addSeparator`** (`:58-59`, `:88-89`) is the pair that
        decides what the caller gets: a bare folder path with the platform separator put back
        on the end, which is what makes `dir + list[i]` at `BatchMeasure.java:19` a path
        rather than a concatenation. `ui/directory_chooser.split_picked` is where Qt's forward
        slashes become the platform's, for `ui/open_dialog.split_picked`'s reason — a PyFiji
        that stored Qt's separators would make ij1's own `:174-175` slash workaround fire on
        every second open.

        **The write at `:60`/`:90` is undone by this class's only caller.**
        `IJ.getDirectory` reads `OpenDialog.getDefaultDirectory()` before constructing and
        writes it back after (`IJ.java:1905`, `:1908`), so a row that goes through `IJ` sees
        the static unchanged. Transcribed here anyway: the sixteen callers in ij1 that
        construct this class directly do not restore it, and a port that moved the write into
        `IJ.getDirectory` would have made those sixteen wrong.

        `Java2.setSystemLookAndFeel()` and its restore (`:38-39`, `:65`) have no counterpart:
        they are Swing's pluggable look-and-feel, and a native Qt dialog is already the
        platform's. The module docstring is where that difference is declared, because it is
        the reason this chooser is not `OpenDialog`'s free ride.
        """
        if show_listener is None:
            raise NotTranscribed(
                f"DirectoryChooser({title!r}) reached the chooser "
                "(DirectoryChooser.java:37-66, :69-94) with no dialog installed — "
                "ui/directory_chooser.install has not run, so there is nothing to put on "
                "screen. A test wanting no window should substitute the listener rather "
                "than reach this")
        default_dir = open_dialog.get_default_directory()         # :48, :78
        try:
            # `:64`/`:92`'s `catch (Exception e) {}`, narrowed by one — see the module
            # docstring. A `NotTranscribed` swallowed here would come back as a cancel and
            # read as a row that runs.
            picked = show_listener(title, default_dir)            # :49-56, :79-86
        except NotTranscribed:
            raise
        except Exception:                                         # :64, :92
            return
        if picked is not None:                                    # :56, :86
            directory = ij_module.add_separator(picked)           # :58-59, :88-89
            self.directory = directory
            open_dialog.set_default_directory(directory)          # :60, :90

    def get_directory(self):
        """DirectoryChooser.getDirectory, DirectoryChooser.java:118-124.

            if (IJ.debugMode) IJ.log("DirectoryChooser.getDirectory: "+directory);
            if (IJ.recording() && !IJ.isMacOSX())
                Recorder.recordPath(title, directory);
            return directory;

        **A plain getter here and a *writing* one in `OpenDialog`**, which is worth stating
        because the two classes otherwise read alike: `OpenDialog.getDirectory` sets the
        static `lastDir` on every call including a null one (`OpenDialog.java:205`), and this
        one sets nothing. So reading this twice is free and reading that twice is not.

        `IJ.debugMode` is `:119-120` and has no flag here.
        """
        if IJ.recording() and not IJ.is_mac_osx():                # :121
            recorder.record_path(self.title, self.directory)      # :122
        return self.directory                                     # :123


def get_directory(title):
    """`IJ.java:1904-1910`, the `else` arm of `IJ.getDirectory` — **four statements and a
    dialog**, as a function of this module rather than a branch of `ij1/ij.py`.

        String defaultDir = OpenDialog.getDefaultDirectory();
        DirectoryChooser dc = new DirectoryChooser(title);
        dir = dc.getDirectory();
        OpenDialog.setDefaultDirectory(defaultDir);
        if (dir==null) Macro.abort();

    **It lives here and not there for an import reason that `ij1/ij.py`'s own docstring
    already states**: that module's arms import per-arm because `prefs.IMPORT_SEQUENCE_DIR`
    calls `get_directory("downloads")` at `prefs.py`'s import time, and this arm would drag in
    `macro`, `open_dialog` and this module underneath a half-built `prefs`. The `else` there
    is now one `from … import` and one call, taken only when a title misses all fourteen.

    **The restore at `:1908` runs on the cancel path too**, which is the statement order that
    matters: `dc.getDirectory()` is read *before* the static goes back, so a chooser that
    wrote the static on a successful pick has its write undone and the value the caller gets
    is unaffected. A transcription that restored first would be the same five statements with
    one observable difference, and it is the one thing a test can see from outside.

    `Macro.abort()` is `ij1/macro.py`'s flag and not a throw — its docstring is the ruling:
    PyFiji names a command thread after its command, so no thread here ends `Macro$` and the
    `RuntimeException(MACRO_CANCELED)` arm is unreachable. **That is the divergence the
    committed cell shows**: `command-effects.tsv:341` records `threw=java.lang.RuntimeException:
    Macro canceled` because the reference harness drove the row from an interpreter thread,
    where a user clicking `Process ▸ Batch ▸ Measure...` and cancelling gets the flag set and
    a quiet return. `tests/test_directory_chooser.py` grades both halves.
    """
    default_dir = open_dialog.get_default_directory()             # IJ.java:1905
    dc = DirectoryChooser(title)                                  # :1906
    dir_ = dc.get_directory()                                     # :1907
    open_dialog.set_default_directory(default_dir)                # :1908
    if dir_ is None:                                              # :1909
        macro.abort()
    return dir_


def reset():
    """NOT ij1's — clear the module seam, for `open_dialog.reset`'s reason.

    One slot rather than four, because this class keeps its state on the instance and the
    only thing that outlives a chooser is the listener `ui/directory_chooser.install` set. A
    test that installed one and left it installed would decide the next test's outcome, which
    is the shape `tests/conftest.py`'s `_no_leaked_*` fixtures exist for.
    """
    global show_listener

    show_listener = None
