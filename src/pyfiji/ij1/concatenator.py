"""TRANSCRIPTION — ij/plugin/Concatenator.java, `Image ▸ Stacks ▸ Tools  ▸ Concatenate...`.

`IJ_Props.txt` registers it as `ij.plugin.Concatenator` with no argument, so this is a
`PlugIn` and ADR 0008's command protocol fits: **no `PlugInFilterRunner` is needed**, the
same contrast #88 and #90 drew. (The double space in the menu path is the install's, not a
typo — `command-inventory.tsv` measured it.)

Read `docs/wayfinder/concatenator.md` before changing anything here. 118 rows of ij1 1.54p
were measured before a line of this was written, and five more after the mutation pass
asked for arms no row could reach.

WHY THIS ROW IS A CONTRACT BETWEEN TWO COMMANDS
===============================================

`smFRETSpotFinder.run` concatenates the overlap mask and the background mask into one
two-slice stack, saves it as `_spotf_masks.tif`, and `smFRETAnalyzer.loadMasks` reads slice
1 and slice 2 back out **by index**. So slice order is load-bearing, and so is a second
thing the ticket did not ask about: **what shape the result claims to be.**

`createHypervol` ends in

    if (im4D) {
        imp.setDimensions(1, stackSize, imp.getStackSize()/stackSize);   // :201
        imp.setOpenAsHyperStack(true);                                   // :202
    }

and `im4D`'s field initialiser is `true` (`:28`), which nothing on the programmatic path
changes. `stackSize` is the **first** image's slice count, so two single planes give
`setDimensions(1, 1, 2)`: the masks come back as a **two-frame hyperstack whose
`getNSlices()` is 1**. Measured on every row of the reference's `concat` and `pair` groups,
and `setIm5D(false)` is the only thing that turns it off — which is what the `im4d` group is
for (`1/2/1`, `openAsHyperStack` false, same pixels).

TWO PATHS, AND THEY DESTROY THEIR SOURCES DIFFERENTLY
====================================================

`concatenate` dispatches on the **first** image alone (`:120`):

    imp0.isComposite() || imp0.getNChannels()>1   ->  concatenateHyperstacks
    otherwise                                    ->  createHypervol

The two do not agree about anything they share, and the reference has both answers for the
same pair of specimens:

                            createHypervol            concatenateHyperstacks
    sources' stacks         **emptied** (`:218`)      untouched
    sources                 `hide()` (`:187`)         `close()` (`:310`)
    `keep` duplicates       when keep **or repeat**   when keep
    two 3-slice stacks      `1/3/2`                   `1/6/1`
    two single planes       `1/1/2`, hyper **true**   `1/1/2`, hyper **false**
    calibration             the first image's, always only if every source agrees
    `Number of Stacks` etc. three properties written  none

The emptying is the third instance of #88's caution — a method that consumes the object you
handed it — and it is #90's sharper form again: `getStackSize()` answers **1** for an emptied
stack, because `if (slices<=0) slices = 1` (`ImagePlus.java:1243`). Measured: a three-slice
source goes 3 -> 1, and `getStack().size()` is the only reading that says 0.

`concatenateHyperstacks` is documented **"Obsolete"** in ij1's own source (`:228`) and is
still the method half the dispatch reaches.

THE COMPACTION BUG IS THE MIRROR OF #90'S
=========================================

`createHypervol` walks `i` over the caller's array and `count` over the images it actually
concatenated, and it uses **both indices against one array**:

    IJ.log("Omitting " + imageTitles[i] + ...);   // :176 — the ORIGINAL index
    imageTitles[count] = currentImp.getTitle();   // :184 — the COMPACTED one

`imageTitles` was sized `ims.length` and filled in order by `concatenate` (`:108-116`), so an
omitted image leaves a **stale tail**: `[msk1, s16, msk2]` comes back
`Image Titles = overlap mask|background mask|background mask`, which reads as a duplicate and
is the original third entry never overwritten. #90's `mergeHyperstacks` has the same shape
with the indices the other way round — compacted images, original colours — and CONTEXT.md
carries the pair.

`isDuplicated` SCANS FORWARD, WHICH IS THE OPPOSITE OF #90'S
============================================================

    if (index >= length - 1) return false;
    for (int i = index + 1; i < length; i++)
        if (imp == images[i]) return true;

So for `[a, a]` the answer is **true at 0 and false at 1**: the *first* occurrence is the one
duplicated and the *last* is the one whose slices get eaten. `RGBStackMerge.isDuplicate`
scans `i < index` and answers false-then-true on the same array. Two private predicates of
one name in two neighbouring classes, with opposite answers — thirteen reference rows here
and sixteen there.

WHAT IS NOT TRANSCRIBED, AND WHY EACH ONE IS NARROW
===================================================

* **`Recorder.recordCall`** (`:124-129`), guarded by `Recorder.scriptMode()`. Measured
  **false** with no Recorder frame (`concatenator-env.tsv`), so the block is unreachable
  here rather than skipped; PyFiji has no macro recorder at all.
* **The item-listener wiring** (`:372-380`) — and this one is *not* a refusal, which took
  reading the read loop to establish. See `show_dialog`.
* **`Interpreter.isBatchMode()`** (`:318`), which only gates `im4D = true` beside
  `Menus.commandInUse("Stack to Image5D")`. PyFiji has no macro interpreter, so it is
  **false**, and the row it guards is a Fiji plugin nothing here installs.
* **`gd.setSmartRecording`** (`:387`, `:389`, `:402`), three calls that set a flag the
  Recorder reads when deciding whether to record a field's value. No recorder, no reader.
"""
from __future__ import annotations

from dataclasses import replace

from pyfiji.ij1 import color_processor, composite_image, generic_dialog
from pyfiji.ij1 import image_processor, image_stack, macro, menus, shortfall
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

