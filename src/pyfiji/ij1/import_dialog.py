"""TRANSCRIPTION — ij/io/ImportDialog.java, the form `File > Import > Raw...` fills in.

363 lines, no menu row of its own and **the whole of what the one row does**: `Raw.run`
opens an `OpenDialog` and hands the answer here, and this class builds the dialog, turns
nine answers into a `FileInfo` and calls `ij.io.FileOpener`.

`raw.py`'s docstring argued for four tickets that the dialog was **not** the gap — every
widget `showDialog` builds exists in `ij1/generic_dialog.py` and every field it fills is a
field of `ij1/file_info.FileInfo` — and that argument is what made
[#510](https://github.com/aseeber/PyFiji/issues/510) a `FileOpener` ticket rather than a
dialog one. This module is the argument cashed: it is 200 lines with nothing new under it.

WHAT THE MACRO ARM DOES TO THE NINE FIELDS, AND IT IS WHY THE CELL IS 512x512
=============================================================================
`showDialog`'s first statement is a reset (`:74-80`):

    boolean macro = Macro.getOptions()!=null;
    if (macro) {
        width = height = 512;
        offset = gapBetweenImages = 0;
        nImages = 1;
        whiteIsZero = intelByteOrder = virtual = false;
    }

so eight of the nine ignore the preferences entirely when a script is driving. The ninth
is `choiceSelection`, which keeps `raw.type` — and the last statement of the method
(`:114-124`) writes the statics back **only when a human answered**, so a macro cannot
move anybody's defaults. `tools/command_effects.js` drives every row through `IJ.run`, so
`docs/wayfinder/command-effects.tsv:49`'s `img.w=512 img.h=512 img.bd=8 img.n=1` is that
reset and `raw.type`'s shipped 0, and not the file.

**`getDimensionsFromName` still runs** (`:83`), above the dialog and after the reset, so a
macro-driven import of `cells_640x480.raw` is 640 by 480. The harness's file is `o.tif`,
which has no `NNNxNNN` in it, so the committed cell never reaches it.

THREE ARMS OF `openImage` ARE NOT THIS PORT'S YET, AND THEY ARE ONE ABSENCE
===========================================================================
`openImage` has four branches (`:192-231`) and three of them want a **virtual stack** or a
folder walk:

    openAll && virtual  ->  Raw.openAllVirtual  ->  new FileInfoVirtualStack(info)
    openAll             ->  openAll(...)        ->  FolderOpener.trimFileList/sortFileList
    virtual             ->  new FileInfoVirtualStack(fi)
    else                ->  new FileOpener(fi).openImage()        <- the measured arm

The fourth is the one a macro with no checkbox keywords takes, because
`GenericDialog.getNextBoolean` under macro options answers true only for a keyword that is
present. The first and third are `ij.VirtualStack`'s, which `ij1/file_info_virtual_stack.py`
and `ij1/list_virtual_stack.py` both name; the second is transcribed here in full, because
`FolderOpener.trim_file_list` and `sort_file_list` are built (`ij1/folder_opener.py`) and
so is everything else it touches.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `Recorder.recordCall` at `:177`, `:200` and `:218`, and `gd.setSmartRecording` at
  `:102-108`. PyFiji has no macro Recorder — `text_reader.py`'s docstring is where that
  absence is argued — and `setSmartRecording`'s own effect is on the Recorder alone
  (`generic_dialog.py:2186`).
* `IJ.register(ImportDialog.class)` at `:113`. `IJ.register` keeps a class from being
  garbage-collected so its statics survive (`IJ.java:1190-1192`); a Python module's
  globals do not need it, which is `executer`'s own reading of the same call elsewhere.
* `lastFileInfo` (`:52`, `:287`) **is** transcribed, because `getLastFileInfo` is public
  and `ij.plugin.Raw`'s javadoc points at it — but nothing in this port reads it yet.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1 import file_info as fi_module
from pyfiji.ij1 import macro, prefs
from pyfiji.ij1.file_opener import FileOpener
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1.ij import IJ, add_separator
from pyfiji.ij1.raw import TYPES
from pyfiji.ij1.shortfall import NotTranscribed

#: `:20-26` — the seven preference names. Spelled here as well as in `ij1/prefs.py` for
#: `raw.py`'s reason: ij1 declares them as constants of this class and `savePreferences`
#: reads them by name, so a reader looking for `"raw.type"` finds it where ij1 puts it.
TYPE = "raw.type"
WIDTH = "raw.width"
HEIGHT = "raw.height"
OFFSET = "raw.offset"
N = "raw.n"
GAP = "raw.gap"
OPTIONS = "raw.options"

#: `:27-29` — the three bits of `raw.options`. `OPEN_ALL` is declared by ij1 and never
#: written: `savePreferences` builds the word from the other two (`:299-304`), so the
#: `Open all files in folder` checkbox resets on every launch. See `prefs.RAW_OPTIONS`.
WHITE_IS_ZERO = 1
INTEL_BYTE_ORDER = 2
OPEN_ALL = 4

#: `new GenericDialog("Import>Raw...")`, `:84`. Not the menu label and not the row's path —
#: ij1 writes the submenu and the row with no spaces around the separator here, which is
#: the string a macro's `Dialog.getTitle` would see.
DIALOG_TITLE = "Import>Raw..."

#: `gd.addHelp(IJ.URL2+"/docs/menus/file.html#raw")`, `:95`.
HELP_PATH = "/docs/menus/file.html#raw"

#: The nine widget labels, `:85-94`, in the order `showDialog` adds them — which is the
#: order `get_next_*` reads them back in and, under macro options, the **keys**
#: `GenericDialog` looks for in the options string. So this tuple is load-bearing twice
#: over and `tests/test_import_rows.py` asserts it against the measured cell.
FIELD_LABELS = (
    "Image type:",                                            # :85
    "Width:", "Height:",                                      # :86-87
    "Offset to first image:",                                 # :88
    "Number of images:",                                      # :89
    "Gap between images:",                                    # :90
    "White is zero",                                          # :91
    "Little-endian byte order",                               # :92
    "Open all files in folder",                               # :93
    "Use virtual stack",                                      # :94
)

#: `:76-79`'s macro reset, as the values it assigns. Declared rather than written inline
#: because it is the whole reason the measured cell is 512 by 512 — see the module
#: docstring — and a literal buried in a branch could not be cited.
MACRO_DEFAULTS = {
    "width": 512, "height": 512,                              # :76
    "offset": 0, "gap_between_images": 0,                     # :77
    "n_images": 1,                                            # :78
    "white_is_zero": False, "intel_byte_order": False, "virtual": False,   # :79
}

#: `getFileInfo`'s if/else chain, `:256-285` — the choice's text against `FileInfo`'s type
#: code. A table rather than fourteen `elif`s because ij1's chain is a lookup written long,
#: and its `else` (`:284-285`) is `GRAY8` for a string that matches none — unreachable
#: while the chain's keys are `types`' own entries, and kept because `raw.TYPES` and this
#: are two lists that could drift.
TYPE_CODES = {
    "8-bit": fi_module.GRAY8,                                 # :256-257
    "16-bit Signed": fi_module.GRAY16_SIGNED,                 # :258-259
    "16-bit Unsigned": fi_module.GRAY16_UNSIGNED,             # :260-261
    "32-bit Signed": fi_module.GRAY32_INT,                    # :262-263
    "32-bit Unsigned": fi_module.GRAY32_UNSIGNED,             # :264-265
    "32-bit Real": fi_module.GRAY32_FLOAT,                    # :266-267
    "64-bit Real": fi_module.GRAY64_FLOAT,                    # :268-269
    "24-bit RGB": fi_module.RGB,                              # :270-271
    "24-bit RGB Planar": fi_module.RGB_PLANAR,                # :272-273
    "24-bit BGR": fi_module.BGR,                              # :274-275
    "24-bit Integer": fi_module.GRAY24_UNSIGNED,              # :276-277
    "32-bit ARGB": fi_module.ARGB,                            # :278-279
    "32-bit ABGR": fi_module.ABGR,                            # :280-281
    "1-bit Bitmap": fi_module.BITMAP,                         # :282-283
}

#: `IJ.error("File>Import>Raw", "File not found: "+filePath)`, `:229`. The title is the
#: row's **path** with no spaces, which is a third spelling beside `DIALOG_TITLE` and the
#: menu label — ij1 writes all three differently in one class.
NOT_FOUND_TITLE = "File>Import>Raw"
NOT_FOUND_MESSAGE = "File not found: "

#: The nine `private static` fields, `:32-40`, held in a dict for `new_image.STATICS`'
#: reason: ij1's are class statics with the class's lifetime, and a dict is the same
#: lifetime with a seam a test can save and restore in one line. The values are this
#: session's; the keys the loader reads are `prefs`'.
STATICS = {
    "choice_selection": None,                                 # :32
    "width": None,                                            # :33
    "height": None,                                           # :34
    "offset": None,                                           # :35
    "n_images": None,                                         # :36
    "gap_between_images": None,                               # :37
    "white_is_zero": None,                                    # :38
    "intel_byte_order": None,                                 # :39
    "virtual": False,                                         # :40 — no preference at all
}

#: `:52` — the `FileInfo` of the last raw image imported, or `None`. `getLastFileInfo` is
#: public and `ij.plugin.Raw`'s javadoc points at it; nothing in this port reads it.
last_file_info = None


def _load_statics() -> None:
    """`:32-37`'s six field initialisers and `:58-62`'s static block, run once.

        private static int sChoiceSelection = Prefs.getInt(TYPE,0);
        ...
        static {
            options = Prefs.getInt(OPTIONS, 0);
            sWhiteIsZero = (options&WHITE_IS_ZERO)!=0;
            sIntelByteOrder = (options&INTEL_BYTE_ORDER)!=0;
        }

    Separate from the dict for `new_image._load_statics`' reason — and the timing is the
    same finding it records: these read when the class loads and never again, so a running
    Fiji ignores an edit to `IJ_Prefs.txt` and `prefs.RAW_TYPE.timing` is `CLASS_LOAD`.

    **`sVirtual` has no loader** (`:40`), so `Use virtual stack` starts false on every
    launch where the eight around it persist — and `openAll` (`:53`) is not even static,
    so it starts false per *dialog*. Two different lifetimes for two adjacent checkboxes.
    """
    STATICS["choice_selection"] = prefs.get(prefs.RAW_TYPE)   # :32
    STATICS["width"] = prefs.get(prefs.RAW_WIDTH)             # :33
    STATICS["height"] = prefs.get(prefs.RAW_HEIGHT)           # :34
    STATICS["offset"] = prefs.get(prefs.RAW_OFFSET)           # :35
    STATICS["n_images"] = prefs.get(prefs.RAW_N)              # :36
    STATICS["gap_between_images"] = prefs.get(prefs.RAW_GAP)  # :37
    options = prefs.get(prefs.RAW_OPTIONS)                    # :59
    STATICS["white_is_zero"] = (options & WHITE_IS_ZERO) != 0     # :60
    STATICS["intel_byte_order"] = (options & INTEL_BYTE_ORDER) != 0   # :61


_load_statics()


def save_preferences(props: dict) -> None:
    """savePreferences, ImportDialog.java:292-305 — ij1's *"Called once when ImageJ quits."*

        prefs.put(OFFSET, Integer.toString(sOffset>2147483647?0:(int)sOffset));
        ...
        int options = 0;
        if (sWhiteIsZero) options |= WHITE_IS_ZERO;
        if (sIntelByteOrder) options |= INTEL_BYTE_ORDER;
        prefs.put(OPTIONS, Integer.toString(options));

    Two findings in fourteen lines. **An offset past 2 GB is saved as zero** rather than as
    itself (`:296`, `:298`) — the session keeps the `long` and the file cannot, so the next
    launch reads 0 and the user's import silently starts at the beginning of the file. And
    **`OPEN_ALL` is not in the word**, so of the four checkboxes two persist and two do not.

    Every value is a string because `Properties` holds strings, which is
    `new_image.save_preferences`' note and the same round trip.
    """
    props[TYPE] = str(STATICS["choice_selection"])             # :293
    props[WIDTH] = str(STATICS["width"])                       # :294
    props[HEIGHT] = str(STATICS["height"])                     # :295
    offset = STATICS["offset"]                                 # :296
    props[OFFSET] = str(0 if offset > 2147483647 else int(offset))
    props[N] = str(STATICS["n_images"])                        # :297
    gap = STATICS["gap_between_images"]                        # :298
    props[GAP] = str(0 if gap > 2147483647 else int(gap))
    options = 0                                                # :299
    if STATICS["white_is_zero"]:                               # :300-301
        options |= WHITE_IS_ZERO
    if STATICS["intel_byte_order"]:                            # :302-303
        options |= INTEL_BYTE_ORDER
    props[OPTIONS] = str(options)                              # :304


def get_last_file_info():
    """getLastFileInfo, ImportDialog.java:309-311 — ij1's *"Returns the FileInfo object
    used to import the last raw image, or null if a raw image has not been imported."*"""
    return last_file_info                                      # :310


