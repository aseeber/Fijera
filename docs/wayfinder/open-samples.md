# `File ▸ Open Samples` — 42 leaves, 3 separators, 25 refusals by decoder, 36 files cached

What [#47](https://github.com/aseeber/PyFiji/issues/47) put on screen, what it found
there that its own ticket said was not, what
[#48](https://github.com/aseeber/PyFiji/issues/48) then put on disk, what
[#49](https://github.com/aseeber/PyFiji/issues/49) opened out of it — the first row here
with an observable at all, matched against Fiji's whole recorded cell on both specimens —
and what the last two tickets of
[#45](https://github.com/aseeber/PyFiji/issues/45) inherit from all three.

Assets: [`open-samples-menu.tsv`](open-samples-menu.tsv) (one row per menu index, 45 of
them) and [`open-samples-quirks.tsv`](open-samples-quirks.tsv), both written by
`tools/open_samples_reference.js` in one read-only Fiji launch — plus
[`open-samples-digests.tsv`](open-samples-digests.tsv) from
[#48](https://github.com/aseeber/PyFiji/issues/48), which is the 36 samples' own bytes
pinned by SHA-256 (`tools/samples_survey.py`, one network run, no Fiji).

## The finding: three separators, where two documents said none

#45's spec and #47's ticket both open with *"No separators anywhere in this submenu"*,
stated as a measured fact. The submenu has **three**, at indices 30, 32 and 39 of 45.

The premise came from [`command-inventory.tsv`](command-inventory.tsv), and **that file
cannot hold a separator**. `tools/command_inventory.js` walks every menu leaf in Fiji and
does

```js
if (label === "-") { separators++; continue; }
```

so its 101 separators arrive as one number in the env table and none of them as a row.
A submenu's shape is unmeasured there by construction, and a table with no separator rows
looks exactly like a menu with no separators. This is now CONTEXT.md's **thirtieth**
standing caution and a hazard in [`../agents/measuring.md`](../agents/measuring.md);
`command-inventory.md` carries the limitation where the file is described.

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
now prints 1 running, 2 refusing and 29 reaching nothing out of 32 bound — so `Blobs` is
the **third** of PyFiji's accelerators to reach a command at all and the second to reach
one that refuses, after `Ctrl+Z` (runs) and `Ctrl+Shift+H` (refuses). #47's *"second of
this menu's twenty-six declared accelerators"* is not restated here: PyFiji binds 32 and
Fiji's shortcut table holds 57, so nothing measured produces 26 and the phrase cannot be
checked.

## The refusal that names PyFiji's gap instead of ij1's class

The existing named refusal says *"ij1 answers this row with `<class>`"*. For all 36 image
rows here that class is `ij.plugin.URLOpener` — one 25-line arm that #45's later tickets
transcribe — so for 25 of them the message would be true about ij1 and useless about
PyFiji. `executer.NeedsDecoder` names the missing piece instead:

> `<<PyFiji: Blobs is not transcribed — PyFiji has no GIF decoder yet>>`

Twenty-five rows take it and keep it, because they are out of #45's scope permanently:

| gap | rows | why PyFiji has nothing |
| --- | --- | --- |
| JPEG decoder | 11 | `Toolkit.createImage` (`Opener.java:700`, reached from `case JPEG` at `:353`) — no ij1 source to transcribe |
| GIF decoder | 4 | the same call; see below |
| PNG decoder | 1 | `openUsingImageIO` (`:749`, the read at `:754`), reached from `case PNG` at `:359` |
| DICOM decoder | 2 | a 6118-line class, both rows inside a `.dcm.zip` |
| `CompositeImage` | 6 | `URLOpener.java:42-51` — **two** arms, and the six split across them |
| ROI decoder | 2 | a selection in a TIFF tag; `HeLa Cells (48-bit RGB)` needs this **and** `CompositeImage` |

Every citation in that table is the **warm** path's, which is the one #45 measured. The
cold path reaches different methods for the same formats — `openJpegOrGifUsingURL`
(`:671`) and `openPngUsingURL` (`:685`) — and nothing in the reference goes through
them.

11 + 4 + 1 + 2 + 6 + 2 = 26 over 25 rows, because HeLa is counted twice and its message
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
two DICOM rows — `cardio.dcm.zip`, `ct.dcm.zip` — in with the **nine** `.zip` rows #45
builds, and the extension separates none of the six `CompositeImage` rows from those nine
either. That gate has **two** arms, and the six do not all take the same one:
`URLOpener.java:42-43` is `fi.fileType==FileInfo.RGB48`, which is how
`HeLa Cells (48-bit RGB)` reaches it, while `:44` needs `getNChannels()>1` **and** a
description containing `mode=`. #50's *"on the description, not the count"* is about that
second arm, where the count is a conjunct rather than the discriminator — and it is worth
being exact, because a transcription that tested only the description would miss HeLa and
one that tested only the count would take the wrong branch for it.

The other twelve — the eleven rows #45 builds, plus `Cache Sample Images ` — keep the
class-naming refusal. It stays truthful across this ticket precisely because the class is
genuinely not there yet, and `test_the_twelve_45_does_build_keep_the_class_naming_refusal`
is the assertion that notices when #48 makes it false.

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
`tests/test_cache_samples.py`'s (65 tests):

| part | ij1 | evidence |
| --- | --- | --- |
| the name list | `getSampleImageNames`, `:185-204` | 36 names against the committed inventory's `entry` column, no network |
| the URL arithmetic | `imageURL`, `:108-110` | all 36, both branches — 30 relative, 6 already absolute |
| the download loop | `cacheSampleImages`, `:152-183` | the bytes, against a committed digest table |

### The bytes are 63.0 MiB, not the 24.1 MB three tickets claim

#45, #48 and #51 each say *"24.1 MB against a 6.3 MB repository"*, and #45 and #48 also
say *"64 MB of downloads"* within a few lines of it. The second figure is the right one:
the 36 files total **66,067,704 bytes — 63.0 MiB**, measured, against **5.8 MiB of
tracked content**. So the samples are eleven times the repository rather than four, and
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
  27 PyFiji can answer named in `PRODUCED` and the other 14 raising `Unmeasured`. That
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

### A cache miss refuses by name, which is a declared divergence

`openCachedImage` (`Opener.java:526-538`) is the *first* thing `openURL` does, and it
returns before a socket opens — which is #45's finding, and why no ticket after #48 needs
the network. ij1 returns `null` on a miss and then downloads. PyFiji raises, and the reason
is not caution: **what the download produces has never been measured.** #43's reference ran
with the cache full, so every recorded cell is the warm path's, and the one cold `img.fi`
anybody has seen — `Untitled|<url>`, in a smoke run — is a *different cell*. Opening on a
guess would put an unmeasured observable behind a test that looks like it passed. The
message names the file, the directory and `samples_survey.py --fetch`.

The `.gif` arm (`:536-537`) carries ij1's own reason verbatim — *"ij.plugin.GIF_Reader does
not correctly handle inverting LUTs"* — so a cached GIF goes to the JPEG path. All four
rows that reach it are refusing, and the message says where a GIF ticket has to start.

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
  row is now asserted — 27 of the reference's 41 keys are answerable, and a cell naming
  one of the other 14 raises rather than narrowing the comparison, so the next ticket
  extends `PRODUCED` and gets told which key to build. `opener.open_zip`,
  `opener.open_tiff_stream` and `opener.FileInfo` are the reader half; the ten remaining
  rows of #45 each need one thing more on top of them, which is what their refusals still
  name.
- **#50** owns the `CompositeImage` gate, and its own framing needs the correction above:
  the branch has two arms (`URLOpener.java:42-51`), `HeLa Cells (48-bit RGB)` takes the
  RGB48 one, and *"on the description, not the count"* describes only the other. All six
  rows that reach it are refusing here today. `url_opener.open_sample` raises at the gate
  rather than opening a multi-channel sample as a plain image, so #50's first test already
  has a message to replace.
- **#51** already has one of its corrections done: the comment in `ij1/menus.py` listing
  `File ▸ Open Samples` among the submenus "not here because nothing has measured them" is
  gone, because wiring the submenu required removing it. Its other corrections stand — and
  one of them is now real rather than anticipated: ADR 0012's *"all of it runs with no
  Fiji"* is still true of Fiji, but there is now a fixture that needs the **network** once,
  and the ADR does not say so yet. #51 owns that sentence. It should also carry the
  corrected size — 63.0 MiB, not 24.1 MB — since the ADR's 15.1 MB arithmetic is what the
  claim leans on.
