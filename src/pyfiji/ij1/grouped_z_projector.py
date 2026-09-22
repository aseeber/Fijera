"""TRANSCRIPTION — ij/plugin/GroupedZProjector.java, one projection per group of slices.

`Image ▸ Stacks ▸ Tools ▸ Grouped Z Project...` (`IJ_Props.txt`'s `tools_03`, no argument).
Eighty-seven lines, four of which do the work, and the arithmetic is **entirely
`ZProjector`'s** — this class owns no pixel loop at all. What it owns is a re-cut of the
input's dimensions around a call to a method the `Z Project...` row cannot reach.

    imp.setDimensions(1, groupSize, projectedStackSize);   // :39
    ZProjector zp = new ZProjector(imp);                   // :40
    zp.doHyperStackProjection(true);                       // :44
    imp.setDimensions(dim[2], dim[3], dim[4]);             // :45

A plain 17-slice stack is `1 x 17 x 1`. Told it is `1 x groupSize x (17/groupSize)`, the
hyperstack arm's frame loop walks the groups and its `startSlice`/`stopSlice` arithmetic
(`ZProjector.java:435-436`) lands on exactly the slices of one group — so the grouping is a
**relabelling of the axes**, not a partition of a list. The input is put back four statements
later and never knows.

THE ROW THAT PAYS FOR `doHyperStackProjection`, AND IT IS IN ANOTHER SUBMENU
===========================================================================

`ZProjector`'s hyperstack branch had been a named absence in `ij1/z_projector.py` since
[#39](https://github.com/aseeber/PyFiji/issues/39) — *"hyperstacks are the map's fog"* — and
the row that named it could not discharge it, because `Z Project...` reaches that branch only
when `setDefaultBounds` finds a hyperstack in front. This row reaches it **on a plain stack**,
by lying to it about the shape, and it is the only caller in the 1.54p tree that calls the
method directly. So the ticket for a four-statement class is the ticket that built a 48-line
engine arm, and the row it unblocks is one menu away.

WHAT THE DIALOG'S DEFAULT ACTUALLY ASKS FOR
===========================================

`gd.addNumericField("Group size:", size, 0)` (`:64`) — the default group size is **the whole
stack**. A click that accepts the dialog therefore asks for `size/size = 1` group, which is a
single full-range projection: the same pixels `Z Project...` would have produced, through a
different method, with one thing added. `docs/wayfinder/command-effects.tsv:198` is that click
on two specimens and says so — `img.n=17>1`, `img.dims=1,17,1>1,1,1`, title `AVG_s.tif`, and
`img.cal=1,1,1,pixel>1,1,17,pixel`. The **pixel depth is the difference**: `:29` multiplies it
by the group size, so a projection of 17 slices declares itself 17 pixel-units deep where
`Z Project...` leaves it at 1.

That is the whole observable difference on the default click, and it is one line.

THREE SPELLINGS OF THE SAME COMMAND'S NAME, IN EIGHTY-SEVEN LINES
=================================================================

    :17   IJ.error("Z Project", "This command requires a stack")
    :62   new GenericDialog("Z Project")
    :81   IJ.error("ZProject", "Group size must divide evenly into the stack size.")

and none of the three is the row's own label. `ZProjector` spells it a fourth way in the box
it shows over an inverting LUT (`"ZProjection"`, `ZProjector.java:151`). Copying any one of
them to the others would be invisible on every arm that does not fire.

WHAT IS NOT TRANSCRIBED, each named rather than dropped
=======================================================

  * **Nothing of this class.** All four of its methods are here, both arms of `run`'s
    hyperstack test included — the second arm is `new ZProjector().run2(imp, "")`, which is
    the `Z Project...` row, so a hyperstack in front makes this row *become* that one.

The two absences it can still reach are `ZProjector`'s own and are named where ij1 makes the
calls: `doHSRGBProjection` for a 24-bit input, and `projectHyperStackRois` for an overlay.
Both are in `z_projector.do_hyper_stack_projection`.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_stack, z_projector
from pyfiji.ij1.ij import IJ

#: `private static int method = ZProjector.AVG_METHOD`, `:10` — a **static**, so the second
#: grouped projection in a session opens on the first one's choice.
#:
#: **And it is not the preference `Z Project...` keeps.** `ZProjector`'s own method is
#: `(int)Prefs.get("zproject.method", AVG_METHOD)` read afresh per instance
#: (`ZProjector.java:27`), which this class overwrites with `setMethod` at `:41`; this static
#: is never written to `Prefs` and never read from it. So the two rows of the same submenu
#: remember their projection method in two different places, and neither sees the other's —
#: which is why the measured cell's title is `AVG_` on a machine whose `.zproject.method` is 1.
METHOD = z_projector.AVG_METHOD


def _set_method(value: int) -> None:
    """`method = gd.getNextChoiceIndex()`, `:78` — the one write, as a statement."""
    global METHOD
    METHOD = value


def set_dimensions(imp, n_channels, n_slices, n_frames) -> None:
    """`imp.setDimensions(c, z, t)` with ij1's repair applied **at the call**.

    `ImagePlus.setDimensions` writes three fields and repairs them only when a processor
    already exists (`ImagePlus.java:1262-1264`'s `&& ip!=null`); otherwise `verifyDimensions`
    repairs them lazily, from the next dimension getter (`:1351-1363`). Either route reaches
    the same triple, and PyFiji cannot be lazy about it at all: ADR 0007 makes the shape the
    plane source's own, so `ImagePlus.set_dimensions` *raises* on a product that disagrees
    with the data rather than storing a contradiction to be repaired later.

    `image_stack.verify_dimensions` is that repair, already transcribed for
    `setStack(String, ImageStack)`; this is the second caller. **The repair is reachable from
    this row**, at `:56`: a group size of 1 projects slice 1 alone, so the output holds one
    plane while `zProjectDim[3]` says `projectedStackSize`, and the triple that arrives here
    multiplies out to the whole input stack. ij1 answers `1 x 1 x 1` for it; so does this.
    """
    n_channels, n_slices, n_frames = image_stack.verify_dimensions(
        n_channels, n_slices, n_frames, imp.stack_size())
    imp.set_dimensions(n_channels, n_slices, n_frames)


class GroupedZProjector:
    """GroupedZProjector, GroupedZProjector.java:9-87. `run(arg)` is the menu entry point."""

    def __init__(self):
        #: `:11` — an instance field with no initialiser, so Java's `0`. `run` cannot read it
        #: before `showDialog` writes it (`:24-26`), but `groupZProject` is public and a
        #: scripted caller passes its own, which is why the parameter and the field are two
        #: things in ij1 and are two here.
        self.group_size = 0

    def run(self, arg):
        """GroupedZProjector.run, GroupedZProjector.java:13-32.

        **The hyperstack arm hands the click to the other row.** `:20-22` is
        `new ZProjector().run2(imp, "")` — a *fresh* projector, so the method it offers comes
        from `Prefs` and not from this class's static, and the dialog the user sees is
        `ZProjection`'s three fields rather than this one's two. A hyperstack in front makes
        `Grouped Z Project...` indistinguishable from `Z Project...`, group size and all.

        **`:30`'s `if (imp!=null)` is dead**, and it is ij1's. `imp` came from `IJ.getImage()`
        at `:14` and has been dereferenced at `:15`, `:20` and `:26` by the time the guard is
        reached. Transcribed because deleting a condition is a change to the source and this
        module's job is to say what the source is; `tests/test_grouped_z_projector.py` asserts
        it is unreachable rather than that it works.
        """
        imp = IJ.get_image()                                   # :14
        if imp is None:
            # ij1 does not return here — `IJ.getImage()` has already exited the JVM or aborted
            # the macro. See `ij.IJ.get_image`, which is where that declared divergence lives.
            return
        size = imp.stack_size()                                # :15
        if size == 1:                                          # :16-19
            # Not `ZProjector`'s `"Stack required"`, and not this class's own `"ZProject"`
            # title either — see the module docstring's three spellings.
            IJ.error("Z Project", "This command requires a stack")
            return
        if imp.is_hyperstack():                                # :20-23
            z_projector.ZProjector().run2(imp, "")
            return
        if not self.show_dialog(imp):                          # :24-25
            return
        imp2 = self.group_z_project(imp, METHOD, self.group_size)      # :26
        # :27-29. `setCalibration` installs a **copy** (`ImagePlus.java:2747`), so `cal` below
        # is the projection's own object and the multiply lands on it alone. The copy is what
        # keeps `Image ▸ Properties...` on the projection from moving the stack's pixel depth,
        # and it is the reason the two statements are not one.
        imp2.set_calibration(imp.calibration)                  # :27
        cal = imp2.calibration                                 # :28
        cal.pixel_depth *= self.group_size                     # :29
        if imp is not None:                                    # :30-31, the dead guard
            imp2.show()

    def group_z_project(self, imp, method, group_size):
        """groupZProject, GroupedZProjector.java:34-58 — the whole of the class's work.

        **`dim` is read before the re-cut and used after it** (`:37`, `:49-54`), which is what
        makes the output's axes the *input's* axes rather than the temporary hyperstack's: a
        plain z-stack has `dim[3] != 1` and comes back a z-stack of `projectedStackSize`
        slices, and a t-only stack comes back a t-series. Every axis that was 1 stays 1
        (`:52-53`), so this never invents a dimension the input did not have.

        **The guard at `:35-36` is the only validation in the class that is not the dialog's**,
        and it returns `null` rather than showing a message — so a scripted caller with a bad
        method gets an NPE at `run:27`'s `setCalibration`, three lines later. `setMethod`
        itself validates nothing (`ZProjector.java:122-124`).

        `new ZProjector(imp)` (`:40`) is `setImage` and **not** `setDefaultBounds`, so
        `isHyperstack` stays false on the projector even though the image it was handed is,
        for these four statements, a hyperstack. That is what leaves `ZProjector`'s per-slice
        status and progress calls live inside this row — see
        `z_projector.do_hyper_stack_projection`.
        """
        if method < 0 or method >= len(z_projector.METHODS):    # :35-36
            return None
        dim = imp.dimensions()                                 # :37
        projected_stack_size = imp.stack_size() // group_size   # :38
        set_dimensions(imp, 1, group_size, projected_stack_size)       # :39
        zp = z_projector.ZProjector(imp)                       # :40
        zp.set_method(method)                                  # :41
        zp.set_start_slice(1)                                  # :42
        zp.set_stop_slice(group_size)                          # :43
        zp.do_hyper_stack_projection(True)                     # :44
        set_dimensions(imp, dim[2], dim[3], dim[4])            # :45

        z_projector_output = zp.get_projection()               # :47
        z_project_dim = list(z_projector_output.dimensions())  # :48
        for i in range(2, len(dim)):                           # :49-54
            z_project_dim[i] = projected_stack_size if dim[i] != 1 else 1
        # :56. `zProjectDim[0]` and `[1]` are the width and height and are never read — ij1
        # copies the whole five-element array and uses three of it.
        set_dimensions(z_projector_output, z_project_dim[2], z_project_dim[3],
                       z_project_dim[4])
        return z_projector_output                              # :57

    def show_dialog(self, imp):
        """showDialog, GroupedZProjector.java:60-85 — two fields and a computed message.

        **The `Valid factors:` line stops at ten** (`:67`'s `count<10`) and is built by trial
        division from 1 upwards, so a 60-slice stack is told about 1, 2, 3, 4, 5, 6, 10, 12,
        15 and 20 and never about 30 or 60 — the two largest, and the two a user asking for
        *one* projection or *two* would want. The string ends in a trailing comma before the
        ellipsis (`:69`, `:74`), and `"Valid factors: "` already ends in a space where `:69`
        prepends another, so every factor after the label is double-spaced from it.

        **The error is a refusal and not a clamp** (`:80-83`): a group size that does not
        divide the stack evenly is rejected with a message and `false`, so the dialog's own
        default — the whole stack size — is the only value guaranteed to be accepted on a
        prime-length stack. 17 slices offer exactly two factors.
        """
        size = imp.stack_size()                                # :61
        gd = generic_dialog.GenericDialog("Z Project")         # :62
        gd.add_choice("Projection method:", z_projector.METHODS,
                      z_projector.METHODS[METHOD])             # :63
        gd.add_numeric_field("Group size:", size, 0)           # :64
        factors = "Valid factors: "                            # :65
        i, count = 1, 0                                        # :66
        while i <= size and count < 10:                        # :67
            if size % i == 0:                                  # :68
                count += 1                                     # :69
                factors += " " + str(i) + ","
            i += 1                                             # :70
        gd.set_insets(10, 0, 0)                                # :73
        gd.add_message(factors + "...")                        # :74
        gd.show_dialog()                                       # :75
        if gd.was_canceled:                                    # :76-77
            return False
        _set_method(gd.get_next_choice_index())                # :78
        # `(int)gd.getNextNumber()` — Java's narrowing cast, which truncates toward zero, so
        # `group=2.9` is a group size of 2. An **absent** key is not NaN: `getNextNumber`
        # falls back to the field's own default text and returns the stored default
        # (`GenericDialog.java:1197`, `:1203-1205`), which for this field is the whole stack
        # size — see `_java_int` for the value that is.
        self.group_size = _java_int(gd.get_next_number())      # :79
        if (self.group_size < 1 or self.group_size > size
                or size % self.group_size != 0):               # :80-82
            IJ.error("ZProject",
                     "Group size must divide evenly into the stack size.")
            return False                                       # :82
        return True                                            # :84


def _java_int(value) -> int:
    """`(int)aDouble` — truncate toward zero, and **NaN is 0**, not an error.

    `GenericDialog.getNextNumber` answers `Double.NaN` for a value it cannot parse
    (`GenericDialog.java:1217-1220`) — **not** for a key the options string omits, which falls
    back to the field's own default (`:1197`, `:1203-1205`) and is therefore the whole stack
    size here. So NaN reaches this cast only from a macro that passes `group=` something, and
    Python's `int(float("nan"))` raises where Java's cast is defined to give 0. Written out
    because the difference decides which arm of `:80` fires: 0 takes the `<1` arm and the row
    refuses with a message, where a `ValueError` would be PyFiji's own invention and would
    escape the click.
    """
    if value != value:                                          # NaN
        return 0
    return int(value)


#: `IJ_Props.txt`'s `tools_03`, whose value is a bare class name with nothing in parentheses —
#: so the argument is `""` and `run("")` is the live path. Unlike `ZProjector`, nothing in this
#: class reads `arg` at all: `:13`'s parameter is never mentioned again, so a row that carried
#: an argument would answer identically.
MENU_ROWS = {"Grouped Z Project...": ""}                       # tools_03
MENU_COMMAND = GroupedZProjector
