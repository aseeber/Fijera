"""TRANSCRIPTION — ij/plugin/Text.java, the `Fonts` widget, and the two `Colors` statics
only it reads.

120 lines, and the class's own javadoc says it is two doors into one dialog: *"the
Edit/Options/Fonts command and the dialog displayed when you double click on the text
tool"*. **The second door is the first one in disguise**: `Toolbar.mousePressed:1224` computes
a `doubleClick` flag against `DOUBLE_CLICK_THRESHOLD` and its `case TEXT:` at `:1272-1274` is
`IJ.run("Fonts...")` — the menu label, not a `new Text()`. So `SimpleCommands.java:66` is the
**only** site in ij1's whole tree that names this class (`grep -rn "ij.plugin.Text" ij/`
answers with that one line), and everything below is reached through `Edit ▸ Options ▸
Fonts...` whichever way a user asks for it.

`ui/toolbar.py:110`'s `mousePressEvent` has no double-click arm, so this port has the menu
door alone — which costs the dialog nothing and the *toolbar* the eight other cases of that
switch.

WHAT THIS ROW'S COMMITTED CELL SAYS, AND WHY A SECOND REFERENCE HAD TO GRADE IT
===============================================================================
`docs/wayfinder/command-effects.tsv:133` is **`-` on both specimens**, with `ms_a=2` and
`ms_b=1`. That is not the row doing nothing. `SimpleCommands.showFonts:64-69` starts a
`Thread` and returns, so the reference sampled its keys while the new thread was still
inside `getFonts()`; `docs/wayfinder/empty-cells.tsv:23` files the cell as a sampling race
rather than as an identity arm, and `command-effects.md`'s own rule is that `after=-` is
never a passing grade.

**The grade comes from `docs/wayfinder/settle-and-sweep.tsv:17-19` instead**, which is the
same row driven three times through a real Fiji with a settle loop in front of it:

    fixed  16  Fonts...  OK  2  NonBlockingGenericDialog[Fonts]  199  5  stable  0/0/1  none   none   217
    fixed  17  Fonts...  OK  0  NonBlockingGenericDialog[Fonts]  236  5  stable  1/0/1  none   Fonts  179
    fixed  18  Fonts...  OK  0  NonBlockingGenericDialog[Fonts]  262  6  stable  1/0/1  Fonts  Fonts  190

Four facts this port is graded on, each read off a column of that table:

* **the dialog's class and title** — `NonBlockingGenericDialog[Fonts]`, on 3 of 3 drives.
  That is `GUI.newNonBlockingDialog(String)`'s else-arm (`GUI.java:277`), which
  `gui.new_non_blocking_dialog_without_image` already takes unconditionally;
* **the command returns before the window exists** — `ms` of 2, 0 and 0 against
  `latency_ms` of 217, 179 and 190. The thread is what that gap is;
* **the Window menu gains one row** — `wins_after=Fonts` on the second and third drives.

**And one thing the sweep does *not* say, which the first draft of this module read out of
it.** Row 18 answers `wins_after=Fonts` where `wins_before` is already `Fonts`, which looks
like `run:24`'s `gd!=null && gd.isVisible()` arm holding. It is not: that row's `latency_ms`
is 190, and `command_effects.js:2795-2812` only stops that clock on a **new** non-image window
or a **new** dialog sighting. A new dialog arrived, so ij1 took the *else* arm — the dismisser
had closed the previous one and `isVisible()` was false. The count nets to one because the
sweep disposes the old window inside the same drive, after `wins_before` was read, which is
`empty-cells.tsv:23`'s measured note in as many words. **So the guard at `:24` is transcribed
off the source and graded by nothing**, and `run`'s docstring says so where somebody deleting
it would look.

WHAT IS NOT TRANSCRIBED
=======================
* **`Prefs.getLocation(LOC_KEY)` / `Prefs.saveLocation` (`:58`, `:71`).** Neither is called
  here — the same absence `color_picker.py:97-100` and `line_width_adjuster` already carry.
  **Both halves of the reason this bullet used to give have since gone false**: ADR 0022
  superseded ADR 0011's *"no PyFiji file either"* under #646's R3, and
  [#657](https://github.com/aseeber/PyFiji/issues/657) built the location family. What is
  absent is this class's two calls, on ADR 0022's clause that each geometry key arrives
  with the window that writes it. `LOC_KEY` below is this
  row's evidence that it costs the cell nothing: `docs/wayfinder/ij-prefs-audit.md` has rows
  for `.b&c.loc` and `.debug.loc` and **none for `fonts.loc`**, so the team's file has never
  held one, `loc` is null on the reference's own launch, and `:63-66`'s two statements —
  `centerDialog(false)` and `setLocation(loc)` — are skipped there exactly as they are here.
* **`gd.toFront()` (`:25`).** A `java.awt.Window` call with nothing at this layer to make
  it, which is `channels.py:588`'s ruling — *"`getLocation()` is a widget call and this
  module has no widget"*. The **guard** is built, because the guard is what the evidence can
  see; what the arm then does is raise a window that is already up.
* **`IJ.debugMode`'s log (`:59-62`).** `ij1/ij.py` has no `debugMode`, so there is no flag
  to be false — `directory_chooser.py:112-113` states it in those words. `IJ.getScreenSize()`
  inside it is unreached for the same reason.
* **`Toolbar.setForegroundColor` (`:103`).** The one arm of `dialogItemChanged` that
  refuses, and it refuses by a sentence `color_picker.py:49-57` wrote two years of tickets
  ago: `toolbar.FOREGROUND_COLOR` is a module constant read once out of `IJ_Prefs.txt` and
  ij1's setter's tail is a toolbar repaint, a `ColorPicker.update()`, `setRoiColor` and two
  `IJEventListener` notifications. Reading the choice and then not storing it would be a
  control that does nothing, which ADR 0018 §3 is about.
* **the instance half of `TextRoi` (`:33`, `:37-47`, `:92`, `:111-116`).** `roi.py:1001-1003`
  is the ruling: PyFiji's one `Roi` has no text subclass to be an instance of and
  `roi_decoder` refuses the subtype on the way in. So `roi instanceof TextRoi` can only
  answer false, `textRoi` is `None` on every path, and the two blocks guarded by it have no
  object to run on. **This is the largest thing left out and it is the cheapest to be sure
  of**: it is one predicate, decided once, in a file that already decided it.

WHERE THE TWO `Colors` FRAGMENTS LIVE, AND WHY NOT IN A `colors.py`
====================================================================
`colorToString2` (`Colors.java:218-224`) and `getColors(String...)` (`:268-277`) are hosted
here, at the site that reads them, which is `color_picker.color_to_string`'s own rule
quoted back: *"hosted at the site that reads it stops being a rule the moment there are two
sites, and the answer is still not a `colors.py`, because what the two readers share is one
function and not a class."* There is one site for each of these, and it is this file.

`Colors.decode` is **not** respelled: `images_to_stack.decode` is it, hosted there since
that row needed it, and `Colors.getColorName` is `roi_defaults_dialog.get_color_name`. So
`ij.plugin.Colors` is now four fragments in four modules, which is three more than when
`roi_defaults_dialog.py:191-196` first argued the position — and the argument has not had
to change, because each fragment arrived with a reader.

The one thing that *did* change is on the other side of that import:
`roi_defaults_dialog.get_color_name` used to raise on a capitalised default, declaring
`Colors.colors2` an absence *"with no reader"*. `color_to_string2` below is the reader, so
`roi_defaults_dialog.COLORS2` is now a table and that method's third, private overload is
its `capitalized` argument.
"""
from __future__ import annotations

