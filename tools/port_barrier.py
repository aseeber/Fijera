"""Where PyFiji's transcription actually ends, over PyFiji's own call graph (#193).

`claim_audit.transcribes` answers *"has PyFiji built this ij1 method"* and that is a question about
one `def`. **It is not the question a walk over ij1 wants.** A walk that stops at a transcribed
method is claiming something stronger -- that PyFiji has built it *and everything it needs* -- and
`transcribes` cannot see one call further down.

[#166](https://github.com/aseeber/PyFiji/issues/166) found this by accident. Of its six readings of
*"which rows does this mechanism gate"*, the `sealed` reading -- stop at any ij1 method PyFiji has
transcribed -- was the **only one that told the seven mechanisms apart at all**; the other five are
a constant, a near-constant, or the name scan [#150](https://github.com/aseeber/PyFiji/issues/150)
ruled a sketch. And the reason it escaped the constant is that it is not asking about ij1 at all:
it is asking where the *port* ends, which genuinely varies per row. It also deleted the one witness
map [#140](https://github.com/aseeber/PyFiji/issues/140) leads with:

    Tiff...  ij.io.SaveDialog
      Writer.run:22 > FileSaver.saveAsTiff > FileSaver.getPath:87 > SaveDialog:73

`FileSaver.saveAsTiff` **is** transcribed, so `sealed` sealed there -- and `file_saver.save_as_tiff`
calls `self.get_path(...)` on its no-path arm, which raises `NotTranscribed` naming
`ij.io.SaveDialog`. The boundary is a place the walk stops, and that one is not closed.

WHAT A BARRIER IS HERE
----------------------
**Transcribed, and no refusal reachable from it inside PyFiji.** Two graphs, both source readings,
neither needing a JVM: `mechanism_reach` owns the ij1 side and this file owns the Python side.

The answer is **three-valued on purpose**, and the third value is the whole reason this is a tool
rather than four lines inside `mechanism_reach`:

| verdict | means | a barrier? |
| --- | --- | --- |
| `built` | every call resolved, no refusal anywhere behind it | **yes** |
| `refuses` | a `raise NotTranscribed` is reachable | no |
| `unresolved` | the walk met a dispatch it cannot follow, and found no refusal | no |
| `absent` | `transcribes` says PyFiji has not built it | no |

`unresolved` is **counted and named** rather than folded into either neighbour. Folding it into
`built` is the defect this ticket exists to fix, one level down -- a filter in the walk becoming a
silence in the output, which `docs/agents/measuring.md` forbids by name. Folding it into `refuses`
would be honest about the barrier and a lie about the reason, and the reason is what a reader of
`--census` is here for.

HOW A CALL RESOLVES, AND THE ONE PLACE THIS WIDENS
--------------------------------------------------
Structurally where Python says so: a bare name that is a module-level `def` or an import, a
`self.method` the class or a base in the same module declares, a `module.function` or `Class.method`
through an imported name. **Read the share off `--census`, which partitions every call** -- there is
no figure here on purpose, and this map's own hundred-and-first caution is why.

The rest are a receiver whose type Python does not carry: `imp.stack_size()`, `self.values.reshape`.
Two rules finish them, and both were measured rather than assumed:

* **A name the package defines nowhere is an external leaf.** These are `.append`, `.connect`,
  `.endswith`, `.astype`, `.reshape`, `.setFont` -- stdlib, numpy and Qt. None of them can raise a
  `NotTranscribed`, so a leaf is the true answer and not a concession, and it is the largest bucket
  in the census.
* **A name it does define resolves to every definition of that name.** This is the widening, and
  it is deliberate: `.run()` on an unknown receiver reaches every `run` the package declares, and
  `run` is the second most redefined name it has. Widening the refusal search can only *deny* a
  barrier, never grant one, so it cannot hide a gate -- the same direction
  `mechanism_reach.admits` takes for an unknown guard kind, for the same reason.

**Both rules cost precision and neither can invent a barrier**, which is the property that matters.
`--census --strict` prices the second one by refusing it: every name-resolved call becomes
`unresolved` instead, and the difference between the two runs is what the widening is worth.

WHAT COUNTS AS A REFUSAL, AND IT IS WIDER THAN `refusing_functions`
------------------------------------------------------------------
`claim_audit.refusing_functions` is the owner of what a refusal *looks like* and its granularity is
a whole `def` -- **a `def` that is an address**, which is exactly right for the question it answers
(`transcribes` must not credit seventeen histogram algorithms nobody wrote). This walk wants a
wider one: `file_saver.save_as_tiff` is a real transcription whose `path is None` branch refuses,
and a barrier oracle that could not see a refusal inside a branch would seal on it. So the
predicate here is **any reachable `raise NotTranscribed`**, and `--census` prints both counts so the
difference is a reading rather than a divergence.

`NotTranscribed` is the only name in it, and `ij1/shortfall.py` is why: the four refusal classes are
promises a *row* makes and `NotTranscribed` is the exception all four raise.
`image_converter.UnsupportedConversion` is deliberately **not** here -- it is ij1's own error path,
which that module's docstring rules on at length, and reading it as a shortfall would call a
faithful reproduction a gap.

WHAT THIS DOES NOT DO
---------------------
**It does not rule.** Whether reaching a mechanism's site stops a row stays authored inside that
mechanism's own ticket, per ADR 0014's #150 addendum. This narrows the candidate set and nothing
else, and `mechanism_reach --check` goes on printing that it cannot rule.

Verification::

    python tools/port_barrier.py                    # the barrier for every transcribed method
    python tools/port_barrier.py --census           # how every call resolves, and both refusal reads
    python tools/port_barrier.py --census --strict  # the same, refusing the name fallback
    python tools/port_barrier.py --method FileSaver.saveAsTiff   # one method, with the path
    python tools/port_barrier.py --check
"""
from __future__ import annotations

import argparse
import ast
import collections
import functools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "pyfiji"

#: The exception PyFiji raises for something it has not built, and it is the only one.
#: `ij1/shortfall.py`'s docstring is the ruling: `NotBuilt`, `NeedsMechanism`, `NoFaithfulForm` and
#: `NotIj1` are promises a **row** makes and this is the exception all of them raise.
#: `UnsupportedConversion` is excluded on that module's own reasoning -- it is ij1's error path.
REFUSAL = "NotTranscribed"

#: A call this walk cannot follow even in principle, by the shape of the call rather than by the
#: receiver's type. `getattr(x, name)()` and `TABLE[key]()` are the two the tree holds; `.connect(`
#: is Qt's, where the code that runs is an argument rather than a callee.
#:
#: **Every `.connect` site is under `ui/` and none is under `ij1/`**, which is why the Qt case
#: currently lands nowhere near a transcribed ij1 method -- and `--check`'s `signals:` clause
#: asserts that rather than this sentence claiming it, because a scaffolding layer growing a
#: signal into the transcription is exactly the change that would make this paragraph quietly
#: false.
DYNAMIC_CALLS = ("getattr", "connect")

#: What `--census` partitions every call inside a method into. The first four resolve, the fifth is
#: a true leaf, the sixth is the widening and the last two are the counted residue.
BUCKETS = ("name:local", "name:imported", "self:method", "attr:imported",
           "external", "by-name", "dynamic", "unresolved")

VERDICTS = ("built", "refuses", "unresolved", "absent")

#: The witness this whole ticket is about: the named method must be a barrier for the *refusal*
#: reason rather than for want of resolution. Pinned as a pair so that a port which later builds
#: the mechanism behind it turns this red instead of silently sealing again.
#:
#: **And that is exactly what happened.** It was `FileSaver.saveAsTiff` from #193 until
#: [#482](https://github.com/aseeber/PyFiji/issues/482) built `ij.io.SaveDialog`, which is the
#: outcome the sentence above anticipated — the method still reads `refuses`, because a dozen
#: things below it do, but the refusal it was pinned *for* is paid and the verdict had stopped
#: meaning what the pin says. `saveAsRaw` is the same shape one argument over: transcribed by
#: `claim_audit`, refusing one call below at `_refuse_format`, and the method
#: `mechanism_reach.SEALED_KEEPS` now seals to delete its witness. Nine more stand behind it.
WITNESS = ("FileSaver", "saveAsRaw", "refuses")

#: Where the package's own numbers sit today. Pins, so that a port landing a module moves them
#: visibly; each is asserted in `--check` and printed by `--census`.
#: 112 -> 113 with [#295](https://github.com/aseeber/PyFiji/issues/295) — `ij1/zoom.py`.
#: The other two pins below did **not** move with it, and that is the reading: eight rows
#: arrived and not one of them refuses, so a module can land here without adding a
#: `NotTranscribed` anywhere. Whether that is common is unmeasured; it is the first time.
#:
#: 113 -> 114 with [#290](https://github.com/aseeber/PyFiji/issues/290) — `ij1/gel_analyzer.py`
#: — and **all three moved together this time, which is the opposite reading**: seven rows
#: arrived, three run and four refuse, so the module brought two refusing defs with it and
#: both are whole-body. So a landing module moves one pin or three depending on what its rows
#: are waiting for, and #295 and #290 are now the two ends of that: eight rows and no refusal
#: against seven rows and two. Neither is the common case until a third ticket says so.
#:
#: **114 -> 116 with [#304](https://github.com/aseeber/PyFiji/issues/304), and it is the third
#: reading rather than a repeat of either.** Two files, not one: `ij1/clipboard.py` and
#: `ui/clipboard.py`, because the system clipboard is a Qt resource `ij1/` may not name (ADR
#: 0002) and the seam needs an installer on the other side — the first row ticket to bring a
#: `ui/` module with it. `MODULES` counts everything under `src/pyfiji` that parses, so a port
#: whose next ticket is another crossing row should expect two here as well.
#:
#: **`WHOLE_BODY_REFUSALS` FELL, which is the first time any pin here has gone down.** 20 -> 19:
#: `simple_commands.reset_clipboard` was a whole-body refusal — *"PyFiji has no clipboard for
#: ImagePlus.resetClipboard to reset"* — and #304 built the thing it was waiting for, so the def
#: now has a body. That is the direction these pins exist to make visible, and `findings()`
#: asserts equality in both directions for exactly this reason: a pin that only ever rises would
#: have read the payment as nothing. `REFUSING_DEFS` rose 115 -> 120 across the same commit (six
#: arrived, one left), so the two moved in opposite directions at once and neither number alone
#: says what happened.
#: **116 -> 117 with [#294](https://github.com/aseeber/PyFiji/issues/294) — `ij1/new_plugin.py`,
#: and it is #295's opposite in every column.** Nine rows arrived and not one of them runs, so
#: all three pins move together: +3 refusing defs (`create_table`, `create_plugin`, `_refuse`)
#: and +2 whole-body of those, `create_plugin` being the one that computes its Java source in
#: full before refusing. Two consecutive modules landing at the two extremes is what makes the
#: three pins worth keeping apart rather than folding into one count. **#290, #304 and #294
#: landed within hours of each other and each moved these same three pins by its own delta**,
#: so the merge's value is the other two plus this one's -- 116 + 1, 120 + 3, 19 + 2 -- read
#: back off `--check` rather than taken from any branch's literal.
#: **123 -> 125 with [#307](https://github.com/aseeber/PyFiji/issues/307), on a ticket that
#: built fourteen rows, and the pair of numbers is the finding.** No module arrived: the two
#: new refusing defs are `short_processor.process` and `float_processor.process`, each of
#: which refuses the three `process` ops nothing calls (`INVERT`, `FILL`, `GAMMA`) at the top
#: of a body that then transcribes twelve. `MODULES` and `WHOLE_BODY_REFUSALS` are both
#: unmoved, which is the shape a *deepening* ticket has and no previous ticket here has shown:
#: #295 was eight rows and no refusal, #290 seven rows and two whole-body refusals, #304 two
#: modules. This one is fourteen rows, no new file, and two guards inside methods that mostly
#: work.
#:
#: So a rise in `REFUSING_DEFS` does not mean refusals grew as a share of the port. It went up
#: by two on the commit that took the backlog down by fourteen — the largest single fall it has
#: taken — because a transcribed method that declines one of its sixteen arms is counted here
#: exactly like a stub, and the two are not the same thing. `WHOLE_BODY_REFUSALS` holding at 21
#: is what separates them, and it is the number to read beside this one.
#: (Merged after #294 rather than before it, so its two refusing defs sit on 123, not 120.)
#:
#: **117 -> 118 and 125 -> 128 with [#288](https://github.com/aseeber/PyFiji/issues/288), on
#: fourteen rows of which eight refuse — and `WHOLE_BODY_REFUSALS` does not move.** That
#: combination has not appeared before and it is the whole reading: the eight refusals are
#: `MENU_GAPS` entries, which are *sentences in a dict* and not defs at all, so they are
#: invisible to every pin here. What the three new refusing defs are is the opposite kind —
#: `overlay_commands.OverlayCommands.run`'s terminal arm and two guards inside methods that
#: run: `add_selection`'s alt/`RoiProperties` door and `_delete_after_add`'s composite gate.
#:
#: So this ticket built five rows and refused eight, and these numbers say +1 module and +3
#: defs with nothing about the eight. #294's nine-rows-none-run and this one's five-run-eight-
#: refuse are the two shapes that most need `--pane backlog` read beside them, and in opposite
#: directions: there the pins over-report the refusal and here they under-report it.
#: **128 -> 129 and 21 -> 22 with [#305](https://github.com/aseeber/PyFiji/issues/305), on
#: seven rows of which seven refuse and no module is added.** The pins move by exactly one
#: each and both of them are the *same* def — `commands._refuse`, a two-line helper whose whole
#: body raises the sentence out of `NOT_TRANSCRIBED`. That is `gel_analyzer._refuse`'s shape and
#: the third module to take it.
#:
#: Read beside #288's line above, this is the reading these two pins exist for. There, eight
#: refusals cost **zero** whole-body refusals because `MENU_GAPS` entries are sentences in a
#: dict; here, seven refusals cost **one**, and it is one because the seven share a helper
#: rather than because six of them are cheaper. **So neither pin counts refused rows and the
#: ratio between them counts nothing at all** — what `WHOLE_BODY_REFUSALS` measures is how many
#: *functions* exist only to decline, and a ticket that declines seven rows through one helper
#: moves it as far as a ticket that declines one.
#: **118 -> 119, 129 -> 131 and 22 -> 23 with
#: [#328](https://github.com/aseeber/PyFiji/issues/328), on ten rows of which nine run.** The
#: first ticket to move all three pins at once, and the first whose *built* rows outnumber its
#: refused ones by nine to one — so read against the two lines above, this is the third shape:
#: #294 was nine rows and none ran, #288 was five run and eight refused, this is nine run and
#: one refused, and the pins move by roughly the same amount for all three.
#:
#: The two new refusing defs are `rank_filters._refuse` — the same two-line helper shape as
#: `commands._refuse` and `gel_analyzer._refuse`, and the fourth module to take it, which is
#: the whole of the `WHOLE_BODY_REFUSALS` move — and `RankFilters.run`, whose refusal is a
#: guard on an arm that runs (`:202-203` resets from a snapshot the caller may not have given
#: it). `set_display_range` is **not** one of them and is the case worth noticing: it is a
#: function whose entire purpose on a 16- or 32-bit image is to decline, and it is invisible
#: to both pins because it declines by *calling* `_refuse` rather than by raising. A fifth
#: shape, and the one that says these pins count raisers and not refusals.
#: **119 -> 121, 131 -> 132 and 23 -> 24 with
#: [#327](https://github.com/aseeber/PyFiji/issues/327), on five rows of which two run.**
#: Two modules for one class, which no ticket here has done before: `ij1/analyzer.py` and
#: `ij1/measurements.py`, the interface of twenty-four constants `Analyzer` implements and
#: three other ij1 classes read. `plugin_filter.py` is the precedent -- ij1 keeps a
#: filter's flags in the interface rather than in the filter, and folding them into the
#: first class that reads them loses the fact that the next class reads the same numbers.
#:
#: The single new refusing def is `analyzer._refuse`, the fifth module to take the
#: two-line helper shape, and it is again the whole of the `WHOLE_BODY_REFUSALS` move.
#: **`analyzer.set_default_headings` is the case to notice here** and it is #328's fifth
#: shape a second time from the other side: a public static whose entire body is
#: `_refuse("measure")` -- a function that exists only to decline -- and it is invisible
#: to both pins because it declines by *calling* the helper. Two tickets running, two
#: instances, so that shape is now the rule rather than the anecdote.
#:
#: **132 -> 131 and 24 -> 25 with [#303](https://github.com/aseeber/PyFiji/issues/303), and the
#: first pin moving *down* while a ticket built four rows.** The two figures move in opposite
#: directions because the same edit does both: `animator` gained one whole-body refusing def
#: (`_hyperstack_fog`, the sixth module to take the helper shape) and lost **two** inline ones —
#: `run`'s `else: raise`, which the dispatch no longer needs, and `start_animation`'s hyperstack
#: raise, which now calls the helper. Net -1 refusing defs, +1 whole-body.
#:
#: Worth reading rather than counting: **the number of refusals a click can reach went up, not
#: down.** One helper is called from six sites where two inline raises stood, so this pin is a
#: count of *defs that raise* and never of arms that refuse — the fifth module's entry above
#: made the same point from the other side, where a declining function was invisible to both
#: pins. A ticket that folds N raises into one helper reads here as progress and is not.
#:
#: **121 -> 122, 131 -> 132 and 25 -> 26 with
#: [#306](https://github.com/aseeber/PyFiji/issues/306)**, and all three moves are one file:
#: `ij1/hotkeys.py`, whose only raiser is `_refuse` — the seventh module to take the two-line
#: helper shape, and the fourth ticket running to add exactly one whole-body refusing def and
#: nothing else. That shape is now this pin's normal case rather than its interesting one.
#:
#: What is worth noticing here is what did **not** move: `hotkeys.run` dispatches four
#: arguments to `_refuse` and hands every other one to `Executer`, so it has no terminal raise
#: at all — the first module in this tree whose command class cannot fail to answer. `commands`
#: has the opposite shape one file over and its `else` is the reason.
#: **122 -> 123, 132 -> 133 and 26 -> 27 with
#: [#324](https://github.com/aseeber/PyFiji/issues/324)**, and all three moves are one file
#: again: `ij1/fft.py`, whose only raiser is `_refuse` — the eighth module to take the
#: two-line helper shape, and the fifth ticket running to add exactly one whole-body refusing
#: def and nothing else. Five arms of the class call it and none of them raises inline, so
#: the pin above says +1 where the tree gained five refusals: the paragraph two entries up
#: is about exactly this reading and it holds a fifth time.
#:
#: **What is worth noticing here is a raise this pin cannot see at all**, and it is not a
#: `_refuse` call. `FFT.do_complex_inverse_transform` raises `AttributeError` on purpose —
#: `stack.getSliceLabel(1).equals("Real")` (`FFT.java:540`) calls a method *on the label*,
#: which is null for any two-slice stack nothing labelled, so ij1 throws
#: `NullPointerException` there before the guard it looks like can return. `new_image.py`'s
#: ruling is that an `AttributeError` stands in for one. So this module has two raises a
#: click can reach and one of them is a transcription of ij1's own failure rather than a
#: refusal of PyFiji's — a distinction these three counts are not built to draw, and the
#: reason `NotTranscribed` is the only thing they look for.
#:
#: **123 -> 126, 133 -> 134 and 27 -> 28 with
#: [#325](https://github.com/aseeber/PyFiji/issues/325)**, and the +3 is the **largest single
#: move `MODULES` has taken** — every entry above it is +1 or +2. (The pins moving by
#: different amounts is not new: #288 went +1 and +3, and #221 +2, +1 and +1.) Three files
#: arrive and only one of them raises: `ij1/profiler.py` takes the two-line `_refuse` shape a
#: ninth time, and `ij1/plot_window.py` and `ij1/profile_plot.py` hold static state and
#: refuse nothing at all.
#:
#: **Two modules that add nothing to either raise pin is the shape worth noticing**, because it
#: is the shape a partial transcription of a class has: both are the *preference state* of a
#: class whose window is a declared mechanism, and neither has an arm to refuse in. The
#: paragraph six entries up warns that folding N raises into one helper reads here as progress
#: and is not; this is the converse and it is honest — the tree gained two files' worth of ij1
#: and no refusal, because what those files transcribe is complete.
#: **126 -> 127 and 134 -> 137 with
#: [#302](https://github.com/aseeber/PyFiji/issues/302), and `WHOLE_BODY_REFUSALS` does not
#: move at all** — the first entry here for which the third pin holds still while the second
#: moves by three. One file arrives (`ij1/roi_defaults_dialog.py`) and the three raises sit in
#: two: `get_color_name`'s missing capitalised-name table and `dialog_item_changed`'s missing
#: toolbar icon there, and `roi.get_group_color`'s missing LUT loader in a module that has been
#: here since the appearance spec was absorbed out of the prototype and had **no
#: `NotTranscribed` of its own until now** (its one raise is `set_position`'s `TypeError`, a
#: transcription of ij1's own arity error). None is a whole body, so none is an address
#: `claim_audit.refusing_functions` can answer at.
#:
#: **And not one of the three is the row's own refusal**, which is the shape worth keeping.
#: `Edit ▸ Options ▸ Roi Defaults...` refuses in `generic_dialog.arrange_grid` — already
#: counted, and reached from a *third* dialog with this ticket — so a reader tracking this pin
#: to find why a row does not run would find three absences and miss the one that stops it.
#: The nine `_refuse`-helper modules above have the converse problem (N arms, one raise); this
#: is a module whose raises and whose row's answer are in different files entirely.
#:
#: **127 -> 128 with [#326](https://github.com/aseeber/PyFiji/issues/326), and the other two do
#: not move at all** — a module arrives and neither refusal pin follows it.
#: `ij1/window_organizer.py` transcribes all 189 lines of `ij.plugin.WindowOrganizer` with no
#: `raise NotTranscribed` anywhere in it, because all four of the class's arms are built and the
#: three things it does not transcribe are each unreachable rather than refused:
#: `imp.setIJMenuBar`'s two readers are a macOS branch and a wait inside `show()`, and
#: `tileWindows`' plot guard tests for a class PyFiji does not have.
#:
#: **It is the third module in the package that declares menu rows and raises nothing**, not the
#: first — `ij1/zoom.py` and `ij1/writer.py` are the other two, and `plugins.py` has the property
#: without the rows. So the shape a class ticket leaving no residue makes here is *a module that
#: moves `MODULES` and nothing else*, and that shape has a precedent; what #326 adds is the first
#: time it arrives with the class's whole file transcribed rather than the reachable part of one.
#:
#: **128 -> 129, 137 -> 138 and 28 -> 29 with
#: [#308](https://github.com/aseeber/PyFiji/issues/308)** — one file (`ij1/printer.py`), one
#: raise, and all three pins moving by exactly one, which is the plainest entry this list has.
#: The `_refuse` two-liner a tenth time, and its two callers are the class's two arms.
#:
#: **The interesting half is a raise that is not here and is a row's answer.** `Page Setup...`
#: refuses twice — at `_refuse("setup")` when an image is open, which this pin counts, and in
#: `generic_dialog.arrange_grid` when none is, which it counted already for three other rows.
#: So the second arm of a row that *is* in `MENU_GAPS` costs this pin nothing, which is #302's
#: paragraph above arriving from the other side: there the row's own answer was in a file these
#: counts do not attribute it to, here it is in *two* files and only one of them is the class's.
#: **129 -> 130 with [#351](https://github.com/aseeber/PyFiji/issues/351)**, and the other two
#: pins hold: `ij1/edm.py` is the *fourth* module that declares menu rows and raises nothing,
#: after `zoom.py`, `writer.py` and #326's `window_organizer.py`. What it adds to that shape is
#: the reason the shape is available at all — the class's own guard is the four rows' whole
#: measured behaviour, and everything past the guard is arithmetic with no host in it. A module
#: can only move `MODULES` alone when what it transcribes needs nothing PyFiji lacks; three of
#: the four so far are window arrangement and one is a distance transform.
#: **130 -> 131 and 138 -> 140 with [#353](https://github.com/aseeber/PyFiji/issues/353)**,
#: and `WHOLE_BODY_REFUSALS` holds at 29 — one file (`ij1/binner.py`) with **two** raises in
#: it, neither of them a whole body. That combination is what the third pin is for: both
#: refusals sit mid-method, inside `shrink`'s z-arm and inside `_shrink`, so a caller reaches
#: each only after the method has already done work. `claim_audit.refusing_functions` sees
#: neither, and the row the file backs runs.
#:
#: Two raises against one built row is the shape a class earns when its own method has arms
#: nothing measured can enter: an inverting palette and a multi-channel hyperstack, neither on
#: either specimen. `docs/wayfinder/binner-rows.md` §5 is which.
#:
#: **131 -> 138, 140 -> 148 and 29 -> 36 with
#: [#321](https://github.com/aseeber/PyFiji/issues/321)**, the largest move all three pins have
#: made in one ticket — and the shape is a **submenu** ticket rather than a class one, which is
#: the first time this list has had one. Seven new modules for seven ij1 classes
#: (`java_properties`, `thread_lister`, `event_listener`, `benchmark`, `control_panel`,
#: `frame_commands`, `memory_monitor`), eight raises among them, and seven of the eight whole
#: bodies.
#:
#: **Seven of the eight raises are the `_refuse` two-liner** — one per module, the idiom's
#: eleventh through seventeenth uses — so seven of them are whole bodies by construction and
#: the third pin moves with the second. Where each module's *row* stops is a different
#: question and this pin cannot see it: `control_panel.load` refuses after four transcribed
#: statements and `benchmark.analyze_particles` after one, and both reach a `_refuse` whose
#: body is the raise alone.
#:
#: **The eighth raise is the one that is not a whole body, and it is a second class's
#: absence.** `benchmark.run` raises inline for the delegate arm at `Benchmark.java:36`, where
#: a 512x512 RGB current image is handed to `ij.plugin.filter.Benchmark` — a different class in
#: a different package, so it cannot share the row's sentence, and the raise therefore sits
#: mid-method behind the guard that reads the image. That is the same shape #353's two raises
#: had for the opposite reason: theirs were arms nothing measured could enter, this one is an
#: arm neither specimen takes.
#:
#: **138 -> 140 with [#358](https://github.com/aseeber/PyFiji/issues/358)**, and all three
#: pins move — two modules for one row, which is the widest ratio this list has and is the
#: whole shape of that ticket. `ij1/contrast_enhancer.py` is the row's class and
#: `ij1/image_statistics.py` is the class it reads seven fields off and computes none of
#: itself; five modules had already named the second one as an absence
#: (`analyzer.py:52`, `rank_filters.py:169`, `fft.py:85`, `byte_processor.py:143`,
#: `image_converter.py:287`) without any of them being able to build it.
#:
#: `REFUSING_DEFS` **148 -> 152 is a net of five arrivals and one departure**, and the
#: departure is the interesting half: `rank_filters.set_display_range` stopped refusing,
#: because the mechanism it named — `ContrastEnhancer.stretchHistogram(ip, 0.5)` — is what
#: #358 built. So this pin has a *downward* component for the first time in this list's
#: prose, which is why the net is +4 rather than +5 — and a departure is what makes the
#: three pins worth reading separately rather than as one growth curve. The five arrivals
#: are two `_refuse` two-liners (the eleventh and twelfth), `image_statistics.get_histogram`'s
#: unreachable fifth pixel type, and `_do_calculations`' two guards on a stack shape ij1's
#: one-argument constructor cannot produce.
#: **140 -> 141, 152 -> 154 and 38 -> 39 with
#: [#372](https://github.com/aseeber/PyFiji/issues/372)** — one module (`ij1/lut_loader.py`)
#: for **fourteen** rows, which is the widest ratio the other direction this list has: #358
#: was two modules for one row and this is one module for fourteen. Both are the same
#: measurement read two ways — what a module costs has nothing to do with how many rows it
#: answers, and a list of three counts is the only place that shows.
#:
#: The two raises are the shape #353's pair had — arms nothing measured can enter — and they
#: differ from each other in exactly the way this pin's third number is for. `_open_text_lut`
#: is a **whole body**: the method is the raise, because `ij.plugin.TextReader` is a class in
#: another file and there is nothing of it to transcribe here. The URL arm of
#: `_open_binary_lut` is **not**: it sits behind the `is_url` test at the top of a method that
#: goes on to read a file, so `claim_audit.refusing_functions` cannot see it and the second
#: count moves without the third.
#:
#: What no count here shows is that the *rows* are unaffected: `_open_text_lut` is reachable
#: only by a file over 768 bytes that does not start with `ICOL`, and the fourteenth row's
#: measured cell is a 224-byte file that enters no parse arm at all — `ij1/lut_loader.py`'s
#: docstring is the reading, and it is the sentence this pin is not allowed to make.
#: **154 -> 167 with [#365](https://github.com/aseeber/PyFiji/issues/365), and the third
#: number did not move — which is the clearest reading these three have produced.** That
#: ticket discharged all seven remaining `Image ▸ Type` rows, and the net +13 is
#: **+14 -1**: nine new `ImageConverter` methods and five new `StackConverter` ones each
#: raise once, and `Converter.convert` lost the two catch-all raises it used to answer
#: seven labels with (one def, so -1).
#:
#: `WHOLE_BODY_REFUSALS` held at 39 across all fourteen, and the reason is the whole finding
#: of that ticket: **every one of the fourteen opens with ij1's own type guard**
#: (`if (type!=COLOR_RGB) throw new IllegalArgumentException(...)`, or a slice-count test),
#: so none of them is a `def` that is an address. Five `Image ▸ Type` rows are *measured* to
#: do nothing but reach that guard — `command-effects.tsv:149` and `:151-154` record the same
#: *Supported Conversions* dialog on both of ADR 0014's specimens — so the raise below the
#: guard is on an arm no cell enters. A rise in the second count with the third held still is
#: what a class transcribed guard-first looks like, and it is the opposite of the shape #372
#: added (`_open_text_lut`, a whole body, which moved both).
#: **141 -> 144, 167 -> 172 and 39 held with
#: [#377](https://github.com/aseeber/PyFiji/issues/377)** — three modules for **two** rows,
#: which is 1.5 modules a row against #358's two-for-one and #372's one-for-fourteen: this
#: entry sits between them rather than beyond either.
#: The three are `ij1/resizer.py`, `ij1/roi_scaler.py` and `ij1/downsize_table.py`, and only
#: the first backs a row: the other two exist because `Resizer` calls into them
#: (`RoiScaler.scale` through `Overlay.scale`, `DownsizeTable` through
#: `FloatProcessor.downsize`), which is what "one submenu at one tier" costs when the class
#: at the top of it reaches two more.
#:
#: **`WHOLE_BODY_REFUSALS` held at 39 against five new raises**, and *that is the reading*:
#: every one of the five sits behind a test in a method that goes on to work — the `ShapeRoi`
#: intersection behind a bounds check, `resizeLinearly` and the bicubic gather behind two
#: method comparisons inside `resize`, and two of `roi_scaler.scale`'s subclass doors behind a
#: type test. Not one of them is a `def` that is an address, which is #365's shape (a class
#: transcribed guard-first) arriving in a class that is mostly arithmetic.
#:
#: **It was 40 for the length of one draft**, and the draft was wrong. `zScale` was a whole
#: body — the method was the raise — until `claim_audit` refused the sentence behind it and
#: every absence it named turned out to be transcribed already (`ij1/resizer.py`'s docstring
#: is the account). So this pin's third number went up and came back down inside one ticket,
#: and what moved it back is the only instrument in the tree that reads a refusal's *reason*
#: rather than counting the raise.
#: **144 -> 151, 172 -> 178 and 39 -> 43 with
#: [#331](https://github.com/aseeber/PyFiji/issues/331)** — seven modules for **seven** rows.
#: A ratio of exactly one, which #353's single file also had at 1:1 and which no entry here
#: has had at this size. The reading is the cheapest one available:
#: `File ▸ Import @ invariant` is a *submenu* ticket over seven different ij1 classes, where
#: #372's one-for-fourteen and #358's two-for-one were both single-class tickets.
#: ADR 0014:156-159 says that is what the invariant tier costs — *"the class is scattered and
#: the submenu is the only coherent unit"* — and this is the number it costs.
#:
#: **The second count is +7 -1 and the departure is the interesting half again.**
#: `lut_loader._open_text_lut` stopped refusing, because the class it named —
#: `ij.plugin.TextReader` — is what this ticket built, in the same commit. That is the second
#: downward component this pin has ever had (#358's `rank_filters.set_display_range` was the
#: first) and the first where the ticket that removed the refusal is the ticket that wrote the
#: thing it was waiting for. The seven arrivals are four `_refuse` two-liners, `xy_reader.run`
#: (two raises, one def), `list_virtual_stack.run` and `list_virtual_stack.open_url`.
#:
#: **The third count moves for the first time since #372, and by +5 -1** — #365 and #377 each
#: held it, for the reasons their own entries give. The five are the
#: four `_refuse` helpers — #363's shape, a `def` that is an address for a row whose whole
#: answer is one sentence — and `open_url`, a docstring and a raise. The one is
#: `_open_text_lut`, which is the whole-body refusal **#372 added** and whose ledger paragraph
#: above says why: *"the method is the raise, because ij.plugin.TextReader is a class in
#: another file and there is nothing of it to transcribe here."* There is now, so it is a
#: method again. A pin that rose for one ticket's reason and fell for the same reason one
#: ticket later is the clearest thing these three counts have said about what a *whole-body*
#: refusal actually records: not a stub, a forward reference.
#: **151 -> 152, 178 -> 180 and 43 held with
#: [#388](https://github.com/aseeber/PyFiji/issues/388)** — **one** module for three rows.
#: `ij.plugin.StackEditor` needed
#: `ij1/stack_editor.py` and nothing else: the four things it wanted outside itself were an
#: overload, a repair, a four-argument door and one `IJ` method, and all four landed in files
#: that already existed (`image_stack`, `image_plus`, `ij`). Read against #372's
#: one-for-fourteen, #377's three-for-two and #331's seven-for-seven — what decides the ratio is
#: not the row count but whether the class reaches a *class* PyFiji has no file for, and this
#: one reaches none.
#:
#: **The second count is +2 and neither of the two is a row's answer.**
#: `stack_editor.convert_stack_to_images` is the refusal `Stack to Images` reaches through
#: `NeedsMechanism`, so the row is answered by the registry and this `def` is the class door
#: beside it; `ij.IJ.select_window` is the **timeout arm** of a method that otherwise works,
#: and it belongs to `Image ▸ Put Behind [tab]` rather than to anything here. So a ticket that
#: discharged three rows added two raises, neither of them on a route its own rows take.
#:
#: **The third count held at 43 across both arrivals**, which is #377's reading again on a
#: different shape: `select_window`'s raise is the last statement of a body that has already
#: done its work, and `convert_stack_to_images` is a `def` that *is* an address — the shape
#: that usually moves this number — and did not move it, because
#: `claim_audit.refusing_functions` reads the sentence and not the shape.
#: **152 -> 158, 180 -> 186 and 43 -> 47 with
#: [#335](https://github.com/aseeber/PyFiji/issues/335)** — **six** modules for six rows, which
#: is the *submenu* unit's cost stated plainly: `Image ▸ Color`'s six remaining rows are six
#: ij1 classes, so there is no class to amortise a file over. #331's seven-for-seven is the
#: same arithmetic one row longer, and it is still the widest this pin has moved in a single
#: ticket.
#:
#: Read against #388's one-for-three, which is the other end of the same range: what decides the
#: ratio is whether the ticket's rows share a class, and ADR 0014:156-159 already says that a
#: submenu ticket exists precisely when they do not.
#:
#: **The second count is +6 net over +7 -1, and the departure is the interesting half for the
#: third time** (#358's and #372's are the other two). The seven arrivals are three `_refuse`
#: two-liners (`channels`, `color_picker`, `lut_viewer`), `channel_splitter.split`,
#: `channel_arranger.ChannelArranger.run`, `rgb_stack_converter.convert_to_rgb` and
#: `rgb_stack_converter.composite_to_rgb`. The one departure is
#: `stack_converter.StackConverter.convert_to_rgb`, which stopped refusing because the class
#: it named — `ij.plugin.RGBStackConverter` — is what this ticket transcribed: its composite
#: arm is a **call** now, and what comes back out of that call is the other module's refusal.
#: #372's `lut_loader._open_text_lut` is the precedent and this is its shape exactly, one
#: module over.
#:
#: **The third count is +4 with no departure**, which is the pair worth reading together. The
#: four are the three `_refuse` helpers and `composite_to_rgb` — #363's shape, a `def` that is
#: an address for a row's single sentence. Three of the seven arrivals are *not* whole-body
#: because they do work first: `split` returns three images on its 24-bit arm,
#: `ChannelArranger.run` answers two guards and computes its pattern string, and
#: `convert_to_rgb` refuses only the `win!=null` half of its fork. And the departure is not a
#: whole-body one either, which is why 43 loses nothing: `StackConverter.convert_to_rgb` had
#: always done its dimension arithmetic before reaching the arm that raised.
#: **158 -> 159, 186 -> 185 and 47 -> 48 with
#: [#370](https://github.com/aseeber/PyFiji/issues/370)** — **one** module for two rows in two
#: submenus, and the second count goes **down** while the first goes up — #303's entry above
#: is the only other one where `REFUSING_DEFS` fell, and there `MODULES` held.
#: `ij.plugin.HyperStackMaker` reaches no class PyFiji lacks a file
#: for: its `:45` is one call to `IJ.create_image_hyperstack`, built since #93, and its dialog
#: is `GenericDialog`'s.
#:
#: **The second count is +1 -2**, and both departures are the same retirement seen from two
#: sides. The arrival is `hyper_stack_maker.label_hyperstack`. The two departures are
#: `IJ.create_image_hyperstack`'s inline `label` raise — which is now a **call** to that
#: arrival, ij1's own `HyperStackMaker.labelHyperstack(imp)` at `IJ.java:2351` — and
#: `commands.Commands.new`'s Alt arm, which named this class's dialog as the one thing
#: missing and now runs it. So one refusal moved into the class that owns it and one stopped
#: existing. #372's `_open_text_lut` and #335's `StackConverter.convert_to_rgb` are the
#: precedents for the second kind; the *first* kind is new, because no earlier ticket had a
#: refusal sitting in a file other than the class's own.
#:
#: **The third count is +1 and it is the arrival**: `label_hyperstack` is a `def` that is an
#: address — #363's shape — and the two departures were never whole-body, the Alt arm having
#: tested `IJ.altKeyDown()` first and the `label` raise having built the whole hyperstack
#: before it. So the net -1 on the second count leaves the third +1, which is the arithmetic
#: this pin exists to make visible rather than a coincidence of signs.
#: **159 -> 162, 185 -> 189 and 48 -> 52 with
#: [#340](https://github.com/aseeber/PyFiji/issues/340)** — three modules for four rows, and
#: the second and third counts move by the **same** four. Five earlier entries here move those
#: two together — the ones at `123 -> 126`, `122 -> 123`, `121 -> 122`, `119 -> 121` and
#: `128 -> 129` — and every one of them moves them by **one**, so this is the largest move
#: those two counts have made in step. It is not a new shape; it is four defs of it at once.
#:
#: The four arrivals are `batch_measure._refuse`, `batch_converter._refuse`,
#: `batch_converter._refuse_conversion` and `batch_processor._refuse`, and every one of them
#: is a `def` that is an address — #363's shape. That is why the two counts move together:
#: `Process ▸ Batch`'s three classes each stop at a *single* point, so none of them contributes
#: the branch refusal this walk needs its own predicate for. `ij.plugin.BatchMeasure` refuses
#: at `run`'s first statement, and the other two refuse inside the method that builds their
#: dialog, which is the second statement of the method above it in both.
#:
#: **`batch_converter._refuse_conversion` is the one of the four that no row reaches**, and it
#: is counted anyway because it is a raise in the body: it is the conversion loop's own gap
#: (`IJ.saveAs`), declared outside `MENU_GAPS` so it costs the mechanism queue no vocabulary.
#: `channel_arranger.PANEL_ABSENT`'s rule, one file over and with a raiser behind it.
#: **162 -> 165, 189 -> 194 and 52 -> 53 with
#: [#314](https://github.com/aseeber/PyFiji/issues/314)** — three modules for four rows, and
#: the entry above it is the one to read this against: there three modules bought four rows
#: and the second and third counts moved by the same four, and here three modules buy four
#: rows and the two counts move by **five and one**. Same ticket size, same module count,
#: opposite arithmetic — which is what these three pins exist to make visible.
#:
#: The five arrivals are `roi_enlarger.enlarge`, `roi_enlarger.enlarge255`,
#: `specify_roi.SpecifyROI.dialog_item_changed`, `straightener.Straightener.run` and
#: `generic_dialog.GenericDialog.add_to_same_row`. Four of the five are **branch** refusals —
#: the shape this walk needs its own predicate for — because every one of these rows does
#: real work before it stops: the two enlargers dispatch a rectangle or an oval to eight
#: lines of arithmetic and refuse only the distance-map routes below them,
#: `dialog_item_changed` reads nine widgets and refuses only the live-event half, and
#: `Straightener.run` answers its type guard and refuses only what is past it.
#:
#: **The fifth is the whole-body one and it is not in a row's module at all.**
#: `add_to_same_row` is a `def` that is an address — #363's shape — and it lives in
#: `ij1/generic_dialog.py`, which backs no row. #370's entry above is the pair to read it
#: against and the two go opposite ways: there a refusal moved **out** of `ij1/ij.py` and
#: into the class that owns it, and here one lands in a shared module a row only reaches
#: through a call. `Edit ▸ Selection ▸ Enlarge...` is the row, `roi_enlarger.MENU_GAPS` is
#: where it says so, and the sentence they share is `GenericDialog.SAME_ROW_ABSENT`.
#: **165 -> 166, 194 -> 195 and 53 held with
#: [#391](https://github.com/aseeber/PyFiji/issues/391)** — one module for two rows, one
#: branch refusal, and the third pin unmoved. The single arrival is
#: `stack_reverser.StackReverser.flip_stack`, and it is a **branch** refusal of the shape the
#: entry above describes: the method reverses the whole stack and hands it back before it
#: reaches the composite arm it refuses, so a reader taking the raise for the method's answer
#: would have the row exactly backwards.
#:
#: **What this entry adds to the two above it is a ratio neither had.** #314 bought four rows
#: with three modules and five arriving refusals; #370 bought two with one module and a net
#: **-1**, one refusal having moved into the class that owns it and one having stopped
#: existing. This buys two with one and a net +1 — and the refusal is on an arm
#: *no image PyFiji can construct today reaches*,
#: `flipStack:38`'s `isComposite()`, which `run`'s own hyperstack guard one method up already
#: turns away for every composite but a single-channel one. So the second pin can rise for a
#: branch nothing can currently walk into, which is worth knowing before reading a rise in it
#: as coverage lost. `stack_reverser.COMPOSITE_SETUP_ABSENT` is where the eight-call-site
#: argument for that is written down.
#: **166 -> 170, 195 -> 197 and 53 -> 54 with
#: [#316](https://github.com/aseeber/PyFiji/issues/316)** — and it is the first entry here
#: where the module count moves by **four**, because the ticket is a submenu rather than a
#: class: four rows, four ij1 classes, four files. Every entry above it bought rows with one
#: to three modules.
#:
#: The two arriving refusals are one of each kind and they are the ticket's own finding:
#: `line_width_adjuster._refuse` is a **whole-body** refusal — the third pin's only movement
#: — and `color_thresholder.ColorThresholder.run` is a **branch** one, which is the shape
#: this walk needs its own predicate for. Both classes are `ij.plugin.frame.PlugInFrame`
#: subclasses whose constructor is the command, so a reading of the superclass would have
#: made both whole-body. What separates them is two statements of ij1:
#: `ColorThresholder.java:96-98` turns a non-RGB image away with an `IJ.error` **above** the
#: frame it never builds, and `LineWidthAdjuster.java:35` is already
#: `WindowManager.addWindow(this)`. `docs/wayfinder/adjust-rows.md` §1.
#:
#: **So a rise in the second pin can mean the opposite of what the entry above it meant.**
#: #391's arrival was a branch nothing in the tree can walk into; this one's is a branch
#: **every RGB image reaches**, and it is the row's own subject. The pin cannot tell those
#: apart and neither can any count — the distance from a user is authored, in the module and
#: in the ticket, and this sentence is the second consecutive entry to have to say so.
#: **170 -> 174, 197 -> 204 and 54 -> 55 with
#: [#301](https://github.com/aseeber/PyFiji/issues/301)** — four rows, four ij1 classes, four
#: files, which is the entry above it exactly: a submenu ticket buys its rows one module
#: each. What is new is the **second pin moving by seven**, its largest step, on a ticket
#: that landed no working row at all — and the third moving by one against it.
#:
#: The arithmetic is worth writing out, because a reader who takes a rise in the second pin
#: for coverage lost would read this as the worst entry here and it is the opposite. The
#: seven are six branch refusals and one whole-body:
#:
#:     branch      scale_dialog.seed_from_roi                     the Line arm, :40-42
#:     branch      scale_dialog.ScaleDialog.run                   at addPanel, :71
#:     branch      calibrator.Calibrator.run                      below showDialog, :57-66
#:     branch      particle_analyzer.ParticleAnalyzer.show_dialog at addCheckboxGroup, :360
#:     branch      particle_analyzer.ParticleAnalyzer.run         below the slice guard, :282
#:     branch      distribution.Distribution.run_table            at HistogramWindow, :117
#:     whole-body  generic_dialog.GenericDialog.add_text_areas
#:
#: **Four of the six branch refusals are the *last statement of a method that did real work
#: first*, and that shape is why the two pins moved by seven and one.** `refusing_functions`
#: sees a `def` whose body is a docstring and a raise; every one of these four reads a
#: dialog's worth of state, computes it with ij1's own rules and stops on the widget it
#: cannot place, so the raise is the tail of a method rather than the whole of it. A reader
#: taking any of them for a stub would have the module exactly backwards — `pending` on each
#: class is where the computed state is left, on purpose.
#:
#: The one whole-body arrival is `add_to_same_row`'s sibling in the same shared module:
#: `ij1/generic_dialog.py` backs no row and now holds two refusals, one per widget kind this
#: dialog cannot place, and #314's entry above is where that arrangement is argued.
#:
#: **Three `_refuse` helpers were in the first draft of this ticket and all three are gone**,
#: which is the entry's one methodological finding. `batch_converter._refuse`'s contract is
#: real — a `MENU_GAPS` row hands its sentence to `NeedsMechanism` and the helper keeps the
#: class door saying the same one — but the indirection costs a `def` its raise, and
#: `tools/mechanism_reach.py`'s `sealed` walk asks whether PyFiji has *built* a method. With
#: the helper, `ScaleDialog.run` had no `raise NotTranscribed` in its body, read as built,
#: and that tool's `second-reading:` clause fired on the one row of the four it could see the
#: disagreement for. So the two instruments disagree about what a helper costs, and the
#: cheapest way to satisfy both is to raise where the statement is. `ij1/scale_dialog.py:71`
#: carries the account.
#:
#: **Four of the six are the row's own stopping point**, so a click reaches them and gets the
#: refusal the mechanism queue already promises; the other two sit below a dialog that
#: refuses first, and `seed_from_roi`'s needs a line selection where ADR 0014 sets a
#: rectangle. Where #316's arrival was a branch every RGB image reaches, this ticket adds no
#: arm a user can walk into that the queue does not already list. The pin cannot tell those
#: apart and the distance is authored.
#: **174 -> 176, 204 -> 208 and 55 -> 57 with
#: [#317](https://github.com/aseeber/PyFiji/issues/317)** — three rows, two ij1 classes, two
#: modules, and the second pin moving by **four defs over five raises**, which is the first
#: entry here where those two numbers differ:
#:
#:     whole-body  hyper_stack_converter.HyperStackConverter.convert_stack_to_hs
#:     whole-body  hyper_stack_converter.HyperStackConverter.new_hyper_stack
#:     branch      hyper_stack_converter.HyperStackConverter.convert_hs_to_stack   :311
#:     branch      hyper_stack_reducer.HyperStackReducer.run     :67 and :70, two of them
#:
#: `run` holds two raises on two different arms and counts once, which is what the pin
#: measures — a `def` that can refuse, not a refusal. Worth naming because the entry above
#: spends a paragraph on the six/seven split between branch and whole-body refusals and a
#: reader could take the def count for a raise count.
#:
#: **And the third row of this ticket adds no `def` at all**, which is the entry's finding.
#: `Reduce Dimensionality...` is a `MENU_GAPS` row whose class is transcribed **whole** —
#: `run`, `reduce`, `show_dialog`, `dialog_item_changed`, `get_new_dimensions`, every
#: statement — and what refuses it is `generic_dialog.arrange_grid`, a raise that was already
#: here and already counted. So a row left the backlog, the mechanism queue gained a row, and
#: the second pin did not move for it. The two pins above have spent three consecutive entries
#: saying that a rise cannot be read as coverage lost; this is the other direction, and it is
#: the sharper half: **coverage can be gained with no movement in either.**
#: **176 -> 179, 208 -> 211 and 57 -> 60 with
#: [#329](https://github.com/aseeber/PyFiji/issues/329)** — and this is the first entry here
#: where all three move by the **same** number, which is what three rows look like when each
#: is a `ij.plugin.frame.PlugInFrame` whose whole class is below `super(title)`:
#:
#:     whole-body  fitter.Fitter.run              :42
#:     whole-body  roi_manager.RoiManager.run     :88
#:     whole-body  sync_windows.SyncWindows.run   :92
#:
#: One module, one `def`, one raise, one row, three times over. The entry above spends a
#: paragraph on coverage being gained with no movement in either pin; this is the degenerate
#: opposite — the pins move by exactly the module count, and the reason is that **not one
#: statement of 4,523 lines of Java is transcribed**. A reader should take nothing about
#: coverage from a rise of three here.
#:
#: **And none of the three has a `_refuse` helper**, where `ij1/memory_monitor.py`,
#: `ij1/line_width_adjuster.py`, `ij1/profiler.py` and `ij1/thread_lister.py` do. That is
#: [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied: this pin counts a
#: `def` that can refuse, and a `run` that only *calls* one is a `def`
#: `claim_audit.refusing_functions` reads as a transcription — so the older four contribute
#: their helper to the count and their `run` to the transcribed set, and these three do not.
#: **179 -> 180 and 211 -> 212 with
#: [#393](https://github.com/aseeber/PyFiji/issues/393), and `WHOLE_BODY_REFUSALS` holds at
#: 60** — one module, one `def` that can refuse, and 265 lines of Java transcribed around it:
#:
#:     branch      substack_maker.SubstackMaker.run   :38
#:
#: The entry above is the degenerate case where all three pins move by the module count
#: because nothing is transcribed; this is the other end of the same axis. `run` is six
#: statements past its raise and every other method of the class — `run_image`,
#: `make_substack`, `show_dialog`, `stack_list`, `stack_range` — is transcribed whole, so the
#: second pin moves by one and the third cannot move at all. Two entries, two rows apiece,
#: and the pins say the same thing about both.
#:
#: **And the two arms this module refuses on are not both counted, because only one is its
#: own raise.** `run:38` hands every hyperstack and every composite to
#: `ij.plugin.SubHyperstackMaker` and is the `branch` above; the **windowed** arm stops in
#: `generic_dialog.layout` on `ij.gui.MultiLineLabel`, a raise that was already here and
#: already counted — `ij.plugin.ZProjector` and `ij.plugin.LutApplier` are its two existing
#: customers and this class is the third. So a reader counting refused arms off this pin
#: would read two rows as having one, which is the same shape as #317's *coverage gained with
#: no movement* read from the refusing side.
#: **180 -> 182, 212 -> 215 and 60 -> 62 with
#: [#320](https://github.com/aseeber/PyFiji/issues/320)**, and the three pins move by three
#: different amounts over three rows of one submenu, which no earlier entry has done:
#:
#:     whole body  recorder.Recorder.run                   :50
#:     whole body  macro_runner.Macro_Runner.run           :34-39
#:     branch      macro_installer.show_dialog             :391-393
#:
#: Two new modules and **two** whole-body refusals, so `MODULES` and `WHOLE_BODY_REFUSALS`
#: move together — the #393 entry above is where one module moved all three and the entry
#: above that is where a module moved them by its own count. The third arrival is in a module
#: that was already here and gains **no** whole-body refusal: `ij1/macro_installer.py`'s row
#: runs, and its one raise is the bad-extension arm of the file dialog.
#:
#: **That third one is why this ticket is worth reading off these pins rather than off the
#: backlog.** `REFUSING_DEFS` rose by three and the number of *rows* that refuse rose by two,
#: because the module whose row now runs contributed a refusing `def` all the same. A reader
#: taking this pin for a count of refused rows would have read the ticket as answering one row
#: fewer than it did — the same direction of error `#393`'s entry records from the other side,
#: where two rows shared one raise.
#: **182 -> 185, 215 -> 214 and 62 -> 61 with
#: [#406](https://github.com/aseeber/PyFiji/issues/406)**, and it is the first entry in this
#: block where the second and third pins move **down**:
#:
#:     gone        line_width_adjuster._refuse             (the whole module's only raise)
#:
#: Three new modules — `ij1/line.py`, `ui/plug_in_frame.py`, `ui/line_width_adjuster.py` —
#: and none of them refuses anything, which is what a *mechanism* ticket looks like from here:
#: it adds files that let other files stop refusing. `Image ▸ Adjust ▸ Line Width... ` runs,
#: so its module's one raiser goes, and because that raiser was a whole-body helper both of
#: the refusal pins fall by exactly one.
#:
#: **The helper is why the two fell together, and #301's ruling is why it existed to fall.**
#: That ticket deleted three `_refuse` helpers on the ground that `barrier` asks whether a
#: `def` can reach a raise in PyFiji's own call graph, so an indirection makes a transcribed
#: `run` look built; this module kept its helper because its `run` *was* the refusal. Both
#: readings are consistent and the pins record the difference: a module whose row refuses
#: through a helper contributes two `def`s to `REFUSING_DEFS` if the helper is called from a
#: transcribed body and one if it is the body, and this was the second case.
#:
#: **Every other module that names this mechanism still refuses**, which is the honest reading
#: of a fall of one against a mechanism queue that fell from 25 labels to 24. A reader taking
#: `REFUSING_DEFS` for progress against `a non-image top-level window` would have read this
#: ticket as 1/25 of it; what it actually did is build the superclass all 25 stop at, which
#: these pins have no way to show at all.
#: **185 -> 188, 214 -> 216 and 61 unchanged with
#: [#412](https://github.com/aseeber/PyFiji/issues/412)**, and the third pin holding still is
#: the entry worth reading:
#:
#:     new         ij1/binary.py, ij1/binary_processor.py, ij1/flood_filler.py
#:     new raises  byte_processor.filter_, byte_processor.filter_edge
#:
#: Three modules and nine rows, and **neither of the two new raises is a row's refusal**.
#: Both are `_UNREAD_ARMS`: `ByteProcessor.filter`'s switch has seven cases, this ticket read
#: the two binary ones, and the other five back `Process ▸ Smooth`, `Sharpen` and `Find
#: Edges` — separate backlog rows whose references nobody has taken. So a transcription that
#: computed them here would be building three other tickets' answers out of this one's
#: evidence.
#:
#: `WHOLE_BODY_REFUSALS` does not move because neither raise is a whole body: both sit behind
#: an `if` at the top of a function that goes on to do the work for the arms it *did* read.
#: That is the shape #301's ruling asks for — the refusal is *in* the transcribed body rather
#: than behind a `_refuse` helper that would make the body look built — and this is the first
#: entry where the two refusal pins therefore part company in the *upward* direction, where
#: #406's entry above records them falling together.
#: **188 -> 189, 216 -> 220 and 61 -> 62 with
#: [#356](https://github.com/aseeber/PyFiji/issues/356)**, and this is the entry where one
#: module moves all three and **not one of its four raises is either of its two rows'**:
#:
#:     new         ij1/compiler.py
#:     new raises  Compiler.edit, Compiler.compile_and_run, Compiler.run_plugin,
#:                 Compiler.get_class_path
#:
#: Both rows of `ij.plugin.Compiler` refuse through `MENU_GAPS`, so a click reaches
#: `executer.NeedsMechanism` and never this module at all -- `Compiler.edit`'s raise is below a
#: file chooser that the measured cell *cancelled*, and the other three are below
#: `compileAndRun`, whose row the scope floor drops because the install answers it from
#: `sc.fiji.compat`. So four `def`s joined `REFUSING_DEFS` for a ticket whose rows are answered
#: somewhere else entirely.
#:
#: Read against #412's entry above, the pair says what these pins can and cannot see from
#: opposite sides: there, two raises arrived that were `_UNREAD_ARMS` of *other* tickets' rows;
#: here, four arrived that are arms of a class whose own rows are refused one layer up. Neither
#: count is a count of refused rows, and this is the clearest instance of that the block has --
#: `REFUSING_DEFS` rose by four while the number of rows refusing rose by two.
#:
#: `WHOLE_BODY_REFUSALS` moves by exactly one, and the one is `get_class_path`: its body *is*
#: the raise, where `edit` and `compile_and_run` refuse after doing the part of the work
#: PyFiji can (the chooser, the extension gate, the `.class` test) and `run_plugin` refuses
#: after ij1's five-character truncation. That is #301's ruling working as written.
#: **189 -> 191, 220 -> 224 and 62 -> 64 with
#: [#319](https://github.com/aseeber/PyFiji/issues/319)**, two modules for two rows of one
#: submenu, and the four raises split two and two across a boundary the previous three entries
#: could not draw:
#:
#:     new         ij1/image_properties.py, ij1/image_info.py
#:     new raises  image_properties.split, image_properties.apply_properties,
#:                 ImageProperties.text_value_changed, image_info._refuse
#:
#: **Neither row's refusal is any of the four.** `Image > Properties...` stops on the seventh
#: call of its dialog, and the raise comes out of `generic_dialog.add_to_same_row` — a `def` in
#: a module this ticket did not touch — while `Image > Show Info...` stops at `image_info._refuse`,
#: which *is* one of the four. So one row of the two is refused by a raise this entry counts and
#: the other by one it does not, on the same commit. #356's entry above has four raises and
#: **no** row refused by any of them; #412's has two that belong to other tickets' rows. Three
#: consecutive entries, three different relations between a raise and a row, and the reading
#: they converge on is the one #356 stated: neither count is a count of refused rows.
#:
#: The other three raises are the two arms of `ImageProperties` that a click cannot reach —
#: `apply_properties`' *Global* checkbox (`:197`) and `text_value_changed`'s whole body, which
#: is unreachable because `generic_dialog.notify_listeners` has no caller in `ui/` — and
#: `split`'s newline delimiter, a `Tools.split` overload with no caller in either module. Every
#: one of the three is an arm named rather than guessed at, which is what `REFUSING_DEFS`
#: counts and why it rises faster than the row count does.
#:
#: `WHOLE_BODY_REFUSALS` moves by two, `image_info._refuse` and
#: `ImageProperties.text_value_changed`, and the pair is worth reading together: a `_refuse`
#: helper is a whole-body raise **on purpose** (`profiler._refuse`'s contract — one raiser
#: so the class door and the row door cannot drift), and `text_value_changed` is one because
#: there is genuinely nothing above the raise, its arithmetic having been lifted out into two
#: module-level functions a test can grade. Both are the shape `ij1/scale_dialog.py` warns
#: about — `mechanism_reach`'s `sealed` walk reads a `def` with no raise in it as built — and
#: neither is that case, because the row each belongs to refuses elsewhere.
#: **191 -> 192, 224 -> 225 and 64 -> 65 with
#: [#380](https://github.com/aseeber/PyFiji/issues/380)**, and it is the **smallest** delta this
#: block has recorded for a ticket that discharged rows -- one module, one raise, three rows:
#:
#:     new         ij1/screen_grabber.py
#:     new raises  screen_grabber._refuse
#:
#: Read against the four entries above, this is the fourth distinct relation between a raise and
#: a row and the only one where the arithmetic runs the other way. #356 moved `REFUSING_DEFS` by
#: four for two rows and #319 by four for two; here **one** raise answers **three** rows, because
#: all three arms of `ij.plugin.ScreenGrabber` reach the same absent thing and the module uses the
#: single-raiser idiom (`printer._refuse`'s contract). So the block now holds an entry where the
#: count rises slower than the row count as well as ones where it rises faster, and #356's reading
#: -- *neither count is a count of refused rows* -- is bounded from both sides rather than one.
#:
#: `WHOLE_BODY_REFUSALS` moves by one and it is `_refuse` itself, which is the deliberate case
#: #319's entry above describes. `ScreenGrabber.capture_screen` is also a whole-body refusal in
#: the ordinary English sense -- its only statement is the call -- and this pin does **not** see
#: it, because `claim_audit.refusing_functions` reads a `raise` and a call to a raiser is not
#: one. That is the `ij1/scale_dialog.py` hazard arriving in the one place it is harmless:
#: `mechanism_reach`'s `sealed` walk would read `capture_screen` as built, and the row it backs
#: refuses one frame up through `executer.NeedsMechanism` before any of this module runs.
#:
#: **[#352](https://github.com/aseeber/PyFiji/issues/352) moves `MODULES` by four (192 -> 196 on top of #380's) and the
#: other two by one each (225 -> 226, 65 -> 66), which is the widest that gap has been.** The four modules are
#: `fht.py` (the Fast Hartley Transform), `fft_math.py` and `fft_custom_filter.py` (the
#: ticket's two rows), and `fft_filter.py` — which is a **partial** transcription of
#: `ij.plugin.filter.FFTFilter` holding `tileMirror` alone, because `FFTCustomFilter.newFHT`
#: calls it and `Bandpass Filter...` is #414's row. So a fourth module arrives that answers no
#: click, declares no row, and cannot change any row's bucket by existing.
#:
#: `REFUSING_DEFS` rises by exactly one and `WHOLE_BODY_REFUSALS` by the same one, and the
#: relation between them and the four modules is the reading. Three of the four have **no**
#: raise in them at all: `fht.py` is 662 lines of arithmetic with no absent collaborator,
#: `fft_math.py` transcribes its class whole, and `fft_filter.py`'s one method needs nothing
#: PyFiji lacks. The single new refusal is `fft_custom_filter._refuse`, the one-raiser helper
#: for an RGB image's brightness plane — a whole-body raise on purpose
#: (`profiler._refuse`'s contract), which is why both counts move by one together.
#:
#: **And `fft.py`'s own refusals net to zero across the same commit**, which is worth naming
#: because it would otherwise look like an omission: that module lost `NOT_TRANSCRIBED
#: ["forward"]` when `Process > FFT > FFT` was built and gained `["rgb"]` and `["reuse"]` for
#: two arms the built row makes reachable, all through the `_refuse` helper it already had.
#: Sentences moved; no `def` did. Four consecutive entries have now said in four ways that
#: neither count is a count of refused rows, and this is the first to say it about a module
#: whose refusal *sentences* changed while its raising `def`s did not.
#: **[#333](https://github.com/aseeber/PyFiji/issues/333) moves all three by two, which is the
#: first entry in this ledger where they move in lockstep.** `ij1/stack_writer.py` and
#: `ij1/text_writer.py` are `File ▸ Save As`'s two invariant rows, and each is a module whose
#: only raising `def` is the `_refuse` one-raiser `profiler._refuse`'s contract asks for —
#: so two modules bring exactly two refusing defs and both of those are whole-body.
#:
#: Four entries above say *neither count is a count of refused rows*, and this one says the
#: complement rather than contradicting it: the three counts agree **only** when a module is
#: nothing but its refusal. `stack_writer.default_directory`, `StackWriter.run` and
#: `TextWriter.save_text` are three more functions that stop a caller dead and **none** of them
#: is in either pin, because each one *calls* `_refuse` rather than raising — the same reading
#: #380's entry above took on `ScreenGrabber.capture_screen`, now with three specimens instead
#: of one. So the lockstep is a property of how these two modules are written and not a
#: relation between the quantities.
#:
#: **[#336](https://github.com/aseeber/PyFiji/issues/336) moves `MODULES` by two and the other
#: two by two and one, which is the entry directly after the lockstep one and breaks it in the
#: smallest possible way.**
#:
#:     new         ij1/stack_inserter.py, ij1/stack_maker.py
#:     new raises  stack_inserter._refuse, ImagePlus.get_string_property
#:
#: `Image ▸ Stacks ▸ Tools `'s two invariant rows, and **only one of the two modules refuses at
#: all**: `stack_maker.py` transcribes `ij.plugin.StackMaker` whole, because the arm both
#: reference specimens took is `IJ.error` and this port has it. So the second new raise is not
#: in either new module — it is `ImagePlus.get_string_property`'s DICOM arm, a member of a
#: *third* class that `StackMaker.info` needed, and it is a raise inside a branch of a built
#: method rather than a `_refuse` helper. That is why `WHOLE_BODY_REFUSALS` moves by one where
#: `REFUSING_DEFS` moves by two.
#:
#: Five entries above say *neither count is a count of refused rows*; this is the first to say
#: that neither is a count of refused **modules** either. Two modules, one refusing row, one
#: running row, and a raise that belongs to neither of them.
#:
#: **[#337](https://github.com/aseeber/PyFiji/issues/337) moves `MODULES` by one and the other
#: two by nothing, and it is the first entry where a module arrives carrying a *whole* ij1
#: class and no `raise` of any kind.**
#:
#:     new         ij1/images_to_stack.py
#:     new raises  none
#:
#: `ij.plugin.ImagesToStack` is 295 lines and all of them are transcribed: the count guard,
#: the dialog, `convert`, `findMinMaxSize`, `exclude`, the static `run(ImagePlus[])` door and
#: `Colors.decode`, which `:111` needs and which is built on `roi_defaults_dialog.get_color`
#: rather than respelled. The three lines it does not transcribe are the macro Recorder's, and
#: a guarded Recorder branch is named in prose rather than refused — `ij1/duplicator.py`'s
#: standing ruling, which is why this module has no `_refuse` helper to count.
#:
#: #326's entry above is the nearest precedent and the difference is worth keeping: that one
#: was a module with no refusal because all four of its arms were built and its three
#: absences were *unreachable*. This one is a module with no refusal because the class's
#: dependencies were already here — six `image_processor` functions, `image_stack`, the
#: `GenericDialog` widgets and one function of another row's module. So `MODULES` moving alone
#: has two different causes now, and neither of them is *"the module is small"*.
#:
#: **[#334](https://github.com/aseeber/PyFiji/issues/334) moves all three by one (201 -> 202, 230 -> 231, 69 -> 70 on top of #337's), which is the
#: second lockstep entry and has #333's reason** — `ij1/next_image_opener.py` is `File ▸ Open
#: Next`, one module whose only raising `def` is the `_refuse` one-raiser, and a one-raiser is
#: whole-body by construction.
#:
#: What is new is the other half of the same commit, and it is the reading these three pins
#: have not had yet: **the ticket added five transcribed functions to two existing modules and
#: not one of the counts can see them.** `folder_opener` gained `sort`, `already_sorted`,
#: `compare_to` and `_sort_range` — `ij.util.StringSorter`'s quicksort, which `getNext:122`
#: needs — and `ij.py` gained `open_image`, the `IJ.openImage(String)` door this port had never
#: built. None of the five raises, so all five are invisible here.
#:
#: So the ledger's running claim is now two-sided. Six entries say these counts do not measure
#: what is *refused*; this one says they do not measure what is *built* either. They measure
#: one shape — a `def` whose body raises — and a ticket that closes a gap by building the thing
#: moves them exactly as far as a ticket that closes nothing.
#:
#: **202 -> 204, 231 -> 235 and 70 -> 72 (on top of the five landings since this branch's base) with
#: [#315](https://github.com/aseeber/PyFiji/issues/315)**, two modules and four raises for two
#: rows:
#:
#:     new         ij1/about_box.py, ij1/imagej_updater.py
#:     new raises  about_box._refuse, about_box.run,
#:                 imagej_updater._refuse, imagej_updater.run
#:
#: Both modules use the single-raiser idiom, so the two `_refuse` helpers are the deliberate
#: whole-body pair and are the whole of the `WHOLE_BODY_REFUSALS` move. **The two `run`s are
#: the entry worth reading, because neither is its row's refusal.** Each raises for a statement
#: *below* where its row stops: `about_box.run` for the window the row never reaches, and
#: `imagej_updater.run` for the arm `executer.NO_FAITHFUL_FORM` rules. Nothing reaches either
#: today. They exist so that the day the absence above them is filled the function reports the
#: next one instead of falling off the end and returning `None`.
#:
#: That is a fifth relation between a raise and a row, and it is the one that most clearly
#: breaks the arithmetic: a raise here can belong to no row at all. #356's reading -- *neither
#: count is a count of refused rows* -- was bounded from both sides by #380's entry above; this
#: one says the lower bound is zero.
#:
#: Both names in the pair above moved at
#: [#529](https://github.com/aseeber/PyFiji/issues/529) and they moved differently, which is
#: worth a strike rather than a deletion. ~~`imagej_updater._refuse`~~ is **gone**: the row was
#: paid, and because the module used `profiler._refuse`'s one-raiser idiom the whole
#: helper went with it (see this file's foot). ~~`imagej_updater.run`~~ is **renamed, not
#: gone**: it is `ImageJ_Updater.run` now, a method of a class, because `executer.register`
#: wants a factory it can call -- and the raise it carries is still the one this paragraph
#: describes, below the `arg.equals("menus")` fork, still reached by nothing. So the fifth
#: relation stands with one of its two examples respelled, `about_box` keeps the other
#: unchanged, and `REFUSING_DEFS` falls by one rather than by two because `update_menus`
#: *called* `_refuse` and a call to a raiser was never in this count.
#:
#: **Two refusals of this ticket are invisible to all three counts, and each for a different
#: reason already recorded here.** `about_box.text_roi_bounds` refuses on the unmeasured font
#: size and is not in `REFUSING_DEFS`, because it *calls* `_refuse` and a call to a raiser is
#: not a raise -- the #380 entry above says the same of `ScreenGrabber.capture_screen`.
#: `about_box.about_resource` raises `NoAboutResource`, a module-local subclass in
#: `text_roi.NotTranscribed`'s and `roi_decoder.NotTranscribed`'s idiom, and this predicate
#: matches the base class's *name*. So the row that these counts see least of is the one whose
#: refusal is best measured, which is worth knowing before reading a delta here as coverage.
#: **204 -> 205 with [#433](https://github.com/aseeber/PyFiji/issues/433), and the other two
#: hold** — one module, **nine rows**, and not a single `raise NotTranscribed` anywhere in
#: it:
#:
#:     new         ij1/shadows.py
#:     new raises  none
#:
#: The second module in a row to arrive with no refusal at all (#337's `images_to_stack.py`
#: was the first), and the first to do it while answering nine rows rather than one. That is
#: worth a line because the arithmetic invites the opposite reading: nine rows of a class
#: nobody had built ought to arrive carrying gaps, and these do not, because
#: `ij.plugin.filter.Shadows` is ninety-nine lines of which eight methods are two statements
#: each and the whole of the difficulty is one level down.
#:
#: **Where the work went is invisible to all three counts.** The ticket's real cost was
#: `convolve3x3` in four existing modules — `byte_processor`, `short_processor`,
#: `float_processor`, `color_processor` — plus `image_processor.neighbourhood_3x3` and its
#: type dispatcher, `float_processor.java_int_div`, and `ImagePlus.update_and_draw`. **Eight
#: new functions across six files that already existed**, none of them a module and none of
#: them a raise, so `MODULES` moves by one and the two refusal pins by zero for a landing
#: that added more transcribed arithmetic than most tickets that move all three. A **sixth**
#: relation between a raise and a row, in the #315 entry's terms: a ticket can be nearly all
#: transcription and show up here as a single increment.
#: **205 -> 206 and 235 -> 239 with [#427](https://github.com/aseeber/PyFiji/issues/427)**,
#: and it is the **first landing here where the module that answers the rows carries none of
#: the new refusals**:
#:
#:     new         ij1/filters.py                     -- six rows, no raise anywhere in it
#:     new raises  short_processor.filter_            -- filter3x3 has three cases, not seven
#:                 float_processor.filter_            -- the same three
#:                 color_processor.filter_rgb         -- ten of twelve RGB arms unread
#:                 color_processor.filter_            -- ij1's else is a filter; PyFiji's is
#:                                                       a refusal
#:
#: So `MODULES` and `REFUSING_DEFS` move together for the first time in three landings, and
#: they move for **different files**. The third module in a row to arrive with no refusal at
#: all — after #337's `images_to_stack.py` and #433's `shadows.py` — and the first whose
#: ticket nevertheless added four, every one of them in a processor module that already
#: existed.
#:
#: That is a **seventh** relation between a raise and a row, in the #315 entry's terms, and
#: it is the mirror of the sixth: #433 was nearly all transcription and showed up as a single
#: increment here, and this one is nearly all transcription too and shows up as an increment
#: *plus four raises about arms no row of the ticket reaches*. `color_processor.filter_`'s is
#: the sharpest — ij1 has **no default arm** there and would smooth a `MEDIAN_FILTER`
#: request, so the raise is a place PyFiji is deliberately narrower than ij1 rather than a
#: gap in it. A count of raises cannot tell those two apart and this file has now said so
#: seven ways.
#:
#: `WHOLE_BODY_REFUSALS` holds at 72: all four new raises are guards at the top of a function
#: that goes on to compute something, which is the shape `claim_audit.refusing_functions`
#: deliberately does not see.
#:
#: **206 -> 207, 239 -> 248 and 72 -> 74 with
#: [#426](https://github.com/aseeber/PyFiji/issues/426)** — nine new refusing defs against one
#: new module, which is the largest single move any of these three has made, and the
#: **eighth** relation between a raise and a row. What makes it the eighth is that all nine
#: name **one mechanism between them**, and every one of them sits on a path a built row
#: reaches:
#:
#:     new         ij1/filler.py                      -- five rows, five of the nine raises
#:     new raises  filler.Filler.setup                -- TextRoi.getAngle, a field text_roi
#:                                                       does not carry
#:                 filler.Filler._clear               -- TextRoi.clear
#:                 filler.Filler._fill                -- the macro arm of Filler.fill:98
#:                 filler.Filler._label               -- drawLabel, past a macro-only guard
#:                 filler.Filler._draw_particle_labels -- drawLabel, per particle
#:                 filler.Filler._draw_label          -- ImageProcessor.drawString itself
#:                 roi.draw_pixels                    -- TextRoi and Arrow drawPixels, and
#:                                                       the rounded rectangle's corners
#:                 roi.line_area_mask                 -- convertLineToArea's polyline arm
#:                 image_processor.roi_mask           -- the rounded rectangle again
#:
#: Seven of the nine end at `ImageProcessor.drawString` or at a `Graphics2D` — the mechanism
#: [#335](https://github.com/aseeber/PyFiji/issues/335) named — and the count cannot say so.
#: That is the eighth relation and it is the inverse of the seventh: #427's four raises were
#: four independent narrowings of PyFiji against ij1, and these nine are **one absence
#: counted nine times**, because a mechanism nobody has built is named wherever it is
#: reached. A tree with one more rasteriser would lose seven of them at once.
#:
#: `WHOLE_BODY_REFUSALS` moves for the first time in three landings, by two:
#: `_draw_particle_labels` and `_draw_label` are whole-body refusals where the other seven
#: are guards inside a function that goes on to compute something. Those two are the only
#: ones with nothing to compute — they *are* the drawing.
#:
#: **207 -> 208, 248 -> 252 and 74 -> 78 with
#: [#413](https://github.com/aseeber/PyFiji/issues/413)** — four new refusing defs against one
#: new module, **all four in the new module and all four whole-body**, which is the first time
#: `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` have moved by the same number:
#:
#:     new         ij1/convolver.py                   -- one row, and it is not built
#:     new raises  convolver.Convolver.make_button_panel
#:                 convolver.Convolver.save
#:                 convolver.Convolver.open
#:                 convolver.Convolver.action_performed
#:
#: That equality is the **ninth** relation between a raise and a row, and it is the cleanest
#: one yet: these four methods have no arithmetic to be a guard in front of. They are a
#: `java.awt.Panel` of two `Button`s, the two handlers those Buttons call, and the dispatcher
#: between them — reachable by a pointer and by nothing else — so there is no computation for
#: `claim_audit.refusing_functions` to see past, and every raise is the whole body. #426's
#: nine raises split seven-to-two on exactly that test; these four do not split at all.
#:
#: **And the row those four belong to is not among them.** `Convolve...` stops one call
#: earlier, at `GenericDialog.addTextAreas`, which is a raise in `generic_dialog.py` that has
#: been counted here since #145 — so the landing that finally put a second row behind that
#: mechanism moves none of these three counts on its account. The class's own arithmetic —
#: `convolve`, `convolveFloat`, `convolveFloat1D`, `getScale`, both kernel decoders, 235
#: reference rows — arrives as **transcription with no refusal in it**, which is #433's and
#: #337's shape appearing for a fourth time and the second time in a module whose row is
#: nevertheless unanswerable.
#: **208 -> 209 with [#432](https://github.com/aseeber/PyFiji/issues/432), and the other two
#: do not move at all** — the first landing in this ledger whose new module raises
#: `NotTranscribed` **nowhere**, for a reason none of the eight relations above states:
#:
#:     new         ij1/salt_and_pepper.py             -- one row, and it runs
#:     new raises  (none)
#:
#: `ij.plugin.filter.SaltAndPepper` is forty-four lines, four methods, and every door it
#: reaches was already open: `IJ.setupDialog` (#145), `ImageProcessor.setRoi` (#86) and a
#: `java.util.Random` this tree has had since #93. What the ticket added is one *method* on
#: that generator — `next_int_bound` — and a method that computes is not a method that
#: refuses. #433 and #337 are the other two landings that moved `MODULES` alone; this is the
#: **tenth** relation between a raise and a row and it is the degenerate one: a class small
#: enough to have no arm the port has not read.
#:
#: The refusal a click on that row *can* reach is `ij.setup_dialog`'s, counted here since
#: #145, so the landing that put a second row behind `IJ.setupDialog`'s modal moves none of
#: these three counts on its account — the same sentence #413's entry ends on, about a
#: different mechanism, which is what a count of raises looks like when the tree's mechanisms
#: are shared rather than per row.
#: **209 -> 210, 252 -> 253 and 78 -> 79 with
#: [#338](https://github.com/aseeber/PyFiji/issues/338)** — all three by one, which has not
#: happened before and is the **eleventh** relation between a raise and a row:
#:
#:     new         ij1/command_lister.py              -- one row, and it refuses
#:     new raise   command_lister._refuse
#:
#: The one raise is the module's `_refuse` helper, which is a whole-body refusal by
#: construction: it is one `raise` and nothing else, and every `MENU_GAPS` module has one for
#: the reason `profiler._refuse` states — `MENU_GAPS` hands its value to
#: `NeedsMechanism`, so a second spelling inside a method body is how the two drift.
#:
#: **And all three counts miss the method that actually refuses.** A click on `List Shortcuts`
#: stops in `show_list`, which *calls* `_refuse()` rather than raising; so do
#: `CommandLister.run` and `list_shortcuts` above it. This tool sees a `raise` in a body and
#: that indirection hides three frames from it — which is not a defect in the count but the
#: thing the count means: `REFUSING_DEFS` is the number of places a refusal is *authored*, and
#: since #306 the convention in this tree has been to author each one exactly once. The
#: module's other eight functions are transcription with no refusal in them, and one of them
#: — `shortcut_lines` — builds every line of the window the row cannot open.
#: **210 -> 211, 253 -> 255 and 79 unmoved with
#: [#379](https://github.com/aseeber/PyFiji/issues/379)** — the **twelfth** relation between
#: a raise and a row, and the first where the two new raises are in a module the ticket did
#: not create:
#:
#:     new         ij1/scaler.py                      -- one row, and it runs
#:     new raises  image_processor.scale              -- BICUBIC, two citations, one def
#:                 scaler._show_dialog                -- fillWithBackground
#:
#: **Two defs and three `raise` statements**, which is the distinction this count is made of:
#: `image_processor.scale` refuses `BICUBIC` twice — once at `ColorProcessor.java:841`'s
#: early return into `filterRGB(RGB_SCALE)` and once at the grey arms' branch — and one def
#: is one entry here however many statements are in it.
#:
#: **`WHOLE_BODY_REFUSALS` does not move and the new module is the reason**: `scaler.py` is
#: 706 lines of transcription with one branch that refuses, so neither of its two defs is an
#: address. That is the opposite shape from #338's, whose one raise was its whole method, and
#: the two together are what the pair of counts is for — a module can add a refusal without
#: adding a gap, and #338 added a gap that was nothing but the refusal.
#: **211 -> 212 with [#392](https://github.com/aseeber/PyFiji/issues/392), and the other two
#: unmoved for a reason neither of the twelve before it had** — the ticket's module authors no
#: refusal at all *and* the ticket deleted two refusal **call sites**:
#:
#:     new         ij1/stack_statistics.py            -- one row, and it runs
#:     new raises  (none)
#:     deleted     image_statistics._sum_8_bit_histograms  -- `_refuse("limit")`
#:                 _sum_16_bit_histograms, _do_calculations -- the same call
#:
#: **And the count does not move, which is the whole distinction it is built on.** `_refuse`
#: is the def that holds the `raise`; the three sites this ticket removed were *calls* to it,
#: and `NOT_TRANSCRIBED["limit"]` still names the mechanism because `get_statistics` still
#: refuses on it. So a ticket can retire a refusal from three methods and leave `REFUSING_DEFS`
#: exactly where it found it — the number counts where a refusal is **authored**, and this one
#: narrowed where it is *reached*. #338's entry above is the mirror of that: one raise that was
#: its whole method, which moved both of the other two.
#:
#: The narrowing is not a softening. ij1 spends the `LIMIT` bit on `limitToThreshold &&
#: ip.isThreshold()` (`StackStatistics.java:36`, `:168`, `:250`); refusing on the bit alone was
#: stricter than ij1 and, the moment `Image > Stacks > Statistics` was built, refused the whole
#: row. `docs/wayfinder/stack-statistics-rows.md` has the four-corner measurement.
#: **[#431](https://github.com/aseeber/PyFiji/issues/431) moves all three, and it is the first
#: ticket in this run whose *row* stays in the backlog while doing it.** `ij1/rotator.py` is
#: one module; its four refusals are `show_dialog`'s slider, `rotate_overlay`,
#: `enlarge_canvas` and `draw_grid_lines`, and three of those four are a whole body.
#: `generic_dialog.add_slider` is the fifth raise and the third whole body.
#:
#: So a class can be transcribed end to end, cost the tree two hundred lines of measured
#: pixels, and still add five refusals — because what it refuses is a *widget*, a *shape ROI*
#: and *three other menu rows*, none of which is `Rotator`'s to build. The number counts where
#: a refusal is authored, and every one of these is authored where the reader will look for it.
#:
#: **It was drafted as six and `tests/test_plugin_filter_runner.py` said otherwise.**
#: `setup:38`'s `IJ.showMessageWithCancel` was written as a fifth refusal naming *"a modal
#: message box"*, and that file's standing ratchet over every `raise` string in the port
#: caught it: the call is a `GenericDialog`, `ij.show_message_with_cancel` is all four of its
#: lines, and [#167](https://github.com/aseeber/PyFiji/issues/167) had already drawn the line
#: between it and `ij.gui.MessageDialog`. A pin edited to 260 and left there would have
#: recorded a refusal the tree does not hold.
#: **[#411](https://github.com/aseeber/PyFiji/issues/411) moves `MODULES` by two and the
#: other two by zero, and it is the first landing where one of the two new modules is not a
#: transcription of ij1 at all.**
#:
#:     new         ij1/background_subtracter.py       -- one row, and it runs
#:                 ij1/java_color.py                  -- java.awt.Color's two HSB statics
#:     new raises  (none)
#:
#: The +2 is #352's shape and the zero is #392's, but the pair has a reading neither of those
#: had. `java_color.py` is the third module in this package whose subject is another
#: implementation rather than ij1 (ADR 0015), after `awt_image.py` and `java_random.py` — and
#: it is the first of the three to arrive because a **menu row** needed it: the default RGB
#: arm of `Subtract Background...` goes through `ColorProcessor.getHSB`/`setHSB`, which are a
#: loop around `Color.RGBtoHSB`/`HSBtoRGB`. So this count's population is not quite *"the
#: port of ij1"* and has not been since #93; what is new is that the exception is now on a
#: row's critical path rather than beside one.
#:
#: **Neither refusal pin moves and the class had four candidates for one.** `showDialog`'s
#: six widgets are all built, `setup_dialog`'s *Process all N images?* box belongs to `IJ`
#: and refuses there, the preview **thread** belongs to `PlugInFilterRunner` and refuses
#: there, and `enlargeImage`'s `sPixels[-1]` is an `IndexError` that is **ij1's own** — a
#: raise that reproduces a crash is not a refusal, which is #366's ruling on
#: `image_stack.get_voxels` applied a second time.
#: **[#446](https://github.com/aseeber/PyFiji/issues/446) moves `MODULES` and
#: `REFUSING_DEFS` by one each and `WHOLE_BODY_REFUSALS` by zero**, which is the first
#: landing to move exactly those two and not the third.
#:
#:     new         ij1/transformer.py                 -- four rows, and all four run
#:     new raises  Transformer.rotate_overlay         -- ij.plugin.RoiRotator, by name
#:
#: The third pin stands still for a reason worth keeping: `rotate_overlay` **clears
#: `firstSlice` and tests the overlay before it refuses** (`Transformer.java:80`, `:89`), so
#: two statements of the method are reached on every specimen and `claim_audit`'s
#: whole-body predicate does not see it. `ij1/rotator.py`'s refusal for the same missing
#: class has the same shape and for the same reason. A landing that added a bare-`raise`
#: method would have moved all three, and one whose refusal sits under a guard moves two —
#: which is what the gap between these two numbers has always been measuring.
#: **[#449](https://github.com/aseeber/PyFiji/issues/449) moves `REFUSING_DEFS` by one and
#: the other two by zero, and the one it moves is a refusal that *replaced* ten.**
#:
#:     new         (no module)
#:     new raises  FileSaver._refuse_format            -- the ten path arms, by the class each needs
#:
#: The zero on `MODULES` is #392's shape; what is new is the arithmetic behind the +1. Ten
#: `FileSaver` methods used to be **generated** onto the class by `_make_refusal`, which this
#: count has never been able to see — a `setattr` in a module body is not a `def` an AST walk
#: reads — and ten of them are now ordinary methods that transcribe a dialog arm and end in
#: one call to the new refuser. So ten refusals became one, and this number went **up**,
#: because what it counts is `def`s and the ten it could not see were never in it.
#:
#: Worth keeping beside #446's entry: that one is about the gap between this pin and
#: `WHOLE_BODY_REFUSALS`, and this one is about the gap between both of them and the tree. A
#: class that builds its refusals at import is invisible to all three, and `file_saver` still
#: has two such methods — `save_as_raw_stack` and `serialize`, the two with no dialog arm.
#: **[#318](https://github.com/aseeber/PyFiji/issues/318) moves all three by one**, which
#: #446's entry named as the shape no landing had yet produced beside it:
#:
#:     new         ij1/overlay_labels.py               -- one row, and it refuses
#:     new raises  OverlayLabels.show_dialog           -- an overlay's label properties
#:
#: The third pin moves where #446's did not, and the difference is one statement: that
#: ticket's `rotate_overlay` clears a field and tests the overlay before it refuses, so
#: `claim_audit`'s whole-body predicate cannot see it. `show_dialog` is a docstring and a
#: `raise` and nothing else, because the row stops at `OverlayLabels.java:47` — the *first*
#: statement of the method, not a guarded arm inside it. So the gap between these two numbers
#: is still measuring what it always was, and this is the reading from the other side.
#:
#: **`MODULES` moves although no row was built**, which no earlier +1 here can say: every
#: other new module in this list carries at least one running label. This one declares
#: `MENU_GAPS` and no `MENU_ROWS` at all, so the package grew a file whose whole public
#: surface is a refusal, one constant and `create_overlay` — which came from
#: `ij1/overlay_commands.py` and so moves no count of its own.
#:
#: **[#451](https://github.com/aseeber/PyFiji/issues/451) moves the second and third by one
#: and the first by nothing, and it is the first landing on this list to answer *three* rows
#: for one `def`:**
#:
#:     no new module  ij1/contrast_adjuster.py            -- already here for `auto_range`
#:     new raises     ContrastAdjuster._refuse            -- a non-image top-level window
#:
#: `MODULES` holds at 218 because `ij.plugin.frame.ContrastAdjuster` already had a file:
#: `auto_range` has been in the tree since the first milestones, so the class arrived in
#: `src/pyfiji` a button at a time and its window is what #451 declined. That is the inverse
#: of #318's entry above — there a new file carried nothing but a refusal, here an old file
#: gained one — and the pair is the argument for keeping all three pins rather than two: a
#: landing can move any one of them without the others.
#:
#: **One `_refuse` for three rows is also why `REFUSING_DEFS` is not a row count.** The
#: sentences differ per argument (`contrast_adjuster.NOT_TRANSCRIBED` has three) and the
#: raiser is still authored once, which is #306's convention read over a class whose three
#: menu rows are three titles of one window.
#: **[#448](https://github.com/aseeber/PyFiji/issues/448) moves the first and neither of the
#: other two, which is the shape no landing on this list has had before:**
#:
#:     new module     ij1/unsharp_mask.py                  -- one running label
#:     new raises     none
#:
#: `ij.plugin.filter.UnsharpMask` is ninety-nine lines and all five of its methods are
#: transcribed, so the file arrives carrying a row that **runs** and not one sentence of
#: refusal. Every other `MODULES` +1 above it brought at least one `raise NotTranscribed`
#: with it, and #318's brought nothing else at all — so the three entries now cover the
#: three corners: a file that is only a refusal, an old file that gained one, and a file
#: with none. The two refusal pins holding while `MODULES` moves is the reading from the
#: last side there was.
#: **[#447](https://github.com/aseeber/PyFiji/issues/447) is a fourth corner, and it is the
#: first landing whose new module's only new refusal is in somebody else's file:**
#:
#:     new module     ij1/translator.py                    -- one NeedsMechanism label
#:     new raises     ij1/roi.py's Roi.translate           -- guarded, not whole-body
#:
#: `ij1/translator.py` raises **nothing**. Its row stops at `generic_dialog.add_slider`,
#: which was already the third label on that method, and everything under the dialog runs:
#: `image_processor.translate`, `getPixelInterpolated`, `overlay.translate_double`. The one
#: absence the class actually reaches is `Roi.setLocation(double,double)`, which belongs to
#: `ij1/roi.py` and is refused there — under a `self.sub_pixel or not int_args` guard, so
#: `WHOLE_BODY_REFUSALS` holds at 84 while `REFUSING_DEFS` moves by one.
#:
#: Two readings follow. `REFUSING_DEFS` counts where a refusal is *authored* and #306's
#: convention puts that where the reader will look for it, which here is one class below the
#: row — so a module can be the reason a refusal exists and carry none of it. And a
#: `MODULES` +1 with a `WHOLE_BODY_REFUSALS` +0 is now reachable two different ways: #448's
#: file had no refusal at all, and this one's has its refusal somewhere else.
#: **[#330](https://github.com/aseeber/PyFiji/issues/330) moves the first by *two* and
#: neither of the other two, which no landing on this list has done:**
#:
#:     new modules    ij1/paste_controller.py, ui/paste_controller.py  -- one running label
#:     new raises     none
#:
#: Two files for one row, which is what a `ij.plugin.frame.PlugInFrame` row costs in this port
#: and what #406 set up: the decision lives in `ij1/` and the widgets in `ui/`, so the second
#: `PlugInFrame` row arrives as a pair exactly as the first did. #448's entry above is the
#: same corner at +1 — a file carrying a row that runs and no sentence of refusal — and the
#: reading this adds is that the corner has a **size**, and that the size is a property of the
#: mechanism rather than of the class: `ij.plugin.filter.UnsharpMask` is one file because a
#: `PlugInFilter` has no window, and this class is two because its whole command is one.
#:
#: **And the +0 on both refusal pins is a stronger claim here than it was for #448.** That
#: ticket's class was transcribed whole, so there was nothing left to refuse. This one is
#: transcribed whole *and* it writes a new static into `ij1/roi.py` — `set_paste_mode` and
#: `get_current_paste_mode`, two defs added to a file that already raises `NotTranscribed` in
#: four places — without either of them needing a sentence, because `ij.gui.Roi`'s paste-mode
#: field had no unbuilt neighbour. A landing can add defs to a refusing file and move
#: `REFUSING_DEFS` by nothing.
#: **[#339](https://github.com/aseeber/PyFiji/issues/339) is the mirror of #330 and the
#: fifth corner: both refusal pins move and `MODULES` does not, which is also new:**
#:
#:     no new module  ij1/plugin_installer.py grew from one method to seven
#:     new raises     PluginInstaller.install        -- three sites, one def, guarded
#:                    PluginInstaller.get_tool_name  -- a docstring and a raise
#:
#: Every entry above this one either added a file or added a file *and* a refusal. This
#: ticket added neither file: `ij1/plugin_installer.py` has been in the package since #48
#: for the static `download` that `Cache Sample Images ` borrows, and what #339 did was
#: bring `run`, `install`, `download(File)`, `savePlugin`, `validExtension` and
#: `errorMessage` down beside it. So a **row can be answered with no module at all** — the
#: exact inverse of #330's entry, where two modules arrived for a row that needed no
#: sentence.
#:
#: `REFUSING_DEFS` +2 against **three** raise sites is the other half. `install` carries one
#: sentence per arm of `PluginInstaller.java:61-91` and all three are in one `def`, which is
#: the pin's own rule — it counts *defs*, not raises — and is why the number below is not a
#: count of this row's gaps. `WHOLE_BODY_REFUSALS` +1 is `get_tool_name` alone: `install`
#: transcribes twenty-odd statements above its first raise, so it is not a whole body, and
#: the two pins moving by different amounts is what says the class is mostly built.
#: **[#428](https://github.com/aseeber/PyFiji/issues/428) moves the first two and not the third,
#: and it is the first landing on this list whose two new refusals are in two different files
#: for one row:**
#:
#:     new module     ij1/fractal_box_counter.py           -- one running label
#:     new raises     FractalBoxCounter.plot               -- ij.gui.Plot, three statements in
#:                    CurveFitter.do_fit                   -- ij.measure.Minimizer, guarded
#:
#: `WHOLE_BODY_REFUSALS` holds at 85 because neither is a whole body: `plot` computes `:190-215`
#: through `fit_line` and `plot_curve` before it raises, and `do_fit` has ij1's own
#: `IllegalArgumentException` range check above its refusal and four statements below it. So
#: this is #447's corner — a module whose row's absence is partly in somebody else's file —
#: with the sizes the other way round: `ij1/translator.py` raised **nothing** and left its one
#: refusal in `ij1/roi.py`, and this file raises once itself and adds a second to
#: `ij1/curve_fitter.py`.
#:
#: **And the second one is a fitter arriving without its minimizer.** `curve_fitter.py`'s header
#: said for six tickets that *"the fitting is not here and is not owed"* and named
#: `Analyze ▸ Calibrate...` as the row that would pay for it. What actually arrived first is one
#: fit type of twenty-five — `STRAIGHT_LINE`, whose `doFit` branch has no `minimizer` in it at
#: all (`CurveFitter.java:214-218`) — so a `REFUSING_DEFS` +1 landed in a file that had never
#: raised, and `Calibrate...` is no closer.
#: **[#414](https://github.com/aseeber/PyFiji/issues/414) moves the last two and not the
#: first**, which is the inverse of every entry on this list that moves anything:
#:
#:     new module     none -- ij1/fft_filter.py has been here since #352
#:     new raise      fft_filter._refuse                   -- one def, one statement
#:
#: `MODULES` holds at 223 because the file already counted: #352 wrote `tileMirror` into it for
#: `Custom Filter...` and declared no row, so a third of the class sat in the package for six
#: landings while the label classified `NotBuilt`. #339's entry two up found that *a row can be
#: answered with no module at all*; this is the same seam from the other side — **a module can
#: sit in this population for six landings backing no row**, and neither direction is visible
#: in `MODULES`.
#:
#: `REFUSING_DEFS` +1 against **two** raise sites, which is the pin's own rule doing the
#: opposite of what it did for #339: there three raises collapsed into one `def` because they
#: were three arms of one method, and here two *call sites* — `filter:65`'s brightness
#: extraction and `filter:137`'s write-back — collapse into one because both go through
#: `_refuse`. `WHOLE_BODY_REFUSALS` +1 is that same helper, and the two pins moving *together*
#: is the signature this list has not had before: every earlier +1/+1 was a stub, and this one
#: is a one-line raiser under a class that transcribes six whole methods above it. The tool
#: cannot tell those apart, which is what the entry at `:192` says and this is its cleanest
#: instance -- read `claim_audit`'s own listing before treating either number as a share.
#: [#368](https://github.com/aseeber/PyFiji/issues/368) is the entry that moves
#: `REFUSING_DEFS` by **+2 while discharging an absence**, which is the shape neither of the
#: two above it had. `ZProjector.doProjection` was one method here holding one raise; the
#: ticket split it into ij1's own two overloads and built `doHyperStackProjection` between
#: them, so the one raise became three `def`s carrying four sentences — the RGB arm in each
#: overload, `doHSRGBProjection` and `projectHyperStackRois` — and the hyperstack raise that
#: had stood since #39 is gone. A number that goes *up* because a gap closed is the clearest
#: statement this pin can make that it counts sentences and not distance.
#: **224 -> 225, 271 -> 273 and 86 -> 87 with
#: [#374](https://github.com/aseeber/PyFiji/issues/374)**, and it is the entry above inverted:
#: #368 moved `REFUSING_DEFS` *up while discharging an absence* and left the new module
#: refusing nothing; this one discharges an absence in a module it did not create and the two
#: new raises are both in the module it did:
#:
#:     new         ij1/montage_maker.py               -- one row, and it runs
#:     new raises  montage_maker.MontageMaker.draw_label   -- ImageProcessor.drawString, whole
#:                 montage_maker.MontageMaker.run          -- ImagePlus.getImage, a guard
#:     discharged  channel_splitter.split             -- the raise moved, so no count moved
#:
#: **The discharge is invisible in all three numbers and that is the finding.**
#: `ChannelSplitter.split`'s hyperstack arm refused *whole* from #55; ij1's own call is under
#: `:88`'s `imp.isComposite() && getMode()==IJ.GRAYSCALE`, so the raise moved from the top of
#: the arm to inside the guard and thirty lines of transcription arrived under it. One `def`
#: before, one `def` after, the same sentence — and the tree can now split a multi-channel
#: hyperstack where it could not. This pin counts *places a refusal is authored*, and a
#: refusal that was too wide is authored in exactly as many places after it is narrowed as
#: before. #426's entry says a count cannot tell nine raises about one mechanism from nine
#: absences; this says it cannot tell a raise that guards an absent call from one that guards
#: a whole method, which is the **twelfth** relation between a raise and a row.
#:
#: The two new raises split the way #426's nine did and for the same test: `draw_label` has
#: nothing to compute — it *is* the drawing — and `run`'s composite raise stands in front of
#: `makeMontage`, which the same method goes on to call on every other input.
#: **225 -> 226, 273 -> 274 and 87 -> 88 with
#: [#409](https://github.com/aseeber/PyFiji/issues/409)**, +1/+1/+1 — and it is the entry two
#: above it inverted twice over. #374 authored two raises in a module whose row **runs**; this
#: authors **one** in a module whose row does not, and it narrows somebody else's refusal
#: without moving a number, which is #374's own finding arriving from the other direction:
#:
#:     new         ij1/z_axis_profiler.py             -- one row, and it refuses
#:     new raise   z_axis_profiler._refuse            -- three sentences, one raiser, whole
#:     narrowed    image_statistics.ImageStatistics._setup
#:
#: **Three sentences and one `def`**, which is the #306 convention doing what it was made for:
#: `NOT_TRANSCRIBED` names `ResultsTable.setDefaultHeadings` (the row's, `:252`),
#: `ij.gui.Plot` (`:105`) and `ij.gui.ProfilePlot` (`:265`), and a count of *places a refusal
#: is authored* sees one. The distance between 1 and 3 here is the same distance #426's entry
#: is about, and this is the first module in the tree to carry three mechanism sentences under
#: a single raiser.
#:
#: **And the narrowing moves nothing, which is the point.** `_setup` refused on
#: `cal is not None` — every statistics call handed a `Calibration` at all — where ij1's four
#: constructors branch on `cal.getCTable()`, null for every image that is not *density*
#: calibrated (`ByteStatistics.java:33-35`, `Calibration.java:362-385`). One `def` before, one
#: after, the same sentence, and a row that could not reach its own refusal can now. That is
#: `channel_splitter.split`'s relation from #374 a second time and on a different axis: there
#: the guard was above an absent **call**, here it was above an absent **table**.
#: **226 -> 227 and 274 -> 275 with [#386](https://github.com/aseeber/PyFiji/issues/386), and
#: `WHOLE_BODY_REFUSALS` does not move** — which is the first time in this entry's history
#: that the third number has stood still while the second rose:
#:
#:     new         ij1/slicer.py                      -- one row, 764 lines, and it runs
#:     new raise   slicer.Slicer.draw_line            -- a Graphics2D over an ImageCanvas,
#:                                                       **behind ij1's own null guard**
#:
#: `drawLine:665-667` returns when `imp.getCanvas()` is null, so the raise is the *second*
#: statement of the method and `claim_audit.refusing_functions` does not see it as a
#: whole-body refusal. Every earlier entry here moved all three numbers or none of the last
#: two; this one separates them, and the thing it separates is exactly what #374's entry
#: said a count could not tell apart — a raise that guards an absent call from one that
#: guards a whole method. It can tell them apart in the **third** number; it still cannot in
#: the second.
#:
#: **One raise for a 764-line class is the low-water mark for this pin**, and it is worth
#: saying why rather than reading it as thin transcription: `ij.plugin.Slicer`'s work is a
#: gather and a resize, both of which `image_processor` already had or gained here
#: (`get_interpolated_pixel`, `get_interpolated_rgb_pixel`, `get_interpolated_value`). What
#: the class cannot do lives one module away — `generic_dialog.layout` refuses the shape of
#: its own dialog, which is the absence a human click actually meets. A pin that counted
#: absences *per row* rather than per authoring site would have read three here; this reads
#: one, and `docs/wayfinder/reslice-rows.md` §8 is the difference written out.
#: **227 -> 228 and 275 -> 277 with [#376](https://github.com/aseeber/PyFiji/issues/376)**, and
#: `WHOLE_BODY_REFUSALS` stands still a **second** consecutive time:
#:
#:     new         ij1/projector.py                       -- one row, 870 lines, and it runs
#:     new raise   projector.Projector.do_hyperstack_projections
#:                                                        -- HyperStackConverter.toHyperStack,
#:                                                           behind `getNChannels()>1`
#:     new raise   projector.Projector.z_scale            -- the three-argument IJ.run,
#:                                                           behind `getBitDepth()==16||==32`
#:
#: Both raises are the shape the entry above separated out: neither is the first statement of
#: its method, so `claim_audit.refusing_functions` sees neither and the third number does not
#: move. Two raises for an 870-line class against one for a 764-line one — and the ratio is
#: the same reading the entry above gave, reached from the other side. `ij.plugin.Slicer`'s
#: work was a gather and a resize and it needed three new `image_processor` functions to do
#: it; `ij.plugin.Projector`'s is a triple loop over voxels that needed **nothing new at all**,
#: and both of its absences are in the two arms that hand the volume to somebody else —
#: `Duplicator` plus a hyperstack relabel, and a menu command run against an image. A class
#: that does its own arithmetic refuses where it delegates.
#: **228 -> 229, 277 -> 278 and 88 -> 89 with
#: [#452](https://github.com/aseeber/PyFiji/issues/452)** — all three by one, which is the
#: smallest a landing module can move them and is what a `MENU_GAPS` row costs:
#:
#:     new         ij1/threshold_adjuster.py              -- one row, and it refuses
#:     new raise   ThresholdAdjuster.ThresholdAdjuster.run
#:                                                        -- the whole body, so all three move
#:
#: Read against #288's line above, which is where this pin's arithmetic is explained: eight
#: `MENU_GAPS` refusals cost **zero** whole-body refusals there because a gap is a sentence in
#: a dict and needs no function. This one row costs one, and the reason is the opposite of
#: cheapness — the class is declared *anyway*, with a `run` that raises, so that a citation
#: into `ij.plugin.frame.ThresholdAdjuster` lands somewhere true and so that the day the
#: window is built there is a door to hang it on. `color_thresholder.ColorThresholder` is the
#: same shape one row below and is not counted here, because its `run` returns on the arm the
#: reference measured. **So the third number went up for a row nothing can click**, which is
#: the one way this pin can move that no reading of the rows would predict.
#:
#: The four transcribed functions this module also brings — `is_threshold`, `scale_down`,
#: `scale_up` and `d2s` — move **none** of the three, which is the right answer and worth
#: saying: they are built, they raise nothing, and the second number counts refusals rather
#: than absences. A ticket whose only new refusal is one `run` can still be four functions of
#: arithmetic wide.
#: **229 -> 230, 278 -> 279 and 89 -> 90 with
#: [#354](https://github.com/aseeber/PyFiji/issues/354)** — all three by one again, and it is
#: #452's arithmetic with the raiser in a different place:
#:
#:     new         ij1/calibration_bar.py                 -- one row, and it refuses
#:     new raise   calibration_bar._refuse                -- the whole body, so all three move
#:
#: **The raiser is a module-level function here where #452's was a `run`**, and the difference
#: is worth the line because it is the one this pin can see. `CalibrationBar.run` and
#: `CalibrationBar.show_dialog` both *reach* the refusal and neither raises in its own body —
#: `show_dialog` calls `_refuse()` after eleven `gd.` calls, which is `profiler`'s shape and
#: its reason — so a class of thirteen methods costs this walk exactly one whole-body refusal,
#: the same as #452's class of five. What a module costs here is its number of *addresses*,
#: not its size.
#:
#: The eleven transcribed module functions it also brings — `get_color`, `max_text_width`,
#: `bottom_inset`, `box_height`, `stats_is_dead`, `live_dialog_refresh`, `add_named`,
#: `remove_named`, `current_color_model`, `statistics_of`, `string_width`, plus two Java
#: operators — move **none** of the three, which is #452's last paragraph reached again from a
#: row whose arithmetic is wider than its refusal.
#: **230 -> 231 with [#387](https://github.com/aseeber/PyFiji/issues/387), and the other two do
#: not move at all** — the first landing module in this sequence that adds no refusal of any
#: kind:
#:
#:     new         ij1/stack_combiner.py                  -- one row, and it runs
#:     new raise   none
#:
#: Read against the two entries above, which each cost exactly one whole-body refusal, this is
#: the third answer a landing can give: `ij.plugin.StackCombiner` is transcribed end to end,
#: its five methods all have bodies, and the only thing in `run` that can refuse belongs to
#: somebody else — `rgb_stack_converter.convert_to_rgb`'s `ImageWindow.setNextLocation` raise,
#: which is already counted and is unreachable from a headless click. So a module can be a
#: whole menu row wide and move this pin by one and the other two by nought.
#:
#: The six transcribed functions it brings — `reset`, `_set_display_mode`, `_background_color`,
#: `_fill`, and `lut.luts_differ` in a module that already existed — move none of the three
#: either, for #354's last paragraph's reason: this walk counts refusals, not arithmetic.
#: **231 -> 232 with [#410](https://github.com/aseeber/PyFiji/issues/410)**, and all three move
#: by one, which had last happened at #338:
#:
#:     new         ij1/avi_writer.py                      -- one row, and it refuses
#:     new raise   avi_writer._refuse                     -- whole-body
#:
#: The one raise is `_refuse`, whole-body by construction and authored once, which is the
#: convention since #306. **Three callers reach it and none of them is counted**: `run` (the
#: row's door, at `ij.io.SaveDialog`), `_write_compressed_frame` (the `javax.imageio` arm) and
#: `write_image`'s composite/hyperstack/overlay guard. That is the shape this pin is for —
#: `REFUSING_DEFS` counts where a refusal is *authored*, and a module whose 631-line subject is
#: otherwise transcribed byte for byte still costs exactly one.
#: **232 -> 233 with [#429](https://github.com/aseeber/PyFiji/issues/429)** and all three
#: moved by one, on `ij1/line_graph_analyzer.py` and its whole-body `_refuse`. That landing
#: wrote no entry here, which is recorded rather than reconstructed: the pins moved and the
#: paragraph beside them did not, and the shape of #429's refusal is read off the module
#: (`line_graph_analyzer.py:143-145`) rather than off a sentence anybody wrote at the time.
#: A pin whose narrative skips a ticket is the failure mode this block exists to make visible.
#: **233 -> 234 with [#408](https://github.com/aseeber/PyFiji/issues/408)**, and all three
#: move by one again — #410's shape exactly, one submenu over:
#:
#:     new         ij1/xy_coordinates.py                  -- one row, and it refuses
#:     new raise   xy_coordinates._refuse                 -- whole-body
#:
#: The one raise is `_refuse`, whole-body and authored once, the convention since #306.
#: **Two callers reach it and neither is counted** — `XYCoordinates.run` at the chooser
#: `:86` opens, and `XYCoordinates.save_selection_coordinates` at the *second* chooser
#: `:144` opens. That is the first time this pin has seen a module whose single authored
#: refusal answers **two statements of ij1's own source**, and it is why #410's closing
#: sentence generalises rather than repeats: `REFUSING_DEFS` counts where a refusal is
#: authored, so a class that is stopped twice by one absence costs exactly one, just as a
#: 631-line class stopped once did.
#:
#: The four transcribed module-level functions it brings — `write_coordinates`,
#: `write_selection_coordinates`, `pixel_values`, `read_dialog` — and
#: `image_plus.java_float_string` in a module that already existed move none of the three,
#: for #354's reason: this walk counts refusals, not arithmetic.
#: **234 -> 235 with [#390](https://github.com/aseeber/PyFiji/issues/390), and the other two
#: do not move at all** — #387's answer a second time, and the second is worth a line because
#: the class it transcribes has a branch PyFiji cannot execute:
#:
#:     new         ij1/stack_reducer.py                   -- one row, and it runs
#:     new raise   none
#:
#: `StackReducer.run:24-29` is `stack instanceof VirtualStack` and
#: `((VirtualStack)stack).reduce(factor)` under it, and there is no `VirtualStack` in this
#: package at all (ADR 0007 §5). That is exactly the shape a whole-body `_refuse` is usually
#: authored for, and it costs nothing here because the branch is **unreachable rather than
#: unwritten**: `image_stack.Stack.is_virtual` is ij1's own base-class `false`, so no click
#: can arrive, and a `NotTranscribed` behind a constant-false guard would be a refusal this
#: walk counted and no user could ever meet. It is a comment at the statement it replaces,
#: which is the third thing a landing can do with a gap and the first time this block has had
#: to say so.
#:
#: The one transcribed module function it brings — `reset` — moves none of the three, and
#: neither does `image_plus.java_int_cast`, which is not new arithmetic but
#: `xy_coordinates.java_int_cast`'s body **moved** to the module where `java_round`,
#: `java_round_to_int` and `java_double_string` already live.
#: **235 -> 236 with [#450](https://github.com/aseeber/PyFiji/issues/450)**, and all three
#: move by one — #410's and #408's shape a third time, in the submenu the first of them was
#: in:
#:
#:     new         ij1/xy_writer.py                       -- one row, and it refuses
#:     new raise   xy_writer._refuse                      -- whole-body
#:
#: `REFUSING_DEFS` counts where a refusal is *authored*, and the three paragraphs above have
#: now said that three ways — a 631-line class stopped once, a class stopped **twice** by one
#: absence, and this one, which is the simplest case the pin can see: sixty-five lines, one
#: statement a click cannot do, one caller.
#:
#: **The two raises this landing added to `ij1/roi.py` move none of the three**, and that is
#: the reading worth keeping rather than the increment. `Roi.float_polygon` gained an
#: `OvalRoi.getFloatPolygon` arm and lost nothing; both new raises are *inside a def that was
#: already refusing*, so the def is counted once and was counted before. A pin on authored
#: refusals cannot see a refusal growing an arm, which is the same blindness stated from the
#: other side by #410's paragraph — and `docs/wayfinder/xy-writer-rows.md` §6 is where the new
#: arm is measured, because the pin will not say it.
#:
#: The two transcribed methods it brings — `Roi.polygon` and `Roi.sub_pixel_resolution`, both
#: in a module that already existed — move none of the three either, for #354's reason: this
#: walk counts refusals, not arithmetic.
#: **236 -> 237 with [#430](https://github.com/aseeber/PyFiji/issues/430)**, all three by one
#: again, and from the props line directly *above* the one before it:
#:
#:     new         ij1/roi_writer.py                      -- one row, and it refuses
#:     new raise   roi_writer._refuse                     -- whole-body
#:
#: What this arrival adds to the paragraph above is a **fourth** shape for the same +1, and it
#: is the one that argues hardest for reading the pin as a count of *authored refusals* rather
#: than of unbuilt work. Fifty-four lines, one statement a click cannot do — and the 479-line
#: class under that statement was already transcribed, graded byte for byte, and in the tree
#: since [#123](https://github.com/aseeber/PyFiji/issues/123). So the increment is identical to
#: #450's and the amount of new machinery behind it is not comparable: that row brought its own
#: writer, this one brought a door.
#:
#: **The two methods this landing added to `ij1/roi.py` and the door it added to
#: `ij1/roi_encoder.py` move none of the three.** `Roi.enable_sub_pixel_resolution`,
#: `Roi.set_fill_color` and `roi_encoder.write` are transcriptions that refuse nothing, which
#: is #354's reason a third time: this walk counts refusals, not arithmetic and not doors. The
#: two `roi.py` methods are also the shape #450's paragraph named from the other side — that
#: landing's new raises were invisible because they were *inside* a refusing def, and these are
#: invisible because they raise nothing at all. A pin on authored refusals is blind in both
#: directions, and `docs/wayfinder/roi-writer-rows.md` §3 and §4 are where the two are
#: measured, because the pin will not say it.
#: **237 -> 238 with [#373](https://github.com/aseeber/PyFiji/issues/373)**, all three by one
#: for a *fourth* consecutive landing, from the props line directly below #450's and above
#: `text_writer`'s:
#:
#:     new         ij1/measurements_writer.py             -- one row, and it refuses
#:     new raise   measurements_writer._refuse            -- whole-body
#:
#: And a **fifth** shape for the same +1, which is the one that settles what the paragraph
#: above was circling. #430 brought a door to a class already in the tree and #450 brought its
#: own writer; this brought *two methods of a class this port has built eleven hundred lines
#: of* — `ResultsTable.save` and `ResultsTable.save_and_rename`, which the module header had
#: listed under *no caller here* since #327 and which this row is the caller for. Neither
#: raises, so neither is visible to any of the three numbers below, and both are where the
#: row's findings live: `docs/wayfinder/measurements-writer-rows.md` §2 and §3 measure them
#: because the pin will not.
#:
#: `results_table.rename_when_saving` is a *field* arriving with them and is the same
#: blindness a third way — #354's reason restated for state rather than for arithmetic.
#:
#: **238 -> 239 with [#355](https://github.com/aseeber/PyFiji/issues/355), and the other two
#: hold** — the first landing in five that moves `MODULES` alone:
#:
#:     new         ij1/circular_roi_maker.py              -- one row, and it refuses
#:
#: The row refuses at `generic_dialog.add_slider`, which is **another module's** whole-body
#: raise and was already counted by `REFUSING_DEFS` when #307 declared it. So a fifth label
#: on a mechanism costs this walk nothing, and the landing's five transcribed methods
#: (`run`, `show_dialog`, `dialog_item_changed`, `draw_roi`, `show_radius`) raise nothing of
#: their own and are all `built` barriers. That is the cleanest statement yet of what these
#: three numbers count: **a row that refuses through a borrowed sentence is invisible to
#: every one of them**, and `docs/wayfinder/circular-roi-maker-rows.md` is where the row's
#: findings have to live instead.
#: **[#357](https://github.com/aseeber/PyFiji/issues/357) moves none of the three, and it is
#: the first landing here where all three hold for *three different reasons at once*.** #355
#: above moved `MODULES` alone; this one moved nothing, and reading the unchanged lines as
#: stillness would be wrong three times over:
#:
#:     +1 raise    composite_converter.CompositeConverter.run    -- two raises, one def
#:     -1 raise    stack_converter.convert_to_rgb_hyperstack     -- retired into a call
#:     no module   ij1/composite_converter.py has been here since #90
#:
#: `MODULES` holds because the row's class went into a module the tree already had — #90
#: built its two statics and the header said *"Not the row."* until now. `REFUSING_DEFS`
#: holds because the +1 and the -1 land on the same total: `run` refuses at `:33` and again
#: at `:72-73` on one absent static (`ImageWindow.setNextLocation`), which is **one def and
#: one increment**, and `convert_to_rgb_hyperstack`'s whole refusal was a sentence naming
#: this very ticket as the thing it stood behind, which #388's rule retires into a call.
#: (Spelled that way round on purpose: `claim_audit`'s `waits on #N` census is a substring
#: rule, and a comment *about* a retired deferral must not be counted as one.)
#: `WHOLE_BODY_REFUSALS` holds because neither of
#: `run`'s raises is whole-body — both are guarded by `win is not None`, ij1's own — and the
#: retired one was not either, being behind a type guard.
#:
#: **A pin of totals cannot tell "nothing happened" from "two things cancelled"**, and this
#: is the first landing where it had to. That is the argument for the paragraphs rather than
#: against the numbers: the findings are in `docs/wayfinder/composite-converter-rows.md`
#: §4 and §6, because these three will not say them.
#: **239 -> 240 with [#367](https://github.com/aseeber/PyFiji/issues/367), and all three by
#: one**, which is #373's signature and the fifth landing to post it:
#:
#:     new         ij1/grid.py                            -- one row, and it refuses
#:     new raise   grid._refuse                           -- whole-body
#:
#: What separates it from the four is **where the refusal sits in the module**, and the
#: per-method census is the only place that shows. Those four put `_refuse` at the door, so
#: the walk found one refusing def and little else to say. Here the raise is `drawGrid`'s
#: shape arm, and the ten transcribed methods of the class split **six to four**:
#:
#:     refuses   run, drawGrid, showDialog, dialogItemChanged
#:     built     drawLines, drawHorizontalLines, drawCrosses, drawCircles,
#:               getSettings, saveSettings
#:
#: The four path builders are `built` because each returns a `Path` and calls nothing that
#: raises, and the two preference halves are `built` because the refusal is downstream of
#: neither. **A module is not one verdict**, and this is the first entry here where the
#: reading worth recording is the split rather than the totals — which move by one each and
#: say nothing about it. `docs/wayfinder/grid-rows.md` §1 is where the position of the raise
#: is argued.
#: **240 -> 241 with [#389](https://github.com/aseeber/PyFiji/issues/389), and all three by
#: one again** — the sixth landing to post that signature:
#:
#:     new         ij1/stack_plotter.py                   -- one row, and it refuses
#:     new raise   stack_plotter._refuse                  -- whole-body
#:
#: And the split #367 asked for is **one to one**: `run` refuses, `plot_extent` is `built`.
#: That is the smallest a split can be and it is still the reading worth recording, because
#: `plot_extent` is not an ij1 method — it is `run:29-50` given a name so that a reference
#: can grade it, and a walk that found the module entirely `refuses` would be saying this
#: row's dispatch is unreachable when 80 of the reference's cells reach it. `MODULES` and
#: `REFUSING_DEFS` cannot see that; `--method StackPlotter.run` and the rows doc §5 can.
#:
#: `image_plus.image_stack_size` landed in the same commit and moves **none** of the three:
#: it is a transcription with no raise in it, in a module that has been here since #43.
#:
#: **241 -> 242 with [#445](https://github.com/aseeber/PyFiji/issues/445), which moves two of
#: the three and holds the third — the first time a new refusing module has done that**, and
#: it breaks the all-three-by-one signature six landings running had posted.
#: `ij1/stack_labeler.py` has one raiser, `_refuse`, and its body is `tail = ...` and then the
#: raise — so it is a refusing def and **not** a whole-body one, where `grid._refuse` and
#: `z_axis_profiler._refuse` both were. One line of housekeeping above a raise is the whole
#: difference between the two populations, and it is worth recording because
#: `WHOLE_BODY_REFUSALS` is the figure `claim_audit.refusing_functions` shares: a landing that
#: adds a refusal and does not move it has not lost one, it has written the raise a line
#: lower.
#:
#: The per-method reading is `grid`'s shape again and it is **four answers over twelve
#: methods**, read off `--method` and not off the totals:
#:
#:     refuses      showDialog, dialogItemChanged, run, drawLabel
#:     built        addRange, getRange, updateIndex, pad, zeroFill
#:     unresolved   setup, getString
#:     absent       setNPasses
#:
#: Three of those four need a sentence. **`setNPasses` reads `absent` and the method is
#: there** — so do `EDM.setNPasses` and `RankFilters.setNPasses`, checked, so it is this
#: tool's reading of the name and not this module's spelling; the memory of #367's rename is
#: what made it worth checking rather than assuming. **`setup` and `getString` are
#: `unresolved` because the walk meets a dispatch it cannot follow** —
#: `image_stack.stack_of(imp)` in both — and neither reaches a raise. And **`showDialog`
#: reads `refuses` with 270 refusals behind it**, none of them this module's: the walk
#: reaches them through `GenericDialog`, and the one that actually fires is caught.
#: `generic_dialog.finalize_recording:1581-1586` beeps and logs whatever a `DialogListener`
#: throws — ij1's own arrangement, transcribed — so the `:158` raise does not leave
#: `showDialog` at all, and a click stops two methods later at `drawLabel:201`. A static
#: reachability walk cannot see a `try/except`, which is why that verdict is right about the
#: barrier and says nothing about where the row stops.
#: `docs/wayfinder/stack-labeler-rows.md` §3 is the argument.
#: **[#482](https://github.com/aseeber/PyFiji/issues/482) moved all three at once, and it is
#: the first commit that moved `REFUSING_DEFS` *down* while adding modules.** Two `.py` files
#: arrived — `ij1/save_dialog.py` and `ui/save_dialog.py` — and eleven refusals left: the five
#: `_refuse` helpers `roi_writer`, `xy_writer`, `measurements_writer`, `xy_coordinates` and
#: `avi_writer` kept beside a `MENU_GAPS` sentence each, `file_saver.get_path`'s, and the arms
#: those five guarded. The two new modules put three back — `save_dialog.j_save`,
#: `save_dialog._replace_file_dialog` and `SaveDialog._save`'s no-listener guard — so the net
#: is 288 → 286 across a ticket whose whole subject was building something.
#:
#: That is the shape worth naming: **a chooser is not one refusal, it is the reason eleven
#: other functions had one.** A tool that counted only the module it landed would have
#: predicted 291.
#:
#: **[#483](https://github.com/aseeber/PyFiji/issues/483) is the same shape again and it is
#: smaller, which is the point.** Three modules arrive — `ij1/text_panel.py`,
#: `ij1/text_window.py`, `ui/text_window.py` — and not one of them raises: a window class has
#: no refusal of its own, it is what other modules were refusing *at*. So 244 → 247 with the
#: refusing count going **down** by one, `command_lister.show_list`'s, and the whole-body
#: count down by one with it, `command_lister._refuse`'s — because building a mechanism
#: deletes refusals in the files that named it and adds none in the file that answers them.
#:
#: 286 → 285 where #482 went 288 → 286. A chooser was the reason eleven functions refused; a
#: window was the reason one did, and four more still do for reasons of their own
#: (`tests/test_text_window.py` §6). **The ratio of refusals deleted to labels freed is the
#: same number both times and means two different things**, which is why both are pinned here
#: rather than derived from each other.
#:
#: **#483 also found the largest `_resolve` name-fallback failure this tree has produced, and
#: the three counts above could not see it.** `transcribed_methods`' verdicts went
#: `refuses`/`built`/`unresolved` 665/659/4 → **803/546/3** on the first draft of
#: `ij1/text_panel.py` — **130 methods flipped `built` → `refuses` and not one of them was a
#: refusal anybody wrote.** `ij.text.TextPanel` is the first class this port has transcribed
#: whose ij1 method names are the commonest identifiers in Python: `append`, `clear`,
#: `get_text`, `set_title`. Its `_split_lines` called `text.split("\n")`, `_resolve` sent that
#: bare `split` to `ij1/channel_splitter.split`, which refuses — so `TextPanel.append` read
#: `refuses`, and **every `.append(` in `src/pyfiji` then resolved by name to a refusing
#: function.**
#:
#: The visible damage was one column of `docs/wayfinder/mechanism-reach.tsv`: `sealed` became
#: identical to `guarded` for **all 46** mechanisms, which is the constant
#: `tools/mechanism_reach.py`'s own §`sealed` predicts and which `--check` therefore reports
#: as **green** — its `discrimination:` clause asserts the flattening. What caught it was
#: `tests/test_mechanism_reach.py`'s `sealed-keeps` **positive control**: a boundary that
#: seals nothing cannot be rerouted, so the clause that exists to keep the `Raw Data...`
#: witness stopped being able to fire at all. A gate losing its specimen is exactly what
#: #226's rule is about, and it is the only thing in the tree that noticed.
#:
#: **The fix is in the transcription and it is also the more faithful reading.**
#: `ij1/text_panel._java_split` is now a scan: Java's no-limit `String.split` drops trailing
#: empty strings and `str.split` keeps them, so the library call was wrong about
#: `setColumnHeadings("a\t\t")` as well as expensive here. After it, the census is
#: 665/**683**/4 — `refuses` and `unresolved` unmoved and `built` up by exactly the 24 methods
#: the new class contributes — and `mechanism-reach.tsv` is byte-identical to its pre-#483
#: self. `tests/test_text_window.py` §8 pins that census and the near miss.
#:
#: **[#369](https://github.com/aseeber/PyFiji/issues/369) moved both the ordinary way, and
#: the interesting half is the one that did not move.** `ij1/histogram.py` is one module and
#: two refusals — `Histogram.run:375` at `ij.gui.HistogramWindow` and
#: `Histogram.setup_dialog:496` at `ij.gui.YesNoCancelDialog` — so 247 → 248 and 285 → 287
#: with `WHOLE_BODY_REFUSALS` unmoved at 94, because neither raise is the whole of its body:
#: `run` transcribes 38 statements above its raise and `setup_dialog`'s sits under two `if`s.
#: That is the arithmetic #482's note above predicted from the other direction — *a landing
#: that adds a refusal and does not move it has written the raise a line lower* — arriving
#: as its complement, a landing that adds two refusals and moves `WHOLE_BODY_REFUSALS` by
#: neither.
#: **[#378](https://github.com/aseeber/PyFiji/issues/378) adds one module, four refusals and
#: one whole-body refusal — 248/287/94 → 249/291/95 — and three of its four raises are in
#: `ij.process` rather than in the row's own class.** `ij1/scale_bar.py` refuses once, on the `Overlay`-unticked arm that goes
#: through `ImageProcessor.drawString` — the fourth module to name that wall after
#: `hyper_stack_maker`, `montage_maker` and `filler`. The other three are the *new*
#: text-measuring functions beside it: `image_processor.get_string_bounds` and
#: `get_string_width` each refuse an unmeasured `(style, size)`, and `scale_bar.string_width`
#: refuses a `Serif` request.
#:
#: Read against #482's entry above, which moved `REFUSING_DEFS` **down** while adding modules,
#: this is the same lesson from the other side: every raise this ticket added is about a
#: *table* — what has been measured — rather than about a statement nobody transcribed. The
#: arithmetic of the row's six rectangles needed nothing new at all.
#:
#: **And the same commit moves `ij1/calibration_bar.py` without adding a module**, which is
#: why the second and third numbers do not move together with the first. That row was filed at
#: `GenericDialog.addCheckboxGroup`; this ticket built the widget, so `showDialog` was
#: transcribed to its end and `run`'s raise moved thirty statements down to `:132`'s own
#: call. One raiser before and one after — `_refuse` is shared by the method
#: door and the row door, which is what keeps that move off both counts. (That call is built
#: by [#526](https://github.com/aseeber/PyFiji/issues/526) and the raise is still at `:132`,
#: naming the glyphs inside it; a third filing, and the first with a measurement under it.)
#: **[#407](https://github.com/aseeber/PyFiji/issues/407) adds one module and one refusing
#: def — 249/291/95 → 250/292/95 — and the interesting half is again the one that did not
#: move.** `ij1/surface_plotter.py` has a single raiser, `_refuse`, shared by the row door
#: and the three method doors the way `stack_labeler`'s is; `WHOLE_BODY_REFUSALS` holds at
#: 95 because `_refuse`'s body is a `raise` and one `f`-string and `claim_audit` counts it
#: either way, so the figure moves with the *raiser* and not with the sites.
#:
#: **And `image_processor.get_line` lost a raise in the same commit**, which is why
#: `REFUSING_DEFS` moves by one rather than by two. That function was written refusing its
#: interpolated arm on the reading that `SurfacePlotter:144`'s `setInterpolate` could not
#: survive `:145`'s `resize`; the reference measured the opposite — `ByteProcessor.
#: createProcessor:141` carries the flag — so the arm is transcribed and the raise is gone.
#: A landing that adds a module and a refusal while *retiring* one somewhere else is what
#: keeps this pin from reading as a count of tickets.
#: **[#371](https://github.com/aseeber/PyFiji/issues/371) adds two modules, three refusing defs
#: and two whole-body refusals — 250/292/95 → 252/295/97 — and it is the first landing in this
#: list whose second module has **no refusal in it at all**.** `ij1/lut_editor.py` holds all
#: three raises: `ColorPanel.resize` and `LutEditor.action_performed` are whole-body, and
#: `LutEditor.run` is not — it transcribes fourteen statements and three guards above its own,
#: which is #369's arithmetic exactly. `ij1/spline_fitter.py` is the second module and
#: transcribes `ij.measure.SplineFitter`'s int-array door **whole**, so it contributes a module
#: and nothing else.
#:
#: That asymmetry is the reading worth keeping. Every entry above moves the first figure with
#: the row's own class; this one moves it with a **collaborator** the row needed — a class with
#: no menu row, in the shape `ij.process.MedianCut` and `ij.process.ColorSpaceConverter` are
#: already in — so a landing's module count is not a count of rows and is not a count of
#: refusals either. Read the three together or none of them says what happened.
#: **[#375](https://github.com/aseeber/PyFiji/issues/375) adds one module, two refusing defs
#: and one whole-body refusal — 252/295/97 → 253/297/98 — and the second raise is the one
#: worth reading.** `ij1/orthogonal_views.py`'s `_refuse` is the shared raiser, whole-body,
#: for the row door and for `run`'s last statement. The other raise is **inside** `run` and
#: names a *different* mechanism: `:91-92`'s COMPOSITE arm is
#: `new ColorProcessor(imp.getImage())`, the drawn image, which is `ImagePlus.flatten` by
#: another door — so a module whose row refuses on `a listener registry` contributes a
#: refusal on a name that is nothing to do with it.
#:
#: That is the shape #407's entry above found from the other side and it is worth stating as
#: a rule: a module's refusal count is a count of the mechanisms its *statements* reach, and
#: the row's own mechanism is only one of them. `run` transcribes twenty statements above
#: its own raise, so it is not whole-body, which is #369's and #371's arithmetic a third
#: time.
#: **253 -> 255, 297 -> 295 and 98 unmoved with
#: [#495](https://github.com/aseeber/PyFiji/issues/495)**, which is the first landing in this
#: ledger where a class arriving as **two** modules takes *more* raises out than it puts in:
#:
#:     new         ij1/editor.py, ui/editor.py        -- one class, the ij1/ ▸ ui/ split
#:     new raise   editor.refuse
#:     gone        NewPlugin.create_table, NewPlugin.create_plugin, Compiler.edit
#:
#: `ij.plugin.frame.Editor` is the third of the seven window classes under
#: `a non-image top-level window` and the largest — ten of that entry's thirty-one labels
#: named it. The two-module shape is `ij.text.TextWindow`'s from #483 and the arithmetic is
#: not: that ticket arrived at 244 -> 247 with **three** modules and took its raises out of
#: seven other files by rewriting their sentences, where this one takes three raises out of
#: *two* files by making the arms run.
#:
#: **`WHOLE_BODY_REFUSALS` does not move and the cancellation is exact, which is the entry
#: worth reading twice.** The departing whole-body refusal is `NewPlugin.create_table` — a
#: docstring and a `raise` — and the arriving one is `editor.refuse`, which is the same shape.
#: `create_plugin` and `Compiler.edit` both compute above their raise and were never in the
#: subset. So the third constant reads 98 on both sides of a commit that moved four functions
#: through it, which is #493's finding (*a census figure that did not move is not evidence
#: that nothing moved*) reaching this ledger for the first time — and the reason that entry
#: gave for naming both sides is the reason this one does.
#:
#: The **twelfth** relation between a raise and a row, and it is the inverse of #432's: there,
#: a new module with no raise in it; here, a new module whose raises are all *below* the rows,
#: because everything the ten labels were waiting on was the window and the window is what
#: arrived. `ij1/editor.NOT_TRANSCRIBED` holds seven sentences and **not one of them is a
#: `MENU_GAPS` value** — a class of 1,817 lines whose absences are all one menu item deep.
#: **255 -> 259, and 295 and 98 both unmoved, with
#: [#494](https://github.com/aseeber/PyFiji/issues/494)** — the first landing in this ledger to
#: add modules and move **neither** other figure, and the largest module arrival it has
#: recorded:
#:
#:     new         ij1/bmp_writer.py, ij1/fits_writer.py, ij1/pnm_writer.py,
#:                 ij1/text_encoder.py
#:     new raise   none
#:     gone        none
#:
#: Four modules, four ij1 classes, and not one `raise` between them: `ij.plugin.BMP_Writer`,
#: `ij.plugin.FITS_Writer`, `ij.plugin.PNM_Writer` and `ij.io.TextEncoder` are transcribed
#: whole. #371's `ij1/spline_fitter.py` is the precedent for *one* such module and its entry
#: called the asymmetry the reading worth keeping; this is that shape four times over and with
#: no second module to dilute it.
#:
#: **The two unmoved figures are the ones to read, and they are unmoved for different
#: reasons.** `WHOLE_BODY_REFUSALS` holds at 98 because nothing whole-body arrived or left, the
#: plain case. `REFUSING_DEFS` holds at 295 for a reason this ledger has not had before: the
#: six `File ▸ Save As` arms that stopped refusing were *call sites* of
#: `FileSaver._refuse_format`, not defs of their own, and that def is still reached by the four
#: formats with a compression codec in the way. `save_as_raw_stack` was the one of the six with
#: no source `def` at all — `_make_refusal` generated it onto the class — so writing it added a
#: method this count never saw and removed nothing this count could see.
#:
#: So a landing that freed six menu rows moves the refusal figures by **zero**, which is the
#: sharpest case yet of #495's entry above (*a census figure that did not move is not evidence
#: that nothing moved*): there the two sides cancelled, here there were no sides. The
#: **thirteenth** relation between a raise and a row, and the only one where the row's freedom
#: and the raise count are unconnected — because what the six rows were waiting on was a
#: `FileInfo` assembly inside a method that keeps its refusal for four other callers.
#: **259 -> 261, 295 unmoved and 98 -> 97, with
#: [#499](https://github.com/aseeber/PyFiji/issues/499)** — the **fourteenth** relation
#: between a raise and a row, and the first where the two refusal figures move by different
#: amounts across one commit:
#:
#:     new         ui/plug_in_dialog.py, ui/color_picker.py
#:     new raise   WindowManager.get_frame
#:     gone        color_picker._refuse
#:
#: `REFUSING_DEFS` holds at 295 because those two cancel, which is #495's shape; what is new
#: is that `WHOLE_BODY_REFUSALS` does **not** also cancel, and the reason is the difference
#: the two constants exist to hold apart. `color_picker._refuse` was a docstring and a
#: `raise`, so it was in both counts. `WindowManager.get_frame`'s raise is below the
#: `nonImageList` walk and below an `if`, so it is in the first count and not in the second.
#: One commit, one exchange, two figures, and they disagree by exactly the property
#: `claim_audit.refusing_functions` is a narrower set for.
#:
#: **The arriving raise is the entry worth reading, because it is an arm that was unreachable
#: before this commit.** `WindowManager.getFrame` (`:536-550`) answers a caller who named a
#: `Dialog` with a brand-new empty `Frame("Proxy")`, and `ij1/window_manager.get_frame` said
#: in as many words that PyFiji reached neither of its two arms because *"every member of
#: `_non_image` is a top-level frame"*. `ui/plug_in_dialog.PlugInDialog` is the class that
#: makes the sentence false, so a refusal arrives in a method nobody edited the *purpose* of:
#: the gap was always there and the input that reaches it is what this ticket built. No entry
#: above this one has that shape — every earlier arriving raise was written for an arm its own
#: ticket introduced.
#:
#: And the module arithmetic is #483's and #495's two-module shape again, with the `ij1/`
#: half **absent**: `ij1/color_picker.py` already existed, so the pair here is the mechanism's
#: `ui/` class and the row's `ui/` window, and nothing arrived on the `ij1/` side at all. That
#: is what a window class landing on top of a transcription that was already written looks
#: like in this ledger, and it is why two modules and one freed row is not the ratio #495's
#: ten-label entry had.
#:
#: **[#500](https://github.com/aseeber/PyFiji/issues/500) moves `MODULES` by one and the
#: other two by nothing**, and it is the first entry in this ledger where a ticket that
#: built four menu rows left both refusal counts exactly where it found them.
#:
#:     new         ij1/system_properties.py
#:     new raises  none
#:     gone        none
#:
#: The arriving module is a **ruling**, not a transcription: three thunks over
#: `System.getProperty`, and the one thing it does for a name it has no counterpart for is
#: return `None` — which is `System.getProperty`'s own null and therefore not a refusal at
#: all. So it is the first `src/pyfiji` module to arrive with no `raise NotTranscribed` in
#: it *and* no transcription in it either. `ij1/fht.py` and `ij1/fft_math.py` (#414's
#: entry, above) arrived without raises and were arithmetic; this one is a decision with a
#: lookup table under it.
#:
#: **Nine refusals moved and no `def` did**, which is the shape four entries above have now
#: described from four directions. `ij.get_directory`'s ten unbuilt arms were never
#: separate `def`s — they were ten keys of a dict and one `raise` at the end of one chain,
#: so building all ten removed exactly one raise from one function and the function still
#: raises, on the `else`. `stack_writer.default_directory` is gone outright (its statement
#: is executable now, so there is nothing for it to hold), `avi_reader.default_path`
#: survives and returns a value, and `AVI_Reader.show_dialog` and `StackWriter.show_dialog`
#: arrive with no raise in either. Four `def`s touched, net zero in both pins.
#:
#: **That makes the #333 entry above wrong in one citation and right in its reading**, and
#: the correction belongs here rather than there. It named *"`stack_writer.default_directory`,
#: `StackWriter.run` and `TextWriter.save_text`"* as three functions that stop a caller dead
#: without being in either pin. The first of the three no longer exists and the second no
#: longer stops a caller on any path the reference takes — `StackWriter.run` reaches `:80`'s
#: `IJ.error` and returns. `TextWriter.save_text` is the one that still holds, and one
#: surviving specimen is enough for the sentence it was supporting: a function can stop a
#: caller dead and be invisible to both counts, because it *calls* `_refuse` rather than
#: raising. A citation in a ledger entry ages with the tree even when its argument does not.
#:
#: **262/295/97 UNMOVED WITH [#508](https://github.com/aseeber/PyFiji/issues/508), WHICH
#: LANDED A MECHANISM AND A MENU ROW.** The entry two hundred lines up predicted half of it
#: by name: *"`analyzer.set_default_headings` ... a public static whose entire body is
#: `_refuse("measure")` -- a function that exists only to decline -- and it is invisible to
#: both pins because it declines by **calling** the helper."* Its body writes thirty-eight
#: heading slots now and it is invisible for the opposite reason, which is the first time
#: one of this ledger's predictions has been checked by the thing it predicted about
#: *landing* rather than by another ticket adding a module.
#:
#: The other half is arithmetic and is worth writing out, because *no net change* over a
#: ticket this size is the suspicious kind of green:
#:
#:     gone   analyzer.measure (whole body), analyzer.set_default_headings (whole body),
#:            z_axis_profiler.get_hyperstack_profile, z_axis_profiler.get_z_axis_profile
#:     new    analyzer.run, analyzer.save_results, analyzer._save_stack_position,
#:            and `measure` again -- it still raises, on three selection types and a redirect
#:
#: Four `def`s stopped raising and four started, and one of the four is the *same function*
#: on both sides of the ledger. That is not a coincidence to shrug at: `measure` went from a
#: one-line whole-body refusal to a transcribed method with four guarded raises inside it,
#: which is a `def` this pin cannot tell from the one it replaced and
#: `WHOLE_BODY_REFUSALS` can — and 97 did not move either, because `save_results` and
#: `_save_stack_position` are not whole-body refusals and neither was `measure`'s
#: replacement. **Both pins are blind to the one transition this ticket is about**, and the
#: thing that is not blind to it is `command_survey`'s queue, which fell by a label, and
#: `docs/wayfinder/z-axis-profile-reference.tsv`, where 78 gated cells became compared ones.
#: A ticket whose evidence is entirely outside this file is exactly what a *model* change
#: looks like from here.
#: **262/295/97 -> 262/292/94 WITH [#509](https://github.com/aseeber/PyFiji/issues/509),
#: AND IT IS THE FIRST ENTRY IN THIS LEDGER WHERE BOTH REFUSAL PINS FALL AND NEITHER FALLS
#: BY THE NUMBER OF SITES PAID.** Thirteen `IJ.showMessage` call sites in seven modules stopped
#: refusing and these two numbers moved by 3 and 3, which is not a coincidence to shrug at —
#: it is the blind spot the #327 entry two hundred lines up predicted, measured from the
#: paying side for the first time:
#:
#:     -1 def, -1 whole body   contrast_enhancer._refuse
#:     -1 def, -1 whole body   stack_inserter._refuse
#:     -1 def, -1 whole body   gel_analyzer.GelAnalyzer.show
#:     -1 def                  macro_installer.show_dialog  (its only raise; not whole-body)
#:     +1 def                  ij.Ij.show_message           (raises; not whole-body)
#:
#:     0 either way            contrast_enhancer.equalize, stack_inserter.run x4,
#:                             xy_reader.XY_Reader.run, lut_editor.LUT_Editor.run x3,
#:                             lut_applier.LutApplier.apply
#:
#: **Ten of the thirteen sites are invisible here, and for two different reasons.** Seven
#: declined by *calling* a helper (`_refuse(19)`, `self.show(msg)`) rather than raising, which
#: is the ledger entry at `:2113-2130` exactly — *"a function can stop a caller dead and be
#: invisible to both counts, because it calls `_refuse` rather than raising"* — and that
#: entry was written about functions this file cannot see **refuse**; this is the first time
#: it has been checked on functions it cannot see **stop** refusing. The other three are
#: `def`s with more than one raise (`xy_reader.run` kept its `PolygonRoi` raise,
#: `lut_editor.run` kept two `PANEL_ABSENT` raises, `lut_applier.apply` kept seven), so the
#: `def` goes on counting at full weight while a third of its refusal surface leaves.
#:
#: **The one addition is the whole ticket.** `ij.Ij.show_message` raises on
#: `_has_application()` and prints otherwise, so the port now declines *later*, in one place
#: instead of thirteen, and on a narrower condition. `REFUSING_DEFS` can see that a `def` was
#: added and cannot see that it replaced thirteen; `WHOLE_BODY_REFUSALS` can see that it is
#: not an address and cannot see what it is instead. Both are right and neither is the
#: finding.
#:
#: Two more facts, for the same reason the entry above spent its length on this:
#:
#: * `simple_commands.SimpleCommands.refuse` is **still** a whole-body refusal and still
#:   counted, because eleven other arms call it; what left is two of its thirteen callers
#:   (`about_plugins_help` and `show_missing_plugins_message`), and a pin on `def`s cannot
#:   see a caller leave.
#: * `MODULES` is unmoved at 262 because no module was added or removed — this landing is
#:   edits inside eight existing files, which is what paying a *method* rather than a class
#:   looks like from here, and is the opposite of the shape the #327 entry predicted.
#: **262/292/94 -> 265/295/95 WITH [#510](https://github.com/aseeber/PyFiji/issues/510), AND
#: `MODULES` MOVES FOR THE FIRST TIME IN FOUR ENTRIES.** The entry above closes with *"`MODULES`
#: is unmoved at 262 because no module was added or removed — this landing is edits inside
#: eight existing files, which is what paying a **method** rather than a class looks like from
#: here"*. This one is the complement and the pin says so: three modules arrive together
#: (`image_reader`, `file_opener`, `import_dialog`) because what was paid is three ij1
#: *classes*, and every other number in this file moves by the same three.
#:
#: That coincidence is worth distrusting rather than noting, so here is the ledger and the
#: three are not the same three:
#:
#:     +1 def, +1 whole body   image_reader._refuse_strips     the six readCompressed* arms
#:     +1 def, +1 whole body   import_dialog._refuse_virtual   `Use virtual stack`, both arms
#:     +1 def                  file_opener.create_input_stream  two raises, neither alone
#:     +1 def                  file_opener.FileOpener.open      the RGB48 arm and fi.plot
#:     -1 def, -1 whole body   raw._refuse                      the row runs
#:
#: So `REFUSING_DEFS` is +4-1 and `WHOLE_BODY_REFUSALS` is +2-1, and `MODULES`' +3 is three
#: files rather than three refusals. **A landing that makes a row run adding refusing `def`s
#: is not a contradiction**, and this is the clearest case the ledger has: `ij.io.ImageReader`
#: has ten uncompressed readers and six compressed ones, and transcribing the ten is what ran
#: `Raw...` while naming the six is what the ten are honest about. A port that had written the
#: compressed arms as silent fall-throughs would have moved these pins the other way and been
#: worse.
#:
#: **`file_info_virtual_stack._refuse` is unmoved and its sentence is not**, which neither pin
#: can see. That row re-filed from `ij.io.FileOpener` to `TiffDecoder.getTiffInfo` — a
#: mechanism one call *above* the class this ticket built — and from here it is the same
#: `def` raising the same way. `command_survey`'s queue is what moved, by two labels.
#: **[#517](https://github.com/aseeber/PyFiji/issues/517) is `-1` and `-1` on one `def`**, and
#: it is the cleanest reading either pin has had: `file_saver.FileSaver.save` was a whole-body
#: refusal and is now `File ▸ Save`'s thirteen statements, so it leaves both counts at once
#: and nothing else moves. `MODULES` is unmoved at 265 because the ticket added no file — the
#: dispatcher went into `ij.py`, the re-entry into `executer.py` and the two writer statics
#: into `file_saver.py`, all beside what was already there.
#:
#: **What that `-1`/`-1` hides is five new `def`s that raise nothing**, which is the shape
#: this file's ledger above says to distrust the other way round: `Ij.save_as`,
#: `Ij.save_as_tiff`, `update_extension`, `executer.run_with_options` and `Roi.end_paste` are
#: all transcriptions, and `file_saver.jpeg_writer_save`/`gif_writer_save` are two more that
#: *delegate* to a refusal rather than raising one. A `def` that calls a refusing method is
#: invisible to both pins by construction — they read bodies for `raise`, not call graphs —
#: so a port could grow a whole layer of pass-through doors without either number moving.
#: Named here because it is the first landing to add two on purpose, and the reason they are
#: pass-throughs is in `file_saver.jpeg_writer_save`'s own docstring: one sentence per
#: format, raised where the format is decided.
#: **[#519](https://github.com/aseeber/PyFiji/issues/519) moves all three and it is the
#: first landing where every one of the three moves *up* while three labels start running.**
#: `MODULES` 265 -> 266 is one file, `ij1/image_roi.py`; the other two are its four refusing
#: `def`s, and the ledger is exact:
#:
#:     +1 def, +1 whole body   image_roi.draw                   ImageRoi.java:34-58, Java2D
#:     +1 def, +1 whole body   image_roi.get_serialized_image   FileSaver.serialize
#:     +1 def                  image_roi.set_zero_transparent   the `:97` guard's body
#:     +1 def                  image_roi.get_processor          the `:136-137` else arm
#:
#: So `REFUSING_DEFS` is +4 and `WHOLE_BODY_REFUSALS` +2, and the two that are *not* whole
#: bodies are the two that matter: both are ij1's own guards transcribed with their bodies
#: named, and on every path either measured row takes, **neither guard is true**.
#: `setZeroTransparent(false)` on a ROI whose flag is already false reaches nothing
#: (`OverlayCommands.java:239`, `ImageRoi.java:97`), and `getProcessor` on a ROI built from
#: a processor returns it at `:133-134`. A reader taking `+4 refusing defs` as *"four more
#: things a row can hit"* would be wrong about half of them, which is the ledger above's
#: lesson from the other direction: the `ImageReader` entry says a landing can add refusals
#: while running a row, and this one says a refusal can be added at a line no row reaches.
#:
#: **The ratio is the finding worth recording.** Three rows left the mechanism queue and the
#: port grew four refusals doing it — because `ImageRoi` is 151 lines of which the measured
#: path is six. A port that had written `draw` as a no-op and `getSerializedImage` as
#: `b""` would show `+0 refusing defs` for the same three rows and be strictly worse, and
#: neither pin here can tell those two ports apart. `silent_arms`' `ROW_EXPOSURE` is the
#: one that can, and it moved by the same landing.
#: **[#518](https://github.com/aseeber/PyFiji/issues/518) is `+1` on one pin and `0` on the
#: other two, and the one that does not move is the finding.** Two rows left the mechanism
#: queue — `Image ▸ Overlay ▸ Measure Overlay` and `Process ▸ Math ▸ NaN Background` — and
#: the ledger is:
#:
#:     +1 def, +0 whole body   overlay_commands.measure      the `:73` PointRoi.crop arm
#:     +0                      image_math.ImageMath.run      `nan` left NOT_TRANSCRIBED;
#:                                                           `gamma` and `macro` still raise
#:                                                           from the same `def`
#:
#: So a row can leave the queue and move **neither** pin, which no earlier entry here has
#: said out loud: `NaN Background` was a `MENU_GAPS` label answered by a table lookup inside
#: a `def` that keeps refusing for two other args, and `image_math._set_background_to_nan` is
#: twenty transcribed statements that raise nothing at all. A reader watching these three
#: numbers for *work landing* would have seen `+1 refusing def` and read it as the port
#: getting one notch less finished.
#:
#: `WHOLE_BODY_REFUSALS` holding at 96 while `REFUSING_DEFS` goes to 299 is the ordinary
#: shape — `measure` is a built row with one guarded raise in it, `add_selection`'s third
#: sibling — and `MODULES` holds at 266 because both rows were built inside files that
#: already existed.
#: **[#525](https://github.com/aseeber/PyFiji/issues/525) is `0`, `0` and `-1`**, and the two
#: that do not move are the entry. Two rows left the mechanism queue —
#: `Edit ▸ Selection ▸ Enlarge...` and `Image ▸ Properties...` — and the ledger is a swap:
#:
#:     -1 def, -1 whole body   generic_dialog.GenericDialog.add_to_same_row   built
#:     +1 def, +0 whole body   roi_enlarger.RoiEnlarger.dialog_item_changed   the `:102` arm
#:
#: `REFUSING_DEFS` holding at 299 across a landing of two rows is the shape #518's entry
#: described from the other side: there a row left the queue and moved neither pin, and here
#: two rows leave while one refusal is paid and one is *written*. The written one is
#: `specify_roi.SpecifyROI.dialog_item_changed`'s twin — a listener whose `e != null` branch
#: is refused by name rather than written as dead code — so building a row can add a refusal
#: at a line **no PyFiji dialog can reach**, because nothing in `ui/` calls
#: `generic_dialog.notify_listeners` at all.
#:
#: **The whole-body `-1` is #314's entry closing**, 1,650 lines up: that one recorded
#: `add_to_same_row` arriving as *"a `def` that is an address — #363's shape"*, in a shared
#: module backing no row, and noted that `roi_enlarger.MENU_GAPS` was where the row said so.
#: Both halves retire together. **`generic_dialog` keeps the other whole-body refusal of that
#: pair** (`add_text_areas`, #301's entry above), and the two are now a worked example of a
#: distinction neither pin can draw: one of the two `def`s was ten statements of
#: `GridBagConstraints` arithmetic inside a class this port had already transcribed, and the
#: other is a `java.awt.TextArea` with no row in `docs/wayfinder/awt-peer-metrics.tsv`. They
#: were the same shape here for 211 tickets.
#:
#: `MODULES` holds at 266 because the ticket added no file, and the three new `def`s it did
#: add — `roi_enlarger.rescaled_field`, `roi_enlarger.RoiEnlarger.update_warning` and
#: `generic_dialog.column_count` — raise nothing, so they are invisible to all three pins.
#: #517's entry above is the standing note on that blind spot.
#: **[#527](https://github.com/aseeber/PyFiji/issues/527) is `0`, `+1` and `0`**, and it is
#: the first entry in this ledger where `REFUSING_DEFS` goes **up on the ticket that
#: emptied a module's `MENU_GAPS`**. `Edit ▸ Paste` left the mechanism queue and
#: `ij1/clipboard.py`'s gap table went from one entry to none; the refusal did not go
#: anywhere, it moved **inwards**, from in front of the row to inside the method:
#:
#:     +1 def, +0 whole body   image_plus.ImagePlus.paste   the `:2987-2990` clicked arm
#:     -1 label                clipboard.MENU_GAPS          emptied
#:
#: `WHOLE_BODY_REFUSALS` holds at 95 because `paste` is a transcribed method with one
#: guarded raise in it — `measure`'s shape from #518's entry — and `MODULES` holds because
#: the method went into a file that already existed.
#:
#: **What this pin can say that the queue cannot.** `command_survey`'s vocabulary lost
#: `a floating paste selection` in the same commit, because no row waits on it any more;
#: this pin gained the very same mechanism, because a `do_command` click still reaches it.
#: So the two instruments disagree about whether anything is missing, and both are right:
#: one counts *rows blocked* and the other counts *refusals present*. That is the clearest
#: separation of the two questions this ledger has recorded, and it is the reason the
#: retirement over there is not a claim that the canvas behaviour was built.
#: **[#529](https://github.com/aseeber/PyFiji/issues/529) is `0`, `-1` and `-1`**, which is
#: the exact inverse of the entry above it and is only the **second** time
#: `WHOLE_BODY_REFUSALS` has fallen in this ledger's history (#302's `20 -> 19` was the
#: first, 2,100 lines up):
#:
#:     -1 def, -1 whole body   imagej_updater._refuse   `Help ▸ Refresh Menus` runs
#:
#: One `def` and one whole body are **the same `def`**, which is what a landing looks like
#: when the module's refusal was written as `profiler._refuse`'s one-raiser idiom: the
#: class door and the row door said one sentence through one function, so paying the row
#: deletes the function rather than narrowing it. Compare the entry above, where a landing
#: *added* a refusal because `clipboard`'s was inside a method that stayed.
#:
#: **`MODULES` holds at 266 and that is worth a sentence here, because the ticket did add a
#: class.** `imagej_updater.ImageJ_Updater` is new — `executer.register` wants a factory it
#: can call, so a module that registers a row has to offer one — but it went into the file
#: that already held the two functions, so the file census cannot see it. That is #517's
#: standing note on this pin's blind spot reached from a third direction: the first two were
#: new `def`s that raise nothing and a module-level door a `(class, method)` join cannot see,
#: and this one is a whole new *class* inside an existing file.
#:
#: **And the pin that did not move is the one a reader would expect to.** `ij1/plugin_installer.py`
#: keeps both of its raises — `Plugins ▸ Install... ` is still refusing — but the *reason*
#: under them stopped being an absence and became a ruling nobody has taken. A refusal count
#: cannot tell those apart, and nothing here should try: `command_survey.MECHANISM_NAMES`
#: carries that distinction in the name itself, which is where it is visible.
#: **[#528](https://github.com/aseeber/PyFiji/issues/528) is `0`, `-2` and `-2`**, derived
#: against the base tree rather than attributed — `left: [text_file_reader._refuse,
#: text_writer._refuse]`, `arrived: []`, `flipped: []`:
#:
#:     -2 defs, -2 whole bodies   two `_refuse`s   `Text File... ` and `Text...` run
#:
#: The entry directly above was `0, -1, -1` on **one** `def` for the same reason, and this is
#: that shape doubled: both modules wrote their refusal as `profiler._refuse`'s
#: one-raiser idiom, so the class door and the row door said one sentence through one
#: function and paying the row deletes the function rather than narrowing it. Two tickets in
#: a row have now fallen here, where `WHOLE_BODY_REFUSALS` had fallen **twice in its whole
#: history** before them (#302 and #529).
#:
#: **And this is the first entry where the two pins fall together by more than one while the
#: *other* instruments disagree about the size of the landing.** `command_survey`'s queue
#: falls by two, which matches; `mechanism-reach.tsv` is **byte-identical**, 0 rows in and 0
#: out, because the two labels named an entry twenty other labels still name and that asset
#: is keyed on mechanisms rather than on rows; and the barrier census in
#: `tests/test_text_window.py` moves `refuses` **up** by one, because `TextPanel.save_as`
#: reaches `save_dialog._save`'s `NotTranscribed`. Four pins, four different answers, and the
#: one that is wrong about the work is none of them: each is counting a different population.
#:
#: **`MODULES` holds at 266 against three new methods on two existing classes and three new
#: module functions**, which is the blind spot the three entries above record, reached a
#: fourth time and in the plainest way yet — this ticket added no file at all.
#:
#: **And then it moved, 266 -> 267, on a file that is not under `ij1/` at all**
#: ([#526](https://github.com/aseeber/PyFiji/issues/526)). `src/pyfiji/raster_painter.py` is
#: the third implementation of `pyfiji.painter.Painter` and sits beside the protocol rather
#: than inside the transcription, so the pin that four consecutive tickets could not move by
#: adding methods moved on the first ticket that added an **adapter**. The blind spot those
#: four entries record is therefore narrower than they said: this census counts *files*, and
#: the kind of file a landing adds is decided by where the seam is, not by how much code it
#: is. Six new `NotTranscribed` raisers arrive with it and the row that gated them **runs**,
#: which is `REFUSING_DEFS` 297 -> 301 reading the opposite way from the queue for the
#: second ticket running — a built row whose shapes are measured can refuse in more places
#: than the refusal it replaced, and the four net are `RasterPainter`'s five primitives plus
#: `roi.draw_roi`'s type fork, less two sentences that were whole-body refusals before.
#:
#: **267 -> 268 with [#536](https://github.com/aseeber/PyFiji/issues/536), and the other two
#: pins do not move at all** — the first entry in this ledger where a whole new `ij1/` file
#: lands and `REFUSING_DEFS` holds. `src/pyfiji/ij1/non_blocking_generic_dialog.py` is six
#: `def`s and **not one of them raises**: the class's three named absences are a status-bar
#: flag with no writer here, a static with no reader, and a field with no writer, and the one
#: refusal the ticket kept is the sentence that was already inside
#: `gui.new_non_blocking_dialog` and stayed there, narrowed from the whole subclass to the
#: single statement `GUI.java:289` writes. So a module arrived carrying no raiser, which is
#: the exact complement of #526's entry above — there a file arrived carrying six.
#:
#: The barrier census moves `built` 735 -> 739 and `refuses` 764 -> 768 on **eight arrivals
#: and no departures**, derived against a worktree of the base commit rather than attributed:
#:
#:     built     GenericDialog.set_modal, GenericDialog.get_title,
#:               NonBlockingGenericDialog.add_to_window_menu,
#:               NonBlockingGenericDialog.window_activated
#:     refuses   NonBlockingGenericDialog.<init>, .show_dialog, .dispose, .dismissed
#:
#: and the four on the right are worth reading before they are believed: each of them calls a
#: `GenericDialog` method, and `GenericDialog` has `add_slider` and `add_text_areas` in it.
#: **A subclass of a class that refuses anywhere reads `refuses` in its entirety**, however
#: little of the superclass it touches — which is this walk's coarseness arriving from a
#: direction the ledger has not had, inheritance, where every earlier entry got there by a
#: call. Nothing a row can hit changed: no row reaches this class at all (its own module
#: docstring is the measurement), and the four verdicts would be identical if the subclass
#: were empty.
#: **[#537](https://github.com/aseeber/PyFiji/issues/537) is `+1`, `+6` and `0`**, derived
#: against a worktree of the base commit — `arrived: [overlay_commands.to_roi_manager,
#: RoiManager._add_roi, ._refuse_verb, .action_performed, .add, .close, .delete]`,
#: `left: [RoiManager.run]`:
#:
#:     +1 module    src/pyfiji/ui/roi_manager.py   the frame, under ADR 0009's split
#:     +7 / -1 defs  the ladder replacing the door
#:      0 whole bodies  `_refuse_verb` arrived as one, `run` left as one
#:
#: **This is the first entry in this ledger where `WHOLE_BODY_REFUSALS` holds because a
#: whole-body refusal was *swapped*, not because none moved.** `RoiManager.run` was the
#: single-raise door #301 argued for — a `def` that is an address, deliberately not a call
#: into a `_refuse` helper, so that this walk would seal on it — and paying the row deleted
#: it. What took its place is `RoiManager._refuse_verb`, a one-raise `def` the thirty-one-arm
#: `runCommand` ladder looks a verb up in, which is the same shape serving the opposite
#: purpose: #529's and #528's entries above watched that idiom *leave* when a row landed, and
#: here a landing row brings one in. The pin reading `92` both times says nothing about
#: either, which is the honest limit of a count: a class door closing and twenty-two verb
#: doors opening is one subtraction and one addition to this census.
#:
#: **`MODULES` moves on a `ui/` file for the second time**, after #526's
#: `raster_painter.py`, and for ADR 0009's reason rather than for a seam's: `ij1/` may not
#: import Qt, so a `PlugInFrame` subclass that is also an `ArrayList` is one object in ij1
#: and two files here. Every blind-spot note above is about a landing that added *no* file;
#: this one could not have avoided adding one.
#:
#: **And `REFUSING_DEFS` rises by six on the commit that makes three rows run**, which is
#: #526's reading reached a third time and the sharpest instance of it: `ij.plugin.frame.
#: RoiManager` is 2,987 lines and the landing builds nine of its methods, so **six** of the
#: seven arrivals are inside this class and every one of them is a *built* method naming the
#: statement it cannot reach: `add`'s shift arm (`addAndDraw`, `:537-549`) and alt arm,
#: `_add_roi`'s `promptForName` (`:409`), `delete`'s `ij.gui.YesNoCancelDialog` (`:562`),
#: `close`'s *Save the N displayed ROIs as an overlay?* dialog (`:2672-2679`),
#: `action_performed`'s `BUTTON_REFUSALS` lookup, and `_refuse_verb`. A row that runs refuses
#: in more places than the refusal it replaced, because a refusal at the door says one thing
#: and a built method says it once per statement it cannot reach.
#:
#: **[#535](https://github.com/aseeber/PyFiji/issues/535) moves `MODULES` by two and the
#: other two by NOTHING AT ALL**, on a landing that makes two rows run, deletes two whole
#: `NOT_TRANSCRIBED_SENTENCE`s and names five fresh absences. It is the first entry in this
#: ledger where a mechanism lands and both refusal pins hold, and the cause is a property of
#: the derivation rather than of the work: this pin counts defs with a **literal `raise`** in
#: the body, and every absence the ticket names routes through `channels._refuse` or
#: `frame_commands._refuse`, two module-level raisers that were already in the 306.
#:
#: The two rows' old class-door refusals were never in it either, for the same reason —
#: `Channels.run`'s body was `_refuse()`, a *call*. So deleting two refusals and adding five
#: subtracts nothing and adds nothing, and the number is **right**: the tree has exactly as
#: many places that spell `raise NotTranscribed` as it did before.
#:
#: **It took a defect to find that out.** The first draft of `ui/channels.py` spelled the
#: *Help* button's refusal inline, and this pin went to 307 and `WHOLE_BODY_REFUSALS` to 93 —
#: the only movement either had. That is a real signal and it was pointing at a real fault:
#: `ij1/channels._refuse`'s docstring says it is the module's one raiser, and a `ui/` file
#: raising on its own behalf would have been the only one in the tree whose `ij1/` sibling
#: already had one. The sentence became `channels.HTML_DIALOG_SENTENCE` and the pin went
#: back to 306. **So the thing this pin is sensitive to is the spelling of a refusal and not
#: the count of absences**, which the six-arrival entry above reads as a measurement of a
#: class's size and is at least as much a measurement of how its author chose to raise.
#:
#: **`MODULES` moves on a `ui/` file for the third time**, after #526's `raster_painter.py`
#: and #537's `roi_manager.py`, and for #537's reason rather than #526's: ADR 0009 forbids
#: `ij1/` from importing Qt, so each of these two subclass bodies is one object in ij1 and two
#: files here. Two files for two rows is this pin's cleanest reading yet, and it is the one
#: landing where the blind-spot notes above do not apply in either direction — nothing was
#: added inside an existing file and nothing was added outside `src/pyfiji`.
#: **[#539](https://github.com/aseeber/PyFiji/issues/539) is `0`, `-1`, `0`, and it is the
#: smallest move this ledger has recorded on a commit that makes a row run.** Derived by
#: **stashing the whole diff** and re-running against the base tree — #543's arrangement,
#: cheaper than a worktree here because nothing under `build/` is read: `arrived: []`,
#: `left: [RoiDefaultsDialog.dialog_item_changed]`, flipped none. `MODULES` holds at 271 against
#: three new `def`s in `ij1/` — `toolbar.tool_index`, `toolbar.get_instance`,
#: `toolbar.repaint_tool`, all three inside `src/pyfiji/ij1/toolbar.py`, with a fourth,
#: `ui/toolbar.Toolbar.repaint_button`, on the far side of the seam in a file this walk
#: already had — which is the blind spot's **sixth**
#: direction and the one that prices it most cheaply: the mechanism was a method of a class
#: this port already had a file for, so there was nowhere else for it to go. #538's entry
#: made the same observation about four registries in five existing files; this is one method
#: in one.
#:
#: **`REFUSING_DEFS` falls by one and `WHOLE_BODY_REFUSALS` holds**, and the two separate
#: because the raise that left was *inline*, the last statement of a nine-statement transcription, so it was in
#: the 306 and never in the 92. Read against #535's finding directly above — *the thing this
#: pin is sensitive to is the spelling of a refusal and not the count of absences* — this
#: landing is that sentence's positive control: **one absence was paid and the pin moved by
#: exactly one**, because that absence happened to have been spelled as its own `raise`
#: rather than routed through a module-level `_refuse`. Had `roi_defaults_dialog` followed
#: `profiler._refuse`'s one-raiser contract the way `channels` does, paying the same
#: mechanism would have moved this pin by **zero**. The pin is a census of spellings; the
#: queue is the census of absences.
#:
#: The barrier census moves `built` and `refuses` by **nothing at all**, 760 and 802 both
#: sides, on a commit that makes a row run — where #537's moved by 21 and 34 and #541's by
#: 4 and 4. The three new `toolbar` defs call
#: `roi.get_color`, a dict lookup and a listener, and none of the three reaches a refusal —
#: so they join `built` — while the walk already read `toolbar.draw_toolbar` and its
#: neighbours as built, and `RoiDefaultsDialog.dialog_item_changed` went from *refuses*
#: (its own inline raise) to *refuses* (`gd.get_next_choice` reaches `GenericDialog`, which
#: has `add_slider` in it — #541's inheritance coarseness arriving through a plain call).
#: **A row can start running with this census byte-identical**, and that is the clearest
#: statement available that `built`/`refuses` is a reading of what a static walk can clear
#: and not of what a click can do.
#: **And then all three held but one** ([#538](https://github.com/aseeber/PyFiji/issues/538)),
#: on a landing that built four listener registries, eleven of ij1's thirty-eight firing
#: sites and **twenty-three new `def`s against one removed** (3,941 -> 3,963, derived off the
#: two graphs rather than off the diff, which counts a changed signature as an arrival).
#: `MODULES` does not move because ij1 keeps each registry in the class that owns it, so all
#: twenty-three went into six files that already existed — `ij1/event_listener.py`,
#: `executer.py`, `ij.py`, `image_plus.py`, `roi.py` and `ui/frame_commands.py` — which is
#: the blind spot's **seventh** direction and the one that prices it at its widest: the entry
#: directly above records one method in one file, and this one records four registries across
#: four classes plus a window's subscription in a fifth file, and the pin cannot tell those
#: two apart.
#: `REFUSING_DEFS` does not move because `event_listener._refuse` left and
#: `EventListener.event_occurred` arrived **in the same file on the same commit**, one whole
#: body out and one single arm in; so `WHOLE_BODY_REFUSALS` falls alone, 92 -> 91, which is
#: the cleanest separation this trio has produced. Derived against a worktree of the base
#: tree rather than attributed: `left: ['ij1/event_listener.py:_refuse']`,
#: `arrived: ['ij1/event_listener.py:EventListener.event_occurred']`, `flipped: []`.
#:
#: **Read against #539 directly above, the pair settles what `REFUSING_DEFS` holding means.**
#: That entry is the positive control for #535 — one absence paid, spelled inline, pin `-1`.
#: This one is a whole class's refusal paid and a narrower one written in the same file, pin
#: `0`. So the three ways this pin can read zero are now all on the record: nothing was
#: added (#536), what was added routed through an existing `_refuse` (#535), and one `def`
#: left while one arrived (#538). None of the three is *"no refusal moved"*, and only the
#: derivation can say which it was.
#:
#: **[#548](https://github.com/aseeber/PyFiji/issues/548) is `+1, -2, -2`, and the barrier
#: census beside it moves by exactly one method in one direction** — derived, not assumed: a
#: `Graph` built over `git archive HEAD src/pyfiji` and one over the worktree give
#: `arrived: []`, `left: []`, `flipped: [(('Rotator', 'draw_grid_lines'), 'refuses',
#: 'built')]`, with `built` 767 -> 768 and `refuses` 803 -> 802.
#:
#: **Two whole-body refusals left and the census noticed one of them**, which is the entry's
#: whole reading. `ij1/grid._refuse` and `Rotator.draw_grid_lines`' raise are the two, and
#: they are the mechanism's two sites: one is the row that waited on `ij.gui.ShapeRoi` and the
#: other is a method of a different class whose refusal named the same absence and nothing
#: else. `Rotator.draw_grid_lines` flips because every call under it now resolves clean.
#: `Grid.drawGrid` **does not**, and it is the method the ticket rewrote — nine statements in
#: place of one `_refuse()` — reading `refuses` on both sides with **290 refusals behind it**,
#: nearest `ij1/image_roi.py:335`'s `draw`. The null arm's `self.imp.draw()` is the call, this
#: walk resolves a call by its bare method name, and `ImagePlus.draw` therefore reaches
#: `ImageRoi.draw`'s Java2D refusal — a **cross-class homonym**, #538's `notify_listeners`
#: finding again and from the other end: there the homonym *moved* a method from `built` to
#: `refuses` on one new statement, here it holds one at `refuses` across a landing that
#: deleted its only raise. The statement that gates it has been in `Grid.drawGrid`'s null arm
#: since #367 and the refusal it reaches arrived at #519, so the method whose row runs is
#: invisible here and the method no row reaches is the one that moved.
#:
#: `MODULES` 271 -> 272 for the eighth direction the blind spot has: `ij1/shape_roi.py` is a
#: whole new file for a class ij1 has 1,212 lines of, and the pin reads the same `+1` it reads
#: for a four-statement constructor (#541). `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` fall
#: **together and by two**, 305 -> 303 and 91 -> 89, which is the shape #538's entry above
#: calls the *cleanest separation this trio has produced* seen from its complement: two whole
#: bodies left and **nothing arrived**, because `ij1/shape_roi.py` contains no `raise` at all.
#: A module built to retire a mechanism name can be a module with no refusal in it, and that is
#: the one combination the three ways-to-read-zero list in the entry above did not cover —
#: those were three ways for the pin to read **0**, and this is the first landing where whole
#: bodies left and the file that replaced them brought none.
#:
#: **[#545](https://github.com/aseeber/PyFiji/issues/545) is `0, 0, -1`, and the flat
#: `REFUSING_DEFS` beside a falling `WHOLE_BODY_REFUSALS` is a *fifth* way for that pin to
#: hold** — one more than #538's entry closed the set at. `GenericDialog.add_slider` stopped
#: being a whole-body refusal by being built, which is `-1` on the narrow pin and should have
#: been `-1` on the wide one; it reads `0` because the same commit added
#: `generic_dialog.text_area_size`, which raises when asked for a font size the peer sweep
#: did not cover. **So a method that stopped refusing was replaced, in the same file on the
#: same commit, by a measurer that refuses off the end of its own table** — and the two are
#: not the same kind of absence at all. The four ways #538 and #548 enumerated were all about
#: *where the raise is written*: nothing added, routed through an existing raiser, one out and
#: one in, two out and none in. This one is about **what the raise means**: the departing one
#: said *PyFiji cannot do this*, and the arriving one says *this table does not go that far*.
#: A census of spellings cannot tell them apart and the number is, as ever, not the reading.
#:
#: `MODULES` holds at 272 against 3,967 defs (3,963 -> 3,967, four arriving: `scrollbar_size`,
#: `text_area_size`, `slider_columns` and nothing else, with `add_slider` rewritten rather
#: than added), the blind spot's eighth direction and the cheapest yet — a mechanism paid
#: entirely inside a file the port already had, with no new module and no new class.
#: **[#546](https://github.com/aseeber/PyFiji/issues/546) is `+1, +3, 0`, and the barrier
#: census beside it is `built` **flat** with `refuses` **up one** — on the commit that makes
#: `File ▸ Save As ▸ ZIP...` run.** Derived the usual way, a `Graph` over
#: `git archive HEAD src/pyfiji` against one over the worktree: `arrived:
#: [('FileSaver', '_encode_zip_to')]`, `left: []`, **`flipped: []`**, with `built` 769 -> 769
#: and `refuses` 801 -> 802.
#:
#: **`FileSaver.save_as_zip` reads `refuses` on both sides and the row runs**, which is the
#: sharpest specimen this ledger has of what the two numbers measure. Before the landing that
#: method was `get_path` and a call into `_refuse_format`; after it, it is thirty statements
#: of transcription with one `raise` on an arm no click reaches — `fi.virtualStack`, which
#: wants the four `write*VirtualStack` arms `ij1/image_writer.py` declines and which
#: `save_as_tiff_stack` has stopped at since #89. A census asking *is any refusal reachable
#: inside this body* cannot tell a method that is nothing but a refusal from a method that
#: refuses on a branch, and this tool's own header names `file_saver.save_as_tiff` as the
#: example of the second; `save_as_zip` is now the one that **changed from the first into the
#: second without moving**.
#:
#: The `+1` is a helper rather than a method of ij1's: `_encode_zip_to` is `_encode_to` with a
#: stream in the middle, it reads `refuses` for the same reason `_encode_to` does — everything
#: `TiffEncoder.write` can reach — and it joins the population because the walk counts a
#: class's own `def`s. So on this commit the barrier census moved **only** by a private method
#: the landing introduced, and by nothing a user could click.
#:
#: `MODULES` 272 -> 273, the blind spot's ninth direction and the one #549's `shape_roi` entry
#: was the complement of: **a new module that brings refusals with it**, two of the three.
#: `REFUSING_DEFS` 303 -> 306 is the largest arrival this pin has had in a landing, and all
#: three are named — `FileSaver.save_as_zip` (the virtual-stack arm above),
#: `ZipOutputStream.put_next_entry` (`STORED`, and a method that is not `DEFLATED` either) and
#: `ZipOutputStream._refuse_zip64`. **A pin that rises on a landing is not a regression here
#: and the reason is worth stating**, because every earlier entry in this ledger read a rise
#: as debt: a transcription that stops at the edge of what a reference grades is a *narrower*
#: absence than the whole-body refusal it replaced, and three narrow ones in place of one wide
#: one is the trade #545's fifth-way entry described from the other side. `WHOLE_BODY_REFUSALS`
#: holds at 88 and is the pin that says so — none of the three arrivals is a whole body.
#: [#547](https://github.com/aseeber/PyFiji/issues/547) is `+1, -1, -1`, which is **#548's
#: `+1, -2, -2` at one def instead of two** and the simplest shape this trio can take: one
#: whole-body refusal became a transcription, so the two refusal pins lose the **same single
#: def** and the module count rises for the file the landing added. #548's two defs were two
#: methods in two files; here `sync_windows.SyncWindows.run` is both falls by itself, and the
#: new module — `ui/sync_windows.py` — contains no `raise NotTranscribed` at all, so nothing
#: arrives at either refusal pin to offset the departure.
#:
#: **`MODULES` moves by the route #535 and #537 already recorded and nothing is new about
#: it**, which is worth an entry only because it is the first repeat: ADR 0009 forbids `ij1/`
#: to import Qt, so a `PlugInFrame` subclass body is one object in ij1 and two files here, and
#: the `ij1/` half of this one already existed as a refusal module. So the landing's only new
#: file is the widget. Ten entries in, the reading has not changed since #538 fixed it: this
#: number counts **files**, and where a transcription goes is decided by where ij1 keeps the
#: state and by what ADR 0009 will let a layer import.
#: [#556](https://github.com/aseeber/PyFiji/issues/556) is `0, -1, -1`, and it is the
#: **simplest shape this trio has ever taken**: one def left, nothing arrived, no file moved.
#: `rank_filters._refuse` is that def, and it is both falls — the module's last gap went to
#: `MENU_ROWS` on the commit that built `ImagePlus.getRawStatistics`, so the single raiser had
#: nothing left to raise and went with it. Derived against a worktree of the base commit as
#: `refusing left: [('ij1/rank_filters.py', '_refuse')]`, `arrived: []`, and the same pair for
#: the whole-body set.
#:
#: **`MODULES` holds at 274 against three new defs, which is the blind spot's *tenth*
#: direction and the second measurement of #538's reading**: a landing that builds two
#: mechanisms across five files adds no file at all, because every one of the five already
#: existed. #538's was 23 new defs in six existing files; this is three in three. The number
#: counts files and nothing else, and two tickets now say so from the same side.
#:
#: **The barrier census moves `built` 769 -> 770 and `refuses` 803 -> 805 — by three
#: ARRIVALS and ZERO FLIPS — on the commit that makes two rows run.** Derived the usual way,
#: a `Graph` over `git archive HEAD src/pyfiji` against one over the worktree: `arrived:
#: [('ImageMath', '_get_gamma_value'), ('ImageMath', 'previewing'), ('ImagePlus',
#: 'get_raw_statistics')]`, `left: []`, **`flipped: []`**.
#:
#: So *both* rows' own methods read `refuses` on both sides, and this is the fourth
#: consecutive landing where that happens (#546, #548, #552, this). `RankFilters.show_dialog`
#: lost its only `raise` and did **not** flip, because `get_raw_statistics` reaches
#: `image_statistics.get_statistics`' option-word refusal and `plugin_filter_runner.mask_of`'s
#: polygon arm; `ImageMath.run` keeps its `macro` arm. **A method can stop containing a
#: refusal and still not become a barrier**, which is the thing the two numbers measure and
#: the reason this ledger derives them rather than reading the totals.
#:
#: One of the three arrivals is `built` and it is the smallest: `ImageMath.previewing` is
#: `gd is not None and gd.is_preview_active()`, two attribute reads and no call that can
#: refuse. The other two are a dialog builder and a statistics door, and both reach something
#: declined further down. **The +1 is therefore a predicate, not a row** — which is the same
#: reading #546's entry gave for its own `+0`, arrived at from the other side.
#: [#554](https://github.com/aseeber/PyFiji/issues/554) is `+1, 0, 0` on the commit that
#: makes **three** rows run, and the two refusal pins holding across fifty-six new `def`s
#: (4052 -> 4108) is the plainest statement this ledger has that they count *raises* and not
#: work: `ij1/contrast_adjuster.py` keeps exactly one `raise NotTranscribed`, in `_refuse`,
#: where before the landing it had the same one — the four arms it now declines are four
#: keys of one table read by one raiser, and `ui/contrast_adjuster.py` raises nothing at all
#: because it calls that raiser across the layer. A module can go from refusing a whole row
#: to refusing four branches inside a running one without either number moving.
#:
#: **`MODULES` 274 -> 275 by #547's route exactly**, which is now the third repeat: ADR 0009
#: forbids `ij1/` to import Qt, so a `PlugInDialog` subclass body is one object in ij1 and
#: two files here, and the `ij1/` half already existed. Eleven entries in, the blind spot has
#: stopped producing new directions.
#:
#: **The barrier census moves `built` 774 -> 773 and `refuses` 805 -> 806 BY ONE FLIP AND NO
#: ARRIVALS**, derived the usual way, a `Graph` over `git archive HEAD src/pyfiji` against one
#: over the worktree: `arrived: []`, `left: []`,
#: `flipped: [(('Convolver', 'setup'), 'built', 'refuses')]`. The ticket's own method does not
#: appear — `ContrastAdjuster.run` reads `refuses` on **both** sides, a whole-body raise
#: before and a transcription whose `instance.close()` resolves by bare name into a pool
#: holding `RoiManager.close` after, which is #546's, #548's, #552's and #556's verdict
#: reached a fifth time.
#:
#: **And the method that moved is the one method this landing transcribed *because nothing
#: calls it*.** `ContrastAdjuster.updateAndDraw` (`:1207-1210`) has no caller anywhere in
#: ij1's tree — `tests/test_contrast_adjuster.py` re-greps for one — so it was written for
#: completeness, and it took the name `update_and_draw` from a pool that had held exactly one
#: `def` since `ImagePlus`'s. `Convolver.setup` calls `update_and_draw` as a loose attribute;
#: the pool is two now, the new member reaches `to_front` and a `marshal()` this walk cannot
#: follow past, and a method in a file this ticket never opened stopped being a barrier.
#:
#: That is #538's and #548's cross-class homonym a **third** time, and the first where the
#: homonym was added deliberately and with its caller-lessness written down. The sharpening
#: is that the risk is not proportional to how much a landing builds: fifty-six defs arrived
#: and the one that moved this census is the one with no caller on either side of the port.
#: **`MODULES` 275 -> 276 by #547's route a FOURTH time**, which has now stopped being
#: evidence of anything: ADR 0009 forbids `ij1/` to import Qt, so a `PlugInDialog` subclass is
#: one object in ij1 and two files here. Twelve entries in, the blind spot is priced.
#:
#: **`WHOLE_BODY_REFUSALS` 86 -> 85 with `REFUSING_DEFS` FLAT at 304**, which is a shape this
#: trio has not taken before: the wide pin holds while the narrow one falls, so what moved is
#: *where* a raise sits in its body and not how many raises there are. Enumerated —
#: `ThresholdAdjuster.run` and `auto_thresholder.get_threshold` each stopped being a bare
#: `raise` and became a body with one in it (-2), and `threshold_adjuster._refuse` arrived as
#: a bare one (+1). The +1/-2 nets to -1 on the narrow pin and to 0 on the wide one because
#: all three still raise, which is the plainest statement this ledger has of the difference
#: between the two predicates.
#:
#: **The barrier census moves `built` 773 -> 780 and `refuses` 806 -> 810**, derived the usual
#: way, a run of `transcribed_methods()` against a `git worktree` of HEAD: `arrived` is
#: **eleven** and every one of them is an `ImagePlus` method (seven built, four refusing),
#: `left: []`, and `flipped` is five.
#:
#: **AND THREE OF THE FIVE FLIPS ARE IN CLASSES THIS TICKET NEVER OPENED, FOR ONE REASON.**
#: `Binary.dialog_item_changed`, `ResultsTable.clone` and `StackWindow._animate_changed` all
#: go `built -> refuses`, and `--method` on each answers with the same nearest refusal:
#: `Ij.set_auto_threshold` at `ij1/ij.py`. That is not #538's cross-class homonym a fourth
#: time — it is the **strongly connected component**. `mechanism_reach.SCC_MEMBER` is
#: `ij.IJ` and `SCC_SIZE` is 288, so a refusing `def` added to `Ij` is reachable from every
#: member of it at once, and the only methods that *stay* built are the ones outside.
#:
#: So the risk this ledger has been pricing as *a homonym added without a caller* has a bigger
#: sibling: **a refusal added to a class inside the SCC flips an arbitrary number of unrelated
#: verdicts, and nothing about the landing predicts which.** Three here; it could as easily
#: have been thirty. The two `built` flips are the ticket's own and are the opposite motion —
#: `ImagePlus.set_threshold` and `set_binary_threshold` stopped refusing because the painting
#: arms landed, which is what the row needed.
#:
#: `ThresholdAdjuster.run` reads `refuses` on **both** sides — a whole-body raise before, and
#: after it a transcription that reaches `Ij.set_auto_threshold` through its own window. That
#: is #546's, #548's, #552's, #556's and #554's verdict reached a **sixth** time, and the
#: first where the method reaches a refusal it put there itself.
#: **`MODULES` 276 -> 278 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, and it
#: is #547's route for a **fifth** time with the first +2 the entry has seen: one ij1 class,
#: two PyFiji files, because ADR 0009 forbids `ij1/` to name a Qt class — and this landing did
#: it twice over, `ij1/directory_chooser.py` with `ui/directory_chooser.py`. Thirteen entries
#: in, the blind spot is priced and the price scales with classes rather than with rows.
#:
#: **`REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` are both FLAT**, at 304 and 85, across a
#: landing that deleted four refusing defs and added four. Out: `batch_measure._refuse`,
#: `batch_converter._refuse`, `batch_processor._refuse` and `batch_processor._label_refuse`.
#: In: `batch_measure._refuse_measure`, `batch_processor._refuse_processing`,
#: `DirectoryChooser._get_directory_using_file_dialog` and `DirectoryChooser._choose`'s
#: listener guard. That the two pins hold while **eight** defs move is the clearest statement
#: this trio has of what it is blind to: a mechanism landing can be a pure *relocation* of
#: refusals — one level down the call graph, from the row's door to the seam's — and the
#: counts cannot see the direction.
#:
#: **The barrier census moves `built` 780 -> 786 and `refuses` 810 -> 818**, derived against a
#: `Graph` over `git archive HEAD src/pyfiji`: `arrived` is **fifteen**, `left` is one
#: (`BatchProcessor._label_refuse`), and **`flipped` is EMPTY.**
#:
#: **An empty `flipped` is this landing's sharpest result, because #555 predicted the
#: opposite.** That entry found that `Binary.dialog_item_changed`, `ResultsTable.clone` and
#: `StackWindow._animate_changed` all went `built -> refuses` for one reason — a refusing
#: `def` added to `Ij` is reachable from every member of `mechanism_reach`'s 288-member
#: strongly connected component — and warned that *"three here; it could as easily have been
#: thirty"*. This landing put a refusing def (`DirectoryChooser._choose`'s listener guard)
#: squarely in front of `Ij.get_directory`, which is **in** that component, and moved nothing.
#:
#: The missing term is the direction: `IJ.getDirectory`'s `else` arm was *already* a raise, so
#: what happened here is a refusal **relocated** rather than added — out of `ij1/ij.py` and
#: into a class one call further down — and the walk sees a refusal downstream of the same
#: node either way. So #555's rule is about refusals that *arrive* at a node that had none,
#: and a landing that moves one inside the SCC is free. That is the control #555 asked for
#: and could not run, and it is the reason a ledger entry predicting churn should say which
#: of the two it means.
#:
#: Of the fifteen arrivals, **six are built and nine refuse**, and the split is the seam:
#: the four `_input_field`/`_output_field` makers and `GenericDialog.set_ok_label` and
#: `DirectoryChooser.get_directory` are built, while every method that can reach
#: `_choose` — both `action_performed`s, the four `_input_cell`/`_output_cell` makers,
#: the constructor and `_choose` itself — reads `refuses`, because the listener guard is a
#: reachable raise. That is `ui/open_dialog`'s shape and not a gap: **every modal seam in
#: this port reads `refuses` to this walk**, since the thing on the far side is installed at
#: run time. `BatchConverter.run`, `show_dialog` and `add_panels` read `refuses` on both
#: sides for the same reason, which is #546's, #548's, #552's, #556's, #554's and #555's
#: verdict reached a **seventh** time — and the first time it has applied to three methods of
#: a row that **runs**.
#: **`REFUSING_DEFS` 304 -> 301 and `WHOLE_BODY_REFUSALS` 85 -> 80 with
#: [#562](https://github.com/aseeber/PyFiji/issues/562), and the two move by DIFFERENT
#: AMOUNTS for the first time in this ledger's history.** -3 against -5, enumerated rather
#: than subtracted:
#:
#:     refusing defs   out: convolver.{make_button_panel, save, open, action_performed}
#:                     in : calibrator.calibrate
#:     whole body      out: the same four, plus generic_dialog.add_text_areas
#:                     in : none
#:
#: **`add_text_areas` is the whole of the difference and it is in neither list twice.** It
#: was a whole-body refusal and is now a transcription with **one guarded raise left in
#: it** — the `SCROLLBARS_BOTH`/`SCROLLBARS_VERTICAL_ONLY` arms, which no caller of
#: `addTextAreas` anywhere in ImageJ reaches. So it stays in `REFUSING_DEFS` and leaves
#: `WHOLE_BODY_REFUSALS`, and that is the shape the two pins exist to tell apart: a method
#: that *was* a wall and is now a transcription with a named unreachable arm in it.
#: Every previous landing moved them in lockstep or held both.
#:
#: The `+1` is the other half of the same shape in the other direction: `Calibrator.calibrate`
#: is **new** and refuses on two arms (the fitted functions, and a ticked *Global
#: calibration* box) while running on the one a click takes. A def arriving with a raise in
#: it is not a row refusing — `Calibrate...` runs — and this trio cannot tell the two apart,
#: which is the thing it has said about itself in nine different ways and is here saying
#: about a method whose *name* is the row's verb.
#:
#: **`MODULES` is FLAT at 278** across two rows landing and eighteen new methods, which is
#: the first landing since #547 declared that route to leave it alone: this ticket wrote no
#: new file, because `addTextAreas`' widget went into `ui/generic_dialog._widget_for` — an
#: existing module — rather than into a `ui/` class of its own. #547's rule is *one ij1
#: class, two PyFiji files*; the control is a landing that adds **no** ij1 class, and this
#: is it.
#:
#: **The barrier census moves `built` 786 -> 791 and `refuses` 818 -> 827**, derived against
#: a `Graph` over `git archive HEAD src/pyfiji`: `arrived` is **fifteen**, `left` is one
#: (`Convolver.decode_from_options`), and **`flipped` is EMPTY for a second consecutive
#: landing.**
#:
#: **And the empty is sharper here than it was at #561, because four methods changed from a
#: bare `raise` to a full transcription and the census did not notice.**
#: `Convolver.make_button_panel`, `save`, `open` and `action_performed` were whole-body
#: refusals at HEAD and are ij1's methods now, and all four read `refuses` on **both**
#: sides — because what they reach is `ij.io.OpenDialog` and `ij.io.SaveDialog`, whose
#: `show_listener` seam is a raise until `ui/` installs it at run time. That is the
#: modal-seam verdict an **eighth** time (#546, #548, #552, #554, #555, #556, #561) and the
#: first time it has applied to methods the landing *built*: #561's version was three
#: methods of a row that runs, and this is four methods that **stopped being refusals** with
#: no column here able to say so. A census of reachability cannot grade a transcription
#: whose last call is a seam.
#:
#: Of the fifteen arrivals, **five are built and ten refuse**, and the split is the same
#: seam read from the other end: `GenericDialog.get_next_text`, `get_text_area1`,
#: `get_text_area2`, `Calibration.set_value_unit` and `Calibrator.custom_index` touch
#: nothing modal, while every `Calibrator` method that can reach a chooser does.
#: `BatchProcessor.add_buttons` is the tenth and is the only one of them that refuses for a
#: reason of its own rather than through a seam — `_refuse_processing`, one call down.
#: **`REFUSING_DEFS` 301 -> 300 and `WHOLE_BODY_REFUSALS` 80 -> 81 with
#: [#564](https://github.com/aseeber/PyFiji/issues/564), which is the first landing to move
#: the two in OPPOSITE directions.** #562 moved them by different amounts; this moves them
#: by different *signs*, and the enumeration is three defs:
#:
#:     refusing defs   out: particle_analyzer.{ParticleAnalyzer.show_dialog,
#:                                             ParticleAnalyzer.run}
#:                     in : particle_analyzer._refuse
#:     whole body      out: none
#:                     in : particle_analyzer._refuse
#:
#: **Ten named absences arrived and this trio counted ONE**, which is the sharpest statement
#: it has of its own granularity. `ParticleAnalyzer.NOT_TRANSCRIBED` has an entry per
#: checkbox and per `Show:` value, and every one of them is reached by `_refuse(key)` — a
#: **call** to a raiser, which `:910`'s note says this walk reads as a transcription. So a
#: class that went from two bare refusals to one raiser and ten sentences reads here as one
#: def, and the direction it moves in is *down*.
#:
#: That is not a defect in the predicate and the pins are not worth re-cutting for it: the
#: `_refuse` idiom is how five other modules in this tree spell the same thing
#: (`threshold_adjuster`, `gel_analyzer`, `profiler`, `printer`, `thread_lister`), and what
#: this trio measures is **defs**, not sentences. `tools/claim_audit.py`'s residue is the
#: instrument that counts sentences and `command_survey.MECHANISM_NAMES` is the one that
#: counts labels; this one has now been shown to disagree with both on a single commit.
#:
#: **`MODULES` is FLAT at 278 for a second consecutive landing**, and for the opposite reason
#: to #562's: that ticket added no ij1 class, and this one added no *file* for a class it
#: finished in place. #547's rule is *one ij1 class, two PyFiji files*; a 1244-line class
#: whose entire port is one module is the second kind of control for it.
#:
#: **The barrier census moves `built` 791 -> 795 and `refuses` 827 -> 834**, derived against a
#: `Graph` over `git archive HEAD src/pyfiji`: `arrived` is **eleven** (five built, six
#: refusing), `left` is empty, and **`flipped` is one — `ParticleAnalyzer.<init>`, `built` ->
#: `refuses`.**
#:
#: **The flip is the class's own constructor and it is not a homonym.** The seven-argument
#: public constructor decodes `FOUR_CONNECTED` (`:218-221`), which is the wand mode
#: `ij1/wand.py` has no parameter for, so a `def` that was a plain field-setter now reaches a
#: named absence. Read off this census alone, the landing made `ParticleAnalyzer` *more*
#: refusing — which is true of the constructor and false of the row, and is the clearest
#: instance yet of #538's reading that a reachability census grades methods and not rows.
#:
#: `setup`, `show_dialog` and `run` read `refuses` on **both** sides and are not in any of
#: the three lists, which is the modal-seam verdict's shape arriving by a different route:
#: not a seam this time but `_refuse` itself, one call below each of them. Ninth instance of
#: *this census cannot grade a transcription whose last call is a raiser*.
#: **`REFUSING_DEFS` 300 -> 302 with `WHOLE_BODY_REFUSALS` and `MODULES` both FLAT**, at
#: [#563](https://github.com/aseeber/PyFiji/issues/563) — and the landing that moved it
#: **paid** a mechanism three modules had been waiting on, which is the direction this trio
#: keeps answering backwards. The enumeration is two defs in and none out:
#:
#:     refusing defs   out: none
#:                     in : image_processor._draw_string2, surface_plotter._fm_width
#:     whole body      out: none
#:                     in : none
#:
#: **Three `_refuse` call sites went away and this walk counted zero of them**, which is
#: #564's finding arriving from the other side. That entry watched ten named absences land
#: and be counted as one, because `_refuse(key)` is a *call*; here `surface_plotter`'s
#: `draw_and_label_axis`, `draw_axis` and `_label_box` each stopped calling it and the walk
#: cannot see the difference. So the one landing in this ledger that retired two
#: `NOT_TRANSCRIBED` keys outright reads as **+2 refusing defs**, and both of the arrivals
#: are table-coverage refusals rather than mechanism ones: a size outside
#: `glyph_pixels.txt` and a code point outside `font_advances.txt`.
#:
#: That is worth separating from a complaint. The two new raises are real and a reader
#: should be able to find them; what the pin cannot say is that they are the *edge* of a
#: measured table rather than a wall in front of a mechanism. `claim_audit`'s residue is
#: the instrument that would know the difference and it is flat across the same commit.
#:
#: **`WHOLE_BODY_REFUSALS` holds at 81 against two arriving raisers**, because neither new
#: def is an address: `_draw_string2` transcribes `ImageProcessor.java:1439-1498` whole and
#: raises on one guarded arm of it, and `_fm_width` is three statements with a raise in the
#: middle. Eighth time this pin has held across a `REFUSING_DEFS` move, and the first where
#: the mover was a method that *draws*.
#:
#: **`MODULES` is FLAT at 278 for a third consecutive landing**, which is now the longest
#: hold it has had. #562's control was a landing that added no ij1 class, #564's was a class
#: finished in place; this one is the third kind and the one #547's rule predicts least
#: well — a landing whose whole product is two **run-time assets** and a method inside a
#: module that already existed. 556 KB of measured coverage moves this pin by nothing,
#: which is the plainest statement it has that it counts *files that parse*.
#:
#: **[#569](https://github.com/aseeber/PyFiji/issues/569) moves the trio in a fourth
#: pattern: `MODULES` 278 -> 281, `WHOLE_BODY_REFUSALS` 81 -> 83, and `REFUSING_DEFS`
#: FLAT at 302.** Three modules arrived (`ij1/histogram_plot.py`,
#: `ij1/histogram_window.py`, `ui/histogram_window.py`) carrying **ten** new named
#: absences between their two refusal dicts, and the count of `def`s that raise did not
#: move at all — because every one of those ten is reached through `_refuse(key)`, a
#: **call**, which a predicate that reads bodies for `raise` cannot see. What it does see
#: is the two new `_refuse` helpers themselves, which are whole-body raises; and
#: `Histogram.run` lost the one `raise` it had, so +2 and -1 and a third `def` somewhere
#: in the arithmetic make 302 again.
#:
#: #564 found the same blindness and reported it as *"ten named absences arrived and the
#: trio counted one"*; this is the sharper form, because here the trio counted **zero** —
#: the only pin that moved for the ten is the one counting helpers.
#:
#: **The barrier census is BYTE-IDENTICAL: `built` 795 and `refuses` 834, with `arrived`,
#: `left` and `flipped` all empty.** That is the first time all three lists have been empty
#: on a commit that makes a row run, and the reason is the one #562 and #561 each found
#: separately: `ImageProcessor.draw_string` is reachable from a refusal (`_draw_string2`'s
#: table edge) on both sides of this landing, because `get_string_width` already refused for
#: the same table and the same reason. So every method that reaches text reads `refuses`
#: before and after, and a census of reachability cannot grade a method whose *neighbour*
#: already refused.
#: **`REFUSING_DEFS` 302 -> 306 and `MODULES` 281 -> 283 with
#: [#572](https://github.com/aseeber/PyFiji/issues/572)**, `WHOLE_BODY_REFUSALS` **flat at 83**
#: across four arriving raisers — and the barrier census moves on a landing that contributes
#: **nothing to its population**. The enumeration is four defs in and none out:
#:
#:     refusing defs   out: none
#:                     in : png_image_writer.encode, png_image_writer._palette_chunks,
#:                          png_image_writer._filtered, png_writer._palette
#:     whole body      out: none
#:                     in : none
#:
#: Twelve more `def`s landed that a *reachability* walk calls refusing and this pin does not
#: see, because their raise is one call down: `png_image_writer.write`, and the eight arms
#: and helpers of `png_writer`. That is the gap between the two readings stated as a ratio
#: for once — four lexical raises carrying twelve reachable ones — and it is why the census
#: below and these three numbers disagree about what the landing did.
#:
#: Every one of the new raises is a **table edge** and not a wall in front of a mechanism:
#: a BufferedImage type outside the five `PNG_Writer` constructs, a palette that is not 256
#: entries, a bit depth that is not 8 or 16. That is the same category #563's two arrivals
#: were, and it is the third landing in four where this pin rises because a measurement has
#: an edge rather than because the port has a gap.
#:
#: **`WHOLE_BODY_REFUSALS` holding at 83 is this pin's complement of #569's hold, taken one
#: commit later and from the other side.** There the wide pin held flat at 302 while this one
#: rose, because ten absences arrived through `_refuse(key)` — a call. Here the wide pin rises
#: by four while this one holds, because none of the four is an address: `encode` is twenty
#: statements with a guard at the top, `_palette_chunks` and `_filtered` each compute before
#: their raise, and `_palette` validates a shape and returns it. A whole new encoder, and not
#: one `def` in it is a refusal wearing a method's name.
#:
#: **`MODULES` +2 is #547's route a seventh time and the first where neither file is an ij1
#: class.** `ij1/png_writer.py` is `ij.plugin.PNG_Writer` and `ij1/png_image_writer.py` is
#: `com.sun.imageio.plugins.png` — a **JDK stand-in**, which `zip_output_stream` established
#: has no row and no ij1 class behind it. So the six entries above all read *one ij1 class,
#: two PyFiji files, because an ADR forbids the second half to the first file*, and this one
#: reads *one ij1 class and one thing that is not ij1 at all*. The pin still counts files;
#: what decides the count here is not an ADR but the fact that ij1's writer is five one-line
#: calls into somebody else's encoder.
#:
#: **THE BARRIER CENSUS MOVED FOUR AND NONE OF THE FOUR IS THIS TICKET'S**, derived the usual
#: way, a `Graph` over a checkout of `origin/main`'s `src/pyfiji` against one over the
#: worktree: `built` 801 -> 797 and `refuses` 845 -> 849, with **`arrived` EMPTY, `left`
#: EMPTY, and `flipped` four**:
#:
#:     MaximumFinder._sorted_max_points        built -> refuses
#:     NextImageOpener.get_next                built -> refuses
#:     TiffEncoder.<init>                      built -> refuses
#:     TiffEncoder._make_description_string    built -> refuses
#:
#: **`arrived` is empty because neither new module defines an ij1 class.** `png_writer.py` is
#: module-level functions the way `bmp_writer.py` and `pnm_writer.py` are, and
#: `png_image_writer.BufferedImage` is a JDK type that `claim_audit.transcribed_classes` has
#: no entry for. So 23 Python `def`s landed and this census's population did not move by one.
#:
#: **And the four flips are the by-name pool, which is #555's warning reaching its limit.**
#: That entry found three unrelated classes flipping because a refusing `def` went into
#: `ij.IJ`, inside `mechanism_reach`'s 288-member SCC, and wrote *"three here; it could as
#: easily have been thirty"*. Here the carrier is not a hub class but a **method name**:
#: `out.write(...)` on a file handle resolves in the `by-name` bucket, the pool for `write`
#: already held seven `def`s (`avi_writer`, `ij.IJ`, `image_writer`, `roi_encoder`,
#: `text_encoder`, `tiff_encoder`, `zip_output_stream`), and `png_image_writer.write` is the
#: **first member of that pool that can raise**. Every function in the package that writes to
#: a file by that name now unions in a refusal it cannot reach.
#:
#: The cost is named rather than designed around, and it is real: `TiffEncoder` is byte-exact
#: against Fiji since #89 and reads `refuses` here for a call into `open()`. The alternative
#: was to rename `write` — `ImageIO.write` and `PNGImageWriter.write` are both that word — and
#: shaping a transcription's names to an instrument's resolver is the wrong direction. What
#: the flip says is what `report`'s own footer already says twice: this is **not a verdict on
#: any row**, and at the `by-name` bucket it is not reliably a verdict on a method either.
#:
#: **Read with the two entries above it, this is also the first `built` FALL this column has
#: recorded.** #563's landing left the census byte-identical, #571's left it byte-identical a
#: second time, #569's added seventeen methods and took none away — and here nothing was
#: deleted and nothing was un-transcribed, yet `built` drops by four. The landing's whole
#: arithmetic in this column is `-4 / +4`: a commit that added two modules, 23 `def`s and a
#: byte-exact encoder is, to a census of reachability, four complete methods becoming
#: incomplete somewhere else.
#:
#: **[#570](https://github.com/aseeber/PyFiji/issues/570) moves all three together, and the
#: direction of the middle one is the thing to read.** One module arrives (`ij1/plot.py`),
#: and `REFUSING_DEFS` rises by **three** while `WHOLE_BODY_REFUSALS` rises by **two** — on a
#: commit whose headline is that a refusal was *paid*. `profiler.get_plot` stopped raising
#: and `profile_plot` gained `get_plot_size` plus two `_refuse` sites inside the constructor
#: and `get_plot`, and `plot.py` itself raises from eight named absences inside methods that
#: otherwise run. So the port's refusal count is not a measure of how much is unbuilt: a
#: class that lands with its unbuilt arms **named** costs more `raise` sites than the
#: single door it replaced. #563 recorded the same asymmetry from the other side — a
#: landing that retired two keys read as two *more* refusals — and this is that shape with
#: the pair moving the same way instead of opposite ways.
#:
#: **[#578](https://github.com/aseeber/PyFiji/issues/578) is the largest arrival `MODULES`
#: has recorded -- eleven -- and `REFUSING_DEFS` rises by THREE.** Those two numbers
#: together are the entry.
#:
#: Eleven modules: `macro_constants`, `java_stream_tokenizer`, `tokenizer`, `symbol`,
#: `program`, `variable`, `macro_exception`, `interpreter`, `functions`, `java_math` and
#: `multi_line_label`. Among them they leave **384 of `ij.macro.Functions`' four hundred
#: built-ins unbuilt**, and the refusal count moves by three.
#:
#: The reason is `functions._refuse(identifier, kind)`, a **call**: five dispatchers end in
#: it and each covers a whole id band, so four hundred named absences cost one `raise` site.
#: #564 recorded this blindness from the other side -- ten absences arriving through
#: `_refuse(key)` while the pin stood still -- and the entry above it (#570) recorded the
#: opposite shape, a class landing with its unbuilt arms named one `raise` apiece and
#: costing *more* sites than the door it replaced.
#:
#: **So the two shapes are now both on the record and they are a choice rather than a
#: property of the work.** A port that names each absence where it is reached pays one
#: `raise` per absence; a port that routes a whole band through one helper pays one for the
#: band. `REFUSING_DEFS` measures the spelling, not the debt, and the only thing that makes
#: it a ratchet is that the spelling is stable between landings.
#:
#: The three that did arrive are `functions._refuse`, `functions.get_pixel` (whose
#: interpolating and one-argument arms are named in place) and `image_math.apply_macro`
#: (the signed-16-bit arm). A fourth, `generic_dialog.multi_line_label_size`, arrives and is
#: cancelled by `generic_dialog.layout` losing its `MultiLineLabel` refusal -- so a net +3
#: over a +4/-1, which is the first time this pin has had a deletion in it at all.
#:
#: `WHOLE_BODY_REFUSALS` is **flat at 85**, and that is the sharpest version of the same
#: point: not one of the eleven modules contains a `def` that is nothing but an address.
#:
#: **[#580](https://github.com/aseeber/PyFiji/issues/580) moves `REFUSING_DEFS` by -1 and
#: nothing else**: 312 -> 311 with `MODULES` flat at 295 and `WHOLE_BODY_REFUSALS` flat at
#: 85. Two raises go (`HyperStackConverter.convert_stack_to_hs`, which was the row, and the
#: replacing arm inside `convert_hs_to_stack`) and one arrives
#: (`HyperStackConverter.reorder_virtual_stack`), so a landing that paid a mechanism and
#: built eighty lines of a class shows here as a single site.
#:
#: `WHOLE_BODY_REFUSALS` holding is the arithmetic rather than a coincidence: the refusal
#: that left was a whole-body one and the refusal that arrived is a whole-body one, so the
#: pair cancels exactly. Read against #570's entry three paragraphs up — *a class that lands
#: with its unbuilt arms named costs more raise sites than the single door it replaced* —
#: this is the same shape at its smallest: one arm of the class landed unbuilt and named,
#: and it cost precisely the one site the door it replaced had cost.
#:
#: **THE BARRIER CENSUS IS 849/1016/4 -> 850/1018/4, THREE ARRIVED, NONE LEFT, NONE
#: FLIPPED** — derived the usual way against a checkout of `origin/main` materialised
#: outside the repo. The three are `HyperStackConverter.shuffle`,
#: `HyperStackConverter.reorder_virtual_stack` and `ImagePlus.get_luts`, and no flip at all
#: is what #577's entry predicts: the names this landing defines under are not in anybody
#: else's `by-name` pool.
#:
#: **And the method that actually paid the mechanism is not in this census at all.**
#: `ImageWindow.replace_previous_window` is `ImageWindow.java:107-131`, it is the whole of
#: what `Stack to Hyperstack...` was waiting on, and it appears in neither the before nor
#: the after population — because `claim_audit.transcribed_classes()["ij.gui.ImageWindow"]`
#: is **`None`**. That class has two implementations in this port (#295's protocol:
#: `ij1/image_window.py` and `ui/image_window.py`) and `transcribed_classes` credits one ij1
#: class to at most one module, so it credits this one to neither.
#:
#: That is worth more than the three arrivals. The census's population is *what
#: `claim_audit` credits*, so a mechanism built in `ui/` is invisible here by construction,
#: and a reader taking `850` as a measure of how much of ij1 is finished is reading a number
#: that cannot see the window classes at all. It is the same blindness `REFUSING_DEFS`
#: already records for `_refuse(key)` — the pin measures a spelling — one layer out: this
#: one measures a *crediting*.
#: **[#581](https://github.com/aseeber/PyFiji/issues/581) holds `REFUSING_DEFS` at 311
#: over a four-way cancellation and moves `WHOLE_BODY_REFUSALS` 85 -> 84, and the pair is
#: the cleanest demonstration this pin has of what it measures.** `MODULES` 295 -> 296
#: (`ij1/virtual_stack.py`).
#:
#: Two refusals left and two arrived, and the four are two *different* pairs:
#:
#:     -  file_info_virtual_stack._refuse            whole-body   the row's door, paid
#:     -  HyperStackConverter.reorder_virtual_stack  whole-body   built on the same commit
#:     +  VirtualStack.get_processor                 whole-body   the names half, named
#:     +  FileInfoVirtualStack.init                  branch       the Bio-Formats arm
#:
#: So `REFUSING_DEFS` is flat across a landing that **paid two refusals and built three
#: files**, and `WHOLE_BODY_REFUSALS` falls by one only because the arriving branch refusal
#: is not whole-body. Neither number says anything about how much was built; what they say
#: is that the spelling held. #578's entry four paragraphs up made that point with 384
#: absences behind one `raise`; this one makes it with two payments and two namings
#: cancelling to zero.
#:
#: **THE BARRIER CENSUS IS 850/1018/4 -> 859/1051/1: THIRTY-NINE ARRIVED, NONE LEFT, AND
#: TWENTY-NINE FLIPPED — twenty-six of them bystanders in files this landing never
#: opened.** Derived the usual way, against `origin/main` materialised outside the tree.
#:
#: The twenty-six are #577's entry fired at its loudest. `VirtualStack.get_processor` is a
#: whole-body refusal defined under the name `get_processor`, which is already in the
#: `by-name` pool — `image_stack.Stack.get_processor` has been there since #88 and was
#: `built` — so every method that reaches *any* `getProcessor` now reaches a refusal.
#: `ZProjector`'s four, `ImagePlus`' nine, `FileSaver`'s two, `PlugInFilterRunner._write_back`
#: and the rest are all that one edge. **A refusal named under a verb somebody else already
#: defines costs this column far more than the method it describes**, and the only reason
#: it is not twenty-six wrong answers is that the walk's own rule is *reachability*, not
#: blame.
#:
#: **And `unresolved` 4 -> 1 is the third answer being shown to be unstable.** Its own
#: report says it is *"no refusal found, and the walk met a dispatch it cannot follow"* —
#: so it is strictly weaker than `refuses`, and any new refusal under a name already in the
#: pool converts it. `StackLabeler.get_string`, `StackLabeler.setup` and
#: `ZAxisProfiler.z_axis_profile_shape` all flipped `unresolved -> refuses` on the same
#: edge, their unfollowable dispatch unchanged. `TextPanel.get_text_window` is what is
#: left, and a reader treating that count as *"how much of the graph this walk cannot
#: see"* is reading a number that only reports the part nothing has refused under yet.
#: **[#579](https://github.com/aseeber/PyFiji/issues/579) is the smallest move these three
#: pins have recorded and the one that most clearly separates them from the work.**
#: `MODULES` flat at 296 — no file arrived — `REFUSING_DEFS` 311 -> 310 and
#: `WHOLE_BODY_REFUSALS` 84 -> 83, both off the **same single deletion**:
#: `stack_plotter._refuse`, a whole-body refusal that was the row's door and is now paid.
#:
#: One deleted `raise` is the whole of what this landing cost these pins, and it made
#: `Image > Stacks > Tools  > Plot XY Profile` run end to end on both committed specimens
#: — 671 reference cells, 194 of them per-slice plot digests. Read against #578's entry,
#: which moved `REFUSING_DEFS` by **+3** while naming 384 absences, the two bracket what
#: these numbers are: a count of `raise` sites is a count of *spellings*, and the work
#: behind a spelling ranges from four hundred named built-ins to five lines of Java.
#:
#: **THE BARRIER CENSUS IS 859/1051/1 -> 859/1052/1: ONE ARRIVED, NONE LEFT, NONE
#: FLIPPED** — derived the usual way, against `origin/main` materialised in a detached
#: worktree outside the tracked tree. It is the smallest diff this census has had, and
#: #577's entry predicts it exactly: the one name this landing defines under is
#: `Plot.get_size`, which no other module defines a method called, so nobody's `by-name`
#: pool grows and nothing flips.
#:
#: **And the arrival is `refuses`, which is the entry worth keeping.** `Plot.get_size` is
#: the method that *paid* the mechanism — four statements, no branch, and the row runs
#: because of it — and this walk reports **294 refusals behind it**, because
#: `get_blank_processor` reaches `image_processor.color_value` and `color_value` is a name
#: in the `by-name` pool. Not one of the 294 is reachable from a plot. So the column that
#: measures *where transcription ends* files the paying method on the unfinished side, and
#: a reader taking `1052` as a count of unfinished methods is reading a number that counts
#: this one.
#: **[#586](https://github.com/aseeber/PyFiji/issues/586): the two pins move in *opposite*
#: directions on one landing, which they had not done before.** Seven more `def`s raise and
#: one fewer is a whole-body raise, and both halves are the same fact about a built-in
#: library: `Functions.get_lut`, `set_lut`, `is_` and `do_stack` are **transcriptions with a
#: refusal on a branch** — the composite arm, the caps-lock arm, the twenty-four `Stack`
#: members — so each adds to `REFUSING_DEFS` and none to `WHOLE_BODY_REFUSALS`, while
#: `Macro_Runner.run`'s body stopped being a bare `raise` and left the second pin. That is
#: `file_saver.save_as_tiff`'s own shape, which this file's docstring already names as the
#: predicate's hard case, arriving four times in one commit.
#: **[#588](https://github.com/aseeber/PyFiji/issues/588): the middle pin is flat over a
#: landing that moved both of its neighbours, and the cancellation is exact rather than
#: coincidental.** `ij1/fitter.Fitter.run` stopped being a `raise` and
#: `ij1/curve_fitter.CurveFitter.get_plot` started being one, which is one refusing `def` out
#: and one in — so `REFUSING_DEFS` cannot move. `WHOLE_BODY_REFUSALS` falls because only the
#: departing one was a *whole-body* raise: the arriving method imports `NotTranscribed` on
#: the line above its own, which is this port's standard shape for a refusal in a module that
#: does not import `shortfall` at the head, and `claim_audit.refusing_functions` grades the
#: whole `def`. So a pin that measures the **spelling** and a pin that measures the **count**
#: part again, three landings after #581 made the cleanest demonstration of it.
#:
#: **THE BARRIER CENSUS IS 859/1052/1 -> 859/1053/1: ONE ARRIVED, NONE LEFT, NONE FLIPPED**
#: — derived the usual way, against `origin/main` in a detached worktree, with the whole
#: `{method: verdict}` map dumped on both sides and diffed key by key.
#:
#: **The arrival is `AboutBox.run`, and it reads `refuses`.** That is the third consecutive
#: landing where the method that *paid* a mechanism files on the unfinished side of this
#: column — #579's was `Plot.get_size`, #580's `Plot.set_style` — and this one has the
#: shortest explanation any of them has had. `run` reaches `overlay_boxes`, which reaches
#: `text_roi_bounds`, which calls `about_box._refuse` when a size has no row in
#: `font_advances.txt`. That guard is **deliberately kept and deliberately unreachable**:
#: `AboutBox` asks for 20 and 45 and the table has both. So the column whose subject is
#: where transcription ends files the row's whole body behind a branch no click can enter,
#: which is `tools/silent_arms.py`'s `ROW_EXPOSURE` finding arriving at a second instrument.
#:
#: **And the measurement that matters here was taken before the class existed.** A first
#: draft of #589 registered `about_box.run` as a bare function; the census was then
#: **completely flat** — 859/1052/1 both sides, nothing arrived, left or flipped — over a
#: landing that retired a mechanism and made a row run. The reason is structural:
#:
#:     transcribed_methods:3571   if mod != module or "." not in qual: continue
#:
#: The population is methods **of a class**. `AboutBox`, `TextRoi` and `GUI` were all
#: transcribed here as modules of free functions, which is this port's ordinary house
#: style, so all three were credited by `claim_audit.transcribed_classes()` and contributed
#: **zero rows**. `ImageWindow` has a class and 18 rows, and none moved: what changed in
#: that file is `frame_insets`, `window_height` and `frame_size`, every one of them
#: module-level too.
#:
#: **43 of the 241 credited classes are still in that position** — 18% of the transcribed
#: surface, including `ByteProcessor`, `ColorProcessor`, `Arrow`, `Blitter` and
#: `CompositeImage`. So `859 + 1053 + 1` is not *"every ij1 method this port has
#: transcribed"*; it is every method of those transcribed classes that happen to be
#: **spelled as classes here**, and the complement is invisible rather than counted as
#: unbuilt. `AboutBox` left that set only because the registry forced a class out of it —
#: `executer.register` wants a factory it can call — so the one row this landing added to
#: the census is there for a reason that has nothing to do with the census.
#:
#: Read beside #580's entry, which found that *the method that paid the mechanism is in
#: neither population*, this is the same hole measured instead of met: that landing found
#: one method outside the census, and this one gives the size of the outside.
#:
#: **`REFUSING_DEFS` 317 -> 316 off one deleted `raise`**, with `MODULES` and
#: `WHOLE_BODY_REFUSALS` **flat**. The deletion is `about_box.run`'s tail — the three
#: statements it had named as absent (`setOverlay`, `centerNextImage`, `show`) and which
#: this landing built. It does not move `WHOLE_BODY_REFUSALS` because that `raise` was the
#: *last statement of a function that ran thirteen others*, not a whole-body door, which is
#: the distinction #581's entry drew in the other direction. `about_box._refuse` survives
#: and is still counted: it is a live guard over a branch a click can no longer reach, and
#: this pin cannot tell those apart — which is the same spelling-not-work reading #578's
#: entry made with 384 absences behind three `raise` sites.
#:
#: ONE EDGE PUT EVERY REFUSAL IN THE TREE BEHIND THE MACRO LANGUAGE
#: ----------------------------------------------------------------
#: [#596](https://github.com/aseeber/PyFiji/issues/596): **880/1095/1 -> 881/1111/1 over
#: 1976 -> 1993 methods. Seventeen arrived, none left, none flipped** — the first landing in
#: six with a wholly empty `flipped` column, and the emptiness is the finding rather than
#: the quiet. Sixteen of the seventeen are `Functions` methods and sixteen of them read
#: `refuses`, which looks like a slice that built nothing; it is not. `Functions.do_run` is
#: `run(command, options)`, three statements of parsing and one call to
#: `executer.run_with_options` — and that one call makes **every `NotTranscribed` in this
#: package reachable from the macro language**, so the barrier's own question (*is any
#: refusal reachable from here?*) has exactly one answer for it and will keep that answer
#: until the last row of the menu is built. A built `run` reads `refuses` here forever.
#:
#: The one `built` is `_settings_pairs`, a data table. **So on this landing the census
#: scored the declaration and not the ten built-ins beside it**, which is the sharpest
#: statement yet of what this column measures: it is reachability, and a method that calls
#: into the rest of the port inherits the rest of the port's debts whatever it does itself.
#: Read beside #592's entry — that one measured the *size of the population outside* this
#: census, and this one measures how little the inside says about work done.
#:
#: **`REFUSING_DEFS` 316 -> 319 and `WHOLE_BODY_REFUSALS` 81 -> 82** off three arriving
#: `raise` sites and one departing one. The three are `Functions._refuse_option` (the
#: twenty-nine `setOption` arms, one helper), `Functions.do_dialog`'s two and `do_table`'s
#: one — all member-level absences behind a built id, `STACK_MEMBERS_ABSENT`'s shape. The
#: departing one is `analyzer._save_stack_position`'s `_refuse("update")`, paid by building
#: `ResultsTable.update`. Only `_refuse_option` is a whole-body door, which is why the
#: second pin moves by one where the first moves by three.
#:
#: A BUILT CLASS MOVED FOUR METHODS FROM `built` TO `refuses`, AND IT IS THE SAME EDGE
#: ------------------------------------------------------------------------------------
#: [#597](https://github.com/aseeber/PyFiji/issues/597): **881/1111/1 -> 877/1118/1 over
#: 1993 -> 1996 methods. Three arrived, none left, and FOUR FLIPPED — all four from `built`
#: to `refuses`, on a landing that built a 1,029-line class and retired a mechanism.**
#:
#: The four are `GenericDialog`'s readers. They were barriers — transcribed, with no refusal
#: reachable from them — because they had nothing to call. Wiring `Recorder.recordOption`
#: into each gives them an edge into a module that has four `raise` sites in it
#: (`_toolbar_color`, `record`'s `makeArrow` arm, and the two buttons' script arms), so the
#: barrier question gets its other answer for them and will keep it until the last of those
#: four is built.
#:
#: **`tools/mechanism_reach.py`'s `sealed` reading moved on the same landing, by 24, for the
#: same edge** — `reaches` 345 -> 369. Two instruments that ask different questions over
#: different graphs both got worse-looking numbers out of a class arriving, and both for the
#: reason this census has stated since #596: *reachability*, and a method that calls into the
#: rest of the port inherits the rest of the port's debts whatever it does itself. #596 made
#: that point with one method (`Functions.do_run`) putting every refusal in the tree behind
#: the macro language; this makes it with four, and the four are the most-called methods in
#: this package. **The direction is the finding**: if `built` is read as *work done*, a
#: ticket that builds a window and a writer makes the number go down.
#:
#: `MODULES` 297 -> 298 for `ui/recorder.py`. **`REFUSING_DEFS` 319 -> 322 with
#: `WHOLE_BODY_REFUSALS` FLAT at 82**, which is four arriving `raise` sites against one
#: departing, and the flat column is an exact cancellation rather than a quiet one:
#: `recorder._toolbar_color` arrives as a whole-body door and `recorder.Recorder.run` leaves
#: as one. The other three arrivals are arms inside functions that run other statements
#: first — `record`'s `makeArrow`, `create_macro`'s Java mode, `run_code`'s three script
#: suffixes — which is #581's distinction a third time and the first landing to have both
#: halves of it on one commit.
#: ONE METHOD FLIPPED `refuses` -> `built` AND IT DID IT BY LOSING WORK
#: ---------------------------------------------------------------------
#: [#598](https://github.com/aseeber/PyFiji/issues/598): **877/1118/1 -> 881/1132/1 over
#: 1996 -> 2014 methods. Eighteen arrived, none left, and ONE FLIPPED — `refuses` to
#: `built`, which is the direction #597's four went the other way.**
#:
#: It is `HistogramWindow.__init__`, and nothing was built inside it. ij1's seven
#: constructors all open with `super(<an ImagePlus>)`, so this landing made `__init__` that
#: one statement and moved the two with callers into `of_plot` and `of_stats`. The calls
#: that gave `__init__` an edge into a refusal — `button_labels` and `_is_rgb`, which
#: reaches `ij1/histogram.py` — went with them. **So a method became a barrier by having
#: work taken out of it**, which is this column's own reading (*reachability, and a method
#: that calls into the rest of the port inherits the rest of the port's debts*) arriving
#: from the only remaining direction: #596 watched one method put every refusal in the tree
#: behind the macro language, #597 watched four lose their barrier status to a class that
#: arrived, and this watches one gain it to a refactor that moved three lines.
#:
#: Of the eighteen arrivals, **three are `built`** — `live_mode` (a constant `False`,
#: because the `Live` button's foreground is never red), `get_image_plus` (`return imp`)
#: and `_d2s` — and fifteen `refuses`, every one of them through the same two doors:
#: `image_processor.draw_string` and the four `NOT_TRANSCRIBED` sentences this module keeps.
#: The drawing methods are *complete transcriptions* and they all read `refuses`, which is
#: the census's standing caveat at its plainest: `drawPlot` has no absence in it at all.
#:
#: `MODULES` FLAT at 298 — the landing added no file, which is the first time in six that a
#: row has run without one. `REFUSING_DEFS` 322 -> 324 with `WHOLE_BODY_REFUSALS` FLAT at
#: 82: three `raise` sites arrived and one left, and **none of the four is a whole-body
#: door**. The three arriving are arms of methods that run other statements first — the
#: `getLutUpdateMode` test in `show_histogram_bins`, the `imp==null` arm of
#: `draw_histogram` and the composite arm of `draw_aligned_color_bar` — and the one leaving
#: is `distribution.run_table`'s, which ran thirty-eight statements above itself. That is
#: #581's distinction with all four of its instances on one side for the first time.
#: A WHOLE-BODY REFUSAL BECAME A COMPLETE TRANSCRIPTION AND THE VERDICT DID NOT MOVE
#: ---------------------------------------------------------------------------------
#: [#599](https://github.com/aseeber/PyFiji/issues/599): **881/1132/1 -> 881/1133/1 over
#: 2014 -> 2015 methods. ONE arrived, none left, and NONE flipped** — derived against a
#: detached worktree at the base commit, the way the three entries above were.
#:
#: The arrival is `ImageCanvas.hide_zoom_indicator` and it reads `refuses`, which is
#: expected. **What is worth the paragraph is the method that did not move.**
#: `ScreenGrabber.capture_screen` was a *whole-body* refusal before this landing — `:48` is
#: the first statement inside ij1's try, so there was no arm of it that did not stop — and it
#: is now a complete transcription of all eight of ij1's statements, with a screen read, an
#: `ImagePlus` and three menu rows behind it. It still reads `refuses`.
#:
#: That is correct and it is this census's standing caveat at its sharpest. The method calls
#: `screen_grabber.new_robot`, which refuses when `ui/screen_grabber` has not installed a
#: seam — a session with no toolkit — so a refusal *is* reachable from its body and `refuses`
#: is the honest verdict of the question this column asks. But the row runs in the
#: application, where the seam is always filled: the refusal is reachable in the call graph
#: and unreachable in the product.
#:
#: **So the three readings this block has accumulated now have a fourth.** #596 watched one
#: method put every refusal in the tree behind the macro language; #597 watched four lose
#: barrier status to a class arriving; #598 watched one gain it by having work taken out of
#: it. This watches one keep `refuses` across a landing that turned it from a door into a
#: transcription — because a **seam** is a call into something that may be absent, and every
#: backwards seam in `ui/` installs this same shape. `ij1/clipboard.setup` has had it since
#: #304 and nobody had cause to say so, because that class's rows arrived already built.
#:
#: `MODULES` 298 -> 299 for `ui/screen_grabber.py`. **`REFUSING_DEFS` 324 -> 326 with
#: `WHOLE_BODY_REFUSALS` 82 -> 81**, which is the first time in five landings that the second
#: column has moved at all, and it moves **down** while the first moves up. Three `raise`
#: sites arrived and one left:
#:
#:     +  screen_grabber.new_robot              a seam's door, guarded by `robot is None`
#:     +  image_canvas.hide_zoom_indicator      the arm past ij1's own early return
#:     +  ui/screen_grabber._do_capture         a display whose device pixel ratio is not 1
#:     -  screen_grabber._refuse                deleted with the three sentences it raised
#:
#: and **none of the three arrivals is a whole-body door**, while the one that left was not
#: either. The fall of one is `ScreenGrabber.capture_screen` itself: the paragraph above is
#: why, and it is the cleanest available demonstration that these two columns count different
#: things. A method can stop being a door and go on refusing.
#: **A NAME IS A GLOBAL RESOURCE IN THIS RESOLVER, AND
#: [#604](https://github.com/aseeber/PyFiji/issues/604) IS WHERE THAT BECAME THE WHOLE
#: READING.** That landing added fifteen macro built-ins to `ij1/functions.py` and flipped
#: **25** methods `built` -> `refuses`, the largest flip this census has recorded — against
#: #597's four, which held the record. Not one of the 25 is a new refusal in the product.
#: They are `_by_name`'s documented over-approximation firing at scale: `IJ.showStatus(s)`
#: parses as `attr:loose`, `_by_name` answers *every* `def show_status` in the package, and
#: `Functions.show_status` is now one of them and refuses. `--method ImagePlus.show` names
#: it as the nearest of 312.
#:
#: **Six of the fifteen new names already existed here**, over 23 earlier definitions:
#:
#:     get_directory    8   DirectoryChooser, FileInfoVirtualStack, NextImageOpener,
#:                          OpenDialog, SaveDialog, VirtualStack and two module-level
#:     show_progress    7   BackgroundSubtracter, Benchmark, Convolver, GaussianBlur,
#:                          Ij, Projector, RankFilters
#:     split            3   three module-level
#:     open_as_string   2   Ij and one module-level
#:     show_status      2   FFT and Ij
#:     parse_int        1   one module-level
#:
#: and the 25 are exactly the methods that call one of those six. Proved rather than
#: argued: dropping the fifteen new `Functions` defs out of `by_name` and nothing else
#: restores all 25 to `built`, 25 of 25.
#:
#: **The names are not negotiable and that is the point.** ij1's `Functions` really does
#: spell these `showStatus`, `showProgress`, `split`, `getDirectory`, `openAsString` and
#: `parseInt`, and this port keeps ij1's names. So a class transcribed out of ij1 whose
#: methods are *generic verbs* re-colours unrelated callers the moment it lands, and the
#: size of the re-colouring is a property of how common the verb is — not of the ticket,
#: not of the code, and not of anything a reader of the 25 lines would guess. `--strict`
#: is the mode that refuses `_by_name` altogether and is what a reader who wants the
#: narrow number should run; the equivalent-mutant note at `resolve`'s `self:method` arm
#: already said the base-class walk buys precision and not verdicts, and this says the
#: same thing about the loose arm from the other side and much louder.
#:
#: 881/1133/1 -> 858/1172/1 over 2015 -> 2031 methods: **sixteen arrived, none left, 25
#: flipped**. Fifteen of the sixteen arrivals read `refuses` for the usual reason — a
#: `Functions` method touches `interp.get_expression`, and the interpreter's graph has
#: refusals in it — and the sixteenth, `GenericDialog._selected_radio`, is `built` because
#: it is a loop over a list.
#:
#: `MODULES` **flat at 299**, the second landing in eight to run without a new file.
#: `REFUSING_DEFS` 326 -> 330 with `WHOLE_BODY_REFUSALS` **flat at 81** over four arriving
#: defs and none leaving:
#:
#:     +  Functions.do_file          29 File members, in two blocks either side of :4406
#:     +  Functions.print_           the two arms that are not printing to the Log
#:     +  Functions.show_status      the `!` prefix, which needs IJ.protectStatusBar
#:     +  IJ.open_as_string          the empty-path OpenDialog arm, which nothing reaches
#:
#: and **not one of the four is a whole-body door**, which is what holds the second column
#: still: each is a complete transcription with a named arm refused in place. Four defs,
#: eight `raise` sites, zero doors — the widest that gap has been.
#:
#: `MODULES` **flat at 299** a second consecutive landing, the first such pair in this
#: entry's history — [#605](https://github.com/aseeber/PyFiji/issues/605) made two menu
#: rows run without a new file, by deleting a refusal from a method that already existed.
#: `REFUSING_DEFS` 330 -> 332 with `WHOLE_BODY_REFUSALS` 81 -> **82**, over two arriving
#: defs and one leaving:
#:
#:     +  BatchProcessor.save            IJ.saveString, behind ij1's own empty-text guard
#:     +  BatchProcessor.item_state_changed  the snippet insert, behind the prompt entry
#:     +  _refuse_save_string / _refuse_snippet   two doors, as this tree spells a raiser
#:     -  BatchProcessor.add_buttons     was a whole-body door, is now fourteen statements
#:
#: **The second column moves for the first time in three landings and it moves by one
#: while four doors change hands**, which is the arithmetic worth keeping: two raisers
#: arrive as doors, one method stops being one, and `open` and `run_test` arrive refusing
#: *without* being doors because each has transcribed statements above its refusal. So a
#: landing that turned a whole-body refusal into a running row added two doors and
#: subtracted one, and the net is +1 on a column that measures how much of this port is
#: an address rather than a transcription.
#:
#: The barrier census goes 858/1172/1 -> **859/1179/1** over 2031 -> 2039 methods: eight
#: arrived, none left, **none flipped**, and the single new `built` is
#: `GenericDialog.get_choices`, a two-line accessor with no call in it. `add_buttons`
#: itself still reads `refuses` with 313 refusals behind it — it is a complete
#: transcription of fourteen ij1 statements and every one of the three buttons it binds
#: reaches an absence, so the verdict is unchanged while the meaning of it is inverted.
#: **That is the fifth reading of this block's standing shape** (#596, #597, #598, #599):
#: a refusal reachable in the call graph and unreachable in the product. The four before
#: it were seams in `ui/`; this is the first where the unreachable refusals are *widgets
#: of a dialog the row shows*, which is a strictly shorter distance from a user than a
#: backwards seam and still not a distance any click of the row crosses.
#: **859/1179/1 -> 860/1180/1 over 2039 -> 2041 methods with
#: [#607](https://github.com/aseeber/PyFiji/issues/607)**: two arrived, none left, **none
#: flipped**, and the landing is the smallest this census has recorded against a row that
#: started running. The two are `ui/editor.Editor.set_size` (`built` — one `resize` call and
#: nothing under it) and `ui/editor.Editor.change_extension` (`built` for the same reason);
#: the four methods the row actually needed — `key_released`, `run_macro`, `eventFilter`,
#: `enter_interactive_mode` — are **not arrivals at all** in the sense this census counts,
#: because `run_macro` reaches `editor.refuse` and therefore reads `refuses`, as does
#: everything above it.
#:
#: So a row that runs end to end, evaluates macro statements and prints ij1's own answers
#: adds **one** to `built`, and its own four methods land in the column named for shortfall.
#: That is the sixth reading of this block's standing shape (#596-#599, #605) and the most
#: literal one yet: `run_macro`'s refusal is `ij.plugin.JavaScriptEvaluator`, reachable only
#: after a user types `js` into the window, which is reachable in the call graph and is
#: four of nine arms behind one absence in the product. The column is measuring how many
#: *doors* a method can reach, and a window with a text area in it can reach a lot of them.
#:
#: `MODULES` is **flat at 299** for a third consecutive landing, the longest such run this
#: pin has had, and for a reason the two before it did not have: this ticket wrote no new
#: module because every file it needed already existed, which is the same fact the queue
#: recorded as a label waiting 112 tickets on one statement.
#: `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` are **both flat** (332, 82) — a landing that
#: deleted a `NOT_TRANSCRIBED` key and added no `raise` site, which is the first time this
#: pair has sat still across a row starting to run.
#:
#: **859/1179/1 -> 869/1187/1 over 2039 -> 2057 methods with
#: [#606](https://github.com/aseeber/PyFiji/issues/606)**: eighteen arrived, none left,
#: **none flipped** — and the split is 10 `built` to 8 `refuses` on a landing whose whole
#: content is two new encoders. That ratio is this census's first clean reading of what a
#: *leaf* transcription looks like: `LZWEncoder2`'s nine methods and `NeuQuant`'s nine call
#: nothing of PyFiji's that can refuse, so they land `built` on the strength of being
#: arithmetic. The eight that read `refuses` are the ones that touch an `ImagePlus`:
#: `GifWriter.run`, `add_frame`, `process_8bit_clt`, `analyze_pixels` and the four above
#: them, because `ImagePlus.flatten` reaches `raster_painter`'s refusals.
#:
#: So **a row whose two committed digests are both reproduced byte for byte moves `refuses`
#: by eight**, and every one of the eight is a method that was green against a running
#: Fiji's own file an hour before this count was taken. That is the seventh reading of this
#: block's standing shape (#596-#599, #605, #607) and the sharpest: the four `flatten`
#: refusals are `RasterPainter`'s diagonal-line and oval arms, and ADR 0014's precondition
#: gives every specimen a **rectangle**, so the reachable-and-unreachable gap here is one
#: ROI type wide and measured rather than argued.
#:
#: `MODULES` 299 -> **301**, breaking a three-landing run of flat readings with the largest
#: single-landing rise since #572's pair — and the two files are a class each
#: (`ij1/gif_writer.py`, `ij1/median_cut.py`) where #572's were a class and a *stand-in* for
#: a JDK package. `REFUSING_DEFS` 332 -> **335** with `WHOLE_BODY_REFUSALS` **flat at 82**
#: over five arriving raisers and two leaving:
#:
#:     +  GifWriter.run                 writeImage, the javax.imageio single-slice arm
#:     +  AnimatedGifEncoder2.transparent_index   the three GCToveride arms
#:     +  ...process_8bit_clt           a non-0..255 window, autotransparent, the gct seed
#:     +  ...analyze_pixels             the gct seed and the linear nearest-colour search
#:     -  FileSaver.save_as_gif         was the last statement of a transcribed method
#:     -  ImageConverter.convert_rgb_to_indexed_color   same, and MedianCut is now here
#:
#: **Five defs, seven `raise` sites, zero doors** — the second-widest that gap has been
#: after #604's four-and-eight, and for the same cause both times: a complete transcription
#: with named arms refused in place. Not one of the seven is reachable from a click of the
#: row, which is why the census's `refuses` column and the row's own cell disagree so
#: loudly on this landing.
#: **876/1219/1 over 2039 -> 2096 methods with
#: [#614](https://github.com/aseeber/PyFiji/issues/614)**: thirty-nine arrived, none left,
#: and **nine flipped `built` -> `refuses`** — the second-largest flip this census has
#: recorded after #604's twenty-five, and *two different causes in one landing*, which it has
#: not had before.
#:
#: **Seven of the nine flipped through a registry, and that is new.** `ImagePlus
#: .notifyListeners` is a bus #538 built with eleven firing sites and no subscriber that
#: could refuse; `Orthogonal_Views.addListeners:175` is the first subscriber whose callbacks
#: reach one, because `imageUpdated:858` calls `update()` and `exec:750` calls `getStack`,
#: whose hyperstack arm refuses. So every method in the port that *fires* the bus became a
#: method from which a refusal is reachable — `ImagePlus.flush`, `set_title`,
#: `update_and_draw`, `notify_listeners` itself, `FileSaver._update_imp`,
#: `update_image_plus` — none of which has anything to do with this row.
#:
#: That is #604's *a name is a global resource in the resolver* with the resource changed:
#: here it is a **publish-subscribe edge**, and the blast radius is every publisher rather
#: than every homonym. The two are worth telling apart because only one of them is fixable
#: by `--strict`: a by-name collision is an artefact of this walk and a listener registry is
#: a real edge in the running program. These seven are honest.
#:
#: **The other two are the homonym after all**, and they are the fifth reading of #604's
#: rule: `PlugInDialog.changeEvent` and `PlugInFrame.changeEvent` were `built` until
#: `ui/image_window.ImageWindow.changeEvent` arrived, and `Graph._by_name` answers every
#: `def changeEvent` in the package. Qt's handler names are as generic as `IJ.showStatus`'s
#: and for the same reason — they are an interface everybody implements — so expect this
#: every time a widget grows one.
#:
#: The thirty-nine that arrived split **16 `built` to 23 `refuses`**, and the split is the
#: inverse of #606's leaf reading for the inverse cause: twenty-six of the thirty-nine are
#: `Orthogonal_Views`' listener callbacks, and thirteen of those are empty in ij1 and land
#: `built` on having no body at all.
#:
#: `MODULES` 301 -> **303** (`ij1/awt_listener.py`, `ui/awt_events.py` — a transcription of
#: two JDK classes and its Qt seam). `REFUSING_DEFS` **flat at 335** over a landing that
#: deleted one raiser and added one, and `WHOLE_BODY_REFUSALS` 82 -> **81** because the one
#: deleted was a whole-body `_refuse` and the one added (`get_stack`) refuses on a branch.
#: A row that starts running takes a whole-body refusal off this count and leaves the total
#: alone, which is the shape #603 recorded from the other direction.
#:
#: **876/1219/1 -> 877/1220/1 over 2096 -> 2098 methods with
#: [#613](https://github.com/aseeber/PyFiji/issues/613)**: two arrived, none left, **none
#: flipped**, one `built` and one `refuses`. That is the smallest census motion a landing
#: that makes a menu row run has produced, and it is smaller than the landing — which is the
#: finding, and it is about *this tool's population* rather than about the row.
#:
#: **Four of the six methods #613 wrote are invisible here, because
#: `WindowManagerState` is not a class `claim_audit.transcribed_classes` credits.**
#: `current_window`, `get_current_index`, `set_current_window` and `put_behind` are the whole
#: of `Window ▸ Put Behind [tab]`'s bill and `--method WindowManagerState.put_behind` answers
#: *"not a class this walk credits"*. The reason is upstream and is not a defect to fix here:
#: that module holds its state in an instance behind a module-level **name** (`WindowManager =
#: WindowManagerState()`) because ij1's is a class of statics, so the class ij1 declares and
#: the class this port writes do not share a name — and the credit list is keyed on ij1's.
#: So a census that reports where transcription ends has a blind spot exactly over the
#: classes that renamed themselves to stay faithful, and `window_manager`, `undo` and `prefs`
#: are the shape of it.
#:
#: The two that *are* counted say something about the other half of the landing.
#: `ImageWindow.get_image_plus` is `built` — a one-line accessor with nothing behind it,
#: the 877th. `ImagePlus.save_roi` is `refuses` with **315** refusals behind it, which is
#: `Commands.run`'s own number on the same walk: both reach `image_roi`'s arms through
#: `get_processor`, and neither reaches them from the row. So the one method this landing
#: added to the `refuses` column is the one statement of `setCurrentWindow` that a
#: *reference cell cannot see at all* — `roi.previous_roi` has no reader yet — while the
#: four that carry the row are not in the column.
#:
#: `MODULES` **flat at 303**, `REFUSING_DEFS` 335 -> **334** and `WHOLE_BODY_REFUSALS`
#: **flat at 81**: one raiser left (`Ij.select_window`'s timeout arm) and none arrived, and
#: it was a *branch* refusal rather than a door, so the pair moves by one and zero. That is
#: #614's pair inverted — there a whole-body door left and a branch refusal arrived, holding
#: the total still and moving the doors; here a branch refusal leaves alone. The two
#: landings together are the cleanest statement of what separates the counts: the total is
#: `raise` sites and the doors are *methods whose whole body is one*.
#:
#: **877/1220/1 -> 883/1230/1 over 2098 -> 2114 methods with
#: [#615](https://github.com/aseeber/PyFiji/issues/615)**: sixteen arrived, none left,
#: **none flipped**, six `built` and ten `refuses`. Measured rather than inferred —
#: `transcribed_methods()` dumped from a worktree at `HEAD` and from the branch and the two
#: sets diffed, because 6+10=16 is consistent with several flip patterns and arithmetic on
#: the totals cannot tell them apart.
#:
#: **AND THE THING THE LANDING WAS ABOUT IS NOT IN THE SIXTEEN.** All sixteen belong to
#: `MacroInstaller` and `MacroToolRunner`; the ~280 lines of `ij1/toolbar.py` that *are*
#: `the toolbar's macro-tool slots` — `add_tool`, `add_macro_tool`, `install_menu`,
#: `reset_tools`, `set_tool`, `is_valid_tool`, `macro_tool_icons`,
#: `install_startup_macros_tools` — are **invisible to this census**, and three of them
#: raise.
#:
#: **And they are invisible while being perfectly resolvable, which is the sharp half.**
#: `--method Toolbar.add_tool` answers `refuses` with 318 refusals behind it, because
#: `barrier` falls back to the bare name (`for candidate in (f"{cls}.{want}", want)`) when
#: the qualified one misses. `transcribed_methods` has no such fallback: it requires
#: `"." in qual` and `owner == cls` (`:4030-4036`), so the population is *Python classes
#: named after ij1 classes* and `ij1/toolbar.py` is a module of free functions. Ask the
#: tool about one of these methods and it answers; ask it for the census and they are not
#: in it.
#:
#: That is #613's blind spot one notch over, and the pair is worth keeping because the
#: causes differ and so does the symptom. There the class had **renamed itself** —
#: `WindowManagerState`, an instance behind a module-level name — and `--method` could not
#: answer either. Here the class has **stopped being a class**: `ij.gui.Toolbar` is one in
#: ij1 and this is a module, for the reason `ij1/toolbar.py`'s own docstring gives — it
#: holds no toolkit, so there is no widget for a method to hang on, and ij1's `current` is
#: `static` anyway. Both are faithful decisions; one is silent to both halves of this tool
#: and one is silent to the census alone. So `--check`'s population and `--method`'s
#: resolver disagree about what has been transcribed, and the disagreement is exactly the
#: set of ij1 classes this port answered with free functions: `toolbar`, `menus`,
#: `macro_installer`'s module half, `prefs`, `undo`.
#:
#: `MODULES` 303 -> **304** on one new module (`ij1/macro_tool_runner.py`),
#: `REFUSING_DEFS` 334 -> **339** and `WHOLE_BODY_REFUSALS` 81 -> **83**. Six raisers
#: arrived and one left: the six are `toolbar.add_tool`'s strip-growth arm,
#: `toolbar.set_tool`'s `setTool2`, `toolbar.add_macro_tool`'s two (`installBuiltinTool`
#: and `setPrefs`) and `MacroInstaller.run_macro_tool`/`run_menu_tool`; the one that left
#: is `Macro_Runner.run`'s `Tool.ijm` arm, which stopped naming this mechanism because the
#: mechanism landed. **Only the last two of the six are doors**, which is why the pair
#: moves by five and two — the four in `ij1/toolbar.py` each have transcribed statements
#: above them, and three of those four are not counted here at all for the reason above.
#: So this landing moves `REFUSING_DEFS` (which reads `raise` sites across `src/pyfiji`)
#: and barely moves the census (which reads methods of credited classes), and the gap
#: between the two numbers is exactly the module-not-a-class blind spot measured.
#: **883/1230/1 -> 889/1230/1 over 2114 -> 2120 methods with
#: [#620](https://github.com/aseeber/PyFiji/issues/620)**: six arrived, none left, **none
#: flipped**, and all six `built`. Measured the same way #615's was — `transcribed_methods()`
#: dumped from a `git archive` of `HEAD` and from the branch, and the two sets diffed —
#: which here settles something arithmetic could not: **`refuses` does not move at all.**
#:
#: The six are `ij.gui.YesNoCancelDialog`'s whole public surface: `<init>`,
#: `action_performed`, `close_dialog`, `key_pressed`, `key_released`, `window_closing`.
#: Every one is `built`, because the class calls `IJ.is_windows`, `IJ.is_macintosh`,
#: `IJ.reset_escape` and `MultiLineLabel`, and no refusal is reachable from any of them.
#:
#: **A LANDING THAT RETIRED A MECHANISM AND MADE A ROW RUN MOVED `refuses` BY ZERO.** That
#: is worth the paragraph because the landing deleted **four** `raise NotTranscribed` sites
#: in four different classes — `NextImageOpener._refuse`, `Histogram.setupDialog`'s box,
#: `IJ.setupDialog`'s box and `RoiManager.delete`'s box — and the `refuses` column did not
#: notice, for three separate reasons that happen to agree:
#:
#: * `IJ.setupDialog` is `ij1/ij.py`'s **module-level function**, not a method of a credited
#:   class, so it was never in the population — the same module-not-a-class blind spot #615
#:   measured one landing earlier, now caught on the single statement ~85 rows reach.
#: * `NextImageOpener.open` was `refuses` before and is `refuses` after, because what it
#:   now reaches is `FileSaver.save`'s overwrite prompt and `GenericDialog.layout`'s
#:   column-growth pass.
#: * `Histogram.setup_dialog` and `RoiManager.delete` likewise swap one refusal for a
#:   reachable other.
#:
#: So the column that is supposed to say *how much still refuses* is flat across a landing
#: that paid a 142-line class and freed a menu row, and the honest reading is the one #613's
#: paragraph reached from the other end: this census measures **methods of credited
#: classes**, and a mechanism paid underneath that population is invisible to it in both
#: directions. #615 found the population missing new work; this finds it missing work
#: *removed*.
#:
#: `MODULES` 304 -> **306** on two new modules (`ij1/yes_no_cancel_dialog.py` and
#: `ui/yes_no_cancel_dialog.py`, one in each layer), `REFUSING_DEFS` 339 -> **335** and
#: `WHOLE_BODY_REFUSALS` 83 -> **82**. Four raisers left and **none arrived** — the first
#: landing in this ledger with a one-way move on that count — and exactly one of the four
#: was a door: `next_image_opener._refuse`, whose whole body was the raise. The other three
#: are branch refusals with ij1's own statements above them. The new class raises too, but a
#: `RuntimeError` naming an uninstalled seam is not a `NotTranscribed` and neither count
#: sees it, which is `ij1/generic_dialog.show_dialog`'s arrangement exactly and is the
#: distinction these two numbers are for.
#: **889/1230/1 -> 893/1234/1 over 2120 -> 2128 methods with
#: [#621](https://github.com/aseeber/PyFiji/issues/621)**: eight arrived, none left, **none
#: flipped**, split four `built` to four `refuses`. Measured the same way the two entries
#: above were — `transcribed_methods()` dumped from a tree built out of `git show
#: origin/main:<path>` and from the branch, and the two dicts diffed — because 4+4=8 is
#: consistent with several flip patterns and arithmetic on totals cannot tell them apart.
#:
#: The eight are two classes entire: `Selection.<init>` (`built`), `Selection.run` and
#: `Selection.create_selection_from_mask` (`refuses`), and `ThresholdToSelection`'s
#: `<init>`, `setup`, `set_show_status` (`built`) with `convert` and `run` (`refuses`).
#:
#: **AND THE TWO COUNTS ON THIS PAGE MOVED BY FOUR AND BY SEVEN AND SHARE EXACTLY ONE
#: MEMBER.** `REFUSING_DEFS` goes 335 -> **342** on seven arriving `raise NotTranscribed`
#: sites, derived the same way:
#:
#: * `ij1/selection.py::_refuse` — the one door, and the whole of `WHOLE_BODY_REFUSALS`'
#:   82 -> **83**;
#: * `ij1/selection.py::Selection.run` — a branch, on nineteen of twenty-one arguments;
#: * `ij1/threshold_to_selection.py::_values` — a branch, on one of four processor types;
#: * `ij1/shape_roi.py::parse_path`, `create_roi`, `get_float_polygon` and `get_mask` —
#:   four branches in the `ShapeRoi` parser.
#:
#: Only **`Selection.run`** is in both lists. The census's other three (`convert`, `run`,
#: `create_selection_from_mask`) hold no `raise` of their own and are `refuses` because one
#: is reachable below them; the other six raisers are either a free function or a method of
#: a module that is not a credited class. So the clearest statement these two numbers have
#: ever made about being different populations is a single landing where one moved by four,
#: the other by seven, and their intersection is one def.
#:
#: **`ij1/shape_roi.py` IS THE THIRD MEMBER OF THE MODULE-NOT-A-CLASS BLIND SPOT AND THE
#: FIRST BY DESIGN.** Five of this landing's refusing defs and eight of its built functions
#: are in that file — `ShapeRoi`'s whole path parser, which produces half of the row's
#: committed digest — and **not one of them is in the census's eight**, because the module
#: has been free functions over `roi.Roi` since #548 (ADR 0007 §6's ruling for the eleven
#: `Roi` subclasses). #613 found this blind spot on a class that renamed itself, #615 on one
#: that stopped being a class, and this is the first on a class that was *never* one here,
#: by a decision an ADR took. Three causes, one blind spot, and `--check` sees none of them.
#:
#: `MODULES` 306 -> **308** on two new modules, both in `ij1/`
#: (`threshold_to_selection.py`, `selection.py`) — the first pair in a while with none in
#: `ui/`, because a selection has no widget.
#:
#: **893/1234/1 -> 894/1237/1 over 2128 -> 2132 methods with
#: [#623](https://github.com/aseeber/PyFiji/issues/623)**: four arrived, none left, **none
#: flipped**, measured rather than inferred — `transcribed_methods(Graph(<head>/src/pyfiji))`
#: against the same call on the working tree, with `<head>` a `git archive HEAD src` unpacked
#: into `build/`. The four are one class entire: `Text.<init>` (`built`) with `Text.run`,
#: `Text.show_dialog` and `Text.dialog_item_changed` (`refuses`).
#:
#: **AND `REFUSING_DEFS` IS FLAT AT 342 BECAUSE IT GAINED ONE AND LOST ONE**, which is the
#: first landing in this ledger where that number holds still over a *moving* population
#: rather than over a still one. The gain is `ij1/text.py::Text.dialog_item_changed`, a
#: branch on the `Color:` choice naming `Toolbar.setForegroundColor`; the loss is
#: `ij1/roi_defaults_dialog.py::get_color_name`, whose `Colors.colors2` raise said in as many
#: words that the table it wanted *"would have no reader"* — and the reader arrived in the
#: same commit, three modules over, as `text.color_to_string2`. `WHOLE_BODY_REFUSALS` is
#: flat at 83 and both of those are branches, so the pair's usual split does not even get a
#: chance to show: what this landing demonstrates instead is that a flat `REFUSING_DEFS` can
#: mean *one in, one out* and the count has no way to say so. The decomposition above is a
#: hand count of two `raise` statements, one added and one deleted, and it is the only
#: evidence this entry has for the claim.
#:
#: `MODULES` 308 -> **309** on one new module, `ij1/text.py`, with none in `ui/` — because
#: the `Fonts` window is a `GenericDialog` and `ui/generic_dialog.py` already renders those.
#: That is the whole of why this row's mechanism entry was mispriced; see
#: `simple_commands.NOT_TRANSCRIBED`'s struck `"fonts"` comment.
#: **[#622](https://github.com/aseeber/PyFiji/issues/622) moves exactly one of the three,
#: and it is the one that has never moved alone**: `WHOLE_BODY_REFUSALS` 83 -> **82** with
#: `MODULES` and `REFUSING_DEFS` both flat, over a barrier census that is byte-identical —
#: 894/1237/1 over 2132 methods, nothing arrived, nothing left, nothing flipped.
#:
#: The decomposition is **two** `def`s and it was measured rather than counted by hand —
#: `Graph(<head>/src/pyfiji)` against the working tree, the same move the barrier census
#: uses, after #623 recorded that a flat `REFUSING_DEFS` can mean *one in, one out* and
#: that the number has no way to say so. It does here: out `ij1/lut_viewer.py::_refuse`,
#: in `pyfiji/raster_painter.py::_bresenham`, and nothing else in either direction.
#: `_refuse` went because the row's refusal is now raised one frame down, in the painter —
#: a transcription that draws every statement of its own picture does not need a door —
#: and `_bresenham`'s raise is a **branch** (the half-integer step no measured slope
#: produces), so it lands in `REFUSING_DEFS` and not in `WHOLE_BODY_REFUSALS`. One
#: whole-body out, none in: 83 -> 82.
#:
#: **And the landing's other three raises are invisible to both counts**, which is worth
#: knowing before the next reader tries the arithmetic. `_refusal_raises` matches a `raise`
#: whose exception is spelled `NotTranscribed`; `raster_painter.py` raises
#: `_not_transcribed(...)`, a helper that *returns* one, so **none** of that module's
#: eleven refusals has ever been in `REFUSING_DEFS` — only `_bresenham`, which spells the
#: class. `RasterPainter.set_font` therefore left the refusing set without moving a pin,
#: and `draw_string` gained a second arm without moving one either. The count is of a
#: **spelling**, not of a refusal, and that is true of it on every past landing too.
#:
#: And the barrier census not moving at all is a second reading of #615's blind spot from
#: the other side: `ij1/lut.draw_color_bar` is 14 statements of `LookUpTable.java:82-94`
#: arriving, and `transcribed_methods` cannot see it, because it wants a Python **class**
#: named after the ij1 class and `lut.py` holds `ij.LookUpTable`'s methods as module
#: functions beside `ij.process.LUT`'s dataclass. A method that lands inside another
#: class's module is invisible to this census by construction.
#:
#: **[#629](https://github.com/aseeber/PyFiji/issues/629) moves two of the three and the
#: pair reads as a correction to the paragraph above it.** `MODULES` 309 -> **311**,
#: `REFUSING_DEFS` 342 -> **343**, `WHOLE_BODY_REFUSALS` **flat at 82** — decomposed the
#: same way, `git archive HEAD` against the working tree:
#:
#:     modules   in  `pyfiji/ij1/lut_window.py`, `pyfiji/ui/lut_window.py`;  out none
#:     refusing  in  `pyfiji/raster_painter.py::draw_string`;                out none
#:
#: **The arriving refusal is a `def` that was already refusing**, which is the spelling
#: finding above arriving from the other side. `draw_string` raised twice before this
#: landing and was in neither count, because both raises were `raise _not_transcribed(...)`;
#: it now draws text, keeps one of those arms, and adds three raises spelled
#: `NotTranscribed` for the absences a rasteriser has (no face set, an unmeasured size, a
#: code point outside the atlas). So the def went from *refusing and invisible* to
#: *drawing and visible*, and the pin moved **up** on a landing that made the method work.
#: A count of a spelling cannot report that, and this is the clearest instance of it the
#: tool has had.
#:
#: **And `roi.draw_roi` gained a raise and moved nothing**, which is the same blindness in
#: its other direction: the pin counts *defs*, so a function that already had a reachable
#: `raise NotTranscribed` can grow a second mechanism — here `ij.gui.TextRoi.drawText`, the
#: subtype fork that had been drawing a label's box in silence — without the number
#: twitching. Two raises arrived in this landing's `src/`; the count moved by one, and the
#: one it moved for is not the one that stopped a silent wrong answer.
#:
#: **And the barrier census is byte-identical again — 894/1237/1 over 2132 — for a FOURTH
#: distinct reason.** `ij1/lut_window.py` is a Python class named `LutWindow` transcribing
#: an ij1 class named `LutWindow`, which is exactly the shape `transcribed_methods` wants,
#: and `--method LutWindow.list` still answers *not a class `claim_audit.transcribed_classes`
#: credits*. The index keys on a `<ClassName>.java` citation in the module's docstring head
#: and `LutWindow` is **package-private inside `LutViewer.java`** — ij1 has no
#: `LutWindow.java` for it to cite, so no module can ever be credited with it. The family
#: now has four causes and one symptom: #613's class that renamed itself, #615's module that
#: stopped being a class, #621's module that was never a class here by an ADR, and this —
#: a class that has no file of its own in ij1. The first three are about this port's shape
#: and the fourth is about **ij1's**, which is the one a reader of those three would not
#: have predicted.
#:
#: **[#631](https://github.com/aseeber/PyFiji/issues/631) moves all three, and it is the
#: first landing in nine where the two refusal pins move *together and downwards*.**
#: `MODULES` 311 -> **312**, `REFUSING_DEFS` 343 -> **342**, `WHOLE_BODY_REFUSALS`
#: 82 -> **81**, decomposed against a `git archive HEAD` tree rather than reasoned:
#:
#:     modules   in  `pyfiji/ui/control_panel.py`;        out none
#:     refusing  in  none;   out `ij1/control_panel.py::_refuse`
#:
#: One `def` left and it was a whole-body raise, so both counts fall by exactly one and no
#: other module moves a figure — measured per file, not inferred from the totals, which is
#: what the two entries above this one each had to learn.
#:
#: **And the census is NOT byte-identical, for the first time in four landings: 894/1237/1
#: over 2132 -> 899/1254/1 over 2154.** Twenty-two methods arrive, **none leaves and none
#: flips**, and every one of the twenty-two is a method of `ControlPanel`. `TreePanel` — the
#: window this landing actually built, 350 lines of `ui/control_panel.py` — contributes
#: **zero**, for the fourth cause the entry above names and the second instance of it: the
#: class is package-private inside `ControlPanel.java`, so `claim_audit.transcribed_classes`
#: has no `TreePanel.java` citation to key on. Two consecutive landings have now built a
#: window whose ij1 class shares a file with its plugin, and both were invisible here.
#:
#: **Seventeen of the twenty-two read `refuses` and not one of them raises anything**, which
#: is the name fallback priced by `--census --strict` showing up in a shape worth recording:
#: `ControlPanel.p_str_to_key` calls `keyword.split(",")` — a **Python string method** — and
#: `split` resolves by name to `ChannelSplitter.split`, which refuses. So a builtin's method
#: name colliding with a transcribed ij1 method name puts 321 refusals behind a function that
#: does string arithmetic. The fallback is declared and counted; what is new is that the
#: colliding name need not be a method of anything in this port at all.
#:
#: **[#630](https://github.com/aseeber/PyFiji/issues/630) moves two of the three, and both
#: move *up* on a landing that built a row.** `MODULES` **flat at 312**, `REFUSING_DEFS`
#: 342 -> **343**, `WHOLE_BODY_REFUSALS` 81 -> **82**. The decomposition is one line and it is
#: a `git diff` rather than a tree comparison, because exactly one `def` in `src/pyfiji`
#: raises that did not:
#:
#:     git diff -U0 -- src/pyfiji | grep -E "^[+-].*NotTranscribed"
#:
#: `window_manager._refuse_second_pass` is `WindowManager.java:480-490`'s second pass over
#: the non-image windows, unreachable from every caller this port has because `:477-479`
#: returns first inside a quit. It is a `def` that is an address, so it joins **both** counts
#: and the 262-against-81 split this tool's header prints stays at 261-against-82.
#:
#: **It was a branch refusal for about an hour and the reason it is not is another
#: instrument's.** The first draft put the raise at the end of `close_all_windows`, which
#: moved `REFUSING_DEFS` alone — and `tools/silent_arms.py` then read that whole method as a
#: scope where *every* path raises, because `_always_raises` walks top-level statements and
#: an `ast.If` with no `else` is not a form it models, so `if imagej.quitting(): return True`
#: is invisible to it. A method that returns on every reachable path would have become the
#: first member of a population #195 measured empty. The repair was in the transcription and
#: it is the house idiom with its own reason, which is why the pin here moves the way it
#: does: **where a refusal is placed decides which of these two counts sees it**, and that is
#: a property of the port's shape rather than of the absence.
#:
#: **The census moves 899/1254/1 over 2154 -> 900/1255/1 over 2156, two methods arrive, none
#: leaves and none flips — and the landing added four.** The two it sees are `Commands.ij`
#: (`built`) and `Commands.quit` (`refuses`). The two it cannot are `Ij.cleanup` and
#: `WindowManagerState.close_all_windows`, and they are a **fifth and sixth** instance of the
#: blind spot #613, #615, #621, #629 and #631 each recorded — with a difference worth the
#: line: those were about ij1's shape (`LutWindow` and `TreePanel` are package-private inside
#: another class's file, so no `.java` citation can name them) and these are about **this
#: port's own renaming**. `transcribed_methods` keys on a Python class whose name is the ij1
#: class's, and `ij1/ij.py` spells it `Ij` because `IJ` is the singleton, while
#: `ij1/window_manager.py` spells it `WindowManagerState` because `WindowManager` is the
#: instance. Neither class has ever had a row in this census — measured, `205` class names
#: and not one of `Ij`, `IJ`, `WindowManager`, `WindowManagerState` — so two of the port's
#: most-called classes are permanently outside it, and every landing that touches them has
#: been under-counted here without saying so.
#:
#: **900/1255/1 over 2156 -> 909/1277/1 over 2187 with
#: [#612](https://github.com/aseeber/PyFiji/issues/612)**: thirty-one arrive, none leaves,
#: **none flips**, nine `built` and twenty-two `refuses`.
#:
#: **Zero flips across a landing that built twelve macro built-ins is the reading worth
#: keeping**, and the reason is where the new refusals sit. #614's listener registry made
#: nine methods flip `built` -> `refuses` by subscribing a *publisher* to a callback that can
#: refuse; these thirty-one are leaves of a chain that already existed —
#: `Functions.draw_string` reaches `image_processor.draw_string`, which was `refuses` before
#: the landing and is `refuses` after — so the column grows and nothing already in it moves.
#: A slice that adds **callers** to an existing graph flips nothing; one that adds a
#: **listener** flips everything upstream of it.
#:
#: **AND THE MODULE-NOT-A-CLASS BLIND SPOT IS MEASURED AGAIN, ON TWO MORE MODULES.** The six
#: colour functions this landing added to `ij1/toolbar.py` — `set_foreground_color`,
#: `set_background_color`, their two value forms, `get_foreground_color`/
#: `get_background_color` and `set_roi_color` — are **not** in the thirty-one, and neither is
#: `ij1/colors.py`'s `to_color` or its refusing `get_color`, for #615's reason:
#: `transcribed_methods` requires a Python *class* named after the ij1 class. `ij.gui.Toolbar`
#: is a module here and `ij.plugin.Colors` is a module of two functions. So the disagreement
#: set named in #615's entry — `toolbar`, `menus`, `prefs`, `undo`, `macro_installer`'s module
#: half — gains `colors`, and this is the **seventh and eighth** instance of a blind spot
#: #613, #615, #621, #629, #631 and #630 each recorded.
#:
#: `MODULES` 312 -> **313** on one new module, `ij1/colors.py`. The branch that carried this
#: landing added two and this tree takes one, because `ij1/selection.py` arrived on main with
#: #621 while #612 was open — the two tickets wrote the same module for different arms of the
#: same chain, and reconciling them is where `"rect"` turned up missing from
#: `selection.UNBUILT_ARGUMENTS`.
#:
#: `REFUSING_DEFS` 343 -> **353** and `WHOLE_BODY_REFUSALS` 82 -> **83**: ten raisers arrive,
#: **none leaves**, and exactly **one** of the ten is a door — the widest this pair has ever
#: split. Decomposed per def against the same `git archive` tree, the ten are
#: `colors.get_color`, `color_picker.update`, `Ij.select_window_by_title` and seven of
#: `Functions`: `set_color`, `set_font`, `make_rectangle`, `set_batch_mode`, `draw_string`,
#: `get_list` and `_drawing_color`. `colors.get_color` is the door and the other nine each
#: have ij1's own statements above them — `set_color`'s string arm and its triple arm run and
#: only the one-argument arm raises, `set_font` parses every style word and raises only on
#: `"user"`, `make_rectangle` parses five arguments and raises only on the rounded form,
#: `set_batch_mode` runs four of its five arms. **Nine to one is what a transcription of a
#: chain looks like**, as against the declarations of one that every entry above records.
#:
#: **THE BARRIER CENSUS IS BYTE-IDENTICAL AT 909/1277/1 OVER 2187 ACROSS
#: [#628](https://github.com/aseeber/PyFiji/issues/628), WHICH ADDED TWO MODULES AND ABOUT
#: NINE HUNDRED LINES.** Not one of them is visible here, and the two reasons are the two
#: this entry has been recording since #613. `ij1/jpeg_writer.py` holds `ij.plugin.JpegWriter`
#: as **module functions** — `run`, `save`, `save_as_jpeg`, `set_quality`, `get_quality`,
#: `enhance_quality`, `disable_chroma_subsampling` — because ij1's class is two statics and
#: five methods with no instance state worth a class, so #615's module-not-a-class
#: disagreement set gains `jpeg_writer` as its **ninth** instance. And `ij1/jpeg_image_writer.py`
#: is a JDK stand-in with no ij1 class behind it at all, which is `zip_output_stream`'s and
#: `png_image_writer`'s position: there is no `.java` citation for `com.sun.imageio` to key on.
#: So a landing can retire a mechanism, empty a refusal table and build an entropy coder, and
#: this census answers *nothing happened*.
#:
#: `MODULES` 313 -> **315**, both new; `REFUSING_DEFS` 353 -> **355** and
#: `WHOLE_BODY_REFUSALS` **flat at 83**. Decomposed per def: the two arriving raisers are
#: `jpeg_image_writer.write` and `jpeg_image_writer.BufferedImage.__post_init__`, **neither a
#: door** — `write` runs its guard and then encodes, and `__post_init__` refuses only the
#: BufferedImage types `JpegWriter.java:48` and `:52` cannot produce — and `ij1/jpeg_writer.py`
#: contributes **none at all**, which is the first module this port has added that transcribes
#: a whole ij1 class with nothing left to refuse. Nothing leaves: `file_saver.save_as_jpeg`
#: stopped refusing by *calling* `_refuse_format` rather than by raising, so its departure was
#: never in this count — a row can run and move neither pin.
#:
#: **[#636](https://github.com/aseeber/PyFiji/issues/636) SWAPS A DOOR FOR A BODY AND LOSES
#: A RAISE THAT WAS WRONG ABOUT ITS OWN PREMISE.** `MODULES` **flat at 315**,
#: `REFUSING_DEFS` 355 -> **354**, `WHOLE_BODY_REFUSALS` 83 -> **82**. Decomposed per def
#: against `origin/main`: in is `text_roi.draw_text`; out are `calibration_bar._refuse` and
#: `filler.Filler.setup`, and nothing else moves in either direction.
#:
#: The first pair is this count's cleanest worked example of what the split measures. The def
#: that left was an **address** — four lines whose whole body is a raise, standing in for a
#: method nobody had written — and the def that arrived is that method, sixty statements of
#: `TextRoi.drawText` with four refusals *inside* it (no text, a magnification, a rotation,
#: an unmeasured width for `CENTER`/`RIGHT`), none of them on the arm a click takes. On its
#: own that pair would have left `REFUSING_DEFS` flat and moved `WHOLE_BODY_REFUSALS` alone,
#: which is the distinction `REFUSING_DEFS` cannot draw and is why both pins exist.
#:
#: **The second departure is the one worth the ledger line, and no instrument found it.**
#: `Filler.setup:24-28` refused a text selection on the stated ground that `getAngle()` was
#: a question this port could not ask. It could: `Roi.angle` has been a field since #378.
#: What made it *read* as unanswerable was one layer down — `roi_decoder._text_roi` read the
#: blob's angle (`RoiDecoder.java:477`) and dropped it — so the premise was false about this
#: tree and true about this tree's behaviour, which no `--check` here distinguishes. The arm
#: is three statements with no drawing in it (`IJ.error`, `return DONE`) and is transcribed;
#: the unrotated case now falls through to `roi.draw_pixels`, where ij1 puts it. A refusal
#: standing in front of a field that exists is a thing this pin counts and cannot see.
#:
#: **The barrier census is byte-identical at 909/1277/1 over 2187 for a FIFTH distinct
#: reason, and it is the plainest one yet.** `ij/gui/TextRoi.java` is 743 lines and this
#: landing transcribed its drawing half; `src/pyfiji/ij1/text_roi.py` is **free functions**
#: by its own ruling at the top of the file (`roi.py:1001-1003`: PyFiji's one `Roi` has no
#: text subclass, so every `instanceof TextRoi` arm is dead), so there is no Python class
#: named `TextRoi` for `claim_audit.transcribed_classes` to key on and there never can be.
#: #615's module-not-a-class disagreement set gains `text_roi` as its **tenth** instance —
#: and unlike `jpeg_writer` (#628, ninth) this one is not a shape ij1 happened to have: it is
#: **ADR 0007 §6 deciding there is no class**, which is the port's own architecture making a
#: census blind. A landing can build the method a mechanism queue was named after and this
#: count answers *nothing happened*.
#:
#: **[#638](https://github.com/aseeber/PyFiji/issues/638) IS THE FIRST LANDING TO MOVE THESE
#: TWO BY RETIRING A REFUSAL THAT WAS ALREADY ANSWERED SOMEWHERE ELSE IN THE REPOSITORY.**
#: `MODULES` is flat at 315; `REFUSING_DEFS` 354 -> **352** and `WHOLE_BODY_REFUSALS`
#: 82 -> **81**, decomposed by diffing the `raise` sites rather than by subtraction:
#:
#:   * out, `benchmark._refuse` — the only **whole-body** one, and the one that makes the
#:     two pins move by different amounts;
#:   * out, `plugin_filter_runner.mask_of`, which refused the polygon family and the
#:     composite;
#:   * out, `image_processor.roi_mask`, which refused the composite and the rounded
#:     rectangle in two raises inside one def — the pin counts defs, so the pair is one;
#:   * in, `roi.get_mask`, which keeps the rounded rectangle and nothing else.
#:
#: **Three transcriptions of `Roi.getMask()` became one, and two of the three were refusing
#: something `tools/command_survey.py` had been building since #314.** That is the shape
#: this pin is structurally unable to notice: it counts raises in `src/pyfiji`, a tool is
#: not in `src/pyfiji`, and *a refusal whose answer exists in a tool* is indistinguishable
#: here from *a refusal whose answer exists nowhere*. Two of the three defs that left were
#: the first kind and had been for hundreds of issue numbers.
#:
#: **The barrier census moves 909/1277/1 over 2187 -> 909/1279/1 over 2189, and the number
#: that does not move is the finding.** Three methods arrived (`roi.get_mask`,
#: `particle_analyzer.draw_particle`, `draw_outline`) and one left (`benchmark._refuse`),
#: which is the `+2`. **`built` is flat at 909, and two of the three arrivals are the
#: retirement of a refusal.** Nothing flipped either way.
#:
#: That is the barrier measuring *reachability* and not *coverage*, stated by a landing
#: built to make it obvious: `plugin_filter_runner.mask_of` and `image_processor.roi_mask`
#: stopped refusing the polygon family and the composite, and both still read `refuses`,
#: because the one transcription they now call still declines the **rounded** rectangle —
#: and a refusal anywhere downstream colours every caller. So a landing can answer two of a
#: method's three unbuilt arms, delete two refusals and add none, and this column will not
#: move until the last arm lands. The three numbers say how much of the call graph is
#: *clean*, which is a different question from how much of it is written.
#:
#: **[#637](https://github.com/aseeber/PyFiji/issues/637) moves the barrier census
#: 909/1279/1 over 2189 -> 923/1308/1 over 2232, the largest single arrival this column has
#: recorded, and all 43 arrivals are one class.** `ij/plugin/AVI_Reader.java` is 1,634 lines
#: and `ij1/avi_reader.py` now transcribes the RIFF walk, the `BITMAPINFOHEADER`, the `idx1`
#: index and eight uncompressed layouts, so `AVI_Reader` goes from **3** transcribed methods
#: to **46** -- `__init__`, `run` and `show_dialog` were the whole of it -- and the class now
#: reads **15 `built` against 31 `refuses`**. The split is the five `ARM_GAPS` arms doing
#: exactly what a refusal does to this walk: `imageio`, `yuv`, `avi2index`, `oversized` and
#: `hyperstack` are raised where ij1 branches to them, and every method that can reach one of
#: them is coloured by it.
#: **Nothing left**, and `MODULES`, `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` are all three
#: flat, because the module already existed and its one raiser is still one raiser: the five
#: arms call `_refuse`, so a landing that writes 1,578 lines of transcription moves the pin
#: trio by zero while moving this census by 43.
#:
#: **And the one method that FLIPPED did not change.** `AVI_Reader.<init>` read `built`
#: before and reads `refuses` now, and the only edit to its body is `super().__init__()`,
#: because the class became a `VirtualStack` -- which is what `makeStack:420-421` makes it in
#: ij1. `VirtualStack.<init>` itself reads `built`, so the flip is not that: `super` resolves
#: to the `attr:loose` bucket and `__init__` is a **name**, so the walk's by-name fallback
#: hands that one call edge every `__init__` in `src/pyfiji` -- **242** of them, some of
#: which refuse. That is the 27.6% `by-name` row of the census pane arriving as a verdict rather
#: than as a percentage, and it is a property of every class in this port that calls `super`.
#: The honest reading is that this flip is about the walk and not about `AVI_Reader`, and the
#: honest consequence is that `built` is a **lower** bound wherever inheritance is used.
#: **[#648](https://github.com/aseeber/PyFiji/issues/648) is a plain one-and-one, and what
#: makes it worth a line is that nothing was built.** `MODULES` flat at 315;
#: `REFUSING_DEFS` 352 -> **351** and `WHOLE_BODY_REFUSALS` 81 -> **80**, on one def:
#: `java_properties._refuse`, a four-line address standing in front of a row that #646's R1
#: then let run. No raiser arrived to replace it, which is the first time since #628 that a
#: landing has moved this trio in one direction only.
#:
#: The #636 entry above calls a def like this *an **address** — four lines whose whole body
#: is a raise, standing in for a method nobody had written* — and pairs it with the sixty
#: statements that replaced it. **This one has no such pair**, because what it stood in
#: front of was never a method: `JavaProperties.doFullDump` is not transcribed here and will
#: not be, and the three hundred-odd statements `JavaProperties.run` gained are all `built`.
#: So the two pins fall together, the way they do whenever the departing def is a
#: whole-body raise, and this column cannot say that the thing being refused is still absent
#: — which it is, correctly, and the honest record of that is `mechanism_reach`'s tenth way
#: for a filing to be wrong rather than anything here.
#:
#: **The barrier census goes 921/1314/1 over 2236 -> 927/1314/1 over 2242, and `refuses` is
#: flat at 1314 across the whole of it.** Six methods arrive and all six are `built`
#: (`JavaProperties.__init__`, `run`, `_prefs_block`, `_show`, `_runtime_line`,
#: `do_full_dump`); one leaves (`_refuse`); **nothing flipped in either direction**. That is
#: the first landing in this column's history where `built` rises by exactly the arrivals
#: and `refuses` does not move at all, and the reason is the thing #637's entry above
#: records from the other side: a refusal anywhere downstream colours every caller, so a
#: class whose new methods call only built things adds to one column and leaves the other
#: alone. `AVI_Reader` added 43 methods and 31 of them read `refuses`, because five
#: `ARM_GAPS` raises sat under them. `JavaProperties.run` reaches `system_properties`,
#: `prefs.bit`, `ij.get_directory`, `menus.plugins_path`, `gui.screen_bounds` and
#: `text_window.open_window`, and not one of those can raise `NotTranscribed`.
#:
#: Worth one more line, because it is the inverse of the #638 entry seven paragraphs up:
#: there, two defs stopped refusing and this column did not move. Here one def stopped
#: refusing and the column moved by six, none of which is that def. **The census answers
#: *how much of the call graph is clean*, and a cleanly-built caller moves it further than
#: the refusal it replaced ever did.**
#: **#657 moves all three at once, which four of the five landings before it did not.**
#: `ui/memory_monitor.py` is a module, so `MODULES` goes 315 -> 316; `memory_monitor._refuse`
#: and `raster_painter._bresenham`'s half-integer raise both leave, so `REFUSING_DEFS` falls
#: by two and `WHOLE_BODY_REFUSALS` by one — `_refuse` was a whole body and `_bresenham`'s
#: raise sat inside a loop. The asymmetry is the thing worth reading: a whole-body refusal
#: is a def that does nothing else, and `_bresenham` had eleven statements around its raise,
#: so the two counts measure *how many functions can refuse* and *how many exist only to*.
#: A ticket that retires a guard inside a working function moves the first and not the
#: second, and this is the first landing in this file's history to do both in one commit for
#: two different reasons.
#: **#655 moves two of the three and the third is the reading.** `MODULES` is flat at 316 —
#: the landing wrote no module, it wrote four functions into two that existed — and
#: `REFUSING_DEFS`/`WHOLE_BODY_REFUSALS` each fall by exactly one, on `hotkeys._refuse`
#: leaving. That is the #648 shape repeated, a whole-body raise departing and both counts
#: moving together, and the #657 entry above is what makes it worth a line: that one moved
#: the two counts by *different* amounts and said the difference measures *how many
#: functions can refuse* against *how many exist only to*. Here they move together, which
#: is what a ticket that retires nothing but an address looks like.
#:
#: **The barrier census goes 928/1318/1 over 2247 -> 928/1319/1 over 2248, and the single
#: arrival is on the refusing side.** `Hotkeys.remove_hotkey` is the method that ends this
#: mechanism's absence and it reads `refuses`, because every statement in it is a dialog:
#: `GenericDialog.show_dialog`, `IJ.show_message`, `IJ.show_message_with_cancel`. **So a
#: landing that retires a `MECHANISM_NAMES` entry moved `built` by nothing**, which is the
#: converse of the #648 entry above and sharper than the #637 one: there a decoder's new
#: methods read `refuses` because five named gaps sat *under* them, and here the gaps are
#: in the widgets the method must use to be a dialog at all. A row cannot be clicked without
#: them, so a method that is faithful to a dialog-shaped arm cannot be a barrier.
#:
#: `menus.uninstall_plugin`, `menus.save_preferences` and `menus.plugins_prefs` are **not in
#: this population at all** and that is this file's own shape rather than an omission:
#: `transcribed_methods` keys on `(class, method)` and `ij1/menus.py` is a module of free
#: functions with no class to key on. Three of the four functions #655 wrote are invisible
#: here and all three are reached from the fourth, which is counted. Worth knowing before
#: reading a delta of 1 as a landing of 1.
# Batch 2026-11-12 (P6-P9): +1 ij1/ellipse_fitter.py; +3 refusing defs (EllipseFitter.draw_ellipse/make_roi, Roi.get_pixels); +2 whole-body.
# Batch 2026-11-14 (B4): +4 refusing defs in ij1/scale_bar.py (_draw_8bit_overlay, _draw_rgb_overlay, _text_roi_line_x, _validate_text_roi_for_atlas), -3 retired in ij1/image_converter.py (convert_to_hsb, convert_to_hsb32, convert_to_rgb_stack); -1 whole-body (ScaleBar.draw_overlay_on_processor).
# Batch 2026-11-15 (B5): +2 modules (ij1/roi_properties.py, ij1/fits_reader.py); net +3 refusing defs (352 -> 355); net -2 whole-body (79 -> 77, image_info._refuse and macro/button arms retired).
# Batch 2026-11-18 (B6): +11 modules (macros + RoiRotator + 7 Edit>Options dialogs); +10 refusing defs (355 -> 365); -3 whole-body (77 -> 74, Selection/Options/Overlay/Colors arms retired).
# Batch 2026-11-21 (B9): +1 refusing def (365 -> 366, `Ij._do_wand` shift/alt combine & smooth wand macro branch refusals in B9-1).
# Batch 2026-11-21 (B10): -1 refusing def (366 -> 365, retired `wand_tool_options.py` `IJ.doWand` refusal in B10-3).
# Batch 2026-11-22 (B11): +1 module (`ij1/memory.py` in B11-3); -3 refusing defs (365 -> 362) and -2 whole-body refusals (74 -> 72) as `new_plugin._refuse`, `commands._refuse`, and `toolbar.set_tool2` retired.
# Batch 2026-11-22 (B12): +5 modules (`api.py`, `ext/__init__.py`, `ext/entry_points.py`, `ext/auto_threshold.py`, `ext/readers.py`); -1 refusing def (362 -> 361) as all 17 `AutoThresholder` methods are now transcribed in `ij1/auto_thresholder.py` (`get_threshold` no longer raises `NotTranscribed`).
# Batch 2026-11-23 (B13): +1 module (`ext/virtual_stack.py`).
# Batch 2026-11-24 (B17): +1 module (`ext/writers.py` in B17-2); -1 refusing def (`Functions.set_color` 1-arg `setColor(double)` transcribed in B17-1).
# Batch 2026-11-24 (B19): +1 module (`ext/batch.py` in B19-3).
# Batch 2026-11-25 (B20): +1 module (`ext/zarr_writer.py` in B20-3); `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` flat.
# Batch 2026-11-26 (B21): `MODULES` flat at 340; `REFUSING_DEFS` flat at 360 (-1 `avi_writer._refuse` in B21-2, +1 `Functions.do_string` in B21-1); `WHOLE_BODY_REFUSALS` 72 -> 71 (-1 `avi_writer._refuse` in B21-2).
# Batch 2026-11-27 (B22): `MODULES` 340 -> 343 (+3 `ui/printer_qt.py`, `ext/samples.py`, `ext/reproducibility.py`); `REFUSING_DEFS` 360 -> 357 (-3); `WHOLE_BODY_REFUSALS` 71 -> 69 (-2 `plugin_installer._refuse`, `printer._refuse`); barrier census 957/1472/4 (2433) -> 963/1470/4 (2437).
# Batch 2026-11-27 (B23): `MODULES` flat at 343; `REFUSING_DEFS` 357 -> 356 (-1 `Functions.do_string` in B23-2, -1 `overlay_labels._refuse` / +1 `Overlay.xor` in B23-1); `WHOLE_BODY_REFUSALS` flat at 69 (-1 `overlay_labels._refuse`, +1 `Overlay.xor`); barrier census 963/1470/4 (2437) -> 996/1491/6 (2493).
# Batch 2026-11-27 (B24): `MODULES` flat at 343; `REFUSING_DEFS` 356 -> 354 (-2: `Rotator.rotate_overlay` and `Transformer.rotate_overlay` retired in B24-3); `WHOLE_BODY_REFUSALS` flat at 69; barrier census 996/1491/6 (2493) -> 995/1493/6 (2494).
# PR #660 (#652): `MODULES` flat at 343; `REFUSING_DEFS` 354 -> 353 and `WHOLE_BODY_REFUSALS` 69 -> 68 (-1 `thread_lister._refuse` retired as `Threads` runs under ADR 0018 R1); barrier census 995/1493/6 -> 995/1492/7 over 2494 (`ThreadLister.run` flipped `refuses` -> `unresolved`).
# Batch 2026-11-27 (B25): `MODULES` flat at 343; `REFUSING_DEFS` 353 -> 343 (-10 retired across `RoiManager` B25-1, `Functions` B25-2, `Opener`/`IJ` B25-3); `WHOLE_BODY_REFUSALS` flat at 68; barrier census 995/1492/7 (2494) -> 995/1497/7 (2499).
# Batch 2026-12-01 (B26): `MODULES` flat at 343; `REFUSING_DEFS` 343 -> 340 (-3: `EllipseFitter.draw_ellipse`, `RoiManager.update`/`rename`/`flatten` vs `MultiMeasure`/`Sort`/`Remove`, `Analyzer.measure_angle`/`measure_length`, `Functions` B26-3); `WHOLE_BODY_REFUSALS` 68 -> 67 (`EllipseFitter.draw_ellipse` retired); barrier census 995/1497/7 (2499) -> 992/1518/7 (2517).
# Batch 2026-12-01 (B27): `MODULES` 343 -> 346 (+3: `binary_interpolator`, `roi_interpolator`, `macro_builtins_roi_color`); `REFUSING_DEFS` 340 -> 344; `WHOLE_BODY_REFUSALS` flat at 67; barrier census 992/1518/7 (2517) -> 995/1534/7 (2536).
# Batch 2026-12-01 (B28): `MODULES` 346 -> 347 (+1: `macro_builtins_ui_misc`); `REFUSING_DEFS` 344 -> 341 (retired `ZProjector` 6, `CurveFitter.get_plot`, `RoiManager.set_properties` vs `macro_builtins_ui_misc` + `macro_builtins_image_io`); `WHOLE_BODY_REFUSALS` flat at 67; barrier census 995/1534/7 (2536) -> 1000/1546/7 (2553).
# Batch 2026-12-02 (B29): `MODULES` 347 -> 349 (+2: `minimizer`, `macro_builtins_fit_plot`); `REFUSING_DEFS` 341 -> 330 (-11 net across `CurveFitter`, `FractalBoxCounter`, `RGBStackMerge`, `ImageConverter`, `StackConverter`, `Thresholder`, `macro_builtins_fit_plot`); `WHOLE_BODY_REFUSALS` 67 -> 62; barrier census 1000/1546/7 (2553) -> 1050/1557/7 (2614).
# Batch 2026-12-03 (B30): `MODULES` 349 -> 350 (+1: `color_space_converter`); `REFUSING_DEFS` 330 -> 316 (-14 net across `CurveFitter`, `LineGraphAnalyzer`, `ImageConverter`, `StackConverter`, `macro_builtins_roi_color`); `WHOLE_BODY_REFUSALS` 62 -> 61; barrier census 1050/1557/7 (2614) -> 1055/1586/7 (2648).
# Batch 2026-12-03 (B31): `REFUSING_DEFS` 316 -> 295 (-21 net across `FFT`/`FFTFilter`/`FFTCustomFilter`, `Calibrator`/`ImageStatistics`, `IJ`/`Interpreter`/`Batch*`/`Binner`/`Filters3D`/`Rotator`/`ChannelSplitter`, `RoiEnlarger`/`EllipseFitter`/`Selection`/`ZAxisProfiler`); `WHOLE_BODY_REFUSALS` 61 -> 49; barrier census 1055/1586/7 (2648) -> 1069/1595/7 (2671).
# Batch 2026-12-03 (B32): `REFUSING_DEFS` 295 -> 264 (-31 net across `ImageProcessor`/`ColorProcessor`/`MaximumFinder`, `ImageCalculator`/`HyperStackConverter`/`Projector`/`ImageMath`/`FileSaver`, `IJ`/`TextWindow`/`RoiManager`/`Functions`/`macro_builtins_*`, `ImagePlus`/`Calibrator`/`ScaleDialog`/`ImageProperties`/`OverlayCommands`/`Roi`); `WHOLE_BODY_REFUSALS` flat at 49; barrier census 1069/1595/7 (2671) -> 1077/1600/7 (2684).
# Batch 2026-12-06 (B36): `MODULES` 354 -> 357 (+3: `ui/color_thresholder`, `ui/lut_editor`, `ui/channel_arranger`); `REFUSING_DEFS` 139 -> 99 (-40 net across `B36-1`..`B36-8`); `WHOLE_BODY_REFUSALS` 20 -> 13; barrier census 1174/1663/7 (2844) -> 1194/1710/7 (2911).
# Batch 2026-12-06 (B37): `MODULES` 357 -> 362 (+5: `ui/plot_window`, `ij1/debugger`, `ij1/function_finder`, `ext/analysis3d`, `ext/registration`); `REFUSING_DEFS` 99 -> 90 (-9 net across `B37-1`..`B37-8`); `WHOLE_BODY_REFUSALS` 13 -> 11; barrier census 1194/1710/7 (2911) -> 1213/1744/10 (2967).
# Batch 2026-12-06 (B38): `MODULES` 362 -> 367 (+5: `ext/colocalization`, `ext/tracking`, `ext/deconvolution`, `ext/reporting`, `ext/scripting`); `REFUSING_DEFS` flat at 90; `WHOLE_BODY_REFUSALS` flat at 11; barrier census 1213/1744/10 (2967) -> 1161/1796/10 (2967) via `ext/scripting` proxy `by-name` edges.
# Batch 2026-12-06 (B39): `MODULES` 367 -> 373 (+6: `ext/morphology3d`, `ext/spectral`, `ext/stitching`, `ext/filaments`, `ext/segmentation`, `ext/pipeline`); `REFUSING_DEFS` flat at 90; `WHOLE_BODY_REFUSALS` flat at 11; barrier census unchanged at 1161/1796/10 (2967).
# Batch 2026-12-07 (B40): `MODULES` 373 -> 378 (+5: `ext/optical_flow`, `ext/smlm`, `ext/profiling`, `ext/volumes`, `ext/denoise`); `REFUSING_DEFS` flat at 90; `WHOLE_BODY_REFUSALS` flat at 11; barrier census unchanged at 1161/1796/10 (2967).
# Batch 2026-12-07 (B41): `MODULES` 378 -> 383 (+5: `ext/timeseries`, `ext/pathology`, `ext/morphometry`, `ext/classify`, `ext/fourier`); `REFUSING_DEFS` flat at 90; `WHOLE_BODY_REFUSALS` flat at 11; barrier census unchanged at 1161/1796/10 (2967).
# Batch 2026-12-11 (fijera-bench W1): `MODULES` 383 -> 384 (+1: `bench_core`); `REFUSING_DEFS` flat at 87; `WHOLE_BODY_REFUSALS` flat at 9; barrier census unchanged at 1165/1798/10 (2973).
# Batch 2026-12-10 (W6): `MODULES` 384 -> 385 (+1: `ext/doctor` in W6-5); `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` flat at 87 and 9.
# Batch 2026-12-18 (w107-2, Wave 107): `MODULES` 385 -> 386 (+1: `ui/theme`, the Light/Dark/System theme engine from Wave 106); `REFUSING_DEFS` flat at 75; `WHOLE_BODY_REFUSALS` flat at 8; barrier census unchanged at 1165/1800/10.
# Batch 2026-12-18 (w109-2, Wave 109): `MODULES` 386 -> 387 (+1: `ui/crash_log`, the desktop crash logger from Wave 108); `REFUSING_DEFS` flat at 75; `WHOLE_BODY_REFUSALS` flat at 8; barrier census unchanged at 1165/1800/10.
# Batch 2026-12-27 (batch/tiers-1-3): `MODULES` 387 -> 393 (+6 cleanroom Layer-B modules: `ext/display`, `ext/annotations`, `ext/single_cell`, `ext/assay_qc`, `ext/optics`, `ext/plugin_scaffold`); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census 1217/1749/10 (`ext/scripting` `Shim*` removal restored 52 methods `refuses -> built`).
# Batch 2026-12-28 (batch/wave1-improvements): `MODULES` 393 -> 395 (+1 `ui/function_finder`, +1 `ext/bioimaging_plugins`); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census unchanged at 1217/1752/10 (`2,979` transcribed methods).
# Batch 2026-12-28 (batch/wave2-improvements): `MODULES` flat at 395 (`9,384 -> 9,776` defs: +308 T1, +16 T2, +42 T3, +26 T4); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census `1217/1752/10 -> 1218/1753/10` (`2,981` transcribed methods: +1 built `RoiManager._get_hex`, +1 refuses `RoiManager._record_add`).
# Batch 2026-12-28 (batch/wave3-improvements): `MODULES` 395 -> 397 (+2 cleanroom Layer-B modules: `ext/spatialdata_bridge`, `ext/napari_npe2`; `9,776 -> 9,859` defs: +27 T1, +47 T2, +9 T3, +0 T4); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census flat at `1218/1753/10` (`2,981` transcribed methods).
# Batch 2026-12-28 (batch/v0.7.0-rc): `MODULES` flat at 397 (`9,859 -> 9,886` defs: +3 in `ext/pipeline.py`, +24 in `ext/scripting.py`, +0 Layer-A defs); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census flat at `1218/1753/10` (`2,981` transcribed methods).
# Batch 2026-12-29 (batch/boost-waves-1-4, Wave 2C): `MODULES` 397 -> 398 (+1 cleanroom internal Layer-B module `ext/_common.py` consolidating duplicated RGB/metadata/cast/scipy helpers); `REFUSING_DEFS` flat at 62; `WHOLE_BODY_REFUSALS` flat at 6; barrier census flat at `1218/1753/10`.
# Batch 2026-12-31 (fix/linux-desktop-testing): `MODULES` 398 -> 399 (+1 `ui/app_icon.py` QPainter app icon); `REFUSING_DEFS` flat at 60; `WHOLE_BODY_REFUSALS` flat at 6; barrier census flat at `1218/1753/10`.
MODULES = 399               # .py files under src/pyfiji that parse (398 -> 399 with ui/app_icon.py)
# Batch 2026-12-04 (B33): `REFUSING_DEFS` 264 -> 248 (-16 net across B33-1..4); `WHOLE_BODY_REFUSALS` 49 -> 40; barrier census 1077/1600/7 (2684) -> 1082/1611/7 (2700).
# Batch 2026-12-05 (B34): `REFUSING_DEFS` 248 -> 212 (-36 net across B34-1..4); `WHOLE_BODY_REFUSALS` 40 -> 32; barrier census 1082/1611/7 (2700) -> 1136/1651/7 (2794).
# Batch 2026-12-05 (B35): `MODULES` 350 -> 354; `REFUSING_DEFS` 212 -> 139 (-73 net across B35-1..4); `WHOLE_BODY_REFUSALS` 32 -> 20; barrier census 1136/1651/7 (2794) -> 1174/1663/7 (2844).
# batch 2026-12-09 W1-W3: `REFUSING_DEFS` 90 -> 87 and `WHOLE_BODY_REFUSALS` 11 -> 9 as waves 1-3 retired `Roi.get_group_color`/`set_group`, `HyperStackMaker.label_hyperstack`, `ThresholdToSelection` `COLOR_256`, `NewImage.fill_noise_int`, the `awt_image` decoders, `Plot.make_high_resolution`, `RoiScaler.scaleText` and `ScaleBar`'s corner-RGB text; `MODULES` flat at 383; barrier census 1161/1796/10 (2967) -> 1165/1798/10 (2973).
# Batch 2026-12-13 (travel-05-06, Waves 5-6): `REFUSING_DEFS` 87 -> 86 (retired non-BMP refusal in `tiff_encoder._metadata_bytes`, Brief 6.3); `MODULES` flat at 385; `WHOLE_BODY_REFUSALS` flat at 9; barrier census 1165/1799/10 (2974) -> 1164/1801/10 (2975) via `str.encode` by-name resolution.
# Batch 2026-12-13 (travel-07-08, Waves 7-8): `REFUSING_DEFS` 86 -> 84 and `WHOLE_BODY_REFUSALS` 9 -> 8 (retired `file_info_virtual_stack.init` fallback refusal in Brief 7.3 and `avi_reader._refuse` whole-body helper in Brief 7.4); `MODULES` flat at 385; barrier census unchanged at 1164/1801/10.
# Batch 2026-12-13 (travel-09-10, Waves 9-10): `REFUSING_DEFS` 84 -> 83 (retired `png_writer._palette` short indexed palette refusal in Brief 9.3); `MODULES` flat at 385; `WHOLE_BODY_REFUSALS` flat at 8; barrier census unchanged at 1164/1801/10.
# Batch 2026-12-14 (next-17-18, Wave 17): `REFUSING_DEFS` 83 -> 81 (retired `zip_output_stream._refuse_zip64` and `put_next_entry` unsupported-method `NotTranscribed` in Brief 17.4); `MODULES` flat at 385; `WHOLE_BODY_REFUSALS` flat at 8; barrier census unchanged at 1164/1801/10.
# Batch 2026-12-17 (next-82-85, Waves 82-85): `REFUSING_DEFS` 81 -> 75 (-6: retired branch `NotTranscribed` refusals in `Commands.run`, `OverlayCommands.run`, `Selection.run`, `Clipboard.run`, `plugin_filter_runner._reset_outside_mask`, and `RankFilters.run` matching IJ1 `ij-1.54p.jar` headless oracle); `MODULES` flat at 385; `WHOLE_BODY_REFUSALS` flat at 8; barrier census 1164/1801/10 -> 1165/1800/10 (`ContrastEnhancer._reset_masked` flips `refuses -> built`).
# Batch 2026-12-18 (batch/overnight-polish, Wave 112): `REFUSING_DEFS` 75 -> 72 (-3: retired `BrowserLauncher.open_url` macOS arm + dead branches in `opener.open_temp_image` and `ScaleBar.draw_overlay_on_processor`); `MODULES` flat at 387; `WHOLE_BODY_REFUSALS` flat at 8; barrier census unchanged at 1165/1800/10.
# Batch 2026-12-27 (batch/retire-refusals): `REFUSING_DEFS` 69 -> 64 (-5: retired `DirectoryChooser._get_directory_using_file_dialog`, `ThresholdToSelection._values` COLOR_RGB, `ColorProcessor.filter_` fallback, `ImageWriter.write` default arm, `Opener.open_image` UNKNOWN/CUSTOM) and `WHOLE_BODY_REFUSALS` 7 -> 6 (`DirectoryChooser._get_directory_using_file_dialog`); `MODULES` flat at 387 (`9,186` defs); barrier census unchanged at 1165/1801/10.
# Batch 2026-12-27 (batch/unattended-r1-r4): `REFUSING_DEFS` 64 -> 62 (-2: retired `GaussianBlur.run` L868 `AttributeError` per `GaussianBlur.java:132-133` and `opener._file_type` L665 `OSError` per `TiffDecoder.java:439-440`); `WHOLE_BODY_REFUSALS` flat at 6; `MODULES` flat at 387 (`9,187` defs); barrier census unchanged at 1165/1801/10.
# Batch 2026-12-29 (batch/boost-waves-1-4, Waves 3D & 4D): `REFUSING_DEFS` 62 -> 60 (-2: retired slanted `RasterPainter.fill_polygon` and wide-stroke miter `RasterPainter.draw_polyline` `NotTranscribed` refusals); `WHOLE_BODY_REFUSALS` flat at 6; `MODULES` flat at 398 (`9,990` defs); barrier census unchanged at `1218/1753/10`.
REFUSING_DEFS = 60          # defs with a reachable-in-body `raise NotTranscribed` (62 -> 60 in batch/boost-waves-1-4)
WHOLE_BODY_REFUSALS = 6     # of those, the ones `claim_audit.refusing_functions` also sees (7 -> 6 in batch/retire-refusals)


# --------------------------------------------------------------------------- the graph

class Func:
    """One `def` in the package: where it is, whether it refuses, and what it calls."""

    __slots__ = ("calls", "lineno", "module", "qualname", "refuses", "sentence", "whole_body")

    def __init__(self, module: str, qualname: str, lineno: int) -> None:
        self.module = module
        self.qualname = qualname
        self.lineno = lineno
        self.refuses = False
        self.whole_body = False
        self.sentence = ""
        self.calls: list[tuple[str, str]] = []      # (bucket, payload)

    @property
    def node(self) -> tuple[str, str]:
        return (self.module, self.qualname)

    def __repr__(self) -> str:                                   # pragma: no cover - debugging
        return f"<Func {self.module}:{self.qualname}>"


def _refusal_raises(body: list[ast.stmt]) -> str | None:
    """The sentence of the first `raise NotTranscribed` lexically inside this statement list.

    Lexically rather than by control flow, which is the widening: a refusal inside an `if` is a
    refusal this path can take, and a walk that only saw whole-body refusals would seal on
    `file_saver.save_as_tiff`. Nested `def`s are included -- they are code inside this function
    and excluding them would narrow.

    The **sentence** rather than a boolean, because it is what names the mechanism: these are the
    same strings `command_survey.mechanism_named` reads, so a barrier that is denied can say which
    mechanism it is denied for without this tool owning a second vocabulary. `f`-string parts that
    are not literals are dropped -- a mechanism is never named by an interpolation.
    """
    for stmt in body:
        for node in ast.walk(stmt):
            if not isinstance(node, ast.Raise) or node.exc is None:
                continue
            exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            name = exc.attr if isinstance(exc, ast.Attribute) else getattr(exc, "id", None)
            if name != REFUSAL:
                continue
            parts: list[str] = []
            for arg in (node.exc.args if isinstance(node.exc, ast.Call) else []):
                for piece in ast.walk(arg):
                    if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                        parts.append(piece.value)
            return "".join(parts)
    return None


def _whole_body_refusal(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """`claim_audit.refusing_functions`' predicate, restated so the two counts are comparable.

    Not imported, because that function is keyed on a module path and answers with bare names; this
    needs the same question asked per `def` at a qualname. `--check` holds the restatement to the
    original over the whole package rather than trusting the copy -- a proxy is worth keeping only
    while something checks it.
    """
    stmts = [s for s in fn.body
             if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                     and isinstance(s.value.value, str))]
    return len(stmts) == 1 and isinstance(stmts[0], ast.Raise)


_STMT_CONTAINERS = ("body", "orelse", "handlers", "finalbody", "cases")


def _stmt_imports(tree: ast.Module) -> dict[str, str]:
    """Imported name -> the module it came from, in `ast.walk` BFS order over statements only."""
    out: dict[str, str] = {}
    queue: collections.deque[ast.AST] = collections.deque([tree])
    while queue:
        node = queue.popleft()
        if isinstance(node, ast.Import):
            for alias in node.names:
                out[(alias.asname or alias.name).split(".")[0]] = ""
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            for alias in node.names:
                name = alias.asname or alias.name
                out[name] = f"{base}.{alias.name}" if base.startswith("pyfiji") else ""
        for attr in _STMT_CONTAINERS:
            items = getattr(node, attr, None)
            if items:
                queue.extend(items)
    return out


def _calls_in(root: ast.AST, module: str, imports: dict[str, str],
              cls: str | None) -> tuple[tuple[str, str], ...]:
    """Bucket every `ast.Call` lexically inside `root` without `ast.walk` generator overhead."""
    calls: list[tuple[str, str]] = []
    stack: list[ast.AST] = [root]
    ast_base = ast.AST
    call_cls = ast.Call
    name_cls = ast.Name
    attr_cls = ast.Attribute
    sub_cls = ast.Subscript
    dyn = DYNAMIC_CALLS
    while stack:
        node = stack.pop()
        if isinstance(node, call_cls):
            target = node.func
            if isinstance(target, name_cls):
                tid = target.id
                if tid in dyn:
                    calls.append(("dynamic", tid))
                elif tid in imports:
                    calls.append(("name:imported", f"{imports[tid]}|{tid}"))
                else:
                    calls.append(("name:local", f"{module}|{tid}"))
            elif isinstance(target, attr_cls):
                tattr = target.attr
                if tattr in dyn:
                    calls.append(("dynamic", tattr))
                else:
                    owner = target.value
                    if isinstance(owner, name_cls):
                        oid = owner.id
                        if oid == "self" and cls is not None:
                            calls.append(("self:method", f"{module}|{cls}|{tattr}"))
                        elif oid in imports:
                            calls.append(("attr:imported", f"{imports[oid]}|{oid}|{tattr}"))
                        else:
                            calls.append(("attr:loose", tattr))
                    else:
                        calls.append(("attr:loose", tattr))
            elif isinstance(target, sub_cls):
                calls.append(("dynamic", "subscript"))
            else:
                calls.append(("dynamic", "expression"))
        for val in node.__dict__.values():
            if isinstance(val, ast_base):
                stack.append(val)
            elif type(val) is list:
                for item in val:
                    if isinstance(item, ast_base):
                        stack.append(item)
    return tuple(calls)


@functools.lru_cache(maxsize=1024)
def _parse_module_source(
    source: str, module: str,
) -> tuple[
    tuple[tuple[tuple[str, str], tuple[str, ...]], ...],
    tuple[tuple[str, int, bool, bool, str, tuple[tuple[str, str], ...]], ...],
] | None:
    """Parse one module's classes and functions once per `(source, module)` content pair."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    imports = _stmt_imports(tree)
    has_refusal = REFUSAL in source
    classes: list[tuple[tuple[str, str], tuple[str, ...]]] = []
    funcs: list[tuple[str, int, bool, bool, str, tuple[tuple[str, str], ...]]] = []

    def walk(node: ast.AST, prefix: str, cls: str | None) -> None:
        for child in getattr(node, "body", ()):
            if isinstance(child, ast.ClassDef):
                qual = prefix + child.name
                bases = tuple(
                    b.id if isinstance(b, ast.Name) else
                    b.attr if isinstance(b, ast.Attribute) else ""
                    for b in child.bases)
                classes.append(((module, qual), bases))
                walk(child, qual + ".", qual)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = prefix + child.name
                sentence = _refusal_raises(child.body) if has_refusal else None
                funcs.append((
                    qual,
                    child.lineno,
                    sentence is not None,
                    _whole_body_refusal(child),
                    sentence or "",
                    _calls_in(child, module, imports, cls),
                ))
                walk(child, qual + ".", cls)

    walk(tree, "", None)
    return tuple(classes), tuple(funcs)


class Graph:
    """PyFiji's own call graph, over `src/pyfiji`.

    Two orders of magnitude smaller than ij1's and built the same way -- source only, no import.
    Importing would be the wrong tool as well as the slower one: `prefs.load()` raises
    `PrefsLoadedTooLate` once a key has been served from its default, so a tool that imports the
    package for a static question inherits ij1's start-up ordering guarantee for nothing.
    """

    def __init__(self, src: pathlib.Path = SRC, *, strict: bool = False) -> None:
        self.strict = strict
        self.funcs: dict[tuple[str, str], Func] = {}
        self.by_name: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
        self._by_module: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
        self.classes: dict[tuple[str, str], list[str]] = {}      # (module, class) -> bases
        self.modules: list[str] = []
        self._parse(src)
        self._index()

    # -- reading the tree ---------------------------------------------------
    def _parse(self, src: pathlib.Path) -> None:
        for path in sorted(src.rglob("*.py")):
            try:
                source = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            module = path.relative_to(src).as_posix()
            parsed = _parse_module_source(source, module)
            if parsed is None:
                continue
            classes, funcs = parsed
            self.modules.append(module)
            for key, bases in classes:
                self.classes[key] = list(bases)
            mod_nodes = self._by_module[module]
            for qual, lineno, refuses, whole_body, sentence, calls in funcs:
                fn = Func(module, qual, lineno)
                fn.refuses = refuses
                fn.whole_body = whole_body
                fn.sentence = sentence
                fn.calls = list(calls)
                node = fn.node
                if node not in self.funcs:
                    mod_nodes.append(node)
                self.funcs[node] = fn
                self.by_name[qual.rpartition(".")[2]].append(node)
            mod_nodes.sort()

    @staticmethod
    def _imports(tree: ast.Module) -> dict[str, str]:
        """Imported name -> the module it came from, `""` for a plain `import x`.

        Only `pyfiji.*` sources are recorded as package imports; `import os` lands as `""` and its
        attribute calls resolve to an external leaf, which is what they are.
        """
        out: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    out[(alias.asname or alias.name).split(".")[0]] = ""
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                for alias in node.names:
                    name = alias.asname or alias.name
                    if base.startswith("pyfiji"):
                        out[name] = f"{base}.{alias.name}"
                    else:
                        out[name] = ""
        return out

    def _walk(self, node: ast.AST, module: str, prefix: str,
              imports: dict[str, str], cls: str | None) -> None:
        for child in getattr(node, "body", []):
            if isinstance(child, ast.ClassDef):
                qual = prefix + child.name
                self.classes[(module, qual)] = [
                    b.id if isinstance(b, ast.Name) else
                    b.attr if isinstance(b, ast.Attribute) else ""
                    for b in child.bases]
                self._walk(child, module, qual + ".", imports, qual)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = prefix + child.name
                fn = Func(module, qual, child.lineno)
                sentence = _refusal_raises(child.body)
                fn.refuses = sentence is not None
                fn.sentence = sentence or ""
                fn.whole_body = _whole_body_refusal(child)
                self.funcs[fn.node] = fn
                self.by_name[child.name].append(fn.node)
                self._record_calls(fn, child, module, imports, cls)
                self._walk(child, module, qual + ".", imports, cls)

    def _record_calls(self, fn: Func, body: ast.AST, module: str,
                      imports: dict[str, str], cls: str | None) -> None:
        """Bucket every call lexically inside `fn`. `self.methods` is resolved after indexing."""
        for call in [n for n in ast.walk(body) if isinstance(n, ast.Call)]:
            target = call.func
            if isinstance(target, ast.Name):
                if target.id in DYNAMIC_CALLS:
                    fn.calls.append(("dynamic", target.id))
                elif target.id in imports:
                    fn.calls.append(("name:imported", f"{imports[target.id]}|{target.id}"))
                else:
                    fn.calls.append(("name:local", f"{module}|{target.id}"))
            elif isinstance(target, ast.Attribute):
                if target.attr in DYNAMIC_CALLS:
                    fn.calls.append(("dynamic", target.attr))
                    continue
                owner = target.value
                if isinstance(owner, ast.Name) and owner.id == "self" and cls is not None:
                    fn.calls.append(("self:method", f"{module}|{cls}|{target.attr}"))
                elif isinstance(owner, ast.Name) and owner.id in imports:
                    fn.calls.append(("attr:imported",
                                     f"{imports[owner.id]}|{owner.id}|{target.attr}"))
                else:
                    fn.calls.append(("attr:loose", target.attr))
            elif isinstance(target, ast.Subscript):
                fn.calls.append(("dynamic", "subscript"))
            else:
                fn.calls.append(("dynamic", "expression"))

    def _index(self) -> None:
        """Nothing to precompute but the base-class chains `self.method` needs."""
        self.mro: dict[tuple[str, str], list[str]] = {}
        for (module, qual), bases in self.classes.items():
            chain, seen = [qual], {qual}
            frontier = list(bases)
            while frontier:
                base = frontier.pop(0)
                if not base or base in seen:
                    continue
                seen.add(base)
                if (module, base) in self.classes:
                    chain.append(base)
                    frontier.extend(self.classes[(module, base)])
            self.mro[(module, qual)] = chain
        self._module_set = set(self.modules)
        self._module_memo: dict[str, str | None] = {}
        self._precompute_adjacency()

    def _precompute_adjacency(self) -> None:
        """Resolve every static call edge ONCE, into integer-id adjacency for `walk`.

        `walk` runs from every transcribed method, and each run used to re-resolve the same
        edges; resolution is a pure function of `(bucket, payload)` and the finished index, so it
        is hoisted here. `Graph.resolve` stays the single owner of what an edge means.
        """
        nodes = list(self.funcs)
        self._id_to_node: list[tuple[str, str]] = nodes
        self._node_to_id: dict[tuple[str, str], int] = {n: i for i, n in enumerate(nodes)}
        self._is_refusing: list[bool] = [bool(self.funcs[n].refuses) for n in nodes]
        self._has_opaque: list[bool] = []
        self._adj: list[tuple[int, ...]] = []
        for node in nodes:
            opaque = False
            seen: set[int] = set()
            out: list[int] = []
            for bucket, payload in self.funcs[node].calls:
                landed, targets = self.resolve(bucket, payload)
                if landed in ("dynamic", "unresolved"):
                    opaque = True
                for target in targets:
                    tid = self._node_to_id.get(target)
                    if tid is None or tid in seen:
                        continue
                    seen.add(tid)
                    out.append(tid)
            self._has_opaque.append(opaque)
            self._adj.append(tuple(out))

        # Two reverse BFS passes over the transposed call graph give O(1) `verdict()` and let
        # `walk()` skip every vertex that cannot reach any refusing node without altering any
        # shortest-path distance to a reachable refusal.
        n = len(nodes)
        rev: list[list[int]] = [[] for _ in range(n)]
        for src_id, targets in enumerate(self._adj):
            for tid in targets:
                rev[tid].append(src_id)

        def _reverse_reach(seeds: list[bool]) -> list[bool]:
            reached = list(seeds)
            q = collections.deque(i for i, flag in enumerate(seeds) if flag)
            while q:
                cur = q.popleft()
                for prev in rev[cur]:
                    if not reached[prev]:
                        reached[prev] = True
                        q.append(prev)
            return reached

        self._can_reach_refusal: list[bool] = _reverse_reach(self._is_refusing)
        self._can_reach_opaque: list[bool] = _reverse_reach(self._has_opaque)

    # -- resolving ----------------------------------------------------------
    def _module_for(self, dotted: str) -> str | None:
        """`pyfiji.ij1.file_saver` or `pyfiji.ij1.file_saver.FileSaver` -> `ij1/file_saver.py`."""
        memo = self._module_memo
        if dotted in memo:
            return memo[dotted]
        found: str | None = None
        if dotted.startswith("pyfiji."):
            parts = dotted.split(".")[1:]
            while parts:
                candidate = "/".join(parts) + ".py"
                if candidate in self._module_set:
                    found = candidate
                    break
                parts.pop()
        memo[dotted] = found
        return found

    def resolve(self, bucket: str, payload: str) -> tuple[str, list[tuple[str, str]]]:
        """One call -> `(bucket it really lands in, the nodes it reaches)`.

        The returned bucket may differ from the syntactic one: a `name:local` that names no local
        `def` is a class, a constant or a builtin, and lands in `external`.
        """
        if bucket == "dynamic":
            return "dynamic", []

        if bucket == "name:local":
            module, name = payload.split("|", 1)
            if (module, name) in self.funcs:
                return bucket, [(module, name)]
            hit = self._class_init(module, name)
            return (bucket, hit) if hit else ("external", [])

        if bucket == "name:imported":
            dotted, name = payload.split("|", 1)
            module = self._module_for(dotted)
            if module is None:
                return "external", []
            if (module, name) in self.funcs:
                return bucket, [(module, name)]
            hit = self._class_init(module, name)
            return (bucket, hit) if hit else ("external", [])

        if bucket == "self:method":
            module, cls, attr = payload.split("|", 2)
            # EQUIVALENT MUTANT, recorded rather than pretended killed (#193's pass): replacing
            # this chain with `[cls]` -- dropping inherited methods entirely -- leaves the verdict
            # distribution byte-identical on the real tree, because `_by_name` below catches the
            # same name and finds the same refusal. So the base-class walk buys **precision about
            # which node**, not the verdict: it is what makes `--method`'s citation name the class
            # that really declares the method rather than every class that happens to use the
            # name. Worth keeping for that and worth knowing it is not load-bearing for a barrier.
            for owner in self.mro.get((module, cls), [cls]):
                if (module, f"{owner}.{attr}") in self.funcs:
                    return bucket, [(module, f"{owner}.{attr}")]
            return self._by_name(attr)

        if bucket == "attr:imported":
            dotted, owner, attr = payload.split("|", 2)
            module = self._module_for(dotted)
            if module is None:
                return "external", []
            for cls in self.mro.get((module, owner), [owner]):
                if (module, f"{cls}.{attr}") in self.funcs:
                    return bucket, [(module, f"{cls}.{attr}")]
            if (module, attr) in self.funcs:
                return bucket, [(module, attr)]
            return self._by_name(attr)

        return self._by_name(payload)                            # attr:loose

    def _class_init(self, module: str, name: str) -> list[tuple[str, str]]:
        """`FileSaver(imp)` is a call to `FileSaver.__init__`, where the package declares one."""
        if (module, name) in self.classes and (module, f"{name}.__init__") in self.funcs:
            return [(module, f"{name}.__init__")]
        return []

    def _by_name(self, attr: str) -> tuple[str, list[tuple[str, str]]]:
        """The two measured rules: a name the package never defines is a leaf, and one it does
        resolves to every definition of it. `--strict` refuses the second half."""
        if attr not in self.by_name:
            return "external", []
        if self.strict:
            return "unresolved", []
        return "by-name", list(self.by_name[attr])

    # -- the barrier --------------------------------------------------------
    def verdict(self, node: tuple[str, str]) -> str:
        """`built`, `refuses` or `unresolved` for one Python function, over its own reach.

        A refusal anywhere behind the node wins over an unfollowable dispatch, because it is the
        definite answer of the two: `refuses` says the port is known to be incomplete here and
        `unresolved` says only that this walk cannot tell.
        """
        nid = self._node_to_id.get(node)
        if nid is None:
            return "unresolved"
        if self._can_reach_refusal[nid]:
            return "refuses"
        return "unresolved" if self._can_reach_opaque[nid] else "built"

    @functools.cache  # noqa: B019 -- the memo is per-run; the barrier dies with the process
    def walk(self, node: tuple[str, str]) -> tuple[str, tuple[tuple[str, str], ...]]:
        """`(verdict, every refusing function behind this one)`, nearest first.

        The walk is **complete** rather than stopping at the first refusal, which costs one pass
        over a graph of some fifteen hundred nodes and buys the thing a reader of a denied barrier
        actually wants: `file_saver.save_as_tiff` reaches two refusals at the same depth -- FHT and
        `SaveDialog` -- and a walk that returned the first would name whichever the call order put
        there and read as though it were the only one. #150's *"a class over-counts the arm"* is
        the same mistake one level up.

        A refusal beats an unfollowable dispatch, because it is the definite answer of the two:
        `refuses` says the port is known to be incomplete here, `unresolved` only that this walk
        cannot tell.
        """
        start = self._node_to_id.get(node)
        if start is None:
            return "unresolved", ()
        can_refuse = self._can_reach_refusal
        if not can_refuse[start]:
            return ("unresolved" if self._can_reach_opaque[start] else "built"), ()
        order: dict[int, int] = {start: 0}
        queue = collections.deque([start])
        refusals: list[tuple[int, tuple[str, str]]] = []
        if self._is_refusing[start]:
            refusals.append((0, node))
        while queue:
            here = queue.popleft()
            depth = order[here] + 1
            for target in self._adj[here]:
                if target in order or not can_refuse[target]:
                    continue
                order[target] = depth
                if self._is_refusing[target]:
                    refusals.append((depth, self._id_to_node[target]))
                queue.append(target)
        return "refuses", tuple(n for _d, n in sorted(refusals))


def _build_graph(strict: bool = False) -> Graph:
    return Graph(strict=bool(strict))


_graph_cached = functools.lru_cache(maxsize=2)(_build_graph)


def graph(strict: bool = False) -> Graph:
    """The one `Graph` per mode: `graph()`, `graph(False)` and `graph(strict=False)` share a slot.

    Keyed on `bool(strict)` so the two spellings of the loose graph cannot evict each other and
    rebuild (and re-walk) the whole tree.
    """
    return _graph_cached(bool(strict))


graph.__wrapped__ = _build_graph  # type: ignore[attr-defined]  -- the uncached builder
graph.cache_clear = _graph_cached.cache_clear  # type: ignore[attr-defined]
graph.cache_info = _graph_cached.cache_info  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- the oracle

def _snake(name: str) -> str:
    import claim_audit as ca
    return ca._snake(name)


def barrier(cls: str, method: str | None, *, strict: bool = False) -> str:
    """Has PyFiji built this ij1 method **and everything it needs**?

    One of `VERDICTS`. `absent` where `claim_audit.transcribes` says the port has not built it at
    all -- kept distinct from `refuses` because the two are different facts about the port and a
    caller that wants a boolean can ask `== "built"` without losing either.

    `method=None` and `"<init>"` are the constructor, which is where a `ij.plugin.frame.*` does its
    whole job; the Python side of it is the class's `__init__`.
    """
    import claim_audit as ca

    if not ca.transcribes(cls, None if method in (None, "<init>") else method):
        return "absent"
    module = ca.transcribed_classes()[cls]
    want = "__init__" if method in (None, "<init>") else _snake(method)
    g = graph(strict)
    for candidate in (f"{cls}.{want}", want):
        if (module, candidate) in g.funcs:
            return g.verdict((module, candidate))
    for node in g.by_name.get(want, ()):
        if node[0] == module:
            return g.verdict(node)
    # EQUIVALENT MUTANT today, and a guard rather than dead code (#193's pass): changing this to
    # `built` leaves the real tree's verdicts byte-identical, because no transcribed method reaches
    # it -- `transcribes` only answers yes where it matched a `def` in the module, and `by_name`
    # indexes every `def` the module has, nested ones included. It stays because the alternative to
    # a guard is an implicit barrier: a module the `Graph` failed to parse would arrive here, and
    # `built` is the one answer that must never be given by default.
    return "unresolved"


def transcribed_methods(g: Graph | None = None) -> list[tuple[str, str, str]]:
    """`(class, method, verdict)` for every ij1 method the port has transcribed.

    The population is what `claim_audit` credits, walked at the granularity `transcribes` answers
    at: the class's own `def`s, which is the set a `sealed` walk can ever be asked about.
    """
    import claim_audit as ca

    out: list[tuple[str, str, str]] = []
    g = graph() if g is None else g
    for cls, module in sorted(ca.transcribed_classes().items()):
        for mod, qual in g._by_module.get(module, ()):
            if "." not in qual:
                continue
            owner, _, name = qual.rpartition(".")
            if owner != cls or (name.startswith("__") and name != "__init__"):
                continue
            method = "<init>" if name == "__init__" else name
            out.append((cls, method, g.verdict((mod, qual))))
    return out


# --------------------------------------------------------------------------- the census

def census(strict: bool = False) -> dict[str, int]:
    """How every call inside a method resolves, by `BUCKETS`."""
    g = graph(strict)
    tally: collections.Counter[str] = collections.Counter()
    for fn in g.funcs.values():
        for bucket, payload in fn.calls:
            tally[g.resolve(bucket, payload)[0]] += 1
    return dict(tally)


def report_census(strict: bool = False) -> str:
    g = graph(strict)
    tally = census(strict)
    total = sum(tally.values())
    out = [f"== how {total} calls inside src/pyfiji's functions resolve"
           f"{' (--strict: no name fallback)' if strict else ''} ==", ""]
    for bucket in BUCKETS:
        n = tally.get(bucket, 0)
        if n:
            out.append(f"  {n:6d}  {100 * n / total:5.1f}%  {bucket}")
    resolved = sum(tally.get(b, 0) for b in BUCKETS[:4])
    out += ["",
            f"  {100 * resolved / total:.0f}% resolve structurally; "
            f"{100 * tally.get('external', 0) / total:.0f}% are a name the package never defines "
            f"(stdlib, numpy, Qt) and so cannot raise {REFUSAL}.",
            ""]
    refusing = [f for f in g.funcs.values() if f.refuses]
    whole = [f for f in refusing if f.whole_body]
    out += [f"  {len(g.modules)} modules, {len(g.funcs)} defs, {len(refusing)} of them raising "
            f"`{REFUSAL}` somewhere in the body.",
            f"  {len(whole)} of those are a whole-body refusal -- a `def` that is an address, the "
            f"granularity",
            f"  `claim_audit.refusing_functions` answers at. The other "
            f"{len(refusing) - len(whole)} are the reason this walk needs its",
            "  own predicate: a real transcription that refuses on a branch, which is exactly "
            "`file_saver.save_as_tiff`.",
            "",
            f"  ({len([f for f in g.funcs.values() if f.whole_body])} defs are a whole-body raise "
            f"of *any* exception, which is the set `refusing_functions` returns;",
            "  `--check` holds this tool's restatement of that predicate to it, module by "
            "module.)"]
    return "\n".join(out)


def report(strict: bool = False) -> str:
    """The barrier for every transcribed method, verdict first."""
    found = transcribed_methods()
    tally = collections.Counter(v for _c, _m, v in found)
    out = [f"== the barrier over PyFiji's own call graph: {len(found)} transcribed methods ==", "",
           "  a barrier is `built` -- transcribed, and no refusal reachable from it inside PyFiji.",
           "  the other three are not barriers, and they are three different facts:", ""]
    for verdict in VERDICTS:
        if tally.get(verdict):
            out.append(f"  {tally[verdict]:5d}  {verdict}")
    by_verdict: dict[str, list[str]] = collections.defaultdict(list)
    for cls, method, verdict in found:
        by_verdict[verdict].append(f"{cls.rsplit('.', 1)[-1]}.{method}")
    out += ["", "  `unresolved` is the counted third answer, and these are it:"]
    unresolved = by_verdict.get("unresolved", [])
    out += [f"    {name}" for name in unresolved[:20]]
    if len(unresolved) > 20:
        out.append(f"    ... and {len(unresolved) - 20} more")
    out += ["",
            "  NOT a verdict on any row. Whether reaching a mechanism's site stops a row is",
            "  authored inside that mechanism's own ticket, per ADR 0014's #150 addendum."]
    return "\n".join(out)


def report_method(name: str) -> str:
    """One method's verdict and, where it refuses, the path that refuses."""
    import claim_audit as ca

    cls, _, method = name.rpartition(".")
    matches = [k for k in ca.transcribed_classes() if k.rsplit(".", 1)[-1] == cls or k == cls]
    if not matches:
        return f"{cls!r} is not a class `claim_audit.transcribed_classes` credits"
    dotted = matches[0]
    verdict = barrier(dotted, method)
    out = [f"== {dotted}.{method} -- {verdict} ==", ""]
    if verdict == "absent":
        out.append("  `claim_audit.transcribes` says the port has not built this.")
        return "\n".join(out)
    module = ca.transcribed_classes()[dotted]
    want = "__init__" if method in ("<init>", "") else _snake(method)
    g = graph()
    node = next((n for n in ((module, f"{dotted}.{want}"), (module, want)) if n in g.funcs), None)
    if node is None:
        out.append(f"  no `def {want}` resolved in {module}")
        return "\n".join(out)
    _v, refusals = g.walk(node)
    if refusals:
        out.append(f"  {len(refusals)} refusal(s) behind it, so the barrier is denied. Nearest "
                   f"first, with the mechanism each names:")
        for target in refusals[:8]:
            fn = g.funcs[target]
            named = mechanism_named(fn.sentence) or "(nothing MECHANISM_NAMES declares)"
            out.append(f"    {fn.qualname:<44} {fn.module}:{fn.lineno}")
            out.append(f"      {named}")
        if len(refusals) > 8:
            out.append(f"    ... and {len(refusals) - 8} more")
    elif verdict == "unresolved":
        out.append("  no refusal found, and the walk met a dispatch it cannot follow.")
    else:
        out.append("  every call behind it resolved and none of them refuses.")
    return "\n".join(out)


def mechanism_named(sentence: str) -> str | None:
    """Which mechanism a refusal's sentence names, `command_survey`'s vocabulary and not ours.

    Imported here rather than at module scope because `command_survey` is the heavier tool and
    this file's other three commands do not need it. It owns `MECHANISM_NAMES`; a second copy of
    that vocabulary is exactly the *"a mention is not a gate"* drift #150 ruled on.
    """
    import command_survey as cs
    return cs.mechanism_named(sentence)


def mechanisms_behind(cls: str, method: str | None) -> set[str]:
    """Every mechanism named by a refusal reachable from this transcribed ij1 method.

    This is the **second, independent reading** #193 asks for, at the method's granularity: it
    comes from the refusal sentences PyFiji itself wrote, where the `sealed` reading comes from a
    walk over ij1's source. The two share no input but the port's own tree, so a disagreement is
    a finding about one of them rather than a restatement.
    """
    import claim_audit as ca

    if not ca.transcribes(cls, None if method in (None, "<init>") else method):
        return set()
    module = ca.transcribed_classes()[cls]
    want = "__init__" if method in (None, "<init>") else _snake(method)
    g = graph()
    node = next((n for n in ((module, f"{cls}.{want}"), (module, want)) if n in g.funcs), None)
    if node is None:
        return set()
    named = {mechanism_named(g.funcs[t].sentence) for t in g.walk(node)[1]}
    return {m for m in named if m}


# --------------------------------------------------------------------------- the check

def qt_signals_in_transcription(g: Graph, layer: str = "ij1/") -> list[str]:
    """Modules in the transcription layer that connect a Qt signal.

    Split out so a test can plant one, which is the only way to fire this clause: the real tree
    has none, and a clause nothing can fire is a guaranteed mutation survivor rather than a check
    (`docs/agents/testing-instruments.md`'s whole argument for `check_clauses`).
    """
    return sorted({fn.module for fn in g.funcs.values()
                   if fn.module.startswith(layer)
                   and any(payload == "connect" for bucket, payload in fn.calls
                           if bucket == "dynamic")})


def findings(g: Graph | None = None,
             found: list[tuple[str, str, str]] | None = None) -> list[str]:
    """Every complaint, tagged, so a test can assert WHICH one fired.

    **Both inputs are injectable, and that is what makes the clauses fireable.** Seven of these
    eleven were guaranteed mutation survivors on the first `check_clauses --tool port_barrier`
    run -- deleting them changed nothing the suite could observe -- because each fires only on a
    tree this package does not have: a Qt signal in the transcription layer, a verdict outside the
    vocabulary, an empty third answer. A planted `Graph` is a tree that does, so the parameter is
    the difference between a check and a decoration.

    `docs/agents/testing-instruments.md` is the rule and #180 is the measurement behind it: the
    proxy scored 32 of 32 against real mutants, and a clause it calls unfireable really is one.
    """
    bad: list[str] = []
    g = graph() if g is None else g
    found = transcribed_methods(g) if found is None else found

    # 1. the restatement of `refusing_functions`, held to the original over the whole package.
    #    A proxy is worth keeping only while something checks it -- `join_keys` says the same of
    #    its copy of `STRUCTURAL`, and this one is a predicate rather than a tuple, so a drift
    #    here would be silent in both directions.
    try:
        import claim_audit as ca
        for module in sorted(g._by_module):
            theirs = ca.refusing_functions(module)
            mine = {g.funcs[node].qualname.rpartition(".")[2] for node in g._by_module[module]
                    if g.funcs[node].whole_body}
            if mine - theirs:
                bad.append(f"whole-body: {module} -- this tool reads "
                           f"{sorted(mine - theirs)} as a whole-body refusal and "
                           f"`claim_audit.refusing_functions` does not")
    except Exception as problem:                                 # pragma: no cover - import guard
        # unfireable: named rather than left to a future reader to rediscover: `claim_audit` sits
        # beside this file in `tools/` and every test here imports it at module scope, so a run that
        # reaches this line has already imported it successfully. It is here because the alternative
        # to a guard is a traceback where a finding belongs -- `check_sweep` reads a traceback as
        # nobody's declaration -- and `check_clauses` reports it as a guaranteed survivor, correctly.
        bad.append(f"whole-body: claim_audit is not importable, so the refusal predicate "
                   f"cannot be held to its owner: {problem}")

    # 2. the population's own numbers, in both directions, because a pin that only ever rises
    #    is not a pin.
    if len(g.modules) != MODULES:
        bad.append(f"modules: {len(g.modules)} modules parse under src/pyfiji, MODULES pins "
                   f"{MODULES}")
    refusing = [f for f in g.funcs.values() if f.refuses]
    if len(refusing) != REFUSING_DEFS:
        bad.append(f"refusing: {len(refusing)} defs raise {REFUSAL}, REFUSING_DEFS pins "
                   f"{REFUSING_DEFS}")
    whole = [f for f in refusing if f.whole_body]
    if len(whole) != WHOLE_BODY_REFUSALS:
        bad.append(f"wholebody-count: {len(whole)} of them are a whole-body refusal, "
                   f"WHOLE_BODY_REFUSALS pins {WHOLE_BODY_REFUSALS}")
    if len(whole) >= len(refusing):
        bad.append(f"wider: {len(whole)} whole-body refusals and {len(refusing)} refusing defs -- "
                   f"this walk's wider predicate now sees nothing `refusing_functions` does not, "
                   f"so the reason it has its own is gone; read whether that is real")

    # 3. the witness the ticket exists for, and the *reason* as well as the answer.
    cls, method, want = WITNESS
    dotted = next((k for k in _classes() if k.rsplit(".", 1)[-1] == cls), None)
    if dotted is None:
        bad.append(f"witness: `claim_audit.transcribed_classes` no longer credits {cls}, so the "
                   f"row map #140 leads with has no barrier to be denied")
    else:
        got = barrier(dotted, method)
        if got != want:
            bad.append(f"witness: {cls}.{method} is {got!r} and WITNESS pins {want!r} -- if the "
                       f"port has built `ij.io.SaveDialog` this is an advance and the pin moves "
                       f"with `mechanism_reach.SEALS`; if not, the barrier has gone blind")

    # 4. the Qt signal case is still where the docstring says it is. A `.connect` inside a
    #    transcribed ij1 module would put a dispatch this walk cannot follow directly behind a
    #    boundary `mechanism_reach` seals on, and the `unresolved` bucket would grow for a reason
    #    nothing in that tool could name.
    signals = qt_signals_in_transcription(g)
    if signals:
        bad.append(f"signals: {signals} connect a Qt signal inside the transcription layer. The "
                   f"docstring's claim that the signal case is `ui/`-only is now false, and every "
                   f"such site is a dispatch behind a boundary `mechanism_reach` may seal on")

    # 5. every verdict is one of the four, which is the whole contract a caller reads.
    stray = {v for _c, _m, v in found} - set(VERDICTS)
    if stray:
        bad.append(f"vocabulary: {sorted(stray)} is not one of VERDICTS {list(VERDICTS)}")

    # 6. the third answer is counted rather than empty. An `unresolved` bucket that has emptied
    #    means either the port lost its dynamic dispatch or this walk stopped seeing it, and the
    #    second is the failure this tool was written to avoid -- a filter becoming a silence.
    if not any(v == "unresolved" for _c, _m, v in found):
        bad.append("counted: no transcribed method reads `unresolved`, so nothing exercises the "
                   "third answer; either the dynamic dispatch is gone from the port or the walk "
                   "has stopped counting it")
    return bad


def _classes() -> dict[str, str]:
    import claim_audit as ca
    return ca.transcribed_classes()


def check(quiet: bool = False) -> int:
    bad = findings()
    if not quiet:
        print(report_census())
        print()
        print(report())
        print()
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    the refusal predicate agrees with its owner where they overlap and is "
                  "wider where it must be,")
            print("        the witness is denied its barrier for the refusal reason, and the "
                  "third answer is counted.")
        print()
        print("  NOT checked, and not checkable here: whether reaching a mechanism stops a row.")
        print("  This narrows the candidate set. The verdict is authored in the mechanism's own "
              "ticket.")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="ratchet on the population, the witness and the counted third answer")
    ap.add_argument("--census", action="store_true",
                    help="how every call resolves, and both readings of a refusal")
    ap.add_argument("--strict", action="store_true",
                    help="with --census: refuse the name fallback, to price it")
    ap.add_argument("--method", help="one method, as `FileSaver.saveAsTiff`")
    args = ap.parse_args(argv)

    if args.method:
        print(report_method(args.method))
        return 0
    if args.census:
        print(report_census(args.strict))
        return 0
    if args.check:
        return check()
    print(report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
