"""TRANSCRIPTION — ij/plugin/SimpleCommands.java, the 24 rows of #147.

One class, twelve submenu paths, both evidence tiers — the extreme case of
[#142](https://github.com/aseeber/PyFiji/issues/142)'s first clause and the reason the class
is the ticket unit at all. `SimpleCommands` tied **14 backlog groups together and generated 91
of the 147 shared-class group pairs in the whole graph**, which is what a twenty-arm `else if`
chain scattered across `File`, `Edit`, `Image`, `Plugins` and `Help` looks like from the
submenu side.

Its own javadoc claims three commands (`:13-14`). It answers **twenty arguments**, and the
menu reaches all twenty-four rows: `arg.startsWith("showdir")` (`:55-56`) is one arm serving
seven of them.

FOUR ROWS RUN AND TWENTY REFUSE BY NAME, AND THE SPLIT IS NOT ABOUT LINE COUNT
=============================================================================
Every arm here is short — the longest is 44 lines and most are under ten. What decides
whether a row runs is not the arm; it is **what the arm reaches for**, and eleven of the
twenty arms reach straight out of this class into a mechanism ADR 0014 counts separately:

    rows  reaches                                          arms
       4  nothing PyFiji lacks                              rename, set, remove, reset
       7  `Desktop.open` on a directory                      showdir*
       4  `IJ.runMacroFile` — the macro language             display, invert, search, measure
       4  a live `ResultsTable` and its window               import, table, itor, rtoi
       2  a non-image top-level window                       fonts, interactive
       1  `IJ.showMessage` — a modal message box             about
       1  `ij.plugin.ControlPanel`'s tree window             opencp
       1  the toolbar's macro-tool slots                     magic

**Mechanisms are refused, never built here** — ADR 0014's own projection separates
*"~60 command tickets plus ~20 mechanisms"*, and #142's addendum makes a class ticket refuse
by naming a mechanism ticket instead. So `MENU_GAPS` below carries twenty entries and every
one of them names what a user is waiting on rather than the class they are looking at, which
is `executer.NeedsMechanism`'s whole reason for existing.

THE ROWS THAT RUN ARE THE ROWS WHOSE WHOLE BEHAVIOUR IS AN `ImagePlus`
=====================================================================
`rename`, `set` and `remove` move a title or a slice label; `reset`'s default choice polls
the image lock. Nothing else in the file stays inside the image, and that is the shape of the
finding: **`SimpleCommands` is not a command, it is a lobby** — a dispatch table whose arms
belong to eight different subsystems, four of which PyFiji has and four of which it does not.

WHAT THE REFERENCE MEASURED, AND THE THREE EMPTY CELLS
=====================================================
`docs/wayfinder/command-effects.tsv` has a cell for every one of the 24. Three of the four
built rows recorded **no observable at all** on either specimen — `Rename...`, `Set Label...`
and `Reset...` are three of the 65 rows
[#148](https://github.com/aseeber/PyFiji/issues/148) is about — and the reason is the same
for all three and is *not* inertness:

> **Every one opens a `GenericDialog` whose default is the value already there.** `Rename...`
> defaults the title field to `imp.getTitle()` (`:109`), `Set Label...` defaults the label
> field to the label of the current slice (`:141-146`), and `Reset...`'s choice defaults to
> `choices[0]`, `Locked Image` (`:73`). `tools/command_effects.js` drove every row with macro
> options set, so `showDialog` disposed without showing and each `getNext*` read its default
> back — and writing a value onto itself is not observable.

That is [#144](https://github.com/aseeber/PyFiji/issues/144)'s finding arriving from the
other direction: an invariant cell is **one arm of two**, and here the arm it proves is the
*identity*. So these three rows are asserted the only way an empty cell can honestly be
asserted — over **all 28 keys the instrument watches**, not over the empty string — and the
non-identity arm is asserted separately against ij1's source rather than against a cell.
`tests/test_simple_commands.py` holds both, and says which is which.

`Remove Slice Labels` is the fourth, and it is the one with pixels behind it: it is
specimen-dependent, its `img.labels` digest differs between the two specimens
(`fd546989` and `a1a43b6f`), and it is reproduced exactly.

TWO ARMS THAT NO PyFiji ROW CAN REACH, TRANSCRIBED ANYWAY
========================================================
`install` (`:33-34`) and `missing` (`:45-46`) are in the dispatch and in no menu. `install`
is `Help ▸ Installation...` in stock ImageJ and Fiji's `IJ_Props.txt` does not carry it;
`missing` is a macOS Path Randomization notice `ImageJ.java` raises by hand. Both are
reachable from a macro, so the arms are here and refuse by name — dropping them would make
`run`'s chain disagree with ij1's for an argument a script can still pass.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1 import generic_dialog, undo
from pyfiji.ij1.ij import IJ, get_directory
from pyfiji.ij1.shortfall import NotTranscribed

#: `choices`, `SimpleCommands.java:17` — a **static**, so the dialog opens on whatever was
#: picked last. Held at module scope for the same reason `image_math.LAST_MUL_VALUE` is:
#: ij1's statics outlive the command object and a per-instance copy would reset the dialog
#: between clicks.
CHOICES = ("Locked Image", "Clipboard", "Undo Buffer")

#: `choiceIndex`, `:18`. Zero, and `Locked Image` is what the reference's cell measured.
choice_index = 0

#: `searchArg`, `:16` — the previous search string, which `IJ.runMacroFile` returns and this
#: field remembers (`:116`). Kept so the `search` arm's refusal is the *only* thing missing
#: from it: with an interpreter, `search()` is one line and this is its state.
search_arg = None

#: What each unbuilt argument is waiting on, in `run`'s own order. The sentence is read by
#: `NeedsMechanism` for the eighteen of these that are menu rows and raised directly by the
#: arm for the two that are not, so a macro and a click get the same words.
#:
#: **Phrased as the mechanism and never as this class.** `NotBuilt` says *"ij1 answers this
#: row with `<class>`"*, and from today that sentence would be a lie about every row here:
#: the class is transcribed and what is missing is underneath it. That is `MECHANISM_GAPS`'
#: rule from #95, applied to twenty rows at once.
NOT_TRANSCRIBED = {
    "search": ("ij.macro.Interpreter, for IJ.runMacroFile('ij.jar:Search') "
               "(SimpleCommands.java:116)"),
    "import": ("Opener.openResultsTable and a displayed ResultsTable "
               "(SimpleCommands.java:24)"),
    "table": "Opener.openTable and a displayed ResultsTable (SimpleCommands.java:26)",
    "about": "a modal message box for IJ.showMessage (SimpleCommands.java:131-134)",
    "install": ("ij.plugin.BrowserLauncher, which IJ.runPlugIn would reach "
                "(SimpleCommands.java:127)"),
    "itor": ("a system ResultsTable and ResultsTable.createTableFromImage "
             "(SimpleCommands.java:172-174)"),
    "rtoi": ("a system ResultsTable and ResultsTable.getTableAsImage "
             "(SimpleCommands.java:178-185)"),
    "display": ("ij.macro.Interpreter, for IJ.runMacroFile('ij.jar:ShowAllLuts') "
                "(SimpleCommands.java:44)"),
    "missing": "a modal message box for IJ.showMessage (SimpleCommands.java:195-199)",
    "fonts": ("a non-image top-level window for ij.plugin.Text, started on its own thread "
              "(SimpleCommands.java:65-68)"),
    "opencp": ("ij.plugin.ControlPanel's tree window, which IJ.run would reach "
               "(SimpleCommands.java:191)"),
    "magic": ("MacroInstaller.installFromIJJar and the toolbar's macro-tool slots "
              "(SimpleCommands.java:203-211)"),
    "interactive": ("the Script Editor — ij.plugin.frame.Editor's INTERACTIVE_NAME window "
                    "(SimpleCommands.java:215-217)"),
    "measure": ("ij.macro.Interpreter, for IJ.runMacroFile('ij.jar:MeasureStack') "
                "(SimpleCommands.java:272)"),
    "invert": ("ij.macro.Interpreter, for IJ.runMacroFile('ij.jar:InvertAllLuts') "
               "(SimpleCommands.java:60)"),
}

#: `showDirectory`'s gap, which is one sentence for all seven rows because they share one
#: arm — and sharing an arm is why they share a mechanism ticket.
#:
#: **The one method in this class more than one row reaches.** #142 measured the other 251
#: cross-group row pairs `SimpleCommands` generates and **none** of them shares a method:
#: every other arm is its own `else if` calling its own helper. So the overlap that made this
#: class look like the worst tangle in the backlog is, at the level of the code, seven rows
#: and one 44-line method.
SHOW_DIRECTORY_GAP = ("a detached-process launcher for Desktop.open, which "
                      "https://github.com/aseeber/PyFiji/issues/158 owns "
                      "(SimpleCommands.java:254-263)")

#: `IJ.getDir` answers four of these seven and refuses three, and the seven refuse anyway.
#:
#: `showdirImageJ`, `showdirLuts`, `showdirMacros` and `showdirPlugins` land on arms
#: `ij.get_directory` has built (#46, #70, #75); `showdirHome`, `showdirImage` and
#: `showdirTemp` land on three of its ten unbuilt ones. **Both halves stop at the same
#: place**, so all seven name the launcher and the three name the directory arm as well —
#: a row waiting on two mechanisms that names one of them has told the reader a true thing
#: and a misleading one.
UNBUILT_DIRECTORY_ARMS = ("home", "image", "temp")


class SimpleCommands:
    """SimpleCommands, SimpleCommands.java:15-276. A `PlugIn`: `run(arg)` and nothing else.

    Registered under four labels that work and twenty that name a mechanism, plus two
    arguments no menu row carries. See the module docstring for the split and `MENU_ROWS`
    for the declaration the registry walk reads.
    """

    def run(self, arg):
        """run(String), SimpleCommands.java:20-62 — the twenty-arm chain, in ij1's order.

        **Order is transcribed even though nothing depends on it**, with one exception that
        does: `startswith("showdir")` sits at `:55`, *after* every `equals`, so an argument
        of exactly `"showdir"` would be dispatched here and `showDirectory("")` would ask
        `IJ.getDir("")`. No row carries it; the arm is placed where ij1 puts it so that a
        later argument added above cannot silently change which of the two matches.

        **And the chain has no `else`** (`:61`), so an unknown argument returns having done
        nothing. Transcribed as that rather than as an error, which is `image_math.run`'s
        precedent and the same argument: `Executer` reaching this class with an argument
        outside the table would mean the *command table* was wrong, and a silent no-op is
        what ij1 would do with it.
        """
        if arg == "search":                                    # :21-22
            self.search()
        elif arg == "import":                                  # :23-24
            self.refuse("import")
        elif arg == "table":                                   # :25-26
            self.refuse("table")
        elif arg == "rename":                                  # :27-28
            self.rename()
        elif arg == "reset":                                   # :29-30
            self.reset()
        elif arg == "about":                                   # :31-32
            self.about_plugins_help()
        elif arg == "install":                                 # :33-34
            self.installation()
        elif arg == "set":                                     # :35-36
            self.set_slice_label()
        elif arg == "remove":                                  # :37-38
            self.remove_stack_labels()
        elif arg == "itor":                                    # :39-40
            self.image_to_results()
        elif arg == "rtoi":                                    # :41-42
            self.results_to_image()
        elif arg == "display":                                 # :43-44
            self.refuse("display")
        elif arg == "missing":                                 # :45-46
            self.show_missing_plugins_message()
        elif arg == "fonts":                                   # :47-48
            self.show_fonts()
        elif arg == "opencp":                                  # :49-50
            self.open_control_panel()
        elif arg == "magic":                                   # :51-52
            self.install_magic_montage_tools()
        elif arg == "interactive":                             # :53-54
            self.open_interactive_mode_editor()
        elif arg.startswith("showdir"):                        # :55-56
            self.show_directory(arg.replace("showdir", ""))
        elif arg == "measure":                                 # :57-58
            self.measure_stack()
        elif arg == "invert":                                  # :59-60
            self.refuse("invert")
        # :61 — no `else`.

    @staticmethod
    def refuse(arg):
        """The mechanism sentence for one argument, raised.

        A method rather than an inline `raise` at each of the eleven sites, because
        `NOT_TRANSCRIBED` is then the single place a mechanism is named and
        `tests/test_simple_commands.py` can walk it. The four arms below that have a body
        worth transcribing call this at the line they stop on, so the citation in the
        sentence is the line and not the arm.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arg]} yet")

    # -- the four that run --------------------------------------------------
    def rename(self):
        """rename, SimpleCommands.java:106-113 — `Image ▸ Rename...` and the ROI popup's row.

        Six lines, and the `getTitle()` in the middle is why the reference's cell is empty:

            ImagePlus imp = IJ.getImage();
            GenericDialog gd = new GenericDialog("Rename");
            gd.addStringField("Title:", imp.getTitle(), 30);
            gd.showDialog();
            if (!gd.wasCanceled())
                imp.setTitle(gd.getNextString());

        **`setTitle` is called on cancel-not-taken only**, so the field's default is the
        current title and accepting it writes the title onto itself. `img.title` is one of
        the 28 keys the instrument watches and it did not move, which is the *identity*
        arm — see the module docstring.

        `imp.set_title` is not a plain assignment: it also repaints the window, because
        `Converter.run` calls `setTitle(getTitle())` purely for that side effect
        (`ImagePlus.set_title`). So the identity arm is observable *somewhere* — in the
        `Window` menu's size column — just not in any key this reference records.
        """
        imp = IJ.get_image()                                        # :107
        if imp is None:
            # `IJ.getImage` returns None where ij1 aborts the macro or exits the JVM
            # (`ij.get_image`'s declared divergence). Every caller tests for it.
            return
        gd = generic_dialog.GenericDialog("Rename")                 # :108
        gd.add_string_field("Title:", imp.title, 30)                # :109
        gd.show_dialog()                                            # :110
        if not gd.was_canceled:                                     # :111
            imp.set_title(gd.get_next_string())                     # :112

    def set_slice_label(self):
        """setSliceLabel, SimpleCommands.java:137-158 — `Image ▸ Stacks ▸ Tools  ▸ Set Label...`.

        **Three guards on the write, and the middle one is the reason the cell is empty:**

            if (label2!=null && !label2.equals(label)) {      // :150
                if (label2.length()==0)
                    label2 = null;                            // :152
                stack.setSliceLabel(label2, n);
                imp.setProp("Slice_Label", label2);
                imp.repaintWindow();
            }

        `label2` starts as the current label (`:141-144`), so accepting the default fails
        `!label2.equals(label)` and **none of the three writes happens**. Not the dialog
        being cancelled — the dialog was accepted and the value was unchanged, which is a
        different arm with the same empty cell.

        **The empty string is not the same as no label** (`:151-152`): clearing the field
        stores `null`, so a label can be removed through this row as well as set. That is the
        one place `Set Label...` and `Remove Slice Labels` overlap, and they overlap in
        behaviour rather than in code.

        `n` is `getCurrentSlice()` and the dialog's *title* carries it (`:145`), so two
        clicks on different slices are two different dialogs — worth keeping because the
        title is the only thing telling a user which slice they are about to label.

        ADR 0007 folded `ImageStack` into `ImagePlus`, so `getStack()` is `materialise_stack`
        plus this image: the label store is `slice_labels` and `imp.set_slice_label` is the
        setter beside `imp.slice_label`.
        """
        imp = IJ.get_image()                                        # :138
        if imp is None:
            return
        imp.materialise_stack()                                     # :139, `getStack()`
        n = imp.current_slice                                       # :140
        label = imp.slice_label(n)                                  # :141
        label2 = label                                              # :142
        if label2 is None:                                          # :143-144
            label2 = ""
        gd = generic_dialog.GenericDialog(f"Set Slice Label ({n})")  # :145
        gd.add_string_field("Label:", label2, 30)                   # :146
        gd.show_dialog()                                            # :147
        if not gd.was_canceled:                                     # :148
            label2 = gd.get_next_string()                           # :149
            if label2 is not None and label2 != label:              # :150
                if len(label2) == 0:                                # :151
                    label2 = None                                   # :152
                imp.set_slice_label(label2, n)                      # :153
                imp.set_prop("Slice_Label", label2)                 # :154
                imp.repaint_window()                                # :155

    def remove_stack_labels(self):
        """removeStackLabels, SimpleCommands.java:160-169 — the one specimen-dependent row
        of the four, and the only one with a digest to hit.

            for (int i=1; i<=size; i++)
                stack.setSliceLabel(null, i);
            if (size==1)
                imp.setProp("Slice_Label", null);
            imp.repaintWindow();

        **The `size==1` guard is the whole subtlety.** A one-slice image's label is not
        stored — `getStack()` derives it from the `Slice_Label` prop or from `Info`
        (`ImagePlus.java:1776-1780`, and `imp.slice_label`'s docstring) — so clearing the
        stack's array would leave the derivation to put it straight back. Clearing the prop
        is what actually removes it, and it is done *only* for one slice: on a stack the prop
        is not what the labels come from.

        Reproduced, and the reference is the check: `img.labels` goes `b59b3f49` -> `fd546989`
        on the 17-slice 8-bit specimen and `e223743b` -> `a1a43b6f` on the 16-slice 16-bit
        one. Those two after-values are `dstr` over `"|null"` repeated 17 and 16 times, so
        the digest also confirms `labels_digest`' rule that a null label contributes the four
        characters `null` — the same rule #57 confirmed from `Bat Cochlea Volume`, arriving
        here from the write side rather than the read side.

        No `IJ.getImage()` null guard in ij1 and none here beyond the shared one: `:161` is
        the same call every other arm makes.
        """
        imp = IJ.get_image()                                        # :161
        if imp is None:
            return
        imp.materialise_stack()                                     # :162, `getStack()`
        size = imp.stack_size()                                     # :163
        for i in range(1, size + 1):                                # :164
            imp.set_slice_label(None, i)                            # :165
        if size == 1:                                               # :166
            imp.set_prop("Slice_Label", None)                       # :167
        imp.repaint_window()                                        # :168

    def reset(self):
        """reset, SimpleCommands.java:71-82 — `Plugins ▸ Utilities ▸ Reset...`, three choices.

            gd.addChoice("Reset:", choices, choices[choiceIndex]);
            ...
            switch (choiceIndex) {
                case 0: unlock(); break;
                case 1: resetClipboard(); break;
                case 2: resetUndo(); break;
            }

        **Two of the three are built and the middle one is not**, which is
        `image_math.py`'s shape at the level of a dialog choice rather than a label:
        `Locked Image` and `Undo Buffer` run, `Clipboard` refuses by name. The row is in
        `BUILT_LABELS` because a click runs — and `choices[0]` is the default, so the arm
        the reference measured is the one that works.

        `choiceIndex` is a **static** (`:18`) and `:76` writes it, so the dialog reopens on
        whatever was picked last. Reproduced as a module global: a per-instance copy would
        make every click default to `Locked Image`, which is a different application.
        """
        global choice_index
        gd = generic_dialog.GenericDialog("")                       # :72
        gd.add_choice("Reset:", list(CHOICES), CHOICES[choice_index])  # :73
        gd.show_dialog()                                            # :74
        if gd.was_canceled:                                         # :75
            return
        choice_index = gd.get_next_choice_index()                   # :76
        if choice_index == 0:                                       # :78
            self.unlock()
        elif choice_index == 1:                                     # :79
            self.reset_clipboard()
        elif choice_index == 2:                                     # :80
            self.reset_undo()

    @staticmethod
    def unlock():
        """unlock, SimpleCommands.java:84-94 — the `Locked Image` choice, and it **beeps on
        success**.

            boolean wasUnlocked = imp.lockSilently();
            if (wasUnlocked)
                IJ.showStatus("\\""+imp.getTitle()+"\\" is not locked");
            else {
                IJ.showStatus("\\""+imp.getTitle()+"\\" is now unlocked");
                IJ.beep();
            }
            imp.unlock();

        The naming is inverted from what it looks like: `lockSilently` **takes** the lock and
        returns whether it got it, so `wasUnlocked == true` means *the image was free, there
        was nothing to unlock* — the quiet path. The beep is the loud one, and it fires when
        the poll **failed**, i.e. when a lock really was broken.

        `imp.unlock()` runs on both arms (`:93`), outside the `if`. On the success arm that
        releases the lock this method just took; on the failure arm it releases somebody
        else's, which `ImagePlus.unlock`'s wrong-thread rule allows on purpose and is exactly
        what makes this row work at all.

        The reference's cell is empty because the specimen's image was not locked: the quiet
        arm, `showStatus` only, and the status bar is not one of the 28 watched keys. So the
        *loud* arm is the assertion this row owes off the source, and
        `tests/test_simple_commands.py` takes it with a lock held by another thread.
        """
        imp = IJ.get_image()                                        # :85
        if imp is None:
            return
        was_unlocked = imp.lock_silently()                          # :86
        if was_unlocked:                                            # :87
            IJ.show_status(f'"{imp.title}" is not locked')          # :88
        else:
            IJ.show_status(f'"{imp.title}" is now unlocked')        # :90
            IJ.beep()                                               # :91
        imp.unlock()                                                # :93

    @staticmethod
    def reset_clipboard():
        """resetClipboard, SimpleCommands.java:96-99 — the one choice of three that refuses.

            ImagePlus.resetClipboard();
            IJ.showStatus("Clipboard reset");

        `ImagePlus.clipboard` is a static PyFiji has never had: `Edit ▸ Copy` and
        `Edit ▸ Paste` are unbuilt, `trimProcessor`'s docstring already records the absence
        from the other side, and `clip` is one of the thirteen keys
        `command_survey.PRODUCED` deliberately cannot answer. So there is no buffer to reset
        and no way to observe one being reset.

        Refused here rather than by adding an empty static to `ImagePlus`, which would be a
        method claiming a mechanism it does not implement — `CONTEXT.md`'s twelfth caution.
        """
        raise NotTranscribed(
            "PyFiji has no clipboard for ImagePlus.resetClipboard to reset "
            "(SimpleCommands.java:97) — Edit > Copy and Edit > Paste are unbuilt, and "
            "`clip` is one of the keys command_survey.PRODUCED cannot answer")

    @staticmethod
    def reset_undo():
        """resetUndo, SimpleCommands.java:101-104 — `Undo.setup(Undo.NOTHING, null)`.

        Built, and `ij1/undo.py`'s `setup` cites this very line as the source of the
        empty-the-slot idiom (`:42-46`): `imp==null` empties the slot whatever `what` says,
        and the order matters because `whatToUndo = NOTHING` happens *before* `reset()`.

        So the third choice of this dialog is the one caller ij1 has for that arm, and it was
        transcribed before any row could reach it.
        """
        undo.Undo.setup(undo.NOTHING, None)                         # :102
        IJ.show_status("Undo reset")                                # :103

    # -- the twenty that refuse, with the four that have a body worth having --
    def show_fonts(self):
        """showFonts, SimpleCommands.java:64-69 — and the `Thread` is why its cell is empty.

            Thread t = new Thread(new Runnable() {
                public void run() {IJ.runPlugIn("ij.plugin.Text", "");}
            });
            t.start();

        `ij.plugin.Text` opens the `Fonts` window. **The instrument can see non-image
        windows** — `wins` is one of its keys and `Table...` and `Interactive Interpreter...`
        both record one appearing — so the empty cell here is not the window being invisible
        to it. It is the `start()`: the arm returns immediately and the reference sampled
        before the new thread had registered anything.

        That is the sharpest of the three reasons a cell in this file is empty, and the only
        one that is an **instrument gap** rather than an identity arm. #148's fifteenth-caution
        argument in one row: an empty cell is absence of evidence, not evidence of inertness.

        `synchronized` on `:64` is on the method, not the thread body, and guards nothing
        this arm touches — recorded because a reader looking for what it protects will not
        find it either.
        """
        self.refuse("fonts")                                        # :66

    def installation(self):
        """installation, SimpleCommands.java:119-128 — three platform arms and no menu row.

            String url = IJ.URL2+"/docs/install/";
            if (IJ.isMacintosh()) url += "osx.html";
            else if (IJ.isWindows()) url += "windows.html";
            else if (IJ.isLinux()) url += "linux.html";
            IJ.runPlugIn("ij.plugin.BrowserLauncher", url);

        **Note there is no `else`**: on any fourth platform the URL is the directory and the
        browser gets a listing. The three-arm chain is transcribed rather than reduced to
        Windows, because `IJ.isWindows` is a property of the machine and baking the answer in
        is how a port stops being a transcription.

        No row carries `install` in Fiji's command table. The arm is here because a macro can
        pass the argument — see the module docstring's last section.
        """
        url = IJ_URL2 + "/docs/install/"                            # :120
        # `isMacintosh` and `isLinux` are not transcribed — `ij.py` has `is_windows` alone,
        # because every reference row in this repository was measured on Windows and a
        # platform test with no measurement behind it is a guess. So the chain here is the
        # one arm that can be checked, and the two that cannot are named rather than
        # invented: on this machine `:123-124` is the live branch.
        if IJ.is_windows():                                         # :123-124
            url += "windows.html"
        self.refuse("install")                                      # :127, with `url` built

    def about_plugins_help(self):
        """aboutPluginsHelp, SimpleCommands.java:130-135 — `Help ▸ About Plugins ▸ About This
        Submenu...`, one `IJ.showMessage` and nothing else.

        The message text is transcribed as `ABOUT_PLUGINS_MESSAGE` below rather than dropped,
        because it is the whole of the row: when the modal message box exists, this arm is
        `IJ.showMessage(title, ABOUT_PLUGINS_MESSAGE)` and no more work is owed.

        **`IJ.error` exists here and `IJ.showMessage` does not, and the difference is not
        cosmetic.** `ij.error` records the message and logs it, deliberately, so an error
        PyFiji cannot draw is not swallowed. `showMessage` has no such channel and building
        one would be the 263-row mechanism
        [#150](https://github.com/aseeber/PyFiji/issues/150) is ranking, not a line in a
        command ticket.
        """
        self.refuse("about")                                        # :131-134

    def image_to_results(self):
        """imageToResults, SimpleCommands.java:171-175 — `Image ▸ Transform ▸ Image to Results`.

            ResultsTable rt = ResultsTable.createTableFromImage(IJ.getImage());
            if (rt!=null)
                rt.show("Results");

        `ij1/results_table.py` is a **format**: it reads and writes the table's text and has
        no `createTableFromImage`, no system-table singleton and no window. The cell is
        `rtn`/`rthead`/`rt` — three of the thirteen keys `PRODUCED` cannot answer — so this
        row cannot be asserted even if the arm were written.

        Specimen-dependent, and the reference proves the interesting half: the two cells
        differ only in the `rt` digest, so the *shape* of the table is the ROI's rectangle
        (16 rows, columns `X32`..`X47`) on both specimens and only the values change.
        """
        self.refuse("itor")                                         # :172

    def results_to_image(self):
        """resultsToImage, SimpleCommands.java:177-186 — the reverse, and its error arm is
        the one PyFiji would always take.

            ResultsTable rt = ResultsTable.getResultsTable();
            if (rt==null || rt.size()==0) {
                IJ.error("Results to Image", "The Results table is empty");
                return;
            }

        **PyFiji has no system Results table, so `getResultsTable()` has no answer at all** —
        not an empty one. That is why this refuses rather than transcribing the error arm:
        an arm that reports *"the Results table is empty"* when there is no such table would
        be a true sentence for a false reason, and a user would go looking for a table to
        fill.

        The reference measured the *success* arm — a 2x2 32-bit image titled `Results Table`,
        from the two-row table the precondition leaves in front — which is the arm that needs
        `getTableAsImage` as well as the singleton.
        """
        self.refuse("rtoi")                                         # :178

    def show_missing_plugins_message(self):
        """showMissingPluginsMessage, SimpleCommands.java:194-200 — macOS Path Randomization.

        No menu row on any platform: `ImageJ.java` raises it by hand when a plugin scan comes
        back empty on macOS. Same mechanism as `about` above, and here for the same reason
        `install` is — the argument is reachable from a macro.
        """
        self.refuse("missing")                                      # :195-199

    def open_control_panel(self):
        """openControlPanel, SimpleCommands.java:188-192 — `Help ▸ Examples ▸ Open as Panel`,
        and its cell is **two preference keys**, which is a trap worth naming.

            Prefs.set("Control_Panel.@Main", "51 22 92 426");
            Prefs.set("Control_Panel.Help.Examples", "144 107 261 373");
            IJ.run("Control Panel...", "");

        `prefs.set` is built, so two of these three lines are one call each and the row looks
        half-done for free. **It is not, and the reference is what says so**: the cell records
        `Control_Panel.@Main` ending at `51 22 136 426` — width **136**, not the 92 this
        method writes. The Control Panel window opened, resized itself and wrote the pref
        back. So reproducing the *cell* means reproducing the window, and writing the two
        literals would produce a value Fiji never leaves behind.

        That is `CONTEXT.md`'s caution about a line credited with a mechanism it does not
        implement, arriving as a *measurement* rather than as a review comment: the two
        `Prefs.set` calls are visible, cheap and wrong on their own.
        """
        self.refuse("opencp")                                       # :191

    def install_magic_montage_tools(self):
        """installMagicMontageTools, SimpleCommands.java:202-212 — and the shift key picks
        the arm.

            String path = "/macros/MagicMontageTools.txt";
            MacroInstaller mi = new MacroInstaller();
            if (IJ.shiftKeyDown())
                 Toolbar.showCode(name, mi.openFromIJJar(path));
            else
                try { mi.installFromIJJar(path); } catch (Exception e) {}

        `ij1/macro_installer.py` has `install` and the tool slots; what neither arm can reach
        is `openFromIJJar` — the read of a text file **out of `ij.jar`**, which is the same
        resource channel `IJ.runMacroFile("ij.jar:...")` uses for the four interpreter rows
        above and is unbuilt for the same reason.

        **The `catch (Exception e) {}` at `:211` is empty**, so on the ordinary path a failure
        to install is completely silent. Recorded because the empty cell in the reference is
        consistent with the install succeeding *and* with it failing, and no reading of the
        cell can tell those apart — a second row for #148's argument.
        """
        self.refuse("magic")                                        # :203-211

    def open_interactive_mode_editor(self):
        """openInteractiveModeEditor, SimpleCommands.java:214-218 — three lines and a whole
        subsystem.

            Editor ed = new Editor();
            ed.setSize(600, 500);
            ed.create(Editor.INTERACTIVE_NAME, "");

        `ij.plugin.frame.Editor` is the Script Editor, which #142 measured as one of exactly
        **three** classes in the hand-off graph wanted by more than one ticket — the other two
        being `BrowserLauncher` and `RoiManager`, and all three mechanisms. It also gates the
        85 `Help ▸ Examples` ladder rows, which is why #150 ranks it at 45 rows rather than at
        one.

        The cell records `wins=Results>Results|Interactive Interpreter`, so what a user is
        waiting on is a titled top-level window in `WindowManager`'s non-image registry —
        `wins` again, and `fonts` above wants the same thing.
        """
        self.refuse("interactive")                                  # :215-217

    def show_directory(self, arg):
        """showDirectory, SimpleCommands.java:220-264 — **the seven `File ▸ Show Folder`
        rows**, one arm, and the longest method in the file.

        Everything down to `:245` is path resolution and four error arms; `:247-263` is the
        launch, and the launch is the gap. Transcribed to the line it stops on rather than
        refused whole, because `MECHANISM_GAPS`' rule is that *a label lands there when its
        own arm is built and a mechanism is the only thing left* — and a claim that the rest
        of the arm is built has to be checkable.

        **Two things a reading of the seven labels gets wrong.**

        * `arg.toLowerCase()` at `:221` is applied to the *stripped* argument, so
          `showdirImageJ` asks `IJ.getDir("imagej")` and `showdirLuts` asks for `"luts"`.
          Four of the seven therefore hit arms `ij.get_directory` has built and three hit
          unbuilt ones — see `UNBUILT_DIRECTORY_ARMS`.
        * `"image"` has an error arm of its own at `:224-228` that is **not** about the
          directory: with no image at all it is `IJ.noImage()`, and with an image that has
          never been saved it is *"No file is associated with front image"*. Then `:238-243`
          checks the same thing again through a second `IJ.getDir("image")`. Two guards on
          one condition, and the second one is unreachable — `path` cannot be non-null at
          `:238` and null at `:239`. Recorded, not simplified: a port that drops ij1's
          redundant guard has to be able to say it was redundant.

        **And a built `IJ.getDirectory` arm is not the same as a folder that exists.** The four
        arms `ij.get_directory` answers give *three* outcomes in PyFiji's own tree, measured:
        `imagej` names a directory that is there and reaches the launcher; `luts` names
        `<imagej>/luts/`, which is not, and stops at `:233-236`; `macros` and `plugins` return
        **`None`** — `Menus.getPlugInsPath()` found no tree — and stop at `:229-231`, a
        *different* `IJ.error("Folder not found: ")` four lines up. Two spellings of one
        message, which a reader merges and a caller cannot. So exactly one of the seven rows
        gets as far as the launcher on this machine, and which one depends on the installation
        in front of it — which is why `MENU_GAPS` names the launcher for all seven instead of
        trying to be per-row clever about a folder.

        The Linux arm at `:247-253` is `Runtime.exec("xdg-open")` and the fallback at
        `:254-263` is `Desktop.open`, whose failure message concatenates both errors. Both
        are the same mechanism from PyFiji's side and #158 owns it.
        """
        arg = arg.lower()                                           # :221
        path = None
        if arg not in UNBUILT_DIRECTORY_ARMS:                       # `ij.get_directory`
            path = get_directory(arg)                               # :222
        if path is None:                                            # :223
            if arg == "image":                                      # :224
                # :225-228 — the two arms, and neither is the folder being absent.
                raise NotTranscribed(
                    "PyFiji has no IJ.getDirectory('image') arm, so File > Show Folder > "
                    "Image cannot tell an unsaved image from a missing folder "
                    "(SimpleCommands.java:224-228)")
            if arg in UNBUILT_DIRECTORY_ARMS:
                # The three rows whose directory arm is unbuilt: named as well as the
                # launcher, because a row waiting on two mechanisms that names one has
                # told the reader a true thing and a misleading one.
                raise NotTranscribed(
                    f"PyFiji has no IJ.getDirectory({arg!r}) arm, and no "
                    f"{SHOW_DIRECTORY_GAP} either")
            IJ.error("Folder not found: " + arg)                    # :230
            return                                                  # :231
        # `:233-237` — the directory has to exist on disk as well as be nameable.
        if not pathlib.Path(path).is_dir():                         # :233-234
            IJ.error("Folder not found: " + arg)                    # :235
            return                                                  # :236
        # `:238-244` is the unreachable second `"image"` guard described above.
        raise NotTranscribed(f"PyFiji has no {SHOW_DIRECTORY_GAP} yet")   # :254-263

    def measure_stack(self):
        """measureStack, SimpleCommands.java:266-274 — `Image ▸ Stacks ▸ Measure Stack...`,
        and its **first** arm is built.

            if (imp.isLocked()) {
                IJ.showStatus("Image is locked: \\""+imp.getTitle()+"\\"");
                IJ.beep();
            } else
                IJ.runMacroFile("ij.jar:MeasureStack", null);

        The locked arm is `showStatus` and `beep`, both of which PyFiji has; the else-arm is
        the interpreter. So the row refuses, and it refuses at the *else* — which is worth
        naming precisely, because a row whose only working arm is its own failure notice is
        not a working row. Transcribed to the branch so that the day the interpreter lands,
        the locked arm is already here and asserted.

        Specimen-dependent, and the cell says why: `rtn` is 17 on the 17-slice specimen and
        16 on the 16-slice one, plus `img.slice` moves to the last slice. One measurement per
        slice, so the row's observable is the stack's depth.
        """
        imp = IJ.get_image()                                        # :267
        if imp is None:
            return
        if imp.locked:                                              # :268
            IJ.show_status(f'Image is locked: "{imp.title}"')       # :269
            IJ.beep()                                               # :270
            return
        self.refuse("measure")                                      # :272

    def search(self):
        """search, SimpleCommands.java:115-117 — one line, and the return value is the state.

            searchArg = IJ.runMacroFile("ij.jar:Search", searchArg);

        The macro's return value is remembered in the static (`search_arg` here), so the
        search box reopens with the previous term. Nothing else is owed: with an interpreter
        this arm is complete.

        Its cell is empty and its `ms` is 1755 and 1885 — by far the slowest of the 24 — so
        the macro ran, took nearly two seconds, and left nothing any watched key can see.
        A third shape for #148: not an identity arm and not a sampling race, but work done
        entirely inside a subsystem the instrument does not observe.
        """
        self.refuse("search")                                       # :116


