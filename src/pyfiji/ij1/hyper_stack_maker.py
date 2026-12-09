"""TRANSCRIPTION — ij/plugin/HyperStackMaker.java, both of its menu rows.

173 lines, **two** menu rows, and ij1's own class comment names one of them: *"This plugin
implements the File/New/Hyperstack command"* (`:8`).

    File ▸ New ▸ Hyperstack...                ij.plugin.HyperStackMaker   IJ_Props.txt:26
    Image ▸ Hyperstacks ▸ New Hyperstack...   ij.plugin.HyperStackMaker   IJ_Props.txt:185

for [#370](https://github.com/aseeber/PyFiji/issues/370). Both rows run. No Fiji was
launched to answer them, and what decided the ticket was two digests already committed in
the cell. Findings: `docs/wayfinder/hyper-stack-maker-rows.md`.

THE CELL IS THE ARM WHOSE CHECKBOX IS CLEAR, AND TWO OF ITS DIGESTS SAY SO
==========================================================================
`docs/wayfinder/macro-fork.tsv:5` and `:208` already file both rows as
`checkbox+get-options`, `structural:checkbox@HyperStackMaker.showDialog:67`, with the two
arms written out as *checkbox=all unticked* against *checkbox=the shipped defaults* and the
note **one arm of two**. That is #144's static reading. Which arm the cell holds is a
different question, and this class is one where the two arms produce different **pixels**,
so the committed cell can answer it:

    img.px=4f8e0067   img.labels=c9b4c75d   img.ovl=none    (command-effects.tsv:5, :208)

`img.px` is `stackDigest` — SHA-256 over every plane's bytes, first four hex
(`tools/command_effects.js:1197-1203`) — and SHA-256 of 400·300·60 **zero** bytes is
`4f8e0067`. `img.labels` is `labelsDigest`, SHA-256 of `"|" + getSliceLabel(i)` down the
stack (`:1204-1210`), and `"|null"` sixty times over is `c9b4c75d`. Both match to the byte,
so the recorded run produced an all-black hyperstack with **no slice labels** — which is
`label=false`, the third of `showDialog`'s answers the macro layer forces
(`the-macro-fork.md` §3: *every checkbox of every dialog in the whole run read false*). The
labelled arm's labels are `"1,1,1"`, `"2,1,1"`, … and digest `795c8580`; that string is what
`new-image-reference.tsv:776-778` records for the same arm at 5x3.

So the cell grades `type2 = "8-bit color"`: `IJ.createImage`'s seven-argument door appends
`black` (`IJ.java:2338-2339`), `FILL_BLACK` zeroes 60 planes, `setDimensions(3,4,5)` and a
`CompositeImage` wrap at `IJ.COLOR` follow, and the window is shown under a one-shot
`WindowManager.checkForDuplicateName`. Every one of those five is built here.

AND THE DIALOG'S OWN DEFAULT IS THE OTHER ARM
=============================================
`defaults` is `"8-bit Color 400 300 3 4 5 1"` (`:10`) and the eighth field **is** `label`
(`:32-33`), so a click that opens the dialog and presses OK without touching anything takes
`type2 += " ramp label"` at `:37-38` and reaches `HyperStackMaker.labelHyperstack` — which
`label_hyperstack` below used to refuse, naming `java.awt.Graphics2D`'s own rasterisation.
It runs now: #370's second half measured the 24 px SansSerif row of the glyph atlas that
`:119`'s font needs, and that was the whole of the shortfall. So the row's own shipped
default and the harness's arm are both buildable, and the two differ only in the pixels.

`BUILT_LABELS` says both labels run, and `ij1/commands.py:282-288` is where that
instrument's limit was written down first: it is keyed on the label, so it can say nothing
about an arm that a *gesture* selects. This is the same limit with a checkbox in the
gesture's place, and the difference is that a checkbox is reachable from a click where
`IJ.altKeyDown()` never is. Said here rather than left to be discovered, because a reader
who ticks the box gets a refusal on a row the survey calls built.

WHAT THE TWO ROWS NEEDED THAT PYFIJI DID NOT HAVE
==================================================
Three things, and none of them is arithmetic:

* **`Prefs.get("hyperstack.new", …)`** — `prefs.HYPERSTACK_NEW`, a dotted key by
  `Prefs.set`'s own `KEY_PREFIX` (`Prefs.java:226-233`), read per call rather than at class
  load because `run` reads it every time and `:48-51` writes it back.
* **`ij.util.Tools.split(String)`** — the one-argument overload, which is
  `split(str, " \t\n\r")` (`Tools.java:244-246`). `duplicator.split` is the two-argument one
  already transcribed, and its docstring's rule is that each caller spells the delimiters it
  wants; this one spells ij1's default set.
* **The dialog** (`:54-88`), nine widgets, two clamps and an error — the thing
  `ij1/commands.py`'s Alt-arm refusal said was missing while `IJ.create_image_hyperstack`
  built the shapes (#93).

The arithmetic was already here and is not re-spelled: `:45` is one call to
`IJ.create_image_hyperstack`, `:46-47` are `window_manager`'s one-shot and `ImagePlus.show`,
and `new_image.open_image_window` reaches the same pair from `File ▸ New ▸ Image...`.

THREE DOORS ONTO THIS CLASS, AND THE THIRD IS NOT A ROW
========================================================
`Commands.java:19-20` sends `File ▸ New ▸ Image...` here when Alt is held, so the class has
two rows and one gesture. `ij1/commands.py`'s `new` refused that arm by name; it now runs
it, which is the refusal this ticket retires rather than moves. `IJ.alt_key_down()` is still
false for every PyFiji gesture, so nothing on screen changes — what changes is that the
sentence promising a ticket has had its ticket.

AND `labelHyperstack` IS NOW THE FOURTH
=======================================
`:90-171` is transcribed (`label_hyperstack`), so the whole class is. It needed one thing
that was not arithmetic either: `:119`'s `new Font("SansSerif",Font.PLAIN,24)`, the one
24 px literal in the pinned tree. `:131`'s `ip.drawString(text, 5, yloc+27)` goes through
`ImageProcessor.drawString2` (`ImageProcessor.java:1439-1467`), which `image_processor`
transcribes over a *measured* glyph atlas rather than rasterising — and the atlas stopped at
18 px. `tools/glyph_pixels_reference.js`' `SIZES` now ends `…, 18, 24`
(`docs/wayfinder/glyph-pixels-env.tsv:7`, 24 atlas rows and 5376 glyphs), which is the whole
of what #370's second half did.

Nothing in this module is refused now.
"""

