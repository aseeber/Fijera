# The Java plugin's own output, as the reference the port answers to

smFRETanalyzer's three stages, run in the team's Fiji on **the author's own test file**, and
the thing [map #77](https://github.com/aseeber/PyFiji/issues/77)'s port is asserted against.
[#79](https://github.com/aseeber/PyFiji/issues/79) is the ticket;
[`../reference-run.md`](../reference-run.md) is the runbook and carries every parameter, the
hazards and the two jars' digests.

Re-take it with two commands, and it is AFK — no operator, no dialogs:

```
ImageJ-win64.exe -- --allow-multiple --run tools/smfret_reference.js
python tools/smfret_reference.py --run <the RUN_DIR it printed>
```

**Judge something against it with a third**, which needs no Fiji at all:

```
python tools/smfret_reference.py --compare <a directory of outputs> --label "what it is"
```

That is [#126](https://github.com/aseeber/PyFiji/issues/126) building
[#120](https://github.com/aseeber/PyFiji/issues/120)'s bar — two tiers per stage, structural
before bytes, with the affine fit judged in spots because it has no bytes to compare. It
writes `../smfret-verdict.tsv`, and pointed at this reference's own run directory all **23
rows pass**. See [`../the-bar.md`](../the-bar.md) §5.

## What ran

All three stages through SciJava's `CommandService` with **all 18 user parameters supplied
explicitly**, so the input harvester had nothing to ask for and no dialog opened. The click
path would be three dialogs and a person; this door records the parameters by construction,
which is what the ticket wanted. `run.tsv` is the whole record — versions, the parameters as
sent, wall clock, the log and error channels, and the files each stage created.

**Every stage finished in seconds**: 1044 ms, 1392 ms, 12 104 ms. Nothing here takes
minutes, which is a fact map #77's progress-bar fog was waiting on.

## What is here

| file | what it is |
| --- | --- |
| `run.tsv` | the run: environment, the 18 parameters as sent, wall clock and per-stage channels |
| `output-manifest.tsv` | all 15 outputs — size, `sha256`, whether the digest is portable, the `canonical_sha256` every row carries, and why the file is kept |
| `hel1_mapping.json` | **stage 1's affine fit, verbatim** — 253 bytes, no paths |
| `hel1_spotf_spots.csv` | 199 spots with `x,y,snr,prominence` — the stage 2 → stage 3 contract |
| `hel1_spotf_finding.canonical.json` | stage 2's parameter record, **paths replaced by `<run>`**, key order kept |
| `traces-header.tsv` | the `.traces` header parsed: 30 frames, 199 molecules, 398 traces |

The `.traces` body has no committed copy either — 23 880 bytes of `int16` would be a fourth large
file — but it needs none: the whole 23 886 is one `canonical_sha256` row above, and
[#136](https://github.com/aseeber/PyFiji/issues/136) matched it on the first run. The two Java
behaviours its bytes depend on that no reading could settle are measured separately, in
[`../traces-quantiser.tsv`](../traces-quantiser.tsv) — `(short) Math.round`, and
`ImageProcessor.getValue` returning `NaN` off the image where `getPixel` returns `0`.

## Two of the fifteen digests are not portable, and that is measured

`_spotf_finding.json` embeds five absolute paths and the `.h5` embeds them too. So **those
two files' bytes change with the run directory while nothing about the plugin has**, and
neither may be committed raw — they name a teammate's home directory, which
`tools/redaction_sweep.py` forbids. The manifest's `portable` column says which is which; a
comparison that treats all 15 alike will fail on exactly those two, for a reason that is
about the filesystem and not about the port.

The other **13 are path-free**, so their digests travel to any machine.

### One of those 13 has no committed copy and stage 3 reads it

`_spotf_masks.tif` is 524 633 bytes and is kept out of this directory on size, which was free
until [#135](https://github.com/aseeber/PyFiji/issues/135) ran stage 3: the finding JSON names it
and `smFRETSpotFinder.loadMasks` opens it. So `tools/smfret_port_run.py --stage 3` **derives** it
— it runs stage 2 into a throwaway directory and copies the result — and checks it against the
`canonical_sha256` above before letting stage 3 read it. The digest is what makes deriving an
input sound rather than a way of grading a stage on its predecessor's homework; measured, the
port's stage 2 reproduces `e2300aaf…` byte for byte on the reference's own mapping file.

### And every row now carries a second digest, so all 15 are comparable

[#120](https://github.com/aseeber/PyFiji/issues/120) made the bar the port clears **bytes**,
which left the two unportable rows with nothing to be compared against. `canonical_sha256`
closes that with one rule: **replace the run directory with `<run>`, touch nothing else,
digest**. On a path-free file that is the identity, so the two columns are equal on exactly
the 13 portable rows — asserted both ways in `tests/test_smfret_reference.py` rather than
trusted.

The `.h5`'s unportability is **two of its seven datasets**, measured rather than assumed:
`spot-json-file` and `spot-json-file-contents`, the latter being the finding JSON's verbatim
text. That is why one rule reaches both files, and why `spots`, `spots-fields`,
`background-average-n-frames`, `target-traces` and `source-traces` need no special handling.

The canonical form is a **digest input, not a file**: the token is shorter than the path it
replaces, so an `.h5`'s internal offsets stop describing its contents. Nothing opens it.
`hel1_spotf_finding.canonical.json` is committed because it is 383 bytes and its own
`sha256` *is* its manifest row's `canonical_sha256`, which a reader can check with any
digest tool; the `.h5` is 66 KB of binary and carries its digest alone.

### And on the `.h5` that digest turned out not to be a bar

[#137](https://github.com/aseeber/PyFiji/issues/137) measured what the paragraph above only
described. Being shorter than the path is not just a reason nothing opens the canonical form —
it is a reason the digest **moves with the run directory's length**, because an `.h5` records
its own object sizes and offsets and the substitution corrects only the text. Two runs in
same-length directories agree; one character longer and they do not. This run's directory is
redacted, so its length is not on record and `0b530e46…` is a target nothing can aim at.

So the `.h5` row of `--compare` stays red and now says why in the cell where a digest used to
be. What judges the file instead is its **seven datasets**, and four of the five path-free ones
already have an independent record right here: `spots` is `hel1_spotf_spots.csv`'s own 199x4,
`spots-fields` is that file's header in Java's list spelling, `background-average-n-frames` is
`run.tsv`'s `30`, and the two trace matrices are the `.traces`' numbers through `(float)`. What
the writer does with those seven calls is measured separately, in
[`../hdf5-writer.tsv`](../hdf5-writer.tsv) — taken by running `jhdf5-19.04.1.jar` itself, because
two of the dataset properties are h5py defaults away from wrong.

## `hel1_mapping.json` is the most valuable file here

It is TurboReg's affine fit, and it is the one number in the whole reference that no reading
of ij1 could have predicted — the single call site
[#83](https://github.com/aseeber/PyFiji/issues/83) identified as computing something no ij1
row could, and therefore [#84](https://github.com/aseeber/PyFiji/issues/84)'s entire subject.

Its `target points` **are** derivable, and they confirm the runbook's landmark formula
exactly. The channel split is the left and right halves of the 512×512 frame, so each
channel is 256×512; `iw = 256/4 = 64` and `ih = 512/4 = 128` give `(2iw, ih) = (128, 128)`,
`(iw, 3ih) = (64, 384)` and `(3iw, 3ih) = (192, 384)` — which is what the file says. The
`source points` beside them are TurboReg's answer, and they are what the port has to
reproduce.

**#84 has landed, and it changed what "reproduce" means for the two halves of that file**
([`../affine-fit.md`](../affine-fit.md)). The `source points` are *not* reproducible to their
decimals and asserting on them would be a mistake: the criterion behind them is flat, and a
fit written from the published paper reaches a **lower** mean square 0.27 px away. The bar
that replaced it is about `hel1_spotf_spots.csv`'s 199 spots, and
[#120](https://github.com/aseeber/PyFiji/issues/120) restated it in the unit a byte is in
because the px reading orders the candidates backwards: **at least 188 of the 199 on the same
`(int)`** as TurboReg's map puts them, where 0.079 px of displacement moves 11 of them.
Given the file, on the other hand, the *warp* is exact: four lines of
`scipy.ndimage` reproduce TurboReg's output bit-for-bit on all 131 072 pixels through
`convertToShort(false)`. So this file's value is now split — its `source points` are a
specimen of one microscope's channel map, and the affine they spell is a settled computation.

## The plugin's log never reaches `IJ.log`, and the empty column is the finding

`run.tsv`'s three `log` cells are **empty**, on a plugin with 44 `log.info` call sites. They
go to SciJava's `LogService`, which writes `[INFO]` to the console — **898 lines** in this
run, because the calls are inside per-slice loops. So `IJ.getLog()` is the wrong instrument
for this plugin's output, and whether PyFiji owes an `IJ.log` *window* is a separate question
from where a plugin's own logging goes. Recorded rather than acted on; it is map #77's fog.

## The litter is five files, not three

The runbook said three UUID-prefixed scratch TIFFs in `java.io.tmpdir`. Measured, it is
**five**: three `-scratch.tif` plus `-average_image_source` and `-average_image_target`, all
UUID-prefixed and none of them deleted by the plugin. Run in a directory you can throw away
and expect to clean the temp directory yourself.
