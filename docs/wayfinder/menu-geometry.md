# The size rules hold on all 115 popups, and so does the placement rule now

Findings from [The drop-down widths that were never a
measurement](https://github.com/aseeber/PyFiji/issues/73). Fiji's own drop-down and submenu
geometry, read off the live `HMENU`, and PyFiji held to it row rect for row rect.

**#73 reached 111 of the 115 with somebody's finger;
[#110](https://github.com/aseeber/PyFiji/issues/110) reached all 115 with nobody at the desk**,
and kept both readings rather than replacing one with the other — because the two gestures place
51 of the popups differently. §6a is that pair and what it buys; §6b is the one popup whose
reference had expired; **§6c is the 210 submenu origins both files were carrying and nothing was
reading**, which needed no launch at all. The rest of this document is #73's and stands, read as
being about the clicked reference.

The ticket was raised on a caveat `menus.py` used to carry — *"the shortcuts here are
incomplete, so no drop-down's width is a measurement"* — which the props port and the jar scan
had already removed by the time this ran. The measurement is what closes it, and the answer is
short: **every popup Windows opened is the size the rules predict, and 105 of the 111 are the
size PyFiji lays out — the other six differ because PyFiji is missing a row, never because it
laid the same rows out differently.**

**#73 left one placement rule wrong by 62 px and
[#108](https://github.com/aseeber/PyFiji/issues/108) closed it**, so all eight drop-downs now
land where `dropdown_origin` says. §2 is the corrected finding, §2a the eleven cases and the
control that settled which of two instruments to believe, §2b what is still open. **§2e is the
last arm of either placement rule that rested on nobody having tried
([#114](https://github.com/aseeber/PyFiji/issues/114)), and the rule was wrong there too**: the
third branch mirrors about its bar item where the other two clamp, and the residue §2b recorded
had assumed otherwise. The rest of this document is #73's and stands.

## What was actually under test, which is not what it looks like

Before the launch, all 115 widths and heights were already predicted from `popup_item_width`,
`popup_width`'s two pads and `popup_height`, and PyFiji's Qt layout already reproduced every
one of them exactly. So this measurement is **not PyFiji against the rule**. It is the rule
against Windows, on 115 popups instead of the four it was fitted to — the sixteenth standing
caution's shape, and the reason this was its own ticket.

```bash
python tools/menutree.py --predict --ijpath C:/Utility/Fiji.app   # 115, no Fiji
python tools/menutree.py --drive   --ijpath C:/Utility/Fiji.app   # AFK, no operator (#110)
python tools/menutree.py --measure --ijpath C:/Utility/Fiji.app   # HITL, eight clicks
python tools/menutree.py --check   --ijpath C:/Utility/Fiji.app   # BOTH references vs PyFiji
```

**Eight clicks buy 107 submenus.** `tools/menupopup.py` had established that nothing on this
desktop can open a menu-bar drop-down — `AwtMenu::AddItem` passes the peer pointer as
`lpNewItem` under `MF_OWNERDRAW`, so no Fiji menu item is a *string* in the `HMENU` and
`SC_KEYMENU` has no mnemonic to match. What that write-up had no reason to ask is that #23's
`MN_SELECTITEM`/`MN_OPENHIERARCHY` work on any popup that is **already** open: they cannot
open a drop-down, but once a person has, every submenu below it is reachable by message,
recursively, with no synthetic input. So the finger is needed once per top-level menu.

**And #108 removed the last finger** — `SC_KEYMENU` with `wParam == 0` names no mnemonic and
merely activates the bar, which is §2d. The finger is now needed only because a *click* is what
map #64 ships and the two gestures differ; see §6a.

`IJ_Prefs.txt` is byte-identical across every launch, each of which reached `halt(0)` —
`d1fc18b3d7431085ed274644948b5e0c`, 6840 bytes for #73's four, and
`e5e5f086ca8d58959b6ae07f12aa388b`, 6500 bytes for #110's one. **The two digests differ and
that is the point of §6b**: the preferences file moved between the tickets, without anybody
touching this repo, and one popup's reference expired with it.

## 1. The size rules hold, everywhere, exactly

| claim | scope | result |
| --- | --- | --- |
| `popup_width` client width | 111 popups | exact |
| `popup_height` window height | 111 popups | exact |
| `POPUP_ITEM_H` = 26, `POPUP_SEPARATOR_H` = 9 | 1235 rows | exact |
| every row spans the full client, starting at x=0 | 1235 rows | exact |
| `POPUP_CLIENT_INSET` = 3 on both axes | 111 popups | exact |
| Qt's advances are GDI's | 1158 distinct strings | 0 disagreements |

The last row is #17's finding taken from the eight bar labels to the whole tree, and it is
what lets one advance table serve both applications.

**Nothing scrolled.** #24's clamp and its scroll arrows are real code with real constants and
**this tree does not exercise any of it** on this monitor: the tallest popup is
`File ▸ Import` at 1333 px against 1440. That is worth saying out loud rather than leaving as
a silence — on a 1080-tall screen a third of this tree would scroll and none of these numbers
would hold.

## 2. `Plugins`' drop-down slides 62 px clear of its own bar item

**This section recorded a residue and now records a correction:
[#108](https://github.com/aseeber/PyFiji/issues/108) is what moved it, and
`dropdown_origin` is exact on all eight drop-downs.** What follows is the finding; §2a is the
measurement that settled it and §2b is what is still open.

Parking the frame low at `1552,1137` is what makes eight clicks measure three branches:
`Window` at 180 px still fits below its item, `Plugins` at 1194 px fits neither way, and six
others flip above it.

```
Plugins  item (1824,1168)-(1886,1187)   drop-down 216x1194
         Windows did (1886, 246)        +62 == the item's own width == its right edge
```

The `y` is `1440 − 1194`, the monitor's bottom. The `x` is exactly the item's **right** edge:
with nowhere above or below to hang the drop-down, Windows stops trying to keep it under its
item and slides it clear sideways instead. So the third branch is the only one that moves
*both* coordinates, and the shift is a whole bar item because that is what clearing one costs.

Three things bound the reading:

- **`Plugins` is the only drop-down that can reach this branch.** At 47 rows and 1194 px it
  fits neither the 1168 px above the band nor the 253 px below it. It reached that branch only
  because the install added a 47th row ([#105](https://github.com/aseeber/PyFiji/issues/105));
  at 46 rows it fitted above, and the sentence *"Fiji's tallest is `Plugins` at 46 rows and
  1168 px, which fits a 1440-tall screen whole"* is why the branch went four tickets with no
  specimen at all.
- **Measured three times**, on three separate passes, at the same pixel each time. A stray
  mouse drift would not reproduce.
- **It is what invalidated the first two passes**, and that is the methodological finding —
  see §3. Note the correction has *not* made identifying a menu by the rule safe: the rule now
  answers with the *neighbour's* left edge in this branch, so it would be wrong in the same
  direction that cost two passes.

## 2a. Why the rule follows Fiji and not the probe, which took eleven cases and a control

The reason this was a residue rather than a one-line fix is that
`tools/menupopup.py --dropdown-probe`, on a menu bar of our own, lands at the item's **left**
edge in the same branch. So one of the two instruments had to be wrong about the other's
subject, and until #108 nobody knew which.

`tools/menupopup.py --dropdown-sweep` is thirteen cases against that, committed as
[`menupopup-dropdown-sweep.tsv`](menupopup-dropdown-sweep.tsv). The first is Fiji's `Plugins`
replicated as closely as a probe can be built — the item rect **identical** at
`(1824,1168)-(1886,1187)`, 47 rows with separators at 7 and 40, a 1194 px popup, the same
monitor, the same branch — and it takes the left edge. Nine more change one thing each:

| what changed | edge taken |
| --- | --- |
| nothing — Fiji's `Plugins` replicated | left |
| no separators; narrow rows; bar item 2 rather than 5 | left |
| `AwtMenu::AddItem`'s one-step `MF_OWNERDRAW \| MF_POPUP` | left |
| 45 rows, 44 rows (both fit above) | left |
| a real `SendInput` **click** rather than `SC_KEYMENU` | left |
| the bar item asking for the band's 19 px rather than a row's 26 | left |

So it is not the `HMENU`'s shape, not how the item is created, not the height the bar item
requests, and not the gesture. (Nor the process's DPI awareness — Python here is
`DPI_AWARENESS_UNAWARE`, as a Java 8 JVM is — nor `SM_MENUDROPALIGNMENT`, which is 0.) **The
ticket's own first suggestion was the creation style, and it is measured not to be it.**

What *does* reproduce Fiji's pixel is Windows' positioner driven with no menu bar at all:

```
TrackPopupMenuEx, rcExclude = the bar item   1824,1168,1886,1187   222x1194   at (1886, 198)
CONTROL: no rcExclude                        1824,1168,1886,1187   222x1194   at (1824, 198)
```

**The control is what makes that a measurement**: same call, same point, same popup, and the
only difference is the exclude rectangle. So Fiji's 1886 is Windows' ordinary "keep clear of
the excluded rectangle", and AWT's bar item is excluded from its drop-down where ours is not.

Two things that call is **not** evidence for, both of which a careless reading would take:

- **Its `y` is the work area's**, 1392 here, where a menu-bar drop-down clamps to the
  **monitor**. 198 against 246 — reading both coordinates would put a drop-down 48 px high.
- **It excludes always.** Handed the 44-row popup that *fits above*, it still slides right,
  where Fiji's menu bar keeps the left edge. It agrees with Fiji on one branch of two.

So the sweep names *what* the sideways move is and not *when* Windows chooses to make it. The
rule follows Fiji because Fiji is the fidelity target (ADR 0001) and the probe is an
instrument; the probe's fits-neither case is now a **deliberate** disagreement, printed as
`DIVERGES-AS-MEASURED` and asserted as one in
`test_where_a_menu_bar_of_our_own_and_awts_disagree`.

## 2b. The gesture is the variable, and three of the four owed items are now measured

`docs/wayfinder/menubar-fiji-dropdown-drive.tsv`, 24 rows, **no person and no click**:
`SC_KEYMENU` with `wParam == 0` activates Fiji's menu bar with no mnemonic to match, and
posted arrow keys walk it. See §2d for why that was thought impossible for four tickets.

**The answer to "is it the branch or that menu" is neither on its own — it is the gesture.**

| opened by | `Plugins`, item `(1824,1168)-(1886,1187)`, drop-down 216x1194 | lands at | edge |
| --- | --- | --- | --- |
| a finger (#73, three passes) | fits neither below nor above | `(1886, 246)` | the item's **right** |
| a message (24-row sweep, twice) | the same branch, the same park | `(1824, 246)` | the item's **left** |

Same install, same park, same item rect, same drop-down: 62 px apart. And `rcExclude` — which
#108's first pass measured to be exactly what moves it — exists to keep a popup clear of *what
was clicked*. A keyboard-opened menu has nothing to keep clear of, so the exclusion has no
reason to be applied and is not. `Analyze` (190x778, parked into the branch) agrees, and both
menus give the same pixel by either keyboard route — arriving, or arriving then stepping off
and back on — so the walk is not the confound.

**The rule does not change, and the reason is scope rather than preference.** A click is
[map #64](https://github.com/aseeber/PyFiji/issues/64)'s door and keyboard dispatch is on its
Out-of-scope list, so all eight *clicked* drop-downs landing on `dropdown_origin` is the
fidelity that matters. What this does retire is §2a's framing of the owner-draw probe as the
odd one out: its thirteen cases were every one of them keyboard-opened, and they agree with
Fiji's keyboard reading exactly. The probe was never the outlier — the gesture was the
uncontrolled variable, in both instruments at once.

Also now measured, both by parking the frame from outside with `SetWindowPos` rather than by
relaunching with a different `PYFIJI_FIJI_AT`:

- **The below branch's `<=`**, eight times. A drop-down `h` tall has its bottom exactly on the
  monitor's bottom when the frame sits at `screen[3] − h − BAND_HEIGHT − off_y`; all eight of
  Fiji's menus were parked there and all eight hung **below** their item. It was the one
  surviving mutant against this function and had rested on symmetry with the above branch's
  `>=` for four tickets. A `<` would have flipped every one of the eight above.
- **Both horizontal clamps, on Fiji.** `File` and `Edit` with their bar items at a *negative*
  x land at x=0; `Help` — item at 2456, drop-down 210 wide, monitor 2560 — lands at 2350.

### Still open

- **Why our own bar keeps the left edge under a real `SendInput` click too.** The question has
  shrunk: it is no longer "why is AWT's item excluded and ours not" but "why does our probe's
  click not get the exclusion Fiji's does". §2a's eleven cases still say what it is not.
- ~~**The third branch's clamp.**~~ **Done — [#114](https://github.com/aseeber/PyFiji/issues/114),
  and the answer was that there is no clamp on that arm.** The bullet asked the wrong question,
  which is the finding: it assumed the branch absorbed a horizontal overrun the way the other
  two do. It mirrors instead. See §2e — and note the bullet's own diagnosis was right, that
  posing it needed a clicked drop-down at a particular park, and that the park turned out to be
  computable rather than a search.
- ~~**The four `NOT REACHED` popups** of §6.~~ **Done —
  [#110](https://github.com/aseeber/PyFiji/issues/110)**, and the hazard this bullet named was
  real: `menutree.py` has the `MN_GETHMENU` witness now, and all eight of its driven rounds
  report `how=hmenu`. §6 is the new finding, and the four popups turned out to be the smaller
  half of what the AFK round bought.

## 2c. The same mistake as §3, in a new place, three passes later

§3 of this document is called *"never identify a subject with the rule under test"*, and the
first two passes of the driven sweep did it anyway: which drop-down was on screen was taken
from the popup's **rect**, which is the measurement. Neither pass failed loudly. Both returned
real drop-downs of Fiji's, plausibly sized, in a table with no empty cells — each one filed
under a *neighbour's* name. The first pass looked so nearly right that its `Plugins` row was
read as a live finding for several minutes.

`MN_GETHMENU` on the popup against `GetSubMenu(GetMenu(frame), i)` names the bar item with no
reference to geometry at all, and a rect could not have done the job for a second reason
besides: the `#32768` window is **recycled**, so walking the bar hands the next drop-down the
same `hwnd`. The committed sweep asserts, on every run, that no two adjacent menus share a
drop-down rect — not because the identification needs it, but so a human reading the asset can
still tell the eight apart.

The general form, which is what §3 was missing: a sweep's row carries an **identity** and a
**measurement**, and the question to ask of every instrument is whether the identity was
derived from the measurement. A wrong attribution reads as a finding; a missing row reads as a
gap. Only one of those gets checked.

## 2d. What the fifteen-minute HITL launch was resting on

Four documents said a person's finger was the only way to open a drop-down on Fiji's native
menu bar — `menubar_fiji.js`, `menupopup.py`'s module header, `watch_fiji_dropdown`, and
`fiji_menubar.dropdown_origin` — and they gave the same four reasons:

1. `AwtMenu::AddItem` passes the peer pointer as `lpNewItem` under `MF_OWNERDRAW`, so no item
   carries a string in the `HMENU` and `SC_KEYMENU` has no mnemonic to match.
2. `WM_NCLBUTTONDOWN`/`HTMENU` returns instantly when sent, even to our own foreground window.
3. `WM_SYSCOMMAND`/`SC_MOUSEMENU` likewise.
4. The `MN_*` family addresses a `#32768` window, which does not exist until a menu is open.

**All four are true.** All four are also about *naming an item* to `SC_KEYMENU`, and none is
about *entering the bar*: `wParam == 0` matches nothing and activates the menu bar exactly as
F10 does. #108's own first pass had even used that route — on our own bar, for the case with no
string at all, noted in passing as *"opened by arrow key since it has no mnemonic"* — without
anyone asking whether Fiji's bar would answer the same three messages.

So what kept three tickets HITL was not a missing fact but a missing question, and a chain of
convincing evidence is exactly the shape that stops one being asked. Two properties of the
route are worth having on the record because they are better than a click, not merely cheaper:
it needs **no foreground** (`SetForegroundWindow` was refused on all 24 rows and every
drop-down opened anyway, because these messages go to a window by handle rather than through
the input queue — the always-on-top browser is irrelevant), and it cannot deliver an event
into the wrong application by accident, which is the hazard `click_bar_item`'s
`WindowFromPoint` guard exists for. Send `SC_KEYMENU` with `SendMessageTimeoutW`: menu tracking
does not return until the menu closes, so a blocking send parks the driver inside Fiji's own
modal loop.

## 2e. The third branch mirrors where the other two clamp, and one park could not have said so

`docs/wayfinder/menubar-fiji-dropdown-clicked-park.tsv`, 27 rows over three parks in one
launch, three clicks ([#114](https://github.com/aseeber/PyFiji/issues/114)). This is the last
arm of either placement rule that rested on nobody having tried, and **`dropdown_origin` was
wrong about it** — the correction is four lines and the reasoning is the part worth keeping.

A clicked `Plugins` slides clear of its bar item (§2b). What §2b's "still open" bullet assumed
is that when the slide would overrun the monitor, the shared clamp at the end of the function
would absorb it, as it demonstrably does on the other two branches. It does not:

| the frame parked at | `Plugins`' item | clicked drop-down landed at | what that is |
| --- | --- | --- | --- |
| `(1552,1137)` — the control | `1824`–`1886` | **`(1886, 246)`** | the item's right edge, the committed reading reproduced |
| `(2041,1137)` — the reading | `2313`–`2375` | **`(2097, 246)`** | the item's **left** less the width — a mirror, not the clamp's `2344` |
| `(2010,1137)` — the boundary | `2282`–`2344` | **`(2344, 246)`** | slid, and its right edge exactly on the monitor's |

So the sideways move has **two sides and takes whichever fits**, which is what `rcExclude` does
everywhere else in Windows — *try one side of the excluded rectangle, else the other side, else
ignore the exclusion*. §2a had already attributed the slide to that positioner, so the second
arm was predicted before it was measured. The third rung was **ruled out**: Windows does not
drop the exclusion and cover the item, which would have been x=2313 and is 216 px from what
happened.

**The other two branches clamp, in the same round, at the same park.** `Window` overran by 63 px
hanging *below* its item and went to `2560 − 248`; `Help` the same *above* its item, to
`2560 − 210`. That is what makes the mirror a property of the **branch** rather than of the
desktop — and, because both of those are the clamp landing on the primary monitor's edge while
the frame's right end overhangs a second screen, it is also what says Windows measured against
the primary monitor at all. Two controls doing two jobs with the same two numbers.

### No one park could have answered it, and the arithmetic says which

Six candidate rules, and each pair of them agrees somewhere:

| | at `1552` | at `2041` | at `2010` |
| --- | --- | --- | --- |
| the old rule — slide, then clamp | 1886 | 2344 | 2344 |
| slide, never clamp | 1886 | 2375 | 2344 |
| ignore the exclusion | 1824 | 2313 | 2282 |
| always take the other side | 1608 | 2097 | 2066 |
| **mirror on `>`** | **1886** | **2097** | **2344** |
| mirror on `>=` | 1886 | 2097 | 2066 |

`clamped` and `slid` agree wherever the slide fits; `flipped` and the mirrors agree wherever it
does not; and the two mirrors agree everywhere except the boundary park, where they are 278 px
apart. So the round reports the **intersection** over parks rather than a verdict per park, and
the three parks leave exactly one rule standing for *every* one of the six — checked by feeding
each in as the measured value offline before the launch was spent.

**The boundary park exists because the answer created it.** The mirror needs a comparison, and
a comparison has an edge; leaving it would have left precisely the mutant
[#111](https://github.com/aseeber/PyFiji/issues/111) left in `submenu_origin` and
[#112](https://github.com/aseeber/PyFiji/issues/112) spent a ticket closing. It cost one more
click on the same launch.

### And the clamp is now unreachable on that arm, by arithmetic

Both sides can only fail together when `2 × width + item_width > monitor_width`. For `Plugins`
that is 494 against 2560, so on this monitor the expression's ends cannot be reached from the
third branch at any park. The clamp stays in the code because it is one expression serving three
branches and the other two are measured at both ends — but nothing is owed on it here.

### Two limits the reading cannot carry, and one hazard it did

- **A work-area clamp is not separable from a monitor clamp horizontally**, because the two share
  their right edge on this desktop. The same reading's `y` does separate them: 246 is the
  monitor's bottom less 1194, where the work area's would be 198.
- **The frame's right end overhangs the second screen** at both outer parks. `Window` and `Help`
  above are what makes the readings attributable; without them this is a reading of an unknown
  monitor rect.
- **A window somebody nudges is a reading of a park nobody solved for.** Fiji's frame moved 68 px
  between one park's controls and its click, and because every click re-reads
  `GetMenuItemRect` the row was *honest* and merely answered a question nobody had asked — the
  slide fitted at the drifted position, so there was no boundary in it. The round now puts a
  moved frame back and asks again, and names a drifted row rather than crediting it. §3's rule
  one rung out: never identify the *park* with where the frame was put, either.

## 3. Never identify a subject with the rule under test

`which_bar_item` originally asked `dropdown_origin` where each bar item's drop-down would go
and took the item that matched. Menu-bar items **abut**, so the `Plugins` item's right edge
*is* the `Window` item's left edge — and since `dropdown_origin`'s `y` depends only on the
popup's height and the band, which every item shares, `x` is the only discriminator. The
consequence was not a failure to identify; it was a confident wrong identification: **55 of
`Plugins`' popups were filed under `Window`'s keys, twice, reporting a match "by the rule"
both times.**

The fix is to identify by something the ticket is not testing. A `MF_OWNERDRAW` `HMENU` will
answer two things about its items — how many there are and which are separators — and across
the eight drop-downs that pair is unique:

```
File 23/(7,13,16,18,20)   Edit 16/(1,7,13)     Image 24/(1,8,16,18,22)
Process 23/(11,16)        Analyze 31/(7,15)    Plugins 47/(7,40)
Window 8/(5,6)            Help 18/(1,5,9,12,15)
```

`File` and `Process` are both 23 rows, so the count alone is not enough and the separators are
not decoration. Every round in the committed reference records `how=shape`, and `rule` and
`nearest-edge` remain available and remain labelled, because three strengths of claim should
not be reported as one.

## 4. Three trees, and no two of them shared an index path

An index path (`5.36.1`) is positional, so a tree one row out is renamed from that row onward.
All three trees here were one row out from each other, in different places:

| tree | rows in `Plugins` | why |
| --- | --- | --- |
| Fiji's live bar | 47 | the thing being measured |
| `command-inventory.tsv` | 46 | measured before `TurboReg_-2.0.1.jar` was installed ([#105](https://github.com/aseeber/PyFiji/issues/105)) |
| PyFiji's own tree | 46 | *has* `TurboReg `, lacks `Install PlugIn...` ([#74](https://github.com/aseeber/PyFiji/issues/74)) |

Two repairs, both reported rather than applied quietly:

- **The splice.** `TurboReg ` is inserted into the inventory from the install before anything
  is predicted, or ten submenus get measured under their neighbour's name with every number
  still looking plausible. It only ever *inserts* — a `delete` is a row PyFiji has not built
  and a `replace` is a disagreement an insertion cannot explain, so nothing is invented
  (`File ▸ Open Recent`'s fifteen redacted labels against fifteen real paths is exactly that
  shape). And Windows re-checks it: `Plugins` reports **47 rows with separators at 7 and 40**
  against the unspliced 46 with separators at 7 and **39**, so both the row and its position
  are the `HMENU`'s answer.
- **The pairing.** `--check` matches the reference to PyFiji by **label path**, not index path.
  **50 of the 115 popups sit at a different index in the two trees**, so an index-keyed
  comparison holds fifty popups against their neighbour and reports confident nonsense about
  widths that are in fact right.

**[#105](https://github.com/aseeber/PyFiji/issues/105) removed the middle row of that table,
and this is the correction to read into the rest of the section.** The splice was careful and
was still a reference leaning on the subject under test: the row came out of *PyFiji's* tree,
and Windows' row count and separator positions were what made that acceptable. Re-measuring
`command-inventory.tsv` against the same install — same `IJ_Prefs.txt`, byte-identical props,
orphan and shortcut dumps, **eight numbers moved and every one of them by one** — makes the
inventory the `HMENU`'s shape outright, `Plugins` at 47 rows with separators at 7 and 40 with
nothing spliced. The alignment still runs and now inserts nothing;
`python tools/install_drift.py --ijpath C:/Utility/Fiji.app` is the launch-free check for
whether that is still so. Nothing else in this document moves, and that is the useful part:
the splice had put the row in the right place.

## 5. What PyFiji is still short of: seven rows, and three were unknown

Of the 111 popups compared, **105 agree exactly**. All six disagreements are a missing row:

| popup | rows Fiji has that PyFiji does not build | width moves? |
| --- | --- | --- |
| `File ▸ Open Samples` | `Tracks for TrackMate (807K)` | yes, 235 → 232 |
| `File ▸ Import` | `N5` | no |
| `Plugins` | `Install PlugIn...` | no |
| `Plugins ▸ Shortcuts` | `*recent commands` | yes, 227 → 211 |
| `Plugins ▸ Tracking` | `TrackMate`, `Load a TrackMate file`, `Manual tracking with TrackMate` | yes, 252 → 161 |

Two of the five lose a row narrower than the widest, so their width survives it — which is why
a row count and a width are two assertions and not one.

**`Plugins ▸ Tracking`'s three were not previously known.** With `Install PlugIn...` missing,
every `Plugins` submenu from index 6 on lined up against its neighbour, so `Tracking`'s
shortfall was read as somebody else's disagreement. Pairing by label path is what surfaced
them — a finding about the comparison, not only about the tree. They belong to #74.

**There is no disagreement of the other kind**: not one popup where the rows are the same and
the layout differs. That is the strongest statement this reference supports, and it is the
ticket's answer.

## 6. Four popups were not reached, and they are rows rather than silences

`Plugins ▸ Multiview Reconstruction ▸ Batch Processing` closed between being found and being
read, and its three descendants were therefore never attempted. All four carry a `NOT REACHED`
row with the reason.

That is measuring.md's rule about `command_inventory.js`'s separator filter, in a second
place: an unmeasured popup that is merely *missing* from the file reads to the next session as
a popup that does not exist, and there are 115 of these — nobody notices a hole by counting.
`read_reference` additionally derives the unreached set from the tree, so a consumer cannot
compare 111 popups and report on 115.

**Being a row is what made them fixable, and
[#110](https://github.com/aseeber/PyFiji/issues/110) fixed them** — see §6a. The clicked
reference still says four, because it is a record of what a finger reached and editing that
would be the silence this section is about.

## 6a. A second instrument, and the pair says more than the coverage

`python tools/menutree.py --drive --ijpath C:/Utility/Fiji.app` opens all eight of Fiji's
drop-downs **by message** and walks each one, with nobody at the desk. One launch: **115
popups, 0 `NOT REACHED`, every `join` `ok`, 1261 row rects, and all 115 sizes confirmed by the
prediction.** `IJ_Prefs.txt` byte-identical (`e5e5f086ca8d58959b6ae07f12aa388b`, 6500 bytes).

The four popups were a **race**, so a retry was the answer rather than a wider guard.
`open_child` asks up to three times, and the three ways a submenu can fail —
`MN_OPENHIERARCHY` refused, no popup appeared, a popup appeared and was destroyed before
`GetMenuItemRect` could be asked about it — are three readings of the same transient window.
#73 lost the third and its three descendants went with it, because a parent that never opened
has no items to walk. One race, four popups, on the deepest subtree in the tree.

### Two references, because the gesture is not a detail

|  | `menu-geometry*.tsv` | `menu-geometry-driven*.tsv` |
| --- | --- | --- |
| how it was opened | a finger | `SC_KEYMENU`, `wParam == 0` |
| popups | 111 measured, 4 `NOT REACHED` | **115**, none unreached |
| `File ▸ Open Recent` | **EXPIRED** (§6b) | current |
| identified by | `how=shape` | `how=hmenu` |
| what it is the reference for | **placement** — a click is [map #64](https://github.com/aseeber/PyFiji/issues/64)'s door | **rows** — complete, and re-takeable with one command |

Merging them would have been cheaper and wrong. **The gesture moves 51 of the 115 popups**, not
one: `Plugins` slides 62 px and every one of the 50 submenus under it follows, because a submenu
is placed against its parent's rect. A single file with a `gesture` column would carry 51 origins
whose meaning depends on a value, and the reader who needed to know would be the one reading a
single row. Each table records the instrument that produced it — measuring.md's rule from #94,
where a modal launch and a windowless one became two tables for the same reason.

### What the pair buys that neither half could

**110 popups and 1227 row rects are now measured twice, by two instruments, and they agree
exactly** — every width, every height, every inset, every row rect, every separator position.
#73 could not state this: it had one instrument, so *"the size rules hold"* rested on the rules
agreeing with a single reading. What it says is that the rows a popup contains are a property of
the menu and not of how it was opened, which is precisely what licenses the driven file to be
the row reference while the clicked one keeps placement.

And it is **#108's gesture finding reproduced by a tool that was not built to test it**. #108
measured the 62 px on eight drop-downs with a purpose-built sweep; here it falls out of diffing
two references whose every other input is identical — same park (`1552,1137`), same eight bar
rects, same monitor, all asserted. The `y` never moves, on any of the 51. That is the sharp form:
`TPMPARAMS.rcExclude` keeps a popup clear of *what was clicked*, horizontally, and a
keyboard-opened menu has nothing to keep clear of.

## 6b. `File ▸ Open Recent`'s reference had expired, and the failure named PyFiji

Two tests were red before this ticket, and the assertion read
`File > Open Recent  assert (1223, 26) == (732, 26)` — which says **PyFiji lays this popup out
491 px too narrow**. Nothing about PyFiji or about the rules had changed. #73 measured fifteen
absolute paths, one of them 150-odd characters; this machine's recent list is now fifteen paths
of 97 characters apiece, so the same rules predict 732 where the reference says 1223.

This is the asymmetry trap the `command-inventory.tsv` drift note records, one asset over: a
check borrows its direction from whichever side is the reference, and gets it backwards exactly
when the reference is what moved. measuring.md prescribes the shape of the answer — *"give one
test the single job of saying the measurement has expired, so it is never spent in silence"* —
and `menutree.expired` is it, with three things keeping it from being a tolerance:

- **It cannot be spent while the widths agree.** The comparison is against what the install
  predicts *now*, so on a machine whose recent list still matches #73's it returns nothing.
- **It is granted to one named popup**, `EXPIRES_WITH_THE_PREFERENCES`, and only to the popup
  whose committed labels are redacted `<recent N>` — the one place in the tree where a reference
  cannot carry what it measured. Any other popup that disagrees is still a failure.
- **The claim moves to the instrument that can hold it.** The driven round re-took it, so the
  width *is* asserted — over there. An expired popup in a re-runnable reference is one command
  away from being a measurement again; in a HITL one it is somebody's afternoon.

**It changed branch, not only width, and that is a residue.** At 1223 px the submenu did not fit
to the right of the `File` drop-down and Windows flipped it **left**, landing at x=334; at 732 it
fits and lands at 1773. So the two references exercise two arms of the *submenu* placement rule,
and which arm this popup takes is a property of one machine's recent-file list. Nothing here
asserts a submenu's origin — only the eight drop-down origins are held to `dropdown_origin` — so
this is named rather than claimed. The flip-left arm has a specimen in the clicked file and
**lost** it in the driven one, which is the one way the driven reference does not dominate.

## 6c. The 210 submenu origins nothing was reading, and the arms Fiji actually reaches

The bullet at the foot of this document used to say *"no submenu's origin is asserted, by either
instrument"*. [#111](https://github.com/aseeber/PyFiji/issues/111) closed that, and it needed no
Fiji: both references already carried an `at_x`/`at_y` for every popup they reached, so the
evidence had been sitting in the repository since #73 — **210 readings of Windows' own submenu
placement, 110 of them taken twice** — with only the eight drop-down origins ever read.
`python tools/menutree.py --origins` is the sweep, and it runs with no install, no Qt and no
launch.

**Every one of the 210 is where `submenu_origin` says**, which is §1's result for the other rule:
fitted to about six specimens by #23 and #24, held to a whole tree, and it holds. It is 210 and
not 214 because the clicked round never reached `Plugins ▸ Multiview Reconstruction ▸ Batch
Processing`, so four submenu origins do not exist to be read on that instrument.

### The census, which is the half a green comparison cannot say

*No disagreements* over 107 popups is compatible with a rule whose fallbacks are never taken, so
the useful output is per **arm**, and a zero in it is a finding. `submenu_origin` is two
independent `if`s, so what its docstring's four-row table describes is really a 2×3 product:

| | `down` | `up` | `monitor-bottom` |
| --- | --- | --- | --- |
| **`right`** | 67 / 71 | 7 | 4 |
| **`flip-left`** | 8 | **none** | **none** |

(clicked / driven where they differ; the y-ambiguous readings below are not in these cells.)

All five arms have Fiji specimens. The arm #24 added because `File ▸ Import` lands there — the
clamp to the monitor's bottom — turns out to have **four** tree specimens rather than the two it
was measured on: `File ▸ Open Samples`, `File ▸ Import`, `File ▸ Save As` and
`Image ▸ Lookup Tables`, whose mirrors would land 114 to 522 px above the monitor's top.

**And nothing in Fiji's tree runs out of room on both axes at once** — *at this park*. The
vertical fallbacks are evidenced only while the horizontal one is not taken, which is a narrower
claim than *all four branches hold* and is the one **this** reference supports. That is worth
having as a number rather than an impression: a rule read as a table of arms hides its own
interaction cells, and two of these six had never been seen. §6d fills both, by moving the frame
until they exist — which is the other half of the finding, because *"nothing in the tree reaches
it"* turned out to be a statement about where the tree sat.

### Seventeen readings are silent, and sixteen of them cannot ever speak

An arm is only a specimen for itself where the *other* arms on that axis give a different pixel,
so the census classifies by which formula produced the answer and reports a coincidence as
`ambiguous` rather than taking the first match. Seventeen y readings are that:

- **Fifteen** are one-item popups. A one-item popup is `POPUP_ITEM_H + 2 × POPUP_CLIENT_INSET`
  = 32 px tall and hangs off a 26 px row, so *item top − inset* and *item bottom + inset − height*
  are the same pixel **by construction** — the popup is exactly as tall as its own parent item
  plus the two frames. No one-item submenu can ever evidence the vertical flip, wherever Windows
  puts it.
- **`Plugins ▸ Scripting`** is a sixteenth that also ends on the monitor's bottom edge, so all
  *three* y formulas agree.
- **`Plugins ▸ Labkit ▸ Macro Recordable`** ends there too, at 110 px, so the main rule and the
  clamp coincide.

Taking the first match would have counted all sixteen as evidence for the main rule and reported
91 specimens for it instead of 75.

### `>` against `>=`: settled vertically, open horizontally

A rule tested only on cases that miss by hundreds of pixels has not been tested where it could be
wrong, so the boundary was asked directly — swap one comparison, keep everything else, and count
what stops agreeing with Windows.

**The vertical test is strict, and exactly one popup in the tree says so.**
`Plugins ▸ Labkit ▸ Macro Recordable` ends on the monitor's bottom edge, so a `>=` sends it to the
mirror and 78 px up from where Windows put it. The interesting part is that this is one of the two
readings whose *arm* is ambiguous: **arm-ambiguity and condition-evidence are different
questions**, and a census that only counted discriminating arms would have called this boundary
unevidenced. Its two coinciding arms are `down` and `monitor-bottom`; the formula a `>=` reaches
for is `up`, which neither of them is.

**The horizontal test is not settled by these 210.** No submenu lands on the monitor's right edge
— the tightest fit is 45 px (`Help ▸ Examples ▸ Python`) and the tightest overflow 28 — so a `>=`
there agrees with all 210 readings. Nor is the clamp's own guard, `if y < screen[1]`: reaching it
needs a mirror that lands *exactly* on the monitor's top, and the four popups that take the clamp
overshoot it by 114 to 522 px. Both were left as residues rather than claims, and both are
**settled in §6d** — by parking the frame at the pixel that makes the specimen exist, which is
cheaper than the `--submenu` probe this section expected to need and one rung stronger.

### Two more things the pair of references buys

**The gesture tightens the horizontal bracket by the same 62 px.** `Plugins` and its fifty
submenus sit 62 px further left when the drop-down is opened by message, so every one of them is
62 px further from the monitor's right edge: `Plugins ▸ Stitching ▸ deprecated` overflows by 90 px
under a finger and by 28 under a message. Neither reaches the edge, so this settles nothing — it
says the AFK round is *strictly better evidence* about the horizontal comparison, which a single
instrument could not have said either way.

**The flip-left arm does not rest on the one popup that expires.** §6b left that open: `File ▸
Open Recent` changed arm between the two rounds, and it is the only reading in the tree that goes
stale without anybody touching the repo. It is not the arm's only specimen — **nine in each
reference, eight of them the same eight** (seven `Plugins` submenus deep on the right of the
screen, plus two of `Help ▸ Examples`'), none of them a preferences reading. The clicked file's
ninth is `Open Recent` and the driven file's is `Batch Processing`, so the two files lose and gain
a specimen for entirely unrelated reasons and both still carry nine.

### The cascade hazard, turned into the strongest thing here

A submenu's origin is relative to its parent, so #110's finding that `Plugins` slides 62 px and
all fifty submenus under it follow is the mechanism working — and it is also the failure mode
#111 was raised warning about: a comparison that got one parent wrong would report fifty
disagreements and bury whichever one was real, which is §3's shape again.

Neither reference reports any. Every one of the fifty is placed by the rule from **its own
parent's** slid rect, in both files, so the 62 px cascade is *derived* rather than fitted: one
rule, one tree, two positions, 100 origins reproduced.

### What a disagreement would have meant, decided before there was one

Three different things, and three different tickets — written down in advance because a failure
invites whichever reading is nearest to hand:

- **Windows putting a popup somewhere else** → the rule is wrong.
- **`pyfiji.ui.menu` laying its own submenu out elsewhere** → the rule is right and *not
  consulted*. `_windows_origin` returns `None` for a computed position off the monitor's top or
  left, leaving Qt's answer standing. It declines on **none** of these 210, so PyFiji reaches the
  rule on every submenu in the tree — asserted, because "the rule holds" and "the rule is used"
  are not the same claim.
- **Qt putting a submenu where Windows would have anyway** → the third arm is still *correct by
  accident*, which `submenu_origin`'s docstring records and which this sweep cannot see either
  way. The sweep compares Fiji's measured origins with the rule and never asks PyFiji anything.

## 6d. The three corners, reached by moving the frame instead of waiting for a specimen

[#112](https://github.com/aseeber/PyFiji/issues/112) took §6c's three residues and made specimens
for all three, in **one launch**. `python tools/menutree.py --parks --ijpath <install>` drives the
whole driven round at six positions; `--origins` then reads the resulting
`menu-geometry-parked.tsv`, park by park and as a union.

**Every one of the 852 measured submenu origins is where `submenu_origin` says** — the 210 §6c
already had, plus 642 more over six parks — and the function needed **no change**. That is the
headline and it is not the interesting part.

### A residue that says "nothing in the tree reaches it" is a claim about the tree's position

Each of the three was a fact about where the frame sat, and `park_frame` moves the frame by whole
pixels, so each was arithmetic rather than a search. #110 measured that a submenu's origin follows
its parent exactly; the eight bar items translate with the frame; `dropdown_origin` places the
drop-downs and `submenu_origin` cascades below. That model **reproduces all 115 measured origins of
the driven reference**, so it can be asked *which park puts which submenu in which arm* and be
believed. The parks in `PARKS` are its answers, each carrying the specimen it was solved for.

Two things this discipline bought that a spread of hopeful parks would not:

- **Every specimen has an ancestor chain in already-evidenced arms.** A boundary specimen hanging
  off a boundary parent is a cascade, not a reading — §6c's own hazard, one generation up.
- **The launch was spent on specimens known to discriminate.** §6c's `Plugins ▸ Scripting` is the
  trap: slack 0 on an arm no formula can name. Solving first means the sweep never pays for one.

### The 2×3 product, filled

| | `down` | `up` | `monitor-bottom` |
| --- | --- | --- | --- |
| **`right`** | 84 | 12 | 4 |
| **`flip-left`** | 32 | **6** | **2** |

Distinct submenus over all eight rounds, so a subject measured at four parks counts once — the
number that looks like coverage and is not. Both formerly-empty cells are filled, and
`flip-left+up`'s six are `Analyze ▸ QuickPALM`, `Help ▸ Examples ▸ Macro`,
`Help ▸ Examples ▸ JavaScript`, `Image ▸ Stacks ▸ Tools`, `Plugins ▸ Labkit ▸ Macro Recordable` and
`Plugins ▸ Process`.

**The interaction was the one worth measuring rather than assuming.**
`dropdown_origin`'s third branch moves *both* coordinates (§2, #108) — a rule that looked like two
independent axes right up to the case that needed both. `submenu_origin` does not: with no room on
either axis it takes each axis's own fallback and nothing else happens. A reading, not a reading of
the code's shape.

### And two is all `flip-left+monitor-bottom` will ever have

Not a shortage of searching, and the argument is worth keeping because it is the honest form of *no
specimen*. The clamp is only reached when the mirror fails
(`item_bottom + inset − height < screen[1]`) and the mirror is only computed when the main rule
overflowed (`item_top − inset + height > screen[3]`). With a 26 px parent row those two cross at
`item_top = 707` — so **no submenu shorter than 737 px can take the clamp at any park**, which is
7 of the 107. Four of those seven hang off `File`, `Edit` and `Image`, the leftmost bar labels, and
would need the frame parked past x=2101 for the submenu to overrun the monitor's right edge too —
outside the box. So the answer is a property of where Fiji puts its bar labels.

The box is the frame **wholly on the primary monitor**, `px 0..1935`, `py 0..1324`, and that is a
deliberate constraint rather than an oversight: the second screen is 2560×1440 at 150%, and a popup
that wandered onto it would be measured against the wrong monitor rect — the one input this rule
cannot be wrong about and still agree.

### All three comparisons, settled by specimens on the boundary

Each mutant run over all 852 readings and compared with **Windows**, not with the rule:

| loosened | killed by | what Windows does at the boundary |
| --- | --- | --- |
| `x + width >= screen[2]` | **8** submenus | keeps the main rule's x; a `>=` flips it left |
| `y + height >= screen[3]` | `Plugins ▸ Labkit ▸ Macro Recordable`, in 6 rounds | keeps the main rule's y |
| `y <= screen[1]` | **4** submenus | keeps the *mirror* at y=0; a `<=` clamps to the monitor's bottom |

So all three comparisons are strict, measured rather than argued from symmetry. The 8 are
`Analyze ▸ Local Thickness`, `Help ▸ About Plugins`, `Help ▸ Examples`,
`Help ▸ Examples ▸ JavaScript`, `Help ▸ Examples ▸ Macro`, `Plugins ▸ Examples`, `Plugins ▸ HDF5`
and `Plugins ▸ Macros`; the 4 are `Edit ▸ Selection`, `File ▸ Save As`,
`Help ▸ Examples ▸ JavaScript` and `Plugins ▸ Process`. **`Help ▸ Examples ▸ JavaScript` parked at
1609,539 settles two of the three at once**, at (2382, 0): its right edge lands on 2560 and its
mirror lands on 0.

### The two controls ride inside the sweep

Not appeals to a file taken months ago, which is the difference between a control and a hope:

- **The first park is the reference park**, so that round has to reproduce
  `menu-geometry-driven.tsv`. All **115 of 115** origins do. That is what says moving somebody
  else's top-level window with `SetWindowPos` is the same move `ij.setLocation` made — if AWT and
  Win32 disagreed about where the frame was, every park below would be measuring an offset desktop
  while agreeing with itself.
- **A popup's size is a property of the tree, not of the park.** Zero popups changed size across
  six rounds or against the driven reference — 115 popups agreeing six times, which is also a
  re-take of the drift check (`docs/agents/measuring.md`).

And the launch cost what #110's did: `IJ_Prefs.txt` md5 `e5e5f086ca8d58959b6ae07f12aa388b` before
and after, every park landing on the exact pixel it was asked for, no popup lost, no drop-down
misidentified.

## 6e. The other side of the hop: where Qt actually puts a shown menu

[#115](https://github.com/aseeber/PyFiji/issues/115). Everything above measures **Windows** and
holds the rules to it. `pyfiji.ui.menu.Ij1Menu` applies those rules in `showEvent`, and
`_windows_origin` is deliberately *"a function of widget state and nothing else … so it can be
asserted without showing a window, which the test suite never does"*. So the rule was measured
against Windows, the wiring against the rule, and nothing had asked a **shown** window where it
ended up. `tools/qt_origins.py --sweep` is that reading: 609 popups of PyFiji's own tree, seven
parks, `docs/wayfinder/qt-menu-origins.tsv`.

**Every one landed where the rules say**, and both witnesses agree on every row — Qt's
`geometry()` after the fact and Windows' `GetWindowRect`, which is also what says the two
coordinate spaces coincide on this monitor. So `showEvent`'s `move()` survives
`QWidgetPrivate::show_helper` calling `show_sys()` afterwards; that sentence in `ui/menu.py` was a
reading of `qwidget.cpp` and is now a measurement.

### Three positions per popup, and the third is what makes the other two mean anything

Per row the reference records where **Qt** had put the menu when the show event was delivered (an
event filter runs ahead of the widget's own handler), where the **rule** says, and where
**Windows** had the window afterwards. `verdict` combines them:

| verdict | readings | what it means |
| --- | --- | --- |
| `ours-stood` | 441 | Windows' rect is the rule's answer **and Qt wanted another pixel** |
| `ambiguous` | 168 | all three agree, so the reading evidences neither |
| `ours-overridden` | 0 | Qt's answer stood |
| `elsewhere` | 0 | none of the three — this would have been the finding |

The 168 are the point of the round. They are compatible with `showEvent` doing nothing at all, and
a count of readings would have reported them as coverage — CONTEXT.md's seventy-sixth caution, and
the seventy-first one level up: there two formulas of one rule coincided, here a whole second
implementation does.

### What each arm can and cannot witness

Derived from which formula produced the coordinate, never by re-testing the condition, and with
Qt's divergence per axis (`dx`, `dy`) beside it:

| surface | x arm | y arm | readings | Qt differs on x | on y |
| --- | --- | --- | --- | --- | --- |
| dropdown | `item-left` | `below` | 46 | 0 | 46 |
| dropdown | `clamp-right` | `below` | 7 | 0 | 7 |
| dropdown | `mirror-left` | `monitor-bottom` | 3 | **0** | **0** |
| submenu | `right` | `down` | 287 | 287 | 0 |
| submenu | `right` | ambiguous | 68 | 68 | 0 |
| submenu | `right` | `monitor-bottom` | 18 | 18 | 0 |
| submenu | `right` | `up` | 2 | 2 | 2 |
| submenu | `flip-left` | `down` | 141 | **0** | **0** |
| submenu | `flip-left` | ambiguous | 18 | **0** | **0** |
| submenu | `flip-left` | `up` | 13 | **0** | 13 |
| submenu | `flip-left` | `monitor-bottom` | 6 | **0** | **0** |

Read down the two right-hand columns and the answer to #115's three arms falls out:

- **`flip-left`+`up` is the one that witnesses**, and it witnesses hard: Qt mirrors to our exact
  x and then goes to the bottom of the *screen* where Windows goes to the bottom of the *item*, so
  the two answers are **26 to 603 px** apart and all thirteen windows landed on ours. Nine
  distinct submenus over three parks, so it is the branch's behaviour and not one popup's.
- **`flip-left`+`monitor-bottom` cannot witness anything.** Six readings over four submenus, `dx`
  and `dy` both zero. `submenu_origin`'s docstring suspected exactly this — the clamp was *"correct
  by accident, because Qt's own answer happens to be the same pixel"* — and this is that suspicion
  measured on the Qt side.
- **`dropdown_origin`'s third branch is Qt's answer on both axes.** Three readings, `Plugins` and
  `Analyze`. Qt shifts sideways by `actionWidth` exactly as the rule slides to the item's right,
  mirrors when that overruns exactly as #114 measured Windows doing, and pins to the monitor's
  bottom. The arm two HITL Fiji launches were spent on is the arm PyFiji cannot get wrong.

The two small divergences hold everywhere else and are what keep the round from being silent: Qt is
**one pixel low** on 53 of the 56 drop-downs (`QMenuBarPrivate::popupAction` offsets from the 20 px
footprint, the rule from the 19 px band) and **one pixel out horizontally** on 374 of the 375
ordinary submenus (`PM_SubMenuOverlap` against `1 - POPUP_CLIENT_INSET`).

### And one boundary specimen, worth 369 px

`Image ▸ Video Editing` at park (2112, 616) is 151 px wide with its parent item's right at 2412, so
`item[2] - inset + width` is **exactly** the monitor's right edge. `submenu_origin`'s `>` keeps it
in the main arm at 2409; **Qt mirrors it, to 2040.** §6d settled that comparison against `>=` with
eight Fiji submenus landing on 2560; this says what getting it wrong would cost on screen — more
than two popup widths, in the one place the two toolkits diverge by anything but a pixel.

### What the round cost, and why it is re-runnable

Nothing of what a Fiji round costs. The subject is our own process, so parking is `win.move()`
rather than cross-process `SetWindowPos`; there is no `IJ_Prefs.txt` in reach and no launch to lose;
the always-on-top browser is irrelevant because the reading is geometry and not pixels; and the
gesture cannot matter, because `QMenuBar::mousePressEvent` and `keyPressEvent` both end in the same
`popupAction`. `--check` re-takes all 609 and diffs them column for column, and did so identically.
The seam is an instrument plus a committed reference precisely so the suite keeps `conftest.py`'s
promise that nothing is shown.

## 7. Four hazards, each of which cost a pass

- **The launch's fifteen minutes is the budget, not the operator's patience.**
  `menubar_fiji.js` holds Fiji for `1800 × 500 ms` and then `halt(0)`s regardless, **deleting
  its own ready marker on the way out**. `measure()` had no liveness check, so it polled a
  dead desktop for popups until its own timeout, printing nothing — indistinguishable from an
  operator who has not clicked yet. One whole pass went that way.
- **A popup that vanishes mid-read must not cost the run.** `MonitorFromWindow` returns NULL
  for a handle Windows has already destroyed and `GetMonitorInfo` then fails with 1461,
  `ERROR_INVALID_MONITOR_HANDLE`. Letting that exception out lost fifteen already-measured
  popups and four clicks with them.
- **`update()` is not "replace".** A menu clicked a second time was supposed to replace its
  rows; the previous round's *descendants* kept their old keys, so a round that walked the
  wrong subtree could not be corrected by clicking again.
- **A shortfall needs to be a printed number, not arithmetic.** The first pass reported
  `Help 3 popups` where the tree has ten and said nothing else. Each round now prints
  `3 popups of 10` and names every popup it could not reach.

## What this does not say

- The third branch has **one Fiji specimen**, `Plugins`, and the rule now follows it. What
  separates AWT's drop-down from our own probe's is still unmeasured — §2a says what it is not
  and §2b what would settle it.
- **One parked position, for the eight *drop-down* origins.** `menu-geometry-bar.tsv`'s eight were
  measured with the frame at `1552,1137`, so the below-branch has one specimen (`Window`) and the
  fits-neither branch one (`Plugins`). §6d parks the frame six times and holds `submenu_origin` to
  all of it, but it does not re-open the drop-down question: `dropdown_origin`'s two horizontal
  clamps are #108's driven sweep's and its third-branch slide is still the mouse's alone.
- **One monitor, 2560×1440 at 100%.** Nothing here exercises the scroll clamp, and the second
  screen at 150% is untouched.
- **`File ▸ Open Recent`'s width is still not assertable from anything committed.** Its fifteen
  rows are one teammate's absolute paths, the widest labels in the tree; the reference records
  what Windows made of them and the labels stay `<recent N>`. The prediction for that one popup
  is read from the install at run time, and with no install it is reported as unpredictable
  rather than quietly predicted wrong. **And it is the popup that expires** — §6b.
- **The clicked round's *coverage* is not re-takeable.** #110 made the round AFK, so the driven
  reference can be re-taken against any install with one command; the clicked one still needs a
  person, which is why #73's four `NOT REACHED` rows and its expired popup stay as they are.
  What is asserted about the *shipping* gesture is therefore eight origins and 110 corroborated
  popups, and it will stay eight until somebody sits down again.
- ~~**Two of `submenu_origin`'s six combinations have no specimen**, and the horizontal `>` is not
  settled.~~ **All six are measured and all three comparisons are settled** — §6d, by parking the
  frame at the pixel that makes each specimen exist. What is left is one monitor's worth: every
  reading here is against a 2560×1440 screen at 100% whose top-left is the desktop's origin, so
  `screen[1]` and `screen[3]` have only ever been 0 and 1440.
- ~~**The submenu origins are Windows' against the rule, not PyFiji's against Windows.** §6c
  asserts that `pyfiji.ui.menu` would *consult* the rule on all 107 rather than falling back to
  Qt's own answer, which is a weaker thing than asserting where Qt put them. Where Qt agrees with
  Windows by accident — which `submenu_origin`'s docstring records for the arm #24 added — is
  still not visible from anything committed. **And the parks do not widen that half at all**:
  PyFiji's own window is not parked, so its tree still reaches four of the six cells and the two
  §6d added are arms the rule is now measured in and PyFiji cannot get to.~~ **§6e reads it**:
  PyFiji's window parks with `win.move`, 609 shown popups land on the rules, and *where Qt agrees
  by accident* is now a column of the reference rather than a worry in a docstring — 168 of the
  609, including both of the cells §6d added.
- **What §6e still does not reach is a second toolkit version and a second monitor.** Every Qt
  reading is PySide6 6.11.1 on the 100% primary; the 150% screen has an unmeasured
  logical-to-physical conversion in front of every one of these rules, and the round says so in
  its env table rather than sweeping it.
