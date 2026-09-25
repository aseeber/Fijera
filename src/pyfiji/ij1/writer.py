"""TRANSCRIPTION — ij/plugin/filter/Writer.java, eleven `File ▸ Save As` rows in 24 lines.

The class is marked `@deprecated` and `Obsolete` in its own Javadoc and it still backs
eleven of the twenty-nine rows of `File ▸ Save As`: `IJ_Props.txt`'s `save01`..`save06`
and `save09`..`save13` are all `ij.plugin.filter.Writer` at a format argument, and
`run(ImageProcessor)` is an eleven-arm `arg.equals` chain onto `FileSaver`.

**ELEVEN ROWS, ONE GAP, AND IT IS NOT THE ONE THE REFUSALS USED TO NAME.**
[#449](https://github.com/aseeber/PyFiji/issues/449) is the ticket for the ten rows that
are not `Tiff...`, and what it found is that they are not ten tickets. Every one of
`FileSaver`'s eleven no-argument arms opens with `getPath` (`FileSaver.java:71-81`), which
is `new SaveDialog(...)`, so the class a click would eventually need —
`ij.plugin.GifWriter`, `ij.plugin.PNM_Writer`, `java.util.zip.ZipOutputStream` — is one
statement past a chooser PyFiji does not have and is never reached at all. Until #449 this
port's ten arms raised *"needs ij.plugin.GifWriter"*, which is ADR 0018 §3's defect exactly:
a refusal naming the wrong gap sends a reader somewhere the click does not go.

**Two of the eleven answer before they ask, and that is the evidence rather than a
footnote.** `saveAsFits()` tests `okForFits` at `:455` and `saveAsLut()` tests
`getType()==COLOR_RGB` at `:612`, both above their `getPath`. So on an RGB image those two
rows give ij1's complete answer — a message and `false` — with no dialog in it, and PyFiji
gives the same one. `docs/wayfinder/writer-reference.tsv`'s `asks` group is 66 cells of
*does this arm reach the chooser*, and exactly two of them say no: the split is one column
of one submenu, and it is what makes *"the gap is the dialog"* a measurement instead of a
reading.

SO ALL ELEVEN ROWS ARE `NeedsMechanism` ON `ij.io.SaveDialog`
=============================================================
`Tiff...` has been since #106, on `executer.MECHANISM_GAPS`' own discipline: a label lands
there when its ij1 class exists, so `NotBuilt`'s *"ij1 answers this row with
ij.plugin.filter.Writer"* would send a user looking for something already open in front of
them. The other ten are the same row with a different argument, and #449 registers them the
same way.

**The mechanism queue over-counts by ten, knowingly.** One label there is one label that
runs the day the mechanism lands, and these ten will not: a chooser hands them a path and
the path arm then refuses by the writer's name. `tools/command_survey.py`'s
`report_mechanism_queue` already says that is what the number means and cites
`PlugInFilterRunner` — 105 rows gated, **one** row turned green. The alternative was to name
the writer instead, which is false about the click; naming the nearer gap and saying so is
what ADR 0018 §3 asks for. The sentences below carry the deeper class so the reader gets
both without the queue having to.

WHY THE ARMS ARE ALL TRANSCRIBED AND NOT ONLY REGISTERED
========================================================
A `MENU_GAPS` entry answers a **click**. `IJ.run("Gif...")` and a direct
`FileSaver(imp).save_as_gif()` go through `Writer.run` and reach `ij1/file_saver.py`
instead, which is why the correction had to be made in two places to be made at all: the
row door says these sentences and the class door raises `get_path`'s, and both now name
`ij.io.SaveDialog`. `Converter`'s precedent stands for what is left — the *path* arms keep
a refusal naming the method, so `save_as_gif("/tmp/x.gif")` still says
`ij.plugin.GifWriter` and does not fall off the end of the chain, which is what ij1's own
`run` does for an unrecognised argument, silently and with no file written.
"""
from __future__ import annotations

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.file_saver import FileSaver

#: `Writer.setup`'s return value, `PlugInFilter.DOES_ALL+NO_CHANGES` (`Writer.java:17`)
#: — **159**, and it read 63 until #87.
#:
#: This line said `NO_CHANGES = 0x20` and its test asserted the sum as `0x3F`. The value
#: is 128 (`PlugInFilter.java:57`); #89 transcribed the bit's *position in the list*
#: rather than its value. Nothing read it, because `PlugInFilterRunner` is the only
#: consumer of a setup flag and this row is waiting on exactly that mechanism — so the
#: error was invisible until #87 needed the same table for `GaussianBlur`.
#: `plugin_filter` is now the one place the twenty bits are written down.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES

