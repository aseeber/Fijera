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

#: `argument -> (the encoder that arm stops on, the path arm's span in FileSaver.java)` —
#: **the table that replaced the chooser**. [#482](https://github.com/aseeber/PyFiji/issues/482)
#: built `ij1/save_dialog.py`, so `FileSaver.getPath` returns a path and every one of these
#: ten arms now runs one statement further than it did: past the dialog span `DIALOG_ARMS`
#: names and into the write `_OTHER_FORMATS` refuses.
#:
#: The names are `file_saver._OTHER_FORMATS`' `needs` strings with their qualifying clauses
#: dropped, and `tests/test_writer.py` asserts that pairing rather than trusting it — two
#: tables, one for the row's queue position and one for the class door's refusal, and a
#: reader who found them disagreeing would have no way to tell which was stale.
#:
#: **Two arms shared one name until
#: [#494](https://github.com/aseeber/PyFiji/issues/494), and two share one again since
#: [#517](https://github.com/aseeber/PyFiji/issues/517).** `raw` and `lut` both stopped at
#: `ij.io.ImageWriter`, for opposite reasons — a header-less pixel write and a 768-byte
#: palette — so the mechanism queue counted ten rows against nine names. Both are built; the
#: collision that replaced theirs is `png` and `jpeg`, on `ImagePlus.flatten` from #517 and
#: on `an ImageIO encoder` since [#526](https://github.com/aseeber/PyFiji/issues/526) built
#: the flatten — a collision that **moved and survived**, which is a stronger reading than
#: either ticket had on its own. `tests/test_writer.py` no longer asserts injectivity. See
#: below.
#:
#: **Ten fell to four with [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the
#: line it drew is a property of the *output* rather than of the class: `raw`, `lut`, `text`,
#: `bmp`, `pgm` and `fits` all write plain bytes, which a transcription can predict from ij1's
#: source and a reference can grade byte for byte
#: (`docs/wayfinder/plain-writers-reference.tsv`, 62 cases). The four left were called *the
#: four with a compression codec between the pixels and the file*, and
#: [#517](https://github.com/aseeber/PyFiji/issues/517) measured that sentence against the
#: four arms and found it right about one of them.
#:
#: **Three of the four stop before any codec, on `ImagePlus.flatten`.** `png` and `jpeg` now
#: carry that name and `gif` would too but for what is behind it; the argument and the three
#: branch citations are in `file_saver._OTHER_FORMATS`, where the refusal is raised. The
#: short form: every arm of all three writers flattens when the image has a visible overlay,
#: and ADR 0014's precondition gives all three measured cells one.
#:
#: **So this table's names stopped being a property of the *output* and became one of the
#: *arm*** — which is the shape #494's own sentence had, read one level in. Two of the four
#: now share `ImagePlus.flatten`, so the mapping below is **no longer injective**, and the
#: `raw`/`lut` collision #494 removed is back for a better reason: there, two arms wanted
#: the same missing class for opposite purposes; here, two arms stop at the same statement.
#: `tests/test_writer.py` asserts the pairing with `file_saver._OTHER_FORMATS` rather than
#: injectivity.
#:
#: **`zip` is the one entry whose name is not a class, and the one still about bytes.**
#: `java.util.zip.ZipOutputStream` is the JDK's, so `mechanism_reach.SITES` has no node in
#: ij1's class graph to point at and the substitute node is `FileSaver.saveAsZip` itself
#: (`GridBagLayout's column-growth pass` is the precedent). What #517 measured about it is
#: in `file_saver._ZIP_MEASURED`: the entry's TIFF bytes are already reproduced exactly, and
#: so is the archive's length on both specimens — it is the committed *digest* the row
#: cannot reach, and that digest carries a wall clock.
#:
#: **`jpeg` and `png` named `ImagePlus.flatten` from #517 until
#: [#526](https://github.com/aseeber/PyFiji/issues/526)**, which built that method and found
#: both rows stopping one statement later and *in the same place*: `PNG_Writer.java:60` and
#: `JpegWriter.java:62-76` are both `javax.imageio`. So the pair is still not injective and
#: the reason it is not has changed under it — the collision used to be a paint the two
#: shared and is now an encoder subsystem they share, which is a stronger claim than the
#: first one because it survives the paint being built.
#: **`zip` left this table at [#546](https://github.com/aseeber/PyFiji/issues/546)**, and it
#: is the first of the four to leave it by being *built*. What it was waiting on was never a
#: codec: `java.util.zip.Deflater` is zlib and so is Python's, measured byte for byte on all
#: six specimens, and the container around it is four records whose every field is now graded
#: against archives Fiji's own JVM wrote (`writer-reference.tsv`'s `bytes` group). The other
#: three stay, and the same measurement is why — see `MENU_GAPS` below.
#:
#: **`png` left at [#572](https://github.com/aseeber/PyFiji/issues/572), and the collision
#: `jpeg` was half of has turned out to be the shallower claim of the two.** `an ImageIO
#: encoder` was one name for two rows because both stop in `javax.imageio` — true, and what
#: the landing shows is that the subsystem is not where the work is. PNG's encoder is a few
#: hundred lines of `com.sun.imageio.plugins.png` whose every free choice was measurable in
#: one `jjs` round over 115 designed cases; JPEG's is a DCT, a quantisation table and a
#: Huffman coder, and `JpegWriter.java:62-76` additionally spends `FileSaver.getJpegQuality()`
#: on an `ImageWriteParam`, which is a *lossy* parameter and so a seventh free choice the PNG
#: arm does not have. **So `jpeg` keeps the name and is not thereby one ticket away**: the two
#: rows shared a package and never shared a difficulty, and this table could not say so while
#: the name was all either row had.
#: **One since [#606](https://github.com/aseeber/PyFiji/issues/606)**, and `gif` left for a
#: reason the sentence above could not have predicted from the package it named. `jpeg`'s
#: encoder is a JDK class this machine has no source for; `gif`'s was *ij1's own* — 1,900 of
#: `GifWriter.java`'s 2,057 lines, `AnimatedGifEncoder2` with `LZWEncoder2` and `NeuQuant`
#: under it — and `javax.imageio` sits on the single-slice arm the row never takes, because
#: both committed specimens are stacks. So the two rows never shared a package either: the
#: pairing this table has recorded since #494 was between `ij.plugin.GifWriter` and
#: `an ImageIO encoder`, and the first of those turned out to be a transcription and the
#: second a measurement nobody has taken.
#:
#: **EMPTY SINCE [#628](https://github.com/aseeber/PyFiji/issues/628)**, which took the
#: measurement. The eleven arms of `ij.plugin.filter.Writer` all run, and this is the first
#: time in the table's history that it holds nothing. The sentence above was right that
#: `jpeg` was *not thereby one ticket away* — it took one ticket, and the ticket's cost was
#: not the subsystem the name pointed at. What it bought is in `jpeg_image_writer`: an
#: entropy coder, a 2x2 downsampler with an alternating rounding bias, an integer DCT, and
#: **one quantisation rule that is not the one the IJG source says it is**.
#:
#: The table is kept rather than deleted because `NOT_TRANSCRIBED` and `MENU_GAPS` are
#: derived from it and both are read by `tests/test_writer.py`: an empty source is how those
#: two say *nothing here refuses* without a second place that could disagree. `BACKLOG_ROWS`
#: and the mechanism queue both fall by this one row and by nothing else.
PATH_ARMS: dict[str, tuple[str, str]] = {}

