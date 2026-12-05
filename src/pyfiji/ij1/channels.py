"""TRANSCRIPTION — ij/plugin/frame/Channels.java, `Image > Color > Channels Tool...`.

309 lines, one row, and **the row runs** as of
[#535](https://github.com/aseeber/PyFiji/issues/535). Until that ticket the refusal was at
statement one for `memory_monitor`'s reason: this class's `run` is its constructor and the
constructor opens `super("Channels")` (`:53`), a `ij.plugin.frame.PlugInDialog`
(`PlugInDialog.java:11`), so [#335](https://github.com/aseeber/PyFiji/issues/335) filed the
row under **a non-image top-level window**. #499 built that dialog and
`ui/channels.ChannelsWindow` is the subclass body on top of it.

`Channels` is the second of this submenu's two `PlugInDialog` rows — `ij1/color_picker.py` is
the other — and with both built the mechanism queue's largest entry has lost the pair that
made it the largest.

WHAT THE COMMITTED CELL SAYS, AND THE ONE TERM IT NO LONGER CARRIES
===================================================================
`command-effects.tsv:170` records `wins=Results>Results|Channels; dlg=Channels[Channels]`
on both specimens, 76 ms and 87 ms — a window with the same title as its class, and no
image touched. The row is **invariant** and that tier was argued over:
`run_order_tiers.SETTLED` has it as *"read as the singleton dialog and measured as the
dismisser's poll; now invariant"*, so the specimen-dependence #163 saw here was the
reference's own shape and not this class's.

The singleton is real, and it is `:47`'s `private static Channels instance` — a second
click calls `instance.toFront()` and returns before building anything (`:54-57`). What
#185's two-launch reference removed is the *cross-row* leak: `Make Composite`'s cell used
to carry this window because an earlier row in the same launch had opened it
(`run_order_tiers.SETTLED`'s last entry). One launch per specimen is what made both rows
readable.

**The cell's image is not composite**, which is why it can be reproduced at all with the
paragraph below standing: `getImage()` (`:176-182`) answers `null` for `s.tif`, so `update()`
returns at `:135` and the window the reference recorded is the three-checkbox default.

ACTIVE CHANNELS ARE LIVE (`CompositeImage.getActiveChannels`)
=============================================================
`CompositeImage.getActiveChannels()` (`CompositeImage.java:513-515`) is live on
`ij1/composite_image.py` (`get_active_channels`, `set_active_channels`, `update_image`), so
both places this class reads and writes `active[]` are now transcribed:

* `active_states` (`:145-147`) reads `composite_image.get_active_channels(ci)` in
  `COMPOSITE` mode, and reflects the active channel (`ci.position[0] - 1`) in `COLOR` and
  `GRAYSCALE` modes — matching the post-`updateImage` state of `CompositeImage.java:237-239`,
  where ij1 sets `active[i] = (i == currentChannel)` and calls `Channels.updateChannels()`.
* `checkbox_toggled` (`:249-277`) writes `active[i] = checked` in-place in `COMPOSITE` mode
  (`:254-255`) — matching ij1 1.54p, which has no guard preventing all channels from being
  unchecked — or calls `ci.set_position(i + 1, ...)` (`:266`) and updates `active[]` in
  `COLOR` / `GRAYSCALE` modes, then refreshes the composite RGB raster via
  `composite_image.update_image(ci)`, calls `ci.update_and_draw()` (`:274`), and syncs any
  open dialog via `update_channels()`.

**The checkbox column's size is `getNChannels()`.** `:83-85` reads `getNChannels()`, which
this port has, capped at `CompositeImage.MAX_CHANNELS` (8).

WHAT IS BUILT, AND WHAT IS STILL NAMED
=======================================
The constructor (`:52-129`) is `ui/channels.ChannelsWindow.__init__` statement for statement
bar the key listeners, and `update`, `updateChannels`, `getImage`, `addPopupItem`,
`actionPerformed` and the Choice half of `itemStateChanged` are below.

Each item below is a **named absence** in `tools/silent_arms.py`'s sense, and that phrase is
here on purpose rather than as decoration. That tool's corpus is every file carrying one of
its two markers; this module's was the `WHAT IS NOT TRANSCRIBED` heading that stood here from
#335 until this ticket retitled it, because after the landing the section is no longer about
what is *not* transcribed but about what is left. **Retitling it took the file out of the
corpus**, and a dozen absences — the two buttons, the help dialog, every `Recorder` statement,
`runMacroFile`, five key listeners, ij1's own dead `id` — went with it, silently, behind a pin
that still read like ordinary progress. The marker is back, said rather than implied, and
`silent_arms.ROW_EXPOSURE`'s ledger carries the arithmetic. A docstring edit is a scope edit
whenever the scope is a grep.

In ij1's order:

* `:48` — `private int id`, a field with **no reader anywhere in the file**. Dead in ij1, like
  `Commands.java:79`'s `Dimension size` next door and `ColorGenerator.colors` in
  `ij1/color_picker.py`; named because its deadness is the finding.
* `:79`, `:93`, `:105`, `:110` and `:120` — `addKeyListener(ij)` on the choice, each checkbox,
  both buttons and the dialog. The main window's key handling, which `ij1/color_picker.py`
  names as absent for the same statement.
* `:103` and `:108` — `ij.gui.TrimmedButton`, whose whole subject is subtracting a trim from
  the preferred width **on macOS only** (`IJ.isMacOSX()?10:0`). ADR 0001 pins the target to
  Windows, so the trim is 0 at both sites and the class is an `AWT` `Button` here; the same
  `isMacOSX` ladder decides `margin` (`:71-72`) and `hgap` (`:101`), and all three take the
  else-arm for one reason stated once.
* `:115` — `GUI.scalePopupMenu(pm)`, the popup's font. `GUI.scale` is `ui/`'s font call and
  this is the menu-shaped sibling of it.
* `:192-198` — the `GenericDialog` that offers to convert a non-composite image, and
  `:200`'s `IJ.error`. `:198`'s `IJ.doCommand("Make Composite")` is reached through
  `executer.do_command` like every other dispatch here.
* `:225` — `IJ.runMacroFile("ij.jar:InvertAllLuts", null)`, wired through
  `IJ.run_macro_file("ij.jar:InvertAllLuts", None)` and the vendored
  `ij1/macros/InvertAllLuts.txt`.
* `:228-248` and `:256-272` — every `Recorder` statement, which is `ij.plugin.frame.Recorder`
  and absent from this project entire.
* `:284` — `new HTMLDialog("Channels", help, false)` (`ui/channels.ChannelsWindow._help`)
  uses `HELP_HTML` (`:18-42`) and `ij1/html_dialog.HTMLDialog`.
* `:298-301` — `getInstance()`, ij1's own *"Obsolete; always returns null"*. Not built,
  because a method whose javadoc says it answers nothing has nothing to port.
"""
from __future__ import annotations