#: `:34` — `private final String none = "-- None --"`. The sentinel appended to every Choice
#: from the third onward, and **not** `RGBStackMerge`'s `"*None*"`: two rows one menu apart
#: spell the same idea differently, and the read loop below recognises it by *index* rather
#: than by string (`:405`), so the spelling is only ever seen by a person.
#:
#: An **instance** field in ij1 and a module constant here, which is the same thing because
#: it is `final` and never reassigned. Module-level so a test can name it without building a
#: plugin, which is what `test_the_item_listener_wiring…` does.
NONE = "-- None --"

#: `:23`, `:25`, `:29` — the three statics the dialog opens on, so a second run is offered
#: the last run's answers. `im4D_option`'s **true** is the one that is not a zero value, and
#: `setIm5D` is the only thing besides the dialog that writes it (`:467`).
_all_option = False
_keep_option = False
_im4d_option = True

#: `Recorder.scriptMode()` (`:124`) with no Recorder frame. A static read of a private field
#: that is only ever set by the Recorder's own constructor (`Recorder.java:58`), so it is
#: false in any session that has not opened `Plugins ▸ Macros ▸ Record...` — measured
#: false, and PyFiji has no recorder to make it anything else.
_RECORDER_SCRIPT_MODE = False

#: `Interpreter.isBatchMode()` (`:318`). PyFiji has no macro interpreter; `ij1/macro.py` is
#: deliberately only the options protocol. Read once, by `show_dialog`.
_INTERPRETER_BATCH_MODE = False

#: `:38` — `private double min = 0, max = Float.MAX_VALUE`. A `double` initialised from the
#: **float** constant, which is why it prints `3.4028234663852886e+38` and not
#: `1.7976931348623157e+308`. Overwritten by the first image's display range at `:166-167`
#: before anything reads it, so the initialiser is only ever visible through reflection —
#: which is what the reference's `fields` group does.
FLOAT_MAX = 3.4028234663852886e38


class NotTranscribed(shortfall.NotTranscribed):
    """A branch of `Concatenator` PyFiji has not built, named rather than approximated.

    ADR 0008's rule: a transcription that guesses is worse than one that stops. There is
    exactly one raiser — `item_state_changed`, which nothing here calls — and the module
    docstring says why the arm that would have called it is skipped instead of refused.

    **The base is `shortfall`'s and not `RuntimeError`** — #102's, and the reason is
    `Executer.run`, which catches `NotTranscribed` by identity so a refusal propagates
    instead of being filed as an ij1 exception report. On `RuntimeError` this class missed
    that catch and landed in the `catch (Throwable)` recovery, logged as a traceback: the
    shape a *crash* has. `tests/test_refusal_hierarchy.py` holds the invariant, because a
    third party writes the same `except` clause (ADR 0020's #102 addendum).
    """


def run(*images):
    """The six `Concatenator.run(...)` statics, `:63-96` — and every one passes `keep=false`.

        public static ImagePlus run(ImagePlus img1, ImagePlus img2) {
            ImagePlus[] images = new ImagePlus[2];
            images[0]=img1; images[1]=img2;
            return (new Concatenator()).concatenate(images, false);
        }

    Five of them differ only in arity (two to five images) and the sixth takes the array;
    Python cannot overload, so one varargs function stands in for all six and a single
    sequence argument is the array overload. The commented-out `run(ImagePlus... args)` at
    `:100-102` is ij1's own — *"Why does this not work with Java 6?"* — and is why the five
    arities exist at all.

    **No static door can keep its sources**, which is the one thing worth taking from
    reading them together: `keep` is a literal `false` in all six, so any caller of this API
    gets its inputs emptied. `smFRETSpotFinder` does not use them — it calls
    `concatenate(imp1, imp2, false)` directly — and arrives at the same place.
    """
    if len(images) == 1 and not isinstance(images[0], ImagePlus):
        images = tuple(images[0])                        # the `run(ImagePlus[])` overload
    return Concatenator().concatenate(list(images), False)


def is_duplicated(imp, index: int, images) -> bool:
    """isDuplicated, Concatenator.java:425-432 — **identity, and only forwards**.

        int length = images.length;
        if (index >= length - 1) return false;
        for (int i = index + 1; i < length; i++)
            if (imp == images[i]) return true;
        return false;

    Three things thirteen reference rows settle, and the first is the whole point:

    * **the scan is `i > index`**, so the *last* occurrence of a repeated image is never a
      duplicate and every earlier one is — `[a, a, a]` answers true, true, false. That
      decides which copy `createHypervol` duplicates (`:215`) and which one it eats
      (`:218`), and it is the mirror of `RGBStackMerge.isDuplicate`'s `i < index`;
    * **`index >= length - 1` is an early false**, not an optimisation: it is what makes the
      last index answer false without a loop, and a one-element array answer false at 0;
    * **`==` is reference identity**, so two images with identical pixels are not duplicates
      of each other. `[a, c]` where `c` is a fresh build of `a`'s recipe answers false at
      both indices.

    A module function taking the array rather than a method reading `self.images`, because
    it reads no other instance state and because a caller passing the array it means is
    harder to get wrong than one that has to remember to assign a field first — ij1's own
    `createHypervol` relies on `concatenate` having done exactly that (`:107`).
    """
    length = len(images)
    if index >= length - 1:                              # :427
        return False
    return any(imp is images[i] for i in range(index + 1, length))   # :428-430


