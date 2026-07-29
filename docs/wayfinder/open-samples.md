# `File ▸ Open Samples` — 42 leaves, 3 separators, 25 refusals by decoder

What [#47](https://github.com/aseeber/PyFiji/issues/47) put on screen, what it found
there that its own ticket said was not, and what the next four tickets of
[#45](https://github.com/aseeber/PyFiji/issues/45) inherit from it.

Assets: [`open-samples-menu.tsv`](open-samples-menu.tsv) (one row per menu index, 45 of
them) and [`open-samples-quirks.tsv`](open-samples-quirks.tsv), both written by
`tools/open_samples_reference.js` in one read-only Fiji launch.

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

## For the tickets downstream

- **#48** needs this submenu to exist, because `getSampleImageNames`
  (`URLOpener.java:185-204`) walks the **live menu**. Its 36 names are 45 items minus
  three subtractions, and **each one is a different mechanism** — worth having written
  down before that ticket starts:

  1. **3 separators**, skipped by `menuItem.getActionListeners().length == 0`, with ij1's
     own hedge as the comment: `// separator?`. Not a label comparison — so any item
     without a listener would go the same way, and there are now three real ones to
     exercise the branch rather than none.
  2. **`Cache Sample Images `**, skipped by `label.contains("Cache Sample Images")` —
     substring, so the trailing space does not enter into it.
  3. **the 5 `.ijm` rows**, skipped by `command.split("\"")` giving `items.length != 3`.
     Their command-table value carries no quotes at all, so they fall out of the *parse*
     rather than being filtered by name.

  The name itself is `items[1]` — the second field of that split. And the six
  absolute-URL rows are Fiji's rather than the props file's, so walking the menu is the
  only thing that finds them: a transcription that read `open01`-`open30` instead would
  return 30 names and look plausible.
- **#50** owns the `CompositeImage` gate, and its own framing needs the correction above:
  the branch has two arms (`URLOpener.java:42-51`), `HeLa Cells (48-bit RGB)` takes the
  RGB48 one, and *"on the description, not the count"* describes only the other. All six
  rows that reach it are refusing here today.
- **#51** already has one of its corrections done: the comment in `ij1/menus.py` listing
  `File ▸ Open Samples` among the submenus "not here because nothing has measured them" is
  gone, because wiring the submenu required removing it. Its other corrections stand.
