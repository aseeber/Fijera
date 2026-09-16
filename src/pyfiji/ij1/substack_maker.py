"""TRANSCRIPTION — ij/plugin/SubstackMaker.java, `Image ▸ Stacks ▸ Tools ▸ Make Substack...`
and `Image ▸ Hyperstacks ▸ Make Subset...`.

265 lines, two rows, two submenus, **one argument**. For
[#393](https://github.com/aseeber/PyFiji/issues/393); findings in
`docs/wayfinder/substack-maker-rows.md`.

    Image ▸ Stacks ▸ Tools  ▸ Make Substack...   ij.plugin.SubstackMaker   IJ_Props.txt:176 tools_06
    Image ▸ Hyperstacks ▸ Make Subset...         ij.plugin.SubstackMaker   IJ_Props.txt:189 hyperstacks05

TWO ROWS THAT ARE THE SAME CLICK, AND ONE DIGEST SAYS SO
========================================================
Both props entries are a **bare class name**, so both arguments are `""` and `run` never
reads `arg` — there is no `equals` anywhere in the class. The reference agrees:
`docs/wayfinder/command-effects.tsv:201` (`Make Substack...`) and `:212` (`Make Subset...`)
have identical `pre_a`/`pre_b`, identical `after_a`/`after_b` and `THREW` on both specimens,
and `docs/wayfinder/cell-reproducibility.tsv:201`/`:212` give the two rows **one**
`run_one_digest`, `cecdad65557b88e0`, taken in a second JVM. That digest is
`sha256(outcome + NUL + obs)`, so it is the whole observable agreeing rather than the three
keys the cell names.

`ij.plugin.StackReverser` (#391) is the standing precedent for one class answering two menu
paths at one argument, and the two differ in exactly one way worth naming: there the two
labels are *synonyms* for one operation, and here the second label — `Make Subset...`, filed
under `Image ▸ Hyperstacks` — names the arm this module **refuses**. See
`SUBHYPERSTACK_MAKER_ABSENT`.

WHAT THE TWO CELLS MEASURE, AND IT IS NOT THE SUBSTACK
=======================================================
Both cells are `THREW`, and every term of both is the *parse* failing:

    after_a   wins=Results|Log; log=Substack Maker: Invalid input string:   \\n   \\n
              "" \\n ; threw=java.lang.RuntimeException: Macro canceled

The chain is four statements long and no part of it is this class's arithmetic.
`command_effects.js:2333` sets `IJ.redirectErrorMessages(true)` and `:2334` runs the row
with `OPTIONS = "path=<tmp>/o.tif"` (`:517`). So `Macro.getOptions()` answers, `showDialog`
takes its macro arm, and `getNextString` for `Slices:` finds no `slices=` key and returns the
field's **own default** — which `:156` ships as `""`. `makeSubstack("")` reaches
`Integer.valueOf("")` at `:127`, the `catch (Exception e)` at `:133` turns it into
`IJ.error("Substack Maker", ...)` at `:135`, and that error's non-null title sets
`Macro.abort` (`IJ.java:843`, `:852-853`). The throw is then one frame **above** the command:
`IJ.run`'s own `testAbort()` at `IJ.java:329` calls `IJ.abort` (`:2477-2480`), which raises
`RuntimeException(Macro.MACRO_CANCELED)` because the ImageJ window exists.

**So `stackList` and `stackRange` are ungraded by any committed cell**, and the reason is
structural rather than an oversight of the sweep: the macro fork's reference arm reads every
absent key back as the widget's own text (`docs/wayfinder/the-macro-fork.md`), and this
dialog's one text field ships empty. There is no options string short of naming `slices=`
that makes this row do its work, which is why `docs/wayfinder/macro-fork.tsv:201`/`:212` file
both rows as `checkbox+get-options` with verdict `refused`. The two extraction methods are
transcribed against ij1's source and graded by `tests/test_substack_maker.py` §4-§6 instead.

AND THE WINDOWED ARM STOPS AT A CLASS TWO OTHER ROWS ALREADY WAIT ON
=====================================================================
`:155`'s message carries a newline, so `addMessage` builds an `ij.gui.MultiLineLabel`
(`GenericDialog.java:794-795`) — a `Canvas` whose height is its own line count — and
`generic_dialog.layout` refuses by name. **Every windowed click on either row stops there**,
before `show_listener` is consulted, which puts `:163-170` out of reach and leaves `:150-151`
in it.

**The rows are still built**, and `ij.plugin.ZProjector` is the standing precedent:
`Z Project...`'s windowed arm refuses on the same class for the same reason
(`z_projector.LUT_MESSAGE`, two newlines) and `z_projector.MENU_ROWS` declares no gap.
`ij.plugin.LutApplier` is the second customer and this class is the third, so the mechanism
gains a customer rather than the queue gaining a name — `ij.gui.MultiLineLabel` is in none of
`command_survey.MECHANISM_NAMES`' 34 entries, because no row is declared against it.

That is #317's *"a row whose dialog cannot be laid out is `NeedsMechanism`"* read at its
boundary, and the boundary is where the **macro** arm goes. `Reduce Dimensionality...` could
not work on any image: its dialog refuses and its measured cell is an error. This class's
macro arm does the command's whole work — `slices=2-4` builds and shows the substack, which
`tests/test_substack_maker.py` §3 drives — so refusing the rows outright would turn away the
one arm that works and the two cells that are reproduced.

THE STATICS, AND WHY NEITHER CELL COULD HAVE WRITTEN ONE
=========================================================
`staticDelete` and `staticNoCreate` (`:29`, `:31`) are written only under `if (!isMacro)`
(`:168-171`), and every row of `command-effects.tsv` was driven under macro options. So this
class cannot appear in `docs/wayfinder/static-writers.tsv`, and it does not — the census is
26 changing writes over 11 escaping rows and none of them is this class. The pair is
transcribed anyway, because a *click* writes them and the next click reads them back.

NOT TRANSCRIBED, named where each one is:

* **`ij.plugin.SubHyperstackMaker`**, the whole class, at `run:38` — `SUBHYPERSTACK_MAKER_ABSENT`.
* **`Recorder.recordCall`** at `:175`. `recordCall(String)` returns at
  `Recorder.java:370-371` unless `recordingEnabled() && scriptMode`, and both are false with
  no Recorder frame — the reading `ij1/concatenator.py` and `ij1/coordinates.py` already
  measured, and the same one `ij1/clipboard.py` records for its three sites. A measured
  no-op, so there is nothing here for it to do.

Nothing else. Every other statement of the class is below.
"""
from __future__ import annotations