#: `IJ.URL2`, `IJ.java:29` — the documentation host `installation` and two message texts
#: build URLs against. Here rather than in `ij.py` because these three sites are its only
#: readers in the tree and `ij.py` has no other use for it yet.
IJ_URL2 = "https://imagej.net/ij"

#: `aboutPluginsHelp`'s message body, `SimpleCommands.java:132-134` — the whole of the row
#: once a modal message box exists. Newlines and the lone space on the third line are ij1's:
#: `"\\n \\n"` is how it spaces a paragraph in an AWT message, and a transcription that
#: normalised it would change what the box looks like.
ABOUT_PLUGINS_MESSAGE = (
    "Plugins packaged as JAR files can add entries\n"
    "to this submenu. There is an example at\n \n"
    + IJ_URL2 + "/plugins/jar-demo.html")

#: The four rows a click **runs**, `label -> argument`. Arguments come from
#: `IJ_Props.txt` except `rename`, which `Menus.addMenuBar` installs by hand
#: (`menus.py:3276`) and which the ROI popup also carries (`popup03`).
MENU_ROWS = {
    "Rename...": "rename",                    # menus.py:3276 + popup03
    "Set Label...": "set",                    # IJ_Props.txt tools_12
    "Remove Slice Labels": "remove",          # IJ_Props.txt tools_10
    "Reset...": "reset",                      # IJ_Props.txt utilities15
}