#: `:18-42` — `Channels.help`, shown non-modally by the `Help` button (`:284`).
HELP_HTML = (
    "<html>"
    "<h1>Composite Display Modes</h1>"
    "<font size=+1>"
    "<ul>"
    "<li> <u>Composite</u> -  Effectively creates an RGB image for each channel, based on its LUT, and then adds the red, green and blue values to create the displayed image. The values are clipped at 255, which can cause saturation. For an example, open the \"Neuron (5 channel)\" sample image and compare the <i>Composite</i> and <i>Composite Max</i> display modes. This is the original ImageJ composite mode.<br>"
    "<li> <u>Composite Max</u> - Similar to <i>Composite</i>, except uses the maximum of the red, green and blue values across all channels.<br>"
    "<li> <u>Composite Min</u> - Similar to <i>Composite</i>, except uses the minimum of the red, green and blue values across all channels. This mode, and <i>Composite Invert</i>, require that the channels have inverting (white background) LUTs. Linear non-inverting LUTs that use a single color are automatically inverted.<br>"
    "<li> <u>Composite Invert</u> - Similar to <i>Composite</i>, except the red, green and blue values are effectively subracted from 255. The values are clipped at 0, which can cause saturation.<br>"
    "</ul>"
    "<h1>More" + "\u00bb" + "Commands</h1>"
    "<font size=+1>"
    "<ul>"
    "<li> <u>Make Composite</u> - Converts an RGB image into a three channel composite image.<br>"
    "<li> <u>Create RGB image</u> - Creates an RGB version of a multichannel image.<br>"
    "<li> <u>Split Channels</u> - Splits a multichannel image into separate images.<br>"
    "<li> <u>Merge Channels</u> - Combines multiple images into a single multichannel image.<br>"
    "<li> <u>Show LUT</u> - Displays a plot of the current channel's LUT. Click \"List\" to create a table of the RGB values for each of the LUT's 256 entries.<br>"
    "<li> <u>Invert LUTs</u> - Inverts the LUTs of all the channels of a composite image. Black background LUTs with ascending RGB values are converted to inverting LUTs (descending RGB values) with white backgrounds, or vis versa. Does nothing if the LUT is not linear or it uses more than one color. This command runs the macro at http://wsr.imagej.net/macros/Invert_All_LUTs.txt.<br>"
    "<li> <u>Red, Green, Blue, Cyan, Magenta, Yellow, Grays</u> - Updates the current channel's LUT so that it uses the selected color.<br>"
    "</ul>"
    "<br>"
    "The <i>\"Channels & Colors\"</i> chapter of Pete Bankhead's \"<i>Introduction to Bioimage Analysis</i>\" (https://bioimagebook.github.io) is a good introduction to multichannel images and LUTs.<br>"
    "<br>"
    "The macro at http://wsr.imagej.net/macros/CompositeProjection.ijm uses the \"Invert LUTs\", \"RGB Stack\", \"Z Project\" and \"Invert\" commands to reproduce the four composite display modes.<br>"
    "</font>"
)

