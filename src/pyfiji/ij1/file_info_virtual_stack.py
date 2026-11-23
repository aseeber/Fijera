"""TRANSCRIPTION — ij/plugin/FileInfoVirtualStack.java, `File > Import > TIFF Virtual Stack...`.

296 lines, one row, and `extends VirtualStack` — so most of the file is the stack's
interface (`getProcessor` at `:198-236`, `getSize`, `getSliceLabel`, `deleteSlice`,
`getWidth`/`getHeight`). The row is `run`'s ten lines (`:59-71`), and they call two other
classes: `ij.io.TiffDecoder` to read the header and `ij.io.FileOpener` to make the image.

**Every line number in this module was three short until
[#510](https://github.com/aseeber/PyFiji/issues/510)** — `init` cited as `:70-91` where
1.54p has it at `:73-95`, the `.zip` guard as `:71-73` where it is `:74-77`, and the refusal
as `:76` where the `TiffDecoder` is at `:78`. Corrected against the committed source
(`build/ij1src/ImageJ-1.54p`) rather than carried, because a citation that does not resolve
is worse than none: `:76` in 1.54p is the `return` *inside* the guard this module
transcribes, so the old comment pointed at a statement the code beside it had already
written.

WHAT THE COMMITTED CELL DOES
============================
`docs/wayfinder/command-effects.tsv:57`, both specimens identical:

    outcome=OK   nimg=2>3   front=s.tif>o.tif
    img.w=8  img.h=8  img.bd=8  img.n=1  img.dmin=0  img.dmax=255
    img.px=39a3c4c7   img.fi=<tmp>/o.tif|-

The reference's `path=<tmp>/o.tif` is a real TIFF here — the one file in this submenu's
sweep that is in the format its row imports — so the cell is an **8×8 single-plane read**,
and the digest is of the ramp `command_effects.js:1975-1977` writes. A one-plane virtual
stack, which is the smallest thing this class can produce.

**The cell's own oracle is one row forty-eight lines above it.** `command-effects.tsv:9`
is `File ▸ Open...`, and its `img.px` is `39a3c4c7` too — the same file read eagerly
through `tifffile` and `Opener`. So what this row's digest asserts is not *"the pixels are
a ramp"* but *"`getTiffInfo`'s offset plus `FileOpener`'s reader land on the same bytes
tifffile's page decoder does"*, which is the only claim worth making about a transport. Two
rows, two readers, one digest; `tests/test_import_rows.py` §10 asserts the pair rather than
the value.

TWO CLASSES STOOD BETWEEN THIS ROW AND THAT IMAGE AND NOW NEITHER DOES
======================================================================
    TiffDecoder td = new TiffDecoder(dir, name);   :78
    info = td.getTiffInfo();                       :82
    ...
    FileOpener fo = new FileOpener(info[0]);       :115
    ImagePlus imp = fo.openImage();                :116
    ...
    ImagePlus imp2 = new ImagePlus(fi.fileName, this);   :120

`ij.io.FileOpener` was the named gap from #331 to
[#510](https://github.com/aseeber/PyFiji/issues/510); `TiffDecoder.getTiffInfo` was the
named gap from #510 to [#581](https://github.com/aseeber/PyFiji/issues/581), which is
`opener.get_tiff_info`; and `:120`'s `this` — the class's `VirtualStack` half — is
`ij1/virtual_stack.py`. #556 measured the first of those two as *"about forty statements"*
and predicted it **would free no row on its own**, which held: the decoder transport alone
moves the refusal from `:82` to `:120` and nothing else, and that is why this ticket paid
both in one commit.

**Naming a decoder was never re-opening ADR 0012** and the landing does not either. That
decision gave tifffile the IFD *walk* and `opener.read_header` is that half;
`opener.get_tiff_info` adds the **array** — one `FileInfo` per IFD carrying the offset, the
type and the geometry — and `ij1/file_info.py:290-294` is still the list of decoder fields
this port leaves out on purpose. `docs/adr/0012-reader-packages.md:425-440` is the
addendum that said so in advance.

WHAT `getTiffInfo` BOUGHT THAT THE PRICE DID NOT MENTION
========================================================
#556 priced five fields per page — `offset`, `width`, `height`, `gap`, `nImages`. Two of
those five turned out not to be work at all and one of the two is a finding:

* **`gap` is never written by `TiffDecoder`.** Grep its 881 lines for `gapBetweenImages`
  and there is no assignment, so a TIFF's gap is the `FileInfo` default of 0 and
  `open:111`'s `fi.getGap()` adds nothing to any offset this row computes. A field in the
  price that was already paid by a constructor.
* **`nImages` is not a projection of the page list**, which is what a reader expecting
  *"one `FileInfo` per IFD"* would guess. It comes off the *description*
  (`saveImageDescription:206-215`) and it makes `getTiffInfo:833-834` **stop walking**, so
  an ij1-written stack of seventeen pages comes back as **one** record saying
  `nImages=17` — and `open:100-113`'s clone loop is what turns it back into seventeen, at
  offsets it computes arithmetically rather than reads. A port that skipped the
  short-circuit would still open the file and would never exercise the clone loop, so the
  two halves have to be built or skipped together.

WHAT IS NOT TRANSCRIBED, AND WHY EACH IS NOT A STUB
===================================================
* **The Bio-Formats fallback** (`:83-88`): an `IOException` from the decoder falls through
  to `IJ.open(dir+name)`, which on the team's install is `loci.plugins`' door. Refused by
  name — ADR 0018 §2 is why a row does not refuse in another project's name — and
  reachable only for a path that exists as a file and cannot be read, which no committed
  cell is.
* **`IJ.debugMode`'s three arms** (`:79`, `:93-94`, `:205-209`): a `debugInfo` string
  `ij1/file_info.py:290-294` deliberately does not carry, and a per-slice timing log.
* **`sliceNumber`** (`:214-215`), the RGB48 arm of `getProcessor`. Same field, same
  reason, and `file_opener.RGB48_SENTENCE` is the refusal the arm above it already lands
  on.

THE THREE CONSTRUCTORS THAT ARE NOT THIS ROW'S
==============================================
`:19-42` take a `FileInfo` or an array of them and are `ImportDialog`'s virtual arm and
`Opener`'s — `ImportDialog.java:212` is one of them. They are a **different** absence from
the one `run` used to refuse: `import_dialog.VIRTUAL_SENTENCE` is theirs, because a caller
arriving with a `FileInfo` in hand has already had the decoding done for it, and what it
still wants is `VirtualStack.getProcessor`'s names arm for the *raw* case. Unchanged by
this ticket except that the sentence now names the method rather than the class.
"""
from __future__ import annotations