import threading

from pyfiji.ij1 import gui, roi_defaults_dialog, text_roi, toolbar
from pyfiji.ij1.images_to_stack import decode
from pyfiji.ij1.shortfall import NotTranscribed

#: `Text.java:10` — `private static final String LOC_KEY = "fonts.loc";`
#:
#: Declared although both its readers are absent, for `color_picker.LOC_KEY`'s reason: the
#: key is the evidence. `docs/wayfinder/ij-prefs-audit.md` records every key the team's
#: `IJ_Prefs.txt` carries and **this is not one of them**, so `Prefs.getLocation` would
#: answer `null` on the install ADR 0001 pins — which is what makes the absence of `:58`
#: and `:71` cost this row's cell nothing rather than merely cost it nothing observed.
LOC_KEY = "fonts.loc"

#: `Text.java:11` — `{"Plain", "Bold", "Italic", "Bold+Italic"}`, indexed by
#: `java.awt.Font`'s style bits, so position 3 is `BOLD|ITALIC`. The `+` is ij1's spelling
#: and not a join: `Bold+Italic`, no spaces.
STYLES = ("Plain", "Bold", "Italic", "Bold+Italic")

#: `Text.java:12` — `{"Left", "Center", "Right"}`, indexed by `TextRoi.LEFT/CENTER/RIGHT`,
#: which `text_roi.py:62` already declares as `0, 1, 2`. Capitalised here and lower case
#: there, because one is a label and the other is a constant.
JUSTIFICATIONS = ("Left", "Center", "Right")

