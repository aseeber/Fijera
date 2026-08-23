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

*(The registry line has gone — see the #143 addendum. Adding a command is one module.)*

## Addendum, #143: the registry line was the wrong half of that promise

[#143](https://github.com/aseeber/PyFiji/issues/143) deleted the line. The Consequence above
counted the cost of a new command as *one module plus one line* and read the line as the small
half; it was the half that did not scale, because every ticket's line went in the **same two
hunks**.

Measured with `git log -L` over `src/pyfiji/ij1/executer.py`, which is the most-churned file in
`src + tests + tools` at 45 commits:

| region | commits |
| --- | --- |
| `_register_builtins`' body | 27 |
| its 15-line sorted import block | 13 |
| `OPEN_SAMPLES_GAPS` | 7 |
| `MECHANISM_GAPS` | 5 |
| `OPEN_SAMPLES_BUILT` | 5 |

Two tickets each adding a row edited both of the top two, so git's three-way merge conflicted on
both, every time, by construction. That is a **cap on how many agents can build rows at once**,
and it is independent of the desktop, the reference and the tier.

### The decision

**A command module declares its own rows; nothing registers a module.** The module-level
names are `executer.ROW_DECLARATIONS`, and the tuple is the census — this list was written as
*"three"* and a fourth arrived with #181:

* `MENU_ROWS` — `label -> argument`, the rows this module's command answers.
* `MENU_COMMAND` — the class those labels run. At the end of the module, because it names the
  class.
* `MENU_GAPS` — `label -> mechanism`, for a row whose own arm is built and which waits on a
  mechanism. `executer.MECHANISM_GAPS` is now **assembled** from these and typed nowhere.
* `MENU_ANY_ARGUMENT` — a dotted ij1 class name, added by
  [#181](https://github.com/aseeber/PyFiji/issues/181) and the only one of the four that names
  no label. It is what a module declares when a row's label *and* argument both belong to an
  install, so no `MENU_ROWS` entry can exist; the claim it makes is that the module's command
  answers **every** argument an entry can carry, and `executer.ANY_ARGUMENT` carries the
  measurement of what deriving it instead would have cost.

`executer.command_modules()` imports every module of `pyfiji.ij1` in name order and
`_register_command_modules` reads the three names off each. So a ticket adds a **file** and
touches no line another ticket is in.

**The pattern was already in the file three times** — `converter.LABELS`, `filters3d.ROWS` (now
`MENU_ROWS`) and `duplicator.BUILT_LABELS` — and the reason recorded there is a correctness one
rather than a tidiness one: the argument comes out of the module that owns it, so *"a typo in the
second copy would open a different sample under the right label"*. #143 generalised it.

**A walk rather than a list of module names**, which was the alternative: a list is one more
shared line per ticket, and two tickets appending adjacent names to a sorted list conflict again.
The import cost is nil and measured — `import pyfiji.ij1.executer` already pulled 56 of the 78
modules in through `Executer`'s own dependencies, and the whole package costs the same 0.23 s
cold that `executer` alone did.

### What a walk gives up, and where it is bought back

A hand-written list is *readable*: registration order, one-owner-per-label, and the fact that a
table is reached at all are visible by eye. A walk gives up all three, so each became an
assertion in `tests/test_command_registry.py` — a declaration outside the walked package fails,
`MENU_ROWS` without `MENU_COMMAND` raises `executer.MisdeclaredRows`, two modules claiming one
label raises naming both, and nothing registers a label twice with a different answer.
`_register_builtins` is asserted to name **no string at all**, which is the ratchet that keeps
the funnel shut.

### What did not move, and why

`OPEN_SAMPLES_BUILT`, `OPEN_SAMPLES_GAPS`, `FIJI_SAMPLE_ROWS` and the loop over them stayed in
`executer.py` — they are `url_opener`'s rows, and belong there on ownership. Fifteen other files
address them as `executer.*`, and the table above prices the move at 13 commits of churn against
the 40 in the function and the import block. The loop is now `register_open_samples`, a peer of
`register_menu_rows`, so an `Open Samples` ticket edits a function nothing else is in.

### The finding, which was not the merge property

Moving each registration's comment into the module that owns the row exposed **two stale
claims** that had been true when written and were false when moved: the `Merge Channels...`
comment named an `ij.plugin.Duplicator` refusal that #94 built, and the `Find Maxima...` comment
counted `SEGMENTED` among the refusals that #107 built. Both are the thirty-second caution — a
census copied into a file that does not own it moves only when somebody remembers — and both
were replaced with a pointer to the module's own prose rather than a corrected count. The
mechanism-gap roster was frozen in **five** test files for the same reason, and #143 unpinned
all five: `test_menus.py` holds the partition's number, and each row's own test holds its own
entry.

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

## Addendum, #102: one refusal, and it was eleven classes

This ADR's Decision says a conversion PyFiji has not built **raises `NotTranscribed`**, and
`CONTEXT.md`'s **Refusal** entry says all three of ADR 0018's classes raise it and that
`Executer.run` re-raises it by identity *"so PyFiji's own shortfall is never filed as an ij1
exception report"*. Both were true of most of the package and false of part of it, and
[#102](https://github.com/aseeber/PyFiji/issues/102) measured which part while pricing what a
third-party plugin may import.

**The name is bound in 31 of `pyfiji.ij1`'s modules and resolves to 11 distinct classes.** Twenty
one re-export `image_converter.NotTranscribed`; seven — `dicom`, `opener`, `pgm_reader`,
`gaussian_blur`, `maximum_finder`, `roi_decoder`, `text_roi` — subclass it to narrow the sentence;
and three — `concatenator`, `filters3d`, `rgb_stack_merge` — declared their own on `RuntimeError`,
sharing no ancestor with the rest but `RuntimeError` itself. So `except
image_converter.NotTranscribed`, the best single clause available, caught **8 of 11**, and every
other spelling caught exactly one.

**The consequence was worse than an uncatchable exception, and it is the opposite of what reading
suggests.** `Executer.run` does not catch `NotTranscribed` — deliberately, `executer.py:286` and
`:326` — so a refusal propagates to the caller and nothing goes in the log. The three outside the
hierarchy missed that pass-through and fell into the `catch (Throwable)` recovery instead, which
logged a **traceback**: the shape a *crash* has. Six raise sites were in that state, and
`filters3d`'s is the one a click could reach, because the five 3D filter rows are registered and
`filter_hyperstack` refuses on a hyperstack.

**Decided: the three subclass `image_converter.NotTranscribed`.** Three one-word edits, and they
are the whole fix — the clause that caught 8 of 11 missed exactly those three, so it now catches
11 of 11, and the six raise sites reach the refusal path. `tests/test_refusal_hierarchy.py` holds
the invariant, written over **whatever the package binds** rather than over a list, because the
failure this pins is one a module added later reintroduces for free by typing `class
NotTranscribed(RuntimeError)`.

**The rule this ADR's Decision actually makes survives intact.** `NotTranscribed` is still
deliberately *not* a subclass of `UnsupportedConversion`: the base is `NotImplementedError` and
`UnsupportedConversion` is a `ValueError`, so the two remain uncatchable together and reporting
Fiji's own supported conversions as unsupported is still impossible. What changed is only that
three modules had opted out of the hierarchy the rule is about.

**Two things named rather than done.** The base lives in `image_converter`, a module about
conversions, with a docstring about conversions, imported for the general case by 21 others;
moving it re-points those plus `executer.py`'s two catch-by-identity sites, which is a refactor
with its own review. And `executer.NotIj1` is **not** in this hierarchy and should not be — its
base is `object`, because ADR 0018's classes are promises a *row* makes and `NotTranscribed` is
the exception all of them raise. (Three when this was written; four since
[#151](https://github.com/aseeber/PyFiji/issues/151) added `NoFaithfulForm`, which is outside the
hierarchy for the same reason and raises `NotTranscribed` like the rest.)

## Addendum, #118: the refusal has an address of its own

The first of those two is done. [The refusal every module raises lives in image_converter, a
module about conversions](https://github.com/aseeber/PyFiji/issues/118) moved
`NotTranscribed` to **`src/pyfiji/ij1/shortfall.py`**, touching 38 modules under `src/`, 31
test files and 6 tools, `executer.py`'s five local import sites among them. No compatibility
re-export was left behind: a second name for one class is how the two drift, and
`image_converter` now imports it like any other caller.

**The name was the part worth deciding.** `refusal` was the obvious candidate and it is
taken — ADR 0018's *refusal classes* are the three promises a **row** makes (`NotBuilt`,
`NotIj1`, `NeedsMechanism`), they live in `executer.py`, and one of them is deliberately not
an exception at all. A module called `refusal.py` holding the exception none of them is would
have put two meanings on one word in the same package. `shortfall` is what `CONTEXT.md` and
`executer.report_shortfall` already call the thing, and it is the right subject: the gap
between ij1 and PyFiji, which is a thing only a partial reproduction has.

**Three things went with the move rather than being tidied around it.**

- **`UnsupportedConversion` stayed in `image_converter`.** This ADR's Decision turns on the
  two being uncatchable together, and it is the same sentence in a reader's head — *PyFiji
  will not do that* — for opposite facts. One is ij1 declining and reproduced faithfully;
  the other is PyFiji not having built ij1's answer. Its docstring now says so where a
  reader meets it, rather than only here.
- **The new module imports nothing from `pyfiji`**, which the old one could not manage:
  `image_converter` pulls in `prefs`, `image_plus`, `lut` and `type_converter`. `ij1/fonts.py` had already
  priced that — it declines to raise at all partly because taking the class would *"drag the
  whole conversion graph into the UI layer"* — and `ui/main_window.py` catches this exception
  to answer a click. `tests/test_refusal_hierarchy.py` asserts the emptiness rather than
  trusting it, because an import added later is invisible until something measures.
- **One local import became a module-scope one.** `image_processor.process` imported the
  class inside the function because `image_converter` imports `image_processor` — a cycle
  that no longer exists. The comment saying why is gone with it.

**`ij1/__init__.py`'s one-module-per-ij1-source-file rule now has two exceptions and they are
both declared.** `awt_image.py` targets the JDK's decoders; `shortfall.py` targets nothing
upstream, so both open `NOT A TRANSCRIPTION` and `tests/test_provenance.py`
([#116](https://github.com/aseeber/PyFiji/issues/116)) asserts the pair as a closed list. A
third exception has to argue for itself in a diff.