import copy
import os
import pathlib
import threading

import numpy as np

from pyfiji.ij1 import composite_image, opener as opener_module
from pyfiji.ij1 import file_info as fi_module
from pyfiji.ij1.file_opener import FileOpener
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.virtual_stack import TYPE_FOR_BIT_DEPTH, VirtualStack

#: `IJ.error`'s title on both of this class's messages, `:75` and `:90`. Not the row's label
#: and not the class's name — ij1 says `Virtual Stack` here and `Stack From List` in the
#: sibling class, both shorter than the menu row they came from.
ERROR_TITLE = "Virtual Stack"

#: `:75`'s body. Reached by a path ending `.zip`, which `OpenDialog` will hand over
#: perfectly happily — the guard is a **string test on the name**, not a sniff.
ZIP_UNSUPPORTED = "ZIP compressed stacks not supported"

#: `:90`'s body, for a decoder that answered an empty array rather than throwing.
NOT_A_TIFF_STACK = "This does not appear to be a TIFF stack"

#: `OpenDialog("Open TIFF", arg)`, `:60` — the title, which is also the macro key
#: `OpenDialog` looks for before it falls back to `path=`. `openVirtual` (`:45-57`) opens a
#: dialog with the same title from a static entry point no menu row uses.
DIALOG_TITLE = "Open TIFF"

