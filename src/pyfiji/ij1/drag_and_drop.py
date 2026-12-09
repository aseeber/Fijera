"""TRANSCRIPTION — ij/plugin/DragAndDrop.java, the whole class bar its AWT wiring.

**221 lines, and this is the first ticket where the reading was right.** Every earlier
transcription that read Fiji's behaviour off ij1's source has been corrected by a
launch at least once — the startup line's prefix (#15), a one-slice stack's label
(#55), `Prefs.useJFileChooser` (#61). Here `tools/dragdrop_reference.js` confirmed the
premise instead of overturning it: Fiji installs **ij1's own** `ij.plugin.DragAndDrop`
on all three components, all three `DropTarget`s active, and stock ij1 at the same jar
does the same.

What the measuring *did* overturn is the arithmetic, and that is section 2 below.

THE THREE SURFACES
==================
`run(String)` (`:28-34`) is five statements and four of them are AWT:

    ImageJ ij = IJ.getInstance();
    ij.setDropTarget(null);                       // drop whatever AWT installed
    new DropTarget(ij, this);                     // the main window
    new DropTarget(Toolbar.getInstance(), this);  // the toolbar
    new DropTarget(ij.getStatusBar(), this);      // the status bar

So there is no `run(arg)` here. Registering a Qt drop target is `ui/`'s to do and
`ij1/` may not import Qt, and a `run` that did nothing but name the three would be a
method that reads as a transcription while transcribing nothing. `DROP_SURFACES` names
them in ij1's registration order and `ui/main_window` installs them; the omission is
the honest shape, and it is the same call `ij1/pgm_reader.py` made about
`IJ.runPlugIn`.

**One instance serves all three**, because `run` passes `this` three times — measured,
identity hash equal on all three (`dragdrop-install.tsv`). `openAsVirtualStack` is a
plain instance field (`:26`), so it is **shared state across the surfaces**: a drag
that crosses the toolbar's right edge and then drops on the status bar drops with the
toolbar's answer. Reproduced by there being one `DragAndDrop` per application.

THE RIGHT-EDGE RULE, AND THE TWO COORDINATE SPACES
==================================================
`dragOver` (`:129-139`) decides how the drop will open:

    Point loc = e.getLocation();
    int buttonSize = Toolbar.getButtonSize();
    int width = IJ.getInstance().getSize().width;
    openAsVirtualStack = width-loc.x<=(buttonSize+buttonSize/3);

Read from the source that looks like a 40 px band at the right edge — `buttonSize` is
30 at `guiScale` 1.0, and `30 + 30/3` truncates to 40. **It is 40 on the frame and 24
on the other two**, and no amount of source reading gets there:

  * `e.getLocation()` is documented as the **drop target component's** coordinates;
  * `width` is `getSize().width` on the **frame**, borders included.

The frame measures 625 wide with 8 px side insets, and the toolbar and status bar are
both 609 wide at x=8 inside it. So a child's `loc.x` is compared against a width 16 px
larger than the child, and the band it can reach is `609-585 = 24` px.

That is measured rather than argued. A real OS drag cannot be synthesised in-process,
but the rule can be **driven**: `tools/dragdrop_rule.js` builds a
`DropTargetDragEvent` on each surface's own `DropTargetContext`, hands ij1's listener a
`Point`, and reads back both `openAsVirtualStack` and the status string. Fiji's answer,
in `dragdrop-rule.tsv`:

    frame.first_true_x      585        frame.width      625
    toolbar.first_true_x    585        toolbar.width    609   toolbar.x  8
    statusbar.first_true_x  585        statusbar.width  609

**All three flip at the same `loc.x`.** Had the width term been the component's own,
the two children would have flipped at 569. That is the control, and it is why
`open_as_virtual_stack` takes the frame's width as a separate argument instead of
reaching for a widget: the mix has to be explicit, or it is a bug nobody sees until
they drop on the toolbar.

Two smaller things the driven probe caught. `dragEnter` sets the flag false (`:126`)
and `dragExit` **does not** (`:141-143`) — measured as still true after a sweep that
ended over the right edge. And the status string and the flag always agreed, which is
what makes the string usable as a second readout of one decision.

WHAT `dragExit` LEAVES ON SCREEN IS NOT WHAT IT WRITES
======================================================
`dragExit` is `IJ.showStatus("")`, and in **stock ij1** that blanks the label —
measured, `[]`. In **Fiji** it shows the version line instead: `version()`'s exact
string, immediately, and a non-empty message sampled at 0, 1.5 s and 4 s never moved,
so it is an empty-string substitution and not a timer (`dragdrop-status.tsv`, both
engines). ADR 0005 makes Fiji the target, so PyFiji must do the same — and the
substitution belongs in `ui/status_bar`, not here, because it applies to every empty
status in the application and because a module named after an ij1 file must not carry
a rule ij1 does not have.

THREADING — AND THE TICKET'S PREMISE WAS WRONG ABOUT THIS
=========================================================
[#62](https://github.com/aseeber/PyFiji/issues/62) predicted a *declared divergence*
here: that a drop "should almost certainly go through `executer.do_command`-shaped
machinery instead of a bare thread". Reading ADR 0009 against the source says
otherwise, and going through `Executer` would be the invention rather than the
fidelity.

`drop` starts a plain `Thread` (`:80-82`). ADR 0009's decision 2 is *"the worker is a
`threading.Thread`, made inside `ij1/`"* — `Executer.start` is merely **where** that
happens for a *command*. A drop is not a command: it has no menu label, no
`COMMANDS` entry, and `Executer.run`'s entire body is a label lookup. Forcing one
through `do_command` would mean inventing a label for something ij1 never gave one,
which is exactly the kind of invention this repo refuses elsewhere (see
`executer.NotBuilt`'s docstring on why a class name comes from the props row rather
than from a hand-written list).

So the thread is here, at `:80-82`, and the recovery is here too — `openFile` has its
own `catch (Throwable)` (`:203-206`) one level *below* where `Executer`'s lives. Two
divergences remain and both are ADR 0009's already: **no thread priority** (`:81`
lowers it and Python exposes none portably) and **daemon**, where ij1's is not.

WHAT IS WIRED
=============
`openFile` (`:172-207`) forks **six** ways and all six are built:

    a plain file, normal drop      Opener.openAndAddToRecent      BUILT (:194)
    a directory, normal drop       openDirectory -> FolderOpener  BUILT (:182, :209-219)
    a directory, right-edge drop   IJ.run("Image Sequence...")    BUILT (:180)
    .tif/.TIF/.tiff, right edge    FileInfoVirtualStack           BUILT (:184-185)
    .avi/.AVI, right edge          IJ.run("AVI...")               BUILT (:186-187)
    .txt, right edge               TextReader                     BUILT (:188-191)

The extension tests are ij1's own and they are **not** uniformly case-insensitive:
`.tif`, `.TIF` and `.tiff` are tested but **`.TIFF` is not**, and `.txt` has no
upper-case twin. Transcribed with the gaps, because a `.TIFF` dropped at the right edge
falls through to the plain open in Fiji and has to here too.

**THE `.avi` ARM'S REASON CHANGED TWICE BEFORE ITS VERDICT DID.** That arm said *"PyFiji
has no AVI reader"* from `6656739` (2026-07-29) until
[#637](https://github.com/aseeber/PyFiji/issues/637) built one, which made the sentence
false and left the refusal standing; #637 re-filed it as *"a missing specimen, not a
missing transcription"*, which was true and was a claim about **evidence** rather than
about code. [#643](https://github.com/aseeber/PyFiji/issues/643) supplied the evidence and
the arm is built. It is `executer.run_with_options("AVI...", "open=[...] use")`, one
statement, exactly as both earlier sentences said it would be.

**What the evidence had to be, and why it was not `command-effects.tsv`.** The gesture
`:186-187` needs is a drop on the toolbar's right edge, which no row in this tree drives
and no cell in that table records — so the blocker looked like one only a `desktop` lock
could clear. It was not. `IJ.run("AVI...", ...)` sets the macro options and enters
`avi_reader.run` with `arg == ""`, so what the drop actually reaches is `show_dialog`'s
macro arm and then `run:315`'s `makeStack` with `use` ticked. That is an `AVI_Reader`
question, and `docs/wayfinder/avi-reader-run.tsv`'s 60 `virtual=true` rows answer it with
no desktop at all. **The gesture and the arm it reaches are two different things to have a
specimen for**, and conflating them is what kept this one statement unbuilt for six
tickets: `tests/test_drag_and_drop.py` drives the arm from `open_file` directly, which is
where ij1 puts the branch, and the mouse never enters it.

The two doors do **not** agree on everything and the differences are ij1's, listed at the
call below: this one sets `file_dir`, shows the image itself, and leaves
`AVI_Reader`'s three statics alone.

Two named absences rather than refusals, because refusing either would stop the one arm
this ticket builds. `Recorder.recordOpen(path)` (`:193`) — PyFiji has no macro recorder,
and `executer.py` already lists the `Recorder` bracket among its own gaps, so this is
the second site of one absence. And `Menus.addOpenRecentItem` inside
`openAndAddToRecent` (`Opener.java:310-315`) — `File ▸ Open Recent` is not built, so the
drop opens the file and adds nothing to a menu that does not exist.

Also not transcribed, and each unreachable rather than merely unbuilt: `fixLinuxString`
(`:98-103`), guarded by `IJ.isLinux()` where ADR 0001 pins Windows; the macOS half of
`drop`'s failure message (`:90-92`); and `IJ.debugMode` logging, which appears eight
times in this class and nowhere in PyFiji.
"""
from __future__ import annotations