from __future__ import annotations

from pyfiji.ij1 import (composite_image, duplicator, generic_dialog, macro, prefs,
                        results_table)
from pyfiji.ij1.ij import IJ

#: `:10` — a `private static String` that nothing in the class assigns, so it is ij1's
#: shipped default rather than a remembered value. Eight fields: type, display mode, width,
#: height, channels, slices, frames, and **label as `1`** — which is why the dialog opens
#: with `Label images` ticked on an install whose `IJ_Prefs.txt` has never carried the key.
#: `docs/wayfinder/prefs-reference.txt` is the team's file and does not carry it, so this
#: string is what their Fiji opens on too.
DEFAULTS = "8-bit Color 400 300 3 4 5 1"

#: `:11`, the `Type:` choice list. Not `new_image.TYPES`, which is the same four words on a
#: different class: `NewImage`'s are parsed back by `startsWith("8")` and this one's are
#: passed to `IJ.createImage` as a type *string*, so the two lists are read by different
#: code and only look like one constant.
TYPES = ("8-bit", "16-bit", "32-bit", "RGB")

#: `:12`, the `Display mode:` choice list. Each word becomes a lower-case word appended to
#: the type string at `:39-44`, and `IJ.create_image_hyperstack` then reads two of the three
#: back out — `composite` and `grayscale`. `Color` is the default and the one the door
#: reaches by falling through (`IJ.java:2342-2346`), so the word is appended and never read.
MODES = ("Composite", "Color", "Grayscale")