from dataclasses import replace

from pyfiji.ij1 import duplicator, generic_dialog, image_processor, image_stack, macro
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `SubstackMaker.java:29` and `:31` — `private static boolean staticDelete` and
#: `staticNoCreate`, the two fields that outlive the instance. Module-level here because
#: ij1's are class-level and PyFiji builds a fresh `SubstackMaker` per click
#: (`executer.COMMANDS` holds the class, not an instance), so an instance attribute would
#: reset between clicks and ij1's does not.
#:
#: **The pair is a latch in one direction.** `:166-167` sets `staticDelete = delete = true`
#: whenever *Do_not create substack* is ticked — under a macro too, which is the one write
#: that is not guarded by `!isMacro` — so a scripted `do_not` run leaves the *Delete slices*
#: box ticked for the next person who opens the dialog by hand. `tools/static_writers.py`'s
#: census cannot see it, because no row of the reference sweep ticks a checkbox at all.
_static_delete = False
_static_no_create = False


def reset_statics():
    """Not ij1's. Puts `:29` and `:31` back, for a test that must not leak into the next.

    `ij1/macro.py`'s `reset` and `ij1/undo.py`'s are the precedent: ij1 has no such method
    because a JVM restart is its reset, and a test process has none.
    """
    global _static_delete, _static_no_create

    _static_delete = False
    _static_no_create = False


#: What `run:38` refuses with, and it is a **refusal at the arm** rather than a `MENU_GAPS`
#: entry at the row — `stack_reverser.COMPOSITE_SETUP_ABSENT`'s shape and
#: `color_thresholder`'s distance from a user. Both rows are built: their measured clicks
#: reach `:41` and complete, so a `MENU_GAPS` entry would refuse the very cell this module
#: reproduces.
#:
#: **And this arm is reachable, which is the half worth writing down.** #391's composite
#: branch was unreachable from either of its rows; this one is entered by any hyperstack or
#: any composite in front, and PyFiji has doors that make both — `ij.create_hyper_stack`
#: (`IJ.java:2367`) and the eight `composite_image.wrap` call sites `stack_reverser` already
#: enumerated. `tests/test_substack_maker.py` §3 derives that rather than asserting it, by
#: driving the refusal through `Image ▸ Hyperstacks ▸ New Hyperstack...`.
#:
#: **So `Make Subset...` refuses on exactly the images its submenu is named for.** That is
#: the honest reading of this ticket and not a slip: the row's own label describes
#: `ij.plugin.SubHyperstackMaker`'s dialog, and `ij.plugin.SubstackMaker` is what
#: `IJ_Props.txt:189` binds the label to. One props entry, two classes, and the second is a
#: `PlugIn` this port does not hold.
SUBHYPERSTACK_MAKER_ABSENT = (
    "ij.plugin.SubHyperstackMaker (SubHyperstackMaker.java:16-185), the class every "
    "hyperstack and every composite is handed to at SubstackMaker.java:38. It is a second "
    "PlugIn with its own three-field Subhyperstack Maker dialog (:37-47), its own list "
    "parser (parseList, :143-183, a different grammar from this class's) and its own "
    "per-channel LUT and display-range copy (:115-131), so it is "
    "a class this ticket would have had to transcribe rather than a statement this one "
    "leaves out -- and no committed cell reaches it, because neither of ADR 0014's two "
    "specimens is a hyperstack or a composite")