import os
import pathlib
import threading
import traceback
import urllib.parse

from pyfiji.ij1 import executer
from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1 import open_dialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: The two status strings, verbatim from `:123`, `:136` and `:138` — angle brackets
#: included. Round-tripped through Fiji's own status bar to confirm nothing in the
#: chain interprets them; the `!` prefix that *is* special (`IJ.java:452-462`) appears
#: in neither.
DRAG_AND_DROP = "<<Drag and Drop>>"
OPEN_AS_VIRTUAL_STACK = "<<Open as virtual stack or text image>>"

#: The three components `run` registers, in its own order (`:31-33`). Names rather
#: than widgets: `ij1/` cannot import Qt, and `ui/main_window` maps each to the
#: widget it owns.
DROP_SURFACES = ("window", "toolbar", "statusbar")

#: `:184` and `:186`'s suffix lists, exactly as ij1 spells them — see the module
#: docstring on why `.TIFF` is absent and `.txt` has no upper-case twin.
VIRTUAL_STACK_TIFF_SUFFIXES = (".tif", ".TIF", ".tiff")
VIRTUAL_STACK_AVI_SUFFIXES = (".avi", ".AVI")
VIRTUAL_STACK_TEXT_SUFFIXES = (".txt",)


def band_width(button_size: int) -> int:
    """`buttonSize+buttonSize/3` (`:134`) — **integer** division, truncating.

    Java's `/` on `int` truncates toward zero, so at the measured `buttonSize` of 30
    the term is 40 and not 40.0. The distinction is invisible at `guiScale` 1.0
    because 30 divides by 3 exactly; it is visible at any button size that does not,
    which is why this is `//` and carries its own test.
    """
    return button_size + button_size // 3


