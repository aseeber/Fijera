---
status: accepted
date: 2026-07-25
deciders: aseeber
supersedes:
superseded-by:
---

# 6. PyFiji reproduces AWT's classic owner-drawn menus, not the host theme

## Context

[#19](https://github.com/aseeber/PyFiji/issues/19) settled how Fiji's menu bar looks at rest and stopped there. Everything a menu does when you *use* it — the highlight under a selected item, the disabled state, and every drop-down — was still Qt's defaults, and none of it had been compared to anything.

[#20](https://github.com/aseeber/PyFiji/issues/20) went to measure it and found a decision nobody knew was there.

`AwtMenu::AddItem` (jdk8u, `src/windows/native/sun/windows/awt_Menu.cpp:235`) does this:

```cpp
UINT flags = MF_STRING | (enabled ? MF_ENABLED : MF_GRAYED);
flags |= MF_OWNERDRAW;
```

Unconditionally, for every AWT menu item ever created. And an owner-draw item takes Windows off the **themed** menu path entirely — Windows stops drawing the item, so none of the theme's item chrome applies, and the popup frame it draws around them is the classic one.

Measured A/B in a single process on the target desktop, with `IsAppThemed()` returning 1 both times:

| items | border | field |
|---|---|---|
| plain `MF_STRING` | (229,229,229) | (249,249,249) — Windows 11 |
| `MF_OWNERDRAW` | (160,160,160) | (240,240,240) — classic |

So **Fiji's drop-downs are 1990s Windows menus running on a Windows 11 desktop**: a 1 px grey border, a hard-edged full-bleed highlight with square corners, an etched separator, and disabled text drawn twice as an emboss. Not a quirk of this install, not a manifest artefact, not something a Windows update will change — a consequence of one line of AWT that has been there for decades.

Confirmed on the real Fiji, not only on a probe. An AWT `PopupMenu` opened inside Fiji's own process measured a 1 px (160,160,160) border, a (240,240,240) field, a 3 px client inset, 26 px items and a 9 px separator — every number identical to the owner-draw probe's, with the emboss visible on a disabled item. Asset: [`docs/wayfinder/menupopup-fiji-169x239.png`](../wayfinder/menupopup-fiji-169x239.png).

That reframes what looked like a numbers question. The question is not "which grey" but whether PyFiji reproduces a deliberately old-looking menu inside a modern desktop, or treats classic-vs-themed as a platform artefact and leaves Qt's modern menu standing.

## Decision

**Reproduce the classic appearance. Pin it as constants, and draw it through a style rather than a stylesheet.**

### 1. Classic, in full

[ADR 0001](0001-fidelity-target.md)'s bar is that a teammate does not notice the swap, and [ADR 0005](0005-fiji-window-target.md)'s rule is that Fiji's defects get reproduced rather than improved on. Both point the same way here, and a third argument decides it: PyFiji's menu **bar** is already pixel-exact against the classic native band. A themed Windows 11 drop-down hanging off a classic menu bar would look wrong as a pair in a way that neither half looks wrong alone.

So: the border, the field, the hard-edged highlight, the 26 px item, the 13 px check gutter, the etched separator, the submenu arrow, and the emboss.

Including the parts that are bad. A disabled item that is also selected gets `COLOR_GRAYTEXT` (109,109,109) on the full `COLOR_HIGHLIGHT` (0,120,215), because `ODS_SELECTED` decides the background before enablement does and the emboss is skipped when selected. Dark grey on saturated blue is barely legible. It is reproduced, and asserted, so that it cannot be quietly fixed into something readable.

### 2. Pinned as constants, including the one a user can theme

`pyfiji.fiji_menubar` holds the values. Every one is fixed on any Windows install **except** `COLOR_HIGHLIGHT`, which follows the user's accent colour — (0,120,215) is the default, and a user who picks orange gets orange.

Pinned anyway, and the reason is ADR 0001 rather than convenience: one appearance rendered identically on every OS, and `GetSysColor` does not exist on the other two. Querying it would mean a platform branch, a fallback constant that has to be chosen anyway, and machine-dependent test expectations — which would dissolve the reference-pixel discipline the whole comparison rests on.

The cost is explicit: on a themed Windows desktop, PyFiji's highlight will differ from the Fiji running beside it. That is a known, bounded divergence in one transient state, recorded at the constant, and it introduces a **new class of caution** to `CONTEXT.md` — a pinned platform value whose source is themeable, where a future re-measure may legitimately contradict the pin without anything having regressed.

### 3. A Qt style, not a stylesheet

Two of the rules cannot be written as a stylesheet at all: the disabled label is drawn *twice*, and the separator is an etch rather than a line. Once a custom `drawControl` exists for those, the rest belongs beside it — so `pyfiji.ui.menu_style.Ij1MenuStyle` owns the whole drop-down.

This is not a free choice, and the trap is worth recording because it half-works. **Any** stylesheet rule matching `QMenu`, however narrow, makes Qt paint menu *items* itself and silently stop calling the style's `drawControl` — while still calling its `sizeFromContents`. The measured heights come out right, the separator still looks etched because `QCommonStyle` draws an etched one too, and only the label's position gives it away. So `MainWindow`'s background is scoped to `MainWindow` instead of cascading, and no stylesheet touches popups.

## Consequences

**The drop-downs become the fourth surface with a real target**, alongside the toolbar's widget reference, text's renderer references and the menu bar's platform reference. Asserted in `tests/test_menu_popup_vs_fiji.py` against numbers measured from Fiji — including several read directly off Fiji's own captured popup — with `tools/menupopup.py` to re-measure and `tools/menupopup_fiji.js` to open the popup being measured.

**The capture rule in `CONTEXT.md` and `tools/menuband.py` was wrong and is corrected here.** Both said `GetWindowDC` + `BitBlt` works "for a window in our own process". Ownership is not the gate. Measured across ten windows: Chrome, UWP and `Windows.UI.Core` come back solid black while a screen read of the same rectangle has content — so it is not a screen read, it reads a per-window surface — and Fiji's popup returns real pixels from another process entirely. The rule is **GDI versus composited rendering**: the DWM redirection surface only holds pixels for a window that draws through GDI. AWT is pure GDI, so any AWT window in any process is capturable. That is a considerably stronger tool than #19 believed it had.

**Two things are deliberately not decided here**, because they were not measured, and each has its own ticket:

- ~~The **accelerator column**. Its position is readable from `DrawSelf` (`TA_RIGHT` at `textRect.right - checkWidth`) but not from pixels: AWT never sets `shortcutLabel` on a `PopupMenu` item, so the only popup this desktop would open is the one kind that cannot show one. Proved rather than assumed — Fiji's popup was granted 147 px where the with-accelerators request would have been 185, and Windows never grants less than it is asked for. PyFiji draws the column from the source read; the pixels behind it are owed.~~ **Settled by [#21](https://github.com/aseeber/PyFiji/issues/21), and the reason AWT sets no `shortcutLabel` turned out to matter.** It is not popup-ness: `WMenuItemPeer.readShortcutLabel` walks the peer's parent chain for a `WMenuBarPeer` and nulls the field when it finds none, under a comment naming JDK bug 6288578 — suppressing shortcuts in popups was a deliberate fix. So the pixels came from an owner-draw probe of our own instead (`tools/menupopup.py --accel`), where Windows lays out and draws an item with a real accelerator in it, and `POPUP_WIDTH_PAD` is measured with one present rather than argued for. The column's *contents* are the stronger half: they live in a Java field where no Win32 call reaches, and `fiji_menubar.accelerator_text` holds what `MenuShortcut.toString()` returned from Fiji's own JVM. Qt's own strings are barred twice over — `getKeyText` spells punctuation out, so Window > Show All reads `Ctrl+Close Bracket` where `QKeySequence` reads `Ctrl+]`, and `NativeText` is per-OS besides.
- The **check-mark glyph**. It is not Windows': `DrawCheck` loads a 26x26 1-bpp `CHECK_BITMAP` resource out of `awt.dll` and `StretchBlt`s it into the gutter. Where it goes is pinned (its ink starts at gutter column 2 on Fiji's own popup); what it looks like is not, because shipping a glyph derived from a JDK resource is a licensing question of the kind [ADR 0004](0004-lgpl-compliance.md) already had to take seriously, and it should be answered as one.

**And where the thing the submenu arrow promises actually appears is Windows', settled by [#23](https://github.com/aseeber/PyFiji/issues/23).** This ADR pinned the arrow while saying nothing about the popup it opens, which turned out to be one sentence in client coordinates: *the submenu's client top-left is the parent item's top-right*, so the two client areas abut and the 6 px overlap between the two windows is only their two frames. Both fallbacks are that rule mirrored on whichever axis ran out — the window's right edge takes the parent's client left when there is no room to the right, its client bottom takes the item's bottom when there is none below. Measured on **Fiji's own popup** in all three cases, not on a probe: a menu popup answers `MN_SELECTITEM` and `MN_OPENHIERARCHY` cross-process, so the parent is a real `PopupMenu`, the child a real `Menu`, and Windows did the placing. `AwtMenu::AddItem` sets `MF_POPUP` and no position flags, so there was no AWT half to separate out. Qt's own rule is the same shape and agrees exactly on the flip, is one pixel out horizontally, and is badly out when the submenu will not fit below — it goes to the bottom of the *screen* where Windows goes to the bottom of the *item*, 140 px apart in the measured case. `pyfiji.ui.menu.Ij1Menu` applies the rule in `showEvent`, which runs before the window is mapped. ~~One boundary stated rather than crossed: a popup too tall for the screen is a separate surface with scroll arrows on it.~~ **Crossed by [#24](https://github.com/aseeber/PyFiji/issues/24), and it needed no new placement rule at all** — see below.

**And where a top-level drop-down sits is Windows' too, settled by [#25](https://github.com/aseeber/PyFiji/issues/25) — and it is not the submenu rule rotated.** Stated in *window* coordinates this time: *the drop-down's window top-left is the bar item's bottom-left*, so the drop-down's own frame lands on the 1 px border row under the band and its client stands one `POPUP_CLIENT_INSET` clear of it. That is the mirror image of a submenu, whose *client* abuts its parent item and whose window therefore overlaps the parent's by two frames — same shape of rule, one inset apart, and neither derivable from the other. The fallbacks take whichever axis ran out: x clamped into the **monitor** at either edge, window bottom to the item's *top* when there is no room below, and window bottom to the monitor's bottom when there is no room either way. Measured on **Fiji's own menu bar**, and the last rung is a person's finger rather than a message: `AwtMenu::AddItem` passes the peer pointer as `lpNewItem` under `MF_OWNERDRAW`, so no Fiji menu item's label is a *string* in the `HMENU` and `SC_KEYMENU` has no mnemonic to match — while `WM_NCLBUTTONDOWN`/`HTMENU` and `SC_MOUSEMENU` do nothing when sent and #23's `MN_*` family addresses a popup window that does not exist until a menu is already open. With Fiji parked low on the screen, one click reached both vertical branches and predicted both heights exactly from item counts alone (180 px and 1168 px), which re-confirmed `POPUP_ITEM_H`, `POPUP_SEPARATOR_H` and `POPUP_CLIENT_INSET` at a size nearly five times the popup they were pinned from. Qt agrees on the x, both clamps and the flip, and diverges twice: **one pixel low on every drop-down**, because a `QMenuBar` action rect is the 20 px `FOOTPRINT_H` where Windows uses the 19 px `BAND_HEIGHT`; and **by the bar item's width horizontally** when the drop-down fits neither below nor above, which is live for Fiji's 1168 px `Plugins` across most of a 1440-tall screen and all of a 1080-tall one. `Ij1Menu` now carries both rules, chosen by whether it was told its parent menu or its menu bar.

**And a popup too tall for the monitor is shortened rather than moved, settled by [#24](https://github.com/aseeber/PyFiji/issues/24).** The boundary the two placement rules stopped at turns out not to be a placement question. Windows keeps a 20 px arrow band at each end and fills what is left with **whole rows** — never a part row — and then places that height by the ordinary rule, so `submenu_origin` and `dropdown_origin` needed nothing new; `scrolled_popup_height` is the whole of it. Two of the five measured requests earn their place: 1440 px on a 1440-tall monitor was granted whole, which is the only case that settles `<=` against `<`, and a popup of mixed 26 px and 9 px rows was granted 1392 where sixteen whole groups end, which is the case that rules out any rule stated in pixels. The test is against the **monitor** and not the work area, so a scrolled menu covers the taskbar. The arrows are Windows' own, like the separator and the submenu arrow: a 9x5 solid triangle at a *fixed* left offset — measured at three popup widths, so it is not centred — and one with nothing to reach is drawn with exactly the `EMBOSS_*` rule `awt_MenuItem.cpp` uses for a disabled label, which is two surfaces pinned from different sources landing on the same three constants. Rung 1 again, by #23's route rather than #25's: nothing Fiji *ships* overflows a 1440-tall screen, but a `java.awt.Menu` given 70 items does, and `MN_OPENHIERARCHY` opens it with no synthetic input — so the real application's own clamped popup could be measured and photographed, and its bands are pixel-identical to the probe's.

**Qt's answer here is not a misplaced menu but a different widget**, which is why this is in scope at all despite only being reachable on a display 1080 tall or shorter. Left alone, Qt **wraps a too-tall menu into two columns** — 310 px wide against Windows' 157 on the measured case, pinned to the top of the screen rather than its bottom — and Fiji's `Plugins` is 1168 px, so every 1080-tall laptop reaches it. Unlike placement, most of this *is* reachable from a style: `SH_Menu_Scrollable` decides one column or two, `PM_MenuVMargin` opens the band the first row starts after, and `CE_MenuScroller` draws the arrow. The one part that is not is *when* — Qt's scroller overlays the items and clips them to it where Windows reserves a band outside them, and the two knobs that would fix each end contradict each other exactly. So `PM_MenuScrollerHeight` is 0 and `Ij1Menu` calls `CE_MenuScroller` itself once the items are down. Three Qt internals are leaned on and all three are pinned by tests: the statement order inside `QMenu::changeEvent`, which is why the relayout takes two passes; the hover hit test, which with a zero scroller height covers exactly the band, so nothing behavioural is lost; and `scrollMenu`'s guard, which otherwise grows a scrolling popup upward until it fills the monitor instead of scrolling it.

**The emboss is reproduced now although no PyFiji window can yet reach it.** ij1's main menu bar never disables an item, but ij1 does: `PlotWindow.enableDisableMenuItems` greys items in the plot's `Data>>` and `More>>` popups — `Add from Table...` whenever no Results table is open, which is an everyday state — and `Toolbar` adds a macro tool command prefixed `*` already disabled. Both are `java.awt.PopupMenu`, so both take this path. Pinning it while the measurement was in hand costs two constants; re-measuring later would cost another Fiji launch and another popup-driving session, which was the expensive part.

**What this does not do** is make PyFiji's menus native. [ADR 0002](0002-gui-toolkit.md) ruled a real Win32 menu bar out of scope and that stands: this reproduces what Windows draws, in Qt, from the same request AWT makes.