class Concatenator:
    """`ij.plugin.Concatenator`, the `PlugIn` behind `Image ▸ Stacks ▸ Tools  ▸ Concatenate...`.

    Nineteen fields (`:21-40`), and the reference's `fields` group records every initialiser
    a static-door caller can never change. The five that decide something here:

        im4D                    **true** (`:28`), and it alone decides whether the result is
                                re-cut into frames — see the module docstring.
        newtitle                `"Untitled"` (`:35`), the result's title on every
                                programmatic path, because only the dialog's string field
                                overwrites it.
        keep                    false (`:24`), overwritten by `concatenate`'s argument.
        maxWidth/maxHeight      `findMaxDimensions`' two answers, and the canvas every slice
                                is padded into.
        min/max                 the **first** image's display range (`:166-167`), pushed
                                onto the result at `:199` without being checked against any
                                other source's.
    """

    def __init__(self):
        self.plugin_name = "Concatenator"                # :21
        self.max_entries = 18                            # :22
        self.keep = False                                # :24
        self.batch = False                               # :26
        self.macro = False                               # :27
        self.im4d = True                                 # :28
        self.image_titles: list[str] | None = None       # :30
        self.images: list[ImagePlus] | None = None       # :31
        self.newtitle = "Untitled"                       # :35
        self.new_imp: ImagePlus | None = None            # :36
        self.stack_size = 0                              # :37
        self.min = 0.0                                   # :38
        self.max = FLOAT_MAX                             # :38
        self.max_width = 0                               # :39
        self.max_height = 0                              # :39
        self.showing_dialog = False                      # :40

    # -- the two entry points ------------------------------------------------
    def run(self, arg: str) -> None:
        """run(String), Concatenator.java:44-51 — the menu row.

            macro = !arg.equals("");
            if (!showDialog()) return;
            newImp = concatenate(images, keep);
            if (newImp!=null) newImp.show();

        **`macro` is seeded from the *argument*, not from the macro options** — the
        docstring at `:43` says why: *"Optional string argument sets the name dialog boxes if
        called from another plugin"*, so a plugin that passes any argument gets the
        no-listener path even under a click. The row's own registration passes `""`, so a
        click starts with `macro = false` and `show_dialog` then ORs in the options test.
        """
        self.macro = arg != ""                           # :45
        if not self.show_dialog():                       # :46-47
            return
        self.new_imp = self.concatenate(self.images, self.keep)   # :48
        if self.new_imp is not None:                     # :49-50
            self.new_imp.show()

    def run_dialog(self) -> ImagePlus | None:
        """`run()`, the no-argument overload at `:55-60` — and it takes the **other** path.

            if (!showDialog()) return null;
            newImp = createHypervol();
            return newImp;

        ij1 overloads `run` two ways (a `String` and nothing); Python cannot, so the
        no-argument one carries the suffix and the `PlugIn` method keeps the plain name.

        **It calls `createHypervol` directly**, so it skips the dispatch at `:120` entirely:
        a multi-channel or composite first image goes down the plain path here and down
        `concatenateHyperstacks` through `concatenate`. It also skips `keep = keepIms`,
        `batch = true`, the `Recorder` block and the `Info` copy. Nothing in the ij1 tree
        calls it — it is an API for other plugins — and the divergence is worth recording
        because a caller choosing between two methods called `run` would not expect one of
        them to change the output's dimensions.
        """
        if not self.show_dialog():                       # :56-57
            return None
        self.new_imp = self.create_hypervol()            # :58
        return self.new_imp                              # :59

    # -- the public doors ----------------------------------------------------
    def concatenate(self, ims, keep_ims: bool) -> ImagePlus | None:
        """concatenate(ImagePlus[], boolean), `:106-133` — the array overload.

            images = ims;
            imageTitles = new String[ims.length];
            for (int i = 0; i < ims.length; i++) {
                if (ims[i] != null) imageTitles[i] = ims[i].getTitle();
                else { IJ.error(pluginName, "Null ImagePlus passed ..."); return null; }
            }
            keep = keepIms;
            batch = true;
            ImagePlus imp0 = images[0];
            if (imp0.isComposite() || imp0.getNChannels()>1)
                newImp = concatenateHyperstacks(images, newtitle, keep);
            else
                newImp = createHypervol();
            ... Recorder ...
            if (imp0!=null && newImp!=null)
                newImp.setProperty("Info", imp0.getProperty("Info"));
            return newImp;

        Four things measured rather than reasoned about:

        * **A null anywhere in the array is an error and a null return**, and the titles
          loop has already filled every earlier slot when it fires — so the rejection is
          not a precondition check, it is a partial build abandoned.
        * **An empty array throws**, at `imp0 = images[0]` (`:119`) with nothing guarding
          it. The reference's one `THREW` row.
        * **`imp0 != null` at `:130` is dead**, because the loop above returned for every
          null. Transcribed as absent rather than as a test that cannot fail.
        * **`setProperty("Info", …)` with a null removes the key** rather than storing one
          (`ImagePlus.java:1667-1668`), so a first image with no `Info` leaves the result
          without one — and leaves it with an *empty* properties map, which is a state
          `getProperties()` can return and which `Stacks Properties` counts.

        The dispatch asks only `images[0]`, so a plain first image beside a composite one
        goes down `createHypervol` and the composite's channel split is flattened into
        slices. Both orders are in the reference.
        """
        self.images = ims                                # :107
        self.image_titles = [None] * len(ims)            # :108
        for i in range(len(ims)):                        # :109
            if ims[i] is not None:                       # :110
                self.image_titles[i] = ims[i].title      # :111
            else:                                        # :112-115
                IJ.error(self.plugin_name,
                         "Null ImagePlus passed to concatenate(...) method")
                return None
        self.keep = keep_ims                             # :117
        self.batch = True                                # :118
        imp0 = self.images[0]                            # :119
        if imp0.composite or imp0.n_channels > 1:        # :120
            self.new_imp = self.concatenate_hyperstacks(  # :121
                self.images, self.newtitle, self.keep)
        else:                                            # :122-123
            self.new_imp = self.create_hypervol()
        if _RECORDER_SCRIPT_MODE:                        # :124-129
            raise NotTranscribed(
                "Concatenator.concatenate's Recorder.recordCall block "
                "(Concatenator.java:124-129) needs ij.plugin.frame.Recorder, and "
                "Recorder.scriptMode() is false with no Recorder frame — measured, so this "
                "is unreachable rather than skipped")
        if self.new_imp is not None:                     # :130-131
            self.new_imp.set_property("Info", imp0.get_property("Info"))
        return self.new_imp                              # :132

    def concatenate_two(self, imp1: ImagePlus, imp2: ImagePlus,
                        keep: bool) -> ImagePlus | None:
        """concatenate(ImagePlus, ImagePlus, boolean), `:136-141` — **smFRETanalyzer's call**.

            images = new ImagePlus[2];
            images[0] = imp1;
            images[1] = imp2;
            return concatenate(images, keep);

        Four lines, and they build the array the overload above wants. ij1 overloads the
        name; Python cannot, so this one carries the suffix and the array door keeps the
        plain name — the same split `merge_stacks_dialog` made in `rgb_stack_merge`.

        `smFRETSpotFinder` calls it with the overlap mask, the background mask and
        `keep = false`, so **both masks come back with empty stacks** and the two-slice
        result is a 1/1/2 hyperstack. Seven reference rows drive this door against the same
        cases the array door has, which is what says the delegation is all there is to it.
        """
        images = [imp1, imp2]                            # :137-139
        return self.concatenate(images, keep)            # :140

    # -- the plain path ------------------------------------------------------
    def create_hypervol(self) -> ImagePlus:
        """createHypervol, Concatenator.java:143-205 — the path two masks take.

        Five passes' worth of decisions in one loop, and the order inside it is the finding:

            :153       `findMaxDimensions` **first**, so the canvas is known before any slice
            :157-169   the first non-null image initialises everything, including the stack
            :172-174   an unequal slice count clears `im4D` — **before** the type check, so
                       an image that is then *omitted* has still changed the result's shape
            :175-178   a type mismatch logs and `continue`s, leaving the source untouched
            :181-189   concatenate, record the title and the properties, consume the source
            :194-203   the new image, its calibration, three properties, the range, the re-cut

        `:172-178`'s order is the one a reading gets wrong. `unequalSizes` is computed and
        applied for **every** non-null image, and only then does the type check `continue`.
        So concatenating a 5x4 8-bit plane with a three-slice 16-bit stack produces a
        one-slice result that is **not** a hyperstack, because the omitted stack cleared
        `im4D` on its way out.

        `getType()` and not `getBitDepth()` is what `:175` compares, so an 8-bit image with
        an indexed colour LUT (`COLOR_256`) does not match a plain 8-bit one (`GRAY8`) —
        two types of one depth, and the mismatch is silent apart from the log line.

        **`currentImp.getProcessor()`** is asked twice for things that are not pixels: its
        colour model becomes the new stack's `cm` (`:164`) and its display range becomes the
        result's (`:166-167`). Both come off the **first** image and neither is checked
        against the others.
        """
        first_image = True                               # :144
        property_arr: list[object | None] = [None] * len(self.images)     # :146
        concat_stack: image_stack.Stack | None = None     # :148
        self.stack_size = 0                              # :149
        data_type = 0                                    # :150
        cal = None                                       # :151
        count = 0                                        # :152
        self.find_max_dimensions(self.images)            # :153
        for i in range(len(self.images)):                # :154
            # `:155`'s comment is ij1's own — *"Should only find null imp if user has closed
            # an image after starting plugin"* — and through `concatenate` it can never be
            # true, because that loop returned for every null. `run()`'s door can, since
            # `showDialog` compacts its own array and leaves the tail null.
            if self.images[i] is None:                   # :155
                continue
            current_imp = self.images[i]                 # :156
            if first_image:                              # :157
                cal = current_imp.calibration            # :159
                self.stack_size = current_imp.n_slices   # :162
                data_type = current_imp.image_type       # :163
                # `new ImageStack(maxWidth, maxHeight, cm)` — **no bit depth**, which the
                # first `addSlice` decides, and the colour model of the first image's front
                # processor, which every slice this stack hands back then carries.
                #
                # **And the `cm` argument is dead**, which the mutation pass established:
                # `addSlice(String, ImageProcessor)`'s `if (nSlices==0) cm =
                # ip.getColorModel()` (`ImageStack.java:115-116`) overwrites it on the
                # first slice, and every stack here gets one. It happens to be the *same*
                # palette, because the first slice comes from the same image — so the
                # argument is redundant in ij1 too, and is kept because ij1 wrote it.
                concat_stack = image_stack.Stack(        # :164-165
                    self.max_width, self.max_height, None,
                    palette=_palette_of(current_imp))
                self.min, self.max = current_imp.display_range()          # :166-167
                first_image = False                      # :168
            unequal_sizes = current_imp.n_slices != self.stack_size       # :172
            if unequal_sizes:                            # :173-174
                self.im4d = False
            if current_imp.image_type != data_type:      # :175-178
                IJ.log(f"Omitting {self.image_titles[i]} - image type not matched")
                continue
            duplicated = is_duplicated(current_imp, i, self.images)        # :181
            self.concat(concat_stack, image_stack.stack_of(current_imp),   # :182
                        self.keep or duplicated)
            # `:183-184` — **`count`, not `i`.** `getProperties()` can be null and the slot
            # then stays null; `imageTitles[count]` overwrites at the compacted index and
            # leaves the tail as `concatenate` filled it. See the module docstring.
            property_arr[count] = current_imp.get_properties()             # :183
            self.image_titles[count] = current_imp.title                   # :184
            if not (self.keep or duplicated):            # :185-188
                current_imp.changes = False              # :186
                current_imp.hide()                       # :187
            count += 1                                   # :189

        imp = image_stack.image_of(self.newtitle, concat_stack)             # :194
        # `setCalibration` **copies** (`ImagePlus.java:1041-1047`), so the result does not
        # share the first source's object — which matters because that source has just been
        # hidden and could be edited again.
        imp.calibration = replace(cal)                   # :195
        imp.set_property("Number of Stacks", count)      # :196
        imp.set_property("Stacks Properties", property_arr)               # :197
        imp.set_property("Image Titles", self.image_titles)               # :198
        # `:199` is `imp.getProcessor().setMinAndMax(min, max)` — the **processor's**
        # method, one level below `ImagePlus.setDisplayRange`, and for a 24-bit result that
        # is a **pixel edit**: `ColorProcessor.setMinAndMax` builds a 256-entry table and
        # applies it, and `applyTable` writes `0xff000000 + …`, so **slice 1's alpha bytes
        # are forced opaque** while every later slice keeps whatever it had. Measured — the
        # one row of the reference where PyFiji and ij1 first disagreed.
        #
        # `ImagePlus.setDisplayRange` has the same RGB arm (`ImagePlus.java:3117-3120` is
        # `ip.setMinAndMax`) and PyFiji's does not; that is a wider divergence than this row
        # and `docs/wayfinder/concatenator.md` names it rather than this line taking it on.
        if imp.image_type == COLOR_RGB:
            # `color_processor.set_min_and_max` is `ColorProcessor.setMinAndMax` whole — the
            # range **and** the table — which is why it stands in for the whole line rather
            # than running beside `set_display_range`.
            color_processor.set_min_and_max(imp, self.min, self.max)   # :199
        else:
            imp.set_display_range(self.min, self.max)     # :199
        if self.im4d:                                    # :200
            # `imp.getStackSize()/stackSize` is Java integer division, so a total that is
            # not a multiple of the first image's slice count silently loses the remainder —
            # `setDimensions` then has a triple that does not multiply out.
            imp.set_dimensions(1, self.stack_size,
                               imp.stack_size() // self.stack_size)        # :201
            imp.open_as_hyperstack = True                # :202
        return imp                                       # :204

    def concat(self, stack3: image_stack.Stack, stack1: image_stack.Stack,
               dup: bool) -> None:
        """concat, Concatenator.java:208-226 — *"taken from WSR's Concatenator_.java"*.

            int slice = 1;
            int size = stack1.getSize();
            for (int i = 1; i <= size; i++) {
                ImageProcessor ip = stack1.getProcessor(slice);
                String label = stack1.getSliceLabel(slice);
                if (dup) { ip = ip.duplicate(); slice++; }
                else stack1.deleteSlice(slice);
                ImageProcessor ip2 = ip;
                if (ip.getWidth()!=maxWidth || ip.getHeight()!=maxHeight) {
                    ip2 = ip.createProcessor(maxWidth, maxHeight);
                    ip2.insert(ip, (maxWidth-ip.getWidth())/2, (maxHeight-ip.getHeight())/2);
                }
                stack3.addSlice(label, ip2);
            }

        Three things, and two of them are visible in the reference:

        * **`slice` only moves when `dup` is set.** Not keeping means deleting from the
          front, so slice 1 is always the next one to read — the same bookkeeping
          `RGBStackMerge.mergeStacks` does, and `size` is captured first (`:210`) so the
          loop still runs the right number of times against a shrinking stack.
        * **the pad is centred**, with Java's integer division (`:222`). `ImageStack.addSlice`
          would have pasted at the **origin** (`ImageStack.java:110-113`) — two paddings for
          one situation, one call apart, and the reference's `(0, 0, 0)` probe is what
          separates them: 0 for the centred insert, the slice's own corner for the other.
        * **the label is read before the swap** (`:213` against `:220-223`), so a padded
          slice keeps the label of what went into it. Measured: `[big8, stk3]` comes back
          `~|one|two|three`.

        `ip.duplicate()` here is `ImageProcessor.duplicate()` — a copy of one plane — and not
        `ImagePlus.duplicate()`, which is `ij.plugin.Duplicator` and what #90 had to refuse.
        """
        slice_index = 1                                  # :209
        size = stack1.size()                             # :210
        for _i in range(1, size + 1):                    # :211
            ip = stack1.get_processor(slice_index)        # :212
            label = stack1.get_slice_label(slice_index)   # :213
            if dup:                                      # :214-216
                ip = ip.like(ip.pixels.copy())
                slice_index += 1
            else:                                        # :217-218
                stack1.delete_slice(slice_index)
            ip2 = ip                                     # :219
            if ip.width != self.max_width or ip.height != self.max_height:    # :220
                ip2 = image_processor.insert(             # :221-222
                    ip.create_processor(self.max_width, self.max_height), ip,
                    (self.max_width - ip.width) // 2,
                    (self.max_height - ip.height) // 2)
            stack3.add_slice_processor(ip2, label)        # :224

    # -- the hyperstack path -------------------------------------------------
    def concatenate_hyperstacks(self, images, new_title: str,
                               keep: bool) -> ImagePlus | None:
        """concatenateHyperstacks, `:229-314` — *"Obsolete"*, and still half the dispatch.

        It joins along **z** or along **t**, and one boolean decides which:

            boolean concatSlices = slices>1 && frames==1;                  // :237
            for (int i=1; i<n; i++) if (images[i].getNFrames()>1) concatSlices = false;

        so two three-slice stacks come back `1/6/1` here where `createHypervol` gives them
        `1/3/2`. Four things a reading gets wrong:

        * **`slices` and `frames` are reassigned inside the loop that reads them** (`:266`,
          `:272`) — the inner triple loop bounds are therefore the *current* image's, which
          is what lets images of different depths be joined along t.
        * **`slices2 = slices` in the else arm** (`:274`), so joining along frames leaves
          the result's slice count as the **last** image's rather than the first's or a sum.
        * **`concatSlices` is cleared before the dimension check reads it** (`:244-248`), so
          an image with more than one frame both switches the axis and then has to match the
          first image's slice count exactly.
        * **the guard is bit depth, channels and slices — not width and height** (`:246-248`).
          Differently-sized images are accepted and padded, centred, at `:285-288`. Measured:
          a 5x4 plane beside a 7x6 one gives the same digest `createHypervol` does.

        `keepCalibration` is the one thing here that `createHypervol` does not have: the
        result keeps the first image's calibration only if **every** source agrees on the
        three pixel dimensions (`:252-256`), where the plain path takes it unconditionally.

        The `channels>1` block (`:296-302`) is where `copyLuts` lives, and `mode = 0`
        (`:297`) is the case worth knowing: a plain multi-channel first image gives an
        out-of-range mode, which `CompositeImage`'s constructor turns into **COLOR**
        (`:45-46`), and `copyLuts` then declines to change it because the source is not a
        composite. So the display mode of the result is `images[0]`'s and nobody else's.

        **It deletes nothing.** `keep` decides only whether each processor is duplicated
        (`:281-282`), so with `keep = false` the concatenated stack shares the sources' pixel
        arrays and the sources are then `close()`d (`:307-311`) with their stacks intact.
        """
        n = len(images)                                  # :230
        width = images[0].width                          # :231
        height = images[0].height                        # :232
        bit_depth = images[0].bit_depth()                # :233
        channels = images[0].n_channels                  # :234
        slices = images[0].n_slices                      # :235
        frames = images[0].n_frames                      # :236
        concat_slices = slices > 1 and frames == 1        # :237
        keep_calibration = True                          # :238
        cal = images[0].calibration                      # :239
        self.max_width = width                           # :240
        self.max_height = height                         # :241

        for i in range(1, n):                            # :243
            if images[i].n_frames > 1:                   # :244-245
                concat_slices = False
            if (images[i].bit_depth() != bit_depth       # :246-251
                    or images[i].n_channels != channels
                    or (not concat_slices and images[i].n_slices != slices)):
                IJ.error(self.plugin_name,
                         "Images do not all have the same dimensions or type")
                return None
            cal2 = images[i].calibration                 # :252
            if (cal2.pixel_width != cal.pixel_width      # :253-256
                    or cal2.pixel_height != cal.pixel_height
                    or cal2.pixel_depth != cal.pixel_depth):
                keep_calibration = False
            if images[i].width > self.max_width:         # :257-258
                self.max_width = images[i].width
            if images[i].height > self.max_height:       # :259-260
                self.max_height = images[i].height

        stack2 = image_stack.Stack(self.max_width, self.max_height, None)   # :262
        slices2 = 0                                      # :263
        frames2 = 0                                      # :263
        for i in range(n):                               # :264
            stack = image_stack.stack_of(images[i])      # :265
            slices = images[i].n_slices                  # :266
            if concat_slices:                            # :267-270
                # `:268` re-reads what `:266` just read. Transcribed as ij1 wrote it; a
                # mutation removing it cannot be observed.
                slices = images[i].n_slices
                slices2 += slices
                frames2 = frames
            else:                                        # :271-275
                frames = images[i].n_frames
                frames2 += frames
                slices2 = slices
            for f in range(1, frames + 1):               # :276
                for s in range(1, slices + 1):           # :277
                    for c in range(1, channels + 1):     # :278
                        # `getStackIndex`'s arithmetic written out: channel fastest, then z,
                        # then t — and against **this** image's `slices`, not the first's.
                        index = ((f - 1) * channels * slices          # :279
                                 + (s - 1) * channels + c)
                        ip = stack.get_processor(index)   # :280
                        # `keep` decides a **copy**, and its absence decides an alias: ij1
                        # hands the concatenated stack the sources' own arrays when not
                        # keeping. That aliasing cannot reach the result here, because
                        # `image_stack.image_of` goes through `volume()` and `np.stack`
                        # copies (ADR 0007) — so a mutant swapping this test survives the
                        # whole reference. Transcribed as ij1 wrote it, with the reach
                        # named rather than asserted.
                        if keep:                         # :281-282
                            ip = ip.like(ip.pixels.copy())
                        label = stack.get_slice_label(index)          # :283
                        ip2 = ip                         # :284
                        # **The same four lines `concat` has** (`:220-223`), and they are
                        # duplicated in ij1 too — one method per path, each with its own
                        # copy of the centred pad. Kept as two copies rather than
                        # extracted, because a helper here would be one line neither
                        # `:220-223` nor `:285-288` cites, and ij1 has already let the two
                        # drift on the `keep` test above them.
                        if (ip.width != self.max_width   # :285
                                or ip.height != self.max_height):
                            ip2 = image_processor.insert(             # :286-287
                                ip.create_processor(self.max_width, self.max_height), ip,
                                (self.max_width - ip.width) // 2,
                                (self.max_height - ip.height) // 2)
                        stack2.add_slice_processor(ip2, label)        # :289

        imp2 = image_stack.image_of(new_title, stack2)    # :294
        imp2.set_dimensions(channels, slices2, frames2)   # :295
        if channels > 1:                                 # :296
            mode = 0                                     # :297
            if images[0].composite:                      # :298-299
                mode = images[0].display_mode
            imp2 = composite_image.wrap(imp2, mode)      # :300
            composite_image.copy_luts(imp2, images[0])   # :301
        if channels > 1 and frames2 > 1:                 # :303-304
            imp2.open_as_hyperstack = True
        if keep_calibration:                             # :305-306
            imp2.calibration = replace(cal)
        if not keep:                                     # :307-312
            for i in range(n):
                images[i].changes = False                # :309
                images[i].close()                        # :310
        return imp2                                      # :313

    # -- the dialog ----------------------------------------------------------
    def show_dialog(self) -> bool:
        """showDialog, Concatenator.java:316-422 — and the interesting part is what is *not* here.

        **The `if (!macro)` block at `:372-380` is skipped rather than refused**, and
        establishing that took reading the loop it feeds rather than the block itself.

        It registers this plugin as an `ItemListener` on every Choice and on the first
        Checkbox, and `itemStateChanged` (`:434-464`) then maintains two states: with
        All-open ticked, every Choice is selected in order and **disabled**; otherwise, every
        Choice after a `-- None --` is forced to `-- None --` and disabled. PyFiji's
        `GenericDialog` has no `getChoices()`/`getCheckboxes()` and no widget objects to
        register on — the Qt layer owns those — so a first draft refused the arm.

        That would have been wrong, because **neither state can change the result**:

        * with `all_windows` true the read loop ignores the Choices entirely and uses `i`
          (`:398-399`), so what they were forced to show is never read;
        * without it, the loop **breaks at the first `-- None --`** (`:405`), so a Choice
          after one is never read either — forced to None or not.

        So the listener is cosmetic by construction, and the honest transcription is to omit
        it and say why. A refusal here would have cost the whole row for a difference nothing
        can observe.

        What *is* transcribed and worth keeping straight:

        * **`macro` is ORed, not assigned** (`:319`), so `run("")`'s false can still become
          true from the options string while a plugin's non-empty argument cannot become
          false.
        * **`maxEntries` is rewritten under a macro** (`:327-335`) to however many
          consecutive `imageN=` keys the options string has, which is what stops the dialog
          adding Choices a macro never named — and `:325-326` rewrites `stack1`/`stack2` to
          `image1`/`image2` first, with `replaceAll("stack", "image")` over the **whole**
          string, so a title containing the letters `stack` is rewritten too.
        * **the count loop is `while(true)` with a break** (`:329-334`) and it stops at the
          first gap, so `image1= image3=` gives `maxEntries = 1`.
        * **two open windows are the minimum** (`:343-346`), and **two selections** are
          checked again after the read (`:412-415`) — the guard the array door does not have.
        """
        global _all_option, _keep_option, _im4d_option
        all_windows = False                              # :317
        self.batch = _INTERPRETER_BATCH_MODE             # :318
        options = macro.get_options()
        # `:319` is `macro || (IJ.isMacro() && Macro.getOptions()!=null)`. PyFiji has no
        # `isMacro` flag and does not need one here for the reason `rgb_stack_merge` gives:
        # options are only ever set by `IJ.run`, which sets that flag too.
        self.macro = self.macro or options is not None   # :319
        if menus.command_in_use("Stack to Image5D") and not self.batch:    # :320-321
            self.im4d = True
        self.showing_dialog = options is None            # :322
        if self.macro:                                   # :323-336
            options = macro.get_options()                # :324
            if "stack1" in options and "stack2" in options:                # :325-326
                macro.set_options(options.replace("stack", "image"))
            macro_image_count = 0                        # :327
            options = macro.get_options()                # :328
            while True:                                  # :329-334
                if f"image{macro_image_count + 1}" in options:
                    macro_image_count += 1
                else:
                    break
            self.max_entries = macro_image_count         # :335

        w_list = WindowManager.images                    # :339
        if not w_list:                                   # :340-342
            IJ.error("No windows are open.")
            return False
        if len(w_list) < 2:                              # :343-346
            IJ.error("Two or more windows must be open")
            return False
        n_images = len(w_list)                           # :347

        # `:349-361` — ij1 writes `""` for an ID whose image `getImage` returned null, which
        # PyFiji's list cannot contain; the sentinel goes on the end of the second array.
        titles = [imp.title for imp in w_list]           # :351-359
        titles_none = titles + [NONE]                    # :350, :361

        gd = generic_dialog.GenericDialog(self.plugin_name)               # :363
        gd.add_checkbox("All_open windows", _all_option)                  # :364
        gd.add_choice("Image1:", titles, titles[0])                      # :365
        gd.add_choice("Image2:", titles, titles[1])                      # :366
        for i in range(2, min(n_images + 1, self.max_entries)):           # :367-368
            gd.add_choice(f"Image{i + 1}:", titles_none, titles_none[i])
        gd.add_string_field("Title:", self.newtitle, 16)                  # :369
        gd.add_checkbox("Keep original images", _keep_option)             # :370
        gd.add_checkbox("Open as 4D_image", _im4d_option)                 # :371
        # `:372-380`, the item-listener wiring — omitted, and the docstring says why.
        gd.show_dialog()                                 # :381
        if gd.was_canceled:                              # :383-384
            return False

        # `:385-393` — the checkboxes and the string field, in ij1's own order. The Choices
        # are read further down, at `:403`, and `GenericDialog`'s counters are per widget
        # type so the interleaving costs nothing.
        all_windows = gd.get_next_boolean()              # :385
        _all_option = all_windows                        # :386
        self.newtitle = gd.get_next_string()             # :388
        self.keep = gd.get_next_boolean()                # :390
        _keep_option = self.keep                         # :391
        self.im4d = gd.get_next_boolean()                # :392
        _im4d_option = self.im4d                         # :393

        tmp_imp_arr: list[ImagePlus | None] = [None] * (n_images + 1)      # :394
        tmp_str_arr: list[str | None] = [None] * (n_images + 1)            # :395
        index = 0                                        # :396
        count = 0                                        # :396
        for i in range(n_images + 1):                    # :397
            if all_windows:                              # :398-399
                index = i
            else:                                        # :400-404
                if i == min(n_images + 1, self.max_entries):                # :401
                    break
                index = gd.get_next_choice_index()       # :403
            if index >= n_images:                        # :405
                break
            if titles[index] != "":                      # :406-410
                tmp_str_arr[count] = titles[index]
                tmp_imp_arr[count] = w_list[index]
                count += 1
        if count < 2:                                    # :412-415
            IJ.error(self.plugin_name, "Please select at least 2 images")
            return False

        self.image_titles = tmp_str_arr[:count]          # :417, :419
        self.images = tmp_imp_arr[:count]                # :418, :420
        return True                                      # :421

    def item_state_changed(self, source_is_all_windows: bool) -> None:
        """itemStateChanged, Concatenator.java:434-464 — not transcribed, and not reachable.

        Two arms over the dialog's own `Choice` widgets: All-open selects each in order and
        disables them all, and any other change forces every Choice after a `-- None --` to
        `-- None --` and disables it. PyFiji's `GenericDialog` exposes no widget objects, so
        neither arm has anything to act on — and `show_dialog`'s docstring is where the case
        for skipping the wiring rather than refusing it is made: both states are ones the
        read loop ignores, so nothing observable depends on this method.

        It is here as a raiser rather than as an absence so that a future
        `GenericDialog.get_choices` has a place to land, and so that anything that *does*
        find a way to call it says so loudly.
        """
        raise NotTranscribed(
            "Concatenator.itemStateChanged (Concatenator.java:434-464) adjusts the "
            "dialog's own Choice widgets, which PyFiji's GenericDialog does not expose; "
            "see show_dialog for why the wiring is omitted rather than refused — neither "
            "state it maintains can change what the read loop reads")

    # -- the two helpers -----------------------------------------------------
    def set_im5d(self, value: bool) -> None:
        """setIm5D, Concatenator.java:466-469 — **both a static and the instance field**.

            im4D_option = bool;
            im4D = bool;

        The static is what the *dialog* opens on and the instance field is what
        `createHypervol` reads (`:200`), so one call changes this run and every later
        dialog. Nothing in the ij1 tree calls it; it is an API for Image5D, which is the
        plugin `showDialog` also asks `Menus.commandInUse` about.

        Four reference rows drive it, and they are the only ones that can show `:200-203`
        being skipped: with it false, two masks come back `1/2/1` and not a hyperstack.
        """
        global _im4d_option
        _im4d_option = value                             # :467
        self.im4d = value                                # :468

    def find_max_dimensions(self, images) -> None:
        """findMaxDimensions, Concatenator.java:471-491 — two fields, not a return value.

            boolean first = true;
            int dataType = 0;
            maxWidth = maxHeight = 0;
            for (int i = 0; i < images.length; i++) {
                if (images[i] != null) {
                    currentImp = images[i];
                    if (first) { dataType = currentImp.getType(); first = false; }
                    if (currentImp.getType() != dataType) continue;
                    if (currentImp.getWidth()>maxWidth) maxWidth = currentImp.getWidth();
                    if (currentImp.getHeight()>maxHeight) maxHeight = currentImp.getHeight();
                }
            }

        Three things eleven reference rows settle:

        * **an image whose type differs from the first non-null one's is skipped**, so a
          *bigger* second image of the wrong type does not enlarge the canvas — and a bigger
          first image of the wrong type does, because it is the one that sets `dataType`.
          Measured both ways: `[msk1, s16]` answers `5x4` where `s16` is 7x6, and
          `[s16, msk1]` answers `7x6`.
        * **a null is skipped** without ending the scan, unlike `concatenate`'s loop.
        * **both fields start at 0**, so an empty array answers `0x0` — and `createHypervol`
          would then build a 0x0 stack. Unreachable through `concatenate`, which throws on
          an empty array first.

        `dataType = 0` (`:474`) is dead: `first` is true on the first non-null image, which
        overwrites it, and nothing reads it before then. Transcribed anyway, because it is
        what makes the *initial* comparison vacuous rather than absent.
        """
        first = True                                     # :472
        data_type = 0                                    # :474
        self.max_width = 0                               # :475
        self.max_height = 0                              # :475
        for imp in images:                               # :476
            if imp is None:                              # :477
                continue
            if first:                                    # :479-482
                data_type = imp.image_type
                first = False
            if imp.image_type != data_type:              # :483-484
                continue
            if imp.width > self.max_width:               # :485-486
                self.max_width = imp.width
            if imp.height > self.max_height:             # :487-488
                self.max_height = imp.height


def _palette_of(imp: ImagePlus):
    """`imp.getProcessor().getColorModel()` for `new ImageStack(w, h, cm)` at `:165`.

    A `ColorProcessor` has a `DirectColorModel` rather than an `IndexColorModel`, and
    `ImageStack.getProcessor` hands `null` to a `ColorProcessor` regardless (`:323`) — so an
    RGB source's colour model has no reachable effect and `None` is the honest value.
    Everything else carries the image's palette, which is how a concatenation of
    inverting-LUT planes keeps the inversion on the slices it hands back.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    if imp.image_type == COLOR_RGB:
        return None
    return imp.color_model.palette

#: `IJ_Props.txt`'s `tools_02` (#91), and the **first row of `Image ▸ Stacks ▸ Tools `** a click
#: can run — note the double space, which is the install's own and which `command-inventory.tsv`
#: measured. Another `PlugIn` at a bare class name, so `run("")` is the live path and no
#: `PlugInFilterRunner` is owed.
#:
#: **Nothing here raises by name.** `Concatenator`'s one unbuilt method is `itemStateChanged`,
#: which adjusts the dialog's own `Choice` widgets — and the wiring that would call it is
#: **omitted rather than refused**, because both of the states it maintains are ones the selection
#: loop ignores (see `show_dialog`). So a click and a macro both reach a real concatenation, and
#: the `concatenate(imp1, imp2, false)` call `smFRETSpotFinder` makes is asserted against 123
#: measured rows.
MENU_ROWS = {"Concatenate...": ""}                        # tools_02
MENU_COMMAND = Concatenator
