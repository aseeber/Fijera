"""TRANSCRIPTION — ij/plugin/NextImageOpener.java, `File > Open Next`.

**The cell is a dialog ij1 raises about the image the row is leaving, not about the one it
was asked to open.** `dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]` is the whole of this
row's observable on both specimens, and the class opens the next file *successfully* before
it gets there: the box is `"Save changes to \\"s.tif\\"?"`, asked because the precondition
edited a pixel and left `changes` set. So a reading that takes the dialog for the row's own
question — *which file next?* — has the arm backwards.

WHICH ARM, AND THE FOUR FACTS THAT DECIDE IT
============================================
`docs/wayfinder/macro-fork.tsv` pins it as `structural:yes-no-cancel@NextImageOpener.open:92`
with `reference_arm = yes-no-cancel=cancelled`, and every step down to it is decided by the
precondition rather than by the specimen — which is why the cell is invariant:

1. **The working directory holds exactly two files, and the row needs the second.**
   `command_effects.js:2174-2177` wipes `W` and copies `s.tif` and `o.tif` into it before any
   window opens. `getNext` sorts the two names, finds `s.tif` at index 1, wraps past the end
   to index 0 and returns `o.tif` — so the row has somewhere to go. With one file in the
   directory `thisfile` is 0, the wrap lands back on itself, the `while` at `:139` never runs
   and `run` returns at `:52` having done nothing at all.
2. **The front image is the specimen, and its `FileInfo` names that directory.**
   `IJ.getImage()` is `s.tif` (`command_effects.js:2198-2203` shows `second` *first*, so the
   specimen ends up current), and it was opened from `W`, so `:41`'s null test is false and
   the titled `IJ.error` at `:42` is not the arm either.
3. **`o.tif` opens.** It is an 8x8 `ByteProcessor` saved as a TIFF (`:1973-1979`), so
   `IJ.openImage` returns non-null and `open`'s `imp2==null` arm at `:78` is skipped.
4. **`changes` is set.** The precondition's fourteenth statement edits one pixel and sets it
   (`command_effects.js:1289-1294`), so `:85` is true and the row reaches `:92`.

**The dismisser pressed Cancel**, and the cell is what proves it: `CANCEL_ORDER`
(`command_effects.js:807`) tries `"cancel"` before `"don't save"`, `YesNoCancelDialog.java:
33-36` gives a message starting with *"Save"* the buttons `Save` / `Don't Save` / `Cancel`,
and `open` returns `"Canceled"` at `:94` without touching either image. Had it pressed
*Don't Save*, `:100` would have cleared `changes` and `:108` would have replaced the
specimen's pixels with `o.tif`'s — and the cell's `after` side would carry a new image
rather than `-`.

WHY THE TITLE IN THE CELL IS NOT THE TITLE IN THE SOURCE
=========================================================
`:92` passes the literal `"ImageJ"` and the reference recorded `(Fiji Is Just) ImageJ`. That
is `imagej-legacy`'s app-name patch, which rewrites the same literal wherever ij1 spells it:
`IJ.java:842`'s `title2 = title!=null?title:"ImageJ"` is the other side of it, and every
untitled `IJ.error` in `command-effects.tsv` logs `(Fiji Is Just) ImageJ: <msg>`
(`docs/wayfinder/binary-rows.md:47`). So the `dlg=` term names **which** class ij1 built and
**not** which call site, exactly as `dlg=MessageDialog[Stack Inserter]` does one submenu over
— and here the ambiguity is real: `ImageWindow.java:438` raises the same class with the same
patched title and the same *"Save changes to"* message. Only the precondition says which.

WHAT THIS PORT REACHES, AND WHERE IT STOPS
==========================================
Every statement down to `:92`. `IJ.getImage`, `ImagePlus.getOriginalFileInfo`, the four
`FileInfo` fields, `Opener.getFileType` and its three text types, and the TIFF reader behind
`IJ.openImage` are all built; `ij.util.StringSorter.sort` was not, and `folder_opener.sort`
is it — this row is its first caller, and its sibling `sortNumerically` had been transcribed
there since `File > Import > Image Sequence...`.

**Everything after `:92` as well, since
[#620](https://github.com/aseeber/PyFiji/issues/620).** What was not built was the box, and
only the box: `ij.gui.YesNoCancelDialog` is a raw modal `java.awt.Dialog`
(`YesNoCancelDialog.java:8`) with three buttons, and the answer decides whether a file is
written, replaced or left alone. This row was the `a modal message box` queue's **last**
label — the mechanism's third declared site (`tools/mechanism_reach.py:1327`) and the only
row that ever reached it through that site rather than through `MessageDialog` — so the
name left `command_survey.MECHANISM_NAMES` on the commit that built the class.

**[#509](https://github.com/aseeber/PyFiji/issues/509) is why it was alone, and it also
named exactly what would be owed.** That ticket built `IJ.showMessage` and the entry's
other three labels ran, because `IJ.java:816-817` is `else System.out.println(msg)` under a
javadoc promising it (`:803`) and a headless PyFiji is the `ij==null` case.
`YesNoCancelDialog` has no such arm: its constructor is unconditional at
`NextImageOpener.java:92`, it takes `imp0.getWindow()` rather than the application as its
parent, and there is no answer to print — the three buttons *are* the return value. The
clause before that one read *"unlike `IJ.showMessage`, it has no default to accept"* and
named the right difference for the wrong reason; the difference that decides it is that one
method has a headless arm written into ij1 and the other has none. Both readings stood up:
the class was built with a `show_listener` seam and no fallback, and a port with no host
installed raises a `RuntimeError` saying which of the two ways to install one has not run.
**The queue did not split**, and `docs/wayfinder/the-message-box.md` §8's arithmetic for
declining the split — one row under the name — is the same arithmetic that retired it.

**The refusal was at `:92` and not at `:42`**, and both arms are here: `:42` is `IJ.error`
with a title, which is a stored message, a log line and a `Macro.abort`, and this port has
all three.

THREE NAMES IN THIS CLASS THAT NOTHING READS
============================================
* **`closeCurrent` (`:21`) is a field with two writers and no reader.** `:29` and `:33` set
  it false for the `backwardsc` and `forwardsc` arguments and nothing in the file ever tests
  it — so ij1's own javadoc at `:7`, *"It can leave the previous file open, or close it"*,
  describes a behaviour the class does not have. `File > Open Next` is the only one of the
  four arguments in the menu, and it would take the default either way.
* **`newTitle` (`:84`) is a local assigned and never read.**
* **`:119`'s message misnames its own condition.** `File.list()` returns null for an I/O
  error, not for an empty directory; an empty directory returns a zero-length array, finds
  no `thisfile`, and takes `:131`'s return instead. So *"getNext directory empty"* is a line
  no empty directory can produce.

All three are grep-backed in `tests/test_file_rows.py` §5 rather than asserted here.

THE CELL
========
`docs/wayfinder/command-effects.tsv:10`, both specimens, 131 ms and 204 ms:

    outcome=OK   dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]

Every other term is `-`. Nothing moved — not the front image, not the window list, not the
Log, not the file on disk — which is what a cancelled save prompt in the middle of a
three-statement method produces.
"""
from __future__ import annotations

