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

WHERE IT STOPS, AND WHY THE DIALOG IS NOT THE GAP
=================================================
`ImportDialog.openImage` (`ImportDialog.java:192-231`) has three arms — a folder, a virtual
stack, and one file — and the reference's own arm is the third, four statements in:

    FileOpener fo = new FileOpener(fi);        ImportDialog.java:214
    ImagePlus imp = fo.openImage();            ImportDialog.java:215

**`ij.io.FileOpener` is the gap and it is already named.** `ij1/opener.py` is
`ij.io.Opener` plus *the header half* of `FileOpener` — `setCalibration` and
`decodeDescriptionString`, which ADR 0012's seam kept — and the half that turns a `FileInfo`
into pixels through `ij.io.ImageReader` is not here. `File ▸ Revert` names the same class
(`commands.NOT_TRANSCRIBED['revert']`), which is why this row costs no new vocabulary.

**The dialog in front of it is not a second gap, and that is measured rather than assumed.**
Every widget `showDialog` builds (`ImportDialog.java:73-113`) exists in
`ij1/generic_dialog.py`: `add_choice`, five `add_numeric_field`s, four `add_checkbox`es and
`add_help`. Every field it fills is a field of `ij1/file_info.FileInfo`, which is
transcribed at both ends ([#89](https://github.com/aseeber/PyFiji/issues/89)). So the form
and the object it fills are both here and only the reader under them is missing — which is
why the refusal is placed at `run`'s second statement and names what is two calls below it.
`docs/wayfinder/import-rows.md` §4 is the reading.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `ImportDialog`'s shipped defaults, `ImportDialog.java:31-36` — the values the committed
#: cell's 512×512 8-bit plane came out of. Every one is a `Prefs.getInt` with the literal
#: below as its fallback, so a preferences file that has been through the dialog once
#: answers differently: `raw.type`, `raw.width`, `raw.height`, `raw.offset`, `raw.n`,
#: `raw.gap`. Declared for `thread_lister.WINDOW_TITLE`'s reason — a later reader finding
#: them absent could not tell a reading from an oversight.
DEFAULT_TYPE_INDEX = 0                                        # "8-bit", :56-58
DEFAULT_WIDTH = 512                                           # :32
DEFAULT_HEIGHT = 512                                          # :33
DEFAULT_OFFSET = 0                                            # :34
DEFAULT_N_IMAGES = 1                                          # :35
DEFAULT_GAP = 0                                               # :36

#: `ImportDialog.types`, `:56-58` — the fourteen `Image type:` choices, in the order the
#: `Choice` shows them, because `choiceSelection` is an *index* into this list and
#: `raw.type` stores that index.
TYPES = (
    "8-bit", "16-bit Signed", "16-bit Unsigned", "32-bit Signed", "32-bit Unsigned",
    "32-bit Real", "64-bit Real", "24-bit RGB", "24-bit RGB Planar", "24-bit BGR",
    "24-bit Integer", "32-bit ARGB", "32-bit ABGR", "1-bit Bitmap",
)

#: `OpenDialog("Open Raw...", arg)`, `Raw.java:14` — the title, which is also the macro key
#: `OpenDialog` looks for before it falls back to `path=`.
DIALOG_TITLE = "Open Raw..."

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the reading
#: about the dialog and the `FileInfo` is in this module's docstring and never inside the
#: refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.io.FileOpener, which Raw.run:19-20 reaches through ImportDialog.openImage and "
    "which constructs the image at ImportDialog.java:214-215 -- the half of that class "
    "that turns a FileInfo into pixels through ij.io.ImageReader, where ij1/opener.py has "
    "its header half (setCalibration and decodeDescriptionString) and ADR 0012's seam left "
    "the rest to tifffile for TIFFs only; the dialog in front of it and the FileInfo it "
    "fills are both built")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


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

        The dialog is built (`ij1/open_dialog.py`), so this method's own four lines are all
        transcribable; what is not is the class its fifth line constructs. The refusal is
        here rather than in an `import_dialog.py` that stops one statement in, because a
        module whose every method refuses is a file that says only what this sentence says.
        """
        _refuse()                                             # :19-20


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import02` has
#: none.
MENU_GAPS = {
    "Raw...": NOT_TRANSCRIBED_SENTENCE,                       # IJ_Props.txt import02
}