#: `Writer.run`'s chain, `:21-42`, in ij1's order — argument to `FileSaver` method. The
#: order is not alphabetical and not `IJ_Props.txt`'s; it is the source's, kept so a
#: citation resolves and so the one built arm stays first as it is there.
ARGUMENTS = {
    "tiff": "save_as_tiff",
    "gif": "save_as_gif",
    "jpeg": "save_as_jpeg",
    "text": "save_as_text",
    "lut": "save_as_lut",
    "raw": "save_as_raw",
    "zip": "save_as_zip",
    "bmp": "save_as_bmp",
    "png": "save_as_png",
    "pgm": "save_as_pgm",
    "fits": "save_as_fits",
}

#: `argument -> the label ij1's command table draws for it`, in `IJ_Props.txt` order:
#: `save01`..`save06` then `save09`..`save13`. `save07` and `save08` are the two rows of
#: this submenu that are **not** this class — `ij.plugin.StackWriter` and
#: `ij.plugin.filter.AVI_Writer`, both with trailing spaces of their own — which is why
#: this table is keyed by argument and not sliced out of the props file by prefix.
LABELS = {
    "tiff": "Tiff...",                                             # save01
    "gif": "Gif...",                                               # save02
    "jpeg": "Jpeg...",                                             # save03
    "text": "Text Image...",                                       # save04
    "zip": "ZIP...",                                               # save05
    "raw": "Raw Data...",                                          # save06
    "bmp": "BMP...",                                               # save09
    "png": "PNG...",                                               # save10
    "pgm": "PGM...",                                               # save11
    "fits": "FITS...",                                             # save12
    "lut": "LUT...",                                               # save13
}

#: `argument -> (the ij1 method, the no-argument arm's span in FileSaver.java, what lies one
#: statement past the chooser)`.
#:
#: **The method name is written and not derived**, though `"saveAs" + arg.capitalize()`
#: happens to give all eleven: a transform that works on today's eleven arguments is a
#: transform nobody checks, and `test_writer.py` greps the pinned tree for each name at each
#: span instead. `file_saver._OTHER_FORMATS` spells its own for the same reason.
#:
#: **`tiff`'s third element is `None`, and that is the one asymmetry in this table.** Its gap
#: is **one** deep — `ij.io.TiffEncoder` is here and has been since #89 — so `File ▸ Save As ▸
#: Tiff...` really does work the day the chooser lands, and a tail naming what lies beyond
#: would be naming something that is not missing. The other ten are two deep and the tail is
#: how a reader learns that before the mechanism queue's number misleads them.
#:
#: It has a second consequence one tool over, and it is the reason to encode the difference
#: rather than to give all eleven a sentence for tidiness. `claim_audit.live_mechanisms`
#: splits a mechanism value on its last dot **only when the value has no space in it**, so a
#: bare class name is exempt in both spellings — `ij.io.SaveDialog` and `SaveDialog`, which is
#: what `file_saver.py`'s prose says. `Tiff...` has been the last value of that shape in the
#: whole table since #147 made the other twenty sentences, and giving it one would leave that
#: branch matching nothing at all. `tests/test_claim_audit.py` calls it the control.
#:
#: The third element is otherwise a noun phrase and never a bare class name, because
#: three of the eleven are not classes: the TIFF arm's next step is an encoder this port
#: **has**, the zip arm's is a JDK stream, and the raw arm's is a header-less write through
#: a writer that exists. Read by `NOT_TRANSCRIBED` below, and by nothing else — the *path*
#: arms' own refusals live in `file_saver._OTHER_FORMATS`, which is where a caller passing
#: a path meets them.
DIALOG_ARMS = {
    "tiff": ("saveAsTiff", ":86-94", None),
    "gif": ("saveAsGif", ":349-355", "its call into ij.plugin.GifWriter"),
    "jpeg": ("saveAsJpeg", ":375-382", "its call into ij.plugin.JpegWriter"),
    "text": ("saveAsText", ":576-581", "its call into ij.io.TextEncoder"),
    "lut": ("saveAsLut", ":611-620", "its 768-byte write through ij.io.ImageWriter"),
    "raw": ("saveAsRaw", ":481-489", "its header-less write through ij.io.ImageWriter"),
    "zip": ("saveAsZip", ":286-292", "its wrap in a java.util.zip.ZipOutputStream"),
    "bmp": ("saveAsBmp", ":397-403", "its call into ij.plugin.BMP_Writer"),
    "png": ("saveAsPng", ":437-443", "its call into ij.plugin.PNG_Writer"),
    "pgm": ("saveAsPgm", ":417-424", "its call into ij.plugin.PNM_Writer"),
    "fits": ("saveAsFits", ":454-461", "its call into ij.plugin.FITS_Writer"),
}