import os
import pathlib

from pyfiji.ij1 import (file_saver, folder_opener, hyper_stack_converter, opener,
                        yes_no_cancel_dialog)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

#: `:42` — `IJ.error("Next Image", ...)`, and the title is what makes it abort the caller's
#: macro (`IJ.java:843`, `abortMacro = title!=null`). Held here rather than spelled at the
#: site because `tests/test_file_rows.py` grades the sentence against ij1's own literal.
NO_DIRECTORY_TITLE = "Next Image"

#: `:92`'s title, as ij1 spells it. The reference recorded `(Fiji Is Just) ImageJ` because
#: `imagej-legacy` rewrites this literal — see the module docstring. PyFiji is not Fiji and
#: does not patch it, so the port's spelling is ij1's.
DIALOG_TITLE = "ImageJ"

#: `:88` — the length above which `:89` breaks the message over two lines. ij1's own number.
LONG_TITLE = 22

#: ~~`NOT_TRANSCRIBED_SENTENCE`~~ and ~~`_refuse`~~ lived here from
#: [#334](https://github.com/aseeber/PyFiji/issues/334) to
#: [#620](https://github.com/aseeber/PyFiji/issues/620), which built
#: `ij.gui.YesNoCancelDialog` and took the label off `a modal message box` — the last one
#: that entry held, so the name left `command_survey.MECHANISM_NAMES` on the same commit.
#: Deleted rather than struck through, which is `stack_inserter`'s precedent at #509: a
#: raiser nothing calls is a door `tools/silent_arms.py` still counts.
#:
#: The sentence had been reworded once, by #509, to name a *class* rather than a method,
#: and that wording survived the landing intact: every clause of it was true at `:92` and
#: the class really was absent. What it could not say — because `report_mechanism_queue`
#: grades a refusal's lead and nothing after it — is that the two statements *below* the
#: box were already built, so the whole bill for this row was the 142-line dialog and
#: nothing of `open`'s tail.