#: `:53`'s `super("Channels")`. **The label and the title agree here**, which is worth
#: saying only because `ij1/color_picker.py`'s do not: that row draws `Color Picker...` and
#: opens a window called `CP`. The committed cell's `dlg=Channels[Channels]` is
#: `class[title]`, so the pair reads the same twice for this row and twice differently for
#: the other.
WINDOW_TITLE = "Channels"

#: `:11-13` — the `Choice`'s seven items and the indices `itemStateChanged` switches on.
#: `---------` at index 3 is a divider `Choice` has no way to disable, so selecting it is a
#: live event ij1 answers by **doing exactly what `Composite` does** (`:215`), which is not
#: nothing: `mode_for_index` gives it the same pair, and the one place the two differ is the
#: recorder (`:230`), which is absent here.
#:
#: **Nine hyphens, where `frame_commands.DIVIDER` is fifteen.** Two dividers, two classes, one
#: package apart; `frame_commands.DIVIDER` carries the other half of that warning.
MODES = ("Composite", "Color", "Grayscale", "---------",
         "Composite Max", "Composite Min", "Composite Invert")

#: `:13` — the seven `Choice` indices, by ij1's own names. Declared because `mode_for_index`
#: and `mode_index` both switch on them and a bare 0..6 in two files would be two magic
#: ladders.
COMP, COLOR, GRAY, DIVIDER, MAX, MIN, INVERT = range(7)

#: `:14-15` — the fourteen items of the *More »* popup, in ij1's order. Every one is
#: another menu row's label, and `-` at index 6 is a separator.
MORE_ITEMS = ("Make Composite", "Create RGB Image", "Split Channels", "Merge Channels...",
              "Show LUT", "Invert LUTs", "-", "Red", "Green", "Blue", "Cyan", "Magenta",
              "Yellow", "Grays")

#: `:16`, `moreLabel` — `"More "+'»'`, a space and a right guillemet. The button's label,
#: the `actionCommand` `:289` compares against, and **twice inside `:200`'s error message**,
#: which is why it is a constant rather than a literal in the window.
MORE_LABEL = "More »"

#: `:103`'s other button.
HELP_BUTTON = "Help"

#: `:292-293` — the one popup item whose label is not the command it runs. `Create RGB Image`
#: dispatches `Stack to RGB`; every other item is passed to `IJ.doCommand` unchanged. A
#: one-entry table rather than an `if`, so that a reader counting this popup's fourteen items
#: against fourteen rows finds the one that does not join on its own label.
POPUP_COMMANDS = {"Create RGB Image": "Stack to RGB"}

#: `:150` — the image property `update` reads the composite sub-mode out of and the Choice
#: arm writes back at `:221`. `ij1/image_plus.py`'s `get_prop`/`set_prop` are the pair.
PROJECTION_PROP = "CompositeProjection"

#: `:49`, `private static Point location` — the remembered position, **in memory and not in a
#: preference**. `Channels` reads no `Prefs` at all, which is the difference between this row's
#: committed cell and `Commands...`': there is no `channels.loc` to appear in a `prefs=` column
#: however the sweep is ordered. Written by `close()` (`:306`) and by `update`'s rebuild
#: (`:140`), read by `:124-128`.
location = None

#: `:47`, `private static Channels instance` — held opaquely, never called into, exactly as
#: `color_picker.instance` is. What it is for is the test at `:54`: whether a window is already
#: up, and therefore whether a click raises one or builds one.
#:
#: **Cleared by `ui/channels`'s `close`**, which is `:305`'s `instance = null`.
instance = None