MENU_COMMAND = SimpleCommands

#: All four of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' fourth bullet: a module
#: registering more than one label must declare the subset a click actually runs, and
#: `command_survey.is_built` reads it per label.
#:
#: **Equal to `MENU_ROWS` here, and the declaration is still required.** The eighteen labels
#: this class does not run are not in `MENU_ROWS` at all — they are `MENU_GAPS`, registered
#: as `NeedsMechanism` by `executer.register_menu_rows` — so this tuple has nothing to
#: exclude. Which is the shape #141 wanted: the split between running and refusing is drawn
#: at the *registration*, and `BUILT_LABELS` is the second opinion that says so.
BUILT_LABELS = ("Rename...", "Set Label...", "Remove Slice Labels", "Reset...")

#: The rows that refuse, `label -> mechanism` — `executer.MECHANISM_GAPS`' entries for this
#: class, declared beside the arm each one stops on.
#:
#: **Twenty at once, against one before this ticket.** `MECHANISM_GAPS` held a single entry
#: (`writer.py`'s `Tiff...`), so this is the first ticket to use the table at the scale ADR
#: 0014 predicted for it — and the twenty carry **fourteen distinct sentences**, which is the
#: prediction's other half: *"the queue behind a mechanism does not empty, it re-forms behind
#: the next one"*. Paying https://github.com/aseeber/PyFiji/issues/158 — the largest single
#: mechanism here, seven rows — would leave **thirteen** of these twenty exactly where they
#: are, on six other mechanisms.
#:
#: Read every count off the table, never off this sentence —
#: `tests/test_simple_commands.py` derives all three.
MENU_GAPS = {
    # `File ▸ Show Folder`, seven rows on one arm — https://github.com/aseeber/PyFiji/issues/158
    "Home": SHOW_DIRECTORY_GAP,
    "Image": SHOW_DIRECTORY_GAP,
    "ImageJ": SHOW_DIRECTORY_GAP,
    "LUTs": SHOW_DIRECTORY_GAP,
    "Macros": SHOW_DIRECTORY_GAP,
    "Plugins": SHOW_DIRECTORY_GAP,
    "temp": SHOW_DIRECTORY_GAP,
    # The macro language, four rows in three submenus.
    "Display LUTs": NOT_TRANSCRIBED["display"],
    "Invert LUTs": NOT_TRANSCRIBED["invert"],
    "Search...": NOT_TRANSCRIBED["search"],
    "Measure Stack...": NOT_TRANSCRIBED["measure"],
    # A live ResultsTable and its window, four rows.
    "Results... ": NOT_TRANSCRIBED["import"],       # the trailing space is IJ_Props.txt's
    "Table... ": NOT_TRANSCRIBED["table"],          # import07, likewise
    "Image to Results": NOT_TRANSCRIBED["itor"],
    "Results to Image": NOT_TRANSCRIBED["rtoi"],
    # One non-image top-level window each.
    "Fonts...": NOT_TRANSCRIBED["fonts"],
    "Interactive Interpreter...": NOT_TRANSCRIBED["interactive"],
    # One each.
    "About This Submenu...": NOT_TRANSCRIBED["about"],
    "Open as Panel": NOT_TRANSCRIBED["opencp"],
    "Magic Montage Tools": NOT_TRANSCRIBED["magic"],
}