def save_changes_message(title):
    """`:86-91` — the prompt's text, and the newline is a **length** decision.

        if (name.length()>22)
            msg = "Save changes to\\n" + "\\"" + name + "\\"?";
        else
            msg = "Save changes to \\"" + name + "\\"?";

    Two spellings of one sentence differing by where the break goes, because
    `MultiLineLabel` (`YesNoCancelDialog.java:26`) does no wrapping of its own. The reference
    took the short arm — `s.tif` is five characters — and the cell cannot show it either way:
    the dismisser records the dialog's class and title and never its message.
    """
    if len(title) > LONG_TITLE:                              # :88
        return 'Save changes to\n"' + title + '"?'           # :89
    return 'Save changes to "' + title + '"?'                # :91


def _listing(directory):
    """`new File(path).list()` — the names **unsorted**, or `None` for an I/O error.

    Deliberately not `folder_opener._listing`, which returns `sorted(os.listdir(...))`. That
    one feeds a caller whose next act is a numeric sort, so pre-sorting costs it nothing;
    here `:122`'s `StringSorter.sort` is the only thing that puts the names in order, and
    handing it an already-sorted list would make the one line this row's answer depends on
    inert. `CONTEXT.md`'s thirty-ninth caution is about transcribing a redundant line and
    never asserting it — this is the other side of it, and the difference is one call away.

    `os.listdir` raises where `File.list()` returns null, so the null is reproduced rather
    than left to the caller — `folder_opener._listing`'s own rule.
    """
    try:
        return os.listdir(directory)
    except OSError:
        return None


