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
else passing through the same point — `CONTEXT.md`'s twenty-sixth caution, where a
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


NOT TRANSCRIBED, each a named absence rather than a stub: the `Recorder` bracket and
`saveLabel`'s recording gate (`:219-220`, `:774-775`) — the label table is built
unconditionally here, because PyFiji has no `Recorder` to gate on and a table nobody
fills makes the macro branch dead; `addDialogListener` and the whole `PlugInFilter`
preview machinery (`:1169-1173`); sliders, radio buttons, text areas, string fields,
checkbox groups, image panels and `addHelp`; `Prefs.getGuiScale()`'s font derivation
(`:1555-1559`), which ADR 0001 puts out of reach; `centerOnImageJScreen` (`:1566`),
whose measured effect is recorded in `stackwin-geometry.tsv` and which `ui/` applies;
and the `Interpreter` fallbacks in `getNextNumber` and `getNextChoiceIndex`, which read
a macro *variable* where a literal was expected and have nothing to read from.
"""
from __future__ import annotations

from pyfiji.ij1 import macro
from pyfiji.ij1.ij import IJ, d2s
# The *same* class, not a parallel one. `Executer.run` re-raises `NotTranscribed` by
# identity so the UI reports PyFiji's own shortfall in words (`:168-171` of
# executer.py); a second class with the same name would be caught by the
# `except Exception` beside it and filed as an ij1 exception report instead — a
# fidelity lie that looks like faithfulness, which is ADR 0008's phrase for the
# mistake it already avoided once.
from pyfiji.ij1.image_converter import NotTranscribed

# -- java.awt.GridBagConstraints, the four values ij1 actually sets -------------
EAST = 13
WEST = 17
RELATIVE = -1
REMAINDER = 0

# -- the peer model -----------------------------------------------------------
# Measured, `docs/wayfinder/awt-peer-metrics.tsv`. Widths are rules across the swept
# font sizes; heights are values at `Dialog 12`, which is the only size a dialog can
# have (see the docstring).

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

#: `Label`, `Button`, `TextField`, `Checkbox` at `Dialog 12`.
PEER_ROW_HEIGHT = 23
#: What `GridBagLayout` lays a `Choice` out as — `getPreferredSize().height`.
PEER_CHOICE_HEIGHT = 21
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

def label_size(text, measure):
    """`java.awt.Label`'s preferred size. Measured; no ij1 source owns it."""
    return (measure(text) + PEER_TEXT_PAD, PEER_ROW_HEIGHT)


def button_size(text, measure):
    """`java.awt.Button`'s. The same rule as a `Label`, measured separately — two
    peer classes agreeing is worth more than one measured twice."""
    return (measure(text) + PEER_TEXT_PAD, PEER_ROW_HEIGHT)


def text_field_size(columns, measure):
    """`java.awt.TextField(text, columns)`'s. The **text does not enter it.**"""
    return (measure("0") * columns + PEER_TEXTFIELD_PAD, PEER_ROW_HEIGHT)


def choice_size(items, measure):
    """`java.awt.Choice`'s, from the longest item. Height is the *layout* one."""
    widest = max((measure(i) for i in items), default=0)
    return (widest + PEER_CHOICE_PAD, PEER_CHOICE_HEIGHT)


def checkbox_size(text, measure):
    """`java.awt.Checkbox`'s. Not reachable from a built `add*` yet — the metric is
    measured so #40 has it, and `add_checkbox` is a named absence below."""
    return (measure(text) + PEER_CHECKBOX_PAD, PEER_ROW_HEIGHT)


def button_panel_size(labels, measure):
    """The button `Panel` under `FlowLayout(CENTER, hgap, 0)`.

    `sum(widths) + hgap * (n + 1)` — the gap at both ends as well as between, which
    `FlowLayout.preferredLayoutSize` does and which a reading of "gap between items"
    gets wrong by two gaps.
    """
    widths = [button_size(s, measure)[0] for s in labels]
    return (sum(widths) + BUTTON_HGAP * (len(widths) + 1), PEER_ROW_HEIGHT)