#: `:83-88`'s arm, refused by name. **Not a mechanism this row waits on** — the row runs —
#: so it carries no `MENU_GAPS` entry and `tests/test_command_registry.py`'s disjointness
#: test never sees it. It is reachable: a path that exists and cannot be read as a TIFF at
#: the OS level takes it, which `OpenDialog` will supply on request.
BIO_FORMATS_SENTENCE = (
    "IJ.open(dir+name), which FileInfoVirtualStack.init:83-88 falls through to when the "
    "decoder throws an IOException. On the team's install that is loci.plugins' "
    "HandleExtraFileTypes hook and on a vanilla ij1 it is Opener.open's own "
    "\"File not found\" -- two different behaviours behind one statement, and ADR 0018 "
    "section 2 is why a row does not refuse in another project's name")


def is_zip(name):
    """`name.endsWith(".zip")`, FileInfoVirtualStack.java:74.

    A function so the guard has one seam a test can drive, and because the test is the
    **name** and not the bytes: a ZIP renamed `.tif` passes it and reaches the decoder,
    where a TIFF renamed `.zip` is refused unopened. That asymmetry is ij1's, and it is the
    opposite way round from `Opener.getFileType`'s sniff, which reads the first bytes
    (`opener.get_file_type`).
    """
    return name.endswith(".zip")


def get_int(props, key) -> int:
    """getInt(Properties, String), FileInfoVirtualStack.java:164-167.

        Double n = getNumber(props, key);
        return n!=null ? (int)n.doubleValue() : 1;

    **The default is 1 and not 0**, which is what makes `:133`'s
    `channels*slices*frames==nImages` a meaningful test on a header that names only one of
    the three. `getNumber` is `opener.number` — the same parse `FileOpener.getNumber` uses,
    and `opener.py:509` has carried the note that this method is its second caller since
    before either ran.
    """
    n = opener_module.number(props, key)                      # :165
    return 1 if n is None else int(n)                         # :166


def get_boolean(props, key) -> bool:
    """getBoolean(Properties, String), FileInfoVirtualStack.java:179-182.

    `s!=null && s.equals("true")`, so anything but the exact lower-case word is false.
    `opener.boolean` is the same three lines for `FileOpener.getBoolean`.
    """
    return opener_module.boolean(props, key)                  # :180-181


# ---------------------------------------------------------------------------
# Virtual TIFF postprocessor callback registry (Layer-A seam, same as opener)
# ---------------------------------------------------------------------------
_REGISTRY_LOCK = threading.RLock()
_TIFF_POSTPROCESSORS: list = []


def register_tiff_postprocessor(fn):
    """Register a post-open callback `(imp, path, ome_xml) -> ImagePlus | None`."""
    with _REGISTRY_LOCK:
        if fn not in _TIFF_POSTPROCESSORS:
            _TIFF_POSTPROCESSORS.append(fn)
    return fn


def unregister_tiff_postprocessor(fn) -> bool:
    """Remove a previously registered virtual TIFF postprocessor; returns whether present."""
    with _REGISTRY_LOCK:
        try:
            _TIFF_POSTPROCESSORS.remove(fn)
            return True
        except ValueError:
            return False


def clear_tiff_postprocessors() -> None:
    """Remove all registered virtual TIFF postprocessors (primarily for test isolation)."""
    with _REGISTRY_LOCK:
        _TIFF_POSTPROCESSORS.clear()


register_virtual_postprocessor = register_tiff_postprocessor
unregister_virtual_postprocessor = unregister_tiff_postprocessor
clear_virtual_postprocessors = clear_tiff_postprocessors