#: `:13`'s `private static String title = "HyperStack"`, and it is the only static this
#: class writes: `showDialog` stores the `Name:` field into it at `:71`, so a second
#: hyperstack in one session opens on the first one's name. Held in a dict for the reason
#: `new_image.STATICS` gives — a test can put it back in one line.
STATICS = {"title": "HyperStack"}                             # :13


def reset_statics() -> None:
    """Not ij1's — a JVM-lifetime static has no reset and tests need one.

    `new_image._load_statics` and `gel_analyzer.reset_statics` are the same shape, and the
    argument is `duplicator.reset_statics`': a suite that could not clear these would have
    every case depending on the order the cases ran in.
    """
    STATICS["title"] = "HyperStack"


def _narrow(value: float) -> int:
    """Java's `(int)` on a `double` — JLS §5.1.3, as `:27-32` applies it six times.

    Truncation toward zero is `int()`, and the two other arms are not: `(int)NaN` is **0**
    in Java where Python raises `ValueError`, and `(int)` of an infinity saturates at
    `Integer.MAX_VALUE`/`MIN_VALUE` where Python raises `OverflowError`. Both are reachable
    here and only from the preference file — `Tools.parseDouble` hands back whatever
    `Double.parseDouble` accepted, and it accepts `NaN` and `Infinity` — so a hand-edited
    `.hyperstack.new=8-bit Color NaN 300 3 4 5 1` is a 0-wide image in ij1 and would have
    been a traceback here. `float_processor.java_float` is the same JLS section from the
    other end.
    """
    if value != value:                                        # NaN
        return 0
    if value >= 2147483647.0:
        return 2147483647
    if value <= -2147483648.0:
        return -2147483648
    return int(value)