#: What `ui/` installs so that this class can open its window — the same seam as
#: `color_picker.show_listener`, and installed by `ui/main_window.MainWindow.__init__`.
#:
#: Called with no arguments and **returns the window**, which is then `instance` above. No
#: argument because `IJ_Props.txt` `color05` is a bare class name: there is no initial state a
#: click can carry, and the checkbox count the constructor needs is read off the current image
#: rather than handed in — which is `frame_commands.show_listener`'s one difference from this
#: one.
show_listener = None


def get_image():
    """getImage, Channels.java:176-182 — the current image, or `None` unless it is composite.

        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp==null || !imp.isComposite()) return null; else return (CompositeImage)imp;

    The cast is what this class does instead of a type test everywhere else, and it is why
    `update` can call `getNChannels()` without a guard. `ImagePlus.composite` is the flag here
    — `ij1/composite_image.wrap` sets it — and there is no second class to cast to, which
    costs nothing: every method this class calls on the result is on `ImagePlus` already.
    """
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                                  # :177
    if imp is None or not imp.composite:                               # :178-179
        return None
    return imp                                                         # :181


def checkbox_count(ci):
    """`:82-85` — how many `Channel n` boxes the column gets, and the two caps on it.

        CompositeImage ci = getImage();
        int nCheckBoxes = ci!=null?ci.getNChannels():3;
        if (nCheckBoxes>CompositeImage.MAX_CHANNELS) nCheckBoxes = CompositeImage.MAX_CHANNELS;

    **Three when there is no composite image**, which is the reference's own case and the
    number the committed cell's window was drawn with. `CompositeImage.MAX_CHANNELS` is 8
    (`ij1/composite_image.MAX_CHANNELS`), so a nine-channel composite gets eight boxes and its
    ninth channel has no row — ij1's, and the same 8 that turns a COMPOSITE mode into COLOR at
    `CompositeImage.java:520-521`.

    The column's length is **fixed at construction**, which is the whole reason `update` has a
    rebuild arm: see `channel_count_changed`.
    """
    from pyfiji.ij1 import composite_image

    n = ci.n_channels if ci is not None else 3                         # :83
    return min(n, composite_image.MAX_CHANNELS)                        # :84-85


def channel_count_changed(ci, built):
    """`:137-138` — whether `update` must tear the dialog down and build a new one.

        int nChannels = ci.getNChannels();
        if (nChannels!=n && nChannels<=CompositeImage.MAX_CHANNELS) { ... }

    `built` is how many checkboxes the open window has. **The second test is not the same cap
    as `checkbox_count`'s**: that one clamps to 8 and this one declines to rebuild above 8, so
    a composite that grows from 3 channels to 12 keeps its three boxes rather than getting
    eight. Two readings of `MAX_CHANNELS` three lines apart with different effects, and the
    asymmetry is ij1's: a window built for 9+ channels would be a window whose column cannot
    represent the image, so ij1 leaves the stale one up.
    """
    from pyfiji.ij1 import composite_image

    return (ci.n_channels != built                                     # :138
            and ci.n_channels <= composite_image.MAX_CHANNELS)


def mode_index(ci):
    """`:148-162` — which `MODES` entry the `Choice` shows for an image.

        String cmode = ci.getProp("CompositeProjection");
        int cindex = COMP;
        if (cmode!=null) {
            if (cmode.contains("Max")||cmode.contains("max")) cindex=MAX;
            if (cmode.contains("Min")||cmode.contains("min")) cindex=MIN;
            if (cmode.contains("Invert")||cmode.contains("invert")) cindex=INVERT;
        }
        switch (ci.getMode()) {
            case IJ.COMPOSITE: index=cindex; break;
            case IJ.COLOR: index=COLOR; break;
            case IJ.GRAYSCALE: index=GRAY; break;
        }

    **The three property tests are not a ladder and the last match wins**, because none of
    them breaks: a property reading `"MinInvert"` answers `INVERT` and one reading
    `"InvertMin"` answers `INVERT` as well, since `Invert` is tested after `Min` whatever the
    order in the string. Transcribed as three unconditional assignments rather than an
    `elif` chain, which is the difference.

    `index` is initialised to 0 at `:148` and the `switch` has no `default`, so a mode that is
    neither of the three — `TRANSPARENT`, which `CompositeImage` has at 4 — selects
    `Composite`. Kept, because `MODES[0]` is what ij1 shows for it.

    **Never `DIVIDER`.** No arm of this method can answer 3, so the divider is a row the
    window shows and never selects of its own accord; only a click puts it there.
    """
    from pyfiji.ij1 import composite_image

    cmode = ci.get_prop(PROJECTION_PROP)                               # :150
    cindex = COMP                                                      # :151
    if cmode is not None:                                              # :152
        if "Max" in cmode or "max" in cmode:                           # :153
            cindex = MAX
        if "Min" in cmode or "min" in cmode:                           # :154
            cindex = MIN
        if "Invert" in cmode or "invert" in cmode:                     # :155
            cindex = INVERT
    mode = ci.display_mode                                             # :157
    if mode == composite_image.COMPOSITE:                              # :158
        return cindex
    if mode == composite_image.COLOR:                                  # :159
        return COLOR
    if mode == composite_image.GRAYSCALE:                              # :160
        return GRAY
    return COMP                                                        # :148, no default


