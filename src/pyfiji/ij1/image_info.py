"""TRANSCRIPTION — ij/plugin/ImageInfo.java, `Image ▸ Show Info... [I]`.

556 lines, one row, and **the window it ends at is the last of its absences rather than the
only one**. For [#319](https://github.com/aseeber/PyFiji/issues/319); findings in
`docs/wayfinder/image-rows.md`.

    Image ▸ Show Info...    ij.plugin.ImageInfo    Menus.java:173

Not an `IJ_Props.txt` row: the `Image` menu's own items are hard-coded, one call per row, in
ij1's menu builder (`Menus.java:167-186`). `Show Info...` is also one of the eleven favourites
`frame_commands.DEFAULT_COMMANDS` carries, so the label is drawn twice and owned once.

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure here comes
off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`, and
this package's own source.

WHY THE ROW IS FILED UNDER THE WINDOW
=====================================
ADR 0018 §2's axis is what a row **waits on**, and the committed cell says what this click
does: `docs/wayfinder/command-effects.tsv:164` records `wins=Results|Info for s.tif` on both
specimens, 45 ms and 46 ms, and **not one character of the text**. So the thing a user does
not get is one window, and `ij.text.TextWindow` is the mechanism the queue's largest entry
already names — 25 labels before this one.

**Paying the window does not make this row faithful, and the sentence says so out loud.**
`thread_lister`'s entry is the precedent for a refusal that states that property rather than
leaving the queue's standing promise to be read as one, and
`command_survey.MECHANISM_NAMES`' `GenericDialog.enableYesNoCancel` entry is the precedent in
the table itself. (`ij.process.FHT` was that precedent until
[#352](https://github.com/aseeber/PyFiji/issues/352) paid it and the entry left the table; its
warning came true and the second absence it named had been built in the meantime, which is
the sharper version of the same point.) What is different here is that the shortfall above
the window is **countable**, and `ABSENT_ABOVE_THE_WINDOW` below is the count: eight
collaborators of `getInfo` that this package has not got, each with the line of
`ImageInfo.java` that reaches it and the reason PyFiji has nothing to reach.

`tests/test_image_rows.py` grades that table from both ends — every cited line of
`ImageInfo.java` really carries the name, and every named PyFiji absence really is absent — so
neither half can rot without a test going red. A count with no oracle is the class of claim
this repository does not trust, and a count of *absences* is the easiest of all to leave
behind.

WHAT IS TRANSCRIBED, AND WHY IT IS THESE FIVE
=============================================
The five functions below are the parts of this class that are **pure, complete and gradeable**:
they take values rather than an `ImagePlus`'s collaborators, they have no absent call in them,
and every one of them has a finding a reader would not guess. Nothing in this package's live
path calls them — `run` refuses above the text — which is `thread_lister.running_threads`'
position exactly.

`getInfo` itself (`:125-484`) is **not** transcribed, and that is a ruling rather than an
omission. It is 360 lines whose value is the order and the exact spacing of forty-odd lines of
output, and eight of its collaborators are absent; a transcription of it would be a function
that raises in eight places on the reference specimen and asserts nothing about the one thing
it is for. `ABSENT_ABOVE_THE_WINDOW` is the honest form of the same information.

THE WINDOW'S SIZE IS A FUNCTION OF THE TEXT, AND IT IS THE ONE THING THE CELL COULD HAVE SEEN
============================================================================================
`run:26-31` chooses between three sizes by searching the finished string, which `window_size`
below transcribes. The cell records the window's *title* and not its bounds, so this is a
reading of the source that the reference happens not to contradict — said plainly, because
`command-effects.tsv` has no geometry column and a claim it cannot grade should not be worded
as if it could.

NOT TRANSCRIBED, each named where it is
=======================================
* `getExifData` (`:91-123`) — `IJ.getClassLoader().loadClass("Exif_Reader")` and four
  reflection calls onto a Fiji plugin. Below `ABSENT_ABOVE_THE_WINDOW`'s last entry, and
  doubly out of reach: `docs/wayfinder/the-scope-floor.md`'s subject is exactly a class the
  install answers from outside ij1.
* `showInfo()`, the **no image open** arm (`:35-58`) — a different window with a different
  title (`"Info"`, 600×300) and eight lines of JVM and screen state. `WINDOW_NO_IMAGE` below
  carries the three constants for `thread_lister.WINDOW_TITLE`'s reason; the text is
  `ij1/java_properties.py`'s subject one row over and is ruled there.
* `getDisplayRanges`' caller guard (`:194-195`, `:209-210`) — `imp.getNChannels()>1`, which is
  a live read this module has no business doing while `run` refuses. The function below takes
  the ranges.
* `yy` (`:513-520`) — both overloads are `Analyzer.updateY`, which `ij1/analyzer.py:435`
  already holds. Named rather than re-homed.
"""
from __future__ import annotations

