"""TRANSCRIPTION — ij/plugin/Raw.java, `File > Import > Raw...`.

67 lines, one row, and **the row is two of them**: `run` opens an `ij.io.OpenDialog` and
hands the answer to `ij.io.ImportDialog`, which is a different file and where everything
happens. The three statics below it — `open`, `openAll`, `openAllVirtual` (`:24-65`) — are
`ImportDialog`'s and `FolderOpener`'s helpers and no menu row reaches them.

WHAT THE COMMITTED CELL DID, AND IT IS THE ONLY CELL IN THIS SUBMENU THAT MADE PIXELS
====================================================================================
`docs/wayfinder/command-effects.tsv:49`, both specimens identical:

    outcome=OK   nimg=2>3   front=s.tif>o.tif
    img.w=512  img.h=512  img.bd=8  img.n=1  img.dmin=0  img.dmax=255
    img.px=cc6a9b5d   img.fi=<tmp>/o.tif|-

The reference hands this row `path=<tmp>/o.tif` — 224 bytes — and it opens as a **512×512
8-bit single plane**, because `ImportDialog`'s shipped defaults are `raw.width=512`,
`raw.height=512`, `raw.offset=0`, `raw.n=1`, `raw.gap=0` and type `8-bit`
(`ImportDialog.java:31-36`). 262,144 pixels off a 224-byte file: `ImageReader` reads what is
there and the rest of the plane stays zero, which is what `img.px=cc6a9b5d` is a digest of.

So this row's cell is a `FileOpener` read and the digest is the whole of it.

**[#510](https://github.com/aseeber/PyFiji/issues/510) built that class and the row runs.**
`tests/test_import_rows.py` §8 reproduces `cc6a9b5d` from this side, which is the one
assertion that could not be made while the sentence below was a refusal — and the two
numbers the paragraph above states are now derived rather than quoted: 224 is read off a
file `FileSaver` writes and 262,144 is `512*512`.

WHY THE DIALOG WAS NEVER THE GAP, AND WHAT THAT PREDICTION COST TO CASH
======================================================================
`ImportDialog.openImage` (`ImportDialog.java:192-231`) has three arms — a folder, a virtual
stack, and one file — and the reference's own arm is the third, four statements in:

    FileOpener fo = new FileOpener(fi);        ImportDialog.java:214
    ImagePlus imp = fo.openImage();            ImportDialog.java:215

For four tickets this module's docstring argued that the dialog in front of that was not a
second gap, **and the argument was measured rather than assumed**: every widget
`showDialog` builds (`ImportDialog.java:73-113`) exists in `ij1/generic_dialog.py` —
`add_choice`, five `add_numeric_field`s, four `add_checkbox`es and `add_help` — and every
field it fills is a field of `ij1/file_info.FileInfo`, transcribed at both ends
([#89](https://github.com/aseeber/PyFiji/issues/89)). #510 cashed it: `ij1/import_dialog.py`
is 200 lines of form-filling with nothing new underneath, and the whole of what the row
waited on was `ij1/file_opener.py` and `ij1/image_reader.py`.

**One arm of `openImage` is still absent and it is not this class's**: `Use virtual stack`
and `Open all files in folder` together reach `openAllVirtual` below, which ends in
`new FileInfoVirtualStack(info)`. `import_dialog.VIRTUAL_SENTENCE` is that one absence, and
`ij1/list_virtual_stack.py` and `ij1/folder_opener.py` were already waiting on it from two
other rows. No committed cell is on either arm: `GenericDialog.getNextBoolean` answers true
only for a keyword present in the options string, and the reference's options are `path=`
alone. `docs/wayfinder/import-rows.md` §4 is the reading.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1.open_dialog import OpenDialog

#: `ImportDialog`'s shipped defaults, `ImportDialog.java:31-36` — the values the committed
#: cell's 512×512 8-bit plane came out of. Every one is a `Prefs.getInt` with the literal
#: below as its fallback, so a preferences file that has been through the dialog once
#: answers differently: `raw.type`, `raw.width`, `raw.height`, `raw.offset`, `raw.n`,
#: `raw.gap`. Declared for `thread_lister.WINDOW_TITLE`'s reason — a later reader finding
#: them absent could not tell a reading from an oversight.
#:
#: `ij1/prefs.py`'s seven `RAW_*` keys are the same six plus `raw.options`, and they are the
#: live readers: `import_dialog._load_statics` fills the dialog from `prefs.get` and these
#: stay as the literals that argument was made against.
DEFAULT_TYPE_INDEX = 0                                        # "8-bit", :56-58
DEFAULT_WIDTH = 512                                           # :32
DEFAULT_HEIGHT = 512                                          # :33
DEFAULT_OFFSET = 0                                            # :34
DEFAULT_N_IMAGES = 1                                          # :35
DEFAULT_GAP = 0                                               # :36

#: `ImportDialog.types`, `:56-58` — the fourteen `Image type:` choices, in the order the
#: `Choice` shows them, because `choiceSelection` is an *index* into this list and
#: `raw.type` stores that index. `import_dialog.TYPE_CODES` is keyed by these strings.
TYPES = (
    "8-bit", "16-bit Signed", "16-bit Unsigned", "32-bit Signed", "32-bit Unsigned",
    "32-bit Real", "64-bit Real", "24-bit RGB", "24-bit RGB Planar", "24-bit BGR",
    "24-bit Integer", "32-bit ARGB", "32-bit ABGR", "1-bit Bitmap",
)

#: `OpenDialog("Open Raw...", arg)`, `Raw.java:14` — the title, which is also the macro key
#: `OpenDialog` looks for before it falls back to `path=`.
DIALOG_TITLE = "Open Raw..."


class Raw:
    """Raw, Raw.java:9-67. `PlugIn`, one row, and three statics no row reaches.

    `defaultDirectory` (`:11`) is declared, never written and never read — dead on ij1's
    own side, which `CONTEXT.md`'s twelfth caution is about and which is recorded here
    rather than transcribed.
    """

    def run(self, arg):
        """run(String), Raw.java:13-21.

            OpenDialog od = new OpenDialog("Open Raw...", arg);
            String directory = od.getDirectory();
            String fileName = od.getFileName();
            if (fileName==null) return;
            ImportDialog d = new ImportDialog(fileName, directory);
            d.openImage();

        **`arg` is the `OpenDialog`'s path argument and not a mode switch** — the props
        entry is a bare class name, so a click sends `""` and `OpenDialog` falls through to
        the macro's `path=` key. That is the door `docs/wayfinder/command-effects.tsv:49`
        came in by.
        """
        from pyfiji.ij1.import_dialog import ImportDialog

        od = OpenDialog(DIALOG_TITLE, arg)                    # :14
        directory = od.get_directory()                        # :15
        file_name = od.get_file_name()                        # :16
        if file_name is None:                                 # :17
            return                                            # :18
        d = ImportDialog(file_name, directory)                # :19
        d.open_image()                                        # :20


def open(file_path, fi):                                      # noqa: A001 — ij1's own name
    """open(String, FileInfo), Raw.java:24-31 — ij1's *"Opens the image at 'filePath' using
    the format specified by 'fi'."*

        File f = new File(filePath);
        String parent = f.getParent();
        if (parent!=null) fi.directory = parent + "/";
        fi.fileName = f.getName();
        return (new FileOpener(fi)).open(false);

    **It mutates the `FileInfo` it was handed** and it appends a **forward slash** rather
    than `Prefs.separator`, which is the one place in this walk where the separator is not
    the platform's — `FileInfo.getFilePath` goes through `IJ.addSeparator`, which accepts
    either, so nothing downstream can tell.

    `new FileOpener(fi).open(false)` and **not** `openImage()`, so the Recorder is not
    suspended around it where `ImportDialog.openImage:215` suspends it. The two doors are
    kept apart here for that reason even though this port has no Recorder — see
    `file_opener.FileOpener.open_image`.

    `parent` is null for a bare file name with no directory part, which leaves
    `fi.directory` at whatever it held; `pathlib`'s parent is `.` for the same input, so
    the test is written against the string rather than against the object.
    """
    from pyfiji.ij1.file_opener import FileOpener

    f = pathlib.PurePath(file_path)                           # :25
    parent = str(f.parent) if str(f.parent) not in (".", "") else None   # :26
    if parent is not None:                                    # :27
        fi.directory = parent + "/"                           # :28
    fi.file_name = f.name                                     # :29
    return FileOpener(fi).open(False)                         # :30


def open_all(directory, fi):
    """openAll(String, FileInfo), Raw.java:36-42 — ij1's *"Opens all the images in the
    specified directory as a stack, using the format specified by 'fi'."*

        ImagePlus imp = openAllVirtual(directory,fi);
        if (imp!=null) return imp.duplicate(); else return null;

    **A virtual stack materialised by `duplicate()`**, so the non-virtual door is the
    virtual one plus a copy — which is why it waits on exactly the same absence and not on
    a second one. `ImportDialog.openAll` (`:129-188`) is a *different* method of the same
    name that does not go through here at all, and `import_dialog.open_all_files` is that
    one; it is built, because it reads each file through `FileOpener` one at a time.
    """
    imp = open_all_virtual(directory, fi)                     # :37
    return imp.duplicate() if imp is not None else None       # :38-41


def open_all_virtual(directory, fi):
    """openAllVirtual(String, FileInfo), Raw.java:46-65 — ij1's *"Opens all the images in
    the specified directory as a virtual stack."*

    Everything above the last three statements is transcribed and runs: the listing, the
    `FolderOpener` trim and numeric sort, the separator, and one cloned `FileInfo` per file
    carrying the same geometry. What it ends in is

        VirtualStack stack = new FileInfoVirtualStack(info);   :62
        ImagePlus imp = new ImagePlus(directory, stack);       :63

    and that is `import_dialog.VIRTUAL_SENTENCE` — the same stack
    `ij1/list_virtual_stack.py:44-49` and `ij1/folder_opener.py`'s `Use virtual stack` arm
    name. The walk is built to `:61` rather than refused at `:47` because the `FileInfo[]`
    it produces is the thing the absent class takes, and a refusal above it would make the
    list look like part of the gap.

    **The window title is the directory** (`:63`), not a trimmed name —
    `ImportDialog.openAll` uses `FolderOpener.trimTitle` and this one does not, so the two
    folder doors produce differently titled stacks from one folder.

    **`:53`'s null test is dead code, and it is the same ij1 bug `ImportDialog.openAll:133`
    has** — see that method's comment. `trimFileList` answers null for a folder where
    nothing survives, and `sortNumerically`'s first statement dereferences it, so the guard
    written to catch that case is one line below the throw.
    """
    import copy

    from pyfiji.ij1 import folder_opener
    from pyfiji.ij1.ij import add_separator
    from pyfiji.ij1.import_dialog import _refuse_virtual

    path = pathlib.Path(directory)                            # :47
    if not path.is_dir():                                     # :48
        return None                                           # :49
    listing = sorted(p.name for p in path.iterdir())
    listing = folder_opener.trim_file_list(listing)           # :51
    listing = folder_opener.sort_numerically(listing)         # :52, FolderOpener.java:784
    if listing is None:                                       # :53, unreachable
        return None                                           # :54
    directory = add_separator(directory)                      # :55
    info = []                                                 # :56
    for name in listing:                                      # :57
        clone = copy.copy(fi)                                 # :58
        clone.directory = directory                           # :59
        clone.file_name = name                                # :60
        info.append(clone)
    _refuse_virtual()                                         # :62


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import02` has
#: none.
MENU_ROWS = {
    "Raw...": "",                                             # IJ_Props.txt import02
}
MENU_COMMAND = Raw