class HyperStackMaker:
    """HyperStackMaker, HyperStackMaker.java:9-173. A `PlugIn`: `run(arg)` and a dialog.

    Both menu rows carry an empty argument (`IJ_Props.txt:26`, `:185`), so `run` does not
    dispatch on it at all — the two rows are one code path and differ only in where the
    label is drawn. `MENU_ROWS` below is the declaration the registry walk reads.
    """

    def __init__(self):
        #: `:14-16`'s instance fields. Declared here rather than assigned only inside `run`
        #: so that a reader of `show_dialog` can see what it reads and writes; ij1's are
        #: `private` fields of the same lifetime.
        self.type = TYPES[0]
        self.mode = MODES[1]
        self.width = 400
        self.height = 300
        self.c = 3
        self.z = 4
        self.t = 5
        self.label = True

    def run(self, arg):
        """run(String), HyperStackMaker.java:18-52 — **eight fields out of one string**.

            String defaults2 = Prefs.get("hyperstack.new", defaults);
            if (Macro.getOptions()!=null)
                defaults2 = defaults;
            String[] prefs = Tools.split(defaults2);
            if (prefs.length<8)
                prefs = Tools.split(defaults);
            …
            int labelInt = (int)Tools.parseDouble(prefs[7], 1);
            label = labelInt==1?true:false;
            if (!showDialog())
                return;
            String type2 = type;
            if (label)
                type2 += " ramp label";
            …
            ImagePlus imp = IJ.createImage(title, type2, width, height, c, z, t);
            WindowManager.checkForDuplicateName = true;
            imp.show();

        **The preference is a whole dialog in one string**, split on whitespace, and every
        field after the first two is parsed with a per-field default — so a truncated or
        reordered value degrades field by field rather than failing. The `length<8` guard at
        `:23-24` is the only whole-string fallback, and it fires on a *short* string and not
        on a malformed one: `"x y z"` is three fields and re-reads `DEFAULTS`, while
        `"8-bit Color a b c d e f"` is eight and comes back 400x300x3/4/5 through six
        `parseDouble` defaults that happen to equal the shipped ones.

        **`Macro.getOptions()!=null` is read twice for two different reasons** (`:20`,
        `:48`). At the top it throws the *preference* away, so a macro-driven hyperstack is
        built from `DEFAULTS` whatever the file remembers; at the bottom it suppresses the
        write-back, so the same run does not move what the next click opens on. That pair is
        `NewImage`'s `if (!IJ.isMacro())` guard (`NewImage.java:436`) done with the other
        predicate — and the two are not the same predicate, which `IJ.is_macro`'s docstring
        is about.

        **`label` is compared to 1 and not tested for truth** (`:33`): `labelInt==1`, so a
        file holding `2` clears the box where `!=0` would have set it.

        `arg` is unused because both rows carry an empty one; it is in the signature because
        `PlugIn.run` has it and `executer` calls it positionally.
        """
        from pyfiji.ij1.window_manager import WindowManager

        defaults2 = prefs.get(prefs.HYPERSTACK_NEW)           # :19
        if macro.get_options() is not None:                   # :20
            defaults2 = DEFAULTS                              # :21
        # `Tools.split(String)` is `split(str, " \t\n\r")` (`Tools.java:244-246`); the
        # two-argument overload is transcribed once, in `duplicator`.
        parts = duplicator.split(defaults2, " \t\n\r")        # :22
        if len(parts) < 8:                                    # :23
            parts = duplicator.split(DEFAULTS, " \t\n\r")     # :24
        self.type = parts[0]                                  # :25
        self.mode = parts[1]                                  # :26
        self.width = _narrow(results_table.parse_double(parts[2], 400))    # :27
        self.height = _narrow(results_table.parse_double(parts[3], 300))   # :28
        self.c = _narrow(results_table.parse_double(parts[4], 3))          # :29
        self.z = _narrow(results_table.parse_double(parts[5], 4))          # :30
        self.t = _narrow(results_table.parse_double(parts[6], 5))          # :31
        label_int = _narrow(results_table.parse_double(parts[7], 1))       # :32
        self.label = label_int == 1                           # :33
        if not self.show_dialog():                            # :34
            return                                            # :35
        type2 = self.type                                     # :36
        if self.label:                                        # :37
            type2 += " ramp label"                            # :38
        if self.mode == "Composite":                          # :39
            type2 += " composite"                             # :40
        elif self.mode == "Color":                            # :41
            type2 += " color"                                 # :42
        elif self.mode == "Grayscale":                        # :43
            type2 += " grayscale"                             # :44
        imp = IJ.create_image_hyperstack(STATICS["title"], type2, self.width,
                                         self.height, self.c, self.z, self.t)   # :45
        WindowManager.check_for_duplicate_name = True         # :46
        imp.show()                                            # :47
        if macro.get_options() is None:                       # :48
            defaults2 = "%s %s %d %d %d %d %d %s" % (
                self.type, self.mode, self.width, self.height,
                self.c, self.z, self.t, "1" if self.label else "0")    # :49
            prefs.set(prefs.HYPERSTACK_NEW, defaults2)        # :50
        return imp

    def show_dialog(self):
        """showDialog, HyperStackMaker.java:54-88 — **nine widgets, three clamps, one error**.

            String options = IJ.isMacro()?Macro.getOptions():null;
            if (options!=null && options.contains("title="))
                Macro.setOptions(options.replace("title=", "name="));
            GenericDialog gd = new GenericDialog("New Hyperstack...");
            gd.addStringField("Name:", title, 12);
            gd.addChoice("Type:", types, type);
            gd.addChoice("Display mode:", modes, mode);
            gd.addNumericField("Width:", width, 0, 5, "pixels");
            …
            gd.addCheckbox("Label images", label);
            gd.showDialog();
            if (gd.wasCanceled())
                return false;
            …
            if (c<1) c=1;
            …
            if (width<1 || height<1) {
                IJ.error("New Image", "Width and height must be >0");
                return false;
            } else
                return true;

        **The first two lines rewrite the caller's own options string** (`:55-57`), and they
        are the reason this dialog's name field is `name=` and not `title=`: a macro that
        says `title=` would otherwise be read by no widget at all, because `getNextString`
        keys on the field's label. `Macro.setOptions` writes the table this thread reads, so
        the rewrite is visible to every `getNext*` below it and to nothing else.

        **Three clamps up and one refusal**, which is `NewImage.showDialog`'s split
        (`:432-434`) with three more fields on the clamping side: `c`, `z` and `t` below 1
        become 1 (`:77`, `:79`, `:81`), and a width or height below 1 is an `IJ.error` and a
        `False`. So `0` frames is one frame and `0` pixels wide is a refused row — two
        answers to the same shape of bad input, three lines apart, exactly as
        `new_image.NewImage.show_dialog` records for its own pair.

        **`Label images` is read last and is the fork this ticket is about.** Under macro
        options `getNextBoolean` reads the key's *presence* and throws the checkbox's own
        state away (`GenericDialog.java:1340-1352`), so the measured cell's `label` is false
        whatever `:32` parsed; under a click it is whatever the box says, and the box opens
        ticked.

        **There is no write-back here**: ij1 stores nothing in `showDialog` except `title`
        (`:71`), and `run` does the preference write at `:48-51` after the image exists. So a
        cancelled dialog leaves both the static title and the preference where they were.
        """
        options = macro.get_options() if IJ.is_macro() else None    # :55
        if options is not None and "title=" in options:             # :56
            macro.set_options(options.replace("title=", "name="))   # :57
        gd = generic_dialog.GenericDialog("New Hyperstack...")      # :58
        gd.add_string_field("Name:", STATICS["title"], 12)          # :59
        gd.add_choice("Type:", TYPES, self.type)                    # :60
        gd.add_choice("Display mode:", MODES, self.mode)            # :61
        gd.add_numeric_field("Width:", self.width, 0, 5, "pixels")  # :62
        gd.add_numeric_field("Height:", self.height, 0, 5, "pixels")   # :63
        gd.add_numeric_field("Channels (c):", self.c, 0, 5, "")     # :64
        gd.add_numeric_field("Slices (z):", self.z, 0, 5, "")       # :65
        gd.add_numeric_field("Frames (t):", self.t, 0, 5, "")       # :66
        gd.add_checkbox("Label images", self.label)                 # :67
        gd.show_dialog()                                            # :68
        if gd.was_canceled:                                         # :69
            return False                                            # :70
        STATICS["title"] = gd.get_next_string()                     # :71
        self.type = gd.get_next_choice()                            # :72
        self.mode = gd.get_next_choice()                            # :73
        self.width = _narrow(gd.get_next_number())                  # :74
        self.height = _narrow(gd.get_next_number())                 # :75
        self.c = _narrow(gd.get_next_number())                      # :76
        if self.c < 1:                                              # :77
            self.c = 1
        self.z = _narrow(gd.get_next_number())                      # :78
        if self.z < 1:                                              # :79
            self.z = 1
        self.t = _narrow(gd.get_next_number())                      # :80
        if self.t < 1:                                              # :81
            self.t = 1
        self.label = gd.get_next_boolean()                          # :82
        if self.width < 1 or self.height < 1:                       # :83
            IJ.error("New Image", "Width and height must be >0")    # :84
            return False                                            # :85
        return True                                                 # :87


