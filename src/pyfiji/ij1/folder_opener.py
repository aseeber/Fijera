"""TRANSCRIPTION — ij/plugin/FolderOpener.java, `File ▸ Import ▸ Image Sequence…`.

**The dialog, and not the import.** This module transcribes `showDialog` and everything
that feeds it, and then refuses the opening by name. That split is deliberate and it is
the one [#40](https://github.com/aseeber/PyFiji/issues/40) owns: the dialog is 27
components across seven classes and needs six `GenericDialog` widget kinds that did not
exist, which is a ticket's worth on its own, and
[#41](https://github.com/aseeber/PyFiji/issues/41) replaces the refusal with the stack.

The eleven `add*` calls live **here** rather than in a test, for the reason
`CONTEXT.md`'s twenty-second caution records: every live bug #39 found was in a path
only tests had ever driven. A dialog whose only caller is its own assertion has never
been built by a command.


WHAT THE DIALOG IS FOR, AND WHY THE COUNT SAYS `---`
====================================================

`showDialog` reads `.import.sequence.dir` and then **lists that directory to count what
is in it** (`:570-575`). The team's remembered directory no longer exists, so
`File.list()` returns null, `countStr` stays the literal `"---"`, and that is what
[`import-sequence-dialog-fiji-586x435.png`](../../../docs/wayfinder/import-sequence-dialog-fiji-586x435.png)
shows. The consequence is three lines further on and easy to miss:
`Tools.parseDouble("---")` is NaN, `nFiles` is therefore left at the whole list's
length, and the field that looks like a broken readout is in fact the *default*
behaviour — open everything. Reproduced rather than smoothed over, because a `0` there
would import nothing and look tidier.


WHAT IS NOT HERE, each named at its site
========================================

  * **The whole of the opening** — `run`'s directory walk, `openAsVirtualStack`, the
    `FileInfo` stack assembly, `openAsSeparateImages` and the scale pass. `run` raises
    with the list of what a #41 would need.
  * **`sortFileNames`'s comparator** (`StringSorter.sortNumerically`) and
    `sortByMetaData`, which reads each file's TIFF description. Both feed the import
    rather than the dialog.
  * **The macro key rewrites** at `:552-561` — `open=` to `dir=`, `file=` to `filter=`,
    and four more — which exist so a macro recorded by an older ImageJ still runs.
    Transcribed, because they run *before* the dialog reads anything and so are part of
    what the dialog sees.
  * `IJ.getDir("downloads")`, the preference's default. See `prefs.IMPORT_SEQUENCE_DIR`.
  * `directorySet` and the two `static` fields are here because `run` reads them and
    their values are observable in the dialog; nothing in PyFiji sets them yet.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import macro, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FONT10, IJ
from pyfiji.ij1.image_converter import NotTranscribed

#: `types`, FolderOpener.java:20 — the `Type:` choice, in order.
TYPES = ("default", "16-bit", "32-bit", "RGB")

#: `IJ.URL2+"/docs/menus/file.html#seq1"`, FolderOpener.java:606. `IJ.URL2` is
#: `"http://imagej.net/ij"` (`IJ.java:48`), and it is the same string as `IJ.URL` —
#: two constants with one value, which is ij1's and not a transcription slip.
HELP_URL = "http://imagej.net/ij/docs/menus/file.html#seq1"

#: `excludedTypes`, FolderOpener.java:22. Suffixes, matched with `endsWith` — so
#: `.h5` excludes an HDF5 file and `.doc`/`.xls` exclude the old Office formats but not
#: `.docx`/`.xlsx`, which is ij1's list and not an oversight worth fixing here.
EXCLUDED_TYPES = (".txt", ".lut", ".roi", ".pty", ".hdr", ".java", ".ijm", ".py",
                  ".js", ".bsh", ".xml", ".rar", ".h5", ".doc", ".xls")

#: `Color.darkGray`, which both `addMessage` hints are drawn in. The same (64,64,64)
#: `ij1/image_window.py` uses for the idle play-pause icon.
DARK_GRAY = (64, 64, 64)

#: `MAX_SEPARATE`, FolderOpener.java:18. Read only by the opening, so it is here for
#: the reader rather than for a caller.
MAX_SEPARATE = 100

#: `staticSortFileNames` / `staticOpenAsVirtualStack` (`:23-24`) — class statics that
#: carry the last non-macro run's answers into the next dialog, which is why the
#: measured `Sort names numerically` is **ticked** where the other two are clear:
#: `staticSortFileNames` initialises to `true`. Module-level here for the same reason
#: `ij1/undo.py`'s slot is: ij1's is a static and a per-instance copy would not be one.
_static_sort_file_names = True
_static_open_as_virtual_stack = False


def excluded_file_type(name):
    """excludedFileType, FolderOpener.java:766-773 — a suffix match, `null` excluded."""
    if name is None:
        return True
    return any(name.endswith(suffix) for suffix in EXCLUDED_TYPES)


def trim_file_list(raw_list):
    """trimFileList, FolderOpener.java:742-764.

    Drops dotfiles, `Thumbs.db` and every excluded suffix — and **returns `None`, not
    an empty list, when nothing survives** (`:753`). That `None` is what
    `showDialog` turns into `"---"`, so an existing directory holding only `.txt`
    files produces the same readout as a directory that is not there. Two different
    facts arriving as one string, which is worth knowing before reading `---` as
    "missing".
    """
    if raw_list is None:
        return None
    kept = [n for n in raw_list
            if not (n.startswith(".") or n == "Thumbs.db" or excluded_file_type(n))]
    if not kept:
        return None                                          # :753
    return kept


def bit_depth_to_type(bit_depth):
    """bitDepthToType, FolderOpener.java:730-739 — and `0` is `"default"`, not 8.

    8-bit has no entry: the switch falls through to `types[0]`. So a stack the user
    asked for as 8-bit and a stack they asked for as `default` are the same request,
    which is why the choice has four items where `Image ▸ Type` has nine.
    """
    return {0: TYPES[0], 16: TYPES[1], 32: TYPES[2], 24: TYPES[3]}.get(
        bit_depth, TYPES[0])


def type_to_bit_depth(type_name):
    """typeToBitDepth, FolderOpener.java:722-728 — the inverse, defaulting to 0."""
    return {"16-bit": 16, "32-bit": 32, "RGB": 24}.get(type_name, 0)


class FolderOpener:
    """FolderOpener, FolderOpener.java:17-808 — the dialog half."""

    def __init__(self):
        self.sort_file_names = True                          # :25
        self.sort_by_meta_data = True                        # :26
        self.open_as_virtual_stack = False                   # :27
        self.directory = None                                # :28
        self.directory_set = False                           # :29
        self.filter = None                                   # :30
        self.legacy_regex = None                             # :31
        self.open_as_separate_images = False
        self.bit_depth = 0                                   # :37
        self.n_files = 0                                     # :39
        self.start = 1
        self.step = 1
        self.scale = 100.0

    # -- the dialog ---------------------------------------------------------
    def show_dialog(self):
        """showDialog, FolderOpener.java:551-641. Eleven `add*` calls, in this order.

        **The order is the contract**, not a stylistic choice: `GenericDialog`'s five
        queues are positional, so `getNextString` reads Dir, Filter and Count in the
        order they were added and nothing else. `Type:`'s choice sits between the
        first two string fields and does not disturb them, because each kind has its
        own queue — which is the property that makes this readable at all and the trap
        `ij1/generic_dialog.py`'s docstring opens with.

        Three `setInsets` calls, and they are why three of the twelve measured rows
        carry insets no `add*` would have produced: `(5,0,0,0)` on the Dir row where
        `addStringField` gives `(5,0,5,0)`, and `(2,55,10,0)`/`(0,55,0,0)` on the two
        hints where `addMessage` gives `(10,20,0,0)`.

        **`Count:` is a string field, not a numeric one**, which is the only way `---`
        can be in it. And it is 6 columns to `Start:`'s 6 — 66 px against 52, because
        only `addNumericField` subtracts two on Windows.

        Returns `False` on cancel, as ij1 does.
        """
        options = macro.get_options()
        if options is not None:                              # :552-561
            # The compatibility rewrites, for macros recorded by an older ImageJ.
            # Applied to the *stored* options so every later `getNext*` sees them,
            # which is what `Macro.setOptions` does at `:561`.
            rewritten = options
            for old, new in (("open=", "dir="), ("file=", "filter="),
                             ("starting=", "start="), ("number=", "count="),
                             ("increment=", "step="), ("inc=", "step=")):
                rewritten = rewritten.replace(old, new)
            if rewritten != options:
                macro.set_options(rewritten.strip())
                options = macro.get_options()
            if "convert_to_rgb" in options:                  # :562-563
                self.bit_depth = 24

        count_str = "---"                                    # :565
        if not self.directory_set and options is None:       # :566-567
            self.directory = prefs.get(prefs.IMPORT_SEQUENCE_DIR)
        if self.directory is not None and options is None:   # :568
            # `!IJ.isMacro()`. PyFiji has no `Interpreter`, so "under a macro" is
            # exactly "this thread has options" — the same test the constructor of
            # every `GenericDialog` makes.
            names = trim_file_list(_listing(self.directory))  # :570-572
            count_str = str(len(names)) if names is not None else "---"  # :573

        gd = GenericDialog("Import Image Sequence")           # :576
        gd.set_insets(5, 0, 0)                                # :577
        gd.add_directory_field("Dir:", self.directory)         # :578
        gd.set_insets(2, 55, 10)                              # :579
        gd.add_message("drag and drop target", FONT10, DARK_GRAY)   # :580
        gd.add_choice("Type:", TYPES, bit_depth_to_type(self.bit_depth))  # :581
        gd.add_string_field("Filter:", "", 10)                # :582
        gd.set_insets(0, 55, 0)                               # :583
        gd.add_message("enclose regex in parens", FONT10, DARK_GRAY)  # :584
        gd.add_numeric_field("Start:", self.start, 0, 6, "")   # :585
        gd.add_string_field("Count:", count_str, 6)            # :586
        gd.add_numeric_field("Step:", self.step, 0, 6, "")     # :587
        # `:588-601` wires TextListeners onto five of the fields so the Count field
        # updates live as the directory or filter is typed. NOT TRANSCRIBED: it needs
        # `textValueChanged`, which relists the directory on every keystroke, and the
        # count it maintains is only read by the import. Named rather than absent
        # because a teammate typing a path and seeing `---` stay put is looking for it.
        gd.add_numeric_field("Scale:", self.scale, 0, 6, "%")  # :602
        gd.add_checkbox("Sort names numerically", self.sort_file_names)   # :603
        gd.add_checkbox("Use virtual stack", self.open_as_virtual_stack)  # :604
        gd.add_checkbox("Open as separate images", False)      # :605
        gd.add_help(HELP_URL)                                  # :606
        gd.show_dialog()                                       # :607
        if gd.was_canceled:                                    # :608-609
            return False

        self.directory = gd.get_next_string()                  # :610
        index = gd.get_next_choice_index()                     # :612
        self.bit_depth = type_to_bit_depth(TYPES[index])       # :613
        self.filter = gd.get_next_string()                     # :614
        if self.legacy_regex is not None:                      # :615-616
            self.filter = "(" + self.legacy_regex + ")"
        self.start = int(gd.get_next_number())                 # :618
        count_str = gd.get_next_string()                       # :619
        count = _parse_double(count_str)                       # :620
        if not _is_nan(count):                                 # :621-622
            self.n_files = int(count)
        self.step = int(gd.get_next_number())                  # :623
        if self.step < 1:                                      # :624-625
            self.step = 1
        self.scale = gd.get_next_number()                      # :626
        if self.scale < 5.0:                                   # :627
            self.scale = 5.0
        if self.scale > 100.0:                                 # :628
            self.scale = 100.0
        self.sort_file_names = gd.get_next_boolean()            # :629
        if not self.sort_file_names:                            # :630-631
            self.sort_by_meta_data = False
        self.open_as_virtual_stack = gd.get_next_boolean()      # :632
        if self.open_as_virtual_stack:                          # :633-634
            self.scale = 100.0
        self.open_as_separate_images = gd.get_next_boolean()    # :635
        if self.open_as_separate_images:                        # :636-637
            self.open_as_virtual_stack = True
        if macro.get_options() is None:                         # :638-641
            global _static_sort_file_names, _static_open_as_virtual_stack
            _static_sort_file_names = self.sort_file_names
            if not self.open_as_separate_images:
                _static_open_as_virtual_stack = self.open_as_virtual_stack
        return True

    # -- the entry point ---------------------------------------------------
    def run(self, arg=""):
        """run, FolderOpener.java:118-244 — as far as the dialog, then refuses.

        The prologue is transcribed because it decides *whether there is a dialog*:
        a non-empty `arg` is a directory and skips it entirely (`:121-122`), which is
        how `IJ.run("Image Sequence...", "…")` opens a folder without asking. Only
        after that does ij1 start listing files, and that is where this stops.

        `arg` is reassigned to `None` in the else branch (`:128`) so the later
        `if (arg==null)` tests *which branch was taken* rather than what the caller
        passed. Kept as ij1 wrote it, because the alternative — a second boolean —
        would be a line this repo invented.
        """
        is_macro = macro.get_options() is not None             # :119
        if not self.directory_set:                             # :120-121
            self.directory = None
        if arg is not None and arg != "":                      # :122-123
            self.directory = arg
        else:
            if not is_macro:                                   # :125-128
                self.sort_file_names = _static_sort_file_names
                self.open_as_virtual_stack = _static_open_as_virtual_stack
            arg = None                                         # :129
            options = macro.get_options()
            if options is not None:                            # :131-135
                self.legacy_regex = macro.get_value(options, "or", "") or None
        if arg is None:                                        # :137-138
            if not self.show_dialog():
                return None
        if self.directory is None or len(self.directory) == 0:  # :140-143
            _error("No directory specified.     ")
            return None
        raise NotTranscribed(
            "FolderOpener.run opens the folder from here on (FolderOpener.java:144-244) "
            "and none of it is built: the directory walk and its parent-directory "
            "retry (:145-158), the subdirectory filter (:163-170), trimTitle, "
            "getFilteredList's regex branch, the FileInfo stack assembly (:180-244), "
            "openAsVirtualStack's VirtualStack, openAsSeparateImages and the scale "
            f"pass. The dialog ran and answered: dir={self.directory!r} "
            f"filter={self.filter!r} start={self.start} step={self.step} "
            f"scale={self.scale} bit_depth={self.bit_depth} "
            f"sort={self.sort_file_names} virtual={self.open_as_virtual_stack} "
            f"separate={self.open_as_separate_images}")


def _error(msg):
    """FolderOpener.error, FolderOpener.java:717-719 — note the title.

    `"Import>Image Sequence"` with a bare `>` and no spaces, which is neither the
    menu path as displayed nor the command name. Reproduced verbatim: it is what a
    teammate sees in the dialog's title bar.
    """
    IJ.error("Import>Image Sequence", msg)


def _listing(directory):
    """`new File(directory).list()` — the names, or `None` if it is not a directory.

    ij1's `File.list()` returns null for a path that is missing *or* is a plain file,
    and both land on the same `"---"`. `os.listdir` raises instead, so the null is
    reproduced here rather than left to a caller's `try`.
    """
    try:
        return sorted(os.listdir(directory))
    except OSError:
        return None


def _parse_double(s):
    """Tools.parseDouble(String) — NaN rather than an exception (`Tools.java:78-85`).

    The one line that makes `"---"` benign. `float("---")` raises where
    `Double.parseDouble` inside ij1's try/catch yields NaN, and the caller's
    `!Double.isNaN(count)` then leaves `nFiles` alone.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


def _is_nan(x):
    """`Double.isNaN` — the identity comparison, because `math.isnan` would reject the
    `None` a missing option could still be here."""
    return x != x