from pyfiji.ij1.ij import d2s as _ij_d2s
from pyfiji.ij1.lut import NAME_KEY
from pyfiji.ij1.scale_dialog import get_decimal_places
from pyfiji.ij1.shortfall import NotTranscribed

#: `showInfo(ImagePlus, String, int, int)`, `:522-530` — the title prefix and the two sizes
#: `run` chooses between. Declared even though the refusal is above them, for
#: `thread_lister.WINDOW_TITLE`'s reason: a later reader finding them absent would have to
#: guess whether that was a reading or an oversight.
WINDOW_TITLE_PREFIX = "Info for "                                     # :526
WINDOW_WIDE = (450, 600)                                              # :27
WINDOW_TALL = (400, 630)                                              # :30, inc=130
WINDOW_SHORT = (400, 500)                                             # :30, inc=0

#: `showInfo()`, the no-image arm's window — `new TextWindow("Info", s, 600, 300)` at `:57`.
#: A different title and a different size from all three above, which is why it is a constant
#: of its own rather than a fourth entry in the table: `run:22-23` takes this arm before it
#: has an image to name.
WINDOW_NO_IMAGE = ("Info", 600, 300)                                  # :57

#: `getImageProperties`' skip list, `:544-546`. Four keys, and **they are skipped for two
#: different reasons**: `LUT.nameKey` and `"UniqueName"` are dropped by a `continue` at `:545`
#: while `"ShowInfo"` and `"Slice_Label"` are dropped by the condition at `:546`. The
#: behaviour is identical and the split is ij1's; kept as one tuple because nothing downstream
#: can tell the two halves apart.
#:
#: `LUT.nameKey` is `"CurrentLUT"` (`lut.py:29`), spelled through the constant so this tuple
#: cannot drift from it — and it is the one of the four that `getInfo` prints anyway, four
#: hundred lines later, under the label `"LUT name:"` (`:247-249`).
SKIPPED_PROPERTIES = (NAME_KEY, "UniqueName", "ShowInfo", "Slice_Label")

#: `getImageProperties`' width limit, `:547-550` — a value of 80 characters or more is
#: replaced by its length. **The test is `value.length()<80`**, so exactly 80 is summarised and
#: 79 is printed; and the summary counts the value's characters, not the line's.
PROPERTY_VALUE_LIMIT = 80

#: `getImageInfo`'s separator, `:86` — forty-four hyphens and a newline, inserted between an
#: image's own metadata and the generated block below it.
#:
#: **`run:26` searches for four of them and not forty-four**, which is the finding: any
#: property value holding `"----"` sends this row down the wide-window arm without an info
#: property being present at all. See `window_size`.
SEPARATOR = "--------------------------------------------\n"

#: `getInfo`'s no-selection line, `:417` — the second string `run:29` searches for, and the
#: one that decides 130 px of window height.
NO_SELECTION = "No selection"