#: The six arguments [#494](https://github.com/aseeber/PyFiji/issues/494) built, with the
#: module each one's write now lands in. Read by `MENU_ROWS` below and by
#: `tests/test_writer.py`, which asserts that none of them is in `PATH_ARMS` and that each
#: named module holds the class the arm calls — the same two-table pairing `PATH_ARMS` has
#: with `file_saver._OTHER_FORMATS`, in the direction that now matters.
#: **Seven since [#546](https://github.com/aseeber/PyFiji/issues/546)**, and the seventh is
#: the first whose named module is not the thing that encodes the pixels: `zip`'s payload is
#: `ij.io.TiffEncoder`, which `tiff` has used since #89, and what it was missing was the
#: stream between that encoder and the file.
#: **Eight since [#572](https://github.com/aseeber/PyFiji/issues/572)**, and `png` is named
#: for `ij1/png_writer.py` — the ij1 class — rather than for `ij1/png_image_writer.py`, the
#: JDK stand-in under it, because this table's question is *which module holds the class the
#: arm calls* and `FileSaver.saveAsPng:447` calls `ij.plugin.PNG_Writer`. `zip` is the
#: precedent in the other direction and the pair now bounds the rule: there the arm calls
#: nothing of ij1's that was missing and the named module **is** the JDK stand-in.
#: **Ten since [#628](https://github.com/aseeber/PyFiji/issues/628)**, which is every arm
#: this chain has bar `tiff`, and `jpeg` is named for `ij1/jpeg_writer.py` on `png`'s rule
#: rather than for `ij1/jpeg_image_writer.py` under it: `FileSaver.saveAsJpeg:389` calls
#: `ij.plugin.JpegWriter`, and that class has two arms, a blit and a rename of its own.
BUILT_ARMS = {
    "raw": "pyfiji.ij1.image_writer",
    "lut": "pyfiji.ij1.image_writer",
    "text": "pyfiji.ij1.text_encoder",
    "bmp": "pyfiji.ij1.bmp_writer",
    "pgm": "pyfiji.ij1.pnm_writer",
    "fits": "pyfiji.ij1.fits_writer",
    "zip": "pyfiji.ij1.zip_output_stream",
    "png": "pyfiji.ij1.png_writer",
    "gif": "pyfiji.ij1.gif_writer",
    "jpeg": "pyfiji.ij1.jpeg_writer",
}