def mode_for_index(index):
    """`:209-219` — the `Choice` index as `(display mode, projection string)`.

        case COMP: cmode=IJ.COMPOSITE; cstr="Sum"; break;
        case COLOR: cmode=IJ.COLOR; break;
        case GRAY: cmode=IJ.GRAYSCALE; break;
        case DIVIDER: cmode=IJ.COMPOSITE; cstr="Sum"; break;
        case MAX: cmode=IJ.COMPOSITE; cstr="Max"; break;
        case MIN: cmode=IJ.COMPOSITE; cstr="Min"; break;
        case INVERT: cmode=IJ.COMPOSITE; cstr="Invert"; break;

    `cstr` is `None` for `Color` and `Grayscale` — the two entries that are not a composite
    projection — and `"Sum"` for both `Composite` and the divider, which is the one place
    those two rows are provably the same statement rather than merely alike.

    `cmode` is initialised to `COMPOSITE` at `:210` and every arm assigns it, so the
    fall-through has no observable value; an index outside 0..6 cannot arrive, because the
    `Choice` has seven items.
    """
    from pyfiji.ij1 import composite_image

    if index == COLOR:                                                 # :213
        return composite_image.COLOR, None
    if index == GRAY:                                                  # :214
        return composite_image.GRAYSCALE, None
    return composite_image.COMPOSITE, {                                # :212, :215-218
        MAX: "Max", MIN: "Min", INVERT: "Invert"}.get(index, "Sum")


def should_set_prop(cstr, current):
    """`:220` — whether the Choice arm writes `CompositeProjection` back.

        if (cstr!=null && !(cstr.equals("Sum") && ci.getProp("CompositeProjection")==null))

    Reads as *"write it, unless you are about to write `Sum` onto an image that has no
    property at all"*. The effect is that a plain composite is never **stamped** with the
    default — switching a fresh composite to `Composite` leaves `getProp` answering `None`,
    where switching it to `Max` and back to `Composite` leaves it `"Sum"`. So the property
    records that somebody chose, and its absence and its default value are two different
    states of one image.

    `cstr is None` is `Color` and `Grayscale`, which never write.
    """
    return cstr is not None and not (cstr == "Sum" and current is None)


def needs_lut_inversion(cmode, cstr, inverted_lut):
    """`:223-224` — the condition on `IJ.runMacroFile("ij.jar:InvertAllLuts", null)`.

        if (cmode==IJ.COMPOSITE && (("Min".equals(cstr)||"Invert".equals(cstr)) && !imp.isInvertedLut())
        || ("Max".equals(cstr)||"Sum".equals(cstr)) && imp.isInvertedLut())

    **The second clause is not guarded by `cmode==IJ.COMPOSITE`**, and that is Java's `&&`
    binding tighter than `||` rather than anything the layout suggests: the line break and the
    indent put the two clauses level, and the parentheses do not. Read as written it is

        (COMPOSITE && (Min|Invert) && !inverted) || ((Max|Sum) && inverted)

    so switching to **Color or Grayscale** runs the macro whenever the image has an inverted
    LUT, because `mode_for_index` gives those two a `cstr` of `None`… which is neither `Max`
    nor `Sum`, so in fact they never do. The clause is reachable only from `Composite`, the
    divider, and `Max` — all three of which set `cmode` to `COMPOSITE` anyway. **So the
    missing guard changes nothing**, and that is the finding rather than a bug: it is spelled
    here exactly as ij1 groups it, and `tests/test_channels.py` grades all sixteen
    combinations to show the ungrouped reading and the grouped one agree on every one.

    `isInvertedLut` is `ImagePlus.is_inverted_lut`, which this port has.
    """
    from pyfiji.ij1 import composite_image

    return bool(
        (cmode == composite_image.COMPOSITE                            # :223
         and cstr in ("Min", "Invert") and not inverted_lut)
        or (cstr in ("Max", "Sum") and inverted_lut))                  # :224


