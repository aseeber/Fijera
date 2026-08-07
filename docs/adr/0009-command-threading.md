---
status: accepted
date: 2026-07-27
deciders: aseeber
supersedes:
superseded-by:
---

# 9. A command threads per entry point as ij1's does, cancels through a polled flag, and marshals at the ui/ boundary

## Context

[Decide whether a command runs off the UI thread, and how the user stops one](https://github.com/aseeber/PyFiji/issues/32)
is the question [ADR 0008](0008-command-layer.md) deliberately left open when it
fixed the command layer's shape. Milestone 1's conversion is 0.11 s and shows
nothing; a filter will, and every command built after this one inherits the answer.

**ADR 0008's own premise about ij1 was wrong, and correcting it changed the
question.** It recorded that `Executer` *is* a `Thread`, citing `Executer.java:22`.
`Executer` `implements Runnable` (`:17`); `:22` is a `Vector` of command listeners.
What is true is more interesting: **ij1 threads per entry point, not per command.**

| | constructor | thread | `resetEscape` | reached from |
| --- | --- | --- | --- | --- |
| synchronous | `Executer(cmd)` (`:29-31`) | none — javadoc says *"in this thread"* | no | `IJ.run(cmd, opts)` (`IJ.java:325-326`) |
| threaded | `Executer(cmd, imp)` (`:36-52`) | yes, at `getPriority()-2` | yes (`:46`) | every menu click and shortcut (`ImageJ.java:331, 383`) |

So the *same* command threads when clicked and does not when scripted, and
`IJ.run`'s javadoc can promise it *"does not return until the command has finished
executing"*. PyFiji had only the synchronous form, which means `executer.run` was
already a faithful transcription of one of the two — and it is the one
`tools/convert_reference.js` drove, so #29's evidence still measures what it said.

Three further facts constrain the answer:

**Escape is not one flag.** `ImageJ.abortPluginOrMacro` (`:645-663`) has a
precedence order: a ROI mid-modification wins and *returns*, so Escape cancels a
drag and no command hears of it; otherwise `win.running`/`running2` go false; then
`Macro.abort()` and `Interpreter.abort()`; and it beeps only if an interpreter is
running. `IJ.escapePressed()` is set separately, by `IJ.setKeyDown` (`:429` →
`IJ.java:1120`), and it is what **28 poll sites in 22 files** consult.

**Two of those sites disagree about what cancelling means.**
`Opener.openTiffStack:849-853` beeps, clears the progress bar and **returns null** —
no image at all. `FolderOpener:376-377` beeps and **breaks**, keeping every slice
already read. Both are "Escape cancels".

**ij1 marshals in exactly one place, and it is not the obvious one.**
`ImageJ.showStatus` is a bare `statusLine.setText` called straight from the worker
(`:312-314`), and AWT tolerates it. `StackWindow.setSlidersEnabled` wraps its body in
`EventQueue.invokeLater` (`StackWindow.java:117-127`), because AWT will *not* have a
`Scrollbar` enabled off the event thread. So ij1 marshals where its toolkit forces it
and nowhere else. Qt forces it everywhere.

**And the team's own usage argues both ways.** Their last 101 commands are 11 labels
and not one is slow: 50 `In [+]`, 23 `Out [-]`, 10 `Close`, 7
`Brightness/Contrast...`, 4 `Quit`, then single LUTs, `Make Composite`, `Channels
Tool...`, `16-bit`. Nothing there could ever need cancelling — and 80 of the 101 are
`ij.plugin.Zoom` and `ij.plugin.frame.ContrastAdjuster`, two of the five classes
`Executer.allowedWithLockedImage` whitelists (`:202-208`) precisely so the
interactive display commands stay usable while something else holds the lock. That
whitelist never runs on their install: it is gated on
`Prefs.nonBlockingFilterDialogs`, and their `prefs.options2=2` leaves bit 12 clear.

## Decision

**1. Reproduce ij1's split rather than picking one side.** `executer.run(label)` stays
synchronous — it is `IJ.run`'s entry point, and what a test, a script and a future
macro interpreter use. `executer.do_command(label, imp=None)` is new and threaded:
`IJ.doCommand`'s entry point (`IJ.java:287-293`), and what the UI calls. The
threading lives in `Executer.start`, which is the second constructor's body; ij1
distinguishes the two by overload, which Python cannot, so the distinction moves from
the constructor to the call after it.

**2. The worker is a `threading.Thread`, made inside `ij1/`.** `threading` is
stdlib, not a toolkit, so `ij1/`'s no-GUI rule holds and the citation lands in the
module named after the file. `Executer.start` resets escape, keys the temp current
image to the new thread, and starts it — in that order, because the image has to be
in the table before the thread can look itself up.

**3. Cancel is ij1's polled flag, and its meaning is decided per site.**
`IJ.escape_pressed()` / `IJ.reset_escape()` on the singleton; the **callee** polls,
at the same place ij1's does, so every poll is a citation rather than an invention.
`ij1/opener.py`'s read loop abandons and returns `None`, as `Opener` does.
`ij1/stack_converter.py` does **not** poll, because ij1's does not — so `8-bit` on a
68-slice stack is uncancellable in PyFiji exactly as it is in Fiji.

**4. The hop to the GUI thread is `ui/`'s, at the listener boundary.** `ij1/` calls
its listeners synchronously, as ij1 does. `ui/command_thread.py` holds one `Marshal`
per application with a signal per seam — status, log, progress, beep, repaint,
sliders — and the connections are `AutoConnection`: Qt delivers a same-thread emit
directly and a cross-thread emit through the receiver's queue, which is exactly the
semantics wanted.

**5. The progress throttle stays on the emitting side.** `ProgressBar.show`'s state
machine is transcribed into `ij1/progress_bar.py` and runs on the worker, where ij1
runs it. A filter reporting progress per row calls it thousands of times; deciding on
the GUI thread would mean posting thousands of events to discard them.

## Consequences

**A menu click no longer waits.** `ui/main_window._run` is one line and catches
nothing: a command's own failures are handled where ij1 handles them, and
`NotTranscribed` — which has no caller left to catch it on a thread — is reported by
`Executer._run_reporting` in the words the UI used to use.

**`Executer.run` is now PyFiji's global command error handler**, transcribing
`catch (Throwable)` (`:74-118`): clear the status, finish the progress bar, unlock the
current image, report the traceback through `IJ.log`. This **revises ADR 0008**, which
recorded PyFiji's `finally` unlock in `Converter.run` as a divergence — ij1 has the
same guarantee one level up. Both now exist, and the `finally` is what covers
`NotTranscribed`, which this handler deliberately re-raises.

**Three things that were equivalent under one thread are not any more**, and all three
were transcribed as the degenerate case in #29:

- **The lock is a counter owned by a thread**, not a flag (`ImagePlus.java:62-64`,
  `:186-249`). A nested lock by the same thread **succeeds**; a lock from another
  thread beeps, shows `"title" is locked`, and fails. Two tests asserted a refusal
  that ij1 does not give, because a same-thread double lock was the only refusal
  reachable.
- **Locking greys the stack sliders** (`:216-217`, `:235-236`) — a visible effect, and
  the one thing ij1 itself marshals.
- **The temp current image is keyed by thread** (`WindowManager.java:81-97`). One slot
  would let a threaded command and its caller see each other's image.

**No thread priority.** ij1 lowers a command's (`:48`) and Python exposes none
portably. Declared divergence; what makes it tolerable is that numpy releases the GIL
for the array work, asserted rather than asserted-of — the caller got 9 event turns
during the 2048² conversion, and a test requires >100 turns during a 6×512² one.

**Daemon threads, where ij1's are not.** A Java non-daemon thread keeps the JVM alive
and ij1 relies on that; PyFiji's Qt loop exiting should not wait on a half-run command
it can no longer show anyone.

**`open_image` gained a `show=False`**, which is a split ij1 already has —
`Opener.openImage` displays nothing and `ImagePlus.show()` is separate. The Qt tests
need it: `processEvents` while a window is being shown raises
`RPC_E_CANTCALLOUT_ININPUTSYNCCALL` on Windows, and conftest's rule is that the suite
puts no window on anyone's screen.

**Every transcribed loop now carries an obligation** to poll `IJ.escape_pressed()`,
cheap to forget and invisible when forgotten. It is written down in
`executer.py` and in `IJ.escape_pressed`'s docstring, which is where a command's
author will be, and the two poll sites' disagreement is written there too so that
"reproduce the cancel" is never read as one rule.

**What this does not decide.** ij1's `win.running`/`running2` pair and
`abortPluginOrMacro`'s ROI branch, neither of which PyFiji has anything to act on
(`ParticleAnalyzer` and `ImageCanvas` are their only pollers); `showStatus`'s
thread-keyed `!` protection (`IJ.java:452-462`), recorded as a named absence in
`ij1/ij.py` because no PyFiji command sends such a message; `Undo`, which is
[#33](https://github.com/aseeber/PyFiji/issues/33); ~~and `GenericDialog`'s modality
from a worker thread, which is milestone 2's and is where the AWT-to-Qt difference
will be sharpest.~~

> **The modality question is answered by
> [#37](https://github.com/aseeber/PyFiji/issues/37), and decision 4 above is what
> answered it.** The difference really is sharp — AWT's `Dialog.setVisible(true)`
> starts a **nested event pump on the calling thread**, so `ZProjector` reads
> `gd.getNextNumber()` on the line after `gd.showDialog()` whichever thread it is on,
> and Qt forbids touching a widget off the GUI thread at all. But it needed no new
> mechanism: `GenericDialog.show_dialog` emits on the Marshal and waits on a
> `threading.Event`, and **`AutoConnection` makes that one code path serve both entry
> points**. A worker's emit is queued, so it returns at once and the worker blocks
> while the GUI thread runs `exec()`; the GUI thread's own emit is delivered
> *directly*, so `exec()` opens its nested loop inside the emit and the Event is
> already set by the time the wait is reached — which is AWT's behaviour exactly.
> Measured rather than reasoned: the probe recorded `exec()` returning *before* the
> emit on the GUI thread and after it on a worker. So the clause in decision 4 about
> not forcing `QueuedConnection` turns out to have been load-bearing for a case it
> was not written for.
>
> Two consequences worth carrying. The dialog is **application-modal**, so a user
> cannot start a second command while one waits — the same thing AWT's modal dialog
> prevents, arrived at by a different route. And the modal run is factored behind
> `ui/generic_dialog.run_modal` **so the test suite can drive the whole hop without
> showing a window**: `exec()` shows one and then waits for a person, so a test
> reaching it hangs rather than fails, which is the third time this repo has met that
> failure and the second time the durable fix was upstream in the tests.

> **And the same mechanism generalised in
> [#39](https://github.com/aseeber/PyFiji/issues/39), which is the evidence it was a
> pattern rather than a one-off.** `Z Project...` is the first command that has to
> *open a window*, and until then every window on screen came from the entry point —
> `ui/main_window.open_image` was reachable from `__main__` and from tests and from
> nowhere else. ij1 opens it in `ImagePlus.show()` (`:486-537`), so the seam went
> there, over an `image_plus.show_listener` that `ui/` installs, and the hop is the
> **second** `Marshal` signal to emit and wait: `Marshal.show_image`, a
> `threading.Event`, and a `finally` that wakes the worker however the GUI thread's end
> goes.
>
> It **waits** rather than firing and forgetting, and that is the part worth writing
> down: ij1's `show()` is synchronous, because `ImageWindow`'s constructor reaches
> `WindowManager.addWindow`. So on the line after `show()` the new image is the current
> one, `makeUniqueName` already counts it, and `ZProjector` calls `imp.unlock()` there.
> A queued emit would leave `WindowManager.current_image` pointing at the *old* image
> for a window of time nothing can name — correct almost always, and untestable.
>
> The exception is re-raised on the **calling** thread rather than swallowed, so a
> failure to build a window lands where `Executer.run`'s `catch (Throwable)` can see it
> instead of only in Qt's own output. And `main_window.display` is factored out for
> exactly the reason `run_modal` was: since a command can now open a window, a test
> reaches one without having asked for one, and conftest's standing rule is that the
> suite shows nothing.
>
> **And decision 2's wording was tested by something that is not a command
> ([#62](https://github.com/aseeber/PyFiji/issues/62)), which is where the distinction
> between *what* the worker is and *where* it is made started paying.** A **drop** —
> a file dragged onto the window, the toolbar or the status bar — runs on a worker in
> ij1 too, and ij1 starts it in `DragAndDrop.drop` (`:80-82`), not in `Executer`.
>
> #62's own body predicted a declared divergence here: that a drop "should almost
> certainly go through `executer.do_command`-shaped machinery instead of a bare
> thread". **That was wrong, and going through `Executer` would have been the
> invention rather than the fidelity.** Decision 2 says the worker is a
> `threading.Thread` made inside `ij1/`; `Executer.start` is merely *where* that
> happens for a command. A drop is not a command — no menu label, no `COMMANDS` entry,
> and `Executer.run`'s whole body is a label lookup — so routing one through
> `do_command` would mean inventing a label ij1 never gave it.
>
> So the thread sits at ij1's own site and the recovery at ij1's own
> `catch (Throwable)` (`:203-206`), one level **below** where `Executer`'s lives. The
> only divergences are the two this ADR already declares, no priority and daemon, and
> they needed no new decision. What the ticket does add is a second site for
> `_run_reporting`'s argument: `NotTranscribed` has no caller to catch it on any
> worker, so a drop reports PyFiji's own shortfall in words for the same reason a
> command does, in the place ij1 catches.

> **One thing this ticket removed rather than added.** ADR 0009's obligation on every
> transcribed loop — poll `IJ.escape_pressed()` — has a limit that had not been stated:
> the obligation is to poll **where ij1 polls**, and `ZProjector` never does.
> `escape` and `abort` appear nowhere in its 869 lines, so a Z projection in Fiji cannot
> be cancelled and a PyFiji that stopped early on Escape would diverge. The ticket
> inherited the opposite instruction and it was wrong. So the rule reads: a long loop is
> a reason to *check the source* for a poll, not a licence to add one.
> **And [#100](https://github.com/aseeber/PyFiji/issues/100) is where every guarantee above first
> covers code this repository does not own — which needed no new mechanism at all.** A third-party
> Python plugin's rows are ordinary registered commands
> ([ADR 0020](0020-python-plugin-contract.md) §5), so a click reaches `do_command` *before* it
> reaches the table and the plugin gets this ADR's thread, its escape reset, its per-thread temp
> current image and its `catch (Throwable)` recovery by nothing being written for it. The most
> valuable of those is the recovery: measured off the jar, smFRETanalyzer calls `IJ.showProgress`
> twice and both calls are inside a loop, so a plugin that dies mid-loop has **the half-drawn bar
> finished for it** by `run`'s handler, in the place ij1 has it.
>
> Three things this ADR already declared read differently in that light.
>
> **The daemon divergence earns its keep for the first time.** It was declared with a reason about
> a half-run command PyFiji cannot show anyone; a third-party plugin that never returns is that
> case arriving for real, and Qt's exit does not wait for it. Enforcement is not on the menu, and
> the reason is not a preference — ij1 enforces nothing, Java cannot safely kill a thread, and
> **Python cannot kill one at all** — so the residue is documented instead: a status line holding
> the plugin's last message, a bar frozen mid-draw, the current image locked with its stack sliders
> greyed, and a temp current image slot keyed to a thread that will never finish. Only the first
> three cost anything; a stale temp slot is invisible to every other thread, which is asserted.
>
> **The escape obligation's referent moves for a port.** *Poll where ij1 polls* presumes an ij1
> method to go and check, and a `PORT` module's subject is the upstream Java instead. Measured, the
> plugin polls nothing whatever — no `escape`, no `isInterrupted`, no thread of its own — so its
> two per-slice loops are uncancellable in PyFiji exactly as they are in Fiji. That is
> `stack_converter`'s answer, reached the same way, in code this repository did not write.
>
> **And `_run_reporting`'s sentence turns out to carry an assumption.** `report_shortfall` names the
> label that was **clicked**, which has always also been the raiser, because the raiser was always
> that row's own code. A plugin row breaks the identity — it is built, and refuses on behalf of one
> unbuilt ij1 function — so ADR 0020's #100 addendum decides the sentence names the raiser when the
> two differ, and [#99](https://github.com/aseeber/PyFiji/issues/99) builds it.
