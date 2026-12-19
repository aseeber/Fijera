"""TRANSCRIPTION — ij/gui/GenericDialog.java, the dialog a command asks its question with.

Every ij1 command that needs a parameter builds one of these, so this module is the
shape the next fifty dialogs inherit — the same reason `executer.py` is an ADR and not
a code review comment.

**A positional queue, not named fields.** `addNumericField` appends; `getNextNumber`
reads the next one and advances a counter (`nfIndex`, `:1189-1233`). There are five
such counters, one per kind, and each kind has its own queue, so *interleaving* kinds
does not interleave the reads: a dialog with number, choice, number is read
`getNextNumber, getNextChoice, getNextNumber`, and the two numbers come back in the
order they were added regardless of what sat between them. Reordering two `add*` calls
of the same kind silently swaps two values, which is the trap ADR 0001 records as #4
and the reason `Recorder`'s label keys exist at all.


WHAT IS HERE AND WHAT IS IN ui/
===============================

`ij1/` imports no toolkit, and this module computes **geometry**, so the split is the
one the appearance spec already uses: the rules live here, the widgets live in
`ui/generic_dialog.py`, and the two meet at a callable. `Painter` is the precedent —
`ij1/` draws through an interface with Java semantics and `ui/` supplies the adapter —
and here the interface is one function:

    measure(text) -> the advance of `text` in the dialog's font, in pixels

That is the whole seam. `ui/` passes `QFontMetrics.horizontalAdvance`; a test passes a
table of advances measured from GDI. Because the seam is that narrow, **every
coordinate in the measured dialog is assertable with no window on screen**, which is
what `RecordingPainter` buys for the chrome and what a live-Qt-only layout would have
cost.

`show_dialog` is the one thing this module cannot do, so it calls a listener `ui/`
installs — the same pattern as `IJ.status_listener` and `ImagePlus.repaint_listener`.


THE PEER MODEL, AND WHY IT IS MEASURED RATHER THAN READ
======================================================

These are AWT components with **native Win32 peers**, so their preferred sizes are
Windows' arithmetic and there is no ij1 source to cite for them. Nor can the dialog be
pixel-diffed: `zprojection-dialog-fiji-262x187.png` is a review asset for eyes.
**What transfers is the layout**, and the layout is measured twice over:

  * `docs/wayfinder/stackwin-widgets.tsv` — the real dialog as shown, every component
    with its bounds and its `GridBagConstraints` (#36).
  * `docs/wayfinder/awt-peer-metrics.tsv` — the peers swept on their own, under the
    bundled JRE with no Fiji running (`tools/awt_dialog_peers.js`, #37).

The second exists because the first gives exactly **one** `TextField` and **one**
`Choice`, and one specimen cannot separate `charWidth('0')*columns + 24` from anything
else passing through the same point — `CONTEXT.md`'s hundred-and-thirty-fourth caution, where a
value measured twice was still measured once. Sweeping columns 1..12 and font sizes
10..16 settled it: the rule really is `charWidth('0')`-based, because `charWidth('0')`
runs 6,6,7,7,8,8,9 over those sizes and the width tracks it at every one. A literal 7
would have been wrong at four of the seven.

**Two numbers the sweep changed, and both would have been written down wrong.**

  * `Label` and `Button` are `advance + 14` — but the advance is **GDI's**, not
    Java2D's. At 10 px they differ by one pixel on three of four sample strings, which
    made the pad look like 13; `docs/agents/measuring.md` already records that
    divergence at that size. Qt's advances *are* GDI's at 12 px, twelve strings of
    twelve exact, which is what makes `QFontMetrics` the right measurer here.
  * Every height below is **size-dependent** (`Label` runs 21,22,23,24,24,25,27 over
    10..16 px), so each is scoped to the one font size a dialog can have rather than
    stated as a rule. `GenericDialog` takes the ImageJ frame's font (`:107-108`) — not
    a font of its own choosing — and ADR 0001 pins `gui.scale` at 1.0, so `Dialog 12`
    is the only size reachable. `docs/wayfinder/font-faces.md:143` resolves
    `Dialog 12` to **Arial at 12 px** on this JDK.

`CONTEXT.md`'s twentieth caution is why both bullets are worded that narrowly: a rule
measured on one surface and written down about all of them is how the stroke width got
away, and a quantifier that outruns its citation is the tell.


THE NINE KINDS, AND THE TWO THINGS #40 CHANGED ABOUT THE LAYOUT
==============================================================

Six more `add*` arrived with `FolderOpener`'s dialog (#40): `addStringField`,
`addDirectoryField`, `addMessage`, `addCheckbox`, `addHelp` and `addNumericField`'s
units panel. Two of them moved the *layout* rather than just adding a widget, and both
are worth knowing before reading `arrange_grid`:

  * **`fill = HORIZONTAL`**, which `addMessage` alone sets (`:805`). It is the only
    thing anywhere in this layout that makes a component wider than its peer asked for,
    and it is why the Import dialog's two hint labels are 495 px where their text wants
    about 110.
  * **A component can have its own font.** `addMessage(text, IJ.font10, …)` gives a
    `Label` a 10 px font, and the peers are 21 px tall there against 23 at 12 — so
    `PEER_ROW_HEIGHTS` is a table and `measure` takes an optional second argument. See
    `advance` on why the seam widened by one *optional* parameter rather than being
    changed for every caller.

`setInsets` (`:1081-1086`) arrived with them, and it accounts for **three of the Import
dialog's twelve rows**: a one-shot flag, so a value set applies to the next `add*` and
no other, and there is no right inset at all.

**`addFileField` arrived with #103 and added no kind at all**, which is why nothing in
the peer table moved. It is an `addStringField` and a `Button` in a `Panel` — the three
kinds `addDirectoryField` already reaches, at the same widths — so the whole of its
geometry was already measured, and the reference it *did* need
(`docs/wayfinder/file-field-reference.tsv`) is about the two ways it differs from its
pair: no `IJ.addSeparator`, and `"file"` where the listener reads `"dir"`.


NOT TRANSCRIBED, each a named absence rather than a stub: the `Recorder` bracket and
`saveLabel`'s recording gate (`:219-220`, `:774-775`) — the label table is built
unconditionally here, because until #597 PyFiji had no `Recorder` to gate on and a table nobody
fills makes the macro branch dead; the preview **thread** — `addDialogListener`,
`notifyListeners`, `addPreviewCheckbox`, `previewRunning`, `dispose` and
`finalizeRecording` are all built as of #106, and what is not is the background thread
`PlugInFilterRunner` would start (named there); ~~*"`addToSameRow` (`:1095`) and therefore
every `c.insets.left` mutation that only it can observe"*~~ — built by
[#525](https://github.com/aseeber/PyFiji/issues/525), which is also what made `arrange_grid`
count its columns instead of assuming two; `MultiLineLabel`, for an
`addMessage` whose text has a newline (`:794-795`) — a `Canvas` whose height is its own
line count rather than a peer's, and **an absence of `layout`, not of `add_message`**: the
text is stored, and the refusal falls where the height is wanted, so a dialog that is built
and disposed without ever being measured is not refused for a geometry nobody asks for
(#167, which gave the case three call sites through `IJ.showMessageWithCancel`);
sliders, radio buttons, text areas,
`addButton` and `addImageChoice` (~~*"checkbox groups"*~~ and
~~*"`enableYesNoCancel`'s `No` button (`:1522-1525`)"*~~ were in this list until #378 built
both, and the strike is #525's: a list of absences nobody re-reads becomes a list of
lies); `setEchoChar`; `Prefs.getGuiScale()`'s font derivation
(`:1555-1559`), which ADR 0001 puts out of reach; and the `Interpreter` fallbacks in `getNextNumber`, `getNextString` and
`getNextChoiceIndex`, which read a macro *variable* where a literal was expected and
have nothing to read from.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import macro, recorder
from pyfiji.ij1.ij import IJ, add_separator, d2s

# The *same* class, not a parallel one. `Executer.run` re-raises `NotTranscribed` by
# identity so the UI reports PyFiji's own shortfall in words (`:168-171` of
# executer.py); a second class with the same name would be caught by the
# `except Exception` beside it and filed as an ij1 exception report instead — a
# fidelity lie that looks like faithfulness, which is ADR 0008's phrase for the
# mistake it already avoided once.
from pyfiji.ij1.shortfall import NotTranscribed

# -- java.awt.GridBagConstraints, the six values ij1 actually sets -------------
EAST = 13
WEST = 17
RELATIVE = -1
REMAINDER = 0
#: `fill`. `GenericDialog` sets it on exactly one kind — `addMessage` (`:805`), which
#: also restores `NONE` immediately afterwards (`:815`) — so a dialog with no message
#: never leaves `NONE` and #37 could reproduce a whole dialog without it.
NONE = 0
HORIZONTAL = 2

#: `private String previewLabel = " Preview"` (`:73`) — **with a leading space**, which is
#: the default only `addPreviewCheckbox(pfr)` uses. Every PyFiji caller so far passes its
#: own label, so the space is untested by any measured dialog and is transcribed as the
#: literal it is rather than tidied.
PREVIEW_LABEL = " Preview"

#: `private final static String previewRunning = "wait..."` (`:74`) — what
#: `previewRunning(true)` puts in the checkbox's place while the preview thread works.
PREVIEW_RUNNING = "wait..."

#: `java.awt.Color.darkGray` — (64,64,64), the one colour any built dialog names.
#: **Here rather than in a caller**, because the parameter it is passed to is
#: `add_message`'s third — the three-argument overload begins at `:791` — and two
#: callers now want it: `FolderOpener`'s two
#: hints (`FolderOpener.java:580,584`, both in `IJ.font10`) and `URLOpener`'s one
#: (`URLOpener.java:66`, with a **null** font, so the dialog's own). It lived in
#: `folder_opener` while there was one caller; a second would have copied it.
#:
#: `image_window.ICON_IDLE_COLOR` is the same triple and is deliberately **not** this
#: constant: it is a measured pixel colour off the play-pause icon
#: (`ScrollbarWithLabel.java:202`; `:173` is the `Color.white` fill), not a colour ij1
#: names in a dialog, and merging them
#: would make a change to one silently move the other.
DARK_GRAY = (64, 64, 64)

# -- java.awt.FlowLayout's two alignments, the only ones GenericDialog uses -----
#: `FlowLayout(LEFT, 0, 0)` — `addDirectoryField`'s panel (`:340`) and
#: `addNumericField`'s units panel (`:215`).
LEFT = 0
#: `FlowLayout(CENTER, 5, 0)` — the button row, and nothing else (`:1516`).
CENTER = 1

# -- the peer model -----------------------------------------------------------
# Measured, `docs/wayfinder/awt-peer-metrics.tsv`. Widths are rules across the swept
# font sizes; heights are read from the sweep **per size**, because a dialog turns out
# to reach two of them: `addMessage(text, IJ.font10, …)` gives a `Label` its own font,
# and the measured hint rows are 21 px tall where every other row is 23.

#: `Label` and `Button` alike: the advance plus this. 22 specimens at 12 px, and the
#: same 14 at every size from 11 to 16.
PEER_TEXT_PAD = 14
#: `TextField`: `measure("0") * columns` plus this. Independent of the field's *text* —
#: `TextField("888888888888", 4)` is the same 52 px as `TextField("1", 4)`.
PEER_TEXTFIELD_PAD = 24
#: `Choice`: the longest item's advance plus this. An empty `Choice` is 28.
PEER_CHOICE_PAD = 28
#: `Checkbox`: the advance plus this. Five more than a `Label` — that is the box.
PEER_CHECKBOX_PAD = 19

#: The one font size a `GenericDialog` itself can have: it takes the ImageJ frame's
#: font (`:107-108`) and ADR 0001 pins `gui.scale` at 1.0. A *component* inside it can
#: still have another, which is what `PEER_ROW_HEIGHTS` is for.
DIALOG_FONT_SIZE = 12

#: `Label`, `Button`, `TextField` and `Checkbox` — all four agree at every swept size,
#: which is worth more than one of them measured seven times. Not a formula: the
#: sequence 21,22,23,24,**24**,25,27 repeats 24 and then jumps two, so interpolating it
#: would be wrong at 14 and at 16.
PEER_ROW_HEIGHTS = {10: 21, 11: 22, 12: 23, 13: 24, 14: 24, 15: 25, 16: 27}
#: `FontMetrics.getHeight()` at each swept size, which is **not** the row height above and
#: is the one metric in this module that belongs to the *font* rather than to a peer.
#: `ij.gui.MultiLineLabel` is the only component `GenericDialog` lays out that computes its
#: own size, and `num_lines * fm.getHeight() + 12` is the whole of its height
#: ([#578](https://github.com/aseeber/PyFiji/issues/578)).
#:
#: Swept 10-16 by `tools/awt_dialog_peers.js` rather than taken at 12 alone, for
#: `PEER_ROW_HEIGHTS`' reason and with the same payoff: the sequence
#: 14,15,16,**18**,19,20,21 skips 17, so interpolating it would be wrong at 13.
FONT_METRICS_HEIGHTS = {10: 14, 11: 15, 12: 16, 13: 18, 14: 19, 15: 20, 16: 21}

#: `Choice`, which is `PEER_ROW_HEIGHTS` minus two at every size — stated as its own
#: table rather than as `row - 2`, because two tables agreeing is the measurement and
#: the subtraction would be a rule nothing here tests.
PEER_CHOICE_HEIGHTS = {10: 19, 11: 20, 12: 21, 13: 22, 14: 22, 15: 23, 16: 25}

#: `Label`, `Button`, `TextField`, `Checkbox` at `Dialog 12`.
PEER_ROW_HEIGHT = PEER_ROW_HEIGHTS[DIALOG_FONT_SIZE]
#: What `GridBagLayout` lays a `Choice` out as — `getPreferredSize().height`.
PEER_CHOICE_HEIGHT = PEER_CHOICE_HEIGHTS[DIALOG_FONT_SIZE]
#: What the realised `Choice` peer actually occupies. **Two pixels' worth of story:**
#: the peer reports 21 and takes 22, measured on the same component with
#: `setLayout(null)` and no layout manager in the picture at all, so the peer is what
#: adds the row rather than the layout. Both numbers are real and they have different
#: jobs — 21 positions it (the measured `y=104` in a 23 px row is `103 + (23-21)//2`,
#: which only works with 21) and 22 is what covers the screen. Using either for both
#: gets something wrong, which is `CONTEXT.md`'s nineteenth caution seen from the
#: other side: there a difference hid behind two coincident colours, here two numbers
#: differ and each has to be told from the other.
PEER_CHOICE_SCREEN_HEIGHT = 22

#: `FlowLayout`'s hgap in the button panel, `showDialog`'s `FlowLayout(CENTER, 5, 0)`
#: (`:1516`). The gap lands at **both ends** as well as between, which is why the
#: panel measures 111 and not 101 for a 43 px OK and a 53 px Cancel.
BUTTON_HGAP = 5

# -- the seventh and eighth peers, [#545](https://github.com/aseeber/PyFiji/issues/545)
# `SLIDER_ABSENT` used to say *"docs/wayfinder/awt-peer-metrics.tsv has rows for Button,
# Checkbox, Choice, Label, Panel and TextField and has never held a seventh"*. It does
# now: `tools/awt_dialog_peers.js` grew a `Scrollbar`, a `TextArea` and a `SliderPanel`
# section and the table went 190 rows -> 279. **The 190 reproduced byte for byte**, which
# is the only control available on whether this JVM, this font and this desktop are still
# the ones #37 measured 500 tickets ago, and `git diff --numstat` reading `89 0` is where
# that was read.

#: A **horizontal** `java.awt.Scrollbar`, which is the only orientation `addSlider` builds
#: (`GenericDialog.java:952`). Not a formula and not a font metric: the sweep moved the
#: value, the visible amount, both ends of the range and the font size from 10 px to 16,
#: and got `50 x 17` **nineteen times out of nineteen**. A vertical one is `17 x 50`, the
#: same two numbers transposed, so what is measured here is one Windows system metric
#: rather than anything AWT computes — which is why this is a pair of constants where
#: every other peer in this block is a rule with a pad in it.
#:
#: `GUI.fixScrollbar` (`GUI.java:264-267`) is the only other thing `addSlider` does to it
#: and it sets a background colour, so it cannot move a size.
PEER_SCROLLBAR_LONG = 50
PEER_SCROLLBAR_THICK = 17

#: `java.awt.TextArea`, which `addTextAreas` builds at `new Font("SansSerif", Font.PLAIN,
#: (int)(14*Prefs.getGuiScale()))` (`:840`) — 14 under ADR 0001's 1.0 scale, and the one
#: place in this class where a component picks its own face instead of the dialog's.
#:
#: Both axes are `n * per + 20`, and the pad is the same 20 in each. Measured per size
#: rather than interpolated, for `PEER_ROW_HEIGHTS`' reason — the width sequence repeats
#: 6 and 7 and 8 before it jumps, so a reader who divided 132 by 14 would get 9.43 and be
#: wrong at every size.
#:
#: **Two things the sweep settled that a reading of `:828-858` would have got wrong.**
#: The `scrollbars` argument moves the preferred size by **nothing** — `SCROLLBARS_NONE`,
#: `_BOTH`, `_VERTICAL_ONLY` and `_HORIZONTAL_ONLY` are all `132 x 340` at `(20, 14)` —
#: so `:832-839`'s suffix-on-the-content trick cannot change a dialog's width, only what
#: the user can drag. And the **content** moves it by nothing either, exactly as a
#: `TextField`'s does not: twenty `W`s and twenty lines both measure `132 x 340`.
PEER_TEXTAREA_PAD = 20
PEER_TEXTAREA_CHAR_WIDTHS = {10: 6, 11: 6, 12: 7, 13: 7, 14: 8, 15: 8, 16: 9}
PEER_TEXTAREA_ROW_HEIGHTS = {10: 13, 11: 14, 12: 15, 13: 16, 14: 16, 15: 17, 16: 19}
#: `(family, pixel_size)` — `addTextAreas`' own font, in `Cell.font`'s shape.
TEXT_AREA_FONT = ("SansSerif", 14)

#: `java.awt.FlowLayout`'s **own** default gap, which `addTextAreas`' bare `new Panel()`
#: (`:830`) inherits on both axes and which no other container this class builds has.
#: `BUTTON_HGAP` above is the same number arrived at the other way — ij1 writes `5`
#: explicitly in `FlowLayout(CENTER, 5, 0)` there — and the two are separate constants
#: because the second one's `vgap` is a literal zero and this one's is not.
#:
#: Measured rather than read out of the JDK: `awt-peer-metrics.tsv:274-276` is
#: `panel_size` at `hgap=vgap=5` over `text_area_size`, to the pixel, on all three shapes
#: ij1 builds ([#545](https://github.com/aseeber/PyFiji/issues/545)).
PLAIN_PANEL_GAP = 5

#: `GridBagConstraints.ipadx` at `addSlider`'s scrollbar cell (`:1006`). The one `ipad`
#: value ij1's `GenericDialog` ever sets, and `arrange_grid` had no term for it until
#: #545 — which is half of why that method's panel could not be laid out. It makes the
#: scrollbar **135** px wide, not 50, and the measured `SliderPanel` bounds say so.
SLIDER_IPADX = 85

#: A bare `java.awt.Dialog`'s decoration insets on this Windows, top/left/bottom/right.
#: Windows', not ij1's — a platform value in the sense `CONTEXT.md` warns about, so a
#: themed or differently-scaled desktop will legitimately contradict it.
DIALOG_INSETS = (31, 8, 8, 8)
#: `GenericDialog.getInsets` adds ten to every side (`:1820-1823`), giving the measured
#: `41,18,18,18`. This is the one piece of the frame ij1 does own.
INSET_GROWTH = 10

#: The button labels, verbatim. **`"  OK  "` keeps its four spaces** — that is what
#: makes it 43 px against `Cancel`'s 53, and stripping it would be a one-character
#: edit that moves the whole button row (`:109-110`).
OK_LABEL = "  OK  "
CANCEL_LABEL = "Cancel"
#: `helpLabel`, `GenericDialog.java:54`. A field rather than a constant in ij1 because
#: `setHelpLabel` can change it (`:1112`); no measured dialog does.
HELP_LABEL = "Help"
#: `new TrimmedButton("Browse", …)`, `GenericDialog.java:342`. Shared by
#: `addDirectoryField` and `addFileField`.
BROWSE_LABEL = "Browse"


def _trim_number(value):
    """trim, GenericDialog.java:1245-1251 — **the recorder's trim, not `str.strip`.**

    Two arms, and the second is unreachable after the first: `".00"` ends with `".0"`, so
    `1.00` has become `1.0` and then `1.` by the time `:1248` looks, and the `".00"` test
    cannot fire. Transcribed as ij1 wrote it, with the consequence named rather than the
    code repaired: `getNextNumber` on a field reading `1.00` records `1.` and not `1`, which
    `Macro.getValue` and `Tools.parseDouble` both read back as one.

    [#597](https://github.com/aseeber/PyFiji/issues/597); private in ij1 and module-level
    here because nothing on it is per-dialog.
    """
    if value.endswith(".0"):                                         # :1246-1247
        value = value[:-2]
    if value.endswith(".00"):                                        # :1248-1249
        value = value[:-3]
    return value


def is_match(s1, s2):
    """isMatch, GenericDialog.java:1355-1382 — `s2` present in `s1` and not quoted.

    The checkbox protocol's whole parser, and it is **not** `Macro.getValue`: a
    checkbox is ticked by its key being *present*, with no `=value` at all. Four
    things in twenty lines, and three of them are invisible on happy input.

      * A **prefix** matches outright (`:1356-1357`). Otherwise a space is prepended
        to `s2`, so `sort ` only matches at a word boundary and `resort ` does not
        answer a lookup of `sort `.
      * A `[bracketed literal]` is skipped, because a *value* may contain spaces and
        `title=[sort by name]` must not tick `sort`. The flag flips on the character
        being examined, so the `[` itself is already "in" the literal and the `]` is
        already out.
      * A candidate immediately after `=` is skipped (`:1370`) — so `mode=sort ` does
        not tick `sort` either. **Guarded by `i>1`, not `i>0`**: at `i == 1` the
        preceding character is not consulted, so a one-character option name followed
        by `=` would not be excluded. Faithfully reproduced; it is ij1's own
        off-by-one and nothing in a real options string reaches it.
      * The scan stops at `len(s1) - len(s2) + 1`, so a key at the very end still
        matches and one that would run past the end does not.
    """
    if s1.startswith(s2):                                            # :1356-1357
        return True
    s2 = " " + s2                                                    # :1358
    len1, len2 = len(s1), len(s2)
    in_literal = False
    for i in range(0, len1 - len2 + 1):                              # :1364
        c = s1[i]
        if in_literal and c == "]":                                  # :1366-1367
            in_literal = False
        elif c == "[":                                               # :1368-1369
            in_literal = True
        if c != s2[0] or in_literal or (i > 1 and s1[i - 1] == "="):  # :1370
            continue
        if s1[i:i + len2] == s2:                                     # :1372-1376
            return True
    return False


def browse_title(label, mode):
    """BrowseButtonListener.actionPerformed's first four lines, `:2032-2037`.

        String dialogTitle = label;
        if (dialogTitle == null || dialogTitle.length() == 0)
            dialogTitle = mode.equals("dir") ? "a Folder" : "a File";
        else if (dialogTitle.endsWith(":"))
            dialogTitle = dialogTitle.substring(0, dialogTitle.length() - 1);
        dialogTitle = "Select " + dialogTitle;

    **Here rather than in `ui/`, where it started.** The rule is ij1's and needs no
    toolkit, so `ui/` holding it was the one place this module's own split — the rules
    here, the widgets there — was not kept. Moving it costs nothing and buys a sweep
    with no window open, which is the point of the whole seam.

    The middle branch is an **else if**, and that turns out to be unobservable: the two
    fallbacks are `"a Folder"` and `"a File"`, neither ends in a colon, so a plain `if`
    would strip nothing from either and every input gives the same answer. A mutant
    collapsing it survives the suite and **cannot** be killed. Kept as ij1's shape rather
    than simplified — `CONTEXT.md`'s twelfth caution asks which of the two a line is, and
    this one pins the source; the coincidence is recorded here rather than left to look
    like coverage.

    What *is* observable is one character further on: `title[:-1]` removes exactly one
    colon where `rstrip(":")` would remove every trailing one, so a label of `"A::"`
    separates them and `"A:B:"` does not.
    """
    title = label
    if title is None or len(title) == 0:                             # :2033
        title = "a Folder" if mode == "dir" else "a File"            # :2034
    elif title.endswith(":"):                                        # :2035
        title = title[:-1]                                           # :2036
    return "Select " + title                                         # :2037


def insets(top, left, bottom, right, custom=None):
    """GenericDialog.getInsets(int,int,int,int), GenericDialog.java:1152-1158.

    The four-argument form, which is *not* the `Insets` override. When a caller has
    set custom insets it returns those with **right forced to 0** and clears the flag,
    so the custom insets apply to exactly one `add*`. PyFiji has no
    `setInsets` caller yet; the parameter exists so the shape is visible rather than
    silently absent.
    """
    if custom is not None:
        return (custom[0], custom[1], custom[2], 0)
    return (top, left, bottom, right)


# -- the peer preferred sizes -------------------------------------------------

def advance(text, measure, font=None):
    """The seam, and the one place a second argument is passed to it.

    #37 built the measurer as `measure(text) -> px` for the dialog's own font and
    said so, because nothing then reached a second font. `addMessage(text, IJ.font10)`
    does, so the seam widens by exactly one **optional** argument and only for the
    cells that carry a font: `measure(text)` is still what every other call makes, so
    a one-argument measurer — which is what most of the suite passes — keeps working
    unchanged. Widening it unconditionally would have been the tidier signature and
    would have made every existing caller lie about what it needs.
    """
    return measure(text, font) if font is not None else measure(text)


def peer_row_height(font=None):
    """`Label`/`Button`/`TextField`/`Checkbox`'s height at a component's own font.

    `font` is `(family, pixel_size)` — `ij1/ij.py`'s `FONT10` is the only one any
    built dialog passes. Raises rather than extrapolating outside the swept range,
    because the sequence is not linear (24 twice, then a jump of two) and a guessed
    value there would move a whole dialog's height for a reason no measurement backs.
    """
    size = DIALOG_FONT_SIZE if font is None else font[1]
    if size not in PEER_ROW_HEIGHTS:
        raise NotTranscribed(
            f"no measured peer height at {size} px; docs/wayfinder/awt-peer-metrics.tsv "
            f"sweeps {min(PEER_ROW_HEIGHTS)}-{max(PEER_ROW_HEIGHTS)} and the sequence "
            "is not linear, so this cannot be interpolated")
    return PEER_ROW_HEIGHTS[size]


def label_size(text, measure, font=None):
    """`java.awt.Label`'s preferred size. Measured; no ij1 source owns it."""
    return (advance(text, measure, font) + PEER_TEXT_PAD, peer_row_height(font))


def multi_line_label_size(text, measure, font=None):
    """`ij.gui.MultiLineLabel`'s preferred size — **ij1's own arithmetic, not a peer's.**

    Every other function here returns a measured Win32 peer size. This one returns what
    `MultiLineLabel.getPreferredSize` computes, because the component is a `Canvas` and
    the peer has no opinion: `max(min_width, max_width + 12)` by `num_lines * height + 12`.
    `multi_line_label.py` is the class; this is the seam that hands it the two numbers it
    reads off a `FontMetrics` there.

    Graded against the real class rather than derived: `docs/wayfinder/awt-peer-metrics.tsv`
    drives `new MultiLineLabel(s)` inside the same packed `Frame` the peer sweep uses, for
    seven texts including the one live caller's.
    """
    from pyfiji.ij1.multi_line_label import MultiLineLabel

    size = DIALOG_FONT_SIZE if font is None else font[1]
    if size not in FONT_METRICS_HEIGHTS:
        raise NotTranscribed(
            f"no measured FontMetrics height at {size} px; "
            f"docs/wayfinder/awt-peer-metrics.tsv sweeps "
            f"{min(FONT_METRICS_HEIGHTS)}-{max(FONT_METRICS_HEIGHTS)} and the sequence "
            "skips 17, so this cannot be interpolated")
    label = MultiLineLabel(text)
    label.measure(FONT_METRICS_HEIGHTS[size],
                  lambda line: advance(line, measure, font))
    return label.get_preferred_size()


def button_size(text, measure, font=None):
    """`java.awt.Button`'s. The same rule as a `Label`, measured separately — two
    peer classes agreeing is worth more than one measured twice.

    **`ij.gui.TrimmedButton` is this too, on this platform.** It overrides
    `getPreferredSize` to return `super.getMinimumSize()` minus a trim, and the trim
    is `IJ.isMacOSX()?10:0` at its one call site (`GenericDialog.java:342`) — so on
    the branch ADR 0001 pins the subtraction is zero and the `Browse` button is an
    ordinary `Button`. Named here rather than given a function of its own, because a
    second function computing the identical number is the kind of line
    `CONTEXT.md`'s twelfth caution is about.
    """
    return (advance(text, measure, font) + PEER_TEXT_PAD, peer_row_height(font))


def text_field_size(columns, measure, font=None):
    """`java.awt.TextField(text, columns)`'s. The **text does not enter it.**"""
    return (advance("0", measure, font) * columns + PEER_TEXTFIELD_PAD,
            peer_row_height(font))


def choice_size(items, measure, font=None):
    """`java.awt.Choice`'s, from the longest item. Height is the *layout* one."""
    widest = max((advance(i, measure, font) for i in items), default=0)
    size = DIALOG_FONT_SIZE if font is None else font[1]
    return (widest + PEER_CHOICE_PAD, PEER_CHOICE_HEIGHTS[size])


def checkbox_size(text, measure, font=None):
    """`java.awt.Checkbox`'s. Five more than a `Label` — that is the box."""
    return (advance(text, measure, font) + PEER_CHECKBOX_PAD, peer_row_height(font))


def radio_button_size(text, measure, font=None):
    """A `java.awt.Checkbox` **in a `CheckboxGroup`** — the same class, drawn round.

    **THIS NUMBER IS ASSUMED AND NOT MEASURED, and it is the one figure
    [#604](https://github.com/aseeber/PyFiji/issues/604) could not pay.**
    `docs/wayfinder/awt-peer-metrics.tsv` sweeps `sweep:Checkbox` and every one of its
    rows built the box with `new Checkbox(label)` — the *ungrouped* constructor
    (`tools/awt_dialog_peers.js:225`). `GenericDialog.addRadioButtonGroup:705` builds
    `new Checkbox(items[i], cg, …)` instead, and on Windows that peer draws a round
    radio button rather than a square box. Whether the two preferred sizes agree is a
    question about the native peer, and this function assumes they do.

    **What would overturn it**: one `sweep:CheckboxGrouped` row added to
    `tools/awt_dialog_peers.js` beside `:225` and re-run under `jjs`, which takes neither
    the `fiji-session` nor the `desktop` lock (`tools/fiji_locks.py --census`). If the
    grouped peer is wider, `PEER_CHECKBOX_PAD` grows a sibling and this function stops
    delegating.

    **What it is graded by today: nothing.** The one row that builds a radio group is
    `Plugins ▸ Utilities ▸ Search...`, whose committed cell
    (`docs/wayfinder/command-effects.tsv:392`) is `-` — the reference dismissed the dialog
    and recorded no geometry at all. So the assumption is ungraded rather than
    contradicted, which is why it is written down here rather than raised: a wrong width
    here moves no asserted figure in this tree, and a reader who later grades a radio
    dialog must read this first.

    It is a function of its own rather than a `checkbox_size` call at the use site so that
    the assumption has a name a sweep can find, and so that paying it is one edit.
    """
    return checkbox_size(text, measure, font)


def scrollbar_size(horizontal=True):
    """`java.awt.Scrollbar`'s, which depends on nothing — `#545`.

    Every other function in this block takes a `measure` because every other peer here
    is sized from text. This one takes an orientation and no font at all, because the
    sweep in `docs/wayfinder/awt-peer-metrics.tsv` moved the value, the visible amount,
    both ends of the range **and** the font size from 10 px to 16 and the answer was
    `50 x 17` every time. `addSlider` only ever builds the horizontal one (`:952`); the
    vertical arm is here because the two numbers transposing is what says this is a
    system metric rather than a coincidence at one orientation.
    """
    return ((PEER_SCROLLBAR_LONG, PEER_SCROLLBAR_THICK) if horizontal
            else (PEER_SCROLLBAR_THICK, PEER_SCROLLBAR_LONG))


def text_area_size(rows, columns, font=None):
    """`java.awt.TextArea`'s — `columns*w + 20` by `rows*h + 20`, both pads the same.

    **Not a `measure` consumer, and that is measured rather than assumed.** A `Label` is
    sized from the advance of its actual string; a `TextArea` is sized from its *column
    count* and ignores its content exactly as a `TextField` does — twenty `W`s and twenty
    newlines are both `132 x 340` at `(20, 14)`. So the per-character width is a property
    of the font alone and is tabulated here rather than asked of the measurer, which is
    also what keeps this function's answer the same under all three of
    `tests/`' measurers.

    `font` is `(family, pixel_size)` and defaults to `TEXT_AREA_FONT`, because
    `addTextAreas` is the only caller and it sets `SansSerif 14` itself (`:840`).
    """
    size = TEXT_AREA_FONT[1] if font is None else font[1]
    if size not in PEER_TEXTAREA_CHAR_WIDTHS:
        raise NotTranscribed(
            f"no measured TextArea peer at {size} px; docs/wayfinder/awt-peer-metrics.tsv "
            f"sweeps {min(PEER_TEXTAREA_CHAR_WIDTHS)}-{max(PEER_TEXTAREA_CHAR_WIDTHS)} and "
            "neither sequence is linear, so this cannot be interpolated")
    return (columns * PEER_TEXTAREA_CHAR_WIDTHS[size] + PEER_TEXTAREA_PAD,
            rows * PEER_TEXTAREA_ROW_HEIGHTS[size] + PEER_TEXTAREA_PAD)


def panel_size(sizes, hgap, vgap=0):
    """A `Panel` under `FlowLayout(align, hgap, vgap)`, from its children's own sizes.

    `sum(widths) + hgap * (n + 1)` — the gap at both ends as well as between, which
    `FlowLayout.preferredLayoutSize` does and which a reading of "gap between items"
    gets wrong by two gaps. Height is the tallest child plus `vgap * 2`, by the same
    rule on the other axis.

    ~~*"`vgap` is 0 at all three call sites, so it never adds a row."*~~ — true of the
    three panels this module builds and **not** of the one it does not:
    [#545](https://github.com/aseeber/PyFiji/issues/545) measured a bare `new Panel()`,
    which is `addTextAreas`' (`:830`) and whose default layout is `FlowLayout(CENTER, 5,
    5)`, and the same OK+Cancel pair that is `111 x 23` under `FlowLayout(CENTER, 5, 0)`
    is `111 x 33` under it. Ten pixels, both ends, exactly as the hgap behaves. The
    parameter defaults to 0 so the three built callers are untouched; it is spelled out
    rather than left for the next ticket because the sentence above was an assumption
    that happened to be true and now has a counter-example in the table beside it.

    Takes sizes rather than cells so the caller decides how each child is measured —
    the three panels ij1 builds here hold, between them, a `Button`, a `TrimmedButton`,
    two `TextField`s and a `Label`, and only the button row is homogeneous.
    """
    if not sizes:
        return (hgap * 2, vgap * 2)
    return (sum(w for w, _ in sizes) + hgap * (len(sizes) + 1),
            max(h for _, h in sizes) + vgap * 2)


def grid_panel_size(sizes, rows, columns, hgap, vgap):
    """A `Panel` under `GridLayout(rows, columns, hgap, vgap)` — `preferredLayoutSize`.

        w = max over components of preferred width      java.awt.GridLayout:341-361
        h = max over components of preferred height
        return (ncols*w + (ncols-1)*hgap, nrows*h + (nrows-1)*vgap)

    **Every cell is the widest cell**, which is the whole difference from `panel_size`
    above: a `FlowLayout` row is as wide as its children add up to, a `GridLayout` one is
    as wide as its widest child times the column count. `addCheckboxGroup` is the only
    `add*` in this class that builds one (`GenericDialog.java:633-635`), and
    `ij.plugin.ScaleBar` is the row that made it worth building
    ([#378](https://github.com/aseeber/PyFiji/issues/378)).

    The gap is between only, not at the ends — the opposite of `FlowLayout`'s, and the
    reason the two cannot share a formula. A panel with no children is 0x0 here where a
    `FlowLayout` one is `2*hgap` wide.

    The insets term of AWT's own method is dropped rather than transcribed: a `java.awt.Panel`
    has zero insets and `addCheckboxGroup` sets no border, so `getInsets()` is `(0,0,0,0)` at
    the one call site. Named because a `Panel` subclass with a border would need it back.
    """
    if not sizes:
        return (0, 0)
    w = max(cw for cw, _ in sizes)
    h = max(ch for _, ch in sizes)
    return (columns * w + (columns - 1) * hgap, rows * h + (rows - 1) * vgap)


def grid_layout_positions(panel_w, panel_h, n, rows, columns, hgap, vgap):
    """Where `GridLayout` puts each child — `layoutContainer`, row-major.

        w = (width - (ncols-1)*hgap) / ncols            java.awt.GridLayout:396-420
        h = (height - (nrows-1)*vgap) / nrows
        x = c*(w+hgap), y = r*(h+vgap)

    Integer division, which is AWT's: `GridLayout` gives the remainder to nobody, so a
    panel one pixel wider than its columns need leaves that pixel unused on the right.
    Every child gets the **same** size, which is the other half of `grid_panel_size`'s
    finding and is what makes a short checkbox as wide as the longest one beside it.

    Row-major, and that is measured against ij1 rather than assumed from the layout:
    `addCheckboxGroup` computes a *column-major* index `i2 = col*rows+row` at
    `GenericDialog.java:655` and stores it in an `index` array **that nothing ever
    reads**. The components go into the panel in `i1` order (`:678`, `:680`), which is
    the order the labels are given in, so the grid fills across. The dead array is
    transcribed as a comment there rather than as code.
    """
    w = (panel_w - (columns - 1) * hgap) // columns
    h = (panel_h - (rows - 1) * vgap) // rows
    out = []
    for i in range(n):
        r, c = divmod(i, columns)
        out.append((c * (w + hgap), r * (h + vgap), w, h))
    return out


def flow_layout_positions(panel_width, widths, hgap, align):
    """Where `FlowLayout` puts each child, left to right — `layoutContainer`.

    Two terms, and the measured dialogs cannot tell them apart. AWT lays the run out
    inside `maxwidth = width - hgap*2` starting at `insets.left + hgap`, and `CENTER`
    then adds **half the leftover** (`FlowLayout.moveComponents`). At a panel's own
    *preferred* width the leftover is zero, so `LEFT` and `CENTER` coincide — which is
    why the naive `(panel - used)//2` #37 wrote reproduces the measured OK at 5 and
    Cancel at 53, and would also have reproduced this ticket's two `LEFT` panels by
    accident. Written as AWT's two terms because that is the rule; the coincidence is
    recorded here rather than left looking like coverage.
    """
    if not widths:
        return []
    used = sum(widths) + hgap * (len(widths) - 1)
    x = hgap
    if align == CENTER:
        x += (panel_width - hgap * 2 - used) // 2
    out = []
    for w in widths:
        out.append(x)
        x += w + hgap
    return out


def button_panel_size(labels, measure):
    """`showDialog`'s button row (`:1515-1516`) — `panel_size` for the one homogeneous
    case, kept as a name because the button row is where the rule was measured."""
    return panel_size([button_size(s, measure) for s in labels], BUTTON_HGAP)


def flow_layout_x(panel_width, labels, measure):
    """The button row's positions — `flow_layout_positions` at `CENTER`."""
    return flow_layout_positions(
        panel_width, [button_size(s, measure)[0] for s in labels],
        BUTTON_HGAP, CENTER)


# -- addSlider's arithmetic, which is everything about it but the peer ---------

def slider_digits(step_size: float) -> int:
    """`digits(double)`, GenericDialog.java:901-920 — *Author: Michael Kaul*.

        if (d == (int)d) return 0;
        String s = Double.toString(d);
        int ePos = s.indexOf("E"); if (ePos==-1) ePos = s.indexOf("e");
        int dotPos = s.indexOf(".");
        int digits = 0;
        if (ePos==-1) digits = s.substring(dotPos+1).length();
        else {
            String number = s.substring(dotPos+1, ePos);
            if (!number.equals("0")) digits += number.length();
            digits = digits - Integer.valueOf(s.substring(ePos+1));
        }
        return digits;

    **It counts the characters `Double.toString` prints, not the precision of the number**,
    and that is the whole method: a step of `0.1` is the string `"0.1"` and therefore one
    digit, and a step of `0.30000000000000004` — what `0.1+0.2` is — would be seventeen. So
    the field's width and its rounding are decided by Java's shortest-round-trip printer,
    which is `float_processor.double_to_string` here and not `repr`.

    The `E` arm subtracts the exponent, so `1.0E-5` is `0` digits from the mantissa (`"0"`
    is the one string that contributes nothing) minus `-5`, giving five. Transcribed whole
    although no caller in this tree passes a step in exponent form, because the two callers
    that exist pass `0.1` and `0.02` and the next one will not ask first.
    """
    from pyfiji.ij1 import float_processor, image_plus

    if step_size == float_processor.java_int(step_size):        # :902-903
        return 0
    s = image_plus.java_double_string(step_size)                # :904
    e_pos = s.find("E")                                         # :905-906
    if e_pos == -1:
        e_pos = s.find("e")                                     # :907-908
    dot_pos = s.find(".")                                       # :909
    digits = 0                                                  # :910
    if e_pos == -1:                                             # :911-912
        return len(s[dot_pos + 1:])
    number = s[dot_pos + 1:e_pos]                               # :914
    if number != "0":                                           # :915-916
        digits += len(number)
    return digits - int(s[e_pos + 1:])                          # :917


def slider_parameters(label, min_value, max_value, default_value, step_size=None):
    """`addSlider`'s two public overloads, **minus the widgets** — `:869-899`.

    Returns `(min, max, default, scale, digits, default_text)` in the six-argument private
    form's own units: the first three already multiplied by `scale`, and `default_text` the
    `IJ.d2s(defaultValue/scale, digits)` the text field is constructed with at `:987` and
    stored as the macro default at `:995`.

    That last string is the reason this function exists at all. `getNextNumber` under macro
    options is `Macro.getValue(macroOptions, label, defaultText)` (`:1329-1334`), so it is
    the **field's printed text** and not the caller's double that a macro naming no key gets
    back — and for `Rotate...` those two differ in nothing today and would differ the moment
    a static held a value the field could not print.

    THE ONE LINE IN THIS METHOD THAT IS A STRING COMPARISON
    =======================================================
        int digits = digits(stepSize);
        if (digits==1 && "Angle:".equals(label))
            digits = 2;

    `:890-891`. **The dialog asks what the row called its field, and gives that one label an
    extra decimal place.** `Rotator.showDialog:149` passes exactly `"Angle:"` with a step of
    `0.1`, so `digits` is 1 and becomes 2, and the angle field reads `15.00` where every
    other slider with a tenth-sized step reads one decimal. Nothing else in ij1's tree
    passes `"Angle:"` to `addSlider`; the special case has one customer and it is this row.

    It is also load-bearing beyond the picture: `default_text` is what a macro inherits, so
    the same conditional decides whether an options string naming no `angle` key replays
    `15.0` or `15.00`. They parse alike. The next value that does not is a bug the condition
    is standing in front of.

    THE CLAMP HAPPENS IN A DIFFERENT PLACE IN EACH OVERLOAD
    =======================================================
    `:870-871` clamps **before** computing `scale`, `:893-894` clamps **after** — which
    changes nothing, because `:869`'s scale depends on the three values and `:887`'s depends
    only on the step. Written in each overload's own order, because the reason they agree is
    a fact about the two scales rather than about the clamp.

    `step_size=None` is the four-argument overload (`:869-882`), whose rule is *floating
    point if `(max-min)<=5.0` and any of the three is not a whole number*, with a hard-coded
    `scale = 50.0` and `digits = 2`.

    **It has a caller since [#355](https://github.com/aseeber/PyFiji/issues/355)** —
    `CircularRoiMaker.showDialog:38`, `gd.addSlider("Radius:", 0, imp.getWidth()/2, radius)`
    — and `docs/wayfinder/circular-roi-maker-reference.tsv`'s `slider` group is the first
    measurement of this arm anywhere in this tree. What it settles is which of the three
    disjuncts at `:874` that caller can reach: `minValue` is the literal `0` and `maxValue`
    is an *integer division*, so both are whole on every image, and the floating-point arm
    is `defaultValue` alone. That needs an image **eleven pixels wide or narrower** for the
    `<=5.0` span and a fractional radius, which only `CircularRoiMaker.saveRadius` supplies.
    Measured both ways: `max=5, default=2.5` is `scale 50.0, digits 2, "2.50"` and
    `max=5, default=2` is `scale 1.0, digits 0, "2"`.
    """
    from pyfiji.ij1 import float_processor

    if step_size is None:                                       # :869-882
        if default_value < min_value:                           # :870
            default_value = min_value
        if default_value > max_value:                           # :871
            default_value = max_value
        digits, scale = 0, 1.0                                  # :872-873
        not_whole = (min_value != float_processor.java_int(min_value)     # :874
                     or max_value != float_processor.java_int(max_value)
                     or default_value != float_processor.java_int(default_value))
        if (max_value - min_value) <= 5.0 and not_whole:
            scale = 50.0                                        # :875
            min_value *= scale                                  # :876
            max_value *= scale                                  # :877
            default_value *= scale                              # :878
            digits = 2                                          # :879
    else:                                                       # :887-899
        if step_size <= 0:                                      # :888
            step_size = 1
        digits = slider_digits(step_size)                       # :889
        if digits == 1 and label == "Angle:":                   # :890-891
            digits = 2
        scale = 1.0 / abs(step_size)                            # :892
        # `if (scale<=0) scale = 1;` — **dead, and one statement is why**: `:888` has
        # already replaced a step of zero or less with `1`, and `1.0/Math.abs(step)` of a
        # positive step is positive. Transcribed rather than dropped, because a reader who
        # deleted it would then have to re-derive that the guard above subsumes it.
        if scale <= 0:                                          # :893
            scale = 1
        if default_value < min_value:                           # :894
            default_value = min_value
        if default_value > max_value:                           # :895
            default_value = max_value
        min_value *= scale                                      # :896
        max_value *= scale                                      # :897
        default_value *= scale                                  # :898
    return (min_value, max_value, default_value, scale, digits,
            d2s(default_value / scale, digits))                 # :987


def slider_columns(min_value, max_value, digits):
    """How wide `addSlider` makes its text field — `:924-932` and `:983-985`.

    The **one** thing `slider_parameters` left out, and it was left out because it sizes
    a widget rather than computing a value: while `add_slider` refused there was nothing
    for it to size. It takes the three numbers in the **private** overload's units, so
    `min_value` and `max_value` are already multiplied by `scale` — which is what makes
    the `minValue<0.0` test fire for `Rotate...`'s -900 and not for a caller who passed
    -90 and a scale of 10 to the public one.

        int columns = 4 + digits - 2;        :924
        if (columns < 4) columns = 4;        :925
        if (minValue<0.0) columns++;         :926
        String mv = IJ.d2s(maxValue,0);      :927
        if (mv.length()>4 && digits==0)      :928-929
            columns += mv.length()-4;
        ...
        if (IJ.isWindows()) columns -= 2;    :983
        if (columns<1) columns = 1;          :984-985

    **`4 + digits - 2` is written as ij1 writes it** and not as `digits + 2`, because the
    two agree only until somebody changes one of the literals and the `< 4` floor two
    lines down is what the `4` is paired with.

    **The `mv.length()>4 && digits==0` arm has no caller in ij1's tree and is transcribed
    anyway.** It wants a whole-stepped slider whose scaled maximum prints wider than four
    characters; the widest any of the eleven rows reaches is
    `CircularRoiMaker`'s `imp.getWidth()/2`, which would need an image **20,000 px wide**.
    It is the arm a twelfth caller takes and reading it later off a refusal is how it gets
    guessed — `slider_parameters`' note on `:869` is the same argument.

    **`columns -= 2` on Windows**, which ADR 0001 pins, and it is the same two pixels'
    worth of trap as `add_numeric_field`'s: five of the five live callers come out one or
    two columns narrower than the arithmetic above alone would say, and
    `docs/wayfinder/awt-peer-metrics.tsv`'s `SliderPanel` rows are measured at the
    narrowed counts — `Rotate...` and `Translate...` at 3, the other three at 2.
    """
    columns = 4 + digits - 2                                    # :924
    if columns < 4:                                             # :925
        columns = 4
    if min_value < 0.0:                                         # :926
        columns += 1
    mv = d2s(max_value, 0)                                      # :927
    if len(mv) > 4 and digits == 0:                             # :928-929
        columns += len(mv) - 4
    columns -= 2                                                # :983
    if columns < 1:                                             # :984-985
        columns = 1
    return columns


# -- the cells, and GridBagLayout's two-column anchored case -------------------

class DialogEvent:
    """`java.awt.AWTEvent` carrier for `DialogListener` / `TextListener` / `ItemListener`."""

    def __init__(self, source=None):
        self.source = source

    def get_source(self):
        return self.source


class TextEvent(DialogEvent):
    """`java.awt.event.TextEvent`."""


class ItemEvent(DialogEvent):
    """`java.awt.event.ItemEvent`."""

    def __init__(self, source=None, state_change=None):
        super().__init__(source)
        self.state_change = state_change


def event_source(event):
    """Resolve `event.source` (or `event.get_source()`), returning `None` for `None`."""
    if event is None:
        return None
    if hasattr(event, "source"):
        return event.source
    if hasattr(event, "get_source"):
        return event.get_source()
    return event


class Cell:
    """One `add(component, constraints)` call, with the constraints ij1 set.

    Not an ij1 class. `GenericDialog` holds its components in five `Vector`s and its
    constraints in one mutable `GridBagConstraints` it rewrites before every `add`;
    a snapshot per component is the same information in the shape a layout can read.
    """

    __slots__ = (
        "action",
        "align",
        "anchor",
        "bag",
        "browse",
        "caret_position",
        "children",
        "color",
        "columns",
        "drop_target",
        "enabled",
        "fill",
        "font",
        "grid",
        "gridwidth",
        "gridx",
        "gridy",
        "h",
        "hgap",
        "insets",
        "ipadx",
        "item_listener",
        "item_listeners",
        "items",
        "kind",
        "rows",
        "screen_h",
        "scrollbars",
        "selected",
        "state",
        "text",
        "text_listener",
        "text_listeners",
        "vgap",
        "w",
        "x",
        "y",
    )

    def __init__(self, kind, gridx, gridy, gridwidth, anchor, insets,
                 text=None, items=None, columns=None, selected=0, children=(),
                 fill=NONE, font=None, color=None, state=False,
                 hgap=0, vgap=0, align=LEFT, browse=None, drop_target=False, grid=None,
                 bag=False, ipadx=0, rows=None, action=None, item_listener=None,
                 scrollbars=None, caret_position=0, text_listener=None):
        self.kind = kind
        self.text = text
        self.items = list(items) if items is not None else None
        self.columns = columns
        self.selected = selected
        self.children = list(children)
        self.gridx = gridx
        self.gridy = gridy
        self.gridwidth = gridwidth
        self.anchor = anchor
        self.insets = insets
        self.fill = fill
        #: `(family, pixel_size)`, or None for the dialog's own font. Only
        #: `addMessage(text, font, color)` sets it.
        self.font = font
        #: `(r, g, b)`, or None for the inherited foreground. Same one caller.
        self.color = color
        #: A `Checkbox`'s. `selected` is the `Choice`'s index and they are separate
        #: fields because a cell is one kind and reusing the slot would make
        #: `getNextBoolean` and `getNextChoiceIndex` read the same attribute.
        self.state = state
        #: The `FlowLayout` a `Panel` cell holds. Not a `GridBagConstraint` — it is
        #: the panel's *own* layout, and the three ij1 builds differ in both terms.
        #:
        #: `vgap` arrived with [#553](https://github.com/aseeber/PyFiji/issues/553),
        #: which is the ticket that let a **caller** hand this class a panel: the three
        #: panels the `add*` methods build are all `FlowLayout(…, hgap, 0)`, and of the
        #: nine `Button` panels ij1 hands `addPanel`, seven are `FlowLayout(CENTER, 5, 0)`
        #: and `ScaleDialog`'s is `FlowLayout(CENTER, 0, 0)` — so no *built* caller moves
        #: this off zero. The ninth does: `ResultsTableMacros:57-58` sets a layout only on
        #: macOS, so on ADR 0001's platform it is a bare `new Panel()` and therefore
        #: `FlowLayout(CENTER, 5, 5)`, which is what #545 measured at ten pixels taller.
        #: `panel_size` has had the term since then and a `Cell` that could not carry it
        #: would have made that function's second argument unreachable from a dialog.
        self.hgap = hgap
        self.vgap = vgap
        self.align = align
        #: `BrowseButtonListener`'s two fields (`:2019-2028`), as `(label, mode)` — the
        #: raw label, not the dialog title, because the title is derived in
        #: `actionPerformed` at click time (`:2032-2037`) and `ui/` is where the click
        #: lands. `None` on every button that is not a Browse.
        #: `(rows, columns, hgap, vgap)` when this `Panel` is under a `GridLayout` rather
        #: than a `FlowLayout`, and `None` otherwise. `addCheckboxGroup` is the one `add*`
        #: that builds one (`GenericDialog.java:635`); the two layouts size and position
        #: their children by different rules, so the shape has to be recorded rather than
        #: inferred from `children`.
        self.grid = grid
        #: **The third layout a `Panel` cell can have**, and the one
        #: [#545](https://github.com/aseeber/PyFiji/issues/545) added: `True` when this
        #: `Panel`'s own layout is a `GridBagLayout` rather than a `FlowLayout` or a
        #: `GridLayout`. `addSlider` (`:1003-1016`) is ij1's one builder of one here.
        #:
        #: It is a flag rather than a shape — where `grid` has to carry
        #: `(rows, columns, hgap, vgap)` because `GridLayout` is parameterised,
        #: a `GridBagLayout` is parameterised **entirely by its children's own
        #: constraints**, which a `Cell` already carries. So the children are the
        #: description, and `arrange_grid` recurses into them rather than being told
        #: anything extra. That is also why this is the only one of the three that can
        #: nest to any depth.
        self.bag = bag
        #: `GridBagConstraints.ipadx` — added to this component's **own** preferred
        #: width before its column is sized, which is why `addSlider`'s scrollbar lays
        #: out 135 px wide against a 50 px peer. `ipady` has no setter in ij1's
        #: `GenericDialog` and so has no field here; `SLIDER_IPADX` is the one value.
        self.ipadx = ipadx
        #: A `TextArea`'s row count, beside `columns`. Its own slot rather than a reuse
        #: of `grid`, because `text_area_size` takes the pair and a `Cell` is one kind.
        self.rows = rows
        #: `Button.addActionListener(…)` — the callable `ui/generic_dialog._button_for`
        #: connects a click to, or `None`. **The seam
        #: [#553](https://github.com/aseeber/PyFiji/issues/553) exists for**, and the
        #: reason `addPanel` turned out not to be the mechanism four labels were waiting
        #: on: ij1's `addPanel` callers each build a `java.awt.Panel` of `Button`s and
        #: hand it over with `b.addActionListener(this)` already attached, so what the
        #: dialog is handed is never a picture — it is a picture *plus* a method of the
        #: caller. `ij1/scale_dialog.SetScaleDialog.action_performed` is the first one
        #: built.
        #:
        #: It is also the rule that keeps a `None` out. A `Button` cell whose `action`
        #: is `None` draws and does nothing when clicked, which is a worse answer than a
        #: refusal under ADR 0018 §2.
        #:
        #: ~~*"so a caller whose listener has no door here may not build the button, and
        #: `ij1/batch_converter.py` and `ij1/batch_processor.py` say so where their
        #: `addPanels` would build theirs"*~~ — **the rule forbids `None` and it never
        #: forbade a refusal**, and [#605](https://github.com/aseeber/PyFiji/issues/605)
        #: is where the difference mattered. A callable that raises `NotTranscribed` by
        #: name is not a widget that does nothing: it is the same answer ADR 0018 §2 asks
        #: for, one click later. What made the stronger reading look safe was
        #: `ui/generic_dialog._caller_action`, which had no handler, so a refusing
        #: listener would have unwound into Qt's event loop — and AWT does not do that
        #: either (`EventDispatchThread.processException`). That handler now exists, so
        #: the reason clause is gone and the rule is the one sentence above it.
        #:
        #: The four buttons `_add_buttons` makes carry `None` and are dispatched by
        #: their **label** in `ui/` instead (`_button_for`'s own docstring on why ij1
        #: compares by identity and this compares by text); the Browse button carries
        #: `browse` for the same historical reason. Neither is re-plumbed through this
        #: field, because a listener this module can name is not the same thing as one a
        #: caller supplies and collapsing them would lose which is which.
        self.action = action
        #: `Choice.addItemListener(…)` — the callable `ui/generic_dialog._choice_for`
        #: connects a selection change to, or `None`. The `Choice` counterpart of
        #: `action` above, and it arrives for one caller:
        #: `BatchProcessor.java:137-141` fishes the **second** `Choice` out of
        #: `getChoices()` and attaches `this` to it, which is the one place in ij1 where
        #: a command listens to a widget `addChoice` built rather than to one it built
        #: itself. So unlike `action`, which travels *into* the dialog on a cell the
        #: caller made, this travels *out* — which is why it needs `get_choices` beside
        #: it and why the two are one ticket.
        #:
        #: It takes no argument where ij1's `itemStateChanged` takes an `ItemEvent` and
        #: reads `getSource()` and `getSelectedItem()` off it. The source is answered by
        #: the binding, as `action`'s is; the *selected item* is not, so the one caller
        #: reads it back off the cell it bound. That is the one place the two seams
        #: differ, and it is ij1's own difference: an `ActionEvent` from a `Button`
        #: carries nothing the binding does not, and an `ItemEvent` carries the choice.
        self.item_listener = item_listener
        self.item_listeners = []
        self.text_listener = text_listener
        self.text_listeners = []
        self.scrollbars = scrollbars
        self.caret_position = caret_position
        self.browse = browse
        #: `tf.setDropTarget(null); new DropTarget(tf, new TextDropTarget(tf))`
        #: (`:308-309`). True on every `addStringField` field and no other, which is
        #: where ij1 puts it — *not* only on the one the Import dialog's hint labels.
        self.drop_target = drop_target
        #: `Component.setEnabled`, which `notifyListeners` writes on **two** components
        #: (`:1870-1872`) — the preview checkbox and the OK button — when a listener has
        #: vetoed the input. `True` for everything else, and the widget is what applies it.
        #:
        #: **`__slots__` is why this is here rather than assigned where it is needed.**
        #: `notify_listeners` wrote `self.preview_checkbox.enabled = …` and a slotted `Cell`
        #: raised `AttributeError` on it — found by the mutation pass, whose mutant of that
        #: very line survived because nothing had ever executed it.
        self.enabled = True
        self.x = self.y = self.w = self.h = None
        self.screen_h = None

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = "" if text is None else str(text)

    def get_caret_position(self):
        return self.caret_position

    def set_caret_position(self, pos):
        if pos < 0:
            raise ValueError("position less than zero.")
        cur = self.text or ""
        self.caret_position = min(int(pos), len(cur))

    def insert(self, text, pos):
        if text is None:
            return
        cur = self.text or ""
        pos = max(0, min(int(pos), len(cur)))
        self.text = cur[:pos] + text + cur[pos:]
        self.caret_position = pos + len(text)

    def add_text_listener(self, listener):
        if listener is not None:
            self.text_listeners.append(listener)

    def add_item_listener(self, listener):
        if listener is not None:
            self.item_listeners.append(listener)

    def get_selected_item(self):
        if not self.items or not (0 <= self.selected < len(self.items)):
            return None
        return self.items[self.selected]

    def select(self, item_or_index):
        if not self.items:
            return
        if isinstance(item_or_index, int):
            if 0 <= item_or_index < len(self.items):
                self.selected = item_or_index
        elif item_or_index in self.items:
            self.selected = self.items.index(item_or_index)

    def get_state(self):
        return self.state

    def set_state(self, state):
        self.state = bool(state)

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)

    def preferred_size(self, measure):
        if self.kind == "Label":
            # **`addMessage` picks a different class for a newline** (`:793-795`), and the
            # cell keeps the kind `Label` anyway: `ui/generic_dialog.py` renders both with
            # one `QLabel`, which wraps on a newline of its own accord, so splitting the
            # kind would have bought a second renderer arm and nothing else. What differs
            # is the *size*, and that is here.
            if self.text and "\n" in self.text:
                return multi_line_label_size(self.text, measure, self.font)
            return label_size(self.text, measure, self.font)
        # `Button` covers `ij.gui.TrimmedButton` as well — see `button_size`.
        if self.kind == "Button":
            return button_size(self.text, measure, self.font)
        if self.kind == "TextField":
            return text_field_size(self.columns, measure, self.font)
        if self.kind == "Choice":
            return choice_size(self.items, measure, self.font)
        if self.kind == "Checkbox":
            return checkbox_size(self.text, measure, self.font)
        # One AWT class and two kinds here — see `radio_button_size`. The split is `ui/`'s
        # as much as the metric's: ADR 0002 maps the grouped `Checkbox` onto `QRadioButton`
        # and the ungrouped one onto `QCheckBox`, and a renderer cannot tell them apart
        # from a `CheckboxGroup` field this class does not keep.
        if self.kind == "RadioButton":
            return radio_button_size(self.text, measure, self.font)
        if self.kind == "Scrollbar":
            return scrollbar_size()
        if self.kind == "TextArea":
            return text_area_size(self.rows, self.columns, self.font)
        if self.kind == "Panel":
            if self.bag:
                # A `GridBagLayout`'s preferred size **is** what laying it out
                # produces, so this is `arrange_grid` on the children and not a
                # separate rule. The recursion terminates because ij1 nests exactly
                # one level (`addSlider`'s panel holds a `Scrollbar` and a
                # `TextField`, neither of which is a container).
                return arrange_grid(self.children, measure)
            sizes = [c.preferred_size(measure) for c in self.children]
            if self.grid is not None:
                return grid_panel_size(sizes, *self.grid)
            return panel_size(sizes, self.hgap, self.vgap)
        if self.kind == "ImagePanel":                            # ImagePanel.java:13-15
            return (self.columns or 0, self.rows or 0)
        raise NotTranscribed(f"no peer metric for a {self.kind}")

    def __repr__(self):
        return (f"<{self.kind} {self.text or self.items!r} "
                f"at {self.x},{self.y} {self.w}x{self.h}>")