def active_states(ci, count):
    """`:145-147` — the `count` checkbox states `update()` installs for `ci`.

        boolean[] active = ci.getActiveChannels();
        for (int i=0; i<checkbox.length; i++)
            checkbox[i].setState(active[i]);

    In `COMPOSITE` mode, reads `composite_image.get_active_channels(ci)` directly (`:145-147`).
    In `COLOR` and `GRAYSCALE` modes, ij1's `CompositeImage.updateImage()`
    (`CompositeImage.java:237-239`) sets `active[i] = (i == currentChannel)` and calls
    `Channels.updateChannels()`, so only the current channel's box (`ci.position[0] - 1`) is
    checked.
    """
    from pyfiji.ij1 import composite_image

    if ci.display_mode == composite_image.COMPOSITE:
        active = composite_image.get_active_channels(ci)               # :145
        return [bool(active[i]) for i in range(count)]                 # :146-147
    current = ci.position[0] - 1
    return [i == current for i in range(count)]


def _refresh_composite(ci):
    """Refresh `ci._composite_rgb` via `composite_image.update_image` when renderable."""
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.image_plus import COLOR_RGB

    if ci.image_type == COLOR_RGB or (ci.luts and len(ci.luts) >= ci.n_channels):
        composite_image.update_image(ci)


def choice_selected(index):
    """The `Choice` half of `itemStateChanged`, Channels.java:207-248.

    Everything from `if (source==choice)` down, over whatever `get_image()` answers — the
    non-composite preamble is `convert_prompt` below and runs first, in the window.

    Returns the mode that was applied, so a caller can assert one. `:227`'s
    `ci.updateAndDraw()` is the repaint and is the last live statement; `:228-248`'s whole
    `if (IJ.recording())` block is `ij.plugin.frame.Recorder` and absent.
    """
    from pyfiji.ij1 import composite_image

    ci = get_image()
    if ci is None:                                                     # :204
        return None
    cmode, cstr = mode_for_index(index)                                # :208-219
    if should_set_prop(cstr, ci.get_prop(PROJECTION_PROP)):            # :220
        ci.set_prop(PROJECTION_PROP, cstr)                             # :221
    if needs_lut_inversion(cmode, cstr, ci.is_inverted_lut()):         # :223-224
        from pyfiji.ij1.ij import IJ

        IJ.run_macro_file("ij.jar:InvertAllLuts", None)                # :225
    composite_image.set_mode(ci, cmode)                                # :226
    _refresh_composite(ci)
    ci.update_and_draw()                                               # :227
    return cmode


def checkbox_toggled(index, checked):
    """The checkbox half of `itemStateChanged`, Channels.java:249-277 — both arms built.

        if (ci.getMode()==IJ.COMPOSITE) {
            boolean[] active = ci.getActiveChannels();
            active[i] = cb.getState();
            ...
        } else {
            imp.setPosition(i+1, imp.getSlice(), imp.getFrame());
            ...
        }
        ci.updateAndDraw();

    In `COMPOSITE` mode (`:253-255`), `active[index] = bool(checked)` mutates
    `composite_image.get_active_channels(ci)` in-place. ImageJ 1.54p has **no** guard
    preventing all channels from being turned off (`Channels.java:254-264` contains only the
    assignment and `IJ.recording()`), so unchecking every channel leaves all entries `False`
    and `update_image` renders black (`SUM`/`MAX`) or white (`MIN`/`INVERT`).

    In `COLOR` or `GRAYSCALE` mode (`:266`), a checkbox is a channel selector: `checked` is
    unread and ij1 moves to channel `index + 1` whichever way the box went, then
    `CompositeImage.updateImage` (`CompositeImage.java:237-239`) sets
    `active[j] = (j == currentChannel)` and calls `Channels.updateChannels()`.

    `:275`'s `return` is inside the loop, so `updateAndDraw` runs once for the box that
    matched and the loop stops; here the index is the match and there is no loop.
    """
    from pyfiji.ij1 import composite_image

    ci = get_image()
    if ci is None:                                                     # :204
        return
    if ci.display_mode == composite_image.COMPOSITE:                   # :253
        active = composite_image.get_active_channels(ci)               # :254
        if 0 <= index < len(active):
            active[index] = bool(checked)                              # :255
    else:
        ci.set_position(index + 1, ci.position[1], ci.position[2])     # :266
        active = composite_image.get_active_channels(ci)
        current = ci.position[0] - 1
        for i in range(len(active)):
            active[i] = (i == current)
    _refresh_composite(ci)
    ci.update_and_draw()                                               # :274
    update_channels()