#: `argument -> the mechanism that arm stops on`, one sentence per arm, derived so that the
#: rows and the sentences cannot drift — `batch_processor.MENU_GAPS`' arrangement with the
#: table one level further out. **Ten of each until
#: [#494](https://github.com/aseeber/PyFiji/issues/494), four of each from there, three since
#: [#546](https://github.com/aseeber/PyFiji/issues/546) and two since
#: [#572](https://github.com/aseeber/PyFiji/issues/572)**, and derived from `PATH_ARMS` for
#: exactly that reason: eight arms have left that table and taken their sentences with them
#: without anybody deleting one.
#:
#: **Phrased as the encoder and never as this class**, which is the rule
#: `analyzer.NOT_TRANSCRIBED` states and which matters more here than usual: the class is
#: transcribed in full, all eleven arms of it, so a sentence naming `ij.plugin.filter.Writer`
#: would send a reader to a file with nothing missing in it.
#:
#: **Every value named `ij.io.SaveDialog` first until #482**, because that is what
#: `command_survey.MECHANISM_NAMES` matched on and a buried name drops a row out of the
#: mechanism queue silently. The chooser is now built and the same rule applies to the name
#: underneath it: the encoder leads, and the clause after it says which statement of
#: `FileSaver` the row got to before it stopped. `tiff` is not here at all any more — its gap
#: was one deep and the day the chooser landed it ran, which is what `DIALOG_ARMS`' `None`
#: predicted from #449 onwards.
NOT_TRANSCRIBED = {
    arg: (f"{name}, which FileSaver.{DIALOG_ARMS[arg][0]} (FileSaver.java{span}) calls one "
          f"statement past the chooser #482 built — its dialog arm at "
          f"{DIALOG_ARMS[arg][1]} now runs and hands it a path"
          + (" over a 768-byte palette" if arg == "lut" else
             " without a TIFF header" if arg == "raw" else ""))
    for arg, (name, span) in PATH_ARMS.items()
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

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """Writer.run, Writer.java:20-43 — the eleven-arm chain.

        `plane` is ignored, exactly as ij1 ignores its `ip`: the filter's whole job is to
        call a `FileSaver` method on `imp`, and `NO_CHANGES` is why the runner hands it a
        processor it will not touch and why `None` is a legal return here.

        **The keyword arguments are `PlugInFilterRunner`'s contract and not ij1's**, and
        their absence was a defect this class carried from #106 to
        [#482](https://github.com/aseeber/PyFiji/issues/482) without ever being reachable:
        `_call` invokes `run(plane, roi=…, mask=…, snapshot=…)`
        (`plugin_filter_runner.py:733`), so a two-parameter `run(self, ip=None)` raises
        `TypeError` the first time a row gets as far as the runner. No row ever did —
        all eleven were `MENU_GAPS` — and the day the chooser landed, `Tiff...` did,
        `Executer.run`'s `catch (Throwable)` swallowed the `TypeError` into `IJ.log`, and
        the row **ran, wrote nothing and reported success**. A signature is only checked by
        being called, which is the whole argument for #150's landing rule.

        **An unrecognised argument does nothing at all** — no `else`, no error, no file.
        Reproduced rather than raised, because that silence is the behaviour a macro
        calling `run("Tiff...", "wrongarg")` gets, and `executer` registers only the one
        argument any menu row supplies.

        Of the eleven arms below, **seven write** — `tiff` and the six
        [#494](https://github.com/aseeber/PyFiji/issues/494) built — and four raise from
        `file_saver` at `_refuse_format`, one statement further than the chooser they used
        to stop at. Two can **return** without doing either: `fits` and `lut` on an RGB
        image answer at their own guard, and both of those are now built arms, so a
        `False` from this method no longer means a refusal was skipped.
        """
        method = ARGUMENTS.get(self.arg)
        if method is None:                                         # no `else` at `:42`
            return None
        getattr(FileSaver(self.imp), method)()
        return None

#: The one row of the eleven a click **runs**, `label -> argument`. `IJ_Props.txt`'s
#: `save01`, and the argument is the props file's own.
#:
#: **It is one row and not eleven, and the asymmetry was written down before it paid.**
#: `DIALOG_ARMS` gave `tiff` a `None` where the other ten have a tail, on the reading that
#: its gap was *one* deep — `ij.io.TiffEncoder` has been here since #89 — so
#: `File ▸ Save As ▸ Tiff...` would work the day the chooser landed and the other ten would
#: stop one statement further down. [#482](https://github.com/aseeber/PyFiji/issues/482)
#: landed the chooser and that is exactly what happened, which is the most a table can do
#: for the ticket after it.
#: **One row until [#494](https://github.com/aseeber/PyFiji/issues/494), seven after it, and
#: eight since [#546](https://github.com/aseeber/PyFiji/issues/546).** The six #494 added are
#: `BUILT_ARMS`', and they arrived together because what they had in common was never the
#: class — `ij.io.ImageWriter` was already here for two of them, whole, since #89 — but the
#: absence of anything that could say their bytes were right. A reference ij1 wrote is what
#: that took, and `ZIP...` is the same sentence a second time: the encoder under it had been
#: here since #89 and what arrived was six archives to grade against.
MENU_ROWS = dict({LABELS["tiff"]: "tiff"},
                 **{LABELS[arg]: arg for arg in BUILT_ARMS})

MENU_COMMAND = Writer

#: All of `MENU_ROWS`, because the arm behind it is built. A label in `MENU_ROWS` and not
#: here classifies as `an unbuilt arm` and stays in the backlog.
BUILT_LABELS = tuple(MENU_ROWS)

#: **The rows of `File ▸ Save As` that this class backs and that still refuse**,
#: `label -> mechanism` — derived from `PATH_ARMS`, so the count is whatever that table holds
#: and not a number in a sentence. `Tiff...` alone was here from #106 to #449; the other ten
#: joined it when the arms behind them were transcribed and the gap they met turned out to be
#: the one it already named. #482 took `Tiff...` back out by building that gap, #494 took six
#: more, and [#546](https://github.com/aseeber/PyFiji/issues/546) took `ZIP...`, which leaves
#: **three**: two on `an ImageIO encoder` and one on `ij.plugin.GifWriter`.
#:
#: **All three are byte-stable and none of them is a clock**, which is #546's measurement and
#: is why the names did not move when `ZIP...`'s did. That ticket wrote every specimen twice,
#: 2.1 s apart, through Fiji's own JVM: the PNG, the JPEG and the GIF are identical both
#: times, so what stands between these three rows and their bytes is an *encoder* and nothing
#: outside the image. Measured against the friendliest comparison available — decode the
#: JDK's own file with Pillow and re-encode it, so the pixels and the palette are the JDK's —
#: Pillow matches none of the eighteen, and the first difference is structural every time: a
#: `GIF87a` header where the JDK writes `GIF89a`, a different IDAT chunking, a different JFIF
#: segment, and a 69-byte GIF where the JDK writes 813 because ij1's goes out with a full
#: 768-byte palette. So the sentences below name the encoder, which is what is missing, and
#: `docs/wayfinder/save-as-writers.md` §6 holds the eighteen readings.
#:
#: `executer.register_menu_rows` is what puts these on screen, so a gap can only ever answer
#: a label ij1's command table has — and the two rows of this submenu that are **not** this
#: class, `Image Sequence... ` and `AVI... `, are `stack_writer`'s and `avi_writer`'s.
#:
#: **`AVI... ` was attributed to `avi_reader` here until
#: [#410](https://github.com/aseeber/PyFiji/issues/410), and it named the same chooser these
#: eleven did.** The mistake was one letter of a class name and it was not harmless: the
#: reader's row is `File ▸ Import ▸ AVI...` with no trailing space, its gap is
#: `IJ.getDirectory("downloads")`, and *"name different mechanisms entirely"* was true of the
#: reader and false of the writer. So this submenu was **twelve** rows behind
#: `ij.io.SaveDialog` rather than eleven, and the sentence that undercounted it was the one
#: asserting the opposite. All twelve left that name together.
MENU_GAPS = {LABELS[arg]: NOT_TRANSCRIBED[arg] for arg in PATH_ARMS}