def flow_layout_x(panel_width, labels, measure):
    """Where `FlowLayout(CENTER, hgap, 0)` puts each child, left to right.

    Centres the run — `(panel - used) // 2` where `used` counts the gap only
    *between* children. At the panel's own preferred width that lands on `hgap`,
    which is the measured OK at x=5 and Cancel at x=53.
    """
    widths = [button_size(s, measure)[0] for s in labels]
    used = sum(widths) + BUTTON_HGAP * (len(widths) - 1) if widths else 0
    x = (panel_width - used) // 2
    out = []
    for w in widths:
        out.append(x)
        x += w + BUTTON_HGAP
    return out


# -- the cells, and GridBagLayout's two-column anchored case -------------------

class Cell:
    """One `add(component, constraints)` call, with the constraints ij1 set.

    Not an ij1 class. `GenericDialog` holds its components in five `Vector`s and its
    constraints in one mutable `GridBagConstraints` it rewrites before every `add`;
    a snapshot per component is the same information in the shape a layout can read.
    """

    __slots__ = ("kind", "text", "items", "columns", "selected", "children",
                 "gridx", "gridy", "gridwidth", "anchor", "insets",
                 "x", "y", "w", "h", "screen_h")

    def __init__(self, kind, gridx, gridy, gridwidth, anchor, insets,
                 text=None, items=None, columns=None, selected=0, children=()):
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
        self.x = self.y = self.w = self.h = None
        self.screen_h = None

    def preferred_size(self, measure):
        if self.kind == "Label":
            return label_size(self.text, measure)
        if self.kind == "TextField":
            return text_field_size(self.columns, measure)
        if self.kind == "Choice":
            return choice_size(self.items, measure)
        if self.kind == "Checkbox":
            return checkbox_size(self.text, measure)
        if self.kind == "Panel":
            return button_panel_size([c.text for c in self.children], measure)
        raise NotTranscribed(f"no peer metric for a {self.kind}")

    def __repr__(self):
        return (f"<{self.kind} {self.text or self.items!r} "
                f"at {self.x},{self.y} {self.w}x{self.h}>")