def convert_prompt():
    """`:185-203` — what `itemStateChanged` does *before* either arm, on a plain image.

        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp==null) return;
        if (!imp.isComposite()) {
            int channels = imp.getNChannels();
            if (channels==1 && imp.getStackSize()<=4) channels = imp.getStackSize();
            if (imp.getBitDepth()==24 || (channels>1 && channels<CompositeImage.MAX_CHANNELS)) {
                ... GenericDialog ... else IJ.doCommand("Make Composite");
            } else { IJ.error("Channels", ...); return; }
        }

    Answers `"composite"`, `"convert"` or `"error"` — the three states the window acts on —
    so the dialog and the error box stay in `ui/` and the ladder that chooses between them is
    graded here.

    **`channels==1 && getStackSize()<=4` promotes a plain stack's slices to channels**
    (`:188-190`), which is how a 3-slice 8-bit stack becomes eligible for `Make Composite`
    even though its `nChannels` is 1. Four is the cap and it is a literal: a 5-slice stack
    gets the error.

    `channels<CompositeImage.MAX_CHANNELS` is **strict** where `checkbox_count`'s clamp is
    not, so an 8-channel image is not offered the conversion and a 7-channel one is — the
    third reading of that constant in this file and the third different boundary.
    """
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                                  # :185
    if imp is None:                                                    # :186
        return None
    if imp.composite:                                                  # :187
        return "composite"
    # `stack_size` and `bit_depth` are **methods** here where `n_channels` is a property, which
    # is `ij1/image_plus.py`'s split rather than this file's: a `getX` ij1 computes is a method
    # and one it reads off the array is a property. Written out because the first draft of this
    # ladder took all three for properties and compared a bound method with 24, which is false
    # rather than an error — `tests/test_frame_commands.py`'s four cases are what found it.
    channels = imp.n_channels                                          # :188
    if channels == 1 and imp.stack_size() <= 4:                        # :189
        channels = imp.stack_size()                                    # :190
    if imp.bit_depth() == 24 or (1 < channels < composite_image.MAX_CHANNELS):  # :191
        return "convert"                                               # :192-198
    return "error"                                                     # :200-201


def error_message():
    """`:200`'s message, with `moreLabel` interpolated twice.

    A function rather than a constant because the two substitutions are the one thing about
    the string that is derived, and because `IJ.error("Channels", ...)`'s title is
    `WINDOW_TITLE` — the same string the dialog carries, which is a coincidence worth not
    hard-coding twice.
    """
    return (f"A composite image is required (e.g., {MORE_LABEL} Open HeLa Cells),\n"
            f"or create one using {MORE_LABEL} Make Composite.")


def popup_command(item):
    """`:289-295` — what a *More »* item dispatches, and the one that is not its own label.

        if (command.equals(moreLabel)) { ... pm.show ... }
        else if (command.equals("Create RGB Image")) IJ.doCommand("Stack to RGB");
        else IJ.doCommand(command);

    Returns the label to run, or `None` for the separator — which ij1 never asks about,
    because an AWT `MenuItem` labelled `"-"` is a separator and fires no action. Kept as a
    `None` rather than an assertion so that `MORE_ITEMS` can be walked whole.
    """
    if item == "-":                                                    # MORE_ITEMS[6]
        return None
    return POPUP_COMMANDS.get(item, item)                              # :292-295


def update_channels():
    """updateChannels, Channels.java:165-168 — the static every mode change calls.

        if (instance!=null) instance.update();

    `CompositeImage.setMode` ends on it (`CompositeImage.java:543`), which is why
    `ij1/composite_image.set_mode` grew its last statement on the day this window landed:
    the call site has been transcribed since #71 and the thing it called did not exist.
    **A mechanism landing makes a sibling statement reachable** — #526's finding on
    `OverlayCommands.remove`, repeating from the other end, since there the absent thing
    arrived beside the caller and here it arrived four hundred lines away in another package.

    A module function rather than a `classmethod` because ij1's is `static` and because
    `instance` is this module's global.
    """
    if instance is not None:                                           # :166
        # `update_from_image` rather than `update`, which is a Qt collision and not a
        # rename of ij1's method; `ui/channels.ChannelsWindow.update_from_image` is the
        # whole of that argument.
        instance.update_from_image()                                   # :167


