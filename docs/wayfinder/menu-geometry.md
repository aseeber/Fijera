# The size rules hold on 111 popups, and so does the placement rule now

Findings from [The drop-down widths that were never a
measurement](https://github.com/aseeber/PyFiji/issues/73). Fiji's own drop-down and submenu
geometry, read off the live `HMENU` for **111 of its 115 popups**, and PyFiji held to it row
rect for row rect.

The ticket was raised on a caveat `menus.py` used to carry — *"the shortcuts here are
incomplete, so no drop-down's width is a measurement"* — which the props port and the jar scan
had already removed by the time this ran. The measurement is what closes it, and the answer is
short: **every popup Windows opened is the size the rules predict, and 105 of the 111 are the
size PyFiji lays out — the other six differ because PyFiji is missing a row, never because it
laid the same rows out differently.**

**#73 left one placement rule wrong by 62 px and
[#108](https://github.com/aseeber/PyFiji/issues/108) closed it**, so all eight drop-downs now
land where `dropdown_origin` says. §2 is the corrected finding, §2a the eleven cases and the
control that settled which of two instruments to believe, §2b what is still open. The rest of
this document is #73's and stands.

## What was actually under test, which is not what it looks like

Before the launch, all 115 widths and heights were already predicted from `popup_item_width`,
`popup_width`'s two pads and `popup_height`, and PyFiji's Qt layout already reproduced every
one of them exactly. So this measurement is **not PyFiji against the rule**. It is the rule
against Windows, on 115 popups instead of the four it was fitted to — the sixteenth standing
caution's shape, and the reason this was its own ticket.

```bash
python tools/menutree.py --predict --ijpath C:/Utility/Fiji.app   # 115, no Fiji
python tools/menutree.py --measure --ijpath C:/Utility/Fiji.app   # HITL, eight clicks
python tools/menutree.py --check   --ijpath C:/Utility/Fiji.app   # reference vs PyFiji
```

**Eight clicks buy 107 submenus.** `tools/menupopup.py` had established that nothing on this
desktop can open a menu-bar drop-down — `AwtMenu::AddItem` passes the peer pointer as
`lpNewItem` under `MF_OWNERDRAW`, so no Fiji menu item is a *string* in the `HMENU` and
`SC_KEYMENU` has no mnemonic to match. What that write-up had no reason to ask is that #23's
`MN_SELECTITEM`/`MN_OPENHIERARCHY` work on any popup that is **already** open: they cannot
open a drop-down, but once a person has, every submenu below it is reachable by message,
recursively, with no synthetic input. So the finger is needed once per top-level menu.

`IJ_Prefs.txt` is byte-identical (`d1fc18b3d7431085ed274644948b5e0c`, 6840 bytes) across all
four launches, each of which reached `halt(0)`.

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
- **The third branch's clamp.** Narrowed rather than closed, and by the finding above: the
  keyboard route that can reach these parks never slides sideways, so it has nothing to clamp.
  Posing the question needs a *clicked* drop-down whose slid position would overrun the
  monitor — a person at a particular park.
- **The four `NOT REACHED` popups** of §6. The message route reaches them in principle, and
  there is a hazard in the way: `menutree.py` identifies which menu the operator opened by
  matching `dropdown_origin` against the rect (`how=shape` is the *fallback*), and the
  keyboard route breaks exactly that for `Plugins` — the one menu whose popups are missing.
  Doing this AFK means giving that tool the `MN_GETHMENU` witness first. See §2c.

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
- **One parked position.** All eight drop-downs were measured with the frame at `1552,1137`, so
  the below-branch has one specimen (`Window`), the fits-neither branch has one (`Plugins`) and
  the two horizontal clamps have none from Fiji — they remain the probe's, as
  `dropdown_origin`'s docstring says.
- **One monitor, 2560×1440 at 100%.** Nothing here exercises the scroll clamp, and the second
  screen at 150% is untouched.
- **`File ▸ Open Recent`'s width is still not assertable from anything committed.** Its fifteen
  rows are one teammate's absolute paths, the widest labels in the tree; the reference records
  what Windows made of them and the labels stay `<recent N>`. The prediction for that one popup
  is read from the install at run time, and with no install it is reported as unpredictable
  rather than quietly predicted wrong.