#: `CompositeImage.java:15` — `public static final Color[] colors`, read here at `:115-118`
#: and nowhere else in this class. **Eight slots, seven colours**: entries 3 and 7 are both
#: `Color.white`, so an eight-channel RGB hyperstack labels channels 4 and 8 identically.
#: Aliased rather than restated because `composite_image.COLORS` is where the constant lives
#: and `:115`'s guard is on that array's own `length`.
COMPOSITE_COLORS = composite_image.COLORS                     # CompositeImage.java:15

#: `:135-136`'s `yloc += 30` and `int size = 20` as the four boxes' grid: the `k` of
#: `setRoi(size*k, yloc, size, size)` at `:137`, `:139`, `:141` and `:143`. **Odd multiples
#: only**, so the boxes are 20 px wide with a 20 px gap and the last one ends at x=160 — a
#: 180-wide plane holds all four and a narrower one clips the right-hand ones away.
EMBED_SIZE = 20                                               # :136
EMBED_COLUMNS = (1, 3, 5, 7)                                  # :137, :139, :141, :143

#: `:149-152`'s four-line `msg`, trailing newline included — `TextRoi` splits on `\n` and the
#: trailing one is what makes this a four-line box rather than a three-line one with a tail.
HELP_MESSAGE = ("Press shift-z (Image>Color>Channels Tool)\n"
                "to open the \"Channels\" window, which will\n"
                "allow you switch to composite color mode\n"
                "and to enable/disable channels.\n")           # :149-152