def closed():
    """The statics half of `close()`, Channels.java:303-307.

        super.close();
        instance = null;
        location = getLocation();

    `super.close()` is `ui/plug_in_dialog.PlugInDialog.close` — hide plus
    `WindowManager.removeWindow`. Both statements below it outlive the window and both are
    here: `instance = null` is what makes the row work a second time, and `location` is what
    makes the second window open where the first one was. `ui/channels` passes the position
    in, because `getLocation()` is a widget call and this module has no widget.

    **`:306` reads the location after `super.close()` has disposed the dialog**, which is
    legal in AWT — a disposed `Window` keeps its bounds — and is why the order here is the
    same.
    """
    global instance, location

    instance = None                                                    # :305


def close_position(position):
    """`:306`'s `location = getLocation()`, taken as an argument.

    Split from `closed` rather than folded into it so that a caller with no window — every
    test of the statics — can clear the singleton without inventing a position for it, which
    is the one thing `ui/color_picker.closed` never had to do.
    """
    global location

    location = position                                                # :306


class Channels:
    """Channels, Channels.java:9-309. A `PlugInDialog` whose `run` is its constructor."""

    def run(self, arg):
        """The constructor, Channels.java:52-129, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer. It kept that shape when the row
        stopped refusing, because the reason is about where a *caller* stands and not about
        what the body does.

        `arg` is never read; `IJ_Props.txt` `color05` is a bare class name with a shortcut, so
        it is `""`.

        **The instance test happens after the dialog in ij1 and before it here**, which is
        `color_picker.ColorPicker.run`'s divergence word for word: `:53`'s `super("Channels")`
        is above `:54`'s `if (instance!=null)`, so a second click on this row builds a whole
        `java.awt.Dialog` and abandons it unshown and unregistered. The abandoned dialog is
        never `show()`n, never reaches `WindowManager.addWindow` and never gets a title on
        screen, so nothing a reference can record distinguishes the two orders.

        `:55` is `instance.toFront()` — the **method**, on a field typed as this class —
        where `Commands.java:35` writes `WindowManager.toFront(instance)` on a field typed
        `java.awt.Frame`. `ij1/frame_commands.Commands.run` carries what the difference costs;
        here the plain method is transcribed, because that is what ij1 wrote.
        """
        global instance

        # `:53` — `super("Channels")` is `ui/plug_in_dialog.PlugInDialog.__init__`, made by
        # the listener below rather than here; see the docstring on the reordering.
        if instance is not None:                                       # :54
            instance.to_front()                                        # :55
            return                                                     # :56
        if show_listener is None:
            raise RuntimeError(
                "Channels.run has no way to open a window: "
                "channels.show_listener is unset. Install ui/main_window "
                "(the application does) or build a ChannelsWindow directly "
                "(a test does).")
        # `:58-129` — `WindowManager.addWindow(this)`, the layout, the `Choice`, the checkbox
        # column, the two buttons, `update()`, the popup, `pack`, the remembered location and
        # `show()`, all of which the window does for itself. `:60`'s `instance = this` is the
        # assignment below: ij1 stores the dialog it *is*, and this stores the dialog the
        # listener made.
        instance = show_listener()                                     # :58-129


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color05="Channels Tool...[Z]"`, whose
#: `[Z]` is a props-file shortcut `Menus` parses out and redraws from a key code
#: (`Menus.java:1523`), so the command table's key is the bracketless `Channels Tool...` —
#: which is the label `command-effects.tsv:170` joins on. `commands.MENU_GAPS`' note on
#: `Put Behind [tab]` is the other half of that distinction.
#: The accelerator is `Ctrl+Shift+Z`, read off `command-inventory.tsv:318` rather than
#: inferred from the bracket: that row's `key` column is the drawn one and its `origin` is
#: `props`, so the capital in `[Z]` is what `Menus` turned into a shift.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of #535. **No `BUILT_LABELS`**, which
#: `executer.ROW_DECLARATIONS` requires only of a module whose `MENU_ROWS` holds more than
#: one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Channels Tool...": "",                           # IJ_Props.txt color05 · Ctrl+Shift+Z
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = Channels