def open_as_virtual_stack(loc_x: int, frame_width: int,
                          button_size: int) -> bool:
    """`width-loc.x<=(buttonSize+buttonSize/3)` (`:134`) — the measured boundary.

    **The two arguments are in different coordinate spaces and that is deliberate.**
    `loc_x` is in the *drop target widget's* coordinates, as AWT's
    `DropTargetDragEvent.getLocation()` hands it over; `frame_width` is the **main
    window's outer** width. Fiji flips at `loc_x == 585` on all three surfaces even
    though two of them are 609 wide inside a 625 wide frame — measured in
    `docs/wayfinder/dragdrop-rule.tsv`, and the equality across surfaces is what
    proves the width cannot be the widget's own.

    So the caller must supply the frame's width. A signature that took one widget and
    read its width would be wrong by 16 px on two of the three surfaces, and wrong in
    the direction that opens a virtual stack for a drop Fiji opens normally.

    The comparison is `<=`, so a location exactly one band from the edge is already
    the virtual-stack arm — which is what puts Fiji's first true at `625-40` rather
    than at `625-39`.
    """
    return frame_width - loc_x <= band_width(button_size)


class DragAndDrop:
    """DragAndDrop, DragAndDrop.java:22-221.

    One instance per application (`ui/main_window` holds it), because ij1 registers
    one on all three `DropTarget`s and `openAsVirtualStack` is therefore shared.

    `convertToRGB` and `virtualStack` (`:24-25`) are **dead**: two `private static
    boolean`s that nothing in the class reads or writes. Confirmed by reflection over
    the live instance's declared fields — `iterator,convertToRGB,virtualStack,
    openAsVirtualStack` — and not reproduced, because a field with no reader is not
    behaviour.
    """

    def __init__(self):
        #: `:23`, the transfer's items, set by `drop` and consumed by `run`. ij1's is
        #: an `Iterator` and it is read twice: `run` copies it to a local first
        #: (`:148`), which is what makes a second drop landing mid-run read its own
        #: list rather than the previous one's remainder.
        self.iterator: list | None = None
        #: `:26`. Not static, unlike the two dead fields above — but effectively
        #: global anyway, since one instance serves all three surfaces.
        self.open_as_virtual_stack = False

    # -- the drag, :122-145 ------------------------------------------------
    def drag_enter(self) -> None:
        """dragEnter, DragAndDrop.java:122-127.

        Sets the status **before** clearing the flag, and clears the flag last
        (`:126`). Order is only observable if something throws between them, and it
        is kept because `dragExit` proves the pairing is not symmetric: this is the
        one place the flag is reset.
        """
        IJ.show_status(DRAG_AND_DROP)                            # :123
        self.open_as_virtual_stack = False                       # :126

    def drag_over(self, loc_x: int, frame_width: int,
                  button_size: int | None = None) -> None:
        """dragOver, DragAndDrop.java:129-139 — the rule, and the string that says so.

        `button_size` defaults to `Toolbar.getButtonSize()`'s transcription rather
        than being passed in, because `:132` reads the static and every measurement
        of it — Fiji and stock ij1 — returned 30.

        The status write is not decoration: it is the only feedback before the drop,
        and it is the second readout the driven probe used to check the flag. A flag
        that said one thing while the line said another is the failure this pairing
        rules out.
        """
        from pyfiji.ij1 import toolbar

        if button_size is None:
            button_size = toolbar.BUTTON_WIDTH                   # :132
        self.open_as_virtual_stack = open_as_virtual_stack(
            loc_x, frame_width, button_size)                     # :134
        if self.open_as_virtual_stack:
            IJ.show_status(OPEN_AS_VIRTUAL_STACK)                # :136
        else:
            IJ.show_status(DRAG_AND_DROP)                        # :138

    def drag_exit(self) -> None:
        """dragExit, DragAndDrop.java:141-143 — one line, and it does **not** reset the flag.

        Measured: after a sweep that ended over the right edge, `openAsVirtualStack`
        was still true here. Harmless in ij1 because `dragEnter` runs before any drop,
        and reproduced rather than tidied — the alternative is a helpful reset that
        would make a drop after a re-entry behave differently from Fiji's.

        What the *label* then shows is not `""` in Fiji; see the module docstring and
        `ui/status_bar`.
        """
        IJ.show_status("")                                       # :142

    def drop_action_changed(self) -> None:
        """dropActionChanged, DragAndDrop.java:145 — empty in ij1, empty here."""

    # -- the transfer, :36-120 ---------------------------------------------
    def transfer_items(self, file_list=None, text=None) -> list:
        """drop's flavour walk, DragAndDrop.java:38-78, minus the AWT event.

        ij1 iterates the transfer's `DataFlavor`s and **breaks on the first one it can
        use** (`:44-78`), so order decides everything: a desktop drag offers several
        flavours at once and taking the text one would hand `openFile` a display name
        rather than a path. The two arms, in ij1's order:

          * **`:46-49`** — `isFlavorJavaFileListType()`, whose transfer data is a
            `List` of `File`. Qt's equivalent is `QMimeData.urls()` with local files.
          * **`:50-77`** — `isFlavorTextType()`, which is where a browser drag and a
            file manager that only offers text both land.

        The text arm's three rules, all of them load-bearing:

          * **HTML first** (`:57-63`). If the string contains `href="` or `src="` the
            whole transfer becomes **one** item, `parseHTML`'s answer, and the line
            splitting never happens.
          * **`+` is escaped before decoding** (`:67`). `replaceAll("\\\\+","%2b")`
            runs *ahead* of `URLDecoder.decode`, so a literal plus in a filename
            survives what would otherwise become a space.

            **And the Python counterpart is `unquote_plus`, not `unquote` — a mutation
            survivor found that.** `java.net.URLDecoder` is the
            `application/x-www-form-urlencoded` decoder, so it turns `+` into a space;
            `urllib.parse.unquote` does not, and `urllib.parse.unquote_plus` does.
            Written with `unquote` first, the guard at `:67` became a **no-op** — the
            transcription still carried ij1's line, the behaviour no longer needed it,
            and deleting it changed nothing. Which is the worst kind of
            faithful-looking code: right by accident, and a transcription whose
            citation has stopped meaning anything.

            **The decoder swap on its own is undistinguishable, and that is the exact
            statement.** The guard replaces *every* `+` with `%2b` before the decode,
            so on guarded input there is no `+` left for the two decoders to disagree
            about — `unquote` and `unquote_plus` are provably identical there. What is
            observable is the **pair**: `unquote_plus` without the guard turns
            `a+b.tif` into `a b.tif` and fails, `unquote` without it passes. So
            choosing the form decoder is what makes ij1's line load-bearing rather
            than decorative, and reverting the decoder alone survives every test —
            recorded here rather than covered by an assertion that would pass either
            way. (`getSpatialScale`'s `i > 0` in `ij1/dicom.py` is the same shape.)
          * **`file://` is stripped by seven characters** (`:68`), which leaves the
            leading slash of a POSIX path — `file:///C:/x` becomes `/C:/x`, not
            `C:/x`. Transcribed as ij1 does it.

        And one line that is almost certainly an ij1 bug, kept because the alternative
        is deciding on ij1's behalf which line was meant: an `http://` line adds
        **`s`**, the whole transfer, not `tmp`, the line (`:70-71`). A two-line drop
        containing two URLs therefore yields the same blob twice.

        Returns `[]` where ij1 leaves `iterator` null (`:79`), which is the state that
        makes `drop` report *"Drag and drop failed"* (`:89-95`) rather than start a
        thread. `fixLinuxString` (`:54-55`, `:98-103`) is not reproduced: it is guarded
        by `IJ.isLinux()` and ADR 0001 pins Windows.
        """
        if file_list:                                            # :46-49
            return list(file_list)
        if text is None:
            return []                                            # :79 — null iterator
        s = text.strip()                                         # :53
        if 'href="' in s or 'src="' in s:                        # :57
            return [parse_html(s)]                               # :58-62
        items: list = []
        for line in s.splitlines():                              # :64-74
            # :67 — the escape runs BEFORE the decode, not after, and the decoder is
            # `unquote_plus` because Java's `URLDecoder` is the form decoder: it turns
            # `+` into a space, which is the whole reason ij1 escapes it first.
            tmp = urllib.parse.unquote_plus(line.replace("+", "%2b"))
            if tmp.startswith("file://"):                        # :68
                tmp = tmp[7:]
            if tmp.startswith("http://"):                        # :70-71
                items.append(s)                                  # `s`, not `tmp` — ij1's
            else:
                # **A `File`, not the string** — `:73` is `list.add(new File(tmp))`,
                # and the type is what `run` dispatches on (`:157-160`, `obj instanceof
                # String`). Appending the `str` here sent every text-flavour *file*
                # path to `openURL`, which refuses; a review caught it. The two arms
                # of this `if` differ in type as well as in value, which is the whole
                # reason ij1 can test the type one method later.
                items.append(pathlib.Path(tmp))                  # :73
        return items

    def repair_https(self, item: str) -> str:
        """run's prefix repair, DragAndDrop.java:152-156.

        Something upstream collapses `https://` to `https:/`, so the worker tests for
        the single-slash form and puts the slash back. **`http:` is not covered** —
        only `https:` — and the asymmetry is ij1's, not a transcription slip.

        In `run` rather than in `drop`, which is where ij1 has it: an item is repaired
        on its way to being opened, not on its way into the list.
        """
        if item.startswith("https:/") and not item.startswith("https://"):
            return item.replace("https:/", "https://")           # :154
        return item

    # -- the worker, :80-82 and :147-162 -----------------------------------
    def start(self, items) -> threading.Thread:
        """drop's thread, DragAndDrop.java:80-82.

        `openFile` can read a 63 MB archive, so the drop must not run on the event
        thread — which is the whole reason ij1 starts one here. ADR 0009's decision 2
        puts a worker's `threading.Thread` inside `ij1/`, and this is the site ij1
        gives it; see the module docstring on why it does **not** go through
        `executer.do_command`.

        Two divergences, both ADR 0009's already. `:81` lowers the priority by one,
        floored at `MIN_PRIORITY`, and Python exposes no portable thread priority.
        And this one is a **daemon** where ij1's is not: a Java non-daemon thread keeps
        the JVM alive, which ij1 relies on; a Qt loop exiting should not wait on a read
        it can no longer show anyone.
        """
        self.iterator = list(items)
        t = threading.Thread(target=self.open_dropped, args=(self.iterator,),
                             name="DrawAndDrop", daemon=True)    # :80 — ij1's typo
        t.start()                                                # :82
        return t

    def open_dropped(self, items) -> None:
        """run, DragAndDrop.java:147-162 — the Runnable's body.

        Named for what it does rather than `run`, because ij1 distinguishes this from
        `run(String arg)` by overload and Python cannot. `run(String)` is not here at
        all — see the module docstring — so nothing is shadowed by the rename.

        `:148` copies the field to a local **before** iterating, which is why a second
        drop landing mid-run reads its own list rather than the first's remainder.
        Reproduced by taking the list as an argument — **required**, not defaulting to
        the field: a default would be a second way in that nothing uses, and it would
        quietly restore the aliasing `:148` exists to prevent.

        A `str` item goes to `openURL` and everything else to `openFile` (`:157-160`),
        and the test is on the *type*: a text-flavour transfer yields `Path`s for file
        paths and a `str` for a URL, so one loop serves both. That typing is
        `transfer_items`' job and it is load-bearing — see its docstring on `:73`.

        `NotTranscribed` is caught **here** rather than left to escape. On a thread
        there is no caller to catch it and Python's default hook prints to stderr,
        where a teammate will never look — the same argument `Executer._run_reporting`
        makes for commands, applied at ij1's own catch site (`:203-206`) because a drop
        has no `Executer` above it. It is deliberately not filed through
        `IJ.handleException`: PyFiji not having built something is not an ij1 exception
        report.
        """
        for item in items:                                         # :149
            try:
                if isinstance(item, str):
                    self.open_url(self.repair_https(item))        # :152-156, :158
                else:
                    self.open_file(item)                          # :160
            except NotTranscribed as e:
                IJ.show_status(f"Not built yet: {_name_of(item)}")
                IJ.log(f"<<PyFiji: {_name_of(item)} is not transcribed — {e}>>")

    def open_url(self, url: str | None) -> None:
        """openURL, DragAndDrop.java:165-169 — `IJ.open(url)` behind a null test."""
        if url is None:                                           # :167
            return
        IJ.open(url)                                              # :168

    def open_directory(self, path_obj: pathlib.Path, path: str | None):
        """`DragAndDrop.openDirectory(File, String)`, `DragAndDrop.java:209-219`."""
        from pyfiji.ij1 import folder_opener

        if path is None:                                          # :210
            return None
        dir_path = ij_module.add_separator(path)                  # :211
        try:
            raw_names = os.listdir(str(path_obj))                 # :212
        except OSError:
            return None
        names = folder_opener.trim_file_list(raw_names)           # :213
        if names is None:                                         # :214
            return None                                           # :215
        fo = folder_opener.FolderOpener()                         # :216
        fo.directory = dir_path                                   # :217
        fo.directory_set = True
        fo.run("")                                                # :218
        return WindowManager.current_image

    # -- openFile's five arms, :172-207 -----------------------------------
    def open_file(self, f):
        """openFile, DragAndDrop.java:172-207.

        The order of the tests is the method, and the outer one is **existence**
        (`:177`): a path that is not there is *logged and nothing else* (`:200-201`)
        — no dialog, no status message, and the loop moves on. That is a silent-ish
        outcome PyFiji would normally refuse to build, and here it is faithfully ij1's.

        Then a directory (`:178-182`), which forks on the flag; then three
        right-edge-only special cases keyed on the file's suffix (`:184-191`); then the
        plain open (`:193-194`). Everything but the last is refused by name, with
        `Recorder.recordOpen` (`:193`) a named absence rather than a refusal so the
        plain arm still works.

        `:196-198`'s three `OpenDialog` writes happen **after** the open and only for
        a file, not a directory — so a dropped folder does not move where
        `File ▸ Open...` points. See `ij1/open_dialog.py` on why the three are not one.

        Returns the `ImagePlus` where ij1 returns void, so a test can assert on what
        was opened without going through a window.
        """
        try:
            return self._open_file(f)
        except NotTranscribed:
            # **Re-raised by identity, as `Executer.run` re-raises it** (`executer.py`):
            # PyFiji not having built something is not an ij1 exception report, and the
            # worker above says so in words instead.
            raise
        except ImportError as exc:
            IJ.show_status(f"Optional reader missing: {_name_of(f)}")
            IJ.error("Drag and Drop", str(exc))
            return None
        except Exception as exc:                                  # :203 — catch(Throwable)
            # ij1 calls `IJ.handleException(e)` (`:205`), which builds a stack trace and
            # opens an "Exception" TextWindow. PyFiji has no text window, so the trace
            # goes to `IJ.log`, which is where `Executer.run` sends its own.
            #
            # **Broad on purpose, and a review found why it had to be.** This caught only
            # `NotTranscribed` at first, so a drop whose *reader* worked and whose
            # *window* could not be built — a colour image, since `ui/canvas.py` draws
            # only GRAY8, COLOR_256 and GRAY16 — died on the worker thread with a
            # traceback Python printed to stderr and nobody reads. Silent, and exactly
            # what [#15](https://github.com/aseeber/PyFiji/issues/15) refuses. ij1's own
            # catch is `Throwable`; this is it.
            #
            # `Macro.MACRO_CANCELED` (`:204`) has no counterpart: PyFiji has no macro
            # interpreter, so no exception here can carry that message.
            IJ.show_status(f"Cannot open {_name_of(f)}")
            IJ.error("Drag and Drop", f"Failed to open {_name_of(f)}: {exc}")
            IJ.log("Exception\n \n" + traceback.format_exc())
            return None

    def _open_file(self, f):
        """`openFile`'s body — everything inside ij1's `try` (`:174-202`).

        Split from the `catch` above only because Python has no statement form for
        "method body in a try"; the two together are one ij1 method.
        """
        if f is None:                                             # :175
            return None
        path = pathlib.Path(f)
        try:
            resolved = str(path.resolve())                        # :176 — getCanonicalPath
        except OSError:
            resolved = str(path)
        if not path.exists():                                     # :177
            IJ.show_status(f"File not found: {path.name}")
            IJ.log(f"File not found: {resolved}")                 # :201
            return None
        name = path.name
        is_zarr_store = name.lower().endswith((".ome.zarr", ".zarr"))
        if path.is_dir() and not is_zarr_store:                  # :178
            if self.open_as_virtual_stack:
                executer.run_with_options(                        # :180
                    "Image Sequence...", f"open=[{resolved}] sort use"
                )
                return WindowManager.current_image
            return self.open_directory(path, resolved)            # :182
        # :184-194 is one `if/else if/else if/else` chain and it is transcribed as one:
        # the final `else` catches both *not a right-edge drop* and *a right-edge drop whose
        # suffix matched none of the three*, which is why the flag is re-tested on each arm
        # rather than nested once. The suffix tests are ij1's own and the case coverage is
        # uneven on purpose — see VIRTUAL_STACK_TIFF_SUFFIXES.
        imp = None
        if self.open_as_virtual_stack and name.endswith(VIRTUAL_STACK_TIFF_SUFFIXES):  # :184
            from pyfiji.ij1.file_info_virtual_stack import FileInfoVirtualStack

            FileInfoVirtualStack().run(resolved)                  # :185
            imp = WindowManager.current_image
        elif self.open_as_virtual_stack and name.endswith(VIRTUAL_STACK_AVI_SUFFIXES):  # :186
            # **One statement, and what it reaches is a different arm of `AVI_Reader` from
            # the one `File ▸ Open...` reaches.** `IJ.run(String,String)` sets the macro
            # options and `avi_reader.run` is then entered with `arg == ""` — the plugin's
            # `IJ_Props.txt` row carries none — so `:304`'s `displayDialog` is still `true`
            # and `show_dialog` runs on its macro arm, reading `avi=` (from `open=`, rewritten
            # at `:509-510`) and `use` off the option string. Three consequences, none of
            # them shared with the `Opener` door: `file_dir` is set, so this image's
            # `FileInfo.directory` is not null where that door's is; `:343`'s `arg.equals("")`
            # is **true**, so `run` shows the image itself and this method has none to return;
            # and the three statics at `:548-551` are not written, because `IJ.isMacro()` is
            # true here.
            #
            # `use` is the `Use Virtual Stack` checkbox, so the stack is the one
            # `docs/wayfinder/avi-reader-run.tsv`'s `virtual=true` rows measure.
            executer.run_with_options(                            # :187
                "AVI...", "open=[" + resolved + "] use")
        elif self.open_as_virtual_stack and name.endswith(VIRTUAL_STACK_TEXT_SUFFIXES):  # :188
            from pyfiji.ij1.image_plus import GRAY32, ImagePlus
            from pyfiji.ij1.text_reader import TextReader

            ip = TextReader().open_path(resolved)                 # :189
            if ip is not None:                                    # :190
                imp = ImagePlus(name, ip, GRAY32)                 # :191
                imp.show()                                        # :191
        else:                                                     # :192
            imp = self._open_and_add_to_recent(resolved)          # :193-194
        # :196-198 — three setters, after the open and only for a file.
        set_last = str(path.parent) + ij_module.FILE_SEPARATOR    # :196
        open_dialog.set_last_directory(set_last)
        open_dialog.set_last_name(name)                           # :197
        open_dialog.set_default_directory(str(path.parent))       # :198
        return imp

    def _open_and_add_to_recent(self, path: str):
        """Opener.openAndAddToRecent, Opener.java:310-315 — the open, and half of it.

            open(path);
            if (!error)
                Menus.addOpenRecentItem(path);

        The first line is `opener.open_image`, already built and reading TIFF, PGM,
        zipped TIFF and zipped DICOM by byte sniff (ADR 0012) — which is the whole
        reason this ticket is small. The second is a **named absence**:
        `File ▸ Open Recent` is not built, so there is no menu to add a row to.

        `Opener.open` shows the image (`Opener.java:114`, `imp.show(...)`);
        `openImage(String)` does not, and its javadoc says so — *"Opens, but does not
        display, the specified image file"* (`:225-234`). The show is
        `ImagePlus.show()`'s job here, which `ui/` listens for, so this returns the
        image and lets `image_plus.show` put it on screen through the seam ADR 0009
        built for it.
        """
        from pyfiji.ij1 import opener, roi_decoder, roi_manager
        from pyfiji.ij1.window_manager import WindowManager

        p = pathlib.Path(path)
        if not p.is_dir() and (
            p.suffix.lower() == ".roi" or opener.get_file_type(p) == opener.ROI
        ):
            roi = roi_decoder.decode(p.read_bytes(), p.name)
            imp = WindowManager.current_image
            if imp is not None:
                imp.set_roi(roi)
                return imp
            rm = roi_manager.get_roi_manager()
            rm.open(str(p))
            return None

        return opener.open(path)


