---
status: accepted
date: 2026-07-27
deciders: aseeber
supersedes:
superseded-by:
---

# 8. A command is a class named after its ij1 plugin, reached by menu label, over swappable module singletons

## Context

[Make 16-bit to 8-bit conversion run, matching ij1's pixels exactly](https://github.com/aseeber/PyFiji/issues/29)
built PyFiji's **first command**. Before it, nothing was connected to any menu
action: `ui/main_window.py` created `QAction`s and left them inert. So the shape
chosen here is the shape the next fifty commands inherit, which is why it is an ADR
and not a code review comment.

`ij/plugin` plus `ij/plugin/filter` is ~57,000 lines behind the menu items — more
than ij1's entire UI surface, and deliberately excluded from the UI inventory. The
question is not how to run one conversion; it is what a command *is*.

Three facts about ij1 constrain the answer, and all three are load-bearing rather
than incidental:

**The menu label is the primary key.** `Menus.getCommands()` maps the exact menu
text to a class name with its argument in parentheses —
`"ij.plugin.Converter(\"8-bit\")"` — which `IJ.runPlugIn` parses and reflects on
(`Executer.java:130-150`). This is the same labels-as-keys pattern
`ij1/menus.py` already documents, including its trap: **a trailing space is part of
the key**, and Fiji has two `Plugins ▸ Utilities` menus because of one.

**One class serves many labels.** `Converter` is registered nine times with nine
arguments, which is why `Converter.run(arg)` dispatches on a string rather than
there being nine classes. A design with one callable per row would not be able to
express it.

**A command reaches its world through statics.** `Converter.run` alone calls
`WindowManager.getCurrentImage()`, `IJ.log`, `IJ.showStatus`, `IJ.showProgress`,
`Menus.updateMenus()`, `imp.repaintWindow()` and `Undo.setup`. PyFiji had none of
those. Transcribing them literally as module functions over module state is the most
faithful option and leaves **no seam**: a command's status text and log lines have
nowhere to go in a test, and nothing to go *to* before a main window exists.

## Decision

**A command is a class named after its ij1 source file, with `run(arg)`.**
`ij1/converter.py` holds `Converter`, transcribing `ij/plugin/Converter.java`, under
the same one-module-per-file rule `ij1/__init__.py` states.

**`ij1/executer.py` owns the label → command map.** `register(label, factory, arg)`,
and `Executer(label).run()` looks it up. Reflection over a class name becomes a
callable — the one departure, and it is Python having no reason to parse a class name
out of a string. An unknown label is a **silent no-op**, as ij1's is, because
`ij1/menus.py` is a hand-written table with many rows nothing backs yet.

**`IJ` and `WindowManager` are module-level *instances*, not module functions.**
Call sites read exactly as ij1's do — `IJ.show_status(...)`,
`WindowManager.current_image` — so a citation still resolves to one line, and
`ij.IJ = MyFake()` replaces a command's world without a Qt event loop.

**The UI holds no command identity.** `main_window` connects a `QAction` to
`executer.run(label)` and passes the label through. The listener seams —
`IJ.status_listener`, `IJ.log_listener`, `menus.update_menus_listener`,
`ImagePlus.repaint_listener` — are set once at construction.

**A conversion ij1 supports but PyFiji has not built raises `NotTranscribed`,
which is deliberately *not* a subclass of `UnsupportedConversion`.** The second is
ij1's own error path — `Converter.convert` catches it and shows the *Supported
Conversions* list (`:132-140`) — and catching the two together would report Fiji's
own supported conversions as unsupported. That is a fidelity lie that looks like
faithfulness.

## Consequences

**Every side effect of the first command is reproduced and asserted**, not just its
pixels: the lock and its exact log line, the `changes` flag *and its restoration on
both failure paths*, the ROI round trip, the threshold reset, the title-set whose
only purpose is a side effect, both status strings, and the progress-call count.
`docs/wayfinder/eight-bit-conversion.md` has the detail.

**Adding a command is one registry line plus one module.** Nothing in `ui/` changes,
which is the property the next fifty rows need.

**Tests must reset the singletons.** One `autouse` fixture in
`tests/test_convert.py` does it — the price of the decision, paid once, and
`test_the_singletons_are_swappable_which_is_what_the_seam_is_for` pins the escape
hatch that made it acceptable.

**`Converter.run` unlocks in a `finally`, which ij1 does not.** ij1 unlocks on the
normal path only (`:29-30`) and relies on `convert` catching everything. PyFiji has
an exception class ij1 does not — `NotTranscribed` — and one escaping with the lock
held would wedge the image for the rest of the session with no UI way to clear it.
A declared divergence, tested.

> **Revised by [#32](https://github.com/aseeber/PyFiji/issues/32).** Half of this is
> withdrawn: ij1 *does* unlock after a failure, one level up. `Executer.run` wraps
> every command in `catch (Throwable)` and calls `imp.unlock()` on the current image
> (`Executer.java:74-78`), so the guarantee exists in ij1 by a different route and
> PyFiji now has both — the `finally` in `Converter.run` and the transcribed handler
> in `Executer.run`. What survives is narrower and still true: `NotTranscribed` is
> deliberately *not* caught by that handler, so the `finally` is what covers it.

**~~Commands run on the Qt thread.~~** ~~ij1's `Executer` *is* a `Thread`
(`Executer.java:22`), which is what lets a long filter be interrupted.~~

> **Superseded by [ADR 0009](0009-command-threading.md), and the premise was wrong.**
> `Executer` `implements Runnable` (`:17`); `:22` is a `Vector` of command listeners.
> ij1's threading is **per entry point, not per command** — `Executer(cmd)` runs in the
> caller's thread and `Executer(cmd, imp)` spawns one — and PyFiji now reproduces the
> split. The observation that milestone 1 shows none of it stands: the 2048²
> conversion is 0.11 s.

~~**`Undo` is absent, not stubbed.** `Converter.convert` calls
`Undo.setup(Undo.TYPE_CONVERSION, imp)` (`:96`); a converted image is undoable in
Fiji and is not in PyFiji.~~ `Edit ▸ Undo` is not wired either, so nothing can observe
it — recorded in `ij1/ij.py`'s docstring rather than given a no-op that would make
the call site look finished.

> **Superseded by [ADR 0010](0010-undo.md), and half the premise was wrong.** `Undo`
> exists now, as `ij1/undo.py`, and `Edit ▸ Undo` runs through `ij1/commands.py` —
> `Menus.java:140` registers it as `ij.plugin.Commands("undo")`, so it needed a
> registry line and nothing new. The wrong half: `Undo.setup` is inside `Converter`'s
> **single-image** branch and the stack branch has none, so a *stack* conversion is not
> undoable in Fiji either — measured, `tools/undo_reference.js`. Milestone 1's own
> fixture is a stack, so the gap that really existed was one path on single-plane
> images. `TYPE_CONVERSION` and `NOTHING` are built; the other eight types are named
> absences.

> **And a command's *preferences* have a decision now, [ADR 0011](0011-preferences.md).**
> `Converter.run` reaches its world through statics, and two of them are preference-backed
> (`ImageConverter.doScaling`, `Prefs.useInvertingLut`). `~/.imagej/IJ_Prefs.txt` is read —
> never written — for the keys `ij1/prefs.py` names, so a new command either adds its key to
> that registry with the ij1 site that reads it, or records why the key is inert. Nothing in
> the file reaches this first command: every value it would consult is at ij1's default,
> measured.

**What this does not decide.** ~~Threading;~~ the Recorder, which is macro-facing and
still fog; `GenericDialog`, which milestone 1 never shows and milestone 2 needs;
~~and how a command reports progress for an operation long enough to need
cancelling.~~ Threading, cancelling and progress are all [ADR
0009](0009-command-threading.md)'s.
