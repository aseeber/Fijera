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
`type2 += " ramp label"` at `:37-38` and reaches
`HyperStackMaker.labelHyperstack` — which `label_hyperstack` below refuses, naming
`java.awt.Graphics2D`'s own rasterisation. This is the opposite of the usual relationship
between a dialog's default and its measured cell: here the harness's arm is the buildable
one and **the row's own shipped default is not**.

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

NOT TRANSCRIBED
===============
**`labelHyperstack`'s body** (`:90-171`), and it is the whole of what these two rows cannot
do. See `label_hyperstack` for the reading; the short form is that `:131`'s
`ip.drawString(text, 5, yloc+27)` goes through `ImageProcessor.drawString2`
(`ImageProcessor.java:1439-1467`), which rasterises into a `BufferedImage` through a
`Graphics2D` under `Java2.setAntialiasedText` — the mechanism
[#335](https://github.com/aseeber/PyFiji/issues/335) named for `Image ▸ Color ▸ Show LUT`.
"""

from __future__ import annotations

from pyfiji.ij1 import duplicator, generic_dialog, macro, prefs, results_table
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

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


def label_hyperstack(imp):
    """labelHyperstack, HyperStackMaker.java:90-171 — **NOT transcribed**, and the mechanism
    is the text.

    Eighty-one lines over every plane of the stack, and four kinds of write::

        stack.setSliceLabel("\\""+channel+","+slice+","+frame+"\\"", i);   // :103-104
        ip.setColor(Color.black); ip.setRoi(0,0,width,yloc); ip.fill();  // :109-113
        ip.drawString(text, 5, yloc+27);                                // :131
        ip.setValue(channel); ip.setRoi(size,yloc,size,size); ip.fill(); // :137-144
        imp.setOverlay(overlay);                                        // :170

    Three of the four are here already — `image_stack.Stack.set_slice_label`,
    `image_processor.set_roi`/`fill`, and `ij1/overlay.py` with `ij1/text_roi.py` for the
    sixty `TextRoi`s. **The fourth is not, and it is not a font table either.**
    `ImageProcessor.drawString` reaches `drawString2` (`ImageProcessor.java:1439-1467`),
    which allocates a `BufferedImage`, takes a `Graphics2D`, turns on
    `Java2.setAntialiasedText`, draws the string and reads the rasterised pixels **back into
    the processor**. That is `java.awt.Graphics2D`'s own rasterisation — the mechanism
    [#335](https://github.com/aseeber/PyFiji/issues/335) named for `Image ▸ Color ▸ Show LUT`
    and `ij1/lut_viewer.py` refuses on — reached here through a processor instead of through
    an `Image`.

    **A version without the `drawString` would pass the only reference there is**, which is
    the reason this refuses whole rather than building the other three writes.
    `docs/wayfinder/new-image-reference.tsv:776-778` are `IJ.createImage7`'s label rows at
    5x3, and on that geometry `yloc=30` exceeds the height, so the two `fill`s cover the
    plane and the text is clipped away entirely: row 776's `slices_md5` is
    `3449c9e5|3449c9e5`, **the same digest as the unlabelled 8-bit rows at `:759`**. So the
    one committed measurement of this method cannot see the call that makes it unbuildable,
    and a transcription graded against it would be green at 5x3 and wrong at 400x300 — the
    shape `stack_editor.convert_stack_to_images` refused for the same reason.

    What the reference *does* pin is the part that survives the clipping: the slice labels
    are `"1,1,1"`, `"2,1,1"`, … **with the quotes inside the string**, and their digest down
    a 3/4/5 stack is `795c8580`, against the `c9b4c75d` of the sixty `null`s the committed
    cell records. That pair is what proves which arm `command-effects.tsv:5` holds.

    This function exists rather than being absent because `IJ.create_image_hyperstack` calls
    it (`IJ.java:2350-2351`), which is `stack_editor.convert_stack_to_images`' rule: an arm
    that reached no callable would fall out of the chain silently.
    """
    raise NotTranscribed(
        "HyperStackMaker.labelHyperstack (HyperStackMaker.java:90-171) draws a 24px "
        "SansSerif string into every plane at :131, and ImageProcessor.drawString "
        "rasterises it through a BufferedImage and a Graphics2D under "
        "Java2.setAntialiasedText (ImageProcessor.java:1439-1467) — java.awt.Graphics2D's "
        "own rasterisation, which Image > Color > Show LUT names too. The hyperstack "
        f"itself is built: {imp.width}x{imp.height}, "
        f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}. "
        "docs/wayfinder/new-image-reference.tsv:776-778 carry ij1's answer at 5x3, where "
        'the text is clipped away entirely and only the "1,2,1" slice labels — quotes '
        "included — survive.")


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
#: on the label, so it speaks for the row and not for the `Label images` checkbox inside it:
#: leave that ticked — which is what the shipped default does — and `label_hyperstack`
#: refuses. `ij1/commands.py:282-288` wrote the same limit down for two arms neither of which
#: a PyFiji click can select at all; this one is selected by pressing OK, on a row that needs
#: no image to have been opened first.
BUILT_LABELS = tuple(MENU_ROWS)
