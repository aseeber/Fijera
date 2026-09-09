"""TRANSCRIPTION — ij/plugin/FileInfoVirtualStack.java, `File > Import > TIFF Virtual Stack...`.

296 lines, one row, and `extends VirtualStack` — so most of the file is the stack's
interface (`getProcessor` at `:141-190`, `getSize`, `getSliceLabel`, `deleteSlice`,
`getWidth`/`getHeight`). The row is `run`'s ten lines (`:58-68`), and they call two other
classes: `ij.io.TiffDecoder` to read the header and `ij.io.FileOpener` to make the image.

WHAT THE COMMITTED CELL DID
===========================
`docs/wayfinder/command-effects.tsv:57`, both specimens identical:

    outcome=OK   nimg=2>3   front=s.tif>o.tif
    img.w=8  img.h=8  img.bd=8  img.n=1  img.dmin=0  img.dmax=255
    img.px=39a3c4c7   img.fi=<tmp>/o.tif|-

The reference's `path=<tmp>/o.tif` is a real TIFF here — the one file in this submenu's
sweep that is in the format its row imports — so the cell is an **8×8 single-plane read**,
and the digest is of the ramp `command_effects.js:1975-1977` writes. A one-plane virtual
stack, which is the smallest thing this class can produce.

TWO CLASSES STAND BETWEEN THIS ROW AND THAT IMAGE, AND ONLY ONE OF THEM IS A GAP
================================================================================
    TiffDecoder td = new TiffDecoder(dir, name);   :76
    info = td.getTiffInfo();                       :80
    ...
    FileOpener fo = new FileOpener(info[0]);       :115
    ImagePlus imp = fo.openImage();                :116

**`TiffDecoder` is a route and not a debt.** ADR 0012 decided the seam — *tifffile supplies
the structure and the tags; `ij1/` transcribes what ij1 does with them* — and named
`TiffDecoder`'s 881 lines of IFD walking as the half deliberately not reproduced. So a
mechanism called `ij.io.TiffDecoder` would declare a debt this project ruled it does not
owe; what this row would need is that ruling applied a second time, to produce a
`FileInfo[]` where `opener.TiffHeader` is what tifffile's pages already give.

**`ij.io.FileOpener` is the gap**, and it is the same one `File ▸ Import ▸ Raw...` reaches
through `ImportDialog` and `File ▸ Revert` reaches through `ImagePlus.revertToSaved`:
`ij1/opener.py` has that class's *header* half and not the half that turns a `FileInfo` into
pixels. `raw.py`'s docstring and `docs/wayfinder/import-rows.md` §4 are the reading; the
refusal is placed at `:76` because that is where the walk stops, and it names what is
forty lines below it because that is what a click is waiting for.

**The stack itself is not the gap either, and that is worth saying.** ADR 0007's
`image_plus.FilePlanes` exists — paths, a shape, a dtype and a reader — and `:120`'s
`new ImagePlus(fi.fileName, this)` is exactly what it is for. `folder_opener.run` says the
same thing about its own `Use virtual stack` arm: the seam is here and nothing routes to it
yet.

WHAT IS TRANSCRIBED
===================
`init`'s `.zip` guard (`:71-74`), because it is a reachable branch with a message of its
own and needs nothing PyFiji lacks, and the two `IJ.error` bodies. The Bio-Formats fallback
at `:81-86` — an `IOException` from the decoder falls through to `IJ.open(dir+name)`, which
on the team's install is `loci.plugins`' door — is named and not transcribed: `NotIj1` is
what that path is, and ADR 0018 §2 is why a row does not refuse in another project's name.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `IJ.error`'s title on both of this class's messages, `:72` and `:88`. Not the row's label
#: and not the class's name — ij1 says `Virtual Stack` here and `Stack From List` in the
#: sibling class, both shorter than the menu row they came from.
ERROR_TITLE = "Virtual Stack"

#: `:72`'s body. Reached by a path ending `.zip`, which `OpenDialog` will hand over
#: perfectly happily — the guard is a **string test on the name**, not a sniff.
ZIP_UNSUPPORTED = "ZIP compressed stacks not supported"

#: `:88`'s body, for a decoder that answered an empty array rather than throwing.
NOT_A_TIFF_STACK = "This does not appear to be a TIFF stack"

#: `OpenDialog("Open TIFF", arg)`, `:59` — the title, which is also the macro key
#: `OpenDialog` looks for before it falls back to `path=`. `openVirtual` (`:43-56`) opens a
#: dialog with the same title from a static entry point no menu row uses.
DIALOG_TITLE = "Open TIFF"

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the ruling
#: about `TiffDecoder` and about `FilePlanes` is in this module's docstring and never inside
#: the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.io.FileOpener, which FileInfoVirtualStack.open constructs at :115-116 over the "
    "first FileInfo of the header -- the half of that class that turns a FileInfo into "
    "pixels through ij.io.ImageReader, where ij1/opener.py has its header half. The walk "
    "stops one class earlier, at :76's TiffDecoder, and that one is a route rather than a "
    "debt: ADR 0012 gave the IFD walk to tifffile, so what is owed there is a FileInfo[] "
    "off opener.TiffHeader and not 881 lines")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def is_zip(name):
    """`name.endsWith(".zip")`, FileInfoVirtualStack.java:71.

    A function so the guard has one seam a test can drive, and because the test is the
    **name** and not the bytes: a ZIP renamed `.tif` passes it and reaches the decoder,
    where a TIFF renamed `.zip` is refused unopened. That asymmetry is ij1's, and it is the
    opposite way round from `Opener.getFileType`'s sniff, which reads the first bytes
    (`opener.get_file_type`).
    """
    return name.endswith(".zip")


class FileInfoVirtualStack:
    """FileInfoVirtualStack, FileInfoVirtualStack.java:12-296. `PlugIn` **and**
    `VirtualStack`.

    Only the `PlugIn` half is here. The three non-default constructors (`:19-40`) take a
    `FileInfo` or an array of them and are `ImportDialog`'s virtual arm and `Opener`'s —
    `ImportDialog.java:212` is one of them — so they are the same absence `run` refuses and
    not a second one.
    """

    def __init__(self):
        self.info = None                                      # :13
        self.n_images = 0                                     # :14

    def run(self, arg):
        """run(String), FileInfoVirtualStack.java:58-68.

            OpenDialog od = new OpenDialog("Open TIFF", arg);
            String name = od.getFileName();
            String dir = od.getDirectory();
            if (name==null) return;
            init(dir, name);
            if (info==null) return;
            ImagePlus imp = open();
            if (imp!=null) imp.show();

        **`getDirectory` is read before the null test on the name** (`:60-62`), which is the
        opposite order to `Raw.run` and `ListVirtualStack.run` and makes no difference on
        either side. The dialog is built; `init` is where this stops.
        """
        _refuse()                                             # :76

    def init(self, directory, name):
        """init(String, String), FileInfoVirtualStack.java:70-91 — the `.zip` guard, then the
        decoder.

        The guard is transcribed because it is reachable and complete: a `.zip` name gets
        `IJ.error` and `info` stays null, so the row ends with a message and no window. What
        follows it is the decoder, and the module docstring is the ruling on that.
        """
        from pyfiji.ij1.ij import IJ

        if is_zip(name):                                      # :71
            IJ.error(ERROR_TITLE, ZIP_UNSUPPORTED)            # :72
            return                                            # :73
        _refuse()                                             # :76


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import10` has
#: none.
MENU_GAPS = {
    "TIFF Virtual Stack...": NOT_TRANSCRIBED_SENTENCE,        # IJ_Props.txt import10
}