class SubstackMaker:
    """SubstackMaker, SubstackMaker.java:28-265 — a `PlugIn`, six methods, five fields.

    ij1's class comment names one of the two rows and describes the whole grammar:

        This plugin implements the Image/Stacks/Tools/Make Substack command.
        ... It takes three types of inputs: a range of images (e.g. 2-14), a range of
        images with an increment (e.g. 2-14-3), or a list of images (e.g. 7,9,25,27,34,132).

    **Three input kinds and two parsers**, because a range with an increment is the range
    parser reading its own tail a second time (`:100-107`). The fork is one `indexOf("-")`
    at `:93`, so `7,9,25` and `2-14` do not share a statement after it — which is why
    `stackList` and `stackRange` are near-duplicates that differ in four places rather than
    one method with a flag. Those four differences are `stackList`'s `methodCall` guard
    (`:194`), its missing progress bar, its missing `setCalibration` (`:260`) and its
    `numList[i]-j` against `i-j` (`:190`, `:234`); each is named at the line.
    """

    def __init__(self):
        self.delete = False                                  # :30
        self.no_create = False                               # :32
        #: `:33` — set only by the static `run(ImagePlus,String)` at `:71`, read only by
        #: `stackList:194`. A menu click leaves it false for its whole life, which is what
        #: makes `:194`'s `!methodCall || !delete` always true through the row.
        self.method_call = False

    # -- the menu entry point ----------------------------------------------
    def run(self, arg):
        """SubstackMaker.run, SubstackMaker.java:35-52 — **one guard and one dispatch.**

            ImagePlus imp = IJ.getImage();
            if (imp.isHyperStack() || imp.isComposite()) {
                (new SubHyperstackMaker()).run("");
                return;
            }
            ImageStack stack = imp.getStack();
            int size1 = stack.size();
            String userInput = showDialog();
            if (userInput==null)
                return;
            ImagePlus imp2 = makeSubstack(imp, userInput);
            if (imp2!=null && !noCreate)
                imp2.show();
            if (delete && stack.isVirtual() && stack.size()==size1)
                IJ.log("This virtual stack does not support delete: "+stack.getClass().getName());

        **`arg` is never read**, which is what makes two menu rows one behaviour. Both props
        entries are bare class names (`IJ_Props.txt:176`, `:189`), so both arrive here as
        `""`.

        **`size1` is read before the dialog and compared after it** (`:42`, `:50`), and the
        comparison is the only use either has. It is a *test of the stack subclass* worn as a
        test of the size: a resident stack's `deleteSlice` always shortens it, so `size()`
        can equal `size1` after a delete only when `deleteSlice` did nothing — which is what
        ij1's comment at `:49` says of the FFMPEG and Bio-Formats virtual stacks. Unreachable
        here, and derived rather than assumed: `ImageStack.isVirtual` is `return false`
        (`ImageStack.java:381-383`), PyFiji has no `Stack` subclass that overrides it, and
        `image_stack.Stack.is_virtual`'s own docstring says so. The same `False` also makes
        `:184`/`:226`'s `virtualStack` dead, and therefore `:217-218` and `:261-262`.

        **`imp2.show()` is guarded twice and one of the two guards is redundant** (`:47`):
        `noCreate` means *do not build the substack at all*, so the loop at `:191`/`:235`
        adds nothing, `stack2` stays null and `makeSubstack` has already returned `None` at
        `:213`/`:256`. The `imp2!=null` half alone would do. Transcribed as ij1 wrote it, and
        the redundancy is worth naming because it is what makes `run(ImagePlus,String)`'s
        `do_not` arm coherent: `:73-74` returns the **source** image, and the only thing that
        keeps a null substack off the screen on the menu path is this line's first half.
        """
        imp = IJ.get_image()                                 # :36
        if imp is None:                                      # `get_image`'s divergence
            return
        if imp.is_hyperstack() or imp.composite:             # :37
            # `:38-39` — `(new SubHyperstackMaker()).run("")` and the return under it.
            raise NotTranscribed(f"PyFiji has no {SUBHYPERSTACK_MAKER_ABSENT}")
        stack = image_stack.stack_of(imp)                    # :41
        size1 = stack.size()                                 # :42
        user_input = self.show_dialog()                      # :43
        if user_input is None:                               # :44
            return                                           # :45
        imp2 = self.make_substack(imp, user_input)           # :46
        if imp2 is not None and not self.no_create:          # :47
            imp2.show()                                      # :48
        if self.delete and stack.is_virtual() and stack.size() == size1:   # :50
            # `:51`. ij1 prints the fully qualified name of the stack's class; PyFiji's
            # `Stack` subclasses are unqualified, so the text after the colon would read
            # `Stack` where ij1 reads `ij.plugin.FileInfoVirtualStack`. Named rather than
            # papered over, and unreachable either way — see this method's second paragraph.
            IJ.log("This virtual stack does not support delete: "
                   + type(stack).__name__)

    # -- the static entry point --------------------------------------------
    @staticmethod
    def run_image(imp, range_or_list):
        """SubstackMaker.run(ImagePlus,String), SubstackMaker.java:61-77 — **the static.**

            SubstackMaker sm = new SubstackMaker();
            sm.delete = rangeOrList.contains("delete ");
            sm.noCreate = rangeOrList.contains("do_not ");
            if (sm.delete)
                rangeOrList = rangeOrList.replace("delete ","");
            if (sm.noCreate) {
                rangeOrList = rangeOrList.replace("do_not ","");
                sm.delete = true;
            }
            sm.methodCall = true;
            ImagePlus imp2 = sm.makeSubstack(imp, rangeOrList);
            if (sm.delete)
                return imp;
            else
                return imp2;

        Named `run_image` because Python has no overloading and `run(String)` is the door —
        `ij1/distribution.py`'s `run_table` is the precedent for the spelling.

        **It has no caller in the pinned tree**, measured: `SubstackMaker` appears in no
        other `.java` file of ImageJ-1.54p. Its audience is named at `:175` instead, where
        `Recorder.recordCall` writes `SubstackMaker.run(imp, "…")` into a script — so this
        method is the class's *recorded* form, and transcribing it is what makes a recorded
        macro replayable the day a Recorder exists.

        **Two prefixes, and `do_not ` implies `delete `** (`:67-70`) — so there is no way to
        ask the static for *build nothing and keep every slice*, and the `if (sm.delete)
        return imp` at `:73-74` then hands back the **source** image with its slices removed.
        A caller that passed `do_not 2-14` and expected `null` gets a live `ImagePlus`.

        **`contains` and not `startsWith`**, so `2-14 delete ` deletes too, and `replace`
        strips the prefix wherever it sat. Transcribed as written; a range string with a
        space in it is already outside the grammar `:93-131` parses.
        """
        sm = SubstackMaker()                                 # :62
        sm.delete = "delete " in range_or_list               # :63
        sm.no_create = "do_not " in range_or_list            # :64
        if sm.delete:                                        # :65
            range_or_list = range_or_list.replace("delete ", "")     # :66
        if sm.no_create:                                     # :67
            range_or_list = range_or_list.replace("do_not ", "")     # :68
            sm.delete = True                                  # :69
        sm.method_call = True                                # :71
        imp2 = sm.make_substack(imp, range_or_list)          # :72
        if sm.delete:                                        # :73
            return imp                                       # :74
        return imp2                                          # :76

    # -- the parser --------------------------------------------------------
    def make_substack(self, imp, user_input):
        """SubstackMaker.makeSubstack, SubstackMaker.java:79-140 — **the title, then the fork.**

            boolean hasFrames = imp.getNFrames()==imp.getStackSize();
            String stackTitle = "Substack ("+userInput+")";
            if (stackTitle.length()>25) {
                int idxA = stackTitle.indexOf(",",18);
                int idxB = stackTitle.lastIndexOf(",");
                if(idxA>=1 && idxB>=1){
                    stackTitle = stackTitle.substring(0,idxA) + ", ... "
                               + stackTitle.substring(idxB+1);
                }
            }
            ... int idx1 = userInput.indexOf("-");
            if (idx1>=1) { ... stackRange(...) } else { ... stackList(...) }
            catch (Exception e) { IJ.showProgress(1,1);
                                  IJ.error("Substack Maker", "Invalid input string:  \\n \\n  \\""+userInput+"\\""); }
            if (hasFrames && imp2!=null) imp2.setDimensions(1, 1, imp2.getStackSize());

        **`indexOf("-")>=1` and not `>=0`**, so a leading minus is not a range: `-5` falls to
        the list parser, which hands `-5` to `Integer.valueOf` and gets `-5` back, and then
        `stackList` asks the stack for slice `-5` and the `catch` turns that into the same
        *Invalid input string* the parse failure produces. One error message, two causes.

        **The `catch` is `Exception` and covers the extraction, not only the parse.** Both
        `stackList` and `stackRange` are declared `throws Exception` (`:181`, `:223`) and
        neither throws one itself — what reaches here is `ImageStack.getPixels`'
        `IllegalArgumentException` for an out-of-range slice (`ImageStack.java:214-218`,
        which `image_stack.Stack.get_pixels` raises as `IndexError`). So `1-99` on a
        17-slice stack reports a parse error about a string that parsed perfectly, **after**
        having already built and thrown away 17 cropped slices.

        **The message quotes the remainder, not what was typed.** `:124` reassigns the
        `userInput` **parameter** as the list parser consumes it, so `7,9,x` reports *Invalid
        input string: "x"* and `7,x,9` reports *"x,9"*. The range arm reads into two new
        locals at `:95-96` and does not, so this is a property of one of the two arms; it is
        also why neither committed cell shows it, both having been driven with an empty
        string that has no comma in it.

        **The title elision is dead for every input under 26 characters** and its two
        guards disagree about what they are indexing: `indexOf(",", 18)` counts from
        character 18 of `"Substack (" + userInput + ")"`, so the first eight characters of
        `userInput` can never hold the comma it looks for. A 17-item list therefore elides
        from its ninth character and not from its first comma.

        **`hasFrames` is read at the top and applied at the bottom** (`:80`, `:137-138`),
        over the *source* image's shape and the *result's* size: a t-stack of n frames
        produces a substack whose n' slices are declared frames rather than slices. It is
        false for both of ADR 0014's specimens, whose `img.dims` are `1,17,1` and `1,16,1` —
        `getNFrames()` is 1 and `getStackSize()` is 17 and 16 — so no committed cell grades
        it. Transcribed against `:80`; §6 grades it on a built t-stack.
        """
        has_frames = imp.n_frames == imp.stack_size()        # :80
        stack_title = f"Substack ({user_input})"             # :81
        if len(stack_title) > 25:                            # :82
            idx_a = stack_title.find(",", 18)                # :83
            idx_b = stack_title.rfind(",")                   # :84
            if idx_a >= 1 and idx_b >= 1:                    # :85
                str_a = stack_title[:idx_a]                  # :86
                str_b = stack_title[idx_b + 1:]              # :87
                stack_title = str_a + ", ... " + str_b       # :88
        imp2 = None                                          # :91
        try:                                                 # :92
            idx1 = user_input.find("-")                      # :93
            if idx1 >= 1:                                    # :94, a range
                rng_start = user_input[:idx1]                # :95
                rng_end = user_input[idx1 + 1:]              # :96
                first = _int_value(rng_start)                # :97-98
                inc = 1                                      # :99
                idx2 = rng_end.find("-")                     # :100
                if idx2 >= 1:                                # :101
                    rng_end_and_inc = rng_end                # :102
                    rng_end = rng_end_and_inc[:idx2]         # :103
                    rng_inc = rng_end_and_inc[idx2 + 1:]     # :104
                    inc = _int_value(rng_inc)                # :105-106
                last = _int_value(rng_end)                   # :108-109
                imp2 = self.stack_range(imp, first, last, inc, stack_title)   # :110
            else:                                            # :111, a list
                count = 1                                    # :112
                for ch in user_input:                        # :113-114
                    if ch == ",":                            # :115
                        count += 1
                num_list = [0] * count                       # :117
                for i in range(count):                       # :118
                    idx2 = user_input.find(",")              # :119
                    if idx2 > 0:                             # :120
                        num = user_input[:idx2]              # :121
                        num_list[i] = _int_value(num)        # :122-123
                        user_input = user_input[idx2 + 1:]   # :124
                    else:                                    # :125
                        num = user_input                     # :126
                        num_list[i] = _int_value(num)        # :127-128
                imp2 = self.stack_list(imp, count, num_list, stack_title)     # :131
        except Exception:                                    # :133
            IJ.show_progress_index(1, 1)                     # :134
            IJ.error("Substack Maker",                       # :135
                     f'Invalid input string:  \n \n  "{user_input}"')
        if has_frames and imp2 is not None:                  # :137
            imp2.set_dimensions(1, 1, imp2.stack_size())     # :138
        return imp2                                          # :139

    # -- the dialog --------------------------------------------------------
    def show_dialog(self):
        """SubstackMaker.showDialog, SubstackMaker.java:142-178 — **and a rewrite it loses.**

            String options = Macro.getOptions();
            boolean isMacro = options!=null;
            if (options!=null && !options.contains("slices=")) {
                Macro.setOptions(options.replace("channels=", "slices="));
                Macro.setOptions(options.replace("frames=", "slices="));
            }
            if (!isMacro) { delete = staticDelete; noCreate = staticNoCreate; }
            GenericDialog gd = new GenericDialog("Substack Maker");
            ...

        **`:146` is overwritten by `:147`.** `options` is the local read at `:143` and is
        never reassigned, so the second `setOptions` stores a replacement of the *original*
        string and the first one's result is gone. A macro written against a hyperstack's
        recorded `channels=2-5` therefore reaches an empty `Slices:` field, while
        `frames=2-5` works — the two lines look like a pair and only one of them can take
        effect. Transcribed as written, and asserted from both sides in §5, because a
        transcription that "fixed" it would answer a macro ij1 answers differently.

        **The alias is checked against the whole options string, not against a key.**
        `!options.contains("slices=")` is a bare substring test over everything the caller
        passed, so a path containing `slices=` suppresses the rewrite. That is
        `docs/agents/measuring.md`'s own warning — *a bare substring test in an options
        parser will fire on your filter* — arriving inside ij1 rather than inside a harness.

        **The statics are loaded only for a click** (`:149-152`) and stored again at
        `:168-171`, so a macro neither reads nor writes the pair — with one exception at
        `:166-167`, which is outside the guard. See `_static_delete`.

        **The dialog is constructed after the rewrite**, which matters: `GenericDialog`
        fixes `macro` from `Macro.getOptions()` in its constructor (`GenericDialog.java:120-121`,
        and `generic_dialog.GenericDialog.__init__` says so), so `:153` reads whatever
        `:147` left. Ordering, not decoration.

        **`Do_not create substack` is the label and `do_not` is the key.** `addCheckbox`
        replaces the underscore for display (`GenericDialog.java:544-546`) and `saveLabel`
        keeps the original, so `Macro.trimKey` truncates at the first space and yields
        `do_not` — the same token `:173` writes back into the recorded options string.
        `generic_dialog.get_next_boolean` reproduces both halves.
        """
        global _static_delete, _static_no_create

        options = macro.get_options()                        # :143
        is_macro = options is not None                       # :144
        if options is not None and "slices=" not in options:  # :145
            macro.set_options(options.replace("channels=", "slices="))    # :146
            macro.set_options(options.replace("frames=", "slices="))      # :147
        if not is_macro:                                     # :149
            self.delete = _static_delete                     # :150
            self.no_create = _static_no_create               # :151
        gd = GenericDialog("Substack Maker")                 # :153
        gd.set_insets(10, 45, 0)                             # :154
        gd.add_message(                                      # :155
            "Enter a range (e.g. 2-14), a range with increment\n"
            "(e.g. 1-100-2) or a list (e.g. 7,9,25,27)",
            None, generic_dialog.DARK_GRAY)
        gd.add_string_field("Slices:", "", 40)               # :156
        gd.add_checkbox("Delete slices from original stack", self.delete)   # :157
        gd.add_checkbox("Do_not create substack", self.no_create)          # :158
        gd.show_dialog()                                     # :159
        if gd.was_canceled:                                  # :160
            return None                                      # :161
        user_input = gd.get_next_string()                    # :163
        self.delete = gd.get_next_boolean()                  # :164
        self.no_create = gd.get_next_boolean()               # :165
        if self.no_create:                                   # :166
            _static_delete = self.delete = True              # :167
        if not is_macro:                                     # :168
            _static_delete = self.delete                     # :169
            _static_no_create = self.no_create               # :170
        # `:172-175` — the options string `Recorder.recordCall` would be handed, and the
        # call itself. Both are the module docstring's second named absence; the string is
        # not built here because nothing would read it.
        return user_input                                    # :176

    # -- the two extractions -----------------------------------------------
    def stack_list(self, imp, count, num_list, stack_title):
        """SubstackMaker.stackList, SubstackMaker.java:181-220 — **specific slices.**

            ImageStack stack = imp.getStack();
            ImageStack stack2 = null;
            boolean virtualStack = stack.isVirtual();
            double min = imp.getDisplayRangeMin();
            double max = imp.getDisplayRangeMax();
            Roi roi = imp.getRoi();
            boolean dup = imp.getWindow()!=null && !delete;
            for (int i=0, j=0; i<count; i++) {
                int currSlice = numList[i]-j;
                if (!noCreate) {
                    ImageProcessor ip2 = stack.getProcessor(currSlice);
                    ip2.setRoi(roi);
                    if (!methodCall || !delete)
                        ip2 = ip2.crop();
                    if (stack2==null)
                        stack2 = new ImageStack(ip2.getWidth(), ip2.getHeight());
                    stack2.addSlice(stack.getSliceLabel(currSlice), dup?ip2.duplicate():ip2);
                }
                if (delete) { stack.deleteSlice(currSlice); j++; }
            }
            ...

        **`numList[i]-j` is a running correction for the slices already deleted**, and it
        assumes the list is ascending: `7,9,25` with *Delete* ticked removes 7, then 8 (which
        was 9), then 23 (which was 25). A descending list is off in the other direction and
        ij1 does not sort. The same `j` appears in `stackRange` as `i-j` at `:234`, where the
        loop variable is the slice number rather than an index into a list.

        **`dup` is a window test (`:188`) and it cannot be observed anywhere.** The reading it
        invites is that ij1 shares planes with the source unless the image is on screen — and
        the arms say otherwise, in both directions. When the crop at `:195` runs, `ip2` is
        already a fresh array (`ByteProcessor.java:145-155` copies row by row), so
        `dup?ip2.duplicate():ip2` is a copy of a copy. When the crop is **skipped**, the guard
        that skipped it is `methodCall && delete` — and `delete` being true makes `dup` false
        at `:188` by construction. So the one arm where sharing would be visible is the one
        arm on which `dup` can never be set. Transcribed because it is a statement, and named
        here because a reader who takes it for a live rule will look for a divergence that
        does not exist.

        **`!methodCall || !delete` is the only place an extraction is not cropped** (`:194`),
        and it needs both halves of a call a menu row cannot make: the static's `delete` arm.
        There the slice is about to be removed from the source stack, so the source's own
        array can be handed over whole — with the image's ROI set on it and ignored, since
        nothing crops. So `SubstackMaker.run(imp, "delete 2-5")` returns slices at the
        **full** image size while `SubstackMaker.run(imp, "2-5")` returns them at the ROI's.

        **`new ImageStack(w, h)` is built from the first extracted processor** (`:197`) and
        not from the image, which is what makes the ROI size the substack's size.

        **`:206` is below the loop, and a loop that throws leaves the two halves apart.**
        `stack` is the image's own — `image_stack.stack_of` caches for
        `RGBStackMerge.mergeChannels`' reason and its docstring says so — so a `deleteSlice`
        that lands and then an `IllegalArgumentException` on the next pass leaves ij1's image
        genuinely shorter, and PyFiji's image with a shortened `Stack` over an unreconciled
        `planes` array. ADR 0007 makes the planes the source and `image_stack.set_stack` the
        reconciliation, and that is the statement `makeSubstack`'s `catch` skipped. The only
        input that reaches it is a **list that goes back on itself** with *Delete* ticked —
        `7,9,2` asks for slice `2-2` — and `docs/wayfinder/substack-maker-rows.md` §7 is the
        account. Named rather than repaired: repairing it would put a statement here that
        ij1 does not have.

        **No `setCalibration`**, where `stackRange:260` has one. `createImagePlus` already
        copies the calibration (`ImagePlus.java:2649-2666`, and
        `duplicator.create_image_plus` transcribes it), so the two methods agree in effect
        and disagree in text; the asymmetry is preserved rather than smoothed, because a
        reader comparing the two should see ij1's shape.
        """
        stack = image_stack.stack_of(imp)                    # :182
        stack2 = None                                        # :183
        virtual_stack = stack.is_virtual()                   # :184
        display_min, display_max = imp.display_range()       # :185-186, two getters here
        roi = imp.roi                                        # :187
        dup = imp.win is not None and not self.delete        # :188
        j = 0                                                # :189
        for i in range(count):                               # :189
            curr_slice = num_list[i] - j                     # :190
            if not self.no_create:                           # :191
                ip2 = stack.get_processor(curr_slice)        # :192
                rect = _processor_roi(roi)                   # :193, `ip2.setRoi(roi)`
                if not self.method_call or not self.delete:  # :194
                    ip2 = image_processor.crop(ip2, rect)    # :195
                if stack2 is None:                           # :196
                    stack2 = image_stack.Stack(ip2.width, ip2.height, None)   # :197
                stack2.add_slice_processor(                  # :198
                    _duplicate(ip2) if dup else ip2,
                    stack.get_slice_label(curr_slice))
            if self.delete:                                  # :200
                stack.delete_slice(curr_slice)               # :201
                j += 1                                       # :202
        if self.delete:                                      # :205
            image_stack.set_stack(imp, stack)                # :206
            # `:208-211` — `ImageWindow win = imp.getWindow(); StackWindow swin =
            # (StackWindow) win; if (swin!=null) swin.updateSliceSelector();`. The cast is
            # before the null check, so a null window casts fine and a *non-stack* window
            # would throw — unreachable, because an image whose stack this method deleted a
            # slice from has more than one slice and therefore a `StackWindow`. PyFiji
            # reaches the same repaint one line earlier: `image_stack.set_stack` calls
            # `win.update_image` when the dimensions moved (`image_plus.py:2983-2984`), and
            # `ui/image_window.update_image` ends in `update_slice_selector`. So the three
            # lines are a **named absence at this layer** and not a lost effect —
            # `ij1/image_window.ImageWindow` has no slice selector to update.
        if stack2 is None:                                   # :213
            return None                                      # :214
        imp_substack = duplicator.create_image_plus(         # :215-216
            imp, stack_title, stack2)
        if virtual_stack:                                    # :217
            imp_substack.set_display_range(display_min, display_max)          # :218
        return imp_substack                                  # :219

    def stack_range(self, imp, first, last, inc, title):
        """SubstackMaker.stackRange, SubstackMaker.java:223-264 — **a range, and a progress bar.**

            boolean showProgress = stack.size()>400 || stack.isVirtual();
            boolean dup = imp.getWindow()!=null && !delete;
            for (int i= first, j=0; i<= last; i+=inc) {
                if (showProgress) IJ.showProgress(i,last);
                int currSlice = i-j;
                if (!noCreate) {
                    ImageProcessor ip2 = stack.getProcessor(currSlice);
                    ip2.setRoi(roi);
                    ip2 = ip2.crop();
                    ...
                }
                if (delete) { stack.deleteSlice(currSlice); j++; }
            }
            ...
            substack.setCalibration(imp.getCalibration());

        **The crop here is unconditional** (`:238`), where `stackList:194` has the
        `!methodCall || !delete` guard. So `SubstackMaker.run(imp, "delete 2-5")` and
        `SubstackMaker.run(imp, "delete 2,3,4,5")` — the same five slices by two spellings —
        return substacks of **different sizes** whenever the image carries a selection. That
        is the sharpest of the four differences between these two methods and it is ij1's,
        not a reading: the guard exists in one and not the other.

        **`showProgress` has a threshold no committed cell can cross** (`:230`): 400 slices,
        or a virtual stack. ADR 0014's specimens are 17 and 16 slices and neither is virtual,
        so `IJ.showProgress(i,last)` is dead through both rows. Transcribed with the
        two-argument overload it actually uses — `IJ.show_progress_index`, whose fraction is
        `(|current|+1)/|final|` (`ProgressBar.java:118-126`) and not `current/final`.

        **`i+=inc` with `inc` from `:105` is unguarded against zero**, so `2-14-0` is an
        infinite loop in ij1 — the only input in this grammar that hangs rather than erroring.
        Transcribed as `while` for exactly that reason: a Python `range` would have silently
        raised `ValueError` and turned a hang into ij1's *Invalid input string*, which is a
        different program. §4 asserts the shape without running it.

        **`setCalibration` at `:260`**, which `stackList` does not have. See `stack_list`'s
        last paragraph — `createImagePlus` has already done it, so this is text and not
        effect, and both are kept.
        """
        stack = image_stack.stack_of(imp)                    # :224
        stack2 = None                                        # :225
        virtual_stack = stack.is_virtual()                   # :226
        display_min, display_max = imp.display_range()       # :227-228, two getters here
        roi = imp.roi                                        # :229
        show_progress = stack.size() > 400 or stack.is_virtual()           # :230
        dup = imp.win is not None and not self.delete        # :231
        i, j = first, 0                                      # :232
        while i <= last:                                     # :232
            if show_progress:                                # :233
                IJ.show_progress_index(i, last)              # :233
            curr_slice = i - j                               # :234
            if not self.no_create:                           # :235
                ip2 = stack.get_processor(curr_slice)        # :236
                rect = _processor_roi(roi)                   # :237, `ip2.setRoi(roi)`
                ip2 = image_processor.crop(ip2, rect)        # :238
                if stack2 is None:                           # :239
                    stack2 = image_stack.Stack(ip2.width, ip2.height, None)   # :240
                stack2.add_slice_processor(                  # :241
                    _duplicate(ip2) if dup else ip2,
                    stack.get_slice_label(curr_slice))
            if self.delete:                                  # :243
                stack.delete_slice(curr_slice)               # :244
                j += 1                                       # :245
            i += inc                                         # :232
        if self.delete:                                      # :248
            image_stack.set_stack(imp, stack)                # :249
            # `:251-254` — the same cast, null check and `updateSliceSelector` as
            # `stack_list:208-211`, word for word. See there.
        if stack2 is None:                                   # :256
            return None                                      # :257
        substack = duplicator.create_image_plus(             # :258-259
            imp, title, stack2)
        substack.set_calibration(imp.calibration)            # :260
        if virtual_stack:                                    # :261
            substack.set_display_range(display_min, display_max)             # :262
        return substack                                      # :263