class NextImageOpener:
    """NextImageOpener, NextImageOpener.java:18-169. `PlugIn`.

    ij1's own javadoc (`:2-9`), which is a comment above the package statement and therefore
    not a javadoc at all: *"This plugin, written by Jon Harmon, implements the File/Open Next
    command. It opens the 'next' image in a directory, where 'next' can be the succeeding or
    preceeding image in the directory list. ... It can leave the previous file open, or close
    it."* The last clause is `closeCurrent`, and see the module docstring for why it is not
    true of 1.54p.
    """

    def __init__(self):
        #: `:20` — `boolean forward = true`. An **instance** field, not a static: ij1
        #: constructs a fresh `NextImageOpener` per click (`Executer`), so unlike
        #: `stack_inserter`'s two choices this carries nothing from the last run.
        self.forward = True
        #: `:21` — `boolean closeCurrent = true`. Two writers, no reader; see the module
        #: docstring. Kept because a field ij1 declares and this port drops is a difference
        #: no test could see, and because `tests/test_file_rows.py` grades the claim that it
        #: is dead against the pinned tree rather than against this comment.
        self.close_current = True
        #: `:22` — `ImagePlus imp0`, written by `run` and read by `open`.
        self.imp0 = None

    def run(self, arg):
        """run(String), NextImageOpener.java:24-53 — four arguments, and the menu sends none.

        `IJ_Props.txt` puts `Open Next` in the File menu as a bare class name, so `arg` is
        `""` on a click and the three tests at `:26-34` are all false; the other three
        spellings (`backward`, `backwardsc`, `forwardsc`) are reachable only from a
        `Plugins > Shortcuts` binding or `IJ.run`. `IJ.altKeyDown()` is the second half of
        `:26` and is what makes alt-shift-O the backward key.

        **PyFiji has one arm where `IJ.getImage` has two.** `ij.py`'s `get_image` returns
        `None` where ij1 calls `System.exit(0)` or `abort()` — its own declared divergence —
        so this adds a `None` test ij1 does not need. `noImage()` has already logged and set
        `Macro.abort` by then, so the observable is the same.

        `:40` and `:46`'s `IJ.debugMode` log lines are **named absences**: PyFiji has no
        `IJ.debugMode` (`image_writer.py:90`'s rule), and a flag with no writer would make
        both lines unreachable here in a way no test could tell from their being dropped.
        """
        if arg == "backward" or IJ.alt_key_down():           # :26
            self.forward = False
        if arg == "backwardsc":                              # :27
            self.forward = False                             # :28
            self.close_current = False                       # :29
        if arg == "forwardsc":                               # :31
            self.forward = True                              # :32
            self.close_current = False                       # :33

        self.imp0 = IJ.get_image()                           # :37
        if self.imp0 is None:
            # ij1 cannot reach here: `IJ.getImage` ends the process or throws. See above.
            return
        current_path = self.get_directory(self.imp0)         # :39
        if current_path is None:                             # :41
            IJ.error(NO_DIRECTORY_TITLE,                     # :42
                     f'Directory information for "{self.imp0.title}" not found.')
            return                                           # :43
        next_path = self.get_next(current_path,              # :45
                                  self.get_name(self.imp0), self.forward)
        if next_path is not None:                            # :48
            rtn = self.open(next_path)                       # :49
            if rtn is None:                                  # :50
                # `:51` — one retry, from the *name* of the file that would not open, so the
                # walk resumes where it stopped rather than at the current image again.
                self.open(self.get_next(
                    current_path, pathlib.PurePath(next_path).name, self.forward))

    def get_directory(self, imp):
        """getDirectory(ImagePlus), NextImageOpener.java:55-61 — `openNextDir`, then `directory`.

        `FileInfo.openNextDir` (`FileInfo.java`, written by `ij.plugin.DragAndDrop` and by
        `FolderOpener`) is what lets a *virtual* stack's member images walk their own folder
        rather than the one the stack was opened from. Nothing in this port writes it, so the
        second arm is the live one — and the precondition's specimen reaches it, because
        `opener` sets `directory` on every image it opens from a file.
        """
        fi = imp.original_file_info()                        # :56
        if fi is None:                                       # :57
            return None
        directory = fi.open_next_dir                         # :58
        if directory is None:                                # :59
            directory = fi.directory
        return directory                                     # :60

    def get_name(self, imp):
        """getName(ImagePlus), NextImageOpener.java:63-73 — the title, unless the file says.

        The order matters and is easy to read backwards: the **title** is the fallback and
        the `FileInfo` wins, so an image the user renamed still finds its place in the
        directory listing.
        """
        name = imp.title                                     # :64
        fi = imp.original_file_info()                        # :65
        if fi is not None:                                   # :66
            if fi.open_next_name is not None:                # :67
                name = fi.open_next_name                     # :68
            elif fi.file_name is not None:                   # :69
                name = fi.file_name                          # :70
        return name                                          # :72

    def open(self, next_path):
        """open(String), NextImageOpener.java:75-110 — **and it stops at `:92`**.

        Three of the four returns are strings nothing reads for their content: `run` tests
        only `rtn==null`, so `"ok"`, `"Canceled"` and the two of them at `:80` and `:109` are
        one bit carried in four spellings.

        **`:79`'s re-count is the interesting statement**, and it is why `nImages` exists: a
        reader that returns null can still have *opened* something — `Opener.openImage` hands
        some formats to a plugin that shows its own window and returns nothing — so ij1 asks
        the window manager whether the count moved rather than trusting the return. Built
        here; on the measured arm it is not reached, because `o.tif` is a TIFF and comes back
        as an `ImagePlus`.

        `:84`'s `newTitle` is a local nothing reads. Named rather than written, because a
        transcription of a dead local is a statement about ij1 that no test can tell from its
        absence — `stack_inserter.run`'s rule for `:48-49`.

        ~~*"Everything from `:93` on is **not transcribed**: the three answers,
        `FileSaver.save`, the composite test at `:102` and `ImagePlus.setImage(ImagePlus)`
        at `:108` ... two of the three are themselves unbuilt here."*~~ — **struck by
        [#620](https://github.com/aseeber/PyFiji/issues/620), and the last clause was the
        one that had gone stale.** `FileSaver.save` has run whole since
        [#517](https://github.com/aseeber/PyFiji/issues/517) built `IJ.saveAs`'s
        dispatcher, and `ImagePlus.set_image` has been a 40-statement transcription since
        `File ▸ Revert` needed it. So the only thing missing from `open`'s tail was the box
        itself, and all three of ij1's answers run here:

        * **Cancel** (`:93-94`) returns `"Canceled"` with `changes` still set and neither
          image touched. This is the arm the reference measured
          (`docs/wayfinder/macro-fork.tsv:10`, `reference_arm = yes-no-cancel=cancelled`),
          because `command_effects.js:807`'s `CANCEL_ORDER` tries `"cancel"` first.
        * **Yes/Save** (`:95-99`) writes the *old* image through `FileSaver.save()` and
          then falls through to the replacement. **`fs.save()` returning false is a second
          `"Canceled"`** (`:97-98`) and it is a different cancel: the save chooser's, two
          classes away, reached only when the title no longer matches the `FileInfo`.
        * **No/Don't Save** (`:100`) clears `changes` and falls through. Nothing else — the
          edited pixels are simply dropped, which is why this is the arm the dismisser must
          not have taken for the cell to read `-` on every term.

        **`:102`'s guard is asymmetric and that is ij1's own comment.** `!(imp0 instanceof
        CompositeImage) && (imp2.isComposite() || imp2.isHyperStack())` — the *source* is
        tested by class and the *destination* by predicate, because `:103` says
        `setImage` does not work in that one direction. ADR 0007 has no `CompositeImage`
        subclass, so the class test is `imp0.composite` here and
        `hyper_stack_converter.is_composite` is the predicate's four conjuncts; see that
        function for why the pair is not one field.

        **The `:104-106` arm leaves `imp0` pointing at a different image**, which is the
        only write to that field outside `run`. Nothing reads it afterwards — `open`
        returns on the next statement and `run`'s retry at `:51` calls `open` again, which
        re-reads the field — so the assignment is ij1 keeping an invariant no caller
        checks. Transcribed because it is one statement and because dropping it would make
        a second call on the retry path read the closed image.
        """
        n_images = len(WindowManager.images)                 # :76
        imp2 = IJ.open_image(next_path)                      # :77
        if imp2 is None:                                     # :78
            if len(WindowManager.images) > n_images:         # :79
                return "ok"                                  # :80
            return None                                      # :82
        if self.imp0.changes:                                # :85
            d = yes_no_cancel_dialog.YesNoCancelDialog(      # :92
                self.imp0.get_window(), DIALOG_TITLE,
                save_changes_message(self.imp0.title))
            if d.cancel_pressed:                             # :93
                return "Canceled"                            # :94
            if d.yes_pressed:                                # :95
                fs = file_saver.FileSaver(self.imp0)         # :96
                if not fs.save():                            # :97
                    return "Canceled"                        # :98
            self.imp0.changes = False                        # :100
        if (not self.imp0.composite                          # :102
                and (hyper_stack_converter.is_composite(imp2)
                     or imp2.is_hyperstack())):
            imp2.show()                                      # :104
            self.imp0.close()                                # :105
            self.imp0 = imp2                                 # :106
        else:
            self.imp0.set_image(imp2)                        # :108
        return "ok"                                          # :109

    def get_next(self, path, image_name, forward):
        """getNext(String, String, boolean), NextImageOpener.java:113-167 — a ring walk.

        The candidate index wraps at both ends (`:136-137`, `:160-161`) and the loop stops
        when it comes back to where it started, so a directory whose only image is the
        current one returns null rather than reopening it. That is the arm a one-file working
        directory takes, and it is why `command_effects.js` staging **two** files in `W` is
        load-bearing for this row's cell.

        **Two kinds of skip and they are not the same test**: a dotted name or a directory at
        `:144`, which is decided without opening anything, and one of three file *types* at
        `:149-151`, which is decided by `Opener.getFileType`. That second one is itself mixed
        — `TEXT` and `ROI` are sniffed from the bytes and `JAVA_OR_TEXT` from the suffix
        (`Opener.java:1387-1389`) — and the image magics are tested *first*, which is what
        settles the interesting pair: a `.txt` holding a TIFF is offered and a `.tif` holding
        text is skipped.

        `path + names[candidate]` (`:140`) inserts **no separator**. It works because
        `FileInfo.directory` carries a trailing one — `opener` writes `str(path.parent) +
        os.sep` (`opener.py:1385`) exactly as ij1's `FileOpener` does. An `openNextDir` set
        without one would build a path ij1 cannot open either.
        """
        directory = pathlib.Path(path)                       # :114
        if not directory.is_dir():                           # :115
            return None                                      # :116
        names = _listing(directory)                          # :117
        if names is None:                                    # :118
            # `:119`'s message says *empty* and its condition is an I/O error. See the module
            # docstring: an empty directory returns a zero-length array and leaves by `:131`.
            IJ.log("getNext directory empty: " + str(path))  # :119
            return None                                      # :120
        folder_opener.sort(names)                            # :122
        thisfile = -1                                        # :123
        for i in range(len(names)):                          # :124
            if names[i] == image_name:                       # :125
                thisfile = i                                 # :126
                break                                        # :127
        if thisfile == -1:                                   # :131
            return None

        candidate = thisfile + 1                             # :134
        if not forward:                                      # :135
            candidate = thisfile - 1
        if candidate < 0:                                    # :136
            candidate = len(names) - 1
        if candidate == len(names):                          # :137
            candidate = 0
        while candidate != thisfile:                         # :139
            next_path = str(path) + names[candidate]         # :140
            next_file = pathlib.Path(next_path)              # :142
            can_open = True                                  # :143
            if names[candidate].startswith(".") or next_file.is_dir():   # :144
                can_open = False                             # :145
            if can_open:                                     # :146
                file_type = opener.get_file_type(next_path)  # :147-148
                if file_type in (opener.JAVA_OR_TEXT, opener.ROI, opener.TEXT):   # :149-150
                    can_open = False                         # :151
            if can_open:                                     # :153
                return next_path                             # :154
            if forward:                                      # :156
                candidate = candidate + 1                    # :157
            else:
                candidate = candidate - 1                    # :159
            if candidate < 0:                                # :160
                candidate = len(names) - 1
            if candidate == len(names):                      # :161
                candidate = 0
        return None                                          # :166


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_ROWS` and not `MENU_GAPS` as of
#: [#620](https://github.com/aseeber/PyFiji/issues/620), under the same rule that put it in
#: the other table and under `stack_inserter.MENU_ROWS`' precedent for making the move: the
#: declaration follows *the arm the reference measured*, that arm is
#: `yes-no-cancel=cancelled`, and it is now a statement this port executes rather than one
#: it raises on.
#:
#: There is no `BUILT_LABELS` here because the module declares one label, which is
#: `executer.ROW_DECLARATIONS`' rule: the tuple is required of a module registering more
#: than one.
MENU_ROWS = {
    "Open Next": "",                                         # menus.py:3189, shift-O
}

MENU_COMMAND = NextImageOpener