def parse_html(s: str) -> str:
    """parseHTML, DragAndDrop.java:105-120 — `src="` first, then `href="`.

    A browser drag offers HTML, and an `<img>` inside an `<a>` carries both. ij1 tries
    the image and falls back to the link; with neither, the whole string comes back
    unchanged (`:119`), which is what makes the guard in `transfer_items` and this
    function agree about what "is HTML" means.

    The offsets are ij1's own — 5 past `src="` and 6 past `href="`, each being the
    attribute's length — and the closing quote is searched for from there (`:109`,
    `:115`). An unterminated attribute falls through to the next arm.
    """
    index1 = s.find('src="')                                      # :107
    if index1 >= 0:
        index2 = s.find('"', index1 + 5)                          # :109
        if index2 > 0:
            return s[index1 + 5:index2]                           # :111
    index1 = s.find('href="')                                     # :113
    if index1 >= 0:
        index2 = s.find('"', index1 + 6)                          # :115
        if index2 > 0:
            return s[index1 + 6:index2]                           # :117
    return s                                                      # :119


def _name_of(item) -> str:
    """The label a refusal reports — the file's name, or the URL itself.

    Not ij1's: ij1 reports through `IJ.handleException` and never names the item.
    `Executer._run_reporting` uses the command's label for the same slot, and a drop
    has no label, so the nearest true thing is what was dropped.
    """
    if isinstance(item, str):
        return item
    return pathlib.Path(item).name