#: **What is absent above the window**, as `(name, sites, ruling, why)`, where `sites` is a
#: tuple of `(line, token)` pairs. One row per collaborator of `getInfo` — and of the two
#: methods either side of it — that this package has not got.
#:
#: The table exists because the refusal sentence claims two counts and a count needs an
#: oracle. `tests/test_image_rows.py` grades it from both ends: every `(line, token)` pair is
#: checked to be a real line of `ImageInfo.java` in the pinned 1.54p tree that really contains
#: that token, and every absence is checked to *be* an absence in `src/pyfiji`. A name that
#: later gets built fails the second half and has to leave this table, which is the only way a
#: census of absences stays true.
#:
#: The pairs carry the token as well as the line because a bare line number cites nothing a
#: test can grade: ij1's source moves between releases, and a citation that only says *"line
#: 393"* goes quietly wrong where one that says *"line 393 says `getPropsInfo`"* goes red.
#:
#: `ruling` is the decision that made the absence permanent, or `None` where the name is
#: simply unwritten. **Five of the eight carry one**, and that is the difference between a
#: mechanism queue that will shrink and one that will not: an unwritten name is somebody's
#: afternoon, and a ruled one is a shape this port does not have. The sentence below states
#: both numbers and this tuple is what derives them.
ABSENT_ABOVE_THE_WINDOW = (
    ("IJ.getInstance",
     ((37, "IJ.getInstance()"), (127, "IJ.getInstance()")), "ADR 0002",
     "the ij.ImageJ frame, whose getInfo (ImageJ.java:412-414) is the first line of both "
     "arms. ADR 0002 makes PyFiji's main window a Qt object in ui/, so there is no AWT Frame "
     "for this layer to be handed; ij1/imagej.py is a module of functions and version() is "
     "the nearest thing it has"),
    ("ImagePlus.getPropsInfo",
     ((393, "getPropsInfo"),), None,
     "the one-line summary of the property map that decides between the Properties: line and "
     "No properties. ij1/image_plus.py builds get_prop, get_property and properties_as_array "
     "and not this"),
    ("Overlay.size",
     ((401, "overlay.size()"), (403, "overlay.isSelectable()")), "ADR 0007 section 6",
     "the element count, and Overlay.isSelectable one line down. ADR 0007 section 6 keeps an "
     "overlay as a plain list of Roi, so there is no object to ask either question of"),
    ("Roi.getTypeAsString",
     ((445, "getTypeAsString"),), None,
     "the selection's kind as a word, which heads the last block of the text. ij1/roi.py "
     "carries the type constants and no name table"),
    ("ij.gui.RotatedRectRoi",
     ((418, "RotatedRectRoi"), (430, "EllipseRoi"), (447, "PointRoi"),
      (459, "instanceof Line")), "ADR 0007",
     "and EllipseRoi, PointRoi and ij.gui.Line, the four subclasses this block branches on. "
     "ADR 0007 keeps the selection's shape as a type field on one Roi class, so there is "
     "nothing for an instanceof to answer"),
    # **Narrowed by [#599](https://github.com/aseeber/PyFiji/issues/599)**, which built
    # `gui.screen_bounds` for `ScreenGrabber.java:49` and so retired the half of this entry's
    # old reason that said the whole family was out of scope. What is left is the *argument*:
    # `:49` passes `IJ.getInstance()` and `:378` passes the **image** window, and the seam
    # takes no component at all (`gui.screen_bounds`' docstring argues that reduction, which
    # is `max_window_bounds`' and has one more caller to be about since #599). So this is no
    # longer an absent family, it is a per-component answer PyFiji cannot give.
    ("GUI.getScreenBounds",
     ((378, "GUI.getScreenBounds"),), "ij1/gui.py:71",
     "the screen *this window* is on, which the Screen location line subtracts to get a "
     "device-relative position. ij1/gui.py holds two overloads of the getScreenBounds "
     "family -- screen_bounds for the main window since #599 and get_screen_bounds(point) "
     "since #657, which Prefs.getLocation:657 asks whether a saved location is still on a "
     "screen -- and neither takes a component. The composite is the caller's own toolkit's, "
     "and a per-component rectangle is the half of :80-88 that two landings have now gone "
     "past without supplying"),
    ("Interpreter.getInstance",
     ((409, "Interpreter.getInstance"),), None,
     "whether a macro is running, which adds one line. ij1/macro.py ports batchMode alone"),
    ("Exif_Reader",
     ((106, "Exif_Reader"),), "docs/wayfinder/the-scope-floor.md",
     "loaded reflectively through IJ.getClassLoader for a JPEG's metadata. A class the "
     "install answers from outside ij1, which is the scope floor's subject, and PyFiji has "
     "no class loader to go looking with. ij1/opener.py:1215 already refuses on the same "
     "getExifData for its EXIF-rotation arm, and measured ij.exif=none on all sixteen of "
     "its rows -- so this is a second door onto an absence that is already named"),
)

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s disjointness rule requires exactly one
#: `MECHANISM_NAMES` entry to match a live refusal — so the census above is **referred to** by
#: name and never spelled inside the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s
#: constraint and `scale_dialog.NOT_TRANSCRIBED_SENTENCE`'s before it. Naming any of the eight
#: here would file this row under somebody else's mechanism.
NOT_TRANSCRIBED_SENTENCE = (
    "text to put in the non-image top-level window ij.text.TextWindow, which "
    "ImageInfo.showInfo constructs at :526 as TextWindow(\"Info for \"+title, info, w, h) "
    "after run picks one of three sizes off the finished text (:26-31) -- #483 built that "
    "window and this sentence had already said paying it would not make the row faithful, "
    "because the 360 lines that build the text reach eight collaborators this package has "
    "not got, five of them made permanent by a named ruling rather than merely unwritten. "
    "image_info.ABSENT_ABOVE_THE_WINDOW is the census and tests/test_image_rows.py "
    "grades it from both ends")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value
    to `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def d2s(n):
    """`ImageInfo.d2s(double)`, `:532-534` — `IJ.d2s(n, Tools.getDecimalPlaces(n))`.

    **A private static of this class and not `IJ.d2s`**, and the distinction is the whole of
    it: `IJ.d2s(n)` with no second argument is two decimals for everything, where this one
    asks the number how many it needs. So a pixel width of 1.0 prints as `1` here and as
    `1.00` from `IJ.d2s`, and the `Voxel size:` line of a calibrated stack shows
    `0.1625x0.1625x1` rather than `0.16x0.16x1.00`.

    Fourteen of `getInfo`'s lines go through it and six go through `IJ.d2s` with an explicit
    count, which is why both spellings appear in the same method.

    `get_decimal_places` is imported from `ij1/scale_dialog.py` rather than copied. `ij.util.Tools`
    has no module in this package (`ij1/duplicator.py:195-199`) and each caller normally gets
    its own copy — `ij1/roi_enlarger.py:119` has one — but that one is the **two**-argument
    overload and so a different function, where this would be the same fifteen lines and the
    same `java_double_string` dependency written a second time. One home for one overload.
    """
    return _ij_d2s(n, get_decimal_places(n))                           # :533


def get_lut_info(is_color_lut, is_inverted_lut):
    """getLutInfo, ImageInfo.java:486-495 — the parenthesised note beside the bit depth.

        String lut = "LUT";
        if (imp.getProcessor().isColorLut()) lut = "color " + lut; else lut = "grayscale " + lut;
        if (imp.isInvertedLut()) lut = "inverting " + lut;
        return lut;

    Four outputs from two booleans, and **the two prefixes stack in one order only**: an
    inverting colour LUT reads `"inverting color LUT"`, never `"color inverting LUT"`.

    **The two questions are asked of two different objects**, which is the finding a reader
    would miss: `isColorLut` is the *processor*'s and `isInvertedLut` is the *ImagePlus*'s.
    ij1 keeps both (`ImageProcessor.java`, `ImagePlus.java:1489-1495`) and PyFiji has them on
    one class (`image_plus.is_color_lut` at `:2364`, `is_inverted_lut` at `:2307`), so the
    caller here takes the two answers rather than the image — the seam that keeps this
    function pure and keeps the divergence at the call site where it can be seen.
    """
    lut = "LUT"                                                       # :487
    lut = ("color " if is_color_lut else "grayscale ") + lut          # :488-491
    if is_inverted_lut:                                               # :492
        lut = "inverting " + lut                                      # :493
    return lut                                                        # :494


def get_display_ranges(luts):
    """getDisplayRanges, ImageInfo.java:497-510 — one line per channel, **capped at seven**.

        LUT[] luts = imp.getLuts();
        if (luts==null) return "";
        String s = "Display ranges\\n";
        int n = luts.length;
        if (n>7) n=7;
        for (int i=0; i<n; i++) s += "  " + (i+1) + ": " + d2s(min) + "-" + d2s(max) + "\\n";

    **The cap is silent**: an eight-channel composite prints seven ranges and no note that one
    is missing. ij1's, and the reason this function is worth transcribing at all — it is the
    one place in the whole text where the output is not a function of the input.

    Takes the LUTs rather than the image so the cap and the formatting can be graded without
    one; `luts=None` is ij1's `getLuts()` returning null and answers the empty string, which
    is **not** the same as the `"Display ranges\\n"` header with no rows under it. No arm of
    ij1 produces that second string, and a reader checking would want to know.

    A `Lut` whose range is unset holds `None` (`lut.py:47-48`) where ij1 holds `0.0`; `d2s`
    would raise on it. Not guarded: `getLuts` fills the range from the processor on every
    caller ij1 has, and a guard here would be PyFiji inventing a case.
    """
    if luts is None:                                                  # :499-500
        return ""
    s = "Display ranges\n"                                            # :501
    n = len(luts)                                                     # :502
    if n > 7:                                                         # :503
        n = 7
    for i in range(n):                                                # :504
        s += f"  {i + 1}: {d2s(luts[i].min)}-{d2s(luts[i].max)}\n"    # :507
    return s                                                          # :509


def get_image_properties(props):
    """getImageProperties, ImageInfo.java:536-554 — the image's own property map, as lines.

        String[] props = imp.getPropertiesAsArray();
        if (props==null) return null;
        for (int i=0; i<props.length; i+=2) {
            if (LUT.nameKey.equals(key) || "UniqueName".equals(key)) continue;
            if (key!=null && value!=null && !(key.equals("ShowInfo")||key.equals("Slice_Label"))) {
                if (value.length()<80) s += key + ": " + value + "\\n";
                else s += key + ": <" + value.length() + " characters>\\n";
            }
        }
        return (s.length()>0)?s:null;

    **Two different nulls and the caller can tell them apart from neither.** `null` for an
    image with no properties at all (`:539-540`) and `null` again for one whose every property
    was skipped (`:553`); `getImageInfo:77` tests the result once and treats both as *"no
    property block"*. Returned as `None` here for the same reason — an empty string would be
    a third state ij1 does not have.

    **PyFiji's `properties_as_array` returns `()` where ij1 returns null** (`image_plus.py:1581`),
    so the first of those two nulls arrives here as an empty sequence. Both reach the same
    `None` below, which is why the guard is falsiness rather than an identity test.

    The order is the `Hashtable`'s enumeration order and not insertion order —
    `image_plus.hashtable_order` is what reproduces it, and it is the same order an ImageJ
    TIFF's `prop` block comes out in. So two images with the same properties added in
    different orders print the same lines here, and that is worth knowing because it is the
    opposite of what a Python reader expects of a dict.

    **A long value is summarised by its own length and the key is still printed in full**
    (`:549-550`), so a 4 KB `Info` property becomes one line reading
    `Info: <4096 characters>`.
    """
    if not props:                                                     # :539-540
        return None
    s = ""                                                            # :537
    for i in range(0, len(props), 2):                                 # :541
        key = props[i]                                                # :542
        value = props[i + 1]                                          # :543
        if key in SKIPPED_PROPERTIES:                                 # :544-546
            continue
        if key is None or value is None:                              # :546
            continue
        if len(value) < PROPERTY_VALUE_LIMIT:                         # :547
            s += f"{key}: {value}\n"                                  # :548
        else:                                                         # :549
            s += f"{key}: <{len(value)} characters>\n"                # :550
    return s if s else None                                           # :553


def window_size(info):
    """`run:26-31` — which of three sizes the finished text asks for.

        if (info.contains("----")) showInfo(imp, info, 450, 600);
        else { int inc = info.contains("No selection")?0:130; showInfo(imp, info, 400, 500+inc); }

    Three outcomes and each is a claim about the text rather than about the image:

    * `WINDOW_WIDE` (450×600) — the text has a separator in it, which `getImageInfo:86` puts
      there only when the image carries an `Info` property, a multi-line slice label, EXIF
      data or a property block. So the wide window means *"this image brought metadata"*.
    * `WINDOW_SHORT` (400×500) — the text says `No selection`, so the last block is one line.
    * `WINDOW_TALL` (400×630) — neither, which means there **is** a selection and its block is
      four to seven lines.

    **The separator test is four hyphens and the separator is forty-four** (`SEPARATOR`), so
    any property value holding `"----"` takes the wide arm on its own. A user whose image
    carries a comment with a rule of dashes in it gets a 450×600 window and no metadata block,
    which is ij1's and is the one behaviour here a reading of the constants alone would miss.

    **The two tests are ordered and the first wins**, so a text with both a separator and
    `No selection` is 450×600. Note that is *not* the tallest of the three: `WINDOW_TALL` is
    630, so an image with a selection and no metadata gets a taller window than one with
    both. The wide arm is wider than either and taller than only one of them.
    """
    if "----" in info:                                                # :26
        return WINDOW_WIDE                                            # :27
    if NO_SELECTION in info:                                          # :29
        return WINDOW_SHORT                                           # :30, inc=0
    return WINDOW_TALL                                                # :30, inc=130


class ImageInfo:
    """ImageInfo, ImageInfo.java:18-556. A `PlugIn`, one row, and no state at all."""

    def run(self, arg):
        """run(String), ImageInfo.java:20-33.

        Two arms, and **the refusal covers both**: `WindowManager.getCurrentImage()==null`
        takes `showInfo()` at `:23`, which is its own `TextWindow` with its own title and
        size (`WINDOW_NO_IMAGE`), and everything else builds the text and takes
        `showInfo(imp, …)` at `:27` or `:30`. Neither arm can be reached without the window,
        so the raise is above the fork rather than inside it — which also keeps the current
        image unread, because reading it here would be a live query on a row that answers
        nothing.

        The argument is ignored in ij1 too: `Menus.java:173` registers the bare class name, so
        `Executer` sends `""` and no arm reads it.
        """
        _refuse()                                                     # :23, :27, :30


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it is a `MENU_GAPS` entry rather than a `MENU_ROWS`
#: one: `MENU_ROWS` is the table of labels a click *runs*, and this one ends at a window.
#: `thread_lister.MENU_GAPS` and `roi_enlarger`'s are the precedent for a module that declares
#: gaps and no rows.
MENU_GAPS = {
    "Show Info...": NOT_TRANSCRIBED_SENTENCE,      # Menus.java:173
}