class ImportDialog:
    """ImportDialog, ImportDialog.java:17-363.

    ij1's javadoc: *"This is a dialog box used to imports raw 8, 16, 24 and 32-bit
    images."* — which undersells it by three types; the `Choice` has fourteen entries and
    one of them is 64-bit.

    **Nine instance fields seeded from nine statics** (`:41-49`), so the dialog a second
    import shows is the one the first import left — unless a macro drove the first, which
    `show_dialog`'s last block declines to record.
    """

    def __init__(self, file_name=None, directory=None):
        """The two constructors, ImportDialog.java:64-71.

            public ImportDialog(String fileName, String directory) {
                this.fileName = fileName; this.directory = directory;
                IJ.showStatus("Importing: " + fileName);
            }
            public ImportDialog() {}

        One signature with two defaults, because the no-argument form differs only in
        leaving both null — and `getFileInfo`'s javadoc says so: *"The fileName and
        directory fields are null if the no argument constructor was used."* The status
        line goes with the two-argument form, so a `getFileInfo()` caller writes none.
        """
        self.file_name = file_name                             # :65
        self.directory = directory                             # :66
        self.open_all = False                                  # :53 — per dialog, not static
        self.choice_selection = STATICS["choice_selection"]    # :41
        self.width = STATICS["width"]                          # :42
        self.height = STATICS["height"]                        # :43
        self.offset = STATICS["offset"]                        # :44
        self.n_images = STATICS["n_images"]                    # :45
        self.gap_between_images = STATICS["gap_between_images"]   # :46
        self.white_is_zero = STATICS["white_is_zero"]          # :47
        self.intel_byte_order = STATICS["intel_byte_order"]    # :48
        self.virtual = STATICS["virtual"]                      # :49
        if file_name is not None or directory is not None:     # :64-68
            IJ.show_status("Importing: " + str(file_name))     # :67

    def show_dialog(self):
        """showDialog, ImportDialog.java:73-126 — the reset, the form, and the write-back.

        Three blocks, and the order between them is the whole behaviour:

        1. `:74-80` the macro reset — see the module docstring;
        2. `:81-82` the `raw.type` clamp, `:83` `getDimensionsFromName`, then nine widgets
           and `showDialog()`;
        3. `:99-112` the nine reads **in the order the widgets were added**, then
           `:114-124`'s write-back to the statics, gated on `!macro`.

        The clamp at `:81-82` is one-sided: `choiceSelection>=types.length` resets to 0 and
        a negative is let through, which in Java throws at `:85`'s `types[choiceSelection]`
        and in Python would quietly index from the end. `prefs.RAW_TYPE`'s note is the
        reading; the guard below is ij1's and the negative is left to raise.

        Returns `False` for a cancelled dialog (`:97-98`), which is `getFileInfo`'s null.
        """
        is_macro = macro.get_options() is not None             # :74
        if is_macro:                                           # :75
            self.width = MACRO_DEFAULTS["width"]               # :76
            self.height = MACRO_DEFAULTS["height"]
            self.offset = MACRO_DEFAULTS["offset"]             # :77
            self.gap_between_images = MACRO_DEFAULTS["gap_between_images"]
            self.n_images = MACRO_DEFAULTS["n_images"]         # :78
            self.white_is_zero = MACRO_DEFAULTS["white_is_zero"]   # :79
            self.intel_byte_order = MACRO_DEFAULTS["intel_byte_order"]
            self.virtual = MACRO_DEFAULTS["virtual"]
        if self.choice_selection >= len(TYPES):                # :81
            self.choice_selection = 0                          # :82
        self.get_dimensions_from_name(self.file_name)          # :83
        gd = GenericDialog(DIALOG_TITLE)                       # :84
        gd.add_choice(FIELD_LABELS[0], TYPES, TYPES[self.choice_selection])   # :85
        gd.add_numeric_field(FIELD_LABELS[1], self.width, 0, 8, "pixels")     # :86
        gd.add_numeric_field(FIELD_LABELS[2], self.height, 0, 8, "pixels")    # :87
        gd.add_numeric_field(FIELD_LABELS[3], self.offset, 0, 8, "bytes")     # :88
        gd.add_numeric_field(FIELD_LABELS[4], self.n_images, 0, 8, None)      # :89
        gd.add_numeric_field(FIELD_LABELS[5], self.gap_between_images, 0, 8, "bytes")   # :90
        gd.add_checkbox(FIELD_LABELS[6], self.white_is_zero)   # :91
        gd.add_checkbox(FIELD_LABELS[7], self.intel_byte_order)   # :92
        gd.add_checkbox(FIELD_LABELS[8], self.open_all)        # :93
        gd.add_checkbox(FIELD_LABELS[9], self.virtual)         # :94
        gd.add_help(ij_module.URL2 + HELP_PATH)                # :95
        gd.show_dialog()                                       # :96
        # A property here where ij1's is a method — `generic_dialog.GenericDialog`'s own
        # shape, since `wasCanceled` is a field read in ij1 and a settable one in the port.
        if gd.was_canceled:                                    # :97
            return False                                       # :98
        self.choice_selection = gd.get_next_choice_index()     # :99
        self.width = int(gd.get_next_number())                 # :100
        self.height = int(gd.get_next_number())                # :101
        self.offset = int(gd.get_next_number())                # :103
        self.n_images = int(gd.get_next_number())              # :105
        self.gap_between_images = int(gd.get_next_number())    # :107
        self.white_is_zero = gd.get_next_boolean()             # :109
        self.intel_byte_order = gd.get_next_boolean()          # :110
        self.open_all = gd.get_next_boolean()                  # :111
        self.virtual = gd.get_next_boolean()                   # :112
        if not is_macro:                                       # :114
            STATICS["choice_selection"] = self.choice_selection   # :115
            STATICS["width"] = self.width                      # :116
            STATICS["height"] = self.height                    # :117
            STATICS["offset"] = self.offset                    # :118
            STATICS["n_images"] = self.n_images                # :119
            STATICS["gap_between_images"] = self.gap_between_images   # :120
            STATICS["white_is_zero"] = self.white_is_zero      # :121
            STATICS["intel_byte_order"] = self.intel_byte_order   # :122
            STATICS["virtual"] = self.virtual                  # :123
        return True                                            # :125

    def open_all_files(self, directory, listing, fi):
        """openAll(String, String[], FileInfo), ImportDialog.java:129-188.

        Named `open_all_files` because `open_all` is already the checkbox's field and ij1
        can tell a `boolean` from a method by its signature where a Python namespace
        cannot — `text_reader.hide_errors` is the same collision resolved the same way.

        One `FileInfo` reused for every file (`:142` assigns `fi.fileName` in the loop), so
        every image in the folder is read with the first one's geometry — which is the
        whole point of the checkbox and also its whole hazard. A file that fails to open is
        a Log line and not a stop (`:144-145`).

        The display range is the **extremes over every slice of every file** (`:160-163`)
        and is applied only to 16- and 32-bit stacks (`:181-182`), so an 8-bit folder keeps
        `ByteProcessor`'s 0..255. The slice labels are the file names, suffixed with a
        zero-padded index whose width is chosen from the *first* file's slice count
        (`:152-157`) — so a folder whose second file is deeper gets a ragged pad, which is
        ij1's and is reproduced.
        """
        from pyfiji.ij1 import folder_opener
        from pyfiji.ij1.image_plus import GRAY16, GRAY32, ImagePlus
        import numpy as np

        listing = folder_opener.trim_file_list(listing)        # :131
        # `fo.sortFileList(list)` is `StringSorter.sortNumerically(list)` and nothing else
        # (`FolderOpener.java:783-785`), so the method `ImportDialog` calls is one line of
        # `FolderOpener` over a function `ij1/folder_opener.py` already has.
        #
        # **`:133`'s null test is dead code and this is ij1's bug, transcribed.**
        # `trimFileList` returns **null** rather than an empty array when nothing survives
        # (`FolderOpener.java:753`, and `folder_opener.trim_file_list`'s docstring is about
        # exactly that), and `sortNumerically`'s first statement is `int n = list.length`
        # (`StringSorter.java:38`) — so a folder holding only excluded types throws a
        # `NullPointerException` one line *above* the guard written to catch it.
        # `len(None)` raises `TypeError` where Java raises NPE; both are the same statement
        # failing, which is `file_info.py`'s own phrasing for the same substitution.
        # `Raw.openAllVirtual:51-54` repeats the pattern verbatim and so does `raw.py`.
        listing = folder_opener.sort_numerically(listing)      # :132
        if listing is None:                                    # :133, unreachable
            return None
        planes = []
        labels = []
        image_type = None
        minimum, maximum = float("inf"), float("-inf")         # :136-137
        digits = 0                                             # :138
        for name in listing:                                   # :139
            if name.startswith("."):                           # :140
                continue                                       # :141
            fi.file_name = name                                # :142
            imp = FileOpener(fi).open_image()                  # :143
            if imp is None:                                    # :144
                IJ.log(name + ": unable to open")              # :145
                continue
            slices = imp.stack_size()                          # :151
            if digits == 0:                                    # :152
                digits = 2                                     # :153
                if slices > 99:                                # :154
                    digits = 3
                if slices > 999:                               # :155
                    digits = 4
                if slices > 9999:                              # :156
                    digits = 5
            image_type = imp.image_type
            for n in range(1, slices + 1):                     # :158
                c, z, t = imp.position_from_index(n)
                plane = imp.planes.plane(t - 1, z - 1, c - 1)
                lo, hi = float(plane.min()), float(plane.max())   # :160-163
                minimum = min(minimum, lo)
                maximum = max(maximum, hi)
                label = name                                   # :164
                if slices > 1:                                 # :165
                    label += "-" + str(n).zfill(digits)
                planes.append(plane)                           # :166
                labels.append(label)
            IJ.show_status(f"{len(planes) + 1}: {name}")       # :173
        if not planes:                                         # :178
            return None
        title = folder_opener.trim_title(directory)            # :179
        imp = ImagePlus(title, np.stack(planes), image_type)   # :180
        for i, label in enumerate(labels):
            imp.set_slice_label(label, i + 1)
        if imp.bit_depth() in (16, 32):                        # :181
            imp.set_display_range(minimum, maximum)            # :182
        if fi.file_type == fi_module.GRAY16_SIGNED:            # :184
            imp.calibration.set_signed_16bit()                 # :185
        imp.show()                                             # :186
        return imp

    def open_image(self):
        """openImage, ImportDialog.java:190-231 — ij1's *"Displays the dialog and opens the
        specified image or images. Does nothing if the dialog is canceled."*

        Four branches and the module docstring has the shape of them. The measured one is
        the last, and it is four statements:

            FileOpener fo = new FileOpener(fi);
            ImagePlus imp = fo.openImage();
            if (imp!=null) { imp.show(); ... } else IJ.error("File>Import>Raw", ...);

        **The stack tail at `:221-227` is a display-range repair and not a navigation**:
        `setSlice(n/2)` moves to the middle slice and then `resetMinAndMax` plus
        `setDisplayRange` fixes the range to *that* slice's extent — so a raw stack opens
        showing its middle plane, which neither `FileOpener.openStack` nor `Opener` does.
        Integer division, so a two-slice stack shows slice 1.

        `IJ.error` with a title aborts a running macro (`ij.py`'s `IJ.error`), which is
        what a missing file does to a script here and in ij1.
        """
        fi = self.get_file_info()                              # :193
        if fi is None:                                         # :194
            return None                                        # :195
        if self.open_all:                                      # :196
            if self.virtual:                                   # :197
                # `Raw.openAllVirtual(directory, fi)` (`Raw.java:46-65`), whose last two
                # statements are `new FileInfoVirtualStack(info)` and an `ImagePlus` over
                # it. `raw.open_all_virtual` is the same refusal at the same statement.
                _refuse_virtual()                              # :198
            directory = pathlib.Path(self.directory)           # :208
            if not directory.is_dir():                         # :209
                return None
            listing = sorted(p.name for p in directory.iterdir())
            return self.open_all_files(self.directory, listing, fi)   # :210
        if self.virtual:                                       # :211
            _refuse_virtual()                                  # :212
        fo = FileOpener(fi)                                    # :214
        imp = fo.open_image()                                  # :215
        file_path = fi.file_path()                             # :216
        if imp is not None:                                    # :219
            imp.show()                                         # :220
            n = imp.stack_size()                               # :221
            if n > 1:                                          # :222
                imp.set_slice(n // 2)                          # :223
                imp.reset_min_and_max()                        # :224-225
                lo, hi = imp.display_range()
                imp.set_display_range(lo, hi)                  # :226
        else:
            IJ.error(NOT_FOUND_TITLE, NOT_FOUND_MESSAGE + file_path)   # :229
        return imp

    def get_file_info(self):
        """getFileInfo, ImportDialog.java:236-289 — ij1's *"Displays the dialog and returns
        a FileInfo object that can be used to open the image."*

        The nine answers become sixteen fields. Three are worth reading twice:

        * `fi.fileFormat = fi.RAW` (`:241`) is what makes `File ▸ Revert` take
          `FileOpener.revertToSaved`'s raw arm for this image rather than re-opening it —
          see `ImagePlus.revert`'s `fileFormat!=UNKNOWN` guard;
        * the offset goes into **one** of `longOffset` and `offset` depending on whether it
          fits in a signed `int` (`:247-250`), where the gap goes into **both**
          `gapBetweenImages` and `longGap` (`:252-253`). `FileInfo.getOffset` and
          `getGap` read the pair the same way, so the asymmetry is invisible from outside
          and is ij1's all the same;
        * `lastFileInfo = (FileInfo)fi.clone()` (`:287`) is a **copy**, so a later
          `FileOpener` that appends a separator to `fi.directory` does not reach it.

        `IJ.addSeparator(directory)` at `:243` writes back into the field as well as into
        the `FileInfo`, which is why a second `openImage` on the same instance does not add
        a second separator.
        """
        global last_file_info
        import copy

        if not self.show_dialog():                             # :237
            return None                                        # :238
        image_type = TYPES[self.choice_selection]              # :239
        fi = fi_module.FileInfo()                              # :240
        fi.file_format = fi_module.RAW                         # :241
        fi.file_name = self.file_name                          # :242
        self.directory = add_separator(self.directory or "")   # :243
        fi.directory = self.directory                          # :244
        fi.width = self.width                                  # :245
        fi.height = self.height                                # :246
        if self.offset > 2147483647:                           # :247
            fi.long_offset = self.offset                       # :248
        else:
            fi.offset = int(self.offset)                       # :250
        fi.n_images = self.n_images                            # :251
        fi.gap_between_images = int(self.gap_between_images)   # :252
        fi.long_gap = self.gap_between_images                  # :253
        fi.intel_byte_order = self.intel_byte_order            # :254
        fi.white_is_zero = self.white_is_zero                  # :255
        fi.file_type = TYPE_CODES.get(image_type, fi_module.GRAY8)   # :256-285
        last_file_info = copy.copy(fi)                         # :287
        return fi                                              # :288

    def get_dimensions_from_name(self, name):
        """getDimensionsFromName, ImportDialog.java:313-342 — the file name as a form.

            if (!name.matches(".*[0-9]+x[0-9]+.*")) return;
            int lastUnderscore = name.lastIndexOf("_");
            String name2 = lastUnderscore>=0 ? name.substring(lastUnderscore) : name;
            // every non-digit becomes a space, then Tools.split

        **The underscore test is a `lastIndexOf` and the substring keeps the underscore**,
        so `scan_01_512x512x30.raw` is parsed from `_512x512x30.raw` and the leading `01`
        is dropped — but `scan01_512x512.raw` parses from `_512x512.raw` too, and
        `scan-01-512x512.raw` with no underscore at all parses from the whole name and
        reads **01** as the width. That last one is the trap: a file whose name carries any
        digits before the dimensions and no underscore imports at the wrong size.

        The guard is a *regular expression over the whole name* (`:316`) and the parse is
        over a different string, so the two can disagree — the regex can match on digits
        the substring threw away, which is how a name with no numbers after its last
        underscore reaches `:328`'s `if (n<2) return` instead of being refused at `:317`.

        A third number is the slice count (`:336-340`), and a zero or negative one of any
        of the three leaves the field alone rather than being clamped.
        """
        import re

        if name is None:                                       # :314
            return                                             # :315
        if not re.fullmatch(r".*[0-9]+x[0-9]+.*", name, re.DOTALL):   # :316
            return                                             # :317
        last_underscore = name.rfind("_")                      # :318
        name2 = name                                           # :319
        if last_underscore >= 0:                               # :320
            name2 = name[last_underscore:]                     # :321
        name2 = "".join(c if c.isdigit() else " " for c in name2)   # :322-325
        numbers = name2.split()                                # :326, Tools.split
        if len(numbers) < 2:                                   # :327-328
            return
        w = int(float(numbers[0]))                             # :329
        if w < 1:                                              # :330
            return
        h = int(float(numbers[1]))                             # :331
        if h < 1:                                              # :332
            return
        self.width = w                                         # :333
        self.height = h                                        # :334
        self.n_images = 1                                      # :335
        if len(numbers) > 2:                                   # :336
            d = int(float(numbers[2]))                         # :337
            if d > 0:                                          # :338
                self.n_images = d                              # :339
        self.guess_format(self.directory, name)                # :341

    def guess_format(self, directory, name):
        """guessFormat, ImportDialog.java:344-361 — the file's *length* picks the type.

            if (fileSize==4*imageSize) choiceSelection = 5;      // 32-bit real
            else if (fileSize==2*imageSize) choiceSelection = 2; // 16-bit unsigned
            else if (fileSize==3*imageSize) choiceSelection = 7; // 24-bit RGB
            else if (fileSize==imageSize) choiceSelection = 0;   // 8-bit

        Only reachable from `getDimensionsFromName`, so the dimensions it divides by came
        out of the name — an exact multiple and nothing else, with no tolerance for a
        header. The four indices are into `raw.TYPES` and the comments are ij1's own.

        **`be.raw`/`le.raw` set the byte order and are tested after the size** (`:357-360`),
        so a name can choose a type and an endianness in one go. `java.io.File.length()`
        answers 0 for a file that does not exist, which makes every arm false rather than
        raising — `os.path.getsize` raises, so the guard is explicit here.
        """
        if directory is None:                                  # :345
            return
        path = pathlib.Path(directory) / name                  # :346
        image_size = self.width * self.height * self.n_images  # :347
        file_size = path.stat().st_size if path.is_file() else 0   # :348
        if file_size == 4 * image_size:                        # :349
            self.choice_selection = 5                          # :350
        elif file_size == 2 * image_size:                      # :351
            self.choice_selection = 2                          # :352
        elif file_size == 3 * image_size:                      # :353
            self.choice_selection = 7                          # :354
        elif file_size == image_size:                          # :355
            self.choice_selection = 0                          # :356
        if name.endswith("be.raw"):                            # :357
            self.intel_byte_order = False                      # :358
        elif name.endswith("le.raw"):                          # :359
            self.intel_byte_order = True                       # :360


#: The virtual-stack arms of `openImage` (`:197-212`), which are the one absence this class
#: has left. Declared here rather than raised inline so `raw.py` and
#: `file_info_virtual_stack.py` can cite one sentence — and phrased as the stack and not as
#: `FileInfoVirtualStack`, because `ij1/list_virtual_stack.py:44-49` and
#: `ij1/folder_opener.py` are already waiting on exactly the same thing from two other rows.
#:
#: **It names the method and not the class as of**
#: [#581](https://github.com/aseeber/PyFiji/issues/581), which built `ij.VirtualStack` —
#: but only the half `ij.plugin.FileInfoVirtualStack` inherits. What these three arms want
#: is the other half, `getProcessor`'s `names[]`/`path` arm, because all three arrive with
#: a **directory of files** rather than one file at many offsets. A sentence left naming
#: the bare class would read, to `tools/claim_audit.py`, as a debt `ij1/virtual_stack.py`
#: had just paid; `virtual_stack.GET_PROCESSOR_SENTENCE` is the other end of this one.
VIRTUAL_SENTENCE = (
    "ij.VirtualStack.getProcessor's names/path arm, the one that pulls one slice off "
    "disk per ask out of a directory (VirtualStack.java:181-231) -- "
    "ImportDialog.java:212 and :198 both end in a FileInfoVirtualStack over this "
    "FileInfo, and ij1/virtual_stack.py has that class's flat half and refuses this "
    "method by name")


def _refuse_virtual():
    """One raiser for the two `Use virtual stack` arms, `thread_lister._refuse`'s contract."""
    raise NotTranscribed(f"PyFiji has no {VIRTUAL_SENTENCE} yet")