def _run_tiff_postprocessors(imp, fi):
    with _REGISTRY_LOCK:
        local_cbs = list(_TIFF_POSTPROCESSORS)
    with opener_module._REGISTRY_LOCK:
        opener_cbs = list(opener_module._TIFF_POSTPROCESSORS)
    callbacks = []
    for cb in local_cbs + opener_cbs:
        if cb not in callbacks:
            callbacks.append(cb)
    if not callbacks:
        return imp
    file_path = fi.file_path() if fi is not None else None
    path = pathlib.Path(file_path) if file_path else None
    desc = fi.description if fi is not None else None
    ome_xml = (
        desc
        if isinstance(desc, str) and not desc.startswith("ImageJ") and "<" in desc
        else None
    )
    for fn in callbacks:
        updated = fn(imp, path, ome_xml)
        if updated is not None:
            imp = updated
    return imp


class FileInfoVirtualStack(VirtualStack):
    """FileInfoVirtualStack, FileInfoVirtualStack.java:12-296. `PlugIn` **and**
    `VirtualStack`.

    Both halves, as ij1 has them in one class. The plugin half is `run`/`init`/`open`; the
    stack half overrides `getProcessor`, `getSize`, `getSliceLabel`, `getWidth`,
    `getHeight`, `deleteSlice`, `getDirectory` and `getFileName`, which is **every method
    of `ij.VirtualStack`'s names half** — so this subclass reaches none of what
    `virtual_stack.GET_PROCESSOR_SENTENCE` refuses.

    The three non-default constructors (`:19-42`) are `ImportDialog`'s and `Opener`'s and
    are not here; see the module docstring.
    """

    def __init__(self):
        super().__init__()
        self.info = None                                      # :13
        self.n_images = 0                                     # :14

    # -- the PlugIn half ---------------------------------------------------

    def run(self, arg):
        """run(String), FileInfoVirtualStack.java:59-71.

            OpenDialog od = new OpenDialog("Open TIFF", arg);
            String name = od.getFileName();
            String dir = od.getDirectory();
            if (name==null) return;
            init(dir, name);
            if (info==null) return;
            ImagePlus imp = open();
            if (imp!=null) imp.show();

        **`getDirectory` is read before the null test on the name** (`:61-63`), which is the
        opposite order to `Raw.run` and `ListVirtualStack.run` and makes no difference on
        either side.
        """
        od = OpenDialog(DIALOG_TITLE, arg)                    # :60
        name = od.get_file_name()                             # :61
        directory = od.get_directory()                        # :62
        if name is None:                                      # :63
            return                                            # :64
        self.init(directory, name)                            # :65
        if self.info is None:                                 # :66
            return                                            # :67
        imp = self.open()                                     # :68
        if imp is not None:                                   # :69
            imp.show()                                        # :70

    def init(self, directory, name):
        """init(String, String), FileInfoVirtualStack.java:73-95 — the `.zip` guard, then the
        decoder.

            if (name.endsWith(".zip")) { IJ.error(...); return; }
            TiffDecoder td = new TiffDecoder(dir, name);
            IJ.showStatus("Decoding TIFF header...");
            try { info = td.getTiffInfo(); }
            catch (IOException e) { dir = IJ.addSeparator(dir); IJ.open(dir+name); return; }
            if (info==null || info.length==0) { IJ.error(...); return; }

        **`info` is left null by all three early exits and `run:66` reads it**, which is why
        a `.zip` name, an unreadable file and a non-TIFF all end with a message and no
        window rather than with an exception. `opener.get_tiff_info` answers the `null`
        with `None` and ij1's `IOException` with an `OSError`; its docstring is where the
        two exits are told apart.
        """
        from pyfiji.ij1.ij import IJ, add_separator

        if is_zip(name):                                      # :74
            IJ.error(ERROR_TITLE, ZIP_UNSUPPORTED)            # :75
            return                                            # :76
        IJ.show_status("Decoding TIFF header...")             # :80
        try:
            self.info = opener_module.get_tiff_info(directory, name)   # :82
        except OSError:                                       # :83
            add_separator(directory)                          # :85
            raise NotTranscribed(f"PyFiji has no {BIO_FORMATS_SENTENCE} yet")   # :86
        if not self.info:                                     # :89
            self.info = None
            IJ.error(ERROR_TITLE, NOT_A_TIFF_STACK)           # :90
            return                                            # :91

    def open(self):                                           # noqa: A003
        """open(), FileInfoVirtualStack.java:97-149 — the clone loop, then the image.

        THE CLONE LOOP IS THE SHORT-CIRCUIT'S INVERSE
        =============================================
        `:100`'s `info.length==1 && n>1` is true for exactly the files
        `getTiffInfo:833-834` stopped walking: one `FileInfo` that says `nImages=N`. The
        loop makes N shallow clones, sets each one's `nImages` back to 1 and **computes**
        its offset as `first + i*(bytesPerImage + gap)`. So a seventeen-page ij1 TIFF is
        addressed arithmetically and its IFD chain is never read past page one, which is
        the whole saving — and it is also why a file whose pages are *not* evenly spaced
        would be read wrong by ij1. `validate_n_images` below is ij1's one defence.

        **Two of the three byte-count arms are 12- and 10-bit** (`:102-105`), types no
        `ImageReader` in this port reads; they are transcribed because the arithmetic is
        the loop's and leaving them out would make the loop silently right for the wrong
        reason on a file `fi.bytes_per_pixel()` answers 0 for.

        `fi` IS NOT `info[0]` AFTER THE LOOP
        ====================================
        `:98` binds `fi` before `:107` replaces the array, so `decodeDescriptionString(fi)`
        at `:119` and `setFileInfo(fi)` at `:122` act on the **original** record and not on
        clone zero. That matters twice: the description's `name=` renames the image through
        a `FileInfo` no slice read will ever see, and `img.fi` — the cell's own term — is
        the undivided record carrying `nImages=N`.

        AND `decodeDescriptionString` PUTS `nImages` BACK
        =================================================
        It writes `fi.nImages` from the header whenever that is above 1
        (`FileOpener.java:638-639`), so after `:119` the record `:122` hangs on the image
        says N again while every record a slice is read from says 1. `getProcessor:203`'s
        `info[n-1].nImages = 1; // why is this needed?` is the statement that undoes it —
        and it has nothing to undo on *this* path, because `fi` is not in `info`. Its one
        live arm is named in `get_processor` below.
        """
        fi = self.info[0]                                     # :98
        n = fi.n_images                                       # :99
        if len(self.info) == 1 and n > 1:                     # :100
            bytes_per_image = fi.width * fi.height * fi.bytes_per_pixel()   # :101
            if fi.file_type == fi_module.GRAY12_UNSIGNED:     # :102
                bytes_per_image = int(1.5 * fi.width) * fi.height           # :103
            elif fi.file_type == fi_module.GRAY10_UNSIGNED:   # :104
                bytes_per_image = int(1.25 * fi.width) * fi.height          # :105
            n = self.validate_n_images(fi, bytes_per_image)   # :106
            self.info = []                                    # :107
            for i in range(n):                                # :108
                clone = copy.copy(fi)                         # :109
                clone.n_images = 1                            # :110
                clone.long_offset = (fi.get_offset()          # :111
                                     + i * (bytes_per_image + fi.get_gap()))
                self.info.append(clone)
        self.n_images = len(self.info)                        # :114
        fo = FileOpener(self.info[0])                         # :115
        imp = fo.open_image()                                 # :116
        if self.n_images == 1 and fi.file_type == fi_module.RGB48:   # :117
            return imp                                        # :118
        props = fo.decode_description_string(fi)              # :119
        # `:120`, `new ImagePlus(fi.fileName, this)`. ij1's `ImagePlus(String, ImageStack)`
        # reads `getProcessor(1)` inside `setStack` (`ImagePlus.java:846`) and takes the
        # pixel type **and the colour model** off that one processor; ADR 0007's
        # constructor takes a plane source, a type tag and a LUT list, so the read is here
        # instead and the three are passed across. One slice is read, as in ij1.
        ip = self.get_processor(1)                            # ImagePlus.java:846
        # And the type tag that read produced is remembered before the constructor runs,
        # because `ImagePlus.__init__` validates the tag against `planes.dtype` and
        # `VirtualStack.image_type_tag` would otherwise read slice 1 a **second** time to
        # answer it. ij1 reads it once; so does this.
        self._derived_type = ip.image_type
        imp2 = ImagePlus(fi.file_name, self, ip.image_type,   # :120
                         luts=None if ip.palette is None else [ip.palette])
        imp2.set_display_range(*imp.display_range())          # :121
        imp2.file_info = fi                                   # :122
        if imp is not None:                                   # :123
            self.set_bit_depth(imp.bit_depth())               # :124
            imp2.set_calibration(imp.calibration)             # :125
            imp2.set_overlay(imp.overlay)                     # :126
            if fi.info is not None:                           # :127
                imp2.info = fi.info                           # :128
            if props is not None:                             # :129
                channels = get_int(props, "channels")         # :130
                slices = get_int(props, "slices")             # :131
                frames = get_int(props, "frames")             # :132
                if channels * slices * frames == self.n_images:   # :133
                    imp2.set_dimensions(channels, slices, frames)   # :134
                    if get_boolean(props, "hyperstack"):      # :135
                        imp2.open_as_hyperstack = True        # :136
                if channels > 1 and fi.description is not None:    # :138
                    mode = composite_image.COMPOSITE          # :139
                    if "mode=color" in fi.description:        # :140
                        mode = composite_image.COLOR          # :141
                    elif "mode=gray" in fi.description:       # :142
                        mode = composite_image.GRAYSCALE      # :143
                    imp2 = composite_image.new_composite(imp2, mode)   # :144
        imp2 = _run_tiff_postprocessors(imp2, fi)
        imp2.is_virtual = lambda: imp2.planes.is_virtual()
        return imp2                                           # :148

    def validate_n_images(self, fi, bytes_per_image):
        """validateNImages(FileInfo, long), FileInfoVirtualStack.java:151-162.

            File f = new File(fi.getFilePath());
            if (!f.exists()) return fi.nImages;
            long fileLength = f.length();
            for (int i=fi.nImages-1; i>=0; i--) {
                long offset = fi.getOffset() + i*(bytesPerImage+fi.getGap());
                if (offset+bytesPerImage<=fileLength) return i+1;
            }
            return fi.nImages;

        **It walks backwards and returns on the first slice that fits**, so a truncated
        file opens as however many whole images it holds rather than failing — and a file
        that holds none returns `fi.nImages` unchanged, which is the loop falling off its
        end rather than a guard. The *absent* file returns `nImages` too, which is why a
        header claiming seventeen slices over a path that no longer exists still builds a
        seventeen-slice stack whose every `getProcessor` logs a read error.
        """
        if not os.path.exists(fi.file_path()):                # :152-153
            return fi.n_images                                # :154
        file_length = os.path.getsize(fi.file_path())         # :155
        for i in range(fi.n_images - 1, -1, -1):              # :156
            offset = fi.get_offset() + i * (bytes_per_image + fi.get_gap())   # :157
            if offset + bytes_per_image <= file_length:       # :158
                return i + 1                                  # :159
        return fi.n_images                                    # :161

    # -- the VirtualStack half ---------------------------------------------

    def get_processor(self, n: int):
        """getProcessor(int), FileInfoVirtualStack.java:198-236 — **one slice off disk**.

        `translate` first (`:199`), so a hyperstack reordered by
        `HyperStackConverter.reorderVirtualStack` reaches the right record; the bounds test
        is ij1's own `IllegalArgumentException` and not a clamp.

        `:203`'S `// why is this needed?` IS ANSWERABLE AND THE OBVIOUS ANSWER IS WRONG.
        It undoes `decodeDescriptionString`'s write at `:119`, which puts the header's
        `images=` back onto a record — and *"so that one slice is not read as a contiguous
        block"* is the reading that follows, and it is false for fifteen of ij1's sixteen
        file types: `:218`'s `openProcessor` is a cut-down copy of `open` with the
        `nImages>1` branch **removed** (`FileOpener.java:178-223` against `:72-73`), so it
        reads one image whatever the record says. The one arm the statement does defend is
        `:213`'s RGB48, which goes through `openImage()` and therefore through that branch.
        And on a cloned stack `:119`'s target is not in `info` at all (see `open`), so the
        line is a no-op for the commonest file this class opens. Transcribed because it is
        reachable, with its reach measured rather than assumed —
        `tests/test_virtual_stack.py` §5 reads `FileOpener`'s two bodies to say so.

        **A fresh `FileOpener` per slice is required and not a habit**:
        `FileOpener.__init__` copies `fi.width`/`fi.height` and never re-reads them
        (`file_opener.py:311-314`), so one opener reused across records of different
        geometry would reshape every slice to the first one's.

        THE NULL ARM IS A BLANK PROCESSOR AND NOT AN ERROR
        ==================================================
        `:225-235` logs *"Read error or file not found"* and returns an empty processor of
        the stack's declared depth — `getBitDepth()`'s **0** falls through to
        `default: return null`, so a stack nobody called `setBitDepth` on answers null here
        and `getPixels:130` passes the null on. Transcribed with that hole: `None` is what
        a depth-less virtual stack returns, and `open:120` is the statement that makes sure
        a depth has been set by the time any caller can ask.
        """
        from pyfiji.ij1.image_processor import Plane
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1 import image_plus

        n = self.translate(n)                                 # :199
        if n < 1 or n > self.n_images:                        # :200
            raise ValueError(f"Argument out of range: {n}")   # :201
        self.info[n - 1].n_images = 1                         # :203
        fo = FileOpener(self.info[n - 1])                     # :211
        if self.info[n - 1].file_type == fi_module.RGB48:     # :212
            # `:213-216` — `openImage()` then `setSlice(sliceNumber)`. The first statement
            # is `file_opener.RGB48_SENTENCE`'s refusal, which is this port's older gap and
            # not this row's, and the `sliceNumber` the second reads is one of the decoder
            # fields `file_info.py:290-294` leaves out. Reached only by a three-sample
            # 16-bit TIFF.
            imp = fo.open_image()                             # :213
            ip = imp.processor()                              # :216
        else:
            pixels, cm = fo.open_processor()                  # :218
            ip = None if pixels is None else Plane(
                pixels, image_plus.type_for_dtype(pixels.dtype),
                palette=cm)
        if ip is not None:                                    # :220
            if self.c_table is not None:                      # :221
                ip = ip.like(ip.pixels, c_table=self.c_table)  # :222
            # `:223`'s `ip.setSliceNumber(n)` has no reader in this port —
            # `image_stack.Stack.get_processor` records the same omission for its own copy
            # of that statement, and the one ij1 reader is the RGB48 arm above.
            return ip                                         # :224
        IJ.log(f"Read error or file not found ({n}): "        # :227
               f"{self.info[n - 1].directory}{self.info[n - 1].file_name}")
        depth = self.get_bit_depth()                          # :228
        if depth == 0:                                        # :233
            return None
        w, h = self.get_width(), self.get_height()            # :226
        image_type = TYPE_FOR_BIT_DEPTH[depth]
        return Plane(np.zeros((h, w), dtype=image_plus.DTYPE[image_type]),
                     image_type)                              # :229-232

    def delete_slice(self, n: int) -> None:
        """deleteSlice, FileInfoVirtualStack.java:184-193.

        **The bounds test comes before the emptiness test**, so `deleteSlice(1)` on a stack
        whose `nImages` is 0 raises rather than returning at `:188` — the guard that looks
        like it protects the shift is unreachable through the only door that could need it.
        """
        if n < 1 or n > self.n_images:                        # :186
            raise ValueError(f"Argument out of range: {n}")   # :187
        if self.n_images < 1:                                 # :188
            return
        for i in range(n, self.n_images):                     # :189-190
            self.info[i - 1] = self.info[i]
        self.info[self.n_images - 1] = None                   # :191
        self.n_images -= 1                                    # :192

    def size(self) -> int:
        """size, FileInfoVirtualStack.java:239-241."""
        return self.get_size()                                # :240

    def get_size(self) -> int:
        """getSize, FileInfoVirtualStack.java:243-245 — `nImages`, not `info.length`.

        The two differ after `deleteSlice`, which decrements the count and leaves the array
        at its old length with a `None` on the end.
        """
        return self.n_images                                  # :244

    def get_slice_label(self, n: int):
        """getSliceLabel, FileInfoVirtualStack.java:248-255 — `info[0]`'s labels, all of them.

        **One array on record zero**, not one label per record: `fi.sliceLabels` is the
        private-tag `Labels` block, which `opener.read_header` reads off the file's own
        metadata and `get_tiff_info` hangs on the first `FileInfo` alone. `:251`'s length
        test is what makes a mismatched block silent rather than an index error, and it is
        why the committed cell's `img.labels` is the digest of a single `None`: a one-page
        TIFF written by this port carries no `Labels` tag at all.
        """
        if n < 1 or n > self.n_images:                        # :249
            raise ValueError(f"Argument out of range: {n}")   # :250
        labels = self.info[0].slice_labels                    # :251
        if not labels or len(labels) != self.n_images:
            return None                                       # :252
        return labels[n - 1]                                  # :254

    def get_width(self) -> int:
        """getWidth, FileInfoVirtualStack.java:257-259."""
        return self.info[0].width                             # :258

    def get_height(self) -> int:
        """getHeight, FileInfoVirtualStack.java:261-263."""
        return self.info[0].height                            # :262

    def add_image(self, file_info) -> None:
        """addImage(FileInfo), FileInfoVirtualStack.java:265-276 — `synchronized`, and growing.

        ij1 allocates 250 slots on first use and doubles when full; a Python list does both
        by itself, so what survives is the **order** — the record is appended and `nImages`
        is the index of the last one.

        **Its two callers in the 1.54p tree are `FolderOpener.java:536` and `:544`**, both
        inside `openAsFileInfoStack`, which is the arm `folder_opener.run` refuses. Measured
        rather than asserted: the obvious guess is `Opener.openTiffStack`'s virtual arm and
        `grep -rn "addImage(" ij/` says otherwise. It is transcribed because `getSize` and
        `deleteSlice` are written against a list this method is the only way to extend, so
        omitting it would leave those two describing a shape nothing can produce.
        """
        self.n_images += 1                                    # :267
        if self.info is None:                                 # :268
            self.info = []                                    # :269
        self.info.append(file_info)                           # :275

    def get_directory(self):
        """getDirectory, FileInfoVirtualStack.java:278-284 — **no `addSeparator`**.

        The override drops the `IJ.addSeparator` its superclass applies (`:293`), because
        `fi.directory` already carries one: `TiffDecoder`'s constructor puts it there
        (`TiffDecoder.java:82`) and `opener.get_tiff_info` does the same.
        """
        if self.info:                                         # :280
            return self.info[0].directory                     # :281
        return None                                           # :283

    def get_file_name(self, n: int):
        """getFileName, FileInfoVirtualStack.java:286-292 — `None` out of range, not a raise.

        The one method of this class that answers an illegal `n` with a value;
        `getProcessor`, `getSliceLabel` and `deleteSlice` all throw. ij1's own asymmetry.
        """
        index = n - 1                                         # :288
        if index >= 0 and self.info and len(self.info) > index:   # :289
            return self.info[index].file_name                 # :290
        return None                                           # :292


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: `IJ_Props.txt`'s `import10`, with no trailing space. The one label this class answers,
#: and it **runs** as of [#581](https://github.com/aseeber/PyFiji/issues/581) — the value
#: is the argument `Executer` passes to `run`, which this row's is empty for, because
#: `:60`'s `new OpenDialog("Open TIFF", arg)` treats `""` and a path alike.
#:
#: `MENU_GAPS` is **gone rather than emptied**, which is `stack_writer.py:462`'s
#: precedent read the same way: this class had one entry and it left.
MENU_ROWS = {
    "TIFF Virtual Stack...": "",                              # IJ_Props.txt import10
}
MENU_COMMAND = FileInfoVirtualStack