#: `Text.java:13` — `private static GenericDialog gd`, **a static and not a field**, which
#: is the whole of `run`'s re-invocation guard. One dialog per JVM in ij1 and one per
#: process here; nothing ever clears it, so `gd` stays non-`None` for the rest of the
#: session once the row has been clicked and `GenericDialog.visible` is what decides the
#: arm after that.
gd = None

#: What supplies `GraphicsEnvironment.getLocalGraphicsEnvironment()
#: .getAvailableFontFamilyNames()` (`Text.java:75-76`) — installed by whoever owns a
#: toolkit, `None` until something does.
#:
#: The same seam as `gui.max_window_bounds_listener` and for the same reason it gives:
#: `ij1/` names no Qt, and a hard-coded family list here would be *"a screen rectangle
#: nobody measured"* in another shape. Nothing installs it today — `ui/main_window.py` has
#: no font-database call — so `get_fonts` below answers with ij1's three unconditional
#: logical families and nothing else, and says so rather than looking like a measurement.
#:
#: **What the absence costs is bounded and known**: `Text.java:78-80` adds `SansSerif`,
#: `Serif` and `Monospaced` before the loop and `:83` excludes those three from it, so the
#: platform list can only *lengthen* the Choice, never reorder its head — and
#: `TextRoi.getDefaultFontName()` is `SansSerif`, which is item 0 either way. So the
#: dialog's selected item is right with the seam unset and the item **count** is not.
available_font_families_listener = None


def get_fonts():
    """`Text.getFonts()`, Text.java:74-87 — three logical names, then the platform's.

        String[] fonts = ge.getAvailableFontFamilyNames();
        names.add("SansSerif"); names.add("Serif"); names.add("Monospaced");
        for (int i=0; i<fonts.length; i++) {
            String f = fonts[i];
            if (f.length()<=20 && !(f.equals("SansSerif")||f.equals("Serif")||f.equals("Monospaced")))
                names.add(f);
        }

    **The filter is transcribed and the source is a seam**, which is the split
    `fonts.java_string_bounds_width` makes one module over: the arithmetic is ij1's and the
    measurement is the machine's. `<=20` is a character count on the family name — ij1's
    own way of keeping a drop-down from growing a 60-character foundry string — and the
    three-way exclusion is why the logical families appear once rather than twice.

    `GraphicsEnvironment.getLocalGraphicsEnvironment()` is also the call
    `docs/wayfinder/empty-cells.tsv:23` blames for this row's latency: the three drives in
    `settle-and-sweep.tsv` took 179-217 ms to put the window up, against 2 ms for the
    command itself, and enumerating a desktop's font families is what fills that gap.
    """
    names = ["SansSerif", "Serif", "Monospaced"]                 # :78-80
    if available_font_families_listener is None:
        return names
    for f in available_font_families_listener():                 # :76, :81-82
        if len(f) <= 20 and f not in ("SansSerif", "Serif", "Monospaced"):   # :83
            names.append(f)                                      # :84
    return names                                                 # :86