#: How many columns ij1's `GenericDialog` uses for a label-and-field dialog. Not a
#: `GridBagLayout` limit — `GridBagLayout` has no fixed column count — but the shape
#: every `add*` here builds: `gridx=0` for the label, `RELATIVE` for the field.
NCOLUMNS = 2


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
    grows them. Nothing measured reaches that — the button panel is 111 px inside a
    226 px span — so rather than invent a distribution rule and dress it as
    transcription, it raises. `CONTEXT.md`'s twelfth caution is about lines that do
    nothing while their comment claims a mechanism; a guessed one is worse.

    Returns `(client_width, client_height)`, with each cell's `x/y/w/h` filled in.
    """
    # -- resolve the column of every cell (GridBagConstraints.RELATIVE) ---------
    rows = {}
    for cell in cells:
        rows.setdefault(cell.gridy, []).append(cell)
    cols = {}
    spans = {}
    for gridy in sorted(rows):
        nxt = 0
        for cell in rows[gridy]:
            col = nxt if cell.gridx == RELATIVE else cell.gridx
            span = (NCOLUMNS - col) if cell.gridwidth == REMAINDER else cell.gridwidth
            cols[id(cell)] = col
            spans[id(cell)] = span
            nxt = col + span

    sizes = {id(cell): cell.preferred_size(measure) for cell in cells}

    # -- column widths: single-column cells only ------------------------------
    col_w = [0] * NCOLUMNS
    for cell in cells:
        if spans[id(cell)] == 1:
            w = sizes[id(cell)][0] + cell.insets[1] + cell.insets[3]
            col_w[cols[id(cell)]] = max(col_w[cols[id(cell)]], w)
    for cell in cells:                                  # the growth ij1 never needs
        span = spans[id(cell)]
        if span > 1:
            need = sizes[id(cell)][0] + cell.insets[1] + cell.insets[3]
            have = sum(col_w[cols[id(cell)]:cols[id(cell)] + span])
            if need > have:
                raise NotTranscribed(
                    f"a {cell.kind} spanning {span} columns needs {need}px where they "
                    f"give {have}px; GridBagLayout's column-growth pass is not "
                    "transcribed because no measured ij1 dialog reaches it")

    # The accumulation is unobservable at two columns, because `col_x[0]` is 0 and so
    # `col_x[1] = col_x[0] + col_w[0]` and `col_x[1] = col_w[0]` agree. A mutation to
    # the latter survives the suite and **cannot** be killed from any dialog ij1's
    # `add*` calls can build, since they only ever produce two columns. Kept in the
    # accumulating form because it is the rule rather than a value that happens to
    # match — `CONTEXT.md`'s twelfth caution asks which of the two a line is, and this
    # one pins the rule; the coincidence is recorded here rather than left to look
    # like coverage.
    col_x = [0] * NCOLUMNS
    for i in range(1, NCOLUMNS):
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
            cell.w, cell.h = w, h
            cell.x = (right - w) if cell.anchor == EAST else left
            cell.y = top + (bottom - top - h) // 2
            cell.screen_h = (PEER_CHOICE_SCREEN_HEIGHT if cell.kind == "Choice"
                             else h)
        # the button panel's children, laid out by its own FlowLayout
        for cell in band:
            if cell.kind == "Panel" and cell.children:
                xs = flow_layout_x(cell.w, [c.text for c in cell.children], measure)
                for child, cx in zip(cell.children, xs):
                    cw, ch = button_size(child.text, measure)
                    child.x, child.y, child.w, child.h = cx, 0, cw, ch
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

        self.number_field = []          # :47, the six Vectors
        self.choice = []
        self.default_values = []
        self.default_text = []
        self.default_choice_indexes = []
        self.labels = {}                # :62, keyed by component
        self.cells = []

        self.nf_index = 0               # :56, the five counters
        self.choice_index = 0
        self.invalid_number = False
        self.error_message = None
        self.was_canceled = False       # :55
        self.was_oked = False
        self.show_dialog_called = False
        self.first_numeric_field = True  # :58
        self._gridy = -1                # `c.gridy++` before the first row
        self.client_size = None

    # -- adding ------------------------------------------------------------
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
        A declared divergence: PyFiji has no `Recorder`, and building the table only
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
        if units is not None:
            raise NotTranscribed(
                "addNumericField's units argument wraps the field in a "
                "FlowLayout(LEFT,0,0) Panel with a second Label "
                "(GenericDialog.java:212-218); no measured dialog uses it")
        if digits is None:                                          # :131-136
            digits = 0 if int(default_value) == default_value else 3
            columns = 8 if digits == 3 else 6
        elif columns is None:
            columns = 6                                             # :143-145
        text = label.replace("_", " ") if "_" in label else label   # :156-158
        field_label = self._make_label(text)

        self._gridy += 1                                            # :165
        self.cells.append(Cell(
            "Label", gridx=0, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=insets(5, 0, 3, 0) if self.first_numeric_field   # :166-169
            else insets(0, 0, 3, 0),
            text=field_label))

        columns -= 2                                                # :184
        if columns < 1:
            columns = 1                                             # :185
        default_string = d2s(default_value, digits)                  # :191
        tf = Cell("TextField", gridx=RELATIVE, gridy=self._gridy, gridwidth=1,
                  anchor=WEST, insets=self.cells[-1].insets,
                  text=default_string, columns=columns)
        self.cells.append(tf)
        self.number_field.append(tf)
        self.default_values.append(float(default_value))             # :203
        self.default_text.append(default_string)                     # :204
        self.first_numeric_field = False                             # :209
        self._save_label(tf, label)
        return tf

    def add_choice(self, label, items, default_item=None):
        """addChoice, GenericDialog.java:736-775.

        Its own insets rule, and it keys off whether **any** choice exists yet rather
        than off a `firstChoice` flag: `(5,0,5,0)` for the first, `(0,0,5,0)` after.
        The measured `insets=5,0,5,0` on the ZProjection choice row is that branch.
        """
        text = label.replace("_", " ") if "_" in label else label
        field_label = self._make_label(text)
        self._gridy += 1                                            # :746
        row_insets = (insets(5, 0, 5, 0) if not self.choice           # :747-750
                      else insets(0, 0, 5, 0))
        self.cells.append(Cell(
            "Label", gridx=0, gridy=self._gridy, gridwidth=1, anchor=EAST,
            insets=row_insets, text=field_label))
        items = list(items)
        if default_item is not None and default_item in items:       # :764-765
            selected = items.index(default_item)
        else:
            selected = 0                                            # :767-767
        ch = Cell("Choice", gridx=RELATIVE, gridy=self._gridy, gridwidth=1,
                  anchor=WEST, insets=row_insets, items=items, selected=selected)
        self.cells.append(ch)
        self.choice.append(ch)
        self.default_choice_indexes.append(selected)                # :773
        self._save_label(ch, label)
        return ch

    def add_checkbox(self, label, default_value):
        """addCheckbox, GenericDialog.java:534 — **not built.**

        `checkbox_size` above has the peer metric, measured, so the arithmetic is
        ready; what is missing is the queue, the `cbIndex` counter and
        `getNextBoolean`'s macro branch, which reads the *presence* of a bare key
        rather than a value and so is not the same parse as the other kinds. Raising
        rather than half-building it, because `ZProjector` reaches this only on the
        hyperstack branch the map still has in fog, and
        [#40](https://github.com/aseeber/PyFiji/issues/40) owns the two dialogs that
        need it for real.
        """
        raise NotTranscribed(
            "addCheckbox (GenericDialog.java:534-618); the peer metric is measured "
            "in checkbox_size but the queue and getNextBoolean are not built")

    # -- showing -----------------------------------------------------------
    def _add_buttons(self):
        """showDialog's button row, GenericDialog.java:1515-1553.

        Two things worth keeping straight. **The order is Windows'** — OK, then No,
        then Cancel, then Help (`:1533-1538`); every other platform reverses it, and
        ADR 0001 pins this arm. And `gridwidth` is `addToSameRowCalled ? REMAINDER :
        2` (`:1551`), so this dialog's panel spans **2** and not `REMAINDER`. The
        distinction is invisible here — a 2-column grid makes them the same span —
        but it is what `REMAINDER` means, and `REMAINDER` really does appear on four
        rows of the Import-Image-Sequence dialog, where it is #40's to reproduce.
        """
        self._gridy += 1                                            # :1548
        panel = Cell("Panel", gridx=0, gridy=self._gridy, gridwidth=2,
                     anchor=EAST, insets=(15, 0, 0, 0),             # :1550-1552
                     children=[Cell("Button", 0, 0, 1, WEST, (0, 0, 0, 0),
                                    text=OK_LABEL),
                               Cell("Button", 0, 0, 1, WEST, (0, 0, 0, 0),
                                    text=CANCEL_LABEL)])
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
        measure = measure or self.measure or (measurer() if measurer else None)
        if measure is None:
            raise ValueError(
                "GenericDialog.layout needs a text measurer: measure(text) -> px. "
                "ui/generic_dialog.py supplies QFontMetrics.horizontalAdvance.")
        self.client_size = arrange_grid(self.cells, measure)
        return self.client_size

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
        if self.macro:                                               # :1509-1512
            return
        self._add_buttons()
        self.layout()
        self.reset_counters()                                        # :1567
        if show_listener is None:
            raise RuntimeError(
                "GenericDialog.show_dialog has no way to show anything: "
                "generic_dialog.show_listener is unset and no macro options are "
                "set for this thread. Install ui/generic_dialog (the application "
                "does) or set macro options (a test does).")
        show_listener(self)                                          # :1568

    def reset_counters(self):
        """resetCounters, GenericDialog.java:1598-1606."""
        self.nf_index = 0
        self.choice_index = 0
        self.invalid_number = False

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
        if text == original:                                         # :1203
            value = default_value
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
                    IJ.error("Macro Error",
                             "Numeric value expected in run() function\n \n"
                             f'   Dialog box title: "{self.title}"\n'
                             f'   Key: "{(label or "").lower()}"\n'
                             f'   Value or variable name: "{text}"')
        self.nf_index += 1                                           # :1233
        return value

    def get_next_choice(self):
        """getNextChoice, GenericDialog.java:1384-1399 — the selected *item*."""
        if not self.choice:
            return ""                                                # :1385-1386
        ch = self.choice[self.choice_index]
        item = ch.items[ch.selected]
        if self.macro:                                               # :1389-1394
            label = self.labels.get(id(ch))
            item = macro.get_value(self.macro_options, label, item)
        self.choice_index += 1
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
        self.choice_index += 1
        return index