# -- what a caller hands `addPanel`, which until #553 nothing could make ------

def new_button(label, action):
    """`new Button(label); b.addActionListener(listener)` — one component, for a caller.

    The two statements ij1's six `Button`-panel builders write once per button, as one
    call. `action` is **required and may not be `None`**: every `Button`
    in ij1 that reaches `addPanel` has a listener attached in the statement after its
    constructor, and a button with no listener is a widget that draws and does nothing.

    ~~*"which `Cell.action` records as the reason three of this mechanism's four labels
    keep refusing"*~~ — **the rule is `None`, and a refusal is not `None`**
    ([#605](https://github.com/aseeber/PyFiji/issues/605)). `BatchProcessor.addButtons`
    read this paragraph as *a caller whose listener has no door may not build the
    button* and refused a panel of three because one third of it was thought to have
    none; the right reading is that a listener which raises `NotTranscribed` when
    clicked is exactly the answer ADR 0018 §2 asks for, and the whole cost of the
    stronger reading was two menu rows that did not run. See `Cell.action`.

    The listener takes no argument where ij1's takes an `ActionEvent`. ij1 needs the
    event to find out *which* button was pressed — every one of the six callers is a
    single `actionPerformed` doing `if (source==open) … else if (source==save)` — and a
    callable per button has already answered that question, so passing the source back
    would be passing in what the binding was made of. `ij1/scale_dialog.py` is where the
    one built caller's `if (e.getSource()==unscaleButton)` is written out as the binding
    rather than as a test.
    """
    if action is None:
        raise ValueError("a Button cell handed to addPanel needs an action; see Cell.action")
    return Cell("Button", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                insets=(0, 0, 0, 0), text=label, action=action)


