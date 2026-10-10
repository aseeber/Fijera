# `File ▸ Save As`'s eleven `ij.plugin.filter.Writer` rows: one dialog, not ten encoders

[#449](https://github.com/aseeber/PyFiji/issues/449) owns the ten rows of this class that
are not `Tiff...`, and [#106](https://github.com/aseeber/PyFiji/issues/106) owned that one.
The answer is the same for all eleven and it is the ticket's whole finding.

    label            arg     bucket           mechanism
    Tiff...          tiff    NeedsMechanism   ij.io.SaveDialog
    Gif...           gif     NeedsMechanism   ij.io.SaveDialog
    Jpeg...          jpeg    NeedsMechanism   ij.io.SaveDialog
    Text Image...    text    NeedsMechanism   ij.io.SaveDialog
    ZIP...           zip     NeedsMechanism   ij.io.SaveDialog
    Raw Data...      raw     NeedsMechanism   ij.io.SaveDialog
    BMP...           bmp     NeedsMechanism   ij.io.SaveDialog
    PNG...           png     NeedsMechanism   ij.io.SaveDialog
    PGM...           pgm     NeedsMechanism   ij.io.SaveDialog
    FITS...          fits    NeedsMechanism   ij.io.SaveDialog
    LUT...           lut     NeedsMechanism   ij.io.SaveDialog

Measured with no Fiji running and no window on screen:
`.venv/Scripts/python.exe tools/writer_survey.py --measure`, which drives
`tools/writer_reference.js` under `jjs -cp ij-1.54p.jar`. `tools/fiji_locks.py --census`
puts the oracle in the *neither* bucket. `docs/wayfinder/writer-reference.tsv` is the table
and `tests/test_writer.py` reads it back.

## 1. What was wrong before, and it was a sentence rather than a branch

`ij1/writer.py` has transcribed all eleven arms of `Writer.run` since
[#89](https://github.com/aseeber/PyFiji/issues/89), and ten of them called a `FileSaver`
method that raised *"needs `ij.plugin.GifWriter`"*, *"needs `ij.plugin.PNM_Writer`"*, and so
on — one class named per format. Every one of those sentences named a gap **the click does
not reach**.

`FileSaver`'s eleven no-argument arms open with `getPath` (`FileSaver.java:71-81`), which is
`new SaveDialog("Save as "+type, name, extension)`. The writer class is the statement *after*
that. So a user clicking `File ▸ Save As ▸ Gif...` meets a missing file chooser, is told
about a missing GIF encoder, and goes looking in the wrong place — which is
[ADR 0018](../adr/0018-refusal-classes.md) §3's stated defect, *a refusal naming the wrong
gap is worse than a vague one*.

The correction is in two files because the row has two doors. `writer.NOT_TRANSCRIBED` is
what a **click** says, through `executer.MECHANISM_GAPS`; `file_saver`'s ten dialog arms are
what a macro or a direct call reaches, and they now raise from `get_path`. The *path* arms
keep the writer's name, because a caller who supplies a path really is waiting on the
encoder.

## 2. The evidence is two rows out of sixty-six

`writer-reference.tsv`'s `asks` group drives all eleven arguments over six specimens and
asks one question of each: **did this arm reach the chooser?** Sixty-six cases, and exactly
two say no.

| case | returned | error | asked |
| --- | --- | --- | --- |
| `fits` on `rgb` | `false` | `Grayscale image required` | `no` |
| `lut` on `rgb` | `false` | `RGB Images do not have a LUT.` | `no` |

Those are `saveAsFits()`'s `if (!okForFits(imp)) return false;` at `:455` and
`saveAsLut()`'s `if (imp.getType()==ImagePlus.COLOR_RGB)` at `:612` — the only two guards
above a `getPath` in the class. On an RGB image those two rows are answered **completely**
by ij1 with no chooser anywhere in the story, and PyFiji now gives the same answer: the same
`false`, through the same `IJ.error`, with the same words.

That is what makes *"the gap is the dialog"* a measurement rather than a reading. If the
missing encoders were the gap, all sixty-six cells would look alike; they do not, and the
two that differ differ exactly where a guard sits above the call.

## 3. How the measurement stayed off the screen, and the assertion that fell out of it

A modal chooser on this desktop is the `desktop` lock. The oracle never takes it because
`SaveDialog`'s constructor opens `if (isMacro()) return;` (`SaveDialog.java:28`) and
`isMacro` (`:57-77`) reads the path out of `Macro.getOptions()`. Renaming the thread to
`Run$_writer` and setting `save=[...]` before every case is the whole of the safety
property, and the env table's `options.set` counts the cases that set one.

**And `getPath` loads this desktop's `IJ_Prefs.txt`.** `isMacro` constructs an `ij.io.Opener`
at `:65` to split the path, and that is the first class in the chain whose initialisation
reaches `Prefs`: measured, `Prefs.ijPrefs` holds 0 keys before the first chooser and 196
after. [#89](https://github.com/aseeber/PyFiji/issues/89)'s usual assertion — *this run read
no preferences* — is therefore unattainable for this subject, and asking for it would have
condemned a sound reference.

What replaced it is sharper, and it is why the groups run in the order they do (five when
this was written, six since [#546](https://github.com/aseeber/PyFiji/issues/546) added
`bytes` — which runs last, after `asks`, and so changes nothing about the order's claim):

- `prefs.keysAfterJpegq` is **0**, so `jpegq/initial` is ij1's own `DEFAULT_JPEG_QUALITY`
  and not this machine's file. (Both say 85 — `ij-prefs-audit.md` line 200 — which is
  exactly why the guard has to be a measurement and not a comparison of values.)
- `prefs.keysBeforeAsks` is **0**, so the two arms in the `guard` group did not construct a
  `SaveDialog`. That is a stronger statement than *no window appeared*: the object was never
  made.

`tools/writer_survey.py --measure` refuses the reference if either moves.

## 4. Eleven titles, one macro key

`isMacro` looks the path up under the dialog's **title**, and `Macro.getValue` runs its key
through `Macro.trimKey` (`Macro.java:159-168`), which cuts at the first space and lowercases.
Every one of the eleven titles begins `Save as`, so every one of them trims to `save` — the
`key` group, eleven rows of it. That is why an ImageJ macro writes
`run("Gif...", "save=...")` and never names the format, and it is also why the `type` string
`getPath` builds cannot be recovered from a headless run: the constructor discards it before
anything observable happens.

The eleven titles are therefore **transcribed from source and graded against the pinned
tree** by `tests/test_writer.py`, not by a cell. Said plainly because a reference that
quietly omits what it could not measure is a stale count one level down.

Two of the eleven are not literals, which is the reason the omission matters at all:

- `Save as JPEG (85)` — `:376` interpolates `getJpegQuality()`, so `prefs.JPEG` renames a
  window and does nothing else on the arm a click takes. The quality itself is spent by
  `JpegWriter.save` at `:389`, behind the chooser.
- `PGM`'s **extension** is `.pnm` at 24 bits and `.pgm` otherwise (`:418`), while its type
  string is `PGM` either way — so a colour image reaches a chooser titled for a graymap
  offering a pixmap's name.

## 5. `okForGif` is false for an RGB image and nothing in 1.54p asks it

The `okfor` group drives the three `public static boolean okFor*` predicates over the same
six specimens. `okForGif` (`:339-344`) returns `false` for `COLOR_RGB`; the `asks` group's
`gif`/`rgb` cell says the same image reached the chooser and ij1 wrote a GIF. `saveAsGif()`
never consults it, and a grep of the pinned tree finds no other caller.

`okForJpeg` (`:366-368`) is `return true;` and its javadoc is *"Always returns true."*
`okForFits` (`:471-477`) is the only one of the three with any caller — `saveAsFits`'s two
and one more, `StackWriter.java:92`, which is
[#333](https://github.com/aseeber/PyFiji/issues/333)'s row `Image Sequence... ` asking the
same question before it writes a FITS sequence — and it is not a predicate at all:
it puts *Grayscale image required* through `IJ.error` on its way to answering, under the
title **`FITS Writer`**, where `saveAsLut`'s guard goes through the private `error` helper
(`:710-712`) and is titled **`FileSaver`**. Two rows of one submenu refusing the same image
for the same reason under two different window titles.

All three are transcribed anyway. `ok_for_gif`'s disagreement with the arm beside it is a
fact about ij1 that PyFiji should be able to state, and a deleted constant predicate is a
fact nobody can look up — `open_dialog.lookup_path_variable`'s reason, in a second subject.

## 6. What the mechanism queue's number means here, and it over-counts by ten

`report_mechanism_queue` prints *labels that run the day that mechanism lands*. These eleven
will not: a chooser hands them a path and the path arm then refuses by the writer's name.
The queue's own docstring already says this is what the figure means, and cites
`PlugInFilterRunner` — 105 rows gated, **one** row turned green when it landed.

Naming the writer instead would have been false about the click; naming the nearer gap and
saying so here is what ADR 0018 §3 asks for. Each of the eleven sentences carries the deeper
class in its tail, so a reader gets both without the queue having to.

**`Tiff...` is the one row whose second gap is already closed.** Its tail names
`ij.io.TiffEncoder`, which PyFiji has had since #89 — so when `ij.io.SaveDialog` lands, one
of these eleven rows works and ten refuse again. Worth knowing before reading the queue's
eleven as a promise.

## 7. What this ticket did not build, and why not

`ij.io.SaveDialog` itself. It is a mechanism, not a row, and it has the shape
`ij1/open_dialog.py` already carries for the reading half: a macro arm that is pure logic
(`isMacro`, `:57-77`, plus `setExtension`, `:81-93`), a Swing arm to refuse by name (`jSave`,
`:96-104`), and an AWT arm behind a `show_listener` seam. Whoever builds it should read
`open_dialog.py` first and should expect the eleven rows above to move from one refusal to
another rather than to green.

The ten format writers. Six of them are genuinely buildable in Python — PGM/PPM, BMP, raw,
the 768-byte LUT, the text encoder and the zip wrapper around a `TiffEncoder` this port
already has — and two are not, in the sense this project means: `saveAsPng` and `saveAsJpeg`
go through `javax.imageio`, whose output bytes are a JDK implementation rather than an
algorithm, and [ADR 0016](../adr/0016-jpeg-chroma-upsampling.md) is that problem met from
the reading side. None of them is on the click path until the chooser exists, so none of
them was this ticket's.

> **Both halves of that last paragraph came true, and the second half was measured rather
> than argued** ([#546](https://github.com/aseeber/PyFiji/issues/546)). *The zip wrapper
> around a `TiffEncoder` this port already has* is `ij1/zip_output_stream.py` and `ZIP...`
> runs. And *whose output bytes are a JDK implementation rather than an algorithm* is now a
> reading of ij1's own files: this reference's `bytes` group holds eighteen PNGs, JPEGs and
> GIFs Fiji wrote, and Pillow — handed the JDK's own decoded pixels and palette, so the
> comparison is as friendly as it can be made — reproduces **none** of them. See
> [`save-as-writers.md`](save-as-writers.md) §6.