def _int_value(text):
    """`Integer.valueOf(String).intValue()`, and the exception is the point.

    `Integer.valueOf` throws `NumberFormatException` for an empty string, for whitespace and
    for anything non-numeric, and `makeSubstack`'s `catch (Exception e)` is what turns that
    into *Invalid input string*. `int(text)` raises `ValueError` on the same inputs and is
    caught by the same `except Exception`.

    **They disagree on two strings and neither is reachable through this grammar.** Python
    accepts `1_7` and a leading `+`; Java accepts the `+` too and rejects the underscore. An
    underscore can only arrive from the `Slices:` field or a macro's `slices=` value, and
    `1_7` would then mean slice 17 here and be a parse error in ij1. Named rather than
    guarded, because a guard would be PyFiji's own rule and this module has none.
    """
    return int(text)


def _processor_roi(roi):
    """`ip2.setRoi(roi)` (`ImageProcessor.java:900-913`) as the rectangle `crop` then reads.

    PyFiji's `Plane` is frozen and has no ROI field — `image_processor.set_roi` says so — so
    the rectangle travels as an argument where ij1 stores it. `duplicator._processor_roi` is
    the same function for `Duplicator`, and this one differs in the **one** way its caller
    differs: `SubstackMaker` passes the `Roi` overload, which has no `isArea()` test, so a
    line selection's *bounding box* is what gets cropped here where `Duplicator` resets and
    takes the whole plane. That asymmetry is ij1's: `ImagePlus.getProcessor` tests
    `roi.isArea()` (`ImagePlus.java:1120-1125`) and `ImageProcessor.setRoi(Roi)` does not.

    The mask is the other half of `:909`. `setMask(roi.getMask())` is stored and then never
    read, because `crop()` is rectangular in all four processor classes — so PyFiji's
    `image_processor.set_roi_mask` has nothing to do here and is deliberately not called.
    `null` for a `PointRoi` of size 1 (`:904-907`) is a third arm no caller in this class can
    reach: a point selection's bounds are `1x1` and `crop` answers a one-pixel slice either
    way.
    """
    return None if roi is None else roi.bounds_rect()