def new_text_field(text, columns):
    """`new TextField(text, columns)` — one component, for a caller.

    The companion to `new_button`, and the second half of what ij1's three `Button`-and-field
    panels hand `addPanel`: `BatchConverter.java:130`, `:138` and `BatchProcessor.java:280`,
    `:289` each build a **45-column** `TextField` beside a `Button`, seeded from a preference.

    **It carries no `DropTarget`, and that is the whole difference from `addStringField`'s
    field.** `GenericDialog.addStringField` attaches one to every field it makes
    (`:308-309`), which is why `ui/generic_dialog._widget_for` chooses `PathLineEdit` on a
    `drop_target` cell; a bare `new TextField` in a caller's own panel has none, so a user can
    type a folder into it and cannot drop one on it. That asymmetry is ij1's — the four folder
    fields in `Process ▸ Batch` are the four most droppable-looking fields in the application
    and not one of them accepts a drop — and reproducing it is the reason this is a separate
    constructor rather than `add_string_field` with the label thrown away.

    **And nothing reads it back through `getNextString`.** `GenericDialog`'s read-back
    counters walk `stringField`, the `Vector` `addStringField` appends to (`:310`), and a
    component handed over inside a `Panel` is in none of the five vectors — so the caller that
    built this holds the only reference and reads it with `getText()`, exactly as
    `BatchConverter.run:28` does. `Cell.text` is that `getText()`, kept current by
    `ui/generic_dialog._read_back`.

    `gridx`/`gridy`/`gridwidth`/`anchor`/`insets` are placeholders, as `new_button`'s are: a
    child of a `FlowLayout` panel is positioned by the panel and not by a `GridBagConstraint`.
    """
    return Cell("TextField", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                insets=(0, 0, 0, 0), text=text, columns=columns)


def new_panel(children, align=CENTER, hgap=0, vgap=0):
    """`new Panel(); panel.setLayout(new FlowLayout(align, hgap, vgap))` plus its children.

    The caller-side half of `addPanel`. ij1 hands this method **nine** panels of `Button`s
    across six classes; eight of the nine set a `FlowLayout` explicitly and **seven of the
    eight** are `FlowLayout(CENTER, 5, 0)`. `ScaleDialog`'s is `FlowLayout(CENTER, 0, 0)`
    (`ScaleDialog.java:125`), which is the one that matters to the only built caller and is
    why no default here is `5`.

    **The ninth is `ResultsTableMacros` and it is where `vgap` stops being hypothetical**:
    `:57-58` sets a layout only `if (IJ.isMacOSX())`, so under ADR 0001's Windows pin that
    panel is a bare `new Panel()` and therefore `FlowLayout(CENTER, 5, 5)` — the same shape
    `addTextAreas`' own panel has and the one #545 measured at ten pixels taller. No row
    reaches it (that dialog is `ij.measure.ResultsTableMacros`, which this port has no line
    of), but it is the reason the parameter exists on a caller-facing constructor rather
    than only inside `panel_size`.

    The defaults are `CENTER, 0, 0` and not AWT's own: a caller here says what its layout
    is, because eight of ij1's nine do and the ninth's answer depends on the platform.
    `gridx`/`gridy`/`gridwidth`/`anchor`/`insets` are placeholders — `add_panel`
    overwrites all five, exactly as ij1's single mutable `c` does.
    """
    return Cell("Panel", gridx=0, gridy=0, gridwidth=2, anchor=WEST,
                insets=(0, 0, 0, 0), children=children,
                hgap=hgap, vgap=vgap, align=align)


#: How many columns ij1's `GenericDialog` uses for a label-and-field dialog. Not a
#: `GridBagLayout` limit — `GridBagLayout` has no fixed column count — but the shape
#: every `add*` here builds: `gridx=0` for the label, `RELATIVE` for the field.
#:
#: ~~A constant from #37 to [#525](https://github.com/aseeber/PyFiji/issues/525)~~, when
#: `addToSameRow` arrived and a dialog could have more: `Image ▸ Properties...` lays out
#: *label, field, label, field* on one row and wants **four**. `column_count` below is the
#: derivation and this is now the *floor* it starts from rather than the answer — kept
#: because `GridBagLayout`'s own first pass counts a `REMAINDER` cell as one column and
#: then stretches it, so a dialog of nothing but messages would derive **one** where ij1
#: lays it out in the two every `add*` pair establishes. Nothing in this tree is that
#: dialog today; the floor is what makes the derivation safe to read as *at least this*.
NCOLUMNS = 2


def column_count(cells):
    """How many columns these cells need — `GridBagLayout.GetLayoutInfo`'s first pass.

    AWT resolves `RELATIVE`/`REMAINDER` in two passes and this is the first of them: walk
    each row left to right, give a `REMAINDER` cell **one** column for the purpose of
    counting, and take the widest row. The second pass — `arrange_grid`'s `spans` — then
    stretches each `REMAINDER` cell to the count this returned.

    The two passes cannot be one, and `Image ▸ Properties...` is why: its *Note: c\\*z\\*t
    must equal 17* message is a `REMAINDER` cell on a row of its own, and its
    `Pixel_width:` row is four single-column cells. Counting the message as *the rest of
    the row* before the count existed would have made it 1 and then made the four-cell row
    overflow a one-column grid.

    Floored at `NCOLUMNS` — see that constant for the one shape the derivation alone would
    get wrong, and `tests/test_generic_dialog.py` for the assertion that no dialog
    in this tree is that shape. (~~`tests/test_generic_dialog_layout.py`~~ — a file that has
    never existed, cited here since #525 and corrected by
    [#545](https://github.com/aseeber/PyFiji/issues/545), which went looking for it.
    `range_citations` reads `Foo.java:A-B` and has no clause for a path into `tests/`.)
    """
    by_row = {}
    for cell in cells:
        by_row.setdefault(cell.gridy, []).append(cell)
    n = NCOLUMNS
    for gridy in sorted(by_row):
        nxt = 0
        for cell in by_row[gridy]:
            col = nxt if cell.gridx == RELATIVE else cell.gridx
            nxt = col + (1 if cell.gridwidth == REMAINDER else cell.gridwidth)
        n = max(n, nxt)
    return n


def arrange_grid(cells, measure):
    """GridBagLayout for the case ij1's dialogs build, and no further.

    **Scoped deliberately.** `java.awt.GridBagLayout` is several hundred lines with
    weights, fill, `ipadx/ipady` and a whole shrink pass; none of that is reachable
    from the `add*` calls this module has, because ij1 sets `weightx`/`weighty`
    nowhere in `GenericDialog` and `fill` only on components PyFiji does not build.
    What is implemented is: resolve `RELATIVE` and `REMAINDER` to columns, take each
    column's width from the widest single-column cell in it, take each row's height
    from the tallest `insets.top + h + insets.bottom` in it, then anchor every cell
    inside its own inset-shrunk band. That is enough for both of milestone 2's
    dialogs, and reproduces **every** measured coordinate of the ZProjection one.

    Where a spanning cell is wider than the columns it spans, real `GridBagLayout`
    grows them. (~~*"Nothing measured reaches that — the button panel is 111 px inside
    a 226 px span"*~~ until [#324](https://github.com/aseeber/PyFiji/issues/324) struck
    the first half and [#308](https://github.com/aseeber/PyFiji/issues/308) the second:
    on `File ▸ Page Setup...` the button panel is 111 px inside a **107 px** span, so the
    very cell that sentence chose to show nothing reaches the growth pass is over the
    line itself.) So rather than invent a distribution rule and dress it as
    transcription, it raises. `CONTEXT.md`'s twelfth caution is about lines that do
    nothing while their comment claims a mechanism; a guessed one is worse.

    **Six rows reach it, and the first has been reaching it since #288.**
    ij1 gives every widget `gridwidth = 2` except a label/field pair, so a dialog with
    no `addNumericField`, `addStringField` or `addChoice` in it has no single-column
    cell at all and both columns come out 0 px wide:

        Image ▸ Overlay ▸ Add Selection...   `overlay_commands._remove_existing_dialog`
                                             — one message, one checkbox, 279 px needed
        Process ▸ FFT ▸ FFT Options...       `fft.FFT.show_dialog` — one message, six
                                             checkboxes, 90 px needed

    The first is on a row `overlay_commands.BUILT_LABELS` names and #288's own docstring
    calls *"still built"*; the second refuses by name, and #324 is what declared
    `GridBagLayout's column-growth pass` in `command_survey.MECHANISM_NAMES`.

    **That explanation is sufficient and it is not necessary**, which
    [#325](https://github.com/aseeber/PyFiji/issues/325) measured on the third row:

        Edit ▸ Options ▸ Plots...            `profiler.plot_defaults_dialog` — five
                                             `addNumericField`s, so both columns have real
                                             width, and a 33-character message spanning
                                             them still needs 166 px against their 132

    So a dialog can have labelled fields, columns of real width and a spanning cell that
    does not fit; the zero-width case was one way in rather than the way in. That row's
    refusal is measurer-independent for the same reason the other two are — under a
    measurer that returns 0 for every string it is `Draw ticks` on `setInsets(5, 20, 0)`'s
    20 px left inset that overflows, 39 px against 38.

    **The fourth arrived with [#302](https://github.com/aseeber/PyFiji/issues/302) and it
    is where "measurer-independent" stops being comfortable:**

        Edit ▸ Options ▸ Roi Defaults...     `roi_defaults_dialog.roi_defaults_dialog` — a
                                             27-character message behind `setInsets(2, 50, 5)`,
                                             needing 214 px where a label and a 15-column
                                             field give 213

    **One pixel** on ij1's own advances, against 19 at 7 px per character and 22 at zero. The
    verdict holds under all three and the *reason* it holds under the first is a rounding
    away from vanishing — so this raise is now the answer for a dialog that in ij1 is barely
    wider than its columns as well as for two that are far wider, and a fix wants a measured
    geometry more than ever. `tests/test_roi_defaults.py` pins each margin rather than the
    verdict.

    **The fifth arrived with [#308](https://github.com/aseeber/PyFiji/issues/308) and it is
    where "measurer-independent" stops holding at all:**

        File ▸ Page Setup...                 `printer.page_setup_dialog` — five or six
                                             checkboxes over the two columns of one
                                             `addNumericField`, `Center on page` needing
                                             124 px where they give 107

    **A zero-width measurer lays this one out**, at 52x199, where all four above still refuse
    under it. So the verdict *does* depend on the measurer here, and the four earlier rows are
    the reason that reads as a change rather than a discovery: their spanning cells carry
    insets or sit over zero-width columns, and this dialog's carry neither — strings are the
    whole of its overflow. #302's one-pixel margin was the warning; this is the row that spends
    it, and the honest form of the claim is now *four dialogs refuse under every measurer and a
    fifth refuses under the two that measure text*.

    Its **button panel** is over the line too, at 111 px against the same 107 — the sentence at
    the top of this docstring, on the very next dialog — and ij1's own is worse: `Page Setup...`
    calls `enableYesNoCancel(" OK ", "Print")`, which relabels OK and adds a third button, for
    149 px. `tests/test_printer.py` pins all four numbers.

    **The sixth arrived with [#317](https://github.com/aseeber/PyFiji/issues/317) and it is the
    zero-width case again, at the smallest overflow any of the six has:**

        Image ▸ Hyperstacks ▸                `hyper_stack_reducer.HyperStackReducer.show_dialog`
        Reduce Dimensionality...             — two messages and up to four checkboxes, 34 px
                                             needed against 0 under a zero-width measurer

    Its 34 px are `setInsets(10, 20, 5)`'s left inset plus `Create image with:` at nothing per
    character plus the widget's own padding, so like the third and fourth rows it overflows on
    **geometry** rather than on strings — and unlike the fifth it therefore refuses under every
    measurer, at 160 px against 0 at seven per character and 250 against 0 at twelve.
    `tests/test_hyperstack_rows.py` asserts all three. It is the first of the six whose class
    is transcribed **whole** behind the refusal, which is what makes it the cheapest of them to
    turn green: no widget and no engine is missing, only this pass.

    **The seventh arrived with [#525](https://github.com/aseeber/PyFiji/issues/525) and it is
    the first on a row this project calls `runs`:**

        Edit ▸ Selection ▸ Enlarge...        `roi_enlarger.RoiEnlarger.show_dialog` — a
                                             `Enter negative number to shrink` message
                                             spanning **three** columns, 231 px needed
                                             against 199 at seven per character and 386
                                             against 304 at twelve

    It is also the first to overflow a grid of **three** columns rather than two, which is
    what `addToSameRow` makes possible at all. Like the fifth it depends on the measurer —
    a zero-width one lays it out at 52x102 — and unlike any of the six it sits behind a
    label that `executer.is_built` answers **true** for.

    **That is not a false green and #502 is the ruling.** That ticket re-classified
    `File ▸ Page Setup...` and `Analyze ▸ Analyze Particles...` out of `MENU_GAPS` with the
    words *"both rows were `MENU_GAPS` entries on a layout pass their measured arm never
    reaches"*: under macro options `show_dialog` returns at `:1509-1512`, before
    `_add_buttons` and before `layout`, so the arm every committed cell was measured on
    never asks this question. `Enlarge...` reproduces `command-effects.tsv:118` whole and
    its *picture* waits here, on a mechanism already in the queue with six rows.
    `tests/test_selection_rows.py` pins all three measurers.

    **`Image ▸ Properties...` is the control for that and lays out**, at 279x351 at seven
    per character and 424x351 at twelve — over four columns, which is the widest grid
    anything here has produced. It refuses under the *zero-width* measurer alone, at 39 px
    against 38 on `setInsets(5, 20, 0)`'s `Global` checkbox, which is #302's one-pixel margin
    on the one measurer that is not a reading of any real font. So the two rows one ticket
    landed sit on opposite sides of this raise and under opposite measurers, which is the
    sharpest available statement that the verdict is a property of the **text metric** and
    not of the dialog.

    **The eighth arrived with [#553](https://github.com/aseeber/PyFiji/issues/553), and it
    is the first to overflow on two *different cells* depending on the measurer:**

        Analyze ▸ Set Scale...               `scale_dialog.ScaleDialog.run` — a 38-character
                                             `Scale: 12345.789 pixels per centimeter`
                                             message spanning two columns, 280 px needed
                                             against 227 at seven per character, 470 against
                                             362 at twelve, and 227 against 194 under the
                                             live `QFontMetrics`; under the zero-width
                                             measurer it is the *Global* checkbox instead,
                                             49 px against 38, on `setInsets(0, 30, 0)`

    So it refuses under every measurer, as five of the seven above it do (all but the fifth
    and the seventh) — and unlike any of them it does so for one reason under the text
    measurers and another under the geometric one, which is the clearest available statement
    that the two kinds of overflow in this list are independent rather than two readings of
    one margin. It is also the **second** on a label that `runs`, after the seventh, and
    for the same #502 reason.

    **The ninth and the tenth are not written out here, and this paragraph records that
    rather than repeating it.** [#561](https://github.com/aseeber/PyFiji/issues/561)'s
    `Process ▸ Batch ▸ Convert...` and [#562](https://github.com/aseeber/PyFiji/issues/562)'s
    `Process ▸ Filters ▸ Convolve...` each reached this raise and each wrote its figures into
    its own landing document (`multi-line-label-rows.md`, `convolver-rows.md`) without adding
    a paragraph here — so this list ran two behind for two tickets. `Convolve...` is the
    widest case the raise has: **every** row of its dialog spans both columns, so no
    single-column cell sizes one at all and `have` is 0. The standing form of the question is
    *grep the raise's message*, not *count the paragraphs below*.

    **The eleventh arrived with [#564](https://github.com/aseeber/PyFiji/issues/564) and it
    is the first whose row was `an unbuilt arm` on the way in:**

        Analyze ▸ Analyze Particles...       `particle_analyzer.ParticleAnalyzer.show_dialog`
                                             — a 5x2 grid of nine checkboxes in a Panel
                                             spanning two columns, 240 px needed against 196
                                             on ij1's own advances, 268 against 238 at seven
                                             per character, and 44 against 42 under the
                                             zero-width measurer

    So it refuses under every measurer, like six of the eight above it, and it is the
    **third** on a label `executer.is_built` answers true for — after the seventh and the
    eighth, and for the same #502 reason. It is also the one this list had already named:
    #502 took `Analyze ▸ Analyze Particles...` out of `MENU_GAPS` *because* its measured arm
    never reaches here, and the row has now come back as a dialog that does.
    `tests/test_particle_analyzer.py` pins all three measurers by reading the figures out of
    the raise's own message.

    So the raise below is not a hypothetical guard any more, and closing it is a ticket
    rather than a line: it needs a **measured** dialog geometry, and no committed reference
    has one — `docs/wayfinder/dialog-position.md` measures dialogs that all have fields,
    and it measures none that overflow. `tests/test_fft.py` asserts the first two rows
    against it, `tests/test_profiler.py` the third under all three measurers,
    `tests/test_printer.py` the fifth under all three and `tests/test_selection_rows.py` the
    seventh, in the direction that fails when somebody fixes any of them.

    Returns `(client_width, client_height)`, with each cell's `x/y/w/h` filled in.
    """
    # -- resolve the column of every cell (GridBagConstraints.RELATIVE) ---------
    ncolumns = column_count(cells)
    rows = {}
    for cell in cells:
        rows.setdefault(cell.gridy, []).append(cell)
    cols = {}
    spans = {}
    for gridy in sorted(rows):
        nxt = 0
        for cell in rows[gridy]:
            col = nxt if cell.gridx == RELATIVE else cell.gridx
            span = (ncolumns - col) if cell.gridwidth == REMAINDER else cell.gridwidth
            cols[id(cell)] = col
            spans[id(cell)] = span
            nxt = col + span

    # `ipadx` is added to the component's OWN size, before any column is sized and
    # before the growth check below reads one — `java.awt.GridBagLayout.GetLayoutInfo`
    # does it at the same point. It is 0 on every cell but `addSlider`'s scrollbar
    # (#545), where it is the difference between a 50 px peer and a 135 px widget.
    sizes = {}
    for cell in cells:
        _w, _h = cell.preferred_size(measure)
        sizes[id(cell)] = (_w + cell.ipadx, _h)

    # -- column widths: single-column cells, then spanning cells ---------------
    # OpenJDK java.awt.GridBagLayout.GetLayoutInfo pass 3 (weightx == 0, since
    # GenericDialog.java never sets c.weightx): walk spanning cells in ascending
    # span order and add any deficit to the rightmost column of the span.
    col_w = [0] * ncolumns
    for cell in cells:
        if spans[id(cell)] == 1:
            w = sizes[id(cell)][0] + cell.insets[1] + cell.insets[3]
            col_w[cols[id(cell)]] = max(col_w[cols[id(cell)]], w)
    spanning = [cell for cell in cells if spans[id(cell)] > 1]
    spanning.sort(key=lambda c: spans[id(c)])
    for cell in spanning:
        col = cols[id(cell)]
        span = spans[id(cell)]
        need = sizes[id(cell)][0] + cell.insets[1] + cell.insets[3]
        have = sum(col_w[col:col + span])
        if need > have:
            col_w[col + span - 1] += need - have

    # ~~*"The accumulation is unobservable at two columns, because `col_x[0]` is 0 and so
    # `col_x[1] = col_x[0] + col_w[0]` and `col_x[1] = col_w[0]` agree. A mutation to the
    # latter survives the suite and cannot be killed from any dialog ij1's `add*` calls can
    # build, since they only ever produce two columns."*~~ — the line was kept in the
    # accumulating form because it is the rule rather than a value that happens to match,
    # and [#525](https://github.com/aseeber/PyFiji/issues/525) is where keeping it paid:
    # `Image ▸ Properties...` produces **four**, so `col_x[2]` is the first coordinate in
    # this project's history that the two spellings disagree about and the mutant now dies.
    # `CONTEXT.md`'s twelfth caution asks which of the two a line is; this one was the rule
    # for 488 tickets with nothing able to tell, and the record of that is left here rather
    # than deleted now that something can.
    col_x = [0] * ncolumns
    for i in range(1, ncolumns):
        col_x[i] = col_x[i - 1] + col_w[i - 1]

    # -- row heights, then place --------------------------------------------
    y = 0
    for gridy in sorted(rows):
        band = rows[gridy]
        row_h = max(sizes[id(c)][1] + c.insets[0] + c.insets[2] for c in band)
        for cell in band:
            w, h = sizes[id(cell)]
            col, span = cols[id(cell)], spans[id(cell)]
            left = col_x[col] + cell.insets[1]
            right = col_x[col] + sum(col_w[col:col + span]) - cell.insets[3]
            top = y + cell.insets[0]
            bottom = y + row_h - cell.insets[2]
            if cell.fill == HORIZONTAL:
                # `fill` beats `anchor` in the axis it fills: the cell takes the whole
                # inset-shrunk band and the anchor has nothing left to place. This is
                # the *only* thing that makes a component wider than its preferred
                # size anywhere in this layout, and it is why the measured hint labels
                # are 495 px — `550 - 55` of left inset — rather than the ~120 their
                # text asks for.
                w = right - left
            cell.w, cell.h = w, h
            cell.x = (right - w) if cell.anchor == EAST else left
            cell.y = top + (bottom - top - h) // 2
            cell.screen_h = (PEER_CHOICE_SCREEN_HEIGHT if cell.kind == "Choice"
                             else h)
        # a Panel's children, laid out by the Panel's own FlowLayout — or by its
        # GridLayout, which `addCheckboxGroup` is the one caller to build (#378) — or
        # by its own GridBagLayout, which `addSlider` is the one caller to build (#545).
        for cell in band:
            if cell.kind == "Panel" and cell.children:
                if cell.bag:
                    # The same pass, one level down, which is what a GridBagLayout
                    # inside a GridBagLayout is. The children's `x`/`y` come out
                    # relative to the panel, exactly as AWT's do — the measured
                    # `SliderPanel` bounds in `docs/wayfinder/awt-peer-metrics.tsv`
                    # are read off `panel.doLayout()` and are panel-relative too.
                    arrange_grid(cell.children, measure)
                    continue
                child_sizes = [c.preferred_size(measure) for c in cell.children]
                if cell.grid is not None:
                    rows_, cols_, hgap_, vgap_ = cell.grid
                    boxes = grid_layout_positions(cell.w, cell.h, len(cell.children),
                                                  rows_, cols_, hgap_, vgap_)
                    for child, (cx, cy, cw, ch) in zip(cell.children, boxes, strict=False):
                        child.x, child.y, child.w, child.h = cx, cy, cw, ch
                        child.screen_h = ch
                    continue
                xs = flow_layout_positions(cell.w, [s[0] for s in child_sizes],
                                           cell.hgap, cell.align)
                # `y = insets.top + vgap` — `FlowLayout.layoutContainer`'s first row,
                # and a `java.awt.Panel`'s insets are zero. Zero at every built call
                # site (`Cell.vgap`), so this term is the rule rather than a value
                # anything here can tell from the constant it replaced.
                for child, (cw, ch), cx in zip(cell.children, child_sizes, xs, strict=False):
                    child.x, child.y, child.w, child.h = cx, cell.vgap, cw, ch
                    child.screen_h = ch
        y += row_h
    return (sum(col_w), y)


