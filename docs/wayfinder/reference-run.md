# TurboReg 2.0.1 is one 96 KB file that may not be redistributed, and the reference run waits on the specimen

The runbook for [The Java plugin's own output on the lab's data, as the reference the port
answers to](https://github.com/aseeber/PyFiji/issues/79) — the reference
[Milestone 4](https://github.com/aseeber/PyFiji/issues/77)'s port is asserted against.

Everything here was settled **without launching Fiji**, so `IJ_Prefs.txt` was never at risk —
including installing TurboReg, which was verified out of process. What remains needs the
specimen, and this doc is the checklist.

## Status

| step | state |
| --- | --- |
| 1. Obtain the specimen (Google Drive) | **needs a human** — not reachable from this account |
| 2. Obtain the plugin jar | **needs a human** — no compiler on this desktop |
| 3. Obtain and install TurboReg 2.0.1 | **done** — installed and verified, digest below |
| 4. Run the three stages | blocked on 1–3; every parameter value is already pinned |
| 5. Record the 15 outputs | blocked on 4; the manifest is already pinned |

## The steps, in order

### 1. The specimen

The plugin's README points at one Google Drive folder for **both** the plugin and the sample
data: `drive.google.com/drive/folders/192O865s8ed4xjRbJcMlRRvQdlp4nRN1J`.

A Drive query for that folder id against this account returned **nothing** — it is a
link-shared folder that has not been added to the account, so it is not reachable
programmatically from here. Someone with the link has to fetch it in a browser.

The bytes land behind `PYFIJI_FIXTURE_DIR` / a gitignored `fixture.local`, per `CONTEXT.md`'s
first fixture pattern: per-machine, and every caller **skips and says why** when it is absent.
Run the plugin in a throwaway directory, not in the fixture directory — the outputs are written
next to the input image (see *Where the litter goes*).

### 2. The plugin jar

Take the prebuilt jar from the same Drive folder. **Building it here is not an option**: this
desktop has no `javac` and no `mvn`. Fiji's bundled Java is a **JRE**, not a JDK —
`java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/` contains only a `jre/` subdirectory, whose
`bin` has `java.exe` and `jjs.exe` but no compiler, despite `jdk` in the directory name.

If a jar is not in the folder, building it means installing a JDK and Maven first, and that is a
larger decision than this ticket — say so on the ticket rather than quietly installing a
toolchain.

### 3. TurboReg 2.0.1 — done

**The file is `TurboReg_-2.0.1.jar-20241012175606`, on Fiji's own BIG-EPFL update site at
`sites.imagej.net/BIG-EPFL/plugins/`.** The same directory still carries 2.0.0
(`TurboReg_-2.0.0.jar-20170503161700`, 89 KB), so the version is pinned deliberately.

Installed as `plugins/TurboReg_-2.0.1.jar`:

| | |
| --- | --- |
| size | **96 387 bytes** |
| `sha256` | `e7fde441f1913e9818f6c7de7baf6cd3e728b4972b4a0e674550a3f9471b1817` |
| `md5` | `d00e84d704c818642bbf8ef7b14f1b1d` |
| entries | 30 — `TurboReg_.class` plus 26 `turboReg*` classes, `META-INF/MANIFEST.MF`, a stray `Manifest` |
| manifest | `Main-Class: TurboReg_`, `Created-By: 22.0.2+9 (Eclipse Adoptium)`, `Ant-Version: 1.10.14` |

**The updater was not used.** `imagej.net/plugins/turboreg` tells you to enable the BIG-EPFL
update site, which runs the ImageJ Updater — and `docs/agents/measuring.md` forbids driving
`Help ▸ Update ImageJ...`. The update site's files are plain static downloads, so installing by
hand gets the same bytes without the mechanism. The installed file's digest is byte-identical to
what was downloaded.

Three things were checked before installing, none of which needed Fiji to run:

- **All three reflected methods are present** in `TurboReg_.class`'s constant pool —
  `getSourcePoints`, `getTargetPoints`, `getTransformedImage`. A rename would have surfaced as a
  `NoSuchMethodException` mid-run.
- **`Created-By: 22.0.2+9` is a false alarm.** All 27 class files are **major 52, minor 0 —
  Java 8**, so they load in Fiji's Java 8 runtime. Built with a JDK 22 toolchain targeting 8.
- **There is no `plugins.config`**, so ij1 discovers the plugin by the trailing-underscore class
  name at the jar root — the `installJarPlugin` path, not the config path.

**This moves the install away from the committed menu reference, on purpose.** A new jar in
`plugins/` adds a Plugins-menu row, so `docs/wayfinder/jar-plugins.tsv` and
`command-inventory.tsv` no longer describe this desktop exactly. Nothing breaks — the tests
assert against the committed TSVs, not against the live install — but a future re-measurement
will pick up TurboReg and, once step 2 lands, smFRETAnalyzer too. Remove both jars to get a
pristine install back.

**The licence gate the ticket flagged is real, and it resolves in this ticket's favour.**
`github.com/fiji/TurboReg` carries EPFL's own terms, not an OSS licence:

> You'll be free to use this software for research purposes, but you must not transmit and
> distribute it without our consent. In addition, you undertake to include a citation or
> acknowledgment whenever you present or publish results that are based on it.

So running it here is permitted and **committing the jar is not**. TurboReg goes behind the same
fixture pattern as the specimen. That is enough to unblock step 3 without waiting on
[Four licences between this plugin and a port, and one of them is not an OSS
licence](https://github.com/aseeber/PyFiji/issues/80) — but note for that ticket that
`imagej.net/plugins/turboreg` states **GPLv3+**, which the repository it links to contradicts.
Which of the two governs is #80's question, not this one's.

## What the plugin needs from TurboReg, and it is three methods

`smFRETChannelMapper` reaches TurboReg twice through `IJ.runPlugIn("TurboReg_", options)` and
then reflection — so a version that renames any of these breaks the run with a
`NoSuchMethodException`, not a wrong number:

| call | options | methods invoked |
| --- | --- | --- |
| fit, `:278` | `-align -file <src> <crop> -file <tgt> <crop> -affine <3 landmark pairs> -hideOutput` | `getSourcePoints`, `getTargetPoints` |
| warp, `:178` | `-transform -file <scratch> <w> <h> -affine <transformString> -hideOutput` | `getTransformedImage` |

The three landmark pairs are computed from the image dimensions alone —
`iw = w/4`, `ih = h/4`, then `(2iw, ih)`, `(iw, 3ih)`, `(3iw, 3ih)`, source equal to target — so
there is nothing random in the fit's starting point and the reference is reproducible.

## Every parameter, including the ones nobody changes

25 `@Parameter` fields across the three commands; 7 are injected services, leaving **18 user
parameters**, 4 of them `File`. The defaults are the contract — record them as used even when
untouched.

`Plugins ▸ smFRET ▸ smFRET Channel Mapping`

| parameter | label | default | min |
| --- | --- | --- | --- |
| `inputImageName` | Image | — (`style = "open"`) | |
| `startSlice` | Start Slice | **1** | 1 |
| `endSlice` | End Slice | **30** | 1 |

`Plugins ▸ smFRET ▸ smFRET Spot Finder`

| parameter | label | default | min |
| --- | --- | --- | --- |
| `inputImageName` | Image | — (`style = "open"`) | |
| `mappingFile` | Mapping JSON file | — (`style = "open"`) | |
| `startSlice` | *(no label)* | **1** | 1 |
| `endSlice` | *(no label)* | **30** | 1 |
| `spotThreshold` | *(no label)* | **6.0** | 1.0 |
| `spotTolerance` | *(no label)* | **10.0** | 1.0 |
| `spotProminence` | *(no label)* | **1.8** | 1.0 |
| `spotSigma` | *(no label)* | **2.0** | 0.2 |
| `cameraBlackLevel` | *(no label)* | **0** | 0 |
| `cameraGain` | *(no label)* | **1.0** | 0.1 |
| `spotSpacing` | *(no label)* | **3** | 1 |
| `spotMargin` | *(no label)* | **4** | 1 |
| `edgeMargin` | *(no label)* | **5** | 1 |

`Plugins ▸ smFRET ▸ smFRET Time Traces`

| parameter | label | default | min |
| --- | --- | --- | --- |
| `spotJSONFile` | Spot Finder JSON file | — (`style = "open"`) | |
| `backgroundAverageNFrames` | *(no label)* | **30** | 1 |

Only the four `File` parameters and the mapper's two slice bounds carry an explicit `label`;
the other twelve fall back to SciJava's derived label, so the dialog's wording is
SciJava's convention rather than the author's.

## The 15 outputs, and the seven that exist only because of a hard-coded flag

All written next to the input image, off `saveRootName` = the input path with its extension
stripped. Stage 3 does not re-derive it — it reads `"root name"` back out of the spot-finder
JSON — so **stages 2 and 3 must see the same directory**.

| stage | file | kept because |
| --- | --- | --- |
| 1 | `_mapping.json` | documented output |
| 1 | `_mapping_qc_image.tif` | documented output |
| 1 | `_mapping_average_image.tif` | `diagnostic_mode` |
| 1 | `_mapping_average_target.tif` | `diagnostic_mode` |
| 1 | `_mapping_average_source.tif` | `diagnostic_mode` |
| 2 | `_spotf_finding.json` | documented output |
| 2 | `_spotf_qc_image.tif` | documented output |
| 2 | `_spotf_masks.tif` | documented output |
| 2 | `_spotf_spots.csv` | the stage 2 → stage 3 contract |
| 2 | `_spotf_fg_smooth.tif` | `diagnostic_mode` |
| 2 | `_spotf_bg_smooth.tif` | `diagnostic_mode` |
| 3 | `.h5` | documented output |
| 3 | `.traces` | documented output |
| 3 | `_fret_target_bg.tif` | `diagnostic_mode` |
| 3 | `_fret_source_bg.tif` | `diagnostic_mode` |

Keep the seven diagnostics: they are free intermediate references, and half the port's stages
can be checked against them rather than only against the end of the pipeline.

`.traces` is little-endian via Guava's `LittleEndianDataOutputStream`: `writeInt(nFrames)`, then
`writeShort(nTraces / 2)` — the molecule count, since each molecule contributes a donor and an
acceptor trace — then `nFrames × nTraces` `int16` samples, each
`(short) Math.round(...)`, frame-major with the traces interleaved within a frame.

## Where the litter goes

`smFRETChannelMapper` writes three scratch TIFFs into `IJ.getDirectory("temp")` — which is
`System.getProperty("java.io.tmpdir")` plus a separator (`IJ.java:1890-1892`; the Macintosh
`/tmp/` arm does not apply here) — each prefixed `-<random UUID>-`, and never deletes them.
Two are the average target and source images; one is `-scratch.tif`, rewritten on every warp.

`workingImagePathAndFileName` is a **`final` field initialised at construction**
(`smFRETChannelMapper.java:53`), so `IJ.getDirectory("temp")` is called when the command object
is created, before `run()` — which is why PyFiji's `NotTranscribed` refusal on that arm
(`src/pyfiji/ij1/ij.py`) would fire at instantiation rather than at use.

## What the reading moved, since four later tickets read this

- **The pom pins five dependency versions, not four**, and the fifth is the one that is actually
  furthest adrift. Alongside `mpicbg` 1.6.6, `jackson-databind` 2.14.0 and `jhdf5` 19.04.0, it
  pins **`guava` 33.6.0-jre** while the install carries **`guava-31.1-jre.jar`**. Guava is a real
  runtime dependency — `LittleEndianDataOutputStream` is how `.traces` is written — so a port
  validated against this desktop is validated against 31.1.
- **`mpicbg` is declared and imported nowhere.** No source file references it; the only
  `AffineModel2D` use is inside a commented-out block that also wants `MatrixUtils` from
  commons-math. Its 1.6.6 → 1.6.0 divergence therefore cannot affect the reference, and the
  declared dependency is a leftover from an abandoned approach.
- **`OpService ops` is injected and never called.** `smFRETAnalyzer` declares it as a
  `@Parameter` and `ops.` appears nowhere outside the import. That makes three dead members
  across the plugin, alongside the `isHeadless` field the same class never reads.
- **Every version the pom pins differs from what will load**: 1.6.6→1.6.0, 2.14.0→2.14.2,
  19.04.0→19.04.1, 33.6.0-jre→31.1-jre. Not one matches. Record the loaded versions with the
  outputs, because a port validated against one build is validated against one build.

## What the run must still record

Per the ticket, because four tickets depend on it: where the data lives and how a fresh machine
gets it; TurboReg's version and provenance (**settled above**); every parameter value as used;
the digests; and the **wall-clock each stage took** — the map's fog asks whether a plugin gets
PyFiji's progress bar, and the answer depends on whether a stage takes seconds or minutes.

What gets committed is digests plus the small derived outputs: the two JSONs, the spots CSV, and
the `.traces` header. Sweep them with `tools/redaction_sweep.py --check` first — the paths inside
`_spotf_finding.json` are a person's directories, and `saveRootName` is an absolute input path.

## Hazards, and they are not optional

`docs/agents/measuring.md` governs, and this run is worse than the usual scripted launch because
it is **interactive**: a human clicks through SciJava dialogs and then closes Fiji, and a normal
quit rewrites preferences.

- **Back up `~/.imagej/IJ_Prefs.txt` before the launch and compare byte-for-byte after.** Not
  hygiene — `measuring.md` records three launches where the file moved with no exception and no
  final log line, and notes that **`halt(0)` is no defence** against the listener ij1 registers
  on itself. Restore the backup afterwards if it moved.
- **Never drive `Help ▸ Update ImageJ...`.** Installing TurboReg by hand is the route; see step 3.
- **Launch via the Bash tool, not PowerShell**, which mangles native-command arguments.
- The three commands declare `headless = true` but are not consistent about it — `smFRETAnalyzer`
  never reads its own `isHeadless` field, so two of its `ui.show` calls run regardless. Expect
  image windows to appear whatever the flag says.

## What this does not say

Nothing here is a measurement of the plugin **running**. Every claim above comes from the four
Java files, the pom, the install's `jars/` directory, ij1 1.54p's own source, two web pages, and
TurboReg's own bytecode — so it pins what the run *should* produce and cannot confirm that it
does. **TurboReg is installed but has never been loaded**: its classes are Java 8 and its three
methods exist, which is necessary and not sufficient. The first thing the run
may falsify is the output manifest: a stage that throws writes fewer than 15 files, and
`saveToTracesFile` swallows its exception into `log.info` before handing it to
`IJ.handleException`, so a missing `.traces` is a log line rather than a failure.