def _duplicate(plane):
    """`ImageProcessor.duplicate()` — a processor sharing no array with its source.

    ij1's four overrides each build `new XProcessor(width, height, pixels.clone(), cm)`.
    PyFiji's `Plane` is frozen, so a copy of the pixel array in a new `Plane` is the whole
    of it; `image_stack.Stack.duplicate` already spells the array half this way.
    """
    return replace(plane, pixels=plane.pixels.copy())


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The two labels, in two submenus, at one argument. Both props entries are bare class
#: names, so both arguments are `""` and `run("")` is the live path for each.
MENU_ROWS = {
    "Make Substack...": "",                           # IJ_Props.txt:176 tools_06
    "Make Subset...": "",                             # IJ_Props.txt:189 hyperstacks05
}
MENU_COMMAND = SubstackMaker

#: Both rows run. A label in `MENU_ROWS` and not here classifies as `an unbuilt arm` and
#: stays in the backlog (`command_survey.classify_row`), and with more than one label this
#: tuple is required rather than optional (`executer.ROW_DECLARATIONS`' note).
#:
#: **`Make Subset...` is here even though its submenu's own images refuse**, and that is the
#: same ruling `Color Threshold...` got in #316: the row's measured cell is reproduced, and
#: what it refuses it refuses *inside* a built row. A `MENU_GAPS` entry would turn away the
#: plain stack both committed cells are taken on. See `SUBHYPERSTACK_MAKER_ABSENT`.
BUILT_LABELS = tuple(MENU_ROWS)