# -- the listener ui/ installs -------------------------------------------------

#: Called with the dialog; must show it **modally** and return only once the user has
#: dismissed it, having set `was_canceled` / `was_oked` and the fields' text. That is
#: `Dialog.setVisible(true)`'s contract, which AWT gives ij1 for free from a nested
#: event pump and which `ui/generic_dialog.py` reproduces — see ADR 0009's open
#: question and `ui/generic_dialog.py`'s docstring for why it composes with a command
#: running off the UI thread.
show_listener = None

#: The other half of the seam, and the one #37 left implicit: a **factory** returning
#: a `measure(text) -> px` callable. `layout` falls back to it for any dialog whose
#: caller did not pass one — which is every dialog a *command* builds, since
#: `ZProjector.buildControlDialog` names three fields and no measuring stick.
#:
#: A factory rather than the callable itself because `ui/` builds a `QFontMetrics`, and
#: `layout` runs on the command's own thread: Qt's font metrics are reentrant across
#: threads for **separate instances**, so one per call is the documented-safe usage and
#: a shared instance would not be. It costs one object per dialog, once.
measurer = None


class GenericDialog:
    """GenericDialog, GenericDialog.java:43-2083. Add fields, show, read them back."""

    def __init__(self, title, measure=None):
        """GenericDialog(String, Frame), GenericDialog.java:105-123.

        **`macro` is fixed here, not at show time** (`:120-121`): ij1 reads
        `Macro.getOptions()` in the constructor, so a dialog constructed outside a
        macro shows itself even if a macro starts before `showDialog`. Reproduced
        because it is observable — and because reading it later would make the
        non-showing branch depend on timing rather than on the caller.

        `measure` is PyFiji's and is the seam this module is built around. It is
        optional here so a command can construct a dialog without knowing who will
        measure it; `show_dialog` and `layout` require one by then.
        """
        self.title = title
        self.measure = measure
        self.macro_options = macro.get_options()            # :120
        self.macro = self.macro_options is not None         # :121

        #: `:75`, `recorderOn` — *"whether recording is allowed (after the dialog is
        #: closed)"*, which is ij1's own comment and the whole of the ordering. It is false
        #: while the dialog is up and set in exactly two places:
        #: `show_dialog`'s macro branch (`:1511`) and `dispose` (`:1944`). So the `getNext*`
        #: readers a plugin calls **after** `show_dialog` returns are the ones that record,
        #: on both arms, and a dialog that is still open has written nothing.
        #: [#597](https://github.com/aseeber/PyFiji/issues/597).
        self.recorder_on = False

        #: `:80`, `smartRecording`. Off by default; `set_smart_recording` is the setter and
        #: four plugins in ij1 call it. Its effect is entirely on the recorded text: a field
        #: left at its default is left out of the macro, so a `MontageMaker` run with
        #: everything default records a short string rather than a full one.
        self.smart_recording = False

        self.number_field = []          # :47, the six Vectors
        self.string_field = []
        self.checkbox = []
        self.choice = []
        self.default_values = []
        self.default_text = []
        #: `addSlider`'s four `Vector`s (`:947-951`), built lazily in ij1 and eagerly
        #: here — the lazy construction is a null check this class does not need, and
        #: `number_field` next to it is already eager for the same reason.
        #:
        #: `slider_indexes` is the join: a slider's *n*th entry gives the index into
        #: `number_field` of the field it drives, which is not the same as its own
        #: index the moment a dialog mixes `addNumericField` and `addSlider` — ij1
        #: keeps two vectors rather than one for exactly that case, and
        #: `Process ▸ Noise ▸ Remove Outliers...` is the one row in the eleven that
        #: builds both kinds of field in one dialog.
        self.slider = []                                             # :948
        self.slider_indexes = []                                     # :949
        self.slider_scales = []                                      # :950
        self.slider_digits = []                                      # :951
        self.default_strings = []
        self.default_choice_indexes = []
        #: `radioButtonGroups` (`:51`), built lazily in ij1 (`:709-710`) and eagerly here
        #: for `slider`'s reason one block up. **What it holds is the `CheckboxGroup` and
        #: not the panel**, which is what makes `getNextRadioButton` a read of the group
        #: rather than a walk of the buttons: ij1 asks `cg.getSelectedCheckbox()` and a
        #: `CheckboxGroup` has at most one. Qt has no object in that place — a
        #: `QButtonGroup` is the nearest and it is a `ui/` concern — so the element here is
        #: the `Panel` `Cell` whose children are the buttons, and `_selected_radio` is the
        #: `getSelectedCheckbox` that an AWT group answers for itself.
        #: [#604](https://github.com/aseeber/PyFiji/issues/604).
        self.radio_button_groups = []                                # :51
        self.image_panels = []                                       # :81
        self.labels = {}                # :62, keyed by component
        self.cells = []

        self.nf_index = 0               # :56, the five counters
        self.sf_index = 0
        self.cb_index = 0
        self.choice_index = 0
        #: `radioButtonIndex` (`:57`), the read-back counter for the vector above, and
        #: `resetCounters`' sixth reset (`:1604`).
        self.radio_button_index = 0                                  # :57
        #: `textAreaIndex` (`:56`) — the sixth of ij1's six read-back counters, and the
        #: only one whose vector is two named fields rather than a `Vector`
        #: ([#562](https://github.com/aseeber/PyFiji/issues/562)). `getNextText` is the
        #: one reader and it counts past both areas: a third call on a two-area dialog
        #: falls through every arm and returns `null`, because the index is incremented
        #: unconditionally at `:1489`.
        self.ta_index = 0                                            # :56
        self.invalid_number = False
        #: `setInsets`'s three values and its flag (`:1081-1086`). One-shot: the next
        #: `add*` consumes it. `FolderOpener` uses it three times and it is the only
        #: reason three of that dialog's measured inset quadruples are not the ones
        #: the `add*` methods would have produced.
        self.top_inset = 0
        self.left_inset = 0
        self.bottom_inset = 0
        self.custom_insets = False
        #: `addHelp`'s URL, and the whole of its state (`:1912-1915`). `None` means no
        #: Help button; `""` means a button that does nothing, which is ij1's own
        #: documented way of getting one.
        self.help_url = None
        #: `okay`'s and `no`'s labels (`GenericDialog.java:1121-1145`). `OK_LABEL` and
        #: `None` until `enable_yes_no_cancel` moves them, which is the only writer —
        #: ij1 builds `okay` with `"  OK  "` at `:1517` and leaves `no` null.
        self.ok_label = OK_LABEL
        self.cancel_label = CANCEL_LABEL
        self.no_label = None
        self.error_message = None
        self._was_canceled = False      # :55
        self._was_oked = False          # :57, behind the `was_oked` property below
        self.show_dialog_called = False
        self.first_numeric_field = True  # :58
        #: `private boolean firstSlider = true` (`:59`). `addSlider` clears it at
        #: `:1001` and **nothing in ij1's tree reads it** — `grep -rn firstSlider ij/`
        #: answers with the declaration and that one write. Transcribed rather than
        #: dropped for `slider_parameters`' dead-guard reason: a reader who deleted it
        #: would have to re-derive that it is dead, and ij1's `firstNumericField` two
        #: lines above it is the live one it looks exactly like.
        self.first_slider = True         # :59
        self._gridy = -1                # `c.gridy++` before the first row
        #: `addToSameRow` (`:65`) and `addToSameRowCalled` (`:66`) — the pair
        #: `add_to_same_row` sets. The first is one-shot: every `add*` that has a
        #: same-row arm clears it after taking that arm, and three methods with no
        #: such arm clear it anyway (`:687`, `:699`, `:856`), as does `showDialog`
        #: at `:1508`. The second is never cleared and is read once, by the button
        #: row at `:1551`.
        #:
        #: **The field cannot take the method's name and that is ADR 0007 §2's
        #: collapse refused rather than taken.** `was_oked`/`_was_oked` above is one
        #: Python name over two ij1 members because nothing reads the field; here
        #: both members are read by eleven methods between them and they mean
        #: different things, so they get different names and the method keeps ij1's.
        self.same_row = False                                        # :65
        self.same_row_called = False                                 # :66
        #: `c.insets` as the last `add*` left it. ij1 keeps one mutable
        #: `GridBagConstraints` and every `Cell` here snapshots it instead
        #: (`Cell`'s own docstring), which is the same information until
        #: `addToSameRow` — whose arms do **not** reassign `c.insets` and so inherit
        #: the previous row's. This is that inheritance, and it exists only because
        #: of those arms.
        self._insets_now = (0, 0, 0, 0)
        self.client_size = None
        #: `private boolean centerDialog = true` (`:78`) — the flag `showDialog`
        #: tests at `:1565` before calling `GUI.centerOnImageJScreen`. Measured true
        #: on a fresh dialog rather than only read, because every position in
        #: `docs/wayfinder/dialogpos-shown.tsv` depends on it.
        #:
        #: ij1 has both a field and a `centerDialog(boolean)` setter (`:1683-1685`)
        #: and Python cannot spell both, so the field *is* the setter here. No loss:
        #: the setter's javadoc — *"Display dialog centered on the primary screen"* —
        #: is **wrong**, and measurably so. The primary screen never enters it;
        #: `centerOnImageJScreen` reads the screen the ImageJ *window* is on, which
        #: `dialogpos-env.tsv` shows by moving the frame between monitors and watching
        #: the dialog follow it.
        self.center_dialog = True                                    # :78
        #: `private boolean hideCancelButton` (`:77`) — the flag `_add_buttons` reads
        #: twice, at `:1536` and `:1542`, and `:1519` a third time to skip the two
        #: listeners. False on a fresh dialog, which is Java's default for the field.
        #:
        #: **The field is the setter, for `center_dialog`'s reason one declaration up.**
        #: ij1 has `hideCancelButton()` at `:1148-1150` and a private field of the same
        #: name; Python cannot spell both, and nothing here reads the flag back through
        #: a getter — ij1 has none either.
        #:
        #: One caller in the whole tree reaches it: `ij.plugin.Text.showDialog:69`, the
        #: `Fonts` dialog, whose OK button is relabelled `Close` one statement earlier.
        #: So a dialog with no Cancel is also a dialog with no *answer* — `was_canceled`
        #: stays false whatever the user does, and `Text` reads its controls through
        #: `dialogItemChanged` instead of after `showDialog` returns.
        #: [#623](https://github.com/aseeber/PyFiji/issues/623).
        self.hide_cancel_button = False                              # :77
        #: `:70-72` and `:71` — the preview half. `preview_checkbox` is the `Cell`
        #: `add_preview_checkbox` made, `pfr` the `PlugInFilterRunner` that will be told to
        #: listen in `show_dialog`, and `dialog_listeners` the veto chain
        #: `notify_listeners` walks. All three are `None`/empty on a dialog nobody asked to
        #: preview, which is every dialog PyFiji built before #106.
        self.preview_checkbox = None                                 # :70
        self.dialog_listeners = []                                   # :71
        self.pfr = None                                              # :72
        self.preview_label = PREVIEW_LABEL                           # :73
        #: `notifyListeners`' verdict, which ij1 keeps only as the enabled state of two
        #: widgets. Held as a field because this module owns the rules and `ui/` applies
        #: them; `True` on a dialog with no listeners, which is ij1's own answer.
        self.everything_ok = True
        #: `:86`'s `optionsRecorded` — the once-only guard on `finalize_recording`, which
        #: is what stops a dialog disposed twice reading its fields a third time.
        self.options_recorded = False                                # :86
        #: `theLabel` (`:66`) — the component the **last** `addMessage` made, and the only
        #: thing `getMessage` can return. One slot, overwritten each time.
        self.the_label = None                                        # :66
        #: `textArea1` and `textArea2` (`:48`) — **two named fields and not a `Vector`**,
        #: which is why `addTextAreas`' second call is a no-op and why `getNextText` is a
        #: three-way `if` rather than an index into a list. ij1 declares them `protected`
        #: and exposes both through `getTextArea1`/`getTextArea2` (`:1638-1646`), which is
        #: how `Convolver.open` and `Calibrator.open` write a file's contents into a dialog
        #: that has already been packed. Each holds the `Cell` rather than a string: the
        #: cell **is** the field object here (`ui/generic_dialog._caller_action`), so a
        #: listener that assigns to one's `text` is writing where `get_next_text` reads
        #: and `_write_back` is what carries it to the widget.
        self.text_area1 = None                                       # :48
        self.text_area2 = None                                       # :48
        #: Where `set_location` put it, or `None`. ij1 keeps this in the AWT window;
        #: PyFiji has no window at this layer, so the request is held here and
        #: `ui/generic_dialog.py` applies it.
        self.location = None
        #: `java.awt.Dialog`'s modality, which `GenericDialog(String,Frame)` sets by
        #: construction: `:106`'s `super(parent, title, true)` — the `true` is the
        #: modality argument. Held as a field rather than left in the widget because
        #: `ij.gui.NonBlockingGenericDialog:17` clears it and `ui/generic_dialog.py`
        #: has to read it before it builds a `QDialog`. One writer, `set_modal`.
        self.modal = True                                            # :106
        #: `java.awt.Component.visible`, which `GenericDialog` never names and twice
        #: moves: `showDialog:1568`'s `setVisible(true)` sets it and `dispose:1940`'s
        #: `super.dispose()` — `java.awt.Window.dispose()` — clears it.
        #:
        #: **Here because one caller reads it and no window exists at this layer to ask.**
        #: `ij.plugin.Text.run:24` is `if (gd!=null && gd.isVisible()) gd.toFront();`, the
        #: re-invocation guard that stops a second `Edit ▸ Options ▸ Fonts...` opening a
        #: second dialog. `gd is not None` cannot stand in for it: ij1 never nulls that
        #: static, so after one dismissal the first conjunct is true for the rest of the
        #: session and the whole decision is this field.
        #:
        #: **No committed reference grades the arm**, and that was read rather than
        #: assumed. `docs/wayfinder/settle-and-sweep.tsv:19` drives the row a third time with
        #: `wins_before=Fonts` and answers `wins_after=Fonts` — which looks like the guard
        #: holding and is not: its `latency_ms` is 190, and `command_effects.js:2795-2812`'s
        #: latency loop only breaks when a *new* non-image window or a *new* dialog sighting
        #: appears, so a new dialog arrived. The dismisser had closed the previous one, so
        #: `isVisible()` was false and ij1 took the `showDialog` arm; the registry nets to
        #: one because the sweep disposes the old window inside the same drive, after
        #: `wins_before` was read. `empty-cells.tsv:23` says the same thing from the other
        #: side — *"`wins` moved in 2 of 6 measured drives … because the dismisser destroys
        #: the window while ij1's registry can keep the title"*. So this field is
        #: transcribed from `Text.java:24` and graded by nothing.
        #:
        #: `ui/generic_dialog.py` does not read it: Qt owns the widget's own visibility and
        #: this is ij1's record of it, kept so that `ij1/` can answer the question ij1
        #: answers without a toolkit. [#623](https://github.com/aseeber/PyFiji/issues/623).
        self.visible = False
        self.text_listener = None
        self.item_listener = None

    # -- the one getter with a side effect ---------------------------------
    @property
    def was_canceled(self):
        """wasCanceled(), GenericDialog.java:1175-1180 — **reading it aborts the macro.**

            public boolean wasCanceled() {
                if (wasCanceled && !Thread.currentThread().getName()
                                          .endsWith("Script_Macro$"))
                    Macro.abort();
                return wasCanceled;
            }

        ij1 has a `public boolean wasCanceled` field (`:55`) *and* a same-named method, and
        only the method aborts. Every one of its callers in ij1 goes through the method —
        `Duplicator:503`/`:628`, `Concatenator:383`, `Filters3D:57`, `FolderOpener:607`,
        `ImageCalculator:64`, `RGBStackMerge:76`, `URLOpener:69`, `ZProjector:160` — so one
        Python name can be the method, with the field private beside it. ADR 0007 §2's shape
        arrived at from the other direction: two ij1 members, one PyFiji name, and here the
        collapse is safe because nothing reads the field.

        The thread test is `macro.abort`'s own, and it is always true here for the reason that
        function documents: PyFiji has no interpreter thread, so there is no name ending
        `Script_Macro$` and the abort always fires.

        **Measured, not assumed.** `docs/wayfinder/duplicator-reference.tsv`'s `abort` column
        is `true` on exactly three rows and all three are Cancel — the flag was reachable and
        uncompared until #94's shape test asked why the column was there.
        """
        if self._was_canceled:                                       # :1176
            macro.abort()                                            # :1178
        return self._was_canceled                                    # :1179

    @was_canceled.setter
    def was_canceled(self, value):
        """The field at `:55`, which is what `ui/`'s Cancel button and the dialog's own
        `windowClosing` write. A store and nothing more — only the read aborts."""
        self._was_canceled = value

    @property
    def was_oked(self):
        """wasOKed(), GenericDialog.java:1183-1185 — **two members again, and one `||`.**

            public boolean wasOKed() {
                return wasOKed || macro;
            }

        `wasOKed` the field is written once, at `:1706` in `actionPerformed`
        (`wasOKed = source==okay`). The method adds the second term, and that term is the
        finding: **a macro-driven dialog always reports OK**, because a macro never pressed
        anything and ij1 answers as if it had pressed the right thing.

        Was a plain field here until [#431](https://github.com/aseeber/PyFiji/issues/431),
        and a plain field is the method missing its `|| macro`. `Rotator` is what made the
        difference reachable: `Rotator.run:56` enlarges the canvas only `if (enlarge &&
        gd.wasOKed())` and `:75` draws the preview grid only `if (!gd.wasOKed())`, so under
        a macro both take the *click-through* arm — the enlargement happens and the grid is
        never drawn — where a field would have made a macro behave like a live preview.

        The same shape as `was_canceled` above, one property over one private field, and
        the reason is the same one ADR 0007 §2 gives: two ij1 members with one useful
        meaning between them. Unlike that one, this getter has no side effect — the
        asymmetry is ij1's and `Macro.abort` is why.
        """
        return self._was_oked or self.macro                          # :1184

    @was_oked.setter
    def was_oked(self, value):
        """The field at `:57`, written by `ui/`'s OK button and by `actionPerformed:1706`."""
        self._was_oked = value

    # -- adding ------------------------------------------------------------
    def set_insets(self, top, left, bottom):
        """setInsets, GenericDialog.java:1081-1086.

        Three values and a flag; **there is no right inset**, which is why
        `getInsets(int,int,int,int)` returns `0` for it and why every custom-inset row
        in the measured dialog ends `,0`. The flag is consumed by the next `add*`
        (`insets` above), so this applies to exactly one row and a caller that sets it
        and then adds nothing has changed nothing.
        """
        self.top_inset = top
        self.left_inset = left
        self.bottom_inset = bottom
        self.custom_insets = True

    def _insets(self, top, left, bottom, right):
        """`getInsets(int,int,int,int)` as an instance method, which is what it is.

        The module-level `insets` is the pure rule and this is the stateful half: it
        hands over the custom values once and clears the flag. Split that way so the
        rule stays assertable without a dialog, which is the same split the whole
        module uses.
        """
        if self.custom_insets:
            custom = (self.top_inset, self.left_inset, self.bottom_inset)
            self.custom_insets = False                          # :1154
            return insets(top, left, bottom, right, custom)
        return insets(top, left, bottom, right)

    def _make_label(self, text):
        """makeLabel, GenericDialog.java:223-227.

        ij1 appends a space on **Macintosh** only; ADR 0001 pins the Windows branch,
        so the label is the text. Kept as a method because the branch is real and a
        reader looking for it should find it named rather than absent.
        """
        return text

    def _save_label(self, component, label):
        """saveLabel, GenericDialog.java:230-242 — the macro lookup key.

        Uniquifies a collision by appending `_0`, then `_1`, … after trimming to the
        first word (`macro.trim_key`). So two fields whose labels share a first word
        do not read each other's value — which is the failure ij1's javadoc tells
        plugin authors to avoid with underscores, handled here rather than trusted.

        **Called unconditionally, where ij1 gates on `IJ.recording() || macro`.**
        A declared divergence, and #597 is where it paid: building the table only
        under `macro` would mean the table is empty exactly when a future `Recorder`
        arrives to need it. Filling it always costs a dict entry and keeps the
        non-showing branch readable.
        """
        if label:
            label = macro.trim_key(label.strip())
        if label and label in self.labels.values():
            label += "_0"
            n = 1
            while label in self.labels.values():
                label = label[:label.rindex("_")] + f"_{n}"
                n += 1
        self.labels[id(component)] = label

    def add_numeric_field(self, label, default_value, digits=None,
                          columns=None, units=None):
        """addNumericField, GenericDialog.java:131-221 — all three overloads.

        `digits=None` is the two-argument form (`:131-136`): 0 decimals for a whole
        number and 3 otherwise, with the column count following from that. Otherwise
        `columns` defaults to 6, which is the three-argument form (`:143-145`).

        **`columns -= 2` on Windows** (`:184`), which ADR 0001 pins — so a 6-column
        request becomes a 4-column field, and the measured 52 px follows from 4 and
        not from 6. Getting this backwards is a 14 px error in the second column and
        therefore in the whole dialog's width.
        """
        if digits is None:                                          # :131-136
            digits = 0 if int(default_value) == default_value else 3
            columns = 8 if digits == 3 else 6
        elif columns is None:
            columns = 6                                             # :143-145
        text = label.replace("_", " ") if "_" in label else label   # :156-158
        field_label = self._make_label(text)

        if self.same_row:                                           # :161-164
            # `c.gridx = RELATIVE; c.insets.left = 10;` — the row's *other* three
            # insets are whatever the previous `add*` left, which is the whole reason
            # `_insets_now` exists. ij1 then puts the left back to 0 at `:176` after
            # the label is added, so the label carries 10 and the field carries 0.
            label_gridx = RELATIVE
            t, _l, b, r = self._insets_now
            label_insets = (t, 10, b, r)                            # :163
            row_insets = (t, 0, b, r)                               # :176
        else:                                                       # :165-170
            label_gridx = 0
            self._gridy += 1                                        # :165
            row_insets = (self._insets(5, 0, 3, 0) if self.first_numeric_field  # :166-169
                          else self._insets(0, 0, 3, 0))
            label_insets = row_insets
        self._insets_now = row_insets
        self.cells.append(Cell(
            "Label", gridx=label_gridx, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=label_insets, text=field_label))
        self.same_row = False                                       # :175-178

        columns -= 2                                                # :184
        if columns < 1:
            columns = 1                                             # :185
        default_string = d2s(default_value, digits)                  # :191
        tf = Cell("TextField", gridx=RELATIVE, gridy=self._gridy, gridwidth=1,
                  anchor=WEST, insets=row_insets,
                  text=default_string, columns=columns,
                  text_listener=self.text_value_changed)             # :199
        self.number_field.append(tf)
        self.default_values.append(float(default_value))             # :203
        self.default_text.append(default_string)                     # :204
        self.first_numeric_field = False                             # :209
        if units is None or units == "":                             # :210-211
            # The field goes in bare. **`""` is this branch, not the panel one** —
            # `FolderOpener` passes `""` for `Start:` and `Step:` and `"%"` only for
            # `Scale:`, so the two of three that look like they should have a units
            # panel do not, and the measured dialog agrees: two bare 52 px fields and
            # one 80 px panel.
            self.cells.append(tf)
        else:                                                       # :212-218
            # `new Label(" "+units)` — the leading space is part of the label and is
            # 3 px of the measured 28.
            self.cells.append(Cell(
                "Panel", gridx=RELATIVE, gridy=self._gridy, gridwidth=1,
                anchor=WEST, insets=row_insets, hgap=0, align=LEFT,
                children=[tf, Cell("Label", 0, 0, 1, WEST, (0, 0, 0, 0),
                                   text=" " + units)]))
        self._save_label(tf, label)
        return tf

    def add_string_field(self, label, default_text, columns=8):
        """addStringField, GenericDialog.java:256-311 — both overloads.

        Three things that separate it from `add_numeric_field`, and the measured
        dialog discriminates all three.

        **No `columns -= 2`.** Only the numeric field narrows itself on Windows
        (`:184`), so `addStringField("Count:", …, 6)` is a **66 px** field where
        `addNumericField("Start:", …, 0, 6, "")` is 52. One specimen of each would
        not have separated the two rules; this dialog has both, four rows apart.

        **`gridwidth` depends on the column count** (`:302`): `columns <= 8` gives 1
        and anything wider gives `REMAINDER`, which is ij1's own javadoc warning that
        such a field "must be the last item of a row". `Filter:` at 10 columns and
        `Dir:` at 60 are both `REMAINDER`; `Count:` at 6 is not.

        **The insets are `(5,0,5,0)`/`(0,0,5,0)`** — a 5 px bottom where the numeric
        field has 3 (`:280-282`), which is 2 px per row of dialog height.

        The `DropTarget` (`:308-309`) is here in ij1 and therefore on **every** string
        field, not on the one the Import dialog's hint points at. `ui/` installs it;
        see that module for the drop rule.
        """
        # **`:266-267` is the only place in this class where the same-row flag changes a
        # *string* rather than a position**: a label of exactly `"_"` becomes `""`, so a
        # field riding beside another gets no label at all. `ImageProperties.showDialog`
        # is the one caller that uses it, three times, for the unit field beside each of
        # pixel width, height and depth.
        if self.same_row and label == "_":                           # :266-267
            label = ""
        text = label.replace("_", " ") if "_" in label else label    # :268-270
        field_label = self._make_label(text)
        if self.same_row:                                            # :274-277
            label_gridx = RELATIVE
            row_insets = self._insets_now
        else:                                                        # :278-283
            label_gridx = 0
            self._gridy += 1                                         # :278
            row_insets = (self._insets(5, 0, 5, 0) if not self.string_field  # :279-282
                          else self._insets(0, 0, 5, 0))
        # `:303`'s `c.insets.left = 0` is what the *next* same-row component inherits, so
        # the carried insets take the field's left and not the label's.
        self._insets_now = (row_insets[0], 0, row_insets[2], row_insets[3])   # :303
        self.same_row = False                                        # :276
        self.cells.append(Cell(
            "Label", gridx=label_gridx, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=row_insets, text=field_label))
        tf = Cell("TextField", gridx=RELATIVE, gridy=self._gridy,
                  gridwidth=1 if columns <= 8 else REMAINDER,        # :302
                  anchor=WEST,
                  # `c.insets.left = 0` (`:303`) — the *field* loses the row's left
                  # inset while the label keeps it. Invisible in this dialog, whose
                  # custom-inset rows all have left 0 anyway on the field side, and
                  # load-bearing the moment a caller sets a left inset on a string row.
                  insets=(row_insets[0], 0, row_insets[2], row_insets[3]),
                  # `new TextField(null, columns)` is **not** a field holding null:
                  # `java.awt.TextComponent`'s constructor stores `""` for a null
                  # argument, and `getNextString` reads the field. So the cell — which
                  # is PyFiji's field object — carries `""` where the *stored default*
                  # below carries the `None` ij1 keeps (`:307`). Two slots, two values,
                  # because ij1 has two. Reached by `add_file_field(label, None)`, which
                  # is what a SciJava `File` parameter with no default ports to;
                  # measured as `macro` rows `m5`/`m6`, both `""`.
                  text="" if default_text is None else default_text,
                  columns=columns, drop_target=True,                 # :308-309
                  text_listener=self.text_value_changed)             # :297
        self.cells.append(tf)
        self.string_field.append(tf)
        self.default_strings.append(default_text)                    # :307
        self._save_label(tf, label)
        return tf

    @staticmethod
    def _browse_columns(default_path):
        """The width of a browse field, from the path — `:329-331` and `:362-363`.

        **One helper for two methods because ij1's two are character-identical.**
        `addDirectoryField`'s one-argument overload and `addFileField`'s differ in
        nothing but which three-argument method they call, so a second transcription
        of the clamp would be two places to keep a measured `[25, 60]` in. The sweep
        that says they agree is `docs/wayfinder/file-field-reference.tsv`'s `clamp`
        group: nineteen paths through both doors, and the `columns` column is equal on
        all nineteen while `text` differs on fifteen.

        The clamp matters more than it looks. The measured 444 px directory field is
        `7*60 + 24`, and it would have been 444 for any remembered path longer than
        sixty characters; a shorter one gives a narrower field and therefore a
        **narrower dialog**, because this one row sets column 1. So `586x435` is a
        fact about the team's stored path rather than about the dialog — the one
        measured number here that a different machine would legitimately contradict.
        """
        if default_path is None:                                     # :329, :362
            return 25
        return min(max(len(default_path), 25), 60)                   # :330-331

    def _reparent_into_browse_panel(self, tf, label, mode):
        """The reparent, `:336-352` and `:369-384` — identical but for one literal.

        The two-step ij1 does and PyFiji has to reproduce as one: `addStringField` has
        already added the label and the field, and this **moves the field into a
        `Panel`** beside a `Browse` button, copying the field's own constraints onto
        the panel (`:344-348`, `:381-382`). In AWT that is a real move — a `Component`
        has one parent — so the dialog's child list ends up `Label, Panel`, which is
        what every `case` in `docs/wayfinder/file-field-widgets.tsv` shows. Here it is
        a list edit.

        `mode` is the whole difference between the two callers, and it is not a
        cosmetic one: it picks which arm of `BrowseButtonListener.actionPerformed`
        runs (`:2038` against `:2050`), and those two arms disagree about more than
        which chooser appears — see `ui/generic_dialog._browse`. Measured rather than
        read off the source: the `listener` rows record the private field's value
        through reflection, `file` and `dir`, together with the fact that the listener
        holds the panel's *own* `TextField` and not some other one.

        `GraphicsEnvironment.isHeadless()` returns before the button in both
        (`:336-337`, `:369-370`). PyFiji has no headless mode — ADR 0002 makes Qt the
        only front end — so the branch is named rather than reproduced.

        Returns the **field**, not the panel it just built — which is why the name says
        `reparent` rather than `panel`. Both ij1 methods are `void`; PyFiji's return the
        `TextField` so a caller can read it back, and the field is the thing that moved.
        """
        button = Cell("Button", 0, 0, 1, WEST, (0, 0, 0, 0), text=BROWSE_LABEL,
                      browse=(label, mode))                    # :343, :375
        panel = Cell("Panel", gridx=tf.gridx, gridy=tf.gridy,
                     gridwidth=tf.gridwidth, anchor=tf.anchor, insets=tf.insets,
                     hgap=0, align=LEFT, children=[tf, button])
        self.cells[-1] = panel                                       # the reparent
        # `saveLabel(panel, label)` — the **panel**, after `addStringField` has already
        # saved one for the field. So `_save_label`'s uniquifier fires and the two keys
        # are `path` and `path_0`, which the `macro` rows record. `get_next_string`
        # reads the field's, so the panel's entry is inert and ij1 stores it anyway.
        self._save_label(panel, label)                               # :349-350, :383-384
        return tf

    def add_directory_field(self, label, default_path, columns=None):
        """addDirectoryField, GenericDialog.java:328-353 — both overloads.

        Four lines, three of them shared with `add_file_field`. **`IJ.addSeparator` is
        the one that is not** (`:335`), and it appends `File.separator` rather than `/`
        when the path already contains one — so on Windows a stored `C:\\x\\y` becomes
        `C:\\x\\y\\` and not `C:\\x\\y/`.
        """
        if columns is None:                                          # :328-332
            columns = self._browse_columns(default_path)
        default_path = add_separator(default_path)                   # :335
        tf = self.add_string_field(label, default_path, columns)
        return self._reparent_into_browse_panel(tf, label, "dir")    # :336-352

    def add_file_field(self, label, default_path, columns=None):
        """addFileField, GenericDialog.java:361-385 — both overloads.

        **The same four lines as `add_directory_field` with `IJ.addSeparator` gone**,
        and that absence is the whole behavioural difference: a path handed to a file
        field arrives in the field verbatim, where a directory field's gains a trailing
        separator. Fifteen of the `clamp` group's nineteen paths separate the two, and
        the four that do not are `null`, `""` and the two already ending in a
        separator — which is `IJ.addSeparator`'s own guard (`IJ.java:1916-1918`) rather
        than a coincidence.

        The field kind smFRETanalyzer needs: four `File` parameters across its three
        commands, all `style = "open"`, two of them naming an earlier stage's output.
        `docs/wayfinder/plugin-dialog.md` has the dialog those thirteen parameters
        build.

        **A null default is `""` in the field and `None` in `default_strings`**, which
        is not a distinction PyFiji invented: `new TextField(null, columns)` runs
        through `java.awt.TextComponent`'s constructor, which stores `""` for a null,
        while `defaultStrings.addElement(defaultText)` (`:305`) stores the null. A
        SciJava `File` parameter has no default, so null is the spelling a ported
        plugin actually passes — and `getNextString` reads the field, so it comes back
        `""`. Measured, `macro` rows `m5` and `m6`.
        """
        if columns is None:                                          # :361-365
            columns = self._browse_columns(default_path)
        # No `IJ.addSeparator` — `:368` goes straight to `addStringField` where
        # `:335` intervened. The only line of difference between the two methods.
        tf = self.add_string_field(label, default_path, columns)
        return self._reparent_into_browse_panel(tf, label, "file")   # :369-384

    def add_message(self, text, font=None, color=None):
        """addMessage, GenericDialog.java:779-816 — all three overloads.

        The only kind that sets **`fill = HORIZONTAL`** (`:805`) and the only one that
        puts its component in a font of its own. Both are why this method changed the
        layout rather than just adding a widget: `fill` makes a cell wider than its
        preferred size, and a `Label` in `IJ.font10` is 21 px tall where the dialog's
        own rows are 23.

        `fill` is restored to `NONE` on the way out (`:815`), which is what keeps it
        from leaking onto the next row — and is why a dialog with no message never
        sees a non-`NONE` fill at all.

        The default inset is `(10, 20, 0, 0)`, with a **0 top for empty text**
        (`:802`) — an `addMessage("")` is a spacer and gets no leading gap. Neither
        measured row uses either: `FolderOpener` calls `setInsets` before both.

        `MultiLineLabel` for text containing a newline (`:794-795`) is a named
        absence: it is a `Canvas` that measures its own lines, so its height is not
        the peer's, and no measured dialog has one.

        **The refusal for it is in `layout`, not here, and #167 is why.** It was here, and
        that made it a *build*-time refusal for a *geometry* absence — so a dialog ij1
        builds and disposes without ever packing it was refused for a height nobody asks
        for. Under macro options `show_dialog` returns at `:1509-1512`, before
        `_add_buttons` and before `layout`, and every one of the three
        `IJ.showMessageWithCancel` messages in ij1's own source has a newline in it. So the
        old placement refused all three on the arm where ij1 shows nothing at all. The
        component is still unbuilt and still named; what moved is where PyFiji notices.
        """
        if self.same_row:                                           # :797-799
            gridx = RELATIVE
            row_insets = self._insets_now
        else:                                                       # :800-802
            gridx = 0
            self._gridy += 1                                        # :801
            row_insets = self._insets(0 if text == "" else 10, 20, 0, 0)   # :802
        self._insets_now = row_insets
        self.same_row = False                                       # :799
        self.cells.append(Cell(
            "Label", gridx=gridx, gridy=self._gridy, gridwidth=REMAINDER,  # :804
            anchor=WEST, fill=HORIZONTAL,                              # :805-806
            insets=row_insets,
            text=text, font=font, color=color))
        # `theLabel = new Label(text)` at `:797`, which `getMessage` returns. Assigned on
        # every call, so a dialog with two messages can only reach its second — the
        # property `MaximumFinder:141-142` relies on.
        self.the_label = self.cells[-1]                              # :797
        return self.cells[-1]

    def add_checkbox_group(self, rows, columns, labels, default_values):
        """addCheckboxGroup, GenericDialog.java:632-689 — the two-argument overload.

        A `java.awt.Panel` under `GridLayout(rows, columns, 6, 0)` (`:635`) holding one
        `Checkbox` per label, added to the dialog spanning both columns with
        `insets = getInsets(10, 0, 0, 0)` (`:683-686`). Built for
        [#378](https://github.com/aseeber/PyFiji/issues/378)'s `Analyze ▸ Tools ▸ Scale
        Bar...`, whose six boxes are the only measured use of it in the rows this project
        shows.

        **The layout is a grid and not a flow**, which is why `Cell.grid` exists: every
        checkbox comes out as wide as the widest one, so `Horizontal` and `Vertical` get
        the same column width as `Serif Font` and `Overlay` beside them. `grid_panel_size`
        has the formula and the one term of AWT's that is dropped.

        **ij1 computes a column-major index and throws it away, and that is transcribed as
        this comment rather than as code.** `:655` is `int i2 = col*rows+row` and `:657`
        stores it in `index[i1]`; `index` is a local that nothing reads again, and the
        components go into the panel in `i1` order (`:678`, `:680`) — so the grid fills
        **across**, row by row, in the order the labels were given. The array is not inert
        decoration in one respect: `:656`'s `if (i2>=labels.length) break` tests the
        *column-major* index, so a grid with more cells than labels stops on a different
        cell than a row-major reading would predict. Unreachable from the one live caller,
        which passes a full 3x2 grid for six labels, and named because a partial grid would
        make it observable.

        `headings` is the five-argument overload's and no caller here passes one, so the
        `nRows = rows+1` branch and its bold 12px `SansSerif` labels (`:640-650`) are a
        named absence. So is the Linux arm at `:673-679`, which wraps each box in a
        `BorderLayout` panel — ADR 0001 pins Windows, where `:680`'s plain `panel.add(cb)`
        is the branch.

        An empty or `None` label is a spacer `Label("")` that consumes a default value and
        adds no checkbox (`:659-664`), so `getNextBoolean` does **not** see it. Transcribed,
        because `checkbox.addElement` is what `getNextBoolean` walks and a spacer never
        reaches it.
        """
        panel_children = []
        i1 = 0
        for row in range(rows):                                      # :653
            for col in range(columns):                               # :654
                i2 = col * rows + row                                # :655
                if i2 >= len(labels):                                # :656
                    break
                label = labels[i1]
                if label is None or label == "":                     # :659-664
                    panel_children.append(
                        Cell("Label", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                             insets=(0, 0, 0, 0), text=""))
                    i1 += 1
                    continue
                text = label.replace("_", " ") if "_" in label else label   # :665-666
                cb = Cell("Checkbox", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                          insets=(0, 0, 0, 0), text=text,
                          state=bool(default_values[i1]))            # :667-669
                cb.add_item_listener(self)                           # :670
                panel_children.append(cb)
                self.checkbox.append(cb)                             # :668
                self._save_label(cb, labels[i1])                     # :671-672
                i1 += 1
        self._gridy += 1                                             # :682
        row_insets = self._insets(10, 0, 0, 0)                       # :685
        self._insets_now = row_insets
        # `:687` — **one of the three `addToSameRow = false` statements that stand in a
        # method with no same-row arm at all.** A group always starts a row of its own, so
        # `addToSameRow()` in front of one is silently discarded rather than honoured;
        # `addRadioButtonGroup` (`:699`) and `addTextAreas` (`:856`) are the other two.
        self.same_row = False                                        # :687
        self.cells.append(Cell(
            "Panel", gridx=0, gridy=self._gridy, gridwidth=2, anchor=WEST,
            insets=row_insets,
            grid=(rows, columns, 6, 0),                              # :635
            children=panel_children))
        return self.cells[-1]

    def add_radio_button_group(self, label, items, rows, columns, default_item):
        """addRadioButtonGroup, GenericDialog.java:698-729.

        A `java.awt.Panel` under `GridLayout(rows, columns, 0, 0)` (`:702`) holding one
        `Checkbox` per item, all of them in one `CheckboxGroup` (`:703-708`) — which is
        what makes them *radio buttons* rather than checkboxes. AWT has no separate class:
        the third constructor argument is the group, and the Windows peer draws a round
        button for a `Checkbox` that has one. ADR 0002 maps the pair onto Qt's
        `QRadioButton` and `QButtonGroup`, and `ui/generic_dialog.py` is where that lands.
        Built for [#604](https://github.com/aseeber/PyFiji/issues/604)'s
        `Plugins ▸ Utilities ▸ Search...`, whose five-row group (`macros/Search.txt:27`) is
        the only use of it in the rows this project shows.

        **The gaps are `0,0` where `addCheckboxGroup`'s are `6,0`**, so the two grid panels
        this class builds are not the same panel with a different label list, and
        `Cell.grid` carries the pair rather than a constant.

        **THE LABEL ARM IS TWO ROWS AND NOT ONE.** `:713-721` is the whole of the
        difference between a named group and an anonymous one, and the named arm calls
        `addMessage(label)` (`:718`) — so a group with a label adds **two** cells to the
        dialog, a `Label` and then the `Panel`, with `setInsets(10, insets.left, 0)` in
        front of the first (`:717`) and `insets.top = 2`, `insets.left += 10` for the
        second (`:719-720`). The anonymous arm adds one cell and invents the macro key
        `rbg<n>` (`:714`) off the vector's *post-append* size, so the first anonymous group
        is `rbg1` and not `rbg0`.

        **`getInsets(5, 10, 0, 0)` is read before either arm** (`:712`) and therefore
        consumes a pending `setInsets` *once*, for the row the caller meant — which is why
        `macros/Search.txt:26`'s `Dialog.setInsets(2,20,0)` lands on the label's row and
        not on the panel's. Transcribed in ij1's order for that: reading it after the
        `addMessage` would give the panel the custom value and the label the default.

        An item's label is **not** underscore-expanded here, unlike `addCheckboxGroup`'s
        (`:665-666`) — so `Search.txt:25`'s plain items pass through and a radio item
        written with an underscore would keep it on screen. ij1's asymmetry, kept.
        """
        self.same_row = False                                        # :699
        panel_children = []
        for item in items:                                           # :704-708
            cb = Cell("RadioButton", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                      insets=(0, 0, 0, 0), text=item,
                      state=item == default_item)                    # :705
            cb.add_item_listener(self)                               # :706
            panel_children.append(cb)
        panel = Cell("Panel", gridx=0, gridy=0, gridwidth=REMAINDER,  # :722-723
                     anchor=WEST,                                    # :724
                     insets=(0, 0, 0, 0),
                     grid=(rows, columns, 0, 0),                     # :702
                     children=panel_children)
        self.radio_button_groups.append(panel)                       # :711
        top, left, _bottom, _right = self._insets(5, 10, 0, 0)       # :712
        if label is None or label == "":                             # :713-715
            label = f"rbg{len(self.radio_button_groups)}"            # :714
            top += 5                                                 # :715
        else:
            self.set_insets(10, left, 0)                             # :717
            self.add_message(label)                                  # :718
            top = 2                                                  # :719
            left += 10                                               # :720
        self._gridy += 1                                             # :722
        panel.gridy = self._gridy
        panel.insets = (top, left, 0, 0)                             # :725
        self._insets_now = panel.insets
        self.cells.append(panel)                                     # :726
        self._save_label(panel, label)                               # :727-728
        return panel

    @staticmethod
    def _selected_radio(panel):
        """`CheckboxGroup.getSelectedCheckbox` — the one `Cell` whose `state` is set.

        Not an ij1 method: AWT's group holds the invariant itself, and this port's group
        is a `Panel` of independent `Cell`s, so the invariant has to be read. Answers
        `None` for a group with nothing selected, which `addRadioButtonGroup` produces
        whenever `defaultItem` matches no item — `getNextRadioButton` turns that into the
        literal `"null"` exactly as ij1 does.
        """
        for cb in panel.children:
            if cb.state:
                return cb
        return None

    def set_ok_label(self, label):
        """setOKLabel, GenericDialog.java:1101-1103 — `okay.setLabel(label)`, and that is all.

        **One statement, and the surprise is that it works at all before `showDialog`.**
        ij1's OK button is constructed in the *constructor* (`:109`, `new Button("  OK  ")`)
        and only *added* to the button row at `:1534`/`:1543`, so a caller may relabel it at
        any point after `new GenericDialog(...)`. Every one of ij1's callers does exactly
        that — `BatchConverter.java:111` and `BatchProcessor.java:136` both call it as the
        last statement before `showDialog()` — and a port that built the button lazily would
        have had to choose between an `AttributeError` and a silent no-op.

        `self.ok_label` is the field that carries it to `_add_buttons`' `:1533-1538`, which is
        where `enable_yes_no_cancel` already writes it one method down (`:1140`). So this is
        that method's first statement without its other two, and it is written separately
        rather than shared because ij1 writes it separately: the two are reached by different
        callers for different reasons and folding them would make the three-button dialog
        look like a relabelled two-button one.

        `setHelpLabel` (`:1111-1113`) is the same statement on the Help button and is **not**
        built yet: no caller in this tree reaches it, and `GenericDialog`'s own rule is that
        a widget method lands when a row needs it.
        """
        self.ok_label = label                                        # :1102

    def set_cancel_label(self, label):
        """setCancelLabel, GenericDialog.java:1106-1108 — `cancel.setLabel(label)`."""
        self.cancel_label = label                                    # :1107

    def enable_yes_no_cancel(self, yes_label=" Yes ", no_label=" No "):
        """enableYesNoCancel, GenericDialog.java:1121-1145 — **both overloads.**

            okay.setLabel(yesLabel);
            if (no != null) no.setLabel(noLabel);
            else if (noLabel!=null) no = new Button(noLabel);

        It relabels OK and adds a third button between OK and Cancel, so the dialog has
        **three** answers rather than two: `wasOKed()` for the yes button, `wasCanceled()`
        for cancel, and *neither* for the no button — which is the state
        `ij.plugin.ScaleBar.run:63-70` reads as *"remove the scale bar"*, and the reason
        that row cannot be driven by a boolean.

        `_add_buttons` was a named absence for this until
        [#378](https://github.com/aseeber/PyFiji/issues/378) — *"no measured dialog has
        one, and it would sit between OK and Cancel"* — and the position is ij1's own
        (`:1533-1538`) rather than a guess: the Windows arm is OK, No, Cancel, Help.

        The `no != null` arm relabels an existing button rather than adding a second, so
        calling this twice leaves three buttons and not four. Transcribed, because the
        second call is what a plugin does when it rebuilds its dialog.
        """
        self.ok_label = yes_label                                    # :1140
        if no_label is not None:                                     # :1143
            self.no_label = no_label                                 # :1142, :1144

    def add_checkbox(self, label, default_value):
        """addCheckbox, GenericDialog.java:534-570.

        `gridwidth = 2` and `anchor = WEST` (`:557-558`), so it starts at column 0 and
        spans the pair — which means a checkbox never widens either column, and the
        measured 149 px `Sort names numerically` sits inside a 550 px client without
        affecting it. Its insets carry a **left of 20** (`:553-555`), which is the
        indent the three measured rows show at x=38.

        ~~*"`c.insets.left = 0` afterwards (`:562`) mutates the shared constraints for
        the next `add*`. Every `add*` here assigns `c.insets` wholesale in its own
        not-same-row branch, so the write is only observable through `addToSameRow`,
        which PyFiji does not have — named rather than reproduced."*~~ —
        [#525](https://github.com/aseeber/PyFiji/issues/525) built `addToSameRow` and
        so had to reproduce it, and in doing so found the line number wrong: it is
        `:566`, three statements below the `add(cb, c)` the old sentence put it beside.
        The reading was right and is now live — `_insets_now` carries the left of 0
        forward, and the only readers are the same-row arms of the five `add*` methods
        that have one.
        """
        text = label.replace("_", " ") if "_" in label else label    # :544-546
        if self.same_row:                                            # :546-549
            gridx = RELATIVE
            t, _l, b, r = self._insets_now
            row_insets = (t, 10, b, r)                               # :548
        else:                                                        # :550-556
            gridx = 0
            self._gridy += 1                                         # :551
            row_insets = (self._insets(15, 20, 0, 0) if not self.checkbox  # :552-555
                          else self._insets(0, 20, 0, 0))
        # `c.insets.left = 0` at `:566` — ij1 mutates the shared constraints *after*
        # adding the checkbox, so the next row inherits a left of 0 whichever arm ran.
        self._insets_now = (row_insets[0], 0, row_insets[2], row_insets[3])   # :566
        self.same_row = False                                        # :549
        cb = Cell("Checkbox", gridx=gridx, gridy=self._gridy, gridwidth=2,
                  anchor=WEST, insets=row_insets,
                  text=text, state=bool(default_value))
        cb.add_item_listener(self)                                   # :563
        self.cells.append(cb)
        self.checkbox.append(cb)
        self._save_label(cb, label)
        return cb

    def add_preview_checkbox(self, pfr, label=None):
        """addPreviewCheckbox, GenericDialog.java:590-612 — **both overloads, and they
        differ by more than the label.**

        The one-argument form declines to add a checkbox at all when the current image is
        a `CompositeImage` in `COMPOSITE` mode (`:592-594`); the two-argument form does
        not, and its javadoc says so explicitly. So a filter that wants a preview on a
        composite has to name its own label — which is what `MaximumFinder` does
        (`"Preview point selection"`), and what makes that row's checkbox appear on the
        five `File ▸ Open Samples` composites #52 built.

        Two things both forms share. **The checkbox is always off** (`:597`, `:611`) — the
        javadoc calls that out, and it is why a click never previews until asked. And it
        goes in through the *private* three-argument `addCheckbox` with `isPreview=true`
        (`:542`), whose one difference is that it is **not recorded**: `saveLabel` is
        skipped, so the preview state never reaches a macro. PyFiji builds the label table
        unconditionally elsewhere (this module's absence list says why), so here the skip
        is real rather than inherited — a recorded preview checkbox would put
        `preview=` into a macro that ij1 never writes.

        `pfr` is stored and used in exactly one place: `show_dialog` hands the dialog to it
        so the runner can listen (`:1513-1514`). `None` is ij1's own "no automatic
        preview" argument.
        """
        if self.preview_checkbox is not None:                        # :591, :607
            return None
        if label is None:
            # `:592-594`. `imp.is_composite()` and the mode are the ImagePlus's; a dialog
            # built with no current image passes straight through, as ij1's `imp!=null`
            # does.
            from pyfiji.ij1 import composite_image
            from pyfiji.ij1.window_manager import WindowManager

            imp = WindowManager.current_image
            if (imp is not None and imp.composite
                    and imp.display_mode == composite_image.COMPOSITE):
                return None
        else:
            self.preview_label = label                               # :609
        self.pfr = pfr                                               # :596, :610
        cb = self.add_checkbox(self.preview_label, False)             # :597, :611
        self.preview_checkbox = cb                                   # :569
        # `:568`'s `if (!isPreview && (Recorder.record || macro)) saveLabel(...)` — the
        # preview checkbox is the one component `addCheckbox` does **not** label, so the
        # entry `add_checkbox` just made is taken back out again.
        self.labels.pop(id(cb), None)
        return cb

    def get_preview_checkbox(self):
        """getPreviewCheckbox, GenericDialog.java:1655-1657 — `None` when there is none."""
        return self.preview_checkbox

    def is_preview_active(self):
        """isPreviewActive, GenericDialog.java:1660-1662 — there is one **and it is on**.

        `MaximumFinder.dialogItemChanged` reads it to decide whether to clear its
        *"nnn Maxima"* message (`:184-185`), which is the only PyFiji caller so far. Note
        the name is a lie ij1 tells twice: the javadoc says *"and it is enabled"* where the
        body reads `getState()`, and enabled and checked are different things.
        """
        return self.preview_checkbox is not None and self.preview_checkbox.state

    def preview_running(self, is_running):
        """previewRunning, GenericDialog.java:1676-1681 — the label becomes `"wait..."`.

        The whole of the optical feedback a preview gives: `PlugInFilterRunner` calls this
        with `True` before processing and `False` after, and the checkbox's *text* swaps
        between the filter's label and the constant. Reproduced because the label is what a
        screenshot of a previewing dialog shows; the `repaint()` beside it is a macOS 10.4
        refresh workaround and ADR 0001 pins the Windows arm.
        """
        if self.preview_checkbox is not None:                        # :1677
            self.preview_checkbox.text = (PREVIEW_RUNNING if is_running
                                          else self.preview_label)   # :1678

    #: ~~`SAME_ROW_ABSENT` stood here from
    #: [#314](https://github.com/aseeber/PyFiji/issues/314) to
    #: [#525](https://github.com/aseeber/PyFiji/issues/525)~~, spelled once so that
    #: `roi_enlarger.MENU_GAPS` and `image_properties.MENU_GAPS` could take it by reference
    #: rather than copy it. Both are `MENU_ROWS` now and the constant is deleted rather than
    #: kept struck, because `tests/test_command_registry.py`'s dead-vocabulary rule reads
    #: **live** refusal sentences and a constant nothing raises is exactly what it is for.
    #:
    #: One thing it recorded outlives it and is kept here: that comment said *"a refusal's
    #: sentence may not quote another refusal's name"*, because a first draft of the sentence
    #: named the neighbouring layout mechanism in that mechanism's own words and
    #: `mechanism_named` then matched the neighbour first and filed this row under it. The
    #: rule still binds `TEXT_AREAS_ABSENT` and `SLIDER_ABSENT` below, which is why each of
    #: them *describes* the `java.awt.Panel` it nests in rather than naming it.

    def add_panel(self, panel, constraints=None, panel_insets=None):
        """addPanel, GenericDialog.java:1035-1054 — **both overloads, built since #553.**

            public void addPanel(Panel panel) {
                addPanel(panel, GridBagConstraints.WEST,
                    addToSameRow ? c.insets : getInsets(5,0,0,0));
            }

            public void addPanel(Panel panel, int constraints, Insets insets) {
                if (addToSameRow) {
                    c.gridx = GridBagConstraints.RELATIVE;
                    addToSameRow = false;
                } else {
                    c.gridx = 0; c.gridy++;
                }
                c.gridwidth = 2;
                c.anchor = constraints;
                c.insets = insets;
                add(panel, c);
            }

        Nine statements, and that is the whole method. `ij1/batch_converter.py` has said
        since [#340](https://github.com/aseeber/PyFiji/issues/340) that what was missing
        was *"the seam that would let a **caller** put one there"* — `new_panel` and
        `new_button` above are that seam and `Cell.action` is the load-bearing half of it.

        THE THING ABOVE THE ARGUMENT, WHICH IS WHY THIS DOES NOT FREE FOUR LABELS
        ========================================================================
        A `Panel` is not what a caller hands over. `grep -rn "[.]addPanel(" ij/` outside
        this class answers with **twelve** live call sites in **nine** classes (a
        thirteenth is commented out at `RoiManager.java:1921`), and six of the nine hand
        over a `java.awt.Panel` of `Button`s: `ScaleDialog`, `BatchConverter`,
        `BatchProcessor`, `Calibrator`, `Convolver` and `ResultsTableMacros`. **Every one
        of those six attaches a listener to each button in the statement after its
        constructor** (`ScaleDialog.java:127`, `BatchConverter.java:128`/`:136`,
        `BatchProcessor.java:278`/`:287`/`:298`/`:301`/`:304`, `Calibrator.java:126`/`:129`,
        `Convolver.java:184`/`:187`, `ResultsTableMacros.java:60`/`:63`/`:66`/`:69`), so
        the argument is a picture **plus** a method of the caller — and the four labels
        filed under this mechanism split on whether *that* method has a door here, not on
        whether this one does. `Set Scale...` runs; the
        three batch labels re-file on `ij.io.DirectoryChooser`, which is what both of their
        buttons open. #553's write-up is the account.

        TWO OVERLOADS, ONE PYTHON NAME, AND THE ARGUMENT THAT DECIDES IT IS `None`
        =========================================================================
        `constraints` and `panel_insets` are both-or-neither: ij1 has no one-and-a-half
        overload and a caller that supplied one would be asking this method to guess the
        other. The one-argument form's insets are evaluated **in the caller's frame**,
        before the two-argument form clears `addToSameRow` — so `getInsets(5,0,0,0)` is
        reached with `customInsets` still as the caller left it, and the branch below is
        written at the top for that reason rather than folded into the body.

        `Convolver.showDialog:80-83` is the one live reader of that ordering:
        `setInsets(5,20,0)` there is consumed by `addTextAreas` at `:81`, so the
        `addPanel` two lines later finds the flag already cleared and takes the literal
        `(5, 0, 0, 0)`. `Calibrator.java:100` is the same shape with nothing to consume
        the flag. Neither row reaches here yet.

        **`gridwidth` is the literal `2` and not `REMAINDER`**, which is the one place this
        method differs from `addTextAreas` and from `addMessage`: a panel added to a
        dialog that has called `addToSameRow` somewhere gets two columns of a wider grid
        rather than the rest of the row. Nothing measured reaches that combination —
        `ScaleDialog` never calls `addToSameRow` — and it is transcribed as ij1 writes it
        because the two spellings agree at two columns and nowhere else.

        **No `addToSameRow` caller reaches the first arm either.** It is written because
        its two statements are not a reordering of the second arm's three: it leaves
        `gridy` alone *and* inherits `c.insets` through the one-argument overload, so a
        reader who transcribed only the live arm would have had to re-derive that the
        inheritance and the row are one decision.

        `addImage` (`:1056-1065`) is this method's one caller inside `GenericDialog` and
        records an `ImagePanel` cell without requiring AWT.
        """
        if constraints is None and panel_insets is None:         # :1036-1038
            constraints = WEST
            panel_insets = (self._insets_now if self.same_row
                            else self._insets(5, 0, 0, 0))
        elif constraints is None or panel_insets is None:
            raise TypeError(
                "GenericDialog.addPanel takes a Panel, or a Panel with both a constraint "
                "and an Insets (GenericDialog.java:1036, :1043); ij1 has no overload "
                "between the two")
        if self.same_row:                                        # :1044-1046
            panel.gridx = RELATIVE                               # :1045
            self.same_row = False                                # :1046
        else:                                                    # :1047-1049
            panel.gridx = 0                                      # :1048
            self._gridy += 1                                     # :1048
        panel.gridy = self._gridy
        panel.gridwidth = 2                                      # :1050
        panel.anchor = constraints                               # :1051
        panel.insets = panel_insets                              # :1052
        self._insets_now = panel_insets
        self.cells.append(panel)                                 # :1053
        return panel

    def add_image(self, image):
        """`addImage(ImagePlus)`, `GenericDialog.java:1057-1065`."""
        if image is None:                                        # :1058
            return None                                          # :1059
        title = getattr(image, "title", None)
        if title is None:
            title = str(image)
        width = getattr(image, "width", 0)
        height = getattr(image, "height", 0)
        panel = Cell("ImagePanel", gridx=0, gridy=0, gridwidth=2,
                     anchor=WEST, insets=(0, 0, 0, 0),
                     text=title, columns=width, rows=height)     # :1060
        self.add_panel(panel)                                    # :1061
        self.image_panels.append(panel)                          # :1062-1064
        return panel

    def add_to_same_row(self):
        """addToSameRow, GenericDialog.java:1095-1098 — two booleans, **built since #525.**

            public void addToSameRow() {
                addToSameRow = true;
                addToSameRowCalled = true;
            }

        ~~*"A refusal, not a stub. A no-op would be the wrong stub and that is the whole
        reason for the raise: the flags decide geometry, not behaviour, and nothing in this
        repository could say the picture was wrong — `docs/wayfinder/awt-peer-metrics.tsv`
        sizes components and `arrange_grid` places them, and neither has ever seen a dialog
        with two components on one row."*~~ —
        [#525](https://github.com/aseeber/PyFiji/issues/525). The argument was right about
        what a *no-op* would have been and it priced the alternative wrong: the arms are not
        an unmeasured layout, they are ten statements of `GridBagConstraints` arithmetic in
        this very class, and the only thing `arrange_grid` was missing is that it counted
        its columns with a constant. Both halves are now transcribed and the three rows the
        peers really do gate — `addSlider`, `addTextAreas`, `addPanel` — are untouched by
        this, which is what separates a *geometry* this module can compute from a *peer*
        only the desktop can measure.

        **The first flag is one-shot and the second is never cleared**, which is the whole
        difference between them. Five `add*` methods have a same-row arm and each clears
        `addToSameRow` inside it (`:177`, `:276`, `:549`, `:744`, `:799`, plus `:938` and
        `:1046` in the two that still refuse); three with no such arm clear it anyway
        (`:687`, `:699`, `:856`), and `showDialog` clears it at `:1508` before either
        branch. `addToSameRowCalled` is written here and read once, at `:1551`, where it
        gives the button row `gridwidth = REMAINDER` instead of 2 — so a dialog that called
        this **once, anywhere** has a different button row for the rest of its life, and
        that is why the two flags are two fields here rather than one.
        """
        self.same_row = True                                         # :1096
        self.same_row_called = True                                  # :1097

    # ~~`TEXT_AREAS_ABSENT`~~ — **struck by [#562](https://github.com/aseeber/PyFiji/issues/562),
    # which built the method.** The sentence is kept because it is the one four labels were
    # filed under and because it was rewritten **three times for the same rule**:
    #
    #     "ij.gui.GenericDialog.addTextAreas (GenericDialog.java:828-858), the two-column
    #      text editor Analyze > Calibrate... fills with measured means and known standards.
    #      Its java.awt.TextArea peer is measured since #545 and the nested container is
    #      placeable since #545, so what is left is the twenty statements themselves and
    #      getNextText (:1476-1490), which reads the two back and is the same absence from
    #      the other end. Building them would move no row: both labels on this sentence go
    #      on two statements later to a pair of Buttons whose own listeners are absent too
    #      (Calibrator.java:126 and :129, Convolver.java:184 and :187), so the picture would
    #      be complete and the click would stop two methods along either way"
    #
    # **Its last clause is what the landing refutes, and in the direction nobody priced.**
    # *Building them would move no row* was true of this method alone, and the ticket that
    # paid it paid the buttons too — so one row moved, and the clause turns out to have been
    # a statement about a **ticket's boundary** rather than about a mechanism. #549's rule
    # says a refusal whose stated obstacle has been removed is a false red and the cure is to
    # state the obstacle that is left; this sentence obeyed it twice (#545 took the peer,
    # #553 took the panel) and the third obstacle it named was *another method one ticket
    # away*, which is the one kind a refusal cannot outlive.
    #
    # The four labels went four ways and no two for the same reason, which is what an entry
    # ranked by label count can never say about itself: `Convolve...` **runs**;
    # `Calibrate...` re-files onto `ImagePlus.setGlobalCalibration`, an ADR 0007 §7
    # relocation nobody has built; and `Macro... ` and `Virtual Stack...` re-file onto
    # `ij.macro.Interpreter`, because `BatchProcessor.addButtons` (`:293-307`) binds a
    # *Test* button whose listener runs the batch. Read the split off
    # `command_survey --pane mechanism`, never off this comment.

    #: `java.awt.TextArea.SCROLLBARS_*` — the four constants `:831-839` chooses between, in
    #: `java.awt.TextArea`'s own numbering.
    #:
    #: **Three of the four are dead in ij1's own tree, and that is a grep rather than a
    #: reading**: `grep -rn SCROLLBARS ij/` answers with `GenericDialog.java`'s own three
    #: lines and with two `new TextArea(...)` constructions that do not go through this
    #: method at all (`Fitter.java:68`, `Recorder.java:89`). So **no caller of
    #: `addTextAreas` anywhere in ImageJ passes a suffix** and `:832-839` has never run.
    #: Transcribed anyway because the suffix is stripped *off the content* — a layout
    #: request smuggled through a text argument — so a transcription that skipped the two
    #: branches would put fifteen or twenty-four stray characters into a kernel.
    SCROLLBARS_BOTH = 0
    SCROLLBARS_VERTICAL_ONLY = 1
    SCROLLBARS_HORIZONTAL_ONLY = 2
    SCROLLBARS_NONE = 3

    def add_text_areas(self, text1, text2, rows, columns):
        """addTextAreas, GenericDialog.java:828-858 — **built since #562.**

            if (textArea1!=null) return;
            Panel panel = new Panel();
            int scrollbars = TextArea.SCROLLBARS_NONE;
            if (text1!=null && text1.endsWith("SCROLLBARS_BOTH")) { ... }
            if (text1!=null && text1.endsWith("SCROLLBARS_VERTICAL_ONLY")) { ... }
            Font font = new Font("SansSerif", Font.PLAIN, (int)(14*Prefs.getGuiScale()));
            textArea1 = new TextArea(text1,rows,columns,scrollbars);
            if (IJ.isLinux()) textArea1.setBackground(Color.white);
            textArea1.setFont(font);
            textArea1.addTextListener(this);
            panel.add(textArea1);
            if (text2!=null) { ... the same three for textArea2, with no listener ... }
            c.gridx = 0; c.gridy++;
            c.gridwidth = GridBagConstraints.REMAINDER;
            c.anchor = GridBagConstraints.WEST;
            c.insets = getInsets(15, 20, 0, 0);
            addToSameRow = false;
            add(panel, c);

        **THE TWO AREAS ARE NOT SYMMETRIC AND ONE STATEMENT IS THE WHOLE OF IT.** `:844`
        attaches a `TextListener` to the first and `:847-850` attaches none to the second, so
        typing in the left column of `Calibrate...` notifies the dialog's listeners and
        typing in the right column notifies nobody. Nothing in this port delivers a text
        event — `notify_listeners` is transcribed and no widget in `ui/` calls it, which
        `ij1/scale_dialog.apply_scale` declares from the other end — so the asymmetry costs
        nothing here **today**, and it is recorded because a later ticket that wires text
        events has to wire exactly one of these two.

        **`:829`'s guard makes a second call a silent no-op**, not an error and not a second
        pair. `Calibrator.showDialog:98`, `Convolver.showDialog:81` and
        `BatchProcessor.showDialog:134` are the three reachable call sites in this tree and
        each calls once, so the guard is ij1's rule rather than a value anything here can
        tell from `pass`.

        **`c.gridwidth = REMAINDER` and not `addPanel`'s literal `2`**, which is the one
        place this method and the one two screens up disagree — they agree at two columns
        and nowhere else, and `add_panel`'s docstring is where the pair is read together.

        **The panel is a bare `new Panel()` and therefore `FlowLayout(CENTER, 5, 5)`**, the
        one container this class builds with a non-zero `vgap`, and #545 measured all three
        shapes of it: `docs/wayfinder/awt-peer-metrics.tsv:274-276` is `142 x 350` for one
        `TextArea(20,14)`, `279 x 350` for two and `270 x 190` for `Convolver`'s
        `TextArea(10,30)` — which is `panel_size` at `hgap=vgap=5` over `text_area_size`'s
        `132 x 340` and `260 x 180`, the gap at both ends on both axes.

        `Prefs.getGuiScale()` is `1.0` under ADR 0011's install, so `:840`'s font is
        `SansSerif 14` and `TEXT_AREA_FONT` is that pair. `IJ.isLinux()`'s white background
        (`:842`, `:848`) is not taken on ADR 0001's platform.
        """
        if self.text_area1 is not None:                              # :829
            return None                                              # :829
        # `:831-839`. The suffix is stripped **before** the text reaches the widget, and the
        # flag it sets decides nothing this port can draw: the peer sweep moved the setting
        # through all four values and answered `132 x 340` every time
        # (`awt-peer-metrics.tsv:250-252` against `:242`). So the local below is read once,
        # by the refusal that keeps an unreachable request from being drawn as the
        # reachable one.
        scrollbars = self.SCROLLBARS_NONE                            # :831
        if text1 is not None and text1.endswith("SCROLLBARS_BOTH"):  # :832
            scrollbars = self.SCROLLBARS_BOTH                        # :833
            text1 = text1[:-15]                                      # :834
        if text1 is not None and text1.endswith("SCROLLBARS_VERTICAL_ONLY"):   # :836
            scrollbars = self.SCROLLBARS_VERTICAL_ONLY               # :837
            text1 = text1[:-24]                                      # :838
        self.text_area1 = Cell(                                      # :841
            "TextArea", gridx=0, gridy=0, gridwidth=1, anchor=WEST, insets=(0, 0, 0, 0),
            text="" if text1 is None else text1, rows=rows, columns=columns,
            font=TEXT_AREA_FONT, scrollbars=scrollbars,
            text_listener=self.text_value_changed)                   # :840, :843, :844
        children = [self.text_area1]                                 # :845
        if text2 is not None:                                        # :846
            self.text_area2 = Cell(                                  # :847
                "TextArea", gridx=0, gridy=0, gridwidth=1, anchor=WEST, insets=(0, 0, 0, 0),
                text=text2, rows=rows, columns=columns, font=TEXT_AREA_FONT,
                scrollbars=scrollbars)                               # no listener (:847-850)
            children.append(self.text_area2)                         # :850
        self._gridy += 1                                             # :852
        panel = Cell("Panel", gridx=0, gridy=self._gridy,            # :852
                     gridwidth=REMAINDER,                            # :853
                     anchor=WEST,                                    # :854
                     insets=self._insets(15, 20, 0, 0),              # :855
                     children=children, align=CENTER,
                     hgap=PLAIN_PANEL_GAP, vgap=PLAIN_PANEL_GAP)     # :830
        self._insets_now = panel.insets
        self.same_row = False                                        # :856
        self.cells.append(panel)                                     # :857
        return panel

    #: What `add_slider` refuses with, spelled once so the rows that wait on it cannot drift
    #: from the method. `tools/command_survey.py`'s `MECHANISM_NAMES` matches on `addSlider`,
    #: and [#307](https://github.com/aseeber/PyFiji/issues/307) declared that entry with
    #: `Process ▸ Math ▸ Gamma...` behind it; `Image ▸ Transform ▸ Rotate... ` came next
    #: ([#431](https://github.com/aseeber/PyFiji/issues/431)) and
    #: `Image ▸ Transform ▸ Translate...` after it
    #: ([#447](https://github.com/aseeber/PyFiji/issues/447)) and
    #: `Process ▸ FFT ▸ Make Circular Selection...` after that
    #: ([#355](https://github.com/aseeber/PyFiji/issues/355)).
    #:
    #: **#355 is the first of them whose row has already changed the image when it gets
    #: here.** The other three reach `addSlider` having read statics and built a dialog
    #: object; `CircularRoiMaker.showDialog:36` is an unguarded `drawRoi()` one statement
    #: above the call, so ij1 has replaced the selection before it asks for the widget. A
    #: sentence that says *PyFiji has no scrollbar* is still the right refusal — but it is
    #: the first time the refusal is also a **smaller** effect than ij1's, rather than the
    #: same effect stopped earlier.
    #:
    #: **The mechanism's labels and this sentence's labels are two different counts, and #431
    #: read the smaller one as if it were the larger.** That comment said *"Rotate... is the
    #: second label"*; the queue said three, because `Process ▸ Noise ▸ Remove Outliers...`
    #: names `addSlider` in a sentence of its own. #447 found it by asserting the membership
    #: rather than the ordinal. #355 added the **third** label to *this* sentence and the
    #: **fifth** to the mechanism, over three sentences — read both off
    #: `command_survey --pane mechanism` and `MECHANISM_GAPS`, never off this comment, and
    #: state which of the two any number you write is. This comment said *"four labels over
    #: two sentences"* before #355 measured it and found four over **three**, so the pair
    #: has now been wrong about the smaller number twice in a row.
    #:
    #: ~~`SLIDER_ABSENT`~~ — **struck by [#545](https://github.com/aseeber/PyFiji/issues/545),
    #: which built the method.** The sentence it carried is kept here because it is the one
    #: this project's queue was shaped around for 238 tickets and because **one of its two
    #: clauses was a fact and the other was a line of work**:
    #:
    #:     "It is a java.awt.Scrollbar PyFiji has no peer metric for -- docs/wayfinder/
    #:      awt-peer-metrics.tsv has rows for Button, Checkbox, Choice, Label, Panel and
    #:      TextField and has never held a seventh -- laid out beside its field inside a
    #:      nested container at :1002-1016 with ipadx 85 and its own GridBagLayout, which
    #:      arrange_grid has no cell kind for."
    #:
    #: Both halves were true and **neither was an obstacle in the sense the sentence
    #: implied**. The peer was one `jjs` run nobody had made, and it came back `50 x 17`
    #: under every value, range and font size the sweep could think of — a Windows system
    #: metric, so the hardest-sounding half of the refusal was a *constant*. The nested
    #: container was not a new layout engine either: `arrange_grid` already does what a
    #: `GridBagLayout` does, so the cell kind is **that same function called on the
    #: children**, and the only term genuinely missing from it was `ipadx`, one addition
    #: at one line. `Cell.bag`'s own comment is where that is written down.
    #:
    #: **What the refusal priced correctly was the measurement and not the code.** The
    #: method below is 40 statements; the thing that had actually been missing since #307
    #: was a row in a table. `add_to_same_row`'s tombstone three screens up records the
    #: opposite error — a refusal that priced a *geometry* as unmeasurable when it was ten
    #: statements of this file's own arithmetic — and the pair of them is the clearest
    #: statement this module can make about which absences are expensive: **an absent
    #: measurement is, an absent transcription is not, and a sentence naming both does not
    #: tell you which one it is gated on.**
    #:
    #: The labels it accumulated, in the order they arrived: `Process ▸ Math ▸ Gamma...`
    #: ([#307](https://github.com/aseeber/PyFiji/issues/307), which declared the entry),
    #: `Process ▸ Noise ▸ Remove Outliers...` (whose sentence is `rank_filters`' own),
    #: `Image ▸ Transform ▸ Rotate... ` ([#431](https://github.com/aseeber/PyFiji/issues/431)),
    #: `Image ▸ Transform ▸ Translate...` ([#447](https://github.com/aseeber/PyFiji/issues/447))
    #: and `Process ▸ FFT ▸ Make Circular Selection...`
    #: ([#355](https://github.com/aseeber/PyFiji/issues/355)).
    #:
    #: **#431 and #355 each miscounted them, in the same direction, and the reason outlives
    #: the constant**: the *sentence*'s labels and the *mechanism*'s labels are two different
    #: counts, because `Remove Outliers...` names `addSlider` in a sentence of
    #: `rank_filters`' own. Read both off `command_survey --pane mechanism`, never off a
    #: comment — which is exactly what this comment is, and is why no number in it is new.

    def add_slider(self, label, min_value, max_value, default_value, step_size=None):
        """addSlider, GenericDialog.java:869-1027 — **built, and three overloads deep.**

        `:869` is the four-argument public form, `:887` the one with a step, and `:922` the
        six-argument private one both funnel into. `Rotator.showDialog:149` calls the second
        (`gd.addSlider("Angle:", -90, 90, angle, 0.1)`) and `ImageMath.getGammaValue:167`
        calls it too (`0.0, 5.0, value, 0.02`); `CircularRoiMaker.showDialog:38` is the one
        caller in this tree that reaches `:869`, whose own rule — *floating point if the span
        is `<=5.0` and something is not an integer* — `slider_parameters` transcribes.

        The two public overloads are `slider_parameters`, the field's width is
        `slider_columns`, and **this method is what is left**: two `Cell`s, a nested
        `Panel`, and the five `Vector`s `getNextNumber` reads back.

        WHAT THE WIDGETS COST, NOW THAT THEY ARE MEASURED
        =================================================
        A horizontal `java.awt.Scrollbar` is `50 x 17` and depends on nothing —
        `scrollbar_size`. Inside the panel it lays out **135** px wide, because `:1006`
        sets `ipadx = 85` and `GridBagLayout` adds that to the component's own width;
        `arrange_grid` grew the term for it and `Cell.ipadx` is the field.

        The panel itself is a third kind of container for this module (`Cell.bag`), and it
        is the cheapest of the three: a `GridBagLayout` is parameterised entirely by its
        children's constraints, so the cell kind is `arrange_grid` recursing. Every number
        it produces is graded against the peer — `docs/wayfinder/awt-peer-metrics.tsv`'s
        `SliderPanel` rows are `panel.doLayout()`'s own answer for all five live callers
        and for a six-wide column sweep, and `tests/test_generic_dialog.py` reads them.

        THE SAME-ROW ARM IS TRANSCRIBED AND NOTHING REACHES IT
        =====================================================
        `:936-943` is the pair of arms every `add*` here has, and this one's is the only
        thing in the method that no caller in ij1's tree exercises: all five pass through
        `:940-942`. It is written because the arms differ in more than a `gridx` —
        `c.insets.bottom += 3` in the same-row arm and `c.insets = getInsets(0,0,3,0)` in
        the other, and then `:1014` takes **3 back off** for the panel, so the panel's
        bottom inset is the inherited one in the first arm and `0` in the second. A reader
        who transcribed only the reachable arm would have had to re-derive that.

        `IJ.recording() || macro` at `:1017` gates `saveLabel`, which is `_save_label`
        here; ij1 calls it conditionally and this calls it always, for the reason
        `add_numeric_field` does — the recorder is not built, so the macro half is the
        only live reader and it wants the label either way.
        """
        min_value, max_value, default_value, scale, digits, default_string = (
            slider_parameters(label, min_value, max_value, default_value, step_size))
        columns = slider_columns(min_value, max_value, digits)       # :924-932, :983-985

        text = label.replace("_", " ") if "_" in label else label    # :930-932
        field_label = self._make_label(text)                         # :933

        if self.same_row:                                            # :935-938
            label_gridx = RELATIVE                                   # :936
            t, l, b, r = self._insets_now
            label_insets = (t, l, b + 3, r)                          # :937
            self.same_row = False                                    # :938
        else:                                                        # :939-942
            label_gridx = 0                                          # :940
            self._gridy += 1                                         # :940
            label_insets = self._insets(0, 0, 3, 0)                  # :941
        self._insets_now = label_insets
        self.cells.append(Cell(                                      # :943-945
            "Label", gridx=label_gridx, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=label_insets, text=field_label))

        # `new Scrollbar(HORIZONTAL, (int)defaultValue, 1, (int)minValue,
        # (int)maxValue+1)` (`:953`) — the four numbers are the SCALED ones, which is why
        # `Rotate...`'s -90..90 arrives as -900..901. None of them moves the peer's size
        # and all four are kept, because they are what a drag reads and `ui/` is where a
        # drag lands. `GUI.fixScrollbar` (`:955`) sets a colour on Windows and no size,
        # and `:954`'s `IJ.debugMode` log is unreachable under ADR 0001's install.
        from pyfiji.ij1 import float_processor
        bar = Cell("Scrollbar", gridx=0, gridy=0, gridwidth=1, anchor=WEST,
                   insets=(0, 0, 0, 0), ipadx=SLIDER_IPADX)
        bar.selected = float_processor.java_int(default_value)       # :953, the value
        bar.items = [float_processor.java_int(min_value),            # :953, the range
                     float_processor.java_int(max_value) + 1, 1]     # and the visible amount
        self.slider.append(bar)                                      # :956

        tf = Cell("TextField", gridx=1, gridy=0, gridwidth=1, anchor=EAST,
                  insets=(5, 5, 0, 0), text=default_string, columns=columns,
                  text_listener=self.text_value_changed)             # :987, :990
        self.number_field.append(tf)                                 # :993
        self.slider_indexes.append(len(self.number_field) - 1)       # :994
        self.slider_scales.append(scale)                             # :995
        self.slider_digits.append(digits)                            # :996
        self.default_values.append(default_value / scale)            # :997
        self.default_text.append(default_string)                     # :998
        self.first_slider = False                                    # :1000

        # `:1002-1016` — the nested GridBagLayout, constraint for constraint. The two
        # inset quadruples above are the PANEL's own children's; the panel's insets in
        # the OUTER grid are `label_insets` with the left zeroed and the bottom's 3
        # taken back off (`:1021-1022`), which in the normal arm is (0, 0, 0, 0).
        t, _l, b, r = label_insets
        self.cells.append(Cell(                                      # :1018-1023
            "Panel", gridx=RELATIVE, gridy=self._gridy, gridwidth=1, anchor=WEST,
            insets=(t, 0, b - 3, r), bag=True, children=[bar, tf]))
        self._insets_now = (t, 0, b - 3, r)
        self._save_label(tf, label)                                  # :1024-1025
        return tf

    def add_dialog_listener(self, listener):
        """addDialogListener, GenericDialog.java:1169-1173.

        **The first listener is not like the others**, and ij1's javadoc is where that
        lives: it *"will be also called after the user has typed OK or if the dialog has
        been invoked by a macro"*, so a filter that reads its parameters only in
        `dialogItemChanged` still gets one call on the way out. `PlugInFilterRunner`
        registers itself second (through `set_dialog`, from `show_dialog`), so it is never
        the one called on OK — which is what keeps a filter's parameter check able to veto
        the runner's preview and not the other way round.
        """
        self.dialog_listeners.append(listener)                       # :1170-1172

    def notify_listeners(self, event):
        """notifyListeners, GenericDialog.java:1848-1874 — **a veto chain, in order.**

        Each listener is called with the counters reset, and the *first* to return false
        stops the rest and disables both the OK button and the preview checkbox. That
        ordering is the mechanism's point, and ij1's own comment says it: the runner
        listens last precisely so that a filter which has spotted bad input can stop the
        preview from running on it.

        An exception from a listener does **not** stop the chain (`:1859-1863`): ij1 beeps,
        logs, and carries on to the next — deliberately, because a modal dialog covering
        the input is worse than a logged error. Transcribed, and it is the one place a
        `NotTranscribed` from a filter is swallowed rather than raised, which is why the
        log line names it.

        `everything_ok`'s two effects are held here rather than in `ui/`: this module owns
        the rules and the widgets are next door, so what is recorded is the *state* and
        `ui/generic_dialog.py` applies it.
        """
        if isinstance(event, Cell):
            event = DialogEvent(source=event)
        everything_ok = True
        for listener in self.dialog_listeners:                       # :1852
            if not everything_ok:
                break
            try:
                self.reset_counters()                                # :1854
                if callable(listener) and not hasattr(listener, "dialog_item_changed"):
                    ok = listener(self, event)
                else:
                    ok = listener.dialog_item_changed(self, event)   # :1857
                if not ok:
                    everything_ok = False                            # :1858
            except Exception as exc:                                 # :1859-1863
                IJ.beep()
                IJ.log(f"ERROR: {exc}\nin DialogListener of {listener}")
        self.reset_counters()                                        # :1865
        self.everything_ok = everything_ok                           # :1869-1872
        if self.preview_checkbox is not None:
            self.preview_checkbox.enabled = everything_ok            # :1870
        return everything_ok

    def notify_dialog_listeners(self, event=None):
        """Notify registered `DialogListener`s with `event` (resolving `event.source`)."""
        return self.notify_listeners(event)

    def text_value_changed(self, event):
        """textValueChanged(TextEvent), GenericDialog.java:1723-1739."""
        if isinstance(event, Cell):
            event = TextEvent(source=event)
        self.notify_listeners(event)                                 # :1724
        if not self.slider:                                          # :1725
            return
        source = event_source(event)                                 # :1726
        for i, bar in enumerate(self.slider):                        # :1727
            index = self.slider_indexes[i]                           # :1728
            tf = self.number_field[index]
            if source is tf:                                         # :1729
                try:
                    value = float(tf.text)                           # :1731
                except (TypeError, ValueError):
                    value = float("nan")
                if value == value:                                   # :1732
                    scale = self.slider_scales[i]                    # :1734
                    bar.selected = int(math.floor(value * scale + 0.5))  # :1735

    def item_state_changed(self, event):
        """itemStateChanged(ItemEvent), GenericDialog.java:1741-1743."""
        if isinstance(event, Cell):
            event = ItemEvent(source=event)
        self.notify_listeners(event)                                 # :1742

    def notify_text_listeners(self, source_or_event):
        """Deliver a `TextEvent` to `source`'s `text_listener` and `text_listeners`."""
        event = (source_or_event if isinstance(source_or_event, DialogEvent)
                 else TextEvent(source=source_or_event))
        source = event_source(event)
        if source is None:
            return
        for listener in list(source.text_listeners):
            if hasattr(listener, "text_value_changed"):
                listener.text_value_changed(event)
            else:
                listener(event)
        if source.text_listener is not None:
            if hasattr(source.text_listener, "text_value_changed"):
                source.text_listener.text_value_changed(event)
            else:
                source.text_listener(event)

    def notify_item_listeners(self, source_or_event):
        """Deliver an `ItemEvent` to `source`'s `item_listener` and `item_listeners`."""
        event = (source_or_event if isinstance(source_or_event, DialogEvent)
                 else ItemEvent(source=source_or_event))
        source = event_source(event)
        if source is None:
            return
        if source.item_listener is not None:
            source.item_listener()
        for listener in list(source.item_listeners):
            if hasattr(listener, "item_state_changed"):
                listener.item_state_changed(event)
            else:
                listener(event)

    def get_message(self):
        """getMessage, GenericDialog.java:1648-1651 — the **last** `addMessage`'s label.

        One slot, overwritten by each call, so a dialog with two messages can only reach
        the second. `MaximumFinder` relies on that being the last thing it added
        (`:141-142`): it appends a four-space message purely to have somewhere to write
        *"nnn Maxima"* during a preview, and takes the reference straight afterwards.
        """
        return self.the_label

    def get_numeric_fields(self):
        """getNumericFields, GenericDialog.java:1608-1611 — the `Vector`, not a copy.

            /** Returns the Vector containing the numeric TextFields. */
            public Vector getNumericFields() {
                return numberField;
            }

        **`null` when there are none**, which is the field's own initial value — ij1
        allocates the `Vector` lazily inside `addNumericField` (`:179-181`). Reproduced as
        `None` rather than as an empty list, because both callers in this tree index it
        without a size test and would find an empty list silently wrong where ij1 throws:
        `ij.plugin.SpecifyROI.dialogItemChanged:184-190` reads `numFields.get(WIDTH)` and
        `ij.plugin.RoiEnlarger.dialogItemChanged:111` reads `getNumericFields().get(0)`,
        and neither dialog can reach its listener without having added a field first.

        The elements are `Cell`s of kind `TextField` and the thing a caller does with one
        is read or write its `text` — which is what `getNextNumber` reads (`:1194`), so a
        listener that rewrites a field is seen by the next read exactly as in ij1.
        """
        return self.number_field or None                              # :1610

    def get_string_fields(self):
        """getStringFields, GenericDialog.java:1613-1616 — `get_numeric_fields`' twin.

            /** Returns the Vector containing the string TextFields. */
            public Vector getStringFields() {
                return stringField;
            }

        **`None` when there are none**, for the reason the other two carry: ij1 allocates
        `stringField` lazily inside `addStringField` (`:264-266`), so a dialog with no
        string field answers `null` and its caller's `elementAt(0)` throws rather than
        reading past an empty list.

        The one reachable caller in this tree is `ij.plugin.Distribution:65-69`, which
        takes the *range* field out of it to hang a text listener on. That listener is a
        named absence there and not here: what this method owes is the reference, and
        `ij1/distribution.py`'s docstring is where the event that never arrives is
        accounted for.
        """
        return self.string_field or None                              # :1615

    def get_checkboxes(self):
        """getCheckboxes, GenericDialog.java:1618-1621 — `getNumericFields`' twin.

        **`null` when there are none**, and here that is load-bearing rather than
        incidental: `RoiEnlarger.dialogItemChanged:98-99` is
        `Vector checkboxes = gd.getCheckboxes(); Checkbox usePixelsCbx = checkboxes ==
        null ? null : (Checkbox)checkboxes.get(0);` — ij1 tests for the null on the very
        next line, because its *Pixel units* checkbox exists only on a calibrated image.
        An empty list would make that test false and the `get(0)` throw, which is a
        divergence with a live caller rather than a theoretical one.
        """
        return self.checkbox or None                                  # :1620

    def add_help(self, url):
        """addHelp, GenericDialog.java:1912-1915 — two assignments and no widget.

        The `Button` is built here in ij1 but only *added* in `showDialog`
        (`:1529-1533`), which is why a dialog's Help button is the last of its four
        and why `helpURL != null` is what decides whether there is one at all. PyFiji
        keeps only the URL: the cell is built in `_add_buttons` where the row is.

        What clicking it does is `ui/`'s, and it is **not a request PyFiji makes**:
        `showHelp` (`:1917-1929`) runs `BrowserLauncher.open`, which hands the URL to
        the OS shell to open in the user's own browser. The `<html>` branch, which
        builds an `HTMLDialog` instead, is refused by name there.
        """
        self.help_url = url

    def add_choice(self, label, items, default_item=None):
        """addChoice, GenericDialog.java:736-775.

        Its own insets rule, and it keys off whether **any** choice exists yet rather
        than off a `firstChoice` flag: `(5,0,5,0)` for the first, `(0,0,5,0)` after.
        The measured `insets=5,0,5,0` on the ZProjection choice row is that branch.
        """
        text = label.replace("_", " ") if "_" in label else label
        field_label = self._make_label(text)
        if self.same_row:                                           # :742-744
            label_gridx = RELATIVE
            row_insets = self._insets_now
        else:                                                       # :745-750
            label_gridx = 0
            self._gridy += 1                                        # :746
            row_insets = (self._insets(5, 0, 5, 0) if not self.choice     # :747-750
                          else self._insets(0, 0, 5, 0))
        self._insets_now = row_insets
        self.same_row = False                                       # :744
        self.cells.append(Cell(
            "Label", gridx=label_gridx, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=row_insets, text=field_label))
        items = list(items)
        if default_item is not None and default_item in items:       # :764-765
            selected = items.index(default_item)
        else:
            selected = 0                                            # :767-767
        ch = Cell("Choice", gridx=RELATIVE, gridy=self._gridy, gridwidth=1,
                  anchor=WEST, insets=row_insets, items=items, selected=selected)
        ch.add_item_listener(self)                                   # :761
        self.cells.append(ch)
        self.choice.append(ch)
        self.default_choice_indexes.append(selected)                # :773
        self._save_label(ch, label)
        return ch

    # -- showing -----------------------------------------------------------
    def _add_buttons(self):
        """showDialog's button row, GenericDialog.java:1515-1553.

        Two things worth keeping straight. **The order is Windows'** — OK, then No,
        then Cancel, then Help (`:1533-1538`); every other platform reverses it, and
        ADR 0001 pins this arm. And `gridwidth` is `addToSameRowCalled ? REMAINDER :
        2` (`:1551`).

        ~~*"so this dialog's panel spans **2** and not `REMAINDER`. The distinction is
        invisible here — a 2-column grid makes them the same span"*~~ — true of every
        dialog measured before [#525](https://github.com/aseeber/PyFiji/issues/525) and
        false of the two it built. `addToSameRowCalled` is set by *any* call to
        `addToSameRow` and never cleared, so `Image ▸ Properties...` — which calls it three
        times, none of them near the buttons — gets a **four**-column grid and a button row
        spanning all four, where `2` would have left the row ending under the first unit
        field. `REMAINDER` also appears on **four** rows of the Import-Image-Sequence
        dialog: `add_string_field` puts it on `Dir:` and `Filter:`, and `add_message` on
        both hints.

        `:1545-1549` is the *other* flag, and it is the one no row reaches: a dialog that
        ends with a bare `addToSameRow()` puts its buttons beside the last component
        instead of under them. `showDialog:1508` clears the flag three statements earlier
        on every path, so the only way to arrive here with it set is to write the flag
        between those two lines — which is to say, never. Transcribed because the `else`
        arm's `gridy++` is what every measured dialog takes and the pair reads as a
        coin-toss without it.

        **Help is what `helpURL != null` decides** (`:1528`), and it lands *last* on
        this platform. The measured Import dialog's row is 156 px against the
        ZProjection dialog's 111, which is Help's 40 plus one more 5 px gap; the
        panel is `EAST`-anchored, so all three buttons move left by 45 and the
        client width does not change at all.

        ~~*"The `No` button (`:1522-1525`, `enableYesNoCancel`) is a named absence: no
        measured dialog has one, and it would sit between OK and Cancel."*~~ —
        [#378](https://github.com/aseeber/PyFiji/issues/378) built it, and the position
        that sentence predicted is ij1's own. `Analyze ▸ Tools ▸ Scale Bar...` is the
        first measured dialog with one, and only on a second invocation: `ScaleBar.java:678`
        calls `enableYesNoCancel("OK", "Remove Scale Bar")` **only if** the image already
        carries a bar this plugin drew, so the same row builds a two-button dialog and a
        three-button one depending on what is on screen.

        **`hideCancelButton` is read at `:1536` and `:1542` and removes the button from
        both platform arms**, which is why the test is here and not in the Windows branch
        alone. `Edit ▸ Options ▸ Fonts...` is the one caller in ij1's tree
        ([#623](https://github.com/aseeber/PyFiji/issues/623)), and the button it leaves
        is a *relabelled OK* — so the row's dialog has one button reading `Close` and the
        panel is 45 px narrower than the two-button row above, by `BUTTON_HGAP` plus
        `CANCEL_LABEL`'s own width.

        ij1's third read of the flag is `:1519-1522`, which skips `cancel`'s
        `addActionListener`/`addKeyListener`. Nothing here corresponds: this method emits
        `Cell`s and `ui/generic_dialog.py` wires whichever buttons it is handed, so a
        button that is not in `labels` has no listener by construction.
        """
        if self.same_row:                                            # :1545-1546
            gridx = RELATIVE
        else:                                                        # :1547-1549
            gridx = 0
            self._gridy += 1                                         # :1548
        labels = [self.ok_label]                                     # :1533-1538
        if self.no_label is not None:                                # :1522-1525
            labels.append(self.no_label)
        if not self.hide_cancel_button:                              # :1536, :1542
            labels.append(self.cancel_label)
        if self.help_url is not None:                                # :1528, :1537
            labels.append(HELP_LABEL)
        panel = Cell("Panel", gridx=gridx, gridy=self._gridy,
                     gridwidth=REMAINDER if self.same_row_called else 2,   # :1551
                     anchor=EAST, insets=(15, 0, 0, 0),             # :1550-1552
                     hgap=BUTTON_HGAP, align=CENTER,                # :1516
                     children=[Cell("Button", 0, 0, 1, WEST, (0, 0, 0, 0), text=s)
                               for s in labels])
        self.cells.append(panel)
        return panel

    def layout(self, measure=None):
        """`pack()` — the geometry, without any of the showing.

        Separate from `show_dialog` so it can be asserted with no toolkit installed,
        which is the point of the whole seam. Returns the client size; every cell
        carries its own bounds afterwards.

        Three places a measurer can come from, in this order: the argument, the
        instance, then the module-level `measurer` the application installs. The third
        was missing until #39 and its absence was a **live bug**: `ZProjector` is the
        first command to construct a dialog itself, and every dialog before it was
        built by a test that passed its own measurer, so `Image ▸ Stacks ▸ Z Project...`
        would have raised the `ValueError` below on a real click.
        """
        # ~~A `Label` whose text holds a newline was refused here from
        # [#167](https://github.com/aseeber/PyFiji/issues/167) to
        # [#578](https://github.com/aseeber/PyFiji/issues/578)~~ — *"addMessage with a
        # newline builds an ij.gui.MultiLineLabel (GenericDialog.java:794-795), a Canvas
        # whose height is its own line count rather than the peer's; no measured dialog
        # has one, so this dialog cannot be laid out"*. Both halves were true when
        # written, and the second stopped being true when `tools/awt_dialog_peers.js` grew
        # seven `ij.gui.MultiLineLabel` rows: the class computes its own size and the two
        # numbers it needs are a `FontMetrics` height and a string advance, neither of
        # which is a peer's. `multi_line_label_size` is the arm now.
        #
        # **The refusal's placement outlives it**, and `add_message`'s docstring keeps it:
        # this was a *build*-time refusal for a *geometry* absence until #167 moved it
        # here, which meant three `IJ.showMessageWithCancel` messages were refused on the
        # arm where ij1 shows nothing at all. Where a port notices an absence is a
        # decision of its own, separate from whether the absence is real.
        measure = measure or self.measure or (measurer() if measurer else None)
        if measure is None:
            raise ValueError(
                "GenericDialog.layout needs a text measurer: measure(text) -> px. "
                "ui/generic_dialog.py supplies QFontMetrics.horizontalAdvance.")
        self.client_size = arrange_grid(self.cells, measure)
        return self.client_size

    def setup(self):
        """setup(), GenericDialog.java:1699-1700 — `protected void setup() {}`.

        An empty hook with exactly one **override** in ij1's whole tree.
        `grep -rn "void setup()" ij/` answers with six lines, and five of them are not this
        method: `HistogramWindow:229` is an `ImageWindow`, `Clipboard:97` a `PlugIn`, and
        `ContrastAdjuster:284` and `LineWidthAdjuster:103` are `PlugInFrame`s — four
        same-named methods on classes that do not extend `GenericDialog`, which is the
        reason the grep is quoted with its answer rather than as evidence. The sixth is
        `ScaleDialog.java:147`, so `Analyze ▸ Set Scale...` is the only dialog in ImageJ
        that uses this hook. Built as the empty method it is, because a subclass whose
        override is never called is a subclass that silently does nothing.

        **Where it is called from is the whole of its meaning**: `showDialog:1564`, *after*
        `pack()` and before `setVisible`. So a `setup` that changes a component's text
        changes it on a window whose geometry has already been computed from the text it
        had — which is exactly what `SetScaleDialog.setup` does, and why that class pads a
        label with nineteen spaces instead of letting the dialog re-measure itself. The one
        line of `show_dialog` this sits on is therefore load-bearing rather than ceremonial;
        `tests/test_scale_dialog.py` asserts the order on a dialog that *can* be laid out,
        because the one dialog in ij1 that overrides this hook cannot be — `Set Scale...`'s
        message overflows `arrange_grid`'s column-growth pass under every measurer, which
        is that row's own picture and is written up there.
        """

    def frame_size(self):
        """The outside of the window: client plus `getInsets()`.

        `getInsets` is `super.getInsets()` grown by ten a side (`:1820-1823`), and
        `super`'s is Windows' decoration. So this is the number a screenshot
        measures and the *client* size is the comparable one — the frame carries a
        platform value that a themed desktop would move.
        """
        top, left, bottom, right = self.window_insets()
        w, h = self.client_size
        return (w + left + right, h + top + bottom)

    @staticmethod
    def window_insets():
        """getInsets(), GenericDialog.java:1820-1823 — the measured `41,18,18,18`."""
        t, l, b, r = DIALOG_INSETS
        g = INSET_GROWTH
        return (t + g, l + g, b + g, r + g)

    def show_dialog(self):
        """showDialog, GenericDialog.java:1506-1569 — **and its other half.**

        Under a macro this shows nothing (`:1509-1512`): ij1 calls `dispose()` and
        every `get_next_*` then reads its value out of the options string by the
        field's label. That branch is why field order and label text are
        load-bearing, and it is live here — `ij1/macro.py` explains why the protocol
        is transcribed rather than replaced with a hook.

        Otherwise the buttons go on, the geometry is computed (`pack()`), the
        counters are reset (`:1567`) and the listener shows it. **`reset_counters`
        before showing, not after**, because ij1 resets there and a command that
        reads a field twice — `ZProjector` does not, but `PlugInFilter` previews do —
        depends on where the reset is.
        """
        self.show_dialog_called = True                               # :1507
        # `:1508`, and it is **above** the macro branch rather than inside the showing one:
        # a dialog whose last `add*` was preceded by `addToSameRow()` that nothing consumed
        # leaves the flag set, and ij1 clears it here so the button row at `:1545` reads
        # `false`. Observable from the macro arm too, where nothing is laid out at all,
        # because the object outlives `showDialog` — `PlugInFilterRunner`'s preview keeps
        # it and `dispose` reads its fields again.
        self.same_row = False                                        # :1508
        if self.macro:                                               # :1509-1512
            self.dispose()                                           # :1510
            # **Both statics, and `dispose` above already tried to set this one.**
            # `dispose:1943` guards its own assignment with `if (!macro)`, so on this arm
            # the value comes from here and the `recordInMacros` half is the difference: a
            # recorder window records a *click* by default and records a macro only when
            # something set `record_in_macros`. `tools/command_effects.js:2419-2422` is
            # where that gate was read, and getting it wrong is how a record pass comes
            # back silently empty.
            self.recorder_on = recorder.recording and recorder.record_in_macros   # :1511
            return
        # `:1513-1514`, and the guard is the whole of it: **only a non-macro dialog tells
        # the runner to listen.** Under macro options ij1 has already returned above, so a
        # filter's preview is never wired for a scripted click — which is why
        # `PlugInFilterRunner.set_dialog` has no macro branch of its own.
        if self.pfr is not None:                                     # :1513
            self.pfr.set_dialog(self)                                # :1514
        self._add_buttons()
        self.layout()
        self.setup()                                                 # :1564
        self.reset_counters()                                        # :1567
        if show_listener is None:
            raise RuntimeError(
                "GenericDialog.show_dialog has no way to show anything: "
                "generic_dialog.show_listener is unset and no macro options are "
                "set for this thread. Install ui/generic_dialog (the application "
                "does) or set macro options (a test does).")
        self.visible = True                                          # :1568
        show_listener(self)                                          # :1568
        # `dispose()` is ij1's, called from the OK/Cancel action listener before
        # `setVisible(true)` returns (`:1741`, `:1758`) — so by the time `showDialog`'s
        # caller looks at `wasCanceled`, it has already run. `show_listener` returns at the
        # same point, which is why this line is here and not in `ui/`.
        #
        # **And why the guard.** `setVisible(true)` returns at dismissal only because the
        # dialog is modal; a `NonBlockingGenericDialog` has cleared that (`:17`) and its
        # `setVisible` returns with the window still up, which is the whole of what
        # "non-blocking" means. `show_listener` reproduces both — it returns at dismissal
        # for a modal dialog and at *show* for a modeless one — so disposing here
        # unconditionally would destroy the non-modal dialog one statement after putting
        # it on screen. ij1 disposes that one in `actionPerformed` too (`:1707`), on the
        # event thread; `non_blocking_generic_dialog.dismissed` is that call site here.
        if self.modal:
            self.dispose()

    # `centerOnImageJScreen` (`:1566`) **is** transcribed as of #42 — `ij1/gui.py`
    # holds the arithmetic and `ui/generic_dialog.py` supplies the screen and the frame
    # size, because neither is knowable at this layer. What lives here is the flag the
    # call is guarded by, and `set_location`, which clears it.
    def set_location(self, x, y):
        """setLocation, GenericDialog.java:1689-1692.

        **Two effects, and the second is the interesting one**: it also clears
        `center_dialog`, so positioning a dialog explicitly opts it out of
        `GUI.center` for good. Measured — `dialogpos-env.tsv` reads the private flag
        before and after — because a transcription that kept only the coordinate would
        leave ij1's own escape hatch from the centring rule missing, and nothing on
        screen would say so: the dialog would appear centred, once.
        """
        self.location = (x, y)
        self.center_dialog = False                                   # :1691

    def set_modal(self, modal):
        """`java.awt.Dialog.setModal(boolean)` — **inherited, and ij1 calls it once.**

        Not a `GenericDialog` method at all: `grep -rn "setModal" ij/` finds exactly one
        call site in the whole tree, `NonBlockingGenericDialog.java:17`, and that is the
        statement this field exists for. It is written here rather than in
        `ui/generic_dialog.py` for the reason every other dialog state is — the widget
        is built once, from this object, at show time, so a modality decided in a
        constructor has to survive until then.
        """
        self.modal = modal

    def get_title(self):
        """`java.awt.Dialog.getTitle()` — the registry protocol member, inherited in ij1.

        `window_manager.add_window`'s docstring states the protocol: *"the protocol here
        is one method, `get_title()`"*, and ij1 gets it from `java.awt.Dialog` for free.
        The only registered dialog in this port is `NonBlockingGenericDialog`
        (`NonBlockingGenericDialog.java:30`), so this is the superclass's method with one
        subclass's reader — which is where ij1 has it too.
        """
        return self.title

    def set_default_string(self, index, string):
        """setDefaultString, GenericDialog.java:1631-1634.

            if (defaultStrings!=null && index>=0 && index<defaultStrings.size())
                defaultStrings.set(index, str);

        **Silently does nothing for an out-of-range index** — three guards and no throw,
        which is what lets `Duplicator.itemStateChanged` call it unconditionally (`:713`).

        Its effect is on the **Recorder**, not on the screen: with `smartRecording` on,
        `getNextString` records a field only when its text differs from the entry here
        (`:1330`), so rewriting the default is how a dialog that changed its own field keeps
        the change out of the macro. #94 stored the value with no reader, because PyFiji had
        no Recorder; [#597](https://github.com/aseeber/PyFiji/issues/597) built the reader,
        and `get_next_string`'s `smart_recording` branch is it. `item_state_changed` is still
        the one caller of this setter.
        """
        if 0 <= index < len(self.default_strings):                   # :1632-1633
            self.default_strings[index] = string

    def set_smart_recording(self, b):
        """setSmartRecording, GenericDialog.java:1623-1625.

        Named as an absence by `ij1/montage_maker.py:78` and `ij1/stack_writer.py:79` since
        each was written, because the flag's only effect is on a `Recorder` this port did
        not have. [#597](https://github.com/aseeber/PyFiji/issues/597) builds both ends.

        Three readers, each a different shape of *leave the default out of the macro*:
        `get_next_number`'s `skip_recording` (`:1205`), `get_next_string`'s
        `default_strings` comparison (`:1330`) and `get_next_choice_index`'s
        `default_choice_indexes` comparison (`:1428`).
        """
        self.smart_recording = b                                     # :1624

    def reset_counters(self):
        """resetCounters, GenericDialog.java:1598-1606."""
        self.nf_index = 0
        self.sf_index = 0
        self.cb_index = 0
        self.choice_index = 0
        self.ta_index = 0                                            # :1603
        self.radio_button_index = 0                                  # :1604
        self.invalid_number = False

    def dispose(self):
        """dispose, GenericDialog.java:1939-1950 — **and it calls a listener.**

        Three lines of counter housekeeping around `finalizeRecording`, whose name says
        *recording* and whose effect on `MaximumFinder` is arithmetic. See there.

        **And one line above them that is about recording after all** (`:1943-1946`): on the
        non-macro arm — a dialog a user clicked OK on — this is where `recorder_on` is
        turned on, which is what makes the `get_next_*` calls the plugin issues *after*
        `show_dialog` returns the ones that write the macro. ij1 follows it with
        `IJ.wait(25)`, a sleep this port does not take: it is there for AWT's dispose to
        settle and Qt's `hide()` is synchronous.

        **`super.dispose()` (`:1940`) is `java.awt.Window.dispose()` and its one observable
        effect here is `visible`**, the field declared in `__init__` for
        `ij.plugin.Text.run:24`'s sake. `instance = null` (`:1941`) is the other half of the
        same line and stays absent: `GenericDialog.instance` is a static this port does not
        keep, as `non_blocking_generic_dialog`'s module docstring records.
        """
        self.visible = False
        self.text_listener = None
        self.item_listener = None                                         # :1940
        if not self.macro:                                           # :1943
            self.recorder_on = recorder.recording                    # :1944
        self.reset_counters()                                        # :1947
        self.finalize_recording()                                    # :1948
        self.reset_counters()                                        # :1949

    def finalize_recording(self):
        """finalizeRecording, GenericDialog.java:1573-1590 — **the second read of the fields.**

        ij1's own javadoc: *"For plugins that read their input only via dialogItemChanged,
        call it at least once, then stop recording."* Only the **first** listener is called,
        with a null event, and only if the dialog was not cancelled.

        **This is not bookkeeping, and `MaximumFinder` is the proof.** Its
        `dialogItemChanged` sets `outputType` from `dialogOutputType` at `:161` and then
        overwrites `dialogOutputType` from the Choice at `:169` — so a *single* call leaves
        `outputType` holding the value the field had before the dialog, which on a fresh
        session is `POINT_SELECTION` whatever the user or the macro asked for. It takes two
        calls for the answer to catch up, and this is the first of them: `dispose()` runs it
        with `previewing` still true, and `showDialog:151` runs it again with `previewing`
        false.
        
        Found by measurement, not by reading. `tools/pfr_survey.py`'s `maxima single points`
        row asked for Single Points, got PyFiji's `PointRoi` refusal, and the reference had
        an output image — one call against ij1's two.

        `optionsRecorded` makes it once-only (`:1574-1576`), so a dialog disposed twice does
        not read its fields three times.
        """
        if self.options_recorded:                                    # :1574-1575
            return
        self.options_recorded = True                                 # :1576
        if not self._was_canceled and self.dialog_listeners:          # :1577
            try:
                self.reset_counters()                                # :1579
                self.dialog_listeners[0].dialog_item_changed(self, None)   # :1580
            except Exception as exc:                                 # :1581-1586
                # ij1 beeps and logs rather than covering the input with a window. The
                # same swallow `notify_listeners` makes, and named for the same reason.
                IJ.beep()
                IJ.log(f"ERROR: {exc}\nin DialogListener of "
                       f"{self.dialog_listeners[0]}")
        self.reset_counters()                                        # :1588

    # -- reading back ------------------------------------------------------
    def get_next_number(self):
        """getNextNumber, GenericDialog.java:1189-1235.

        The order of the three branches is the transcription, and the first one is
        easy to miss: **if the text is unchanged, the stored `float` is returned
        rather than the text re-parsed** (`:1203-1205`). So a field displaying `"1"`
        for a default of `1.0` gives back `1.0` exactly, and a default that `d2s`
        rounded for display does not come back rounded. Re-parsing instead would be
        invisible on integers and wrong on everything else.

        `0x` is hexadecimal (`:1206`). A value that parses as neither sets
        `invalid_number` and returns NaN, as ij1 does — ij1 then asks the
        `Interpreter` whether it is a macro variable, which PyFiji has nothing to
        ask.
        """
        if not self.number_field:
            return -1.0                                             # :1190-1191
        tf = self.number_field[self.nf_index]
        text = tf.text
        if self.macro:                                               # :1195-1197
            label = self.labels.get(id(tf))
            text = macro.get_value(self.macro_options, label, text)
        original = self.default_text[self.nf_index]                  # :1199
        default_value = self.default_values[self.nf_index]           # :1200
        skip_recording = False                                       # :1202
        if text == original:                                         # :1203
            value = default_value
            if self.smart_recording:                                 # :1205
                skip_recording = True
        elif text.startswith("0x"):                                  # :1206
            try:
                value = float(int(text[2:], 16))
            except ValueError:
                value = float("nan")
        else:
            try:
                value = float(text)                                  # :1271-1278
            except ValueError:
                self.invalid_number = True                           # :1218-1220
                self.error_message = f'"{text}" is an invalid number'
                value = float("nan")
                if self.macro:                                       # :1221-1226
                    # **`\t ` and not three spaces.** `:1223-1225` indents each of the
                    # three lines with a literal tab followed by one space, and the
                    # message is the whole of what `IJ.getErrorMessage()` hands back —
                    # so the difference is a readable cell rather than whitespace nobody
                    # sees. `gaussian_blur_3d_survey --compare`'s `row/badvalue` case is
                    # where it turned up ([#366](https://github.com/aseeber/PyFiji/issues/366)),
                    # a single disagreeing cell in 1,401.
                    IJ.error("Macro Error",
                             "Numeric value expected in run() function\n \n"
                             f'\t Dialog box title: "{self.title}"\n'
                             f'\t Key: "{(label or "").lower()}"\n'
                             f'\t Value or variable name: "{text}"')
        if self.recorder_on and not skip_recording:                  # :1230-1232
            # **`trim(theText)` and not `value`.** The recorded number is the *text* the
            # field held, trimmed of a trailing `.0` or `.00` (`:1245-1251`) — so a field
            # reading `1.0000` records `1.0000` and a field reading `1.0` records `1`.
            # `recorded-macros.tsv:60`'s `pixel_width=1.0000` is the first and `:17`'s
            # `interval=1` the second, from the same table and the same run.
            self._record_option(tf, _trim_number(text))
        self.nf_index += 1                                           # :1233
        return value

    def get_next_string(self):
        """getNextString, GenericDialog.java:1306-1337.

        The plainest of the five: no default-comparison shortcut, no parse. The macro
        branch is `Macro.getValue` like the others, and then ij1 asks the
        `Interpreter` whether the answer is a **variable name** rather than a value
        (`:1315-1322`) under three conditions — a leading `&`, a value that starts
        with a digit or `-` where a number was expected, or a label that *starts with*
        the value read. PyFiji has no interpreter, so the lookup is a named absence and
        the raw string is returned; the three conditions are still computed nowhere,
        because computing a flag nothing reads is `CONTEXT.md`'s twelfth caution.

        **The recording tail is the longest of the six** (`:1325-1334`) and it is the only
        one with a `label.equals("")` guard in front of it: a string field added without a
        label records nothing at all, where an unlabelled checkbox still records `" "`. Three
        more statements follow, and the first is not about recording — a value that looks
        like a Windows absolute path (letter, colon, backslash -- tested that way at
        `:1327`, character by character rather than by a pattern) has
        its separators flipped before `fixString` sees them, so the backslashes never reach
        the escaper.
        """
        if not self.string_field:
            return ""                                                # :1308-1309
        tf = self.string_field[self.sf_index]
        text = tf.text
        label = self.labels.get(id(tf), "") if self.labels else ""   # :1312
        if self.macro:                                               # :1314
            text = macro.get_value(self.macro_options, label, text)
        if self.recorder_on and label != "":                         # :1325
            s = text
            if (s is not None and len(s) >= 3 and s[0].isalpha()
                    and s[1] == ":" and s[2] == "\\"):               # :1327
                # `:1327-1328`. **ij1's is a regex and this is not**: `replaceAll` takes a
                # pattern, so its literal is `"\\\\"` — four characters for one separator —
                # where `str.replace` takes the string itself. The cited span is both lines
                # because the one backslash `tools/line_citations.py` can match is in the
                # guard above, which is the only place either file spells it plainly.
                s = s.replace("\\", "/")                             # :1327-1328
            s = recorder.fix_string(s)                               # :1329
            default = (self.default_strings[self.sf_index]
                       if self.sf_index < len(self.default_strings) else None)
            if not self.smart_recording or s != default:             # :1330
                self._record_option(tf, s)                           # :1331
            elif recorder.get_command_options() is None:             # :1332
                recorder.record_option(" ")                          # :1333
        self.sf_index += 1                                           # :1335
        return text

    def get_next_text(self):
        """getNextText, GenericDialog.java:1475-1503 — **the sixth reader, built since #562.**

            String text = null;
            String key = "text1";
            if (textAreaIndex==0 && textArea1!=null) {
                text = textArea1.getText();
                if (macro) text = Macro.getValue(macroOptions, "text1", text);
            } else if (textAreaIndex==1 && textArea2!=null) {
                text = textArea2.getText();
                if (macro) text = Macro.getValue(macroOptions, "text2", text);
                key = "text2";
            }
            textAreaIndex++;
            ... Recorder ...
            return text;

        **IT IS THE ONLY `getNext*` WHOSE MACRO KEY IS A LITERAL.** The other five look the
        key up in `self.labels` — the field's own label, trimmed to its first word by
        `_save_label` and uniquified with `_0`/`_1` — and this one spells `"text1"` and
        `"text2"` in the source, because a `TextArea` added by this class has no label at
        all. That is why `Convolver.decode_from_options` could be written as a stand-in for
        the whole reader and no other `getNext*` could: the key does not depend on the
        dialog. `docs/wayfinder/the-macro-fork.md` has the row.

        **And it is the only one that can return `None`.** `getNextString` answers `""` on an
        empty vector, `getNextNumber` `-1.0`, `getNextChoiceIndex` `-1`; here `text` starts
        `null` and the two arms are *both* guarded, so a third call on a two-area dialog —
        or a first call on a dialog with no text area — falls through and gives `null` back.
        `Calibrator.showDialog:109-110` makes exactly two calls and `Convolver`'s
        `dialogItemChanged:99` makes one, so nothing reachable here takes the `null`; it is
        transcribed because the obvious repair (`""`, like its four neighbours) would be a
        divergence invisible from every caller that exists.

        `textAreaIndex++` is **outside** both arms (`:1489`), so the counter advances even
        when neither matched — which is what makes a third call `null` rather than a second
        read of `textArea2`.

        The `Recorder` tail (`:1491-1501`) carries **two special cases and both are keyed on
        the command name** rather than on this dialog: `Calibrate...` has its newlines
        flattened to spaces, and `Convolve...` gets a trailing newline appended if it has
        none — which is what puts a recorded kernel back on `decodeKernel`'s newline arm
        instead of `decodeSquareKernel`'s. So `Recorder.getCommand()` is read from inside a
        dialog reader, which is the one place in `GenericDialog` where the recorded text
        depends on *which row is running*. `ij1/convolver.py`'s module docstring is where
        that pair is read as one thing; [#597](https://github.com/aseeber/PyFiji/issues/597)
        built it.
        """
        text = None                                                  # :1477
        key = "text1"                                                # :1478
        if self.ta_index == 0 and self.text_area1 is not None:       # :1479
            text = self.text_area1.text                              # :1480
            if self.macro:                                           # :1481
                text = macro.get_value(self.macro_options, "text1", text)      # :1482
        elif self.ta_index == 1 and self.text_area2 is not None:     # :1483
            text = self.text_area2.text                              # :1484
            if self.macro:                                           # :1485
                text = macro.get_value(self.macro_options, "text2", text)      # :1486
            key = "text2"                                            # :1487
        self.ta_index += 1                                           # :1489
        if self.recorder_on and text is not None:                    # :1490
            text2 = text                                             # :1491
            cmd = recorder.get_command()                             # :1492
            if cmd == "Calibrate...":                                # :1493-1494
                text2 = text2.replace("\n", " ")
            if cmd == "Convolve...":                                 # :1495-1497
                if not text2.endswith("\n"):
                    text2 += "\n"
            text2 = recorder.fix_string(text2)                       # :1499
            recorder.record_option_value(key, text2)                 # :1500
        return text                                                  # :1502

    def get_text_area1(self):
        """getTextArea1, GenericDialog.java:1638-1641 — the field, for a caller's listener.

        `Convolver.open:437`, `Convolver.save:374`, `Convolver.decodeSquareKernel:170` and
        `Calibrator`'s `open`/`save` are the five live callers in ij1's tree, and every one
        of them is reached from an `actionPerformed` — which is the whole reason the
        accessor exists: a button in a `Panel` the dialog was handed has no other way back
        to the widget. What it hands over here is the `Cell`, because the cell **is** the
        field object (`new_text_field`'s docstring), so `gd.get_text_area1().text = s` is
        ij1's `setText` and `ui/generic_dialog._write_back` is what carries it to Qt.
        """
        return self.text_area1                                       # :1640

    def get_text_area2(self):
        """getTextArea2, GenericDialog.java:1643-1646. `Calibrator.open`/`save` only."""
        return self.text_area2                                       # :1645

    def get_choices(self):
        """getChoices, GenericDialog.java:1624-1626 — `return choice;` and nothing else.

        The `Vector` `addChoice` appends to (`:3133` here), handed back whole. It is the
        only one of ij1's five vector accessors this port has a caller for, and the
        caller is `BatchProcessor.java:137-138`:

            Vector choices = gd.getChoices();
            Choice choice = (Choice)choices.elementAt(1);

        — the **second** choice, *Add macro code:*, which that class then listens to. So
        the accessor is an index into construction order, and construction order is what
        `add_choice` appends in: the elements are `Cell`s and `elementAt(1)` is `[1]`.

        **`addChoice` already returns the cell it made**, which is why this looked for a
        long time like a method with no work to do. It is not the same question. A caller
        that *built* a widget has it; this is for a caller that wants one it did not
        build, or wants it by position rather than by reference — and `BatchProcessor`
        wants the second of two it built in a method whose return value it discarded.
        Transcribed rather than routed around, because the index is ij1's own and a port
        that replaced it with the saved reference would silently keep working if ij1 ever
        inserted a choice above it.
        """
        return self.choice                                           # :1625

    def get_next_boolean(self):
        """getNextBoolean, GenericDialog.java:1340-1352 — the odd one out.

        **Its macro branch reads a bare key's *presence*, not a value** (`:1348-1350`):
        `Macro.getValue` is not called at all. So `"sort use"` ticks both
        `Sort names numerically` and `Use virtual stack`, and **omitting the key is the
        only way to leave one clear** — there is no `false` spelling.

        Which makes `sort=false` a live hazard rather than a curiosity, and it fails
        in the surprising direction: the lookup is for `sort` followed by a **space**,
        so `sort=false` matches nothing and the box comes back **clear**, exactly as
        `sort=true` would. Both spellings say `False`. Harmless in ij1, where
        `Recorder` writes checkbox keys bare; a real trap for PyFiji, whose option
        strings are hand-written — the same shape as the `getValue` lower-casing hazard
        `docs/wayfinder/generic-dialog.md` already records.

        A bare key at the very **end** of the options string does tick, and only
        because `Macro.getOptions` appends a space (`Macro.java:90`). Without that
        padding `key + " "` could never match the last option, so a rule that looks
        local to this method depends on one two files away.

        It then runs `Macro.trimKey` over the **already-trimmed** saved label (`:1349`).
        That is a no-op — `trim_key` truncates at a space or a colon and lower-cases,
        and a saved key has none of the three left — so the `_0` uniquifier
        `saveLabel` applies *is* what gets looked up, and two checkboxes sharing a
        first word do not collide. Written out because the double call reads like it
        might undo the uniquifier, and it does not.

        **The recording call is ABOVE the state read and above the macro branch**
        (`:1344-1345`), which is the one ordering fact in this file that changes what gets
        written down rather than when. `recordCheckboxOption` asks `cb.getState()` for
        itself, so under a macro the recorded value is the **widget's own default** and not
        the value the options string just produced. That is the whole of #155's instrument:
        drive a row with a macro string, and the recorder writes the default a click would
        have found. `docs/wayfinder/recorded-defaults.md` is the reading and
        `docs/wayfinder/recorded-macros.tsv` is what it produced.
        """
        if not self.checkbox:
            return False                                             # :1341-1342
        cb = self.checkbox[self.cb_index]
        if self.recorder_on:                                         # :1344-1345
            self._record_checkbox_option(cb)
        state = cb.state                                             # :1346
        if self.macro:                                               # :1347-1351
            label = self.labels.get(id(cb)) or ""
            key = macro.trim_key(label)                               # :1349
            state = is_match(self.macro_options, key + " ")           # :1350
        self.cb_index += 1
        return state

    def get_next_choice(self):
        """getNextChoice, GenericDialog.java:1384-1399 — the selected *item*."""
        if not self.choice:
            return ""                                                # :1385-1386
        ch = self.choice[self.choice_index]
        item = ch.items[ch.selected]
        if self.macro:                                               # :1389-1394
            label = self.labels.get(id(ch))
            item = macro.get_value(self.macro_options, label, item)
        if self.recorder_on:                                         # :1395-1396
            # **The item, which under a macro is the one the options string named** — the
            # opposite of `get_next_boolean`'s ordering one method up, and the reason the
            # two readers answer different questions about the same drive.
            self._record_option(ch, item)
        self.choice_index += 1
        return item

    def get_next_radio_button(self):
        """getNextRadioButton, GenericDialog.java:1439-1455 — the selected item's label.

        **The empty-vector arm answers `None` and not `""`** (`:1440-1441`), which is the
        odd one out among the six read-backs: `getNextChoice` returns `""` and
        `getNextChoiceIndex` returns `-1`. Transcribed, because `Functions.doDialog`'s
        `getRadioButton` arm returns whatever this gives straight into the macro
        (`Functions.java:4170-4172`) and a `null` there is the language's `null` string.

        **A group with nothing selected answers the four-character string `"null"`**
        (`:1445`), not an empty one and not a `null` — ij1 initialises the local to that
        literal and only overwrites it when `getSelectedCheckbox` found something. A
        `defaultItem` matching no item is how a caller gets there, and
        `macros/Search.txt:27` cannot: its default comes from `:8`'s `"Macros"`, which is
        `:25`'s first item.
        """
        if not self.radio_button_groups:                             # :1440-1441
            return None
        cg = self.radio_button_groups[self.radio_button_index]       # :1442
        self.radio_button_index += 1                                 # :1443
        checkbox = self._selected_radio(cg)                          # :1444
        item = "null"                                                # :1445
        if checkbox is not None:                                     # :1446-1447
            item = checkbox.text
        if self.macro:                                               # :1448-1451
            label = self.labels.get(id(cg))
            item = macro.get_value(self.macro_options, label, item)
        if self.recorder_on:                                         # :1452-1453
            self._record_option(cg, item)
        return item

    def get_next_choice_index(self):
        """getNextChoiceIndex, GenericDialog.java:1402-1436 — the selected *index*.

        The macro branch **mutates the widget** (`:1414`): it selects the named item
        and then reads the index back, so an unrecognised name leaves the selection
        where it was. ij1 detects that by comparing index *and* item — an unchanged
        index with a changed name means the `select` did nothing — and reports it
        through `IJ.error` after asking the `Interpreter` whether the name is a
        variable. PyFiji has no interpreter, so the error is unconditional there,
        which is the same message on the same condition minus one escape hatch.
        """
        if not self.choice:
            return -1                                                # :1403-1404
        ch = self.choice[self.choice_index]
        index = ch.selected
        if self.macro:
            label = self.labels.get(id(ch))
            old_item = ch.items[ch.selected]
            old_index = ch.selected
            item = macro.get_value(self.macro_options, label, old_item)
            if item in ch.items:                                     # :1414
                ch.selected = ch.items.index(item)
            index = ch.selected
            if index == old_index and item != old_item:              # :1416-1423
                IJ.error(self.title,
                         f'"{item}" is not a valid choice for "{label}"')
        if self.recorder_on:                                         # :1426
            default_index = self.default_choice_indexes[self.choice_index]   # :1427
            if not (self.smart_recording and index == default_index):    # :1428
                # **`thisChoice.getSelectedItem()` twice, and the second call is the one
                # that is recorded** (`:1429`, `:1431`) — the local `item` is built and then
                # not used. Transcribed as ij1 has it because the two agree on every path
                # that reaches here and a reader checking would otherwise have to prove it.
                selected = ch.items[ch.selected]                     # :1429
                if not (selected == "*None*" and self.title == "Merge Channels"):    # :1430
                    self._record_option(ch, ch.items[ch.selected])   # :1431
        self.choice_index += 1
        return index

    # -- recording ---------------------------------------------------------
    def _record_option(self, component, value):
        """recordOption, GenericDialog.java:1253-1259 — the private one, not `Recorder`'s.

        Two statements of its own and both matter: an **empty** value becomes the literal
        `[]` (`:1257`), which is `Macro.getValue`'s empty-bracket form and the only way an
        options string can carry a field the user cleared; and the key is looked up in
        `self.labels`, which `_save_label` filled with the **trimmed, uniquified** label.

        `labels==null` returns without recording (`:1254-1255`). This port's table is a dict
        that is never None, so the guard is the emptiness of it — a dialog that added no
        labelled component at all.
        """
        if not self.labels:                                          # :1254-1255
            return
        label = self.labels.get(id(component))                       # :1256
        if value == "":                                              # :1257
            value = "[]"
        recorder.record_option_value(label, value)                   # :1258

    def _record_checkbox_option(self, cb):
        """recordCheckboxOption, GenericDialog.java:1261-1269 — **where `" "` comes from.**

        A checked box records its bare key. An unchecked box records *nothing* — unless it
        is the first thing this command has recorded, in which case it records a single
        space, and `Recorder.recordOption(" ")`'s own first arm (`:523-524`) turns that into
        the whole options string. That is why fifteen rows of `recorded-macros.tsv` read
        `run("Label", " ")` rather than `run("Label")`: a dialog whose first field is an
        unchecked checkbox and which recorded nothing else.

        `Set Measurements...` on specimen b is the same arm seen twice —
        `recorded-macros.tsv:150` is `"  redirect=None decimal=3"`, two spaces, because the
        `" "` went in first and the choice appended `" redirect=None"` after it.
        """
        label = self.labels.get(id(cb))                              # :1262
        if label is not None:                                        # :1263
            if cb.state:                                             # :1264
                recorder.record_option(label)                        # :1265
            elif recorder.get_command_options() is None:             # :1266
                recorder.record_option(" ")                          # :1267
