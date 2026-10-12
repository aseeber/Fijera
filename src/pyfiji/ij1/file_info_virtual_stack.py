"""TRANSCRIPTION — ij/plugin/FileInfoVirtualStack.java, `File > Import > TIFF Virtual Stack...`.

296 lines, one row, and `extends VirtualStack` — so most of the file is the stack's
interface (`getProcessor` at `:198-247`, `getSize`, `getSliceLabel`, `deleteSlice`,
`getWidth`/`getHeight`). The row is `run`'s ten lines (`:59-71`), and they call two other
classes: `ij.io.TiffDecoder` to read the header and `ij.io.FileOpener` to make the image.

**Every line number in this module was three short until
[#510](https://github.com/aseeber/PyFiji/issues/510)** — `init` cited as `:70-91` where
1.54p has it at `:73-95`, the `.zip` guard as `:71-73` where it is `:74-77`, and the refusal
as `:76` where the `TiffDecoder` is at `:78`. Corrected here against the committed source
(`build/ij1src/ImageJ-1.54p`) rather than carried, because a citation that does not resolve
is worse than none: `:76` in 1.54p is the `return` *inside* the guard this module
transcribes, so the old comment pointed at a statement the code beside it had already
written.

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

TWO CLASSES STOOD BETWEEN THIS ROW AND THAT IMAGE AND NOW ONE DOES
==================================================================
    TiffDecoder td = new TiffDecoder(dir, name);   :78
    info = td.getTiffInfo();                       :82
    ...
    FileOpener fo = new FileOpener(info[0]);       :115
    ImagePlus imp = fo.openImage();                :116

**`ij.io.FileOpener` was the named gap from #331 to
[#510](https://github.com/aseeber/PyFiji/issues/510), and building it moved the name
*upwards*.** `ij1/file_opener.py` is that class now, so `:115-116` would run; the walk stops
forty lines above it, where it always stopped, and the paragraph below this one has said so
since the day the row was filed — *"the refusal is placed at `:76` because that is where the
walk stops, and it names what is forty lines below it"*. #502's rule is that a refusal
sentence is evidence about the sentence, and this one carried its own correction for four
tickets.

**`TiffDecoder`'s *IFD walk* is still a route and not a debt, and the mechanism is not that
walk.** ADR 0012 decided the seam — *tifffile supplies the structure and the tags; `ij1/`
transcribes what ij1 does with them* — and named `TiffDecoder`'s 881 lines of tag parsing as
the half deliberately not reproduced. `opener.read_header` is that half, built and measured.
What `getTiffInfo` owes on top of it is the **array**: one `FileInfo` per IFD, carrying the
offset, the file type and the geometry `ij.io.FileOpener` reads — and
`ij1/file_info.py:290-294` is the list of decoder fields this port leaves out on purpose,
which is the same ruling seen from the other end. So the mechanism below is a transport, and
naming it does not reopen ADR 0012.

**WHAT BUILDING THE TRANSPORT WOULD BUY, MEASURED RATHER THAN GUESSED
([#556](https://github.com/aseeber/PyFiji/issues/556)).** That ticket batched this name with
three others as a *small door* and asked each of the four what it would free. This one would
free **no row**, and the arithmetic is short enough to write down: `tifffile` already yields
one `page` per IFD and `opener.read_header` already turns a page into everything
`FileOpener.setCalibration` reads, so what is owed is five fields per page — `offset`,
`width`, `height`, `gap`, `nImages` — plus the two null returns and `TiffDecoder.java:833-834`'s
`nImages>1` short-circuit, which is what makes an ij1-written stack come back as **one**
record rather than N and is exactly the branch `open()`'s clone loop at `:101-112` exists to
undo. Call it forty statements. And then `open()` reaches `:120`, and the row refuses again
one mechanism further down.

So this entry is a **door onto another door**, which is the shape the other three in that
batch did not have: `ImagePlus.getRawStatistics` and `ImageProcessor.gamma` each had their
row running the moment they landed, and `IJ.setAutoThreshold` is not a door at all. Writing
forty statements to move a refusal from `:78` to `:120` is #549's ruling read the way it is
meant to be — *build what frees a row* — and the measurement is kept here so the next ticket
to reach this name starts from a price rather than from an impression.

**What is behind it at `:120` is `ij.VirtualStack`**, and that is said here rather than
inside the refusal because the row stops above it and a sentence may name only one mechanism
(`thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule). `open()`'s own return is
`new ImagePlus(fi.fileName, this)` over this class's `VirtualStack` half, which
`import_dialog.VIRTUAL_SENTENCE`, `ij1/list_virtual_stack.py:44-49` and
`ij1/folder_opener.py`'s `Use virtual stack` arm all already wait on. So this row has two
absences in front of it and the queue counts the first; `raw.py`'s docstring and
`docs/wayfinder/import-rows.md` §4 are the reading.

**The stack itself is not the gap either, and that is worth saying.** ADR 0007's
`image_plus.FilePlanes` exists — paths, a shape, a dtype and a reader — and `:120`'s
`new ImagePlus(fi.fileName, this)` is exactly what it is for. `folder_opener.run` says the
same thing about its own `Use virtual stack` arm: the seam is here and nothing routes to it
yet.

WHAT IS TRANSCRIBED
===================
`init`'s `.zip` guard (`:74-77`), because it is a reachable branch with a message of its
own and needs nothing PyFiji lacks, and the two `IJ.error` bodies. The Bio-Formats fallback
at `:83-88` — an `IOException` from the decoder falls through to `IJ.open(dir+name)`, which
on the team's install is `loci.plugins`' door — is named and not transcribed: `NotIj1` is
what that path is, and ADR 0018 §2 is why a row does not refuse in another project's name.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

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

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the ruling
#: about `TiffDecoder` and about `FilePlanes` is in this module's docstring and never inside
#: the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule — and it is the
#: rule that decides which of this row's **two** absences the queue counts: the stack at
#: `:120` is behind the decoder at `:78`, so the sentence names the one the walk reaches.
NOT_TRANSCRIBED_SENTENCE = (
    "TiffDecoder.getTiffInfo, which FileInfoVirtualStack.init calls at :78-82 for the "
    "FileInfo[] this class then indexes -- one FileInfo per IFD, carrying the offset, the "
    "file type and the geometry ij.io.FileOpener reads. ADR 0012 gave the IFD walk itself "
    "to tifffile and opener.read_header is that half, so what is owed here is the array "
    "and not 881 lines of tag parsing, and ij1/file_info.py:290-294 names the six "
    "decoder fields this port leaves out on purpose. The class below it is built as of "
    "#510 and :115-116 would run")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def is_zip(name):
    """`name.endsWith(".zip")`, FileInfoVirtualStack.java:74.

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

    Only the `PlugIn` half is here. The three non-default constructors (`:19-42`) take a
    `FileInfo` or an array of them and are `ImportDialog`'s virtual arm and `Opener`'s —
    `ImportDialog.java:212` is one of them — and they are a **different** absence from the
    one `run` refuses: `import_dialog.VIRTUAL_SENTENCE` is theirs, because a caller arriving
    with a `FileInfo` in hand has already had the decoding done for it.
    """

    def __init__(self):
        self.info = None                                      # :13
        self.n_images = 0                                     # :14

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
        either side. The dialog is built; `init` is where this stops.
        """
        _refuse()                                             # :78

    def init(self, directory, name):
        """init(String, String), FileInfoVirtualStack.java:73-95 — the `.zip` guard, then the
        decoder.

        The guard is transcribed because it is reachable and complete: a `.zip` name gets
        `IJ.error` and `info` stays null, so the row ends with a message and no window. What
        follows it is the decoder, and the module docstring is the ruling on that.
        """
        from pyfiji.ij1.ij import IJ

        if is_zip(name):                                      # :74
            IJ.error(ERROR_TITLE, ZIP_UNSUPPORTED)            # :75
            return                                            # :76
        _refuse()                                             # :78


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import10` has
#: none.
MENU_GAPS = {
    "TIFF Virtual Stack...": NOT_TRANSCRIBED_SENTENCE,        # IJ_Props.txt import10
}