#: `argument -> the mechanism that arm stops on`, one sentence per arm, derived so that
#: eleven rows and eleven sentences cannot drift — `batch_processor.MENU_GAPS`' arrangement
#: with the table one level further out.
#:
#: **Phrased as the chooser and never as this class**, which is the rule
#: `analyzer.NOT_TRANSCRIBED` states and which matters more here than usual: the class is
#: transcribed in full, all eleven arms of it, so a sentence naming `ij.plugin.filter.Writer`
#: would send a reader to a file with nothing missing in it.
#:
#: Every value names `ij.io.SaveDialog` first — that is what `command_survey.MECHANISM_NAMES`
#: matches on, and a sentence that buried it would drop the row out of the mechanism queue
#: silently — and ten of the eleven end in what the chooser is standing in front of, so a
#: reader who came for the second gap does not have to open this file to find it. The
#: eleventh is `tiff`, whose gap is one deep; `DIALOG_ARMS` says why it stays a bare name.
NOT_TRANSCRIBED = {
    arg: ("ij.io.SaveDialog" if beyond is None else
          f"ij.io.SaveDialog, which FileSaver.{method} (FileSaver.java{span}) reaches "
          f"through getPath at :73 before {beyond}")
    for arg, (method, span, beyond) in DIALOG_ARMS.items()
}


class Writer:
    """`Writer implements PlugInFilter` — `setup` then `run(ip)`."""

    def __init__(self, arg=""):
        self.arg = arg
        self.imp = None

    def setup(self, arg, imp):
        """Writer.setup, Writer.java:14-18 — stores both and returns the flags.

        **`arg` overwrites the constructor's**, which is ij1's shape: `PlugInFilterRunner`
        passes the command table's argument here rather than to a constructor, so a filter
        instantiated with one argument and set up with another uses the second.
        """
        self.arg = arg
        self.imp = imp
        return SETUP_FLAGS

    def run(self, ip=None):
        """Writer.run, Writer.java:20-43 — the eleven-arm chain.

        `ip` is ignored, exactly as ij1 ignores it: the filter's whole job is to call a
        `FileSaver` method on `imp`, and `NO_CHANGES` is why the runner hands it a
        processor it will not touch.

        **An unrecognised argument does nothing at all** — no `else`, no error, no file.
        Reproduced rather than raised, because that silence is the behaviour a macro
        calling `run("Tiff...", "wrongarg")` gets, and `executer` registers only the one
        argument any menu row supplies.

        Nine of the eleven arms below raise from `FileSaver.get_path`; the other two can
        **return** — `fits` and `lut` on an RGB image answer before the chooser — so this
        method has a value to hand back and ij1's `void` return is why nothing reads it.
        """
        method = ARGUMENTS.get(self.arg)
        if method is None:                                         # no `else` at `:42`
            return
        getattr(FileSaver(self.imp), method)()

#: **All eleven rows of `File ▸ Save As` that this class backs**, `label -> mechanism`.
#: `Tiff...` alone was here from #106 to #449; the other ten joined it when the arms behind
#: them were transcribed and the gap they meet turned out to be the one it already named.
#:
#: No `MENU_COMMAND` and no `MENU_ROWS`: not one of the eleven runs, so there is nothing for
#: `BUILT_LABELS` to be a subset of. `executer.register_menu_rows` is what puts these on
#: screen, so a gap can only ever answer a label ij1's command table has — and the two rows
#: of this submenu that are **not** this class, `Image Sequence... ` and `AVI... `, are
#: `stack_writer`'s and `avi_writer`'s.
#:
#: **`AVI... ` was attributed to `avi_reader` here until
#: [#410](https://github.com/aseeber/PyFiji/issues/410), and it names the same chooser these
#: eleven do.** The mistake was one letter of a class name and it was not harmless: the
#: reader's row is `File ▸ Import ▸ AVI...` with no trailing space, its gap is
#: `IJ.getDirectory("downloads")`, and *"name different mechanisms entirely"* was true of the
#: reader and false of the writer. So this submenu is **twelve** rows behind `ij.io.SaveDialog`
#: rather than eleven, and the sentence that undercounted it was the one asserting the
#: opposite.
MENU_GAPS = {LABELS[arg]: NOT_TRANSCRIBED[arg] for arg in ARGUMENTS}