def color_to_string2(color):
    """`Colors.colorToString2(Color)`, Colors.java:218-224 — `colorToString`'s capital twin.

        if (color == null) return "None";
        String str = getColorName(color, null, true);
        if (str == null) str = "#"+getHexString(color);
        return str;

    The pair differs in two characters of source and in two facts: the sentinel for *no
    colour* is `None` rather than `none`, and the name table is `colors2` rather than
    `colors`. `color_picker.color_to_string` is the other one, three modules away, and its
    docstring explains the `null` default selecting the lower-case table — this is the same
    statement with the flag passed rather than derived, which is why
    `roi_defaults_dialog.get_color_name` grew a third parameter instead of a third
    function.

    **`None` as the default and `capitalized=True` are not redundant.** `:221` tests the
    answer against `null` to decide whether to fall through to hex, so the default has to be
    something no colour can be named; `capitalized` cannot then be derived from it, because
    a `null` default always derives *false*. ij1 solves this with a private overload and
    this solves it with the argument that overload takes.

    `getHexString` (`:229-236`) is `color_to_string`'s, and the same half of it is live: a
    colour in this package is an `(r, g, b)` triple with no alpha, so `%06x` is the only arm
    and `%08x` is named rather than written. Both readers of this function —
    `Text.showDialog:45` and `:48` — pass either `None` or a named colour today, so the hex
    arm is reachable only from an `IJ_Prefs.txt` whose `fcolor` is an unnamed value.
    """
    if color is None:                                            # :219
        return "None"
    name = roi_defaults_dialog.get_color_name(                   # :220
        color, None, capitalized=True)
    if name is None:                                             # :221
        r, g, b = (int(v) for v in color)                        # `:230`, getRGB()
        return "#%06x" % ((r << 16) | (g << 8) | b)              # :222, the opaque arm
    return name                                                  # :223


def get_colors(*more_colors):
    """`Colors.getColors(String...)`, Colors.java:268-277 — the thirteen, with extras first.

        for (String arg: moreColors)
            if (arg!=null && arg.length()>0 && (!Character.isLetter(arg.charAt(0))||arg.equals("None")))
                names.add(arg);
        for (String arg: colors2) names.add(arg);

    **The guard on the varargs is the interesting part and it is a filter, not a check.** An
    extra is kept only if it does *not* start with a letter — i.e. it is a `#rrggbb` string
    — or if it is exactly `"None"`. So `Text.java:53`'s `getColors(colorName)` with
    `colorName` equal to `White` adds **nothing**, because `White` is already in `colors2`
    and would otherwise appear twice; and `:54`'s `getColors("None", fillc)` keeps `None`
    and keeps `fillc` only when it is a hex string. ij1's own javadoc says the arguments
    *"must be either `None` or hex codes starting with `#`"*, and this is the line that
    makes a caller who ignores that silently correct.

    `null` arguments are ignored (`:271`), which is how `:54`'s conditional second argument
    — `!"None".equals(fillc) ? fillc : null` — passes *nothing* when the fill is already
    `None`. Transcribed as the three-term test ij1 writes rather than as the one term this
    row exercises, because the caller one line above exercises a different one.
    """
    names = []
    for arg in more_colors:                                      # :270
        if arg and (not arg[0].isalpha() or arg == "None"):      # :271
            names.append(arg)                                    # :272
    names.extend(roi_defaults_dialog.COLORS2)                    # :274-275
    return names                                                 # :276


#: `Toolbar.setForegroundColor` (`Toolbar.java:937-952`), as a sentence. The same absence
#: `color_picker.py:49-57` names and the same reason: `toolbar.FOREGROUND_COLOR` is a module
#: constant with no setter, and ij1's has a tail — the icon repaint, `ColorPicker.update()`,
#: `setRoiColor` and two `IJEventListener` notifications — that is the real bill.
TOOLBAR_SETTER_ABSENT = (
    "ij.gui.Toolbar.setForegroundColor, which Text.dialogItemChanged:103 calls to store "
    "the colour the Color: choice names (Toolbar.java:937-952). toolbar.FOREGROUND_COLOR "
    "is a module constant read once out of IJ_Prefs.txt and this port has no setter for "
    "it; ij1's writes the field and then repaints every toolbar icon whose macro string "
    "contains C123, calls ColorPicker.update(), setRoiColor and two IJEventListener "
    "notifications")