def _pad(n: int, digits: int) -> str:
    """`IJ.pad(int, int)`, IJ.java:1053-1059 — left zero-fill, and it never truncates.

        String str = ""+n;
        while (str.length()<digits) str = "0"+str;

    A number already `digits` long comes back unchanged, so `IJ.pad(1000, 3)` is `"1000"`
    and a 1000-plane hyperstack's `i=` field is four characters where `c=` is three.
    `roi_manager._pad_zeros` is the same six lines; this one is local because
    `hyper_stack_maker` importing `roi_manager` would pull the whole manager in for a loop.
    """
    s = str(int(n))
    while len(s) < digits:                                    # IJ.java:1056-1057
        s = "0" + s
    return s


def label_hyperstack(imp):
    """labelHyperstack, HyperStackMaker.java:90-171 — **four kinds of write per plane**.

        stack.setSliceLabel("\\""+channel+","+slice+","+frame+"\\"", i);   // :103-104
        ip.setColor(Color.black); ip.setRoi(0,0,width,yloc); ip.fill();  // :109-113
        ip.drawString(text, 5, yloc+27);                                // :131
        ip.setValue(channel); ip.setRoi(size,yloc,size,size); ip.fill(); // :137-144
        imp.setOverlay(overlay);                                        // :170

    **The `drawString` is what kept this refusing, and #370's answer was a measurement
    rather than an argument.** `ImageProcessor.drawString` reaches `drawString2`
    (`ImageProcessor.java:1439-1467`), which allocates a `BufferedImage`, takes a
    `Graphics2D`, turns on `Java2.setAntialiasedText`, draws the string and reads the
    rasterised pixels back into the processor — `java.awt.Graphics2D`'s own rasterisation.
    `image_processor.draw_string` has transcribed that composite since #563 by reading a
    *measured* glyph atlas instead of rasterising; the only thing missing here was the
    atlas's 24 px row, because `:119`'s `new Font("SansSerif",Font.PLAIN,24)` is the one
    literal in the pinned tree at that size. `tools/glyph_pixels_reference.js`' `SIZES` now
    carries it (`glyph-pixels-env.tsv:7`), and nothing else about this method was ever the
    obstacle.

    **Two bands black, one 25-pixel strip untouched.** `:110-113` fills `0..yloc` and
    `yloc+25..height`, which on the shipped 400x300 leaves rows 30..54 of the ramp showing
    behind the text. On `new-image-reference.tsv:776-778`'s 5x3 geometry `yloc=30` is past
    the bottom, so `setRoi` clips the first band to the whole plane and the second to
    nothing: that is why row 776's `slices_md5` is `3449c9e5|3449c9e5`, **the same digest as
    the unlabelled 8-bit rows at `:759`**, and why the one committed measurement of this
    method cannot see the `drawString` at all. It still pins the part that survives: the
    slice labels are `"1,1,1"`, `"2,1,1"`, … **with the quotes inside the string**, digest
    `795c8580` down a 3/4/5 stack against the `c9b4c75d` of the sixty `null`s
    `command-effects.tsv:5` records. `tests/test_hyper_stack_maker_labels.py` grades the
    400x300 case the reference cannot reach.

    **`setValue` and `setColor` are not the same setter, and `:137-144` alternates them**
    eight times. `setValue(channel)` is `fill_value` — the raw number, clamped per depth —
    so the embedded squares carry 1, 2, 3 … literally on 8-, 16- and 32-bit. `setColor(
    Color.white)` is `color_value`, which goes through `getBestIndex` and then back out
    through the *display range* on 16- and 32-bit (`ShortProcessor.java:987-1000`), so the
    outline of a 16-bit square is not 65535 and not 255 but whatever that range maps 255 to.
    Both are one call each here because `Plane` is frozen (ADR 0007).

    **The text is not always the `c=…, z=…, t=…` one** (`:122-123`): a stack that is not a
    hyperstack gets `IJ.pad(i,4)` alone, four characters wide. And the `TextRoi`'s position
    forks on a *different* predicate one line later (`:126`) — `hyperstack || c>1`, so a
    `c=2, z=1, t=1` stack is not a hyperstack by `isHyperStack` (three dimensions, not four)
    yet still gets a `(c, z, t)` position on a bare `i` label.

    `imp.setOverlay(overlay)` at `:170` is the single write outside the loop; the help
    `TextRoi` at `:148-158` is added on the first plane only, and only when the image is a
    hyperstack that is not RGB — the one case where the Channels tool has anything to say.
    """
    from pyfiji.ij1 import image_processor as ip_mod           # noqa: PLC0415
    from pyfiji.ij1 import image_stack, overlay as overlay_mod, text_roi   # noqa: PLC0415

    width = imp.width                                         # :91
    height = imp.height                                       # :92
    c = imp.n_channels                                        # :93
    z = imp.n_slices                                          # :94
    t = imp.n_frames                                          # :95
    stack = image_stack.stack_of(imp)                         # :96
    overlay = overlay_mod.Overlay()                           # :97
    n = stack.size()                                          # :98
    channel, slice_, frame = 1, 1, 1                          # :99
    rgb = imp.bit_depth() == 24                               # :100
    hyperstack = imp.is_hyperstack()                          # :101
    for i in range(1, n + 1):                                 # :102
        label = '"%d,%d,%d"' % (channel, slice_, frame)       # :103
        stack.set_slice_label(label, i)                       # :104
        # ij1 has one label array and `getStack()` hands it over; ADR 0007 splits it in two
        # and keeps the canonical copy on the image (`image_stack.stack_of`'s own note), so
        # `:104` is written through both doors. `ImagePlus.set_slice_label` is the second,
        # and skipping it left `new-image-reference.tsv`'s `labels` column reading `~|~`
        # where ij1 records `"1,1,1"|"1,2,1"`.
        imp.set_slice_label(label, i)
        yloc = 30                                             # :105
        IJ.show_progress_index(i, n)                          # :106
        ip = stack.get_processor(i)                           # :107
        # `:108` — `ip.setAntialiasedText(true)`, which is a *request*: `:1592-1595`'s gate
        # grants it to an RGB processor and to an 8-bit one whose display range is 0..255,
        # and `setupFontMetrics` clears it outright for 16- and 32-bit (`:1406-1407`). So
        # the 24 px text is antialiased on the 8-bit and RGB arms and aliased on the other
        # two, from one unconditional call.
        antialiased = ip_mod.antialiased_text(ip, 24, True)   # :108
        black = ip_mod.color_value(ip, (0, 0, 0))             # :109
        band = ip_mod.set_roi(ip, (0, 0, width, yloc))        # :110
        ip = ip_mod.fill(ip, band, black)                     # :111
        band = ip_mod.set_roi(ip, (0, yloc + 25, width,
                                   height - (yloc + 25)))     # :112
        ip = ip_mod.fill(ip, band, black)                     # :113

        if rgb and channel <= len(COMPOSITE_COLORS):          # :115
            ink = COMPOSITE_COLORS[channel - 1]               # :116
        else:                                                 # :117
            ink = (255, 255, 255)                             # :118
        # `:119-120` — `new Font("SansSerif",Font.PLAIN,24)` and `ip.setFont(font)`. The
        # triple is the argument `draw_string` and `text_roi.create` each take.
        font = ("SansSerif", "PLAIN", 24)                     # :119-120
        text = "c=%s, z=%s, t=%s, i=%s" % (_pad(channel, 3), _pad(slice_, 3),
                                           _pad(frame, 3), _pad(i, 4))   # :121
        if not hyperstack:                                    # :122
            text = _pad(i, 4)                                 # :123
        roi = text_roi.create(5, yloc - 28, text, font)       # :124
        roi.stroke_color = (255, 255, 255)                    # :125
        if hyperstack or c > 1:                               # :126
            roi.set_position(channel, slice_, frame)          # :127
        else:                                                 # :128
            roi.set_position(i)                               # :129
        overlay.add(roi)                                      # :130
        ip, _cy = ip_mod.draw_string(ip, text, 5, yloc + 27, 24, "PLAIN",
                                     antialiased=antialiased, color=ink)   # :131

        if not rgb:                                           # :133
            # `:134` — ij1's own comment: embed channel, slice, frame and stack index into
            # pixel data. The four values are read back by `tests/test_hyper_stack_maker_
            # labels.py` the same way a user would, off the squares.
            yloc += 30                                        # :135
            size = EMBED_SIZE                                 # :136
            white = ip_mod.color_value(ip, (255, 255, 255))
            for k, value in zip(EMBED_COLUMNS, (channel, slice_, frame, i)):
                box = ip_mod.set_roi(ip, (size * k, yloc, size, size))     # :137
                ip = ip_mod.fill(ip, box, ip_mod.fill_value(ip, value))    # :137
                ip = ip_mod.draw_rect(ip, size * k, yloc, size, size, white)   # :138

        yloc = 90                                             # :147
        if i == 1 and hyperstack and not rgb:                 # :148
            msg = HELP_MESSAGE                                # :149-152
            help_font = ("SansSerif", "PLAIN", 14 if imp.width > 399 else 12)   # :153
            help_roi = text_roi.create(25, yloc, msg, help_font)   # :154
            help_roi.stroke_color = (255, 255, 255)           # :155
            help_roi.set_position(0, 1, 1)                    # :156
            overlay.add(help_roi)                             # :157
        # ij1's processor hands back the stack's own array, so every write above has already
        # landed; a frozen `Plane` cannot, so the plane goes back by hand (ADR 0007).
        #
        # **In place, and `set_pixels` would have been wrong.** `image_stack.stack_of`'s
        # docstring is explicit that the slices are *views into the image's own plane
        # source*; `setPixels` swaps the slot for a fresh array, which detaches the view and
        # leaves `imp.planes` holding the unlabelled pixels. That is invisible through the
        # `Stack` and visible through every other reader — `new-image-reference.tsv`'s `ij7`
        # rows read `imp.plane(c,z,t)` and are what caught it.
        stack.get_pixels(i)[...] = ip.pixels
        channel += 1                                          # :159
        if channel > c:                                       # :160
            channel = 1                                       # :161
            slice_ += 1                                       # :162
            if slice_ > z:                                    # :163
                slice_ = 1                                    # :164
                frame += 1                                    # :165
                if frame > t:                                 # :166
                    frame = 1
    imp.set_overlay(overlay)                                  # :170


