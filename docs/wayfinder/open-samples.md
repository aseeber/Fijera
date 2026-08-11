# `File ▸ Open Samples` — 42 leaves, 3 separators, 18 rows that open, 18 that refuse

What [#47](https://github.com/aseeber/PyFiji/issues/47) put on screen, what it found
there that its own ticket said was not, what
[#48](https://github.com/aseeber/PyFiji/issues/48) then put on disk, what
[#49](https://github.com/aseeber/PyFiji/issues/49) opened out of it — the first row here
with an observable at all, matched against Fiji's whole recorded cell on both specimens —
what [#50](https://github.com/aseeber/PyFiji/issues/50) opened after it, which is **every
remaining row that can open**, and what
[#51](https://github.com/aseeber/PyFiji/issues/51) corrected and handed on to close
[#45](https://github.com/aseeber/PyFiji/issues/45).

**After #50 nothing in this submenu is silent.** Twelve rows run — eleven images and the
cache row — twenty-five name a decoder PyFiji has not got, and five are macro files ij1
itself answers with a script path. `executer.NotBuilt`, which answered ten rows here a
ticket ago, now answers none.

**Seventeen and twenty since [#52](https://github.com/aseeber/PyFiji/issues/52)**, which
built `CompositeImage` and the RGB48 read: five composite rows opened and
`HeLa Cells (48-bit RGB)` went from two reasons to one. Sixteen images, the cache row,
twenty named refusals, five macros.

Assets: [`open-samples-menu.tsv`](open-samples-menu.tsv) (one row per menu index, 45 of
them) and [`open-samples-quirks.tsv`](open-samples-quirks.tsv), both written by
`tools/open_samples_reference.js` in one read-only Fiji launch — plus
[`open-samples-digests.tsv`](open-samples-digests.tsv) from
[#48](https://github.com/aseeber/PyFiji/issues/48), which is the 36 samples' own bytes
pinned by SHA-256 (`tools/samples_survey.py`, one network run, no Fiji).

## The finding: three separators, where two documents said none

#45's spec and #47's ticket both open with *"No separators anywhere in this submenu"*,
stated as a measured fact. The submenu has **three**, at indices 30, 32 and 39 of 45.

The premise came from [`command-inventory.tsv`](command-inventory.tsv), and at the time
**that file could not hold a separator**. `tools/command_inventory.js` walked every menu
leaf in Fiji and did

```js
if (label === "-") { separators++; continue; }
```

so its 101 separators arrived as one number in the env table and none of them as a row.
A submenu's shape was unmeasured there by construction, and a table with no separator rows
looks exactly like a menu with no separators. This is CONTEXT.md's **thirtieth** standing
caution and a hazard in [`../agents/measuring.md`](../agents/measuring.md).

> **The filter is gone** ([#65](https://github.com/aseeber/PyFiji/issues/65)). Every
> structural item is a row, `kind` distinguishes `separator` from `item`, and `idx` is the
> row's position inside its own menu — so the whole-tree reference and this submenu's own
> walk now agree on the shape as well as the labels, and
> `tests/test_open_samples.py::test_the_forty_five_rows_are_the_inventorys_own_order`
> asserts all 45. The caution stands on its own merits: what made it worth writing down
> was that the asset could not express the fact, not that this particular filter existed.

Two readings contradicted the premise *before* anything was measured, and both were
already in the repository:

- **`Menus.java:114-116`** — three consecutive lines, no condition on any of them:

  ```java
  Menu openSamples = getMenu("File>Open Samples", true);
  openSamples.addSeparator();
  addPlugInItem(openSamples, "Cache Sample Images ", "ij.plugin.URLOpener(\"cache\")", 0, false);
  ```

- **[`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §4** — this submenu at **32 → 45** items.
  Thirty props rows + one separator + `Cache Sample Images ` is exactly 32, and 42
  measured leaves + 3 separators is exactly 45. The arithmetic was sitting in a table
  nobody cross-checked against the leaf count.

Worth stating as a habit rather than as an incident: a claim that is an **absence** needs
an asset that could have shown the presence. Three of #47's own acceptance criteria were
written on the wrong side of that.

## The shape, measured

| indices | rows | source | standing |
| --- | --- | --- | --- |
| 0–29 | the thirty `open01`–`open30` rows, unmoved | `IJ_Props.txt:442-471` | transcription |
| 30 | a separator | `Menus.java:115` | transcription |
| 31 | `Cache Sample Images ` | `Menus.java:116` | transcription |
| 32 | a separator | Fiji | measured |
| 33–38 | six absolute-URL rows | Fiji | measured |
| 39 | a separator | Fiji | measured |
| 40–44 | five `.ijm` macro rows | Fiji | measured |

Only the source can say which separator is ij1's — the measurement records three
identical rows. That is why `menus.CODE_ROWS` (transcribed, cited to the lines that add
the rows) is a different table from `menus.FIJI_SUBMENU_ITEMS` (scaffolding, measured),
and why `submenu_items` reads them in ij1's own order: props rows, then `CODE_ROWS`, then
Fiji's. Get the order wrong and the submenu still has 45 rows.

**`menus.FIJI_SUBMENU_ITEMS` is gone** ([#68](https://github.com/aseeber/PyFiji/issues/68)).
The distinction the paragraph above draws is the right one and it outlived the tables: ij1's
separator and `Cache Sample Images ` are added by `menus.add_menu_bar` at the lines that add
them (`Menus.java:115-116`), and Fiji's thirteen come from `plugins/Samples_-2.0.3.jar`,
`plugins/TopoJ_-2.0.1.jar` and five `.ijm` files in an install — so with no install ij1 shows
32 rows too, and the measured thirteen live in `tests/fiji_rows.py` where
[#69](https://github.com/aseeber/PyFiji/issues/69)'s jar read will replace them. The order
is still ij1's own and still what puts the separators where Fiji draws them.

Two other facts the run pinned:

- **Fiji moved nothing.** Index N of the screen is `open<NN>` of the file for all thirty,
  and the props value is read in the same run as the control. `open31` is the first
  missing key, which is where `addSubMenu`'s loop breaks (`:477-478`).
- **`images.location` is `http://imagej.net/images/`**, read out of the running Fiji.
  #48's `imageURL` arithmetic rests on it and its criterion is that the preference is
  read rather than hard-coded; having the value committed means that ticket needs no
  launch of its own to check itself.

## The two load-bearing trailing spaces

`Cache Sample Images ` and `Spirals `. `Menus.getCommands()` is keyed by the exact menu
text, so a tidied label is a command that can never be looked up — and ij1 uses exactly
this to disambiguate duplicates (`Plugins ▸ Shortcuts` has `Add Shortcut... ` for the same
reason). Nothing on this path trims. The measurement gives them their own `trailing`
column, because a trailing space in a TSV cell is invisible on inspection.

## `Blobs`, and the third accelerator to reach a command

`open04="Blobs[B]"`. The `B` is **uppercase**, which `Menus.convertShortcutToCode` encodes
as key code + 200 — the encode is `:1587`, inside the method at `:1553-1594`, and the
unpack a thousand lines *earlier* at `:542`, in `addSubMenuItem`. So the row becomes the
label `Blobs` with Ctrl+Shift+B. Fiji's own `MenuShortcut` reports `getKey()==66` and
`usesShiftModifier()==true`, which is the measurement that validates
`menus.parse_plugin_item` rather than the other way round.

It is the only accelerator this submenu declares. `tools/command_survey.py`'s keys pane
printed 1 running, 2 refusing and 29 reaching nothing out of 32 bound when #47 wrote this —
so `Blobs` was the **third** of PyFiji's accelerators to reach a command at all and the
second to reach one that *refuses*, after `Ctrl+Z` (runs) and `Ctrl+Shift+H` (refuses).
#47's *"second of this menu's twenty-six declared accelerators"* is not restated here:
PyFiji binds 32 and Fiji's shortcut table holds 57, so nothing measured produces 26 and the
phrase cannot be checked.

> **`Ctrl+Shift+B` runs as of [#57](https://github.com/aseeber/PyFiji/issues/57)**, which
> built the `Blobs` row — so the pane reads **2 running, 1 refusing** and `Blobs` is the
> *second* accelerator to reach a running command rather than the second to reach a refusal.
> The count is the tool's; read it from the tool.

## The refusal that names PyFiji's gap instead of ij1's class

The existing named refusal says *"ij1 answers this row with `<class>`"*. For all 36 image
rows here that class is `ij.plugin.URLOpener` — one 25-line arm that #45's later tickets
transcribe — so for 25 of them the message would be true about ij1 and useless about
PyFiji. `executer.NeedsMechanism` names the missing piece instead:

> `<<PyFiji: Blobs is not transcribed — PyFiji has no GIF decoder yet>>`
>
> (`Blobs` opens as of [#57](https://github.com/aseeber/PyFiji/issues/57); the surviving
> example is `Image with Overlay`, whose message names `TextRoi` bounds from font metrics.
> The line is kept as written because what it illustrates is the *shape* of the message, and
> that has not moved.)

The class was `NeedsDecoder` here until [#58](https://github.com/aseeber/PyFiji/issues/58).
The table below is why it could not stay: the four gaps struck through are closed, and
[#57](https://github.com/aseeber/PyFiji/issues/57) closes the three remaining ones that
really *are* decoders — leaving two rows waiting on AWT font metrics, which is not a decoder
by any reading. `CONTEXT.md`'s thirty-second caution has the full argument; the message
above is unchanged, because the **argument** was always the gap and only the class name said
"decoder".

Twenty-five rows take it and keep it, because they are out of #45's scope permanently:

| gap | rows | why PyFiji has nothing |
| --- | --- | --- |
| JPEG decoder | 11 | `Toolkit.createImage` (`Opener.java:700`, reached from `case JPEG` at `:353`) — no ij1 source to transcribe. **Matched bit-exactly** (#53); the build is [#57](https://github.com/aseeber/PyFiji/issues/57) |
| GIF decoder | 4 | the same call; see below. **Matched bit-exactly**, palette included (#53) |
| PNG decoder | 1 | `openUsingImageIO` (`:749`, the read at `:754`), reached from `case PNG` at `:359`. **Matched bit-exactly** (#53) |
| ~~DICOM decoder~~ | ~~1~~ | **Built** (#55). `Cardio (RGB DICOM)`, and the 6118 lines were 978 of decoder plus a 5126-entry tag table — [`dicom.md`](dicom.md) |
| ~~pixel-value calibration~~ | ~~1~~ | **Built** (#55). `CT (16-bit DICOM)`, whose `.dcm.zip` holds a **TIFF** (#51) — two fields of an ImageJ description |
| `TextRoi` bounds from font metrics | 2 | **not** a ROI decoder — that is built (#54). Both rows hold a `TextRoi`, whose bounds AWT re-measures. `HeLa Cells (48-bit RGB)` used to need `CompositeImage` too; [#52](https://github.com/aseeber/PyFiji/issues/52) built that **and** its RGB48 read, so one reason is left |

> **The `CompositeImage` row of this table is gone, and it held six.** #52 opened five and
> took `HeLa Cells (48-bit RGB)` from two reasons to one, so the counts above are 16 open
> and 20 refusing rather than 11 and 25 — and **18 and 18 since
> [#55](https://github.com/aseeber/PyFiji/issues/55)**, which built both `.dcm.zip` rows.
> #52's own criterion predicted 17 and 19; the
> difference is that row, which #54 made refuse on its overlay rather than open without it.

Every citation in that table is the **warm** path's, which is the one #45 measured. The
cold path reaches different methods for the same formats — `openJpegOrGifUsingURL`
(`:668-677`) and `openPngUsingURL` (`:679-696`) — and **no sample row** in the reference goes
through them. One row elsewhere does: `File ▸ Import ▸ URL...`, which
[#56](https://github.com/aseeber/PyFiji/issues/56) built, and the two methods are not the
warm pair with a different argument — the first is two lines where `openJpegOrGif` is forty
([`import-url.md`](import-url.md) §2).

11 + 4 + 1 + 1 + 1 + 6 + 2 = 26 over 25 rows, because HeLa is counted twice and its message
names both.

**`.gif` does not reach ij1's own GIF reader.** `openCachedImage` sends it to
`openJpegOrGif` — the JPEG path — with the reason in the source, verbatim:
*"ij.plugin.GIF_Reader does not correctly handle inverting LUTs"* (`Opener.java:536`). So
the GIF ticket starts from `com.sun.imageio`'s decoder and not from `GIF_Reader`, and 15
of the 16 JDK-delegated rows are one question rather than two.

**The gap table is a list and not a derivation, deliberately.** Sixteen of the 25 could be
read off the argument's final extension, and that would cite the wrong dispatch:
`openURL`'s extension chain (`:455-473`) is the **cold** path, and #45's finding is that
every measured row returned from `openCachedImage` before a socket opened. On the warm path
ij1 sniffs the file's first bytes (`Opener.getFileType`, `:1304`) and the only extension it
tests is `.gif`.

The remaining nine have no derivation to be wrong about. A final-extension test lumps the
two `.dcm.zip` rows in with the **nine** `.zip` rows #45 builds, and the extension separates
none of the six `CompositeImage` rows from those nine either.

**On one of those two rows the extension test would have been right, and that is the
sharpest version of this warning** (#51). `ct.dcm.zip` holds `ct.dcm.tif` — first four bytes
`MM\0*`, a big-endian TIFF — so `CT (16-bit DICOM)` belongs *with* the nine and opens through
`openTiff` today, on 21 of its 23 keys. `cardio.dcm.zip` holds `Cardio.dcm` with `DICM` at
offset 128 and really is one. The lesson is not that extensions are unreliable; it is that
the derivation and the name were both guesses, and only the bytes settle it.

That gate has **two** arms, and the six do not all take the same one:
`URLOpener.java:42-43` is `fi.fileType==FileInfo.RGB48`, which is how
`HeLa Cells (48-bit RGB)` reaches it, while `:44` needs `getNChannels()>1` **and** a
description containing `mode=`. #50's *"on the description, not the count"* is about that
second arm, where the count is a conjunct rather than the discriminator — and it is worth
being exact, because a transcription that tested only the description would miss HeLa and
one that tested only the count would take the wrong branch for it.

The other twelve — the eleven rows #45 builds, plus `Cache Sample Images ` — kept the
class-naming refusal at #47. It stayed truthful precisely because the class was genuinely
not there yet, and the assertion over those twelve was written to fail the moment it
stopped being: it did, three times, at #48, #49 and #50, one row then one row then ten. It
now reads the other way round — `test_no_sample_row_keeps_the_class_naming_refusal` — and
what it says is that `NotBuilt` answers nothing in this submenu any more.

## The five macro rows are silent for a different reason from Import's forty-one

Both are labelled, enabled and registered against nothing. The absence is not the same:

- `File ▸ Import`'s forty-one Fiji rows have **no command-table entry at all**, so nothing
  in ij1 names anything for them.
- these five **do** have an entry, and it names a **macro file** —
  `script:File/Open_Samples/Spirals_.ijm`. ij1 is not silent about them; what it says is
  not a class. That is also why #43's inventory recorded them as `origin=NOT_LOADED`: the
  classifier tried `Class.forName("script:File/…")`.

Reaching them means `Executer.runCommand`'s macro fallback (`:153-184`), which is on
`ij1/executer.py`'s not-transcribed list.

## What the counts moved to

| | before #47 | after |
| --- | --- | --- |
| leaves PyFiji shows | 205 | **246** |
| of Fiji's 1065 leaves, on screen | 176 | **218** |
| registered commands | 53 | **90** |
| commands that run | 18 | **18** |
| submenus that are one `(contents)` row | 29 | **28** |
| rows behind those placeholders | 491 | **449** |
| accelerators bound / reaching a command | 31 / 2 | **32 / 3** |

Nothing new runs, which is the ticket's shape: this is the registration half, so it needs
neither a sample byte nor a network and `tools/command_survey.py --check` still exits 0
with no Fiji present.

`tools/command_survey.py` had to learn the second refusal class to keep those numbers
honest: two panes computed "built" as `f.__name__ != "NotBuilt"`, which would have
reported 43 commands running where 18 do. It is one `is_built` helper over a
`REFUSALS` tuple now, so a third refusal cannot silently inflate the count.

**And a fourth way to inflate it survived until [#141](https://github.com/aseeber/PyFiji/issues/141)**,
which is worth reading beside the sentence above: a class registered under many labels counted
as built for all of them, so eleven rows read as running and raise. This submenu is where the
fix's *scope* is decided — `is_built` asks the owning module's `BUILT_LABELS` only for labels
that module's `MENU_ROWS` declares, and these 36 come from `register_open_samples`' loop over
the command table instead. Naming them in a tuple would be the typed list ADR 0014:147 forbids.

## `Cache Sample Images ` — 36 files, and the row with no observable (#48)

The one row here that opens no image. It fills the cache every other row then reads
from, which is why #45's whole Open Samples measurement is a **warm** one: every image
row records `img.fi=<fiji>/samples/…|<url>` because this row had already run, and
`openCachedImage` (`Opener.java:526-538`) returns before a socket opens.

**Its observable is `-`, and that is the difficulty.** #43's effect reference has a
column for every kind of change a Fiji command makes to the running application, and
this row moves none of them: no image, no window, no title, no preference. So *"the
observable matched"* is not available, and an assertion that nothing happened would pass
against an empty method just as happily. The row is evidenced by decomposition into
three parts instead, which is #48's own framing and now
`tests/test_cache_samples.py`'s (70 tests — the repository's *own* size moved out to
`tests/test_tracked_size.py` at
[#117](https://github.com/aseeber/PyFiji/issues/117), where the pre-commit hook that
enforces it lives):

| part | ij1 | evidence |
| --- | --- | --- |
| the name list | `getSampleImageNames`, `:185-204` | 36 names against the committed inventory's `entry` column, no network |
| the URL arithmetic | `imageURL`, `:108-110` | all 36, both branches — 30 relative, 6 already absolute |
| the download loop | `cacheSampleImages`, `:152-183` | the bytes, against a committed digest table |

### The bytes are 63.0 MiB, not the 24.1 MB three tickets claim

#45, #48 and #51 each say *"24.1 MB against a 5.8 MiB repository"*, and #45 and #48 also
say *"64 MB of downloads"* within a few lines of it. The second figure is the right one:
the 36 files total **66,067,704 bytes — 63.0 MiB**, measured, against the **5.8 MiB of
tracked content** the repository held at the time (7.67 MiB by
[#58](https://github.com/aseeber/PyFiji/issues/58); `samples_survey.TRACKED_BYTES` is the
live figure and a test re-measures it). So the samples are several times the repository
rather than the fraction "24.1 MB" implied, and
ADR 0012's refusal of a 15.1 MB dependency carries *further* than the ticket thought.
`test_the_table_totals_the_size_that_kept_it_out_of_the_repository` pins the exact
number, because it is a property of 36 files whose digests sit beside it — a wobble means
one changed upstream, which is a finding rather than a tolerance.

### The cross-check: nothing has changed upstream since July

The team's install still holds the 36 files ij1's *own* `Cache Sample Images ` wrote when
#43's effect reference clicked it. A fresh fetch through PyFiji's transcription is
**byte-identical on all 36** — `tools/samples_survey.py --check --fiji-dir <install>`
reports `36/36 identical`. That is the strongest form this cross-check could take: two
independent clients, a day apart, same URLs, same digests. And it is not left in prose:
[`open-samples-digests-env.tsv`](open-samples-digests-env.tsv) carries it as a row called
`WHAT AGREED WITH THIS TABLE`, which is CONTEXT.md's thirty-first caution obeying itself.

The pane takes a path rather than holding one because an **omitted** cross-check must not
read as a passing one. With no `--fiji-dir` it prints *"not run"* and says so; with one, it
now returns non-zero on an absence as well as a mismatch — it read `return 1 if differ
else 0`, so a `0/36 identical` run exited 0, which is the exact failure the pane exists to
refuse.

### ij1 has no existence check, and that is reproduced

`:166-181` downloads every one of the 36 unconditionally, so clicking the row twice
fetches 63 MiB twice. A reimplementation that skipped existing files would be better
software and a worse transcription; ADR 0005 makes the running Fiji the target, and
`test_a_second_click_downloads_everything_again` is the tripwire that keeps it that way.
The *test fixture* does top up only what is missing — but through `download` rather than
through `cacheSampleImages`, because repairing a build tree is not the same act as
clicking the row, and the difference is worth keeping visible.

### Three smaller things the source says and the ticket did not

- **`download(url, null)`** (`:169`) — the second argument is a display string *and* a
  flag. Null suppresses both of `PluginInstaller.download`'s status lines (`:167-168`,
  `:177-178`), so the only status this row ever shows is its own `i+1/n (name)`.
- **The escape poll is at the end of the loop body** (`:179-180`), so the file being
  fetched when escape is pressed is still written before the break. `IJ.resetEscape()` at
  `:165` is what stops a stale flag from a previous command killing this one on its first
  pass.
- **`mkdir`, not `mkdirs`** (`:159`) — a missing *parent* is a failure ij1 reports through
  `IJ.error` and returns from, not a tree it builds for you. And the report is the
  one-argument `IJ.error(String)`, so the dialog title is `"ImageJ"`; `download`'s is the
  two-argument form titled `"Plugin Installer"`.

### One divergence, declared and paid for

In ij1 the five `.ijm` rows fall out of the walk at the **parse** (`:199`), because their
command value is `script:File/Open_Samples/Spirals_.ijm` and the quote-split yields one
field. In PyFiji they fall out one guard earlier, at `:197`: no props value and no
measured *class* backs a row whose command is a macro file, so `menus` has no entry for
them at all and #47 deliberately left them silent rather than invent one.

The parse guard is therefore live code the walk cannot reach today. Rather than leave it
uncovered, `test_the_quote_split_drops_a_macro_row` feeds it the five values **Fiji itself
held** for those rows, out of `open-samples-menu.tsv`'s `entry` column — which is the only
place PyFiji has them.

### What the counts moved to

| | after #47 | after #48 |
| --- | --- | --- |
| registered commands | 90 | 90 |
| commands that run | 18 | **19** |
| rows that answer a click with nothing | 156 | 156 |

One row moved from refusing to running, and nothing else moved — which is this ticket's
whole shape. `tools/command_survey.py --check` still exits 0 with no Fiji and no sample
bytes, because everything it reads is a committed TSV.

## `Bat Cochlea Volume` — the first row that opens an image (#49)

The tracer bullet of #45, and the first row of this submenu whose observable is not empty:
a 121x154 8-bit stack of 114 slices titled `bat-cochlea-volume.tif`, in a window at
`1576,153` 153x236, and **the whole of Fiji's recorded cell** — 21 keys, in the reference's
own order, byte for byte, against the 8-bit specimen *and* against the 16-bit one.

It is the simplest of the eleven on purpose. No calibration, no LUT, no properties, no
`setSlice`, no absolute URL, no zip-entry surprise — so everything that fails here fails
for one reason.

### The assertion is absolute, and that is ADR 0014's own argument

The obvious test for an invariant row is *"the observable is the same on both specimens"*,
and it is **vacuous**: that is a property of PyFiji, and a row that does nothing satisfies
it for free. So what is asserted is PyFiji's whole observable against Fiji's cell for A,
and separately against its cell for B. Cross-specimen identity stays Fiji's property,
established once in the `tier` column and never re-derived from this side.

Making that possible needed two things PyFiji did not have, both now in
`tools/command_survey.py` — which is where they go because `prefs.load()` may run once per
process and that module already boots PyFiji:

- **`precondition(which, dir)`** — ADR 0014's fixed rich pre-state, rebuilt from
  `command_effects.js`'s own **formula** rather than from a committed file. Eleven of its
  thirteen terms match Fiji's `pre_a`/`pre_b` columns exactly, the specimen-relative ones
  included: the threshold at 20% and 78% of each specimen's own range (`51-199` and
  `61259-62009`) and the pixel edit (`18>19` and `61013>61014`). Two do not — `clip=16x16`
  needs a clipboard and `rt=2` a `ResultsTable`, and PyFiji has neither — so both read
  `none` and the test asserts that **exactly** those two differ.
- **`observable(keys)`** — the reference's 41 keys in the reference's own order, with the
  27 PyFiji could answer at #49 named in `PRODUCED` — 28 since #50 added `img.prop` —
  and the rest raising `Unmeasured`. That
  raise is the point: a cell naming a key nobody taught the serialiser to emit must
  **fail**, not quietly be compared 20 fields out of 21.

### `img.win` is the one field that is not a read

Twenty of the twenty-one keys ask PyFiji a question. `img.win` is
`java.awt.Window.getBounds()` — the **decorated AWT frame** — and PyFiji's image window is
frameless, so there is nothing to read. What is reproduced is ij1's arithmetic, in
`ij1/image_window.py`, and every term of `1576,153,153,236` comes from somewhere:

| term | where it comes from |
| --- | --- |
| base `1552,121` | `dialogpos-env.tsv`'s `ijframe bounds 1552,0 625x116`, then `ybase = y + height + 5` (`ImageWindow.java:189,195`) |
| `+24,+32` | two cascade steps of `XINC, YINC` = `12, 16` (`:37-38`, `:212-213`) |
| `153` wide | `max(121, 80) + 2*(8+3) + 2*HGAP` — the selector's preferred width, the frame inset and the small-image margin |
| `236` tall | `31 + 11 + 8 + 2*VGAP + 154 + 22` — decoration, info-line band, the two gaps, the image, the stack band |

**This row is the one that proves the margin rule against a real sample.** 121 px of image
is 7 short of `MIN_WIDTH`, and `(int)((128 - 121)/2.0)` truncates to **3** — so the frame is
`+32` where every wide image gets `+26`. The three cases #36 measured cannot show it: 64 px
is 32 a side exactly and 1434 px gets none. Five cases close with residual 0 now, and the
fifth is this reference's own 16x16 `second` at `154,92`, which is the only evidence either
margin's *height* half has.

One ordering inside the cascade decides two more keys, and it reads backwards.
`WindowManager.addWindow` runs at `ImageWindow.java:103` and `setLocationAndSize` at `:130`
— so when `:177`'s `if (getWindowCount()<=1) xbase = -1` fires, the count **includes the
window being placed**. Read as "no windows are open" and every image lands on top of the
first. The same order is why the row's cell says `undo=0`: `addWindow` reaches
`setCurrentWindow`, whose `Undo.reset()` (`WindowManager.java:48`) clears the slot the
precondition armed.

### Four digest functions, and two of them have a rule that is invisible on this row

- **`img.px`** is one running SHA-256 over every slice's pixels — and over **big-endian**
  shorts, because `ByteBuffer.allocate` is `BIG_ENDIAN` and the reference never changes it.
  `Bat Cochlea Volume` is 8-bit and cannot show it; the 16-bit specimen can, and its
  recorded `95e1f19c` is `fd623a5b` if the byteswap is forgotten.
- **`img.labels`** joins the slice labels with `|` — and a null label contributes the four
  characters `null`, because Java's `+` on a null reference appends them. 114 unlabelled
  slices hash `"|null" * 114`, which is `aecd27a1`. Reproducing that from first principles
  is how the rule was confirmed rather than assumed.
- **`img.lut`** has three shapes and PyFiji reaches one: `none` for a processor with no
  colour model, `direct` for a `ColorProcessor`, and `256:<digest>` for everything else —
  where the digest is 256 reds, then greens, then blues, not the interleaved triples a
  palette is stored as. Invisible on a grey ramp, where the three columns are equal.
- **`img.ovl`** is `count;type:x,y,w,h`, and `none` rather than `0` for an absent overlay.

And one encoding runs under all of them: every numeric cell was built by **JavaScript**
string concatenation, so an integral `double` printed without a decimal point.
`img.dmax=255`, never `255.0` — which is a whole class of comparison failure with one
cause.

### `openZip` reads one entry, then renames the image after the archive

`Opener.openZip` calls `zis.getNextEntry()` **once** (`:1033`) and never again, so a zip
holding ten TIFFs opens as one image. Its javadoc says *"a single TIFF or DICOM"* and the
singular is the whole specification. All nine `.zip` sample rows hold exactly one entry, so
the rule is invisible on the evidence and has a specimen built for it instead.

Then `:1069-1076` overwrites `fi.fileName` with the **archive's** name, which is why the
row's cell carries two identities one field apart:

    img.title = bat-cochlea-volume.tif      the entry, from openTiff(zis, name)
    img.fi    = <fiji>/samples/bat-cochlea-volume.zip|http://imagej.net/…/…zip

`img.fi` records a **redacted** root, so a comparison that forgot `<fiji>` compares nothing
and fails on every row for the same uninformative reason. The URL half comes from
`URLOpener:53-56`, whose guard is on the URL being absent **or empty** — and
`TiffDecoder`'s stream constructor sets `url = ""` rather than null (`:90`), so the
or-empty test is the live one and the null test is dead on this path.

### A cache miss refused by name, and #56 discharged the divergence

`openCachedImage` (`Opener.java:526-538`) is the *first* thing `openURL` does, and it
returns before a socket opens — which is #45's finding, and why no ticket after #48 needs
the network for a sample. ij1 returns `null` on a miss and then downloads. PyFiji raised,
and the stated reason was **"what the download produces has never been measured"**.

**That was wrong, and [#56](https://github.com/aseeber/PyFiji/issues/56) is where it came
out.** One cell in #43's reference takes the cold path — `File ▸ Import ▸ URL...`, row 54,
where the sample rows are 11–40 — and its `img.fi=Untitled|<url>` is the cold shape exactly.
The miss now returns `None` as ij1's does and `opener.open_url` carries the chain; see
[`import-url.md`](import-url.md). CONTEXT.md's **thirty-sixth** caution is the failure mode,
and the sharp part is that a test asserted the word *"unmeasured"* appeared in the message —
so the suite certified the claim rather than checking it.

The `.gif` arm (`:536-537`) carries ij1's own reason verbatim — *"ij.plugin.GIF_Reader does
not correctly handle inverting LUTs"* — so a cached GIF goes to the JPEG path. Four rows
reach it and #57 built all four. **`openURL`'s own `.gif` arm avoids `GIF_Reader` too**, by
`Toolkit.createImage(URL)` (`:460-461`), so of ij1's three doors into a GIF only
`File ▸ Open...`'s `case GIF` (`:355-356`) reaches the reader nothing here has read.

### What the counts moved to

| | after #48 | after #49 |
| --- | --- | --- |
| registered commands | 90 | 90 |
| commands that run | 19 | **20** |
| rows that answer a click with nothing | 156 | 156 |

Again one row across the line and nothing else. `tools/command_survey.py --check` still
exits 0 with no Fiji and no sample bytes: the precondition and the serialiser are called by
tests, not by a pane.

**No Fiji was launched to close this ticket.** Everything asserted came out of two committed
references — #43's effect cells and #42's frame measurement — plus bytes already in the
build tree.

## The other ten rows, and the gate that refuses six (#50)

**Seven of the ten matched Fiji's cell on the first run, before a line of #50 existed.**
That is the finding, and it is a statement about #49 rather than about #50: the seam that
ticket built — `precondition`, `observable`, `open_zip`, `FileInfo`, the frame arithmetic —
plus ADR 0012's TIFF reader already carried four plain 8-bit stacks at four sizes, a single
16-bit image, two 24-bit RGB stacks, a fifty-**frame** stack, six calibrations, three
display ranges and ten derived window frames. Nothing was adjusted to make them match.

Three things were genuinely missing, and each is a different kind of gap.

### `img.prop`, the twenty-eighth produced key

`T1 Head Renderings`, `T1 Head (16-bits)` and `Fly Brain` carry an `Info` string in their
TIFF header, `FileOpener.java:290-291` puts it in the property map, and the key is in their
cell — so three whole cells could not be compared at all until `command_survey` could
produce it. Not a subset comparison: `observable` raises `Unmeasured`, which is what made
the gap arrive as three failures rather than as three quietly narrower assertions.

Two things about the formula are easy to get backwards and one of them is invisible on a
passing test:

* **`getProperties()` may return null**, and ij1's javadoc says so (`ImagePlus.java:1673`).
  `properties` is created lazily by the first `setProperty` (`:1664-1666`), so an image
  nobody annotated prints `none` — which is what the precondition's specimen and 33 of the
  36 samples do, and why the key is absent from most cells rather than present and empty.
* **It is `properties`, not `imageProperties`.** ij1 has two maps and `setProp`
  (`:1525-1533`) writes the other one — the string map that survives a TIFF save and that
  `Slice_Label` lives in (`:908`). `getProperties()` returns only the first (`:1674`), so
  `img.prop` is blind to every `setProp` key. Folding PyFiji's `slice_label_prop` in would
  look more thorough and would make all three rows wrong.

The three digests — `a31a0bf0`, `d63f54e8`, `a7b74a34` — were reproduced from the cached
bytes before `prop_string` was written, which is what makes the formula the reference's.

### The `CompositeImage` gate was on the wrong condition

`URLOpener.java:44` is a four-term conjunction and PyFiji tested one term of it:

```java
else if (imp.getNChannels()>1 && fi!=null && fi.description!=null
         && fi.description.indexOf("mode=")!=-1) {
```

The count alone is **not** ij1's condition. A multi-channel TIFF with no `mode=` line in
its ImageJ header is shown as a plain `ImagePlus`, channels and all — so #49's
`if imp.n_channels > 1` would have refused a file ij1 opens. No row of this submenu is
shaped that way, which is exactly why it needed a constructed test rather than a row
(`test_the_gate_needs_the_description_and_not_just_the_count`), and why the divergence
could otherwise have sat there indefinitely.

Reading the description meant giving `FileInfo` two more fields — `description` and
`file_type` — because the gate asks the *FileInfo* and not the image. `description` is the
whole tag-270 string and not the parsed `TiffHeader.props`: ij1 tests it with `indexOf`,
which also matches a `mode=` buried inside another value, and that is the behaviour rather
than the intent.

**`Opener` has the identical test one layer down** (`makeComposite`, `Opener.java:1101-1114`)
and it does not make the gate redundant. Two reasons, both real: `openTiff2` returns early
on the multi-page path (`:1145-1148`) so `makeComposite` never sees a stack, and
`new ImagePlus(String)` copies a `CompositeImage` back into a plain one field by field
(`ImagePlus.java:137-158`) — so even where `Opener` wrapped, the wrap is gone by the time
`URLOpener` looks.

### Five of the six reach the gate; the sixth is refused a layer earlier

| row | channels | arm |
| --- | --- | --- |
| `Confocal Series` | 2 | `mode=composite` |
| `Mitosis (5D stack)` | 2 | `mode=composite` |
| `Fluorescent Cells` | 3 | `mode=composite` |
| `Organ of Corti (4D stack)` | 4 | `mode=composite` |
| `Neuron (5 channels)` | 5 | **`mode=color`** |
| `HeLa Cells (48-bit RGB)` | 3 | `fi.fileType==RGB48` — never gets here |

**`HeLa Cells (48-bit RGB)` is refused during the read**, by `opener.refuse_file_type`,
because ADR 0012's reader has no RGB48 branch to get it as far as the gate. So #50's own
criterion — *"the gate … refuses by name for all six rows that reach it"* — is met for the
five that reach it, and the sixth is refused one layer up with a message naming RGB48 and
`CompositeImage` both. Worth recording rather than glossed: before this ticket that row died
inside `ArrayPlanes` with *"expected a 2-D plane … got 4 dimensions"*, a true sentence about
the wrong subject.

ij1 reads RGB48 as a three-slice 16-bit stack labelled Red/Green/Blue with
`setDimensions(3, 1, 1)` (`FileOpener.java:116-137`) and then composites it twice — once
inside `FileOpener` (`:135-146`) and again in `URLOpener` (`:42-43`). The first arm of the
gate is transcribed against the real `FileInfo` field and is inert today, which is the same
treatment `openZip`'s `:1070` gets: it goes live the moment an RGB48 reader lands rather
than being dropped and re-derived then.

**And that row's cell is not out of reach**, which is worth #51 knowing: a `CompositeImage`
does not touch pixels, so the `img.px` and `img.w/h/bd/n/dims` recorded for `HeLa Cells`
would all hold for the plain three-slice stack. What the wrap changes is `img.lut` — the
per-channel LUTs — which is what #51 is for.

> **[#52](https://github.com/aseeber/PyFiji/issues/52) built the read, and this section's
> table is now history in two places.** `opener.refuse_file_type` is gone with its one arm,
> `opener.rgb48_channels` reads the three interleaved samples into three channels, and the
> row reaches the gate's first arm — where the wrap is `IJ.COMPOSITE` hard-coded at `:43`
> rather than the description's mode, so a 48-bit RGB TIFF saying `mode=color` is blended
> here even though `FileOpener.java:138-141` honoured that line one layer down.
>
> The prediction above held: the row's `img.px`, `img.w/h/bd/n/dims` and `img.labels` all
> match Fiji's, asserted in `tests/test_composite_image.py` §5. **The row still does not
> open**, one layer further on — its overlay holds a `TextRoi`, which #54 decided refuses
> the whole open — so its `executer.OPEN_SAMPLES_GAPS` entry names the font metrics
> [#60](https://github.com/aseeber/PyFiji/issues/60) owns and no longer names RGB48.
>
> One thing above is also wrong about the labels, and hela-cells is the file that shows it:
> `:122-124`'s `Red`/`Green`/`Blue` are hard-coded in `FileOpener.open`, which never enters
> `openStack` — so the header's own `sliceLabels` are **not** applied, and hela-cells carries
> exactly one (`"Red"`). Applying them would have given `|Red|null|null` where Fiji records
> `|Red|Green|Blue`. The single label goes to the `Slice_Label` prop instead (`:167-168`),
> which `img.prop` cannot see.

### The one piece of arithmetic that is new: a single image is 22 px shorter

`M51 Galaxy (16-bits)` is the only single image among the eleven, and its frame is `+60`
tall where every stack's is `+82`:

| | canvas | frame | difference |
| --- | --- | --- | --- |
| `M51 Galaxy (16-bits)` | 320x510 | 346x570 | +26, **+60** |
| every stack, e.g. `MRI Stack` | 186x226 | 212x308 | +26, +82 |

The 22 between them is `slider_height((SELECTOR_HEIGHT,))` — the band plus its VGAP — and
**nothing in the derivation knows the row's name**. The band comes from `stack_size() > 1`,
which is the same test `ImagePlus.show` uses to pick `StackWindow` over `ImageWindow`, so
the two cases are one function with a different argument. That is the difference between
`test_m51s_window_is_sixty_taller_because_it_has_no_slider_band` passing and it passing for
a reason.

The ten also close the contrast #49 could only assert from one side. `Bat Cochlea Volume` is
121 px wide, 7 short of `MIN_WIDTH`, and `(int)((128-121)/2.0)` truncates to 3 a side — so
its frame is `+32`. All ten rows here are at least 128 and get 0 and `+26`, including
`Tracks for TrackMate (807K)` at exactly 128, which is the boundary an off-by-one would move.

### Four rows that each turn on one line of ij1

* **`Fly Brain` at slice 28 of 57, `T1 Head (16-bits)` at 64 of 129** —
  `imp.setSlice(imp.getStackSize()/2)` for two title prefixes (`URLOpener.java:58-60`).
  Java's `/` truncates and **both stacks are odd**, so 28 and 64 are evidence rather than
  coincidence: the "middle" of 57 is 28, not 29. The guard is on the *zip entry's* name —
  `flybrain.tif`, `t1-head.tif` — not on the menu label.
* **`Tracks for TrackMate (807K)` is `1,1,50`** — fifty **frames**. Its header says
  `frames=50`, so `FileOpener.setCalibration`'s dimension block (`:467-482`) puts them on
  the *t* axis. A reader that assumed pages are slices would give `1,50,1`: the same picture,
  the same digest, one wrong field. ij1's own product test (`channels*slices*frames ==
  stackSize`) is what makes the three keys safe to trust at all.
* **`Sintered Alumina (2.6MB)` is titled `TopoJSample_Sintered_Alumina.tif`** while its
  `img.fi` names `Sintered_Alumina.tif.zip`. Every zipped sample has these two identities
  and on the other fifteen they agree up to the extension, so this is the one row where
  using the archive's name for the title would look right everywhere else.
* **`unit=um` becomes `µm` and `unit=micron` does not.** `Calibration.sanitizeUnit`
  special-cases exactly those two characters, so `Fly Brain` and `Sintered Alumina` read
  `µm` where `First-instar brain (6.3MB)` reads `micron`. Without the second row the rule
  would look like *"normalise anything micrometre-ish"*, which is what a reimplementation
  invents.

### The calibration field order the ticket has backwards

`img.cal` is `pixelWidth, pixelHeight, pixelDepth, unit, fps, frameInterval, getFunction()`
— **fps fifth**. #50's prose says *"the frame interval and the fps"*, and the reference
settles it: `Malaria Sporozoites` records `7.000007000007` in field five and `0` in field
six. `Tracks for TrackMate` is the only row with both non-zero, which is what makes the pair
separable on the evidence rather than by reading.

The pixel sizes are `1.0/(num/den)` over the resolution tag — two divisions, not one, for
the reason `opener._reciprocal` gives — which is why `T1 Head`'s 666666/1000000 reports
`1.5000015000015001` and not `1.5`.

### And the display range comes from two different places

* `T1 Head (16-bits)` (`min=3.0 max=521.0`) and `Sintered Alumina` (`0.0`/`4095.0`) have it
  in their ImageJ description, and the header **wins over** the autoscale that already ran
  (`FileOpener.java:453-461`).
* `M51 Galaxy (16-bits)` has neither line, so its `0..10106` is slice 1's own extent
  (`Opener.java:905-911`) — and being a single-image file, slice 1 *is* the stack.

The guard is on **both** values being zero, so a legitimate 0..0 image keeps the autoscale.
`Sintered Alumina` is the row that shows it is not `min!=0`: its recorded minimum is 0.

### Two defects a review found that no test could have

Both are in the same field, and both are the shape #43's reference cannot see: `fi.file_type`
is written by PyFiji and read by PyFiji, so nothing in `command-effects.tsv` disagrees with a
wrong value.

* **`GRAY16_UNSIGNED` is 2, and 1 is `GRAY16_SIGNED`** (`FileInfo.java:15,18`). The first
  transcription said 1 — the obvious guess, off by one into a type that means something else.
  `CONTEXT.md`'s twenty-eighth caution is exactly this, and the test that should have caught
  it was comparing `opener.TYPE_GRAY16_UNSIGNED` against itself. It now compares against a
  table of all twenty-one numbers typed out from the Java, which is the only form of that
  test that can fail.
* **A float TIFF was typed as 8-bit grey.** The first `_file_type` had two steps — bits then
  samples-per-pixel — and sent everything but 16 bits to `GRAY8`. ij1 has three: `bits==32`
  gives `GRAY32_INT` and then **SampleFormat** upgrades it to `GRAY32_FLOAT`
  (`TiffDecoder.java:542-543`). ADR 0012's reader opens float TIFFs, so this was live; no
  `File ▸ Open Samples` row is one, which is why it took a reading rather than a run.

Both are mutation-tested now, along with the description gate and the mid-slice division.

### And the survey tool now counts this submenu on its own

#50's ninth criterion asks that *"the survey tool reports twelve registered rows and
twenty-five named refusals under this path"*, and until it was checked the tool reported no
such thing — the closest was a global `runs 30`, which cannot say whether one submenu is
finished. So `pane_pyfiji` gained a line, and it is an **assertion** rather than a note:

```
== open samples: the one submenu whose scope is a milestone ==
  42 rows: 37 run, 0 refuse by name, 5 answer with nothing
  ok    every one of the 42 rows answers a click, or is one of the 5 macro rows …
```

The line read `35 run, 2 refuse by name` until
[#60](https://github.com/aseeber/PyFiji/issues/60), and 12/25, 17/20 and 19/18 before that.
It is the tool's own arithmetic over `executer`'s two dictionaries, so it moves when they do —
which is why the assertion is on the printed line and not on a recomputation of it.

The three outcomes have to partition the submenu, so a row that stopped being either built or
refused fails `--check` instead of becoming a silent menu entry. That is the property the two
dictionaries in `ij1/executer.py` exist to hold, and nothing else checked it without pytest.

### What the counts moved to

| | after #48 | after #49 | after #50 |
| --- | --- | --- | --- |
| registered commands | 90 | 90 | 90 |
| commands that run | 19 | 20 | **30** |
| rows that answer a click with nothing | 156 | 156 | 156 |
| `File ▸ Open Samples` rows that open an image | 0 | 1 | **11** |
| rows of that submenu answered by `NotBuilt` | 11 | 10 | **0** |

Ten rows across the line at once, which is the largest single move any ticket has made — and
the registration is one loop over the command table rather than eleven lines, so the argument
a row opens with cannot drift from the argument Fiji ran.

`tools/command_survey.py --check` still exits 0 with no Fiji and no sample bytes: the
precondition and the serialiser are called by tests, not by a pane.

**No Fiji was launched to close this ticket.** Everything asserted came out of two committed
references — #43's effect cells and #42's frame measurement — plus bytes already in the build
tree.

## The corrections, and the five decoders handed on (#51)

The closing slice of #45: no rows built, nothing on screen changed, and **the counts do not
move** — which is the point of the ticket rather than a shortfall. What it did was correct
what the previous four invalidated and scope what they measured but did not build. Four of
those corrections turned out to be findings.

### The props-route count was three, and it is twenty-one

Criterion one asked that `ij1/menus.py` stop listing `File ▸ Open Samples` among the
submenus *"not here because nothing has measured them"*. **#47 had already done it** —
wiring the submenu meant removing it, and [`import-sequence.md`](import-sequence.md) carried
the same correction. So the criterion was met before #51 opened.

The sentence was still wrong, in the other direction. It said *"Three other submenus take
the same route"*; `getMenu(path, true)` appears **26 times** in `Menus.java` (`:111`-`:255`),
and `CODE_SUBMENUS` holds five of them. So **twenty-one** other submenus take the props
route, twenty of them unbuilt, and `Image ▸ Lookup Tables` (`:189`) is the twenty-first —
on screen from `SUBMENU_ITEMS`' measured list rather than from the loop.

The original list was never wrong about its three examples; it was wrong to give a count.
Both files are corrected, and the difference matters for planning rather than for accuracy
alone: the props loop is how **most** of ij1's tree is built, and each of the twenty is a
submenu already reachable by the mechanism `File ▸ Import` and this one proved.

### ADR 0012 keeps "no Fiji" and gains "the network once"

[ADR 0012](../adr/0012-reader-packages.md) closed with *"The specimens are committed
(261 KB) so all of it runs with no Fiji."* Still true of Fiji; now qualified, because #45's
fixture fetches 63.0 MiB once.

The qualification **strengthens** the ADR rather than denting it, and that is why it is
written as its own consequence rather than a hedge on the old one. The ADR refused a 15.1 MB
dependency on weight and committed a 261 KB specimen set because it was nothing against the
repository. 63.0 MiB is the same rule reaching the same answer: several times over the whole
tracked tree, for bytes a URL and a SHA-256 pin just as tightly. Two properties keep it
narrow — the bytes
arrive through PyFiji's own transcription of `Cache Sample Images `, so the fetch is
load-bearing rather than scaffolding, and a test whose samples are missing **fails by name
and never skips**.

### The cold path is a published gap — and it has exactly one cell

[`command-effects.md`](command-effects.md) now carries both of this ticket's gaps, beside
each other because they are the same species: a cell that looks like a measurement and is
the absence of one.

**All 36 image rows ran warm.** Every one records `img.fi=<fiji>/samples/…|<url>` — the
directory field is the cache — and the timings settle it against a rate the reference
measured for itself: `Cache Sample Images ` has no existence check, so its 5870 ms *is*
66.1 MB on the wire, 11.3 MB/s, at which `Malaria Sporozoites (9.2MB)` would need 858 ms and
took **105**. `Nile Bend` is the tell rather than the arithmetic: slowest of the 36 and only
eighth largest. And the cache was warm **before** the sweep, not warmed by it — the 30
`open01`-`open30` rows run at rows 10-39 and the cache row at 40.

**Then the finding.** #45's second moved premise said the cold observable is *"not in the
reference"*. It is. `File ▸ Import ▸ URL...` is `URLOpener` with an **empty** argument, and
with no `url=` in the options `getNextString` returns the class's own static default,
`IJ.URL2 + "/images/clown.gif"` (`:18`). `clown.gif` is not one of the 36 — the menu's
`Clown` row is `clown.jpg` — so `openCachedImage` missed and the fetch ran, and that one cell
records `img.fi=Untitled|http://imagej.net/ij/images/clown.gif`. Note the root: `IJ.URL2` is
`http://imagej.net/ij`, where `images.location` is `http://imagej.net/images/`. Two roots on
one host, and this submenu exercises only the second.

So the cache-miss refusal's *stated reason* was wrong, and
[#56](https://github.com/aseeber/PyFiji/issues/56) replaced it with ij1's own `return null`.
What survives of the argument is the narrow half: **one cell on a different row does not
evidence any of the 36 on that path.** It is a GIF, so it evidences the GIF/JPEG arm and the
`img.fi` shape and nothing else; the `.tif` arm is checked against the warm cell for the same
bytes instead (`import-url.md` §7), and the zip, DICOM and PNG arms still refuse by name.

**And 81 rows moved nothing the reference can see**, published alongside: 65 `OK`, 12 whose
effect is outside the JVM, 4 `NOT RUN`. `after=-` is never a passing grade, and
`Cache Sample Images ` is the one this doc already evidences by decomposition.

### `CT (16-bit DICOM)` is a TIFF, and its refusal was a false statement

The sharpest of the four, and it came from opening two archives instead of reading their
names.

| row | archive | single entry | first bytes |
| --- | --- | --- | --- |
| `Cardio (RGB DICOM)` | `cardio.dcm.zip` | `Cardio.dcm` | `DICM` at offset 128 |
| `CT (16-bit DICOM)` | `ct.dcm.zip` | **`ct.dcm.tif`** | `MM\0*` — big-endian TIFF |

Whoever built the second sample converted it and kept `.dcm` in the filename. It resolves
through `openZip` → `openTiff`, the same path as the nine `.zip` rows #45 built, and never
reaches `ij.plugin.DICOM`. Measured: **21 of its 23 keys already match**, and the two that
miss are both fields of the ImageJ description `read_header` recovers whole —
`img.cal`'s seventh field (the file carries `cf=0`, `c0=-32768.0`, `c1=1.0`, a
verbatim `Calibration.setSigned16BitCalibration()`
(`Calibration.java:495-500`) — ij1's signed-16-bit offset, applied because the DICOM header
says `Pixel Representation: 1`, and *not* its Rescale Intercept and Slope of -1024 and 1 —
where PyFiji answers `Calibration.NONE`) and `img.labels` (the metadata's `Labels` is `ct.dcm`).

So the refusal now names those two rather than a 6118-line class the row does not touch, and
the DICOM ticket is **one row**. `test_open_samples_rows.py` §9 holds both ends: the bytes,
and the assertion that *exactly* those two keys differ — which fails the moment someone
builds one without the other.

> **Both are built by [#55](https://github.com/aseeber/PyFiji/issues/55), and the second prediction
> above was wrong.** `img.labels` is **not** the metadata's `Labels`. ij1 puts a lone label in
> the `Slice_Label` **prop** rather than on the stack (`FileOpener.java:162-163` versus `openStack`'s
> `:285-288`, separated by an early return at `:72-73`), and then `ImagePlus(String)`'s copy
> list **drops** the prop (`ImagePlus.java:135-158`). So what Fiji records is the label
> `getStack()` *derives* — `title + "\n" + Info`, whose first line is `ct.dcm.tif` where the
> file's stored label says `ct.dcm`. Four characters, two mechanisms, and only a running Fiji
> settled it — [`dicom-reference.tsv`](dicom-reference.tsv) has the same row opened both ways.
>
> The assertion that *exactly* those two keys differ has fired, as designed, and inverts to the
> whole cell. Three PyFiji defects fell out of it, all older than the ticket — see [`dicom.md`](dicom.md) §4.

`executer.OPEN_SAMPLES_GAPS`' own comment already warned that reading these rows off the
argument's extension would misclassify them. The warning was right and its example was
backwards: for one of the two the extension test would have been **correct**. The lesson is
not that extensions are unreliable — it is that the derivation and the name were both
guesses, and only the bytes settle it.

### The composite divergence, narrowed three ways

#50 handed on that four of the six composite rows left `img.lut` at the grayscale ramp
`256:f3a25aa9` and two moved it to `256:42d2067b`, *"for a reason not yet explicable from
source"*. Still not explained — that is the composite ticket's first job and it stays stated
verbatim there — but three things are now known that were not:

1. **Both digests are identified.** `256:f3a25aa9` is the grayscale ramp and
   `256:42d2067b` is **red**, recomputed from `lutStr`'s own definition. So the two rows that
   moved the key are the two behaving as `CompositeImage`'s default channel-1 colour
   predicts, and the four are the anomaly — arithmetic now, rather than an assertion.
2. **The key is *absent* for the four, not equal to the ramp.** `after` is taken over the
   union of fields either pass moved, and both specimens are greyscale, so a row ending on
   the ramp moved nothing and emits no `img.lut` at all. A transcription that ends grey must
   produce a cell **without** the key; emitting `256:f3a25aa9` would fail the comparison
   while holding the right palette.
3. **`mode=` does not discriminate, so the obvious hypothesis is dead before any code.**
   Read out of each sample's own description: five of the six say `mode=composite`, and
   `Fluorescent Cells` is one of them and went red anyway. Bit depth does not discriminate
   either — 8 and 16 appear on both sides.

What is left standing, restricted to the five rows that reach `URLOpener.java:44`: the two
that went red are exactly the two whose stack is **channels only** (`channels=3, images=3`
and `channels=5, images=5`), and the three that stayed grey each carry z, t, or both.
`HeLa Cells (48-bit RGB)` is channels-only and stayed grey, but it takes the RGB48 arm at
`:42-43` and `FileOpener` has already wrapped it once inside the reader (`:135-146`) — a
different path, not a counter-example. That candidate is written into the composite ticket as
where to start, flagged as unverified.

> **Measured by [#52](https://github.com/aseeber/PyFiji/issues/52), and the candidate above
> is refuted: the divergence is a property of the six *files*, not of `CompositeImage`.**
> Read out of the cached bytes with `tifffile` —
>
> * `FluorescentCells.tif` is `PHOTOMETRIC.PALETTE` and carries a **ColorMap tag** that is
>   exactly the red ramp, so its front processor is red before any wrap:
>   `FileOpener.createColorModel` (`:509-514`) hands the reader that palette.
> * `Rat_Hippocampal_Neuron.tif` has **no** ColorMap and is the only one of the six saying
>   `mode=color`. It carries five per-channel LUTs in its `IJMetadata` tag, the first red,
>   and COLOR is the one mode whose `updateImage` puts a channel's LUT on the front
>   processor — `if (mode==COLOR) ip.setLut(cm)`, `CompositeImage.java:227-228`.
> * The other four have **neither**, and all four say `mode=composite`. COMPOSITE never
>   reaches that branch, so they keep the ramp their reader gave them.
>
> **The reference refutes §4 on its own**: if COMPOSITE installed channel 1's LUT then
> `Confocal Series` would be red too. The two red rows being the two channels-only rows is a
> coincidence of these six files. And point 1 above was half right — `256:42d2067b` is red,
> but *which* red matters: for one row it is the file's palette and for the other the file's
> channel LUT, and `createLutFromColor(Color.red)` produces the same 768 bytes as both, so
> the digest cannot tell the three apart. Only the bytes can.
>
> **What #52 actually had to build was elsewhere.** With the gate neutralised, five of the
> six matched every key except `img.win` — short by 22 or 44 px of frame height, because
> `StackWindow.addScrollbars` gives a hyperstack **one selector per non-degenerate C/Z/T
> axis** where the harness assumed one band per stack. `Mitosis (5D stack)` has three.

### Five tickets, scoped by decoder rather than by class

| | rows | shape |
| --- | --- | --- |
| [`CompositeImage`](https://github.com/aseeber/PyFiji/issues/52) | 6 | **Built. Five opened and the sixth moved to #60** — the measurement refuted its own candidate, and the work turned out to be `StackWindow`'s slider count |
| [JDK-delegated decoders](https://github.com/aseeber/PyFiji/issues/53) | 16 | **research**: is bit-exact agreement with `com.sun.imageio` reachable from Python at all? |
| [ROI decoder](https://github.com/aseeber/PyFiji/issues/54) | 2 | plus every TIFF anywhere carrying a saved selection or overlay. **Built, and it closed neither row** — see below |
| [DICOM](https://github.com/aseeber/PyFiji/issues/55) | **1** | `Cardio (RGB DICOM)`. **Built** — and the 6118 lines were 978 of decoder plus a 5126-entry tag table, so the evidence-per-line warning was mostly about a data file ([`dicom.md`](dicom.md)) |
| [`File ▸ Import ▸ URL...`](https://github.com/aseeber/PyFiji/issues/56) | 1 | `URLOpener`'s 38th row, empty argument, the whole dialog arm — a different submenu |

The JDK ticket carries the largest single share and is the one that must not start by writing
a decoder: these sixteen rows have **no ij1 source to transcribe**, because ij1 hands the
bytes to `Toolkit.createImage` (`Opener.java:700`) and `ImageIO.read` (`:749`, the read at `:754`)
and keeps what comes back. The fidelity target is another implementation's output.

> **Measured, and the prediction here was wrong.** This paragraph read *"for a baseline JPEG
> two conforming decoders may legitimately disagree by ±1 — so the answer may be 'yes for
> PNG and GIF, no for JPEG'"*. It is **yes for all three**:
> [`jdk-image-decoders.md`](jdk-image-decoders.md) reproduces all sixteen rows' `img.px`
> digests with Pillow, bit for bit, and `tools/jdk_decoders.py --check` agrees with this
> submenu's own effect reference 16/16. JPEG is not a tolerance question, because the JDK
> is not running its own IDCT — OpenJDK 8 bundles **IJG libjpeg 6b** and Pillow binds
> libjpeg-turbo, which documents mathematical compatibility with 6b. Two other claims here
> also moved: `Toolkit.createImage` reaches `sun.awt.image.JPEGImageDecoder`, **not**
> `com.sun.imageio` (they share the native library, which is why they agree); and
> `convertGrayJpegTo8Bits` fires on **three** of the eleven, not on all the grey ones,
> because a one-component JPEG arrives from AWT already 8-bit indexed. The one real
> divergence is 4:4:0 chroma subsampling, which no row uses.

### What the counts moved to

Nothing. 90 registered commands, 30 running, 18 rows of this submenu opening an image, 18
refusing, 5 silent — every number identical to #50's. One refusal message changed its wording
and one row moved between gap groups; no row changed which side of the line it is on.

`tools/command_survey.py --check` still exits 0 with no Fiji and no sample bytes, and its
`open samples` pane still asserts that the three outcomes partition the submenu.

**No Fiji was launched to close this ticket.** The four findings came out of the committed
reference, ij1's source in the build tree, and the sample bytes already on disk.

## For the tickets downstream

- **#48 is done.** What it hands on: the 36 names and their URLs are now a function call
  (`url_opener.sample_image_names`, `image_urls`), and the bytes are in the build tree
  pinned by `open-samples-digests.tsv`. Every later ticket that needs a sample's pixels
  fetches nothing — it reads a file and checks a digest. For the record, the three
  subtractions that reduce 45 rows to 36 names, since each is a different mechanism:

  1. **3 separators**, skipped by `menuItem.getActionListeners().length == 0`, with ij1's
     own hedge as the comment: `// separator?`. Not a label comparison — and **redundant
     for these 45 rows**, since an AWT separator's label is `-`, which has no
     command-table entry and would be dropped by the null check two lines later anyway.
  2. **`Cache Sample Images `**, skipped by `label.contains("Cache Sample Images")` —
     substring, so the trailing space does not enter into it.
  3. **the 5 `.ijm` rows**, skipped by `command.split("\"")` giving `items.length != 3` —
     see the divergence above for where PyFiji drops them instead.

  The name itself is `items[1]`. And the six absolute-URL rows are Fiji's rather than the
  props file's, so walking the menu is the only thing that finds them: a transcription
  that read `open01`-`open30` instead would return 30 names and look plausible.
- **#49 is done**, and what it hands on is the apparatus rather than the row.
  `command_survey.precondition` and `command_survey.observable` are how *any* invariant
  row is now asserted — 28 of the reference's 41 keys are answerable, and a cell naming
  one of the other 13 raises rather than narrowing the comparison, so the next ticket
  extends `PRODUCED` and gets told which key to build. That is not hypothetical: it is
  exactly how #50 discovered it needed `img.prop`. `opener.open_zip`,
  `opener.open_tiff_stream` and `opener.FileInfo` are the reader half, and #50 needed
  nothing new from any of them.
- **#50 is done**, and it closes #45's opening half: **every row of this submenu that can
  open, opens.** What it hands on is three things.

  1. The **whole gate is transcribed and refuses**, on ij1's own two conditions rather than
     on a channel count. `url_opener.refuse_composite` names which of the three modes each
     of the five rows asked for, so #51 starts from the file rather than from the code. The
     RGB48 arm is written against `FileInfo.file_type` and inert until a reader lands.
  2. **`HeLa Cells (48-bit RGB)` needs a reader, not a wrap.** `opener.refuse_file_type` is
     where it stops, and `FileOpener.java:116-137` is the fifteen lines that would produce
     the three-slice stack. Its recorded `img.px` and dimensions are checkable against a
     plain stack, because a `CompositeImage` does not touch pixels — so that row can be
     evidenced in two halves, and only `img.lut` needs the wrap.
  3. **A note on the criterion.** #50 asked for the gate to refuse *"all six rows that reach
     it"*; five do, and the sixth is refused a layer earlier for a reason that is PyFiji's
     gap rather than a choice. The table above says which is which.
- **#51 is done, and #45 with it.** All three corrections landed, four of them turned out to
  be findings, and the five decoder tickets are raised — see the section above for each. What
  it hands on is a starting point per ticket rather than a queue:

  1. **[The composite ticket](https://github.com/aseeber/PyFiji/issues/52) starts from a table, not from a hypothesis.** `mode=` is ruled
     out, both LUT digests are identified, and one candidate is left standing and flagged
     unverified. It is also told that a row ending grey must emit **no** `img.lut` key.
  2. **[The JDK ticket](https://github.com/aseeber/PyFiji/issues/53) starts by not writing a decoder.** Sixteen rows, no ij1 source, and a
     question about bit-exactness against `com.sun.imageio` whose answer decides whether the
     follow-on is one ticket or three — or an ADR. **Answered: see below.** The instruction
     was the load-bearing part — it is what stopped sixteen rows being built against a
     baseline that turned out to be the wrong class.
  3. **[The DICOM ticket](https://github.com/aseeber/PyFiji/issues/55) is one row, not two**, and it inherits a contradiction worth an hour:
     `Cardio (RGB DICOM)` records `img.dmax=254` where ADR 0012 established RGB's display
     range is a fixed `0..255` from a field initialiser. One of the two documents is wrong.
     **Answered: the ADR, and it took an hour.** It is right about the *fallback* and wrong
     about *fixed* — `ColorProcessor.setMinAndMax` truncates where the other two processors
     round, and the `254` is that truncation's own witness ([`dicom.md`](dicom.md) §3).
  4. **[The URL ticket](https://github.com/aseeber/PyFiji/issues/56) has one measured cell and it is the cold path** — the only one in the
     reference. Four of its five arms have no cell at all, so they are evidenced from source
     and refused by name where unbuilt. **Done, and the prediction was right about the shape
     and wrong about the blocker**: it was filed blocked on the GIF decoder, and the cold
     `.gif` arm goes to `Toolkit.createImage(URL)` rather than to `GIF_Reader`, so it was
     unblocked from the moment #57 landed ([`import-url.md`](import-url.md) §1).
  5. **`CT (16-bit DICOM)` is looking for a home.** Two fields of an ImageJ description away
     from fully asserted, and belonging with whatever touches `FileOpener.setCalibration`
     next rather than with DICOM. **#55 took it in and closed both**, which was the right
     call for a reason the prediction missed: one of the two turned out not to be a field of
     the description at all.
- **[#53](https://github.com/aseeber/PyFiji/issues/53) is answered, and it went the other way
  from every prediction in this document.** Bit-exact for **all three** formats, measured over
  the 16 rows and 169 synthetic specimens — [`jdk-image-decoders.md`](jdk-image-decoders.md).
  JPEG was never an IDCT-tolerance question, because the JDK is not running its own IDCT: it
  loads IJG libjpeg 6b as a native library and Pillow binds libjpeg-turbo, which documents
  compatibility with it. What it hands on is three tickets and one warning:

  1. **[The build](https://github.com/aseeber/PyFiji/issues/57) is one ticket, not three**, because the three formats share every hard
     part and no easy one: the representation ij1 lands on is decided by the **route**, not
     the format. Its first act is a *packaging* decision — Pillow into `src/` against
     ADR 0012's measured 15.1 MB refusal — which #53 deliberately left open.
  2. **[An ADR](https://github.com/aseeber/PyFiji/issues/58) on evidencing a reader whose target is another implementation.** The
     library **version becomes load-bearing** in a way a transcription's never is, so a
     Pillow upgrade is a fidelity event and this repo has no policy for one.
  3. **[The 4:4:0 divergence](https://github.com/aseeber/PyFiji/issues/59)** — the one real disagreement found, 45–94 on 24–99% of
     pixels, and **no row uses it**, so it is separable and blocked by the build.

  The warning is the false finding #53 caught in itself: its first run reported a 73-value
  disagreement that was `getRGB` applying the sRGB transfer function to `TYPE_BYTE_GRAY`'s
  *linear* space. Not "read the wrong source" — **"compared against the wrong extraction"**,
  which is the same error one level down and is not what this document's cautions warn about.
- **[#54](https://github.com/aseeber/PyFiji/issues/54) is done, and it closed neither of its
  two rows.** `RoiDecoder` is built (`ij1/roi_decoder.py`) and asserted against a running
  Fiji: `single.tif`'s selection and its two-ROI overlay match `tiff-reference.tsv`'s
  `imp roi` and `imp overlay` exactly. What it did **not** do is produce either sample row's
  `img.ovl`, and the reason is the one thing this document got wrong about them.

  **`img.ovl` cannot distinguish a `TextRoi` from a rectangle, and both rows exploit that.**
  The key is `type:x,y,w,h` per ROI (`ovlStr`), and `TextRoi extends Roi`, so a `TextRoi`
  reports runtime type **`0` — `RECTANGLE`**. Read off the cell:

  | row | this document said | the bytes say |
  | --- | --- | --- |
  | `Image with Overlay` | 13 ROIs, all type 4 `TRACED_ROI` | **three** stored types: 4 traced, 5 rect, 4 line — and of the "rects", **4 are `TextRoi`** and the 4 lines are all `Arrow` |
  | `HeLa Cells (48-bit RGB)` | 1 ROI, type 0 `RECTANGLE`, *"the simplest case there is"* | **one `TextRoi`**, `SansSerif` PLAIN 14 — the hardest case in the set |

  So of `Image with Overlay`'s thirteen, **five** decode from the file and **eight** do not,
  because ij1 recomputes their bounds *after* decoding: `TextRoi.updateBounds` re-measures
  width and height through `g.getFontMetrics` (`TextRoi.java:489-504`) and `Arrow.getBounds`
  returns the arrowhead's envelope (`Arrow.java:290-295`). The proof is arithmetic rather
  than inferred — `HeLa Cells`' overlay is **300** px wide in the file and **271** in the
  cell, same origin, so something between the two re-measured it.

  **The pair was supposed to be a hard case and an easy one. It is the same hard case
  twice**, and the easy one was easy only because its cell lies about its type.

  > **Built by [#60](https://github.com/aseeber/PyFiji/issues/60), and this paragraph named
  > the wrong file.** It said both rows wait on *"the AWT font-metric surface
  > [`awt-peer-metrics.tsv`](awt-peer-metrics.tsv) measures for dialogs"*. That file measures
  > dialog **peers** at dialog sizes and has **no `SansSerif` row at all**, so it could not
  > have answered either row; #60 wrote a fresh probe
  > ([`roi-bounds.md`](roi-bounds.md), `tools/roi_bounds_reference.js`). A pointer can go
  > stale exactly as a count can, and this one was never checkable by opening it —
  > `CONTEXT.md`'s thirty-second caution.
  >
  > The rest of the paragraph holds: it is a ticket about *text*, not about readers. And the
  > `HeLa Cells` half was over sooner than written — #52 landed first, so its `img.lut` was
  > never outstanding by the time #60 opened.

  **Also settled: the selection half, which no row in this submenu reaches.** #54 warned that
  a ticket stopping when both rows pass would leave `getRoi()` unevidenced. `single.tif`
  carries a selection in tag 50838, so it is evidenced — by the one specimen in the tree
  that has one, commissioned by [ADR 0012](../adr/0012-reader-packages.md) for an unrelated
  reason two tickets earlier.