class Text:
    """`ij.plugin.Text`, Text.java:9-120 — `PlugIn` and `DialogListener` in one class.

    The six instance fields (`:14-21`) are seeded from statics at construction in Java,
    which is **before** `run` and therefore before `showDialog` re-reads four of them. That
    ordering is live rather than cosmetic: `showDialog:35-36` writes two of the statics the
    constructor read, so a second `new Text()` and a reused one see different values.
    """

    def __init__(self):
        """`:14-21` — the field initialisers, which Java runs in declaration order."""
        self.font = text_roi.get_default_font_name()             # :14
        self.font_size = text_roi.get_default_font_size()        # :15
        self.style = text_roi.get_default_font_style()           # :16
        self.justification = text_roi.get_global_justification()  # :17
        self.angle = 0                                           # :18
        self.antialiased = text_roi.is_antialiased()             # :19
        self.color = toolbar.FOREGROUND_COLOR                    # :20
        self.color_name = None                                   # :21
        #: `synchronized` on `run` (`:23`), spelled — and it is **this object's** monitor,
        #: which is the whole finding below.
        self._lock = threading.RLock()

    def run(self, arg):
        """run, Text.java:23-28 — **one guard, and the evidence can see both arms.**

            if (gd!=null && gd.isVisible())
                gd.toFront();
            else
                showDialog();

        **`synchronized` on `:23` is an instance monitor over a static field, so it
        guards nothing**, and that is a finding about ij1 rather than a note about this
        transcription. `IJ.runPlugIn("ij.plugin.Text", "")` constructs a new `Text` per
        click and `SimpleCommands.showFonts:64-69` gives each one its own `Thread`, so two
        clicks lock two different objects and the test-and-assign at `:24`/`:49` is a race
        on `gd` that the keyword cannot see. `self._lock` is that monitor transcribed as it
        is — per instance, therefore never contended — and **not** widened to a module lock,
        which was the first draft and is a worse bug than the one it fixes: `showDialog`
        blocks until the dialog is dismissed, so a module lock turns ij1's unguarded race
        into a deadlock on the second click.

        **`toFront()` is the one statement not written**, and the module docstring says why.
        The *guard* is written, and `visible` is the field that decides it — `gd is not None`
        cannot, because ij1 never nulls the static and the first conjunct is therefore true
        for the rest of a session after one click.

        **Nothing in the evidence grades which arm ij1 took**, and the committed sweep looks
        at first like it does. `settle-and-sweep.tsv:19` is a third drive with
        `wins_before=Fonts` answering `wins_after=Fonts`, where a second registration would
        read `Fonts|Fonts` — but its `latency_ms` is 190, and the loop that produces that
        number (`command_effects.js:2795-2812`) breaks only on a **new** non-image window or
        a **new** dialog sighting. So a new dialog did arrive: the dismisser had closed the
        previous one, `isVisible()` answered false, and ij1 took the *else* arm. The registry
        nets to one because the sweep disposes the old window during the same drive, after
        `wins_before` was read, which is `empty-cells.tsv:23`'s own measured note — *"the
        dismisser destroys the window while ij1's registry can keep the title"*.

        That is worth the paragraph because the first draft of this transcription asserted the
        opposite and built a test on it. A reference that drives a row three times is not the
        same thing as a reference that drives it twice *without* a dismisser in between.
        """
        global gd

        with self._lock:                                         # :23, `synchronized`
            if gd is not None and gd.visible:                    # :24
                return                                           # :25, and see the docstring
            self.show_dialog()                                   # :27

    def show_dialog(self):
        """showDialog, Text.java:30-72 — eight controls, two statics cleared, one listener.

        **`:35-36` run unconditionally and before the `textRoi` block**, which is the shape
        worth keeping: opening the `Fonts` window *resets* the default fill colour to none
        and the default angle to zero for every text ROI made afterwards, whether or not the
        user then touches a control and whether or not they press Close. A reader who moved
        them inside the guard would have a dialog that only resets when a text selection is
        in front.

        `:31-33` and `:37-47` are the instance half of `TextRoi`, which this port does not
        have — the module docstring's fourth absence, ruled at `roi.py:1001-1003`. `fillc`
        therefore stays `"None"`, which is `:34`'s initialiser, and the five fields the
        block would overwrite keep the values `__init__` gave them.

        The control order is load-bearing twice over: `dialogItemChanged` reads the fields
        back positionally through `getNextChoice`/`getNextNumber`/`getNextBoolean`, and a
        macro supplies them by **label**. Both are why `add_choice` is called five times in
        ij1's order rather than in any other.
        """
        global gd

        # `:31-33` — the current image's ROI as a `TextRoi`. Not fetched: `roi.py:1001-1003`
        # rules that this port's one `Roi` has no text subclass, so the result is `None` on
        # every path and `:37`'s guard can only answer false.
        fillc = "None"                                           # :34
        text_roi.set_default_fill_color(None)                    # :35
        text_roi.set_default_angle(0.0)                          # :36
        self.color_name = color_to_string2(self.color)           # :48
        gd = gui.new_non_blocking_dialog_without_image("Fonts")  # :49
        gd.add_choice("Font:", get_fonts(), self.font)           # :50
        gd.add_choice("Style:", STYLES, STYLES[self.style])      # :51
        gd.add_choice("Just:", JUSTIFICATIONS,                   # :52
                      JUSTIFICATIONS[self.justification])
        gd.add_choice("Color:", get_colors(self.color_name), self.color_name)   # :53
        gd.add_choice("Bkgd:",                                   # :54
                      get_colors("None", fillc if fillc != "None" else None),
                      fillc)
        gd.add_slider("Size:", 9, 200, self.font_size)           # :55
        gd.add_slider("Angle:", -90, 90, self.angle)             # :56
        gd.add_checkbox("Antialiased text", self.antialiased)    # :57
        # `:58` `Prefs.getLocation(LOC_KEY)` and `:63-66`'s two statements behind it, and
        # `:59-62`'s `IJ.debugMode` log — the module docstring's first and third absences.
        gd.add_dialog_listener(self)                             # :67
        gd.set_ok_label("Close")                                 # :68
        gd.hide_cancel_button = True                             # :69
        gd.show_dialog()                                         # :70
        # `:71` `Prefs.saveLocation(LOC_KEY, gd.getLocation())` — ADR 0011 forbids the
        # write and `ij1/prefs.py` has no string-keyed setter to make it with.

    def dialog_item_changed(self, dialog, event):
        """dialogItemChanged, Text.java:89-118 — eight reads, four statics, one refusal.

        The read order **is** the add order and `GenericDialog` keeps a separate cursor per
        widget kind, so the five choices come back in the order they were added and the two
        sliders share `getNextNumber`'s. `:94` and `:95` take the *index* where `:93`, `:96`
        and `:97` take the string — four `getNextChoice` calls and two `getNextChoiceIndex`
        over five widgets is ij1's own asymmetry, and swapping any pair would silently read
        the wrong control.

        **`:106` then `:107` is an order a reader has to keep.** `TextRoi.setFont` writes
        `globalJustification = LEFT` (`TextRoi.java:435`) and `setGlobalJustification` puts
        the user's choice back one statement later. Transcribing only the second would look
        identical here and be wrong the moment anything else calls the first.

        **The colour arm refuses**, by `Toolbar.setForegroundColor`'s name — the module
        docstring's fourth absence. It is guarded by `colorName!=null && !colorName2.equals
        (colorName)`, so it is reached only when the user actually changes the `Color:`
        choice; every other control, and opening the dialog at all, stays clear of it.
        `:102`'s `Colors.decode(colorName2, null)` is built (`images_to_stack.decode`) and
        is evaluated first, so the refusal names the statement after the one that works.

        `:111-116`'s four `textRoi` writes are the instance half again, and
        `return true` (`:117`) is unconditional: this dialog never vetoes a value.

        **The refusal is logged and not thrown**, which is `notifyListeners:1859-1863`'s
        doing and not a softening here: ij1 catches anything a `DialogListener` throws,
        beeps, writes `ERROR: … in DialogListener of …` to the Log and carries on down the
        chain. So a user who changes `Color:` gets the sentence and a dialog that is still
        up, which is the behaviour that arm's absence should have.
        """
        # `:90-92` — the instance half, `roi.py:1001-1003`; `textRoi` is `None` here.
        self.font = dialog.get_next_choice()                     # :93
        self.style = dialog.get_next_choice_index()              # :94
        self.justification = dialog.get_next_choice_index()      # :95
        color_name2 = dialog.get_next_choice()                   # :96
        fillc = dialog.get_next_choice()                         # :97
        self.font_size = int(dialog.get_next_number())           # :98
        self.angle = int(dialog.get_next_number())               # :99
        self.antialiased = dialog.get_next_boolean()             # :100
        if self.color_name is not None and color_name2 != self.color_name:   # :101
            decode(color_name2, None)                            # :102
            raise NotTranscribed(                                # :103
                f"PyFiji has no {TOOLBAR_SETTER_ABSENT}, so {color_name2!r} is a colour "
                f"this dialog can read and cannot store")
        text_roi.set_font(self.font, self.font_size, self.style, self.antialiased)   # :106
        text_roi.set_global_justification(self.justification)    # :107
        fill_color = decode(fillc, None)                         # :108
        text_roi.set_default_fill_color(fill_color)              # :109
        text_roi.set_default_angle(self.angle)                   # :110
        # `:111-116` — the instance half, as above.
        return True                                              # :117