#: Both rows, both props entries, both with an empty argument — `File ▸ New` and
#: `Image ▸ Hyperstacks` are built from `IJ_Props.txt` and neither label is one of
#: `Menus.java`'s imperative rows. Two submenus and one class is why
#: [#370](https://github.com/aseeber/PyFiji/issues/370) is a class ticket rather than two
#: submenu ones (ADR 0014's unit).
MENU_ROWS = {
    "Hyperstack...": "",                                    # IJ_Props.txt:26
    "New Hyperstack...": "",                                # IJ_Props.txt:185
}
MENU_COMMAND = HyperStackMaker

#: Both of `MENU_ROWS`' labels run. A label in `MENU_ROWS` and not here classifies as
#: `an unbuilt arm` and stays in the backlog (`command_survey.classify_row`).
#:
#: **And this is the second module to record what that predicate cannot say.** It is keyed
#: on the label, so it speaks for the row and not for the `Label images` checkbox inside it.
#: Both of that checkbox's arms now run — #370's second half built `label_hyperstack` — so
#: the limit here is no longer load-bearing for this row and is kept as the statement of what
#: the instrument can and cannot see. `ij1/commands.py:282-288` wrote the same limit down for
#: two arms neither of which a PyFiji click can select at all; this one is selected by
#: pressing OK, on a row that needs no image to have been opened first.
BUILT_LABELS = tuple(MENU_ROWS)
