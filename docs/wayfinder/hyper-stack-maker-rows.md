# `ij.plugin.HyperStackMaker` — two rows, and a checkbox the harness could not tick

[#370](https://github.com/aseeber/PyFiji/issues/370). `File ▸ New ▸ Hyperstack...` and
`Image ▸ Hyperstacks ▸ New Hyperstack...` are one class at one argument — the empty one
(`IJ_Props.txt:26`, `:185`). Both are transcribed and both run. No Fiji was launched and no
reference was taken: what decided the ticket was two digests already committed in
`docs/wayfinder/command-effects.tsv`, recomputed in Python.

The module is `src/pyfiji/ij1/hyper_stack_maker.py`; the evidence is
`tests/test_hyper_stack_maker.py`.

> **The row's own default selects the arm PyFiji cannot build, and the reference measured
> the other one.** `Label images` opens ticked; every checkbox in the effect reference reads
> clear; and the labelled arm needs `java.awt.Graphics2D`'s rasterisation.

| row | submenu | verdict | first absence |
| --- | --- | --- | --- |
| `Hyperstack...` | `File ▸ New` | **runs** | none on the measured arm |
| `New Hyperstack...` | `Image ▸ Hyperstacks` | **runs** | none on the measured arm |

---

## 1. Which arm the cell holds, measured off the cell

`docs/wayfinder/macro-fork.tsv:5` and `:208` have filed both rows as
`checkbox+get-options` since [#144](https://github.com/aseeber/PyFiji/issues/144), with the
site named — `structural:checkbox@HyperStackMaker.showDialog:67` — the two arms written out
as *checkbox=all unticked* against *checkbox=the shipped defaults*, and the verdict **one arm
of two**. That is a static reading of `GenericDialog.getNextBoolean`
(`GenericDialog.java:1340-1352`), and by construction it cannot say which arm the recorded
cell holds.

This class can be asked, because its two arms differ in the pixels:

* **clear** — `type2 = "8-bit color"`, the seven-argument door appends `black`
  (`IJ.java:2338-2339`), 60 planes of zeros, no slice labels, no overlay.
* **ticked** — `type2 = "8-bit ramp label color"`, `FILL_RAMP`, then `labelHyperstack` blacks
  two bands per plane, draws a 24 px string into the gap, writes a `"c,z,t"` slice label for
  every plane and hangs sixty `TextRoi`s off the image as an overlay.

The cell records `img.px=4f8e0067`, `img.labels=c9b4c75d`, `img.ovl=none`. Two of those three
are digests with a published definition, so they can be recomputed rather than read:

| term | definition | the arm it matches |
| --- | --- | --- |
| `img.px` | `stackDigest`, SHA-256 over every plane's bytes (`tools/command_effects.js:1197-1203`) | SHA-256 of 400·300·60 zero bytes is `4f8e0067` |
| `img.labels` | `labelsDigest`, SHA-256 of `"\|" + getSliceLabel(i)` (`:1204-1210`) | SHA-256 of `"\|null"` sixty times is `c9b4c75d` |

Both to the byte, on both rows and on both specimens. The labelled arm's own label digest is
`795c8580`, which is not in the file anywhere. So the measured arm is **clear**, which is
`docs/wayfinder/the-macro-fork.md` §3's general finding — *every checkbox of every dialog in
the whole run read false* — confirmed against pixels on a row where the default and the
measurement disagree.

**`img.ovl=none` says the same thing a third way** and is the cheapest of the three to read:
`labelHyperstack` ends at `imp.setOverlay(overlay)` (`:170`), so a labelled run cannot record
`none` there.

## 2. What that costs, and what it does not

It costs the row nothing and the *user* something, and the two are worth separating.

**The row runs.** Every statement of the measured arm is here: the preference, the eight-field
parse, the dialog, the type-string assembly, `IJ.create_image_hyperstack` (built by
[#93](https://github.com/aseeber/PyFiji/issues/93)), `WindowManager.checkForDuplicateName` and
the show. `command_survey.classify_row` answers `runs` for both labels and
`.claude/ralph/destination_check.py 370` is green.

**A user who leaves the box ticked gets a refusal.** `hyper_stack_maker.label_hyperstack`
raises, naming `java.awt.Graphics2D`'s own rasterisation — the mechanism
[#335](https://github.com/aseeber/PyFiji/issues/335) named for `Image ▸ Color ▸ Show LUT`,
reached here through `ImageProcessor.drawString` rather than through a window:
`drawString2` allocates a `BufferedImage`, takes a `Graphics2D`, turns on
`Java2.setAntialiasedText`, draws, and reads the rasterised pixels back into the processor
(`ImageProcessor.java:1439-1467`).

`BUILT_LABELS` cannot express that, and `ij1/commands.py:282-288` is where the limit was
written down first: the declaration is keyed on the **label**, so it says nothing about an arm
a gesture selects. Both arms that comment names are unreachable from a PyFiji click —
`Commands.new`'s needs Alt, which `IJ.alt_key_down()` never reports, and `Commands.open`'s
needs a preference that reads false — and this one is reached by pressing OK.

That is the distinction worth keeping, because refusals inside built rows are not new:
[#335](https://github.com/aseeber/PyFiji/issues/335)'s three rows each refuse on an arm a
click on a **multichannel** image would take, and no committed specimen is one. Those need a
particular image. This one needs **no image at all** — the row makes its own — and no gesture
beyond accepting the dialog. The module says so where a reader of the declaration will see it.

## 3. Why the label arm is refused whole rather than built to the last call

Three of `labelHyperstack`'s four kinds of write are already in the tree —
`image_stack.Stack.set_slice_label`, `image_processor.set_roi`/`fill`, and `ij1/overlay.py`
with `ij1/text_roi.py` for the sixty `TextRoi`s. Only `ip.drawString` (`:131`) is missing.

**And the only reference for this method would not notice.**
`docs/wayfinder/new-image-reference.tsv:776-778` are `IJ.createImage7`'s label rows, measured
at 5×3 — a geometry on which `yloc=30` exceeds the height, so the two `fill`s cover the plane
and the text is clipped away entirely. Row 776's `slices_md5` is `3449c9e5|3449c9e5`, which is
**the unlabelled 8-bit row's digest at `:759`**, digest for digest. A transcription that built
everything except the `drawString` would match that reference exactly and be wrong at the
400×300 the menu row actually makes.

That is `stack_editor.convert_stack_to_images`' rule reappearing: refuse where the missing
call is, rather than build to the edge of it and be graded by a reference that cannot see the
edge. What the 5×3 rows *do* pin is the part that survives the clipping — the slice labels are
`"1,1,1"`, `"1,2,1"`, with the quotes inside the string — and that is the form §1's `795c8580`
was computed from.

## 4. Three things this class needed that PyFiji did not have

* **`Prefs.get("hyperstack.new", …)`** — `prefs.HYPERSTACK_NEW`. Dotted by `Prefs.set`'s own
  `KEY_PREFIX` (`Prefs.java:226-233`), so it lives in `ijPrefs` under `.hyperstack.new` and is
  invisible to `getInt` and to `IJ_Props.txt`, like `.zproject.method`. `timing=CALL_SITE`,
  because `run` reads it on every dispatch and writes it back at `:50`. The team's file does
  not carry it (`docs/wayfinder/prefs-reference.txt`), so their Fiji opens this dialog on the
  shipped string too — 400×300, 3/4/5, and the box ticked.
* **`ij.util.Tools.split(String)`** — the one-argument overload, `split(str, " \t\n\r")`
  (`Tools.java:244-246`). `duplicator.split` is the two-argument one, already transcribed, and
  its own rule is that each caller spells the delimiters it wants.
* **The dialog** (`:54-88`). Nine widgets, three clamps and one error — which is exactly what
  `ij1/commands.py`'s Alt-arm refusal had said was missing, in those words: *"what is missing
  is the plugin's dialog and not the arithmetic"*.

The preference is the interesting one, because it is **a whole dialog in one string**:
`"8-bit Color 400 300 3 4 5 1"`, split on whitespace, eight fields. The guard at `:23-24`
fires on the token **count** alone, so `"one two three"` discards the file's value whole and
`"16-bit Grayscale a b c d e f"` does not — the six numeric fields then fall back one at a
time through `Tools.parseDouble`'s second argument, and a reader who only watched the numbers
would see the same 400×300 from both. The two *strings* are what tell the cases apart.

**`label` is compared to 1 rather than tested for truth** (`:33`, `labelInt==1?true:false`),
so a hand-edited `2` clears the box where the obvious rewrite would set it.

## 5. `Macro.getOptions()` is read twice, for two different reasons

`:20` throws the **preference** away, so a scripted hyperstack is built from the shipped
defaults whatever the file remembers. `:48` suppresses the **write-back**, so the same run
does not move what the next click opens on. That pair is `NewImage.showDialog`'s
`if (!IJ.isMacro())` guard (`NewImage.java:436`) done with the other predicate, and the two
predicates are not the same one — `IJ.is_macro`'s docstring is where the difference is
recorded.

It also means the cell cannot discriminate the preference at all: under `IJ.run` the recorded
run read `DEFAULTS` no matter what the reference install's `IJ_Prefs.txt` held. The team's
file having no `.hyperstack.new` is a separate measurement, off `prefs-reference.txt`, and it
is what makes the same string the answer on both doors.

## 6. What the two rows cost, and the three numbers that move

* **The destination moves by two**, which is what `destination_check.py 370` asks: neither row
  is `NotBuilt` or `an unbuilt arm` any more.
* **The backlog moves by two as well**, 252 → 250, and the two figures being equal is this
  ticket's one arithmetic peculiarity: a row ticket usually leaves some of its rows refusing,
  and `NeedsMechanism` rows stay in the backlog by
  [#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent. Neither of these refuses.
* **The mechanism queue does not move at all**, and no mechanism *name* is added. The one arm
  that refuses is not a row, so it is in no queue — which is the honest shape of it and also
  the thing to keep in view: a click can reach that arm, and nothing counts it.

`TICKETS` 85 → 84 and `TICKETS_BY_CLASS` 62 → 61, with `BACKLOG_GROUPS` unmoved, because this
class is in two groups and is the last class in neither: `File ▸ New @ invariant` keeps
`ij.plugin.NewPlugin`'s `Text Window` and `Image ▸ Hyperstacks @ invariant` keeps
`HyperStackConverter`'s two rows and `HyperStackReducer`'s one.

## 7. Two things this ticket moved that were not its rows

**`ij1/commands.py`'s Alt arm stopped refusing.** `Commands.java:19-20` sends
`File ▸ New ▸ Image...` to this class when Alt is held, and the refusal there named the
plugin's dialog as the one missing piece. It now calls
`hyper_stack_maker.HyperStackMaker().run("")`. `IJ.alt_key_down()` is still false for every
PyFiji gesture, so nothing on screen changes; what changes is that a sentence promising a
ticket has had its ticket. `tests/test_new_image.py`'s
`test_the_alt_arm_of_the_row_runs_the_other_rows_class` is the assertion, rewritten from the
one that required the raise.

**`IJ.create_image_hyperstack`'s inline refusal became a call.** ij1's `:2351` is
`HyperStackMaker.labelHyperstack(imp)`; PyFiji's was a `raise` written where the call is,
because the class did not exist. It is now the call, and the sentence lives in the method ij1
names — `stack_editor.convert_stack_to_images`' rule about an arm that must reach a callable.
`port_barrier`'s second pin falls by one for the pair (186 → 185) while its first rises, which
has happened once before and never with both signs at once.

**And one test's claim was replaced rather than re-pinned.**
`test_both_clauses_of_the_ticket_rule_are_load_bearing` asserted
`count(set(), measuring) < TICKETS` — dropping the `spans` clause must shrink the queue.
Discharging this class took one key off the full rule and none off the span-dropped one (both
of its groups survive on other classes), so the two counts met at 84 while the two queues
still differ by seven keys in each direction. The assertion is now that set difference, which
no coincidence of sizes can satisfy, and the two classes the clause is the sole reason for are
asserted to be members of it.

## 8. What is not done

* **`ImageProcessor.drawString` into a plane**, the mechanism this ticket's one refusal names.
  `ij1/lut_viewer.py` waits on the same rasterisation through `java.awt.Graphics2D` and
  `gel_analyzer`'s `draw` argument names *an ImageProcessor drawing context — drawRect,
  drawString and setFont* for a row that is not a menu row. So there are now three callers
  and the `Graphics2D` name in `command_survey.MECHANISM_NAMES` covers the two that are rows.
* **`labelHyperstack`'s other writes**, which are all here but unexercised: the `TextRoi`
  overlay, the `setValue`/`drawRect` blocks that embed c/z/t into the pixels (`:137-144`), and
  the one-time *Press shift-z* message at `:148-158`. They land with the rasteriser or not at
  all, and a partial build would be graded green by the only reference there is — §3.
* **`ij.plugin.HyperStackConverter` and `ij.plugin.HyperStackReducer`** are the three rows left
  in `Image ▸ Hyperstacks @ invariant`, and `HyperStackReducer` now has **four** callers
  waiting rather than #335's three: `filters3d.filter_hyperstack`, `binner`'s z-bin arm,
  `channel_splitter.split`'s non-RGB branch, and `Reduce Dimensionality...` itself, which is
  the row that would pay for it.
* **`src/pyfiji/ij1/__init__.py`'s prose census.** Re-run of `import-rows.md` §8's one-liner:
  **131 modules, 69 unnamed** — against #335's 130 and 68, so this ticket's one module arrived
  and went unnamed, exactly as the last thirteen landings' did. #351 ruled that adding a line
  per ticket hides the lapse; this is the **fourth** iteration in a row to record that it wants
  its own ticket.
