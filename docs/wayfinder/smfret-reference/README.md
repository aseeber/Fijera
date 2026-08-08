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
| `output-manifest.tsv` | all 15 outputs — size, `sha256`, whether the digest is portable, and why the file is kept |
| `hel1_mapping.json` | **stage 1's affine fit, verbatim** — 253 bytes, no paths |
| `hel1_spotf_spots.csv` | 199 spots with `x,y,snr,prominence` — the stage 2 → stage 3 contract |
| `hel1_spotf_finding.redacted.json` | stage 2's parameter record, **paths replaced by `<run>`**, re-dumped sorted |
| `traces-header.tsv` | the `.traces` header parsed: 30 frames, 199 molecules, 398 traces |

## Two of the fifteen digests are not portable, and that is measured

`_spotf_finding.json` embeds five absolute paths and the `.h5` embeds them too. So **those
two files' bytes change with the run directory while nothing about the plugin has**, and
neither may be committed raw — they name a teammate's home directory, which
`tools/redaction_sweep.py` forbids. The manifest's `portable` column says which is which; a
comparison that treats all 15 alike will fail on exactly those two, for a reason that is
about the filesystem and not about the port.

The other **13 are path-free**, so their digests travel to any machine.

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
that replaced it is how far these numbers move `hel1_spotf_spots.csv`'s 199 spots — 0.079 px
worst case, measured. Given the file, on the other hand, the *warp* is exact: four lines of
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
