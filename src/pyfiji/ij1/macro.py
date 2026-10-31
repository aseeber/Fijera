"""TRANSCRIPTION — ij/Macro.java, the options string a dialog reads instead of showing.

**Only the options protocol, not the language.** `Macro.java` also holds `eval`,
`abort`, the `Interpreter` hand-off and the macro-run bookkeeping; none of that is
here, because PyFiji has no interpreter. What *is* here is the part
`GenericDialog` talks to — a `key=value` string, a thread-keyed table to put it in,
and `getValue`'s parser — and it is here because `ij1/generic_dialog.py` has two
halves and this is the one that makes the second reachable.

**Why the protocol and not a hook of our own.** ij1's `GenericDialog.showDialog()`
does not show when a macro is running: it disposes, and every `getNext*` reads its
value out of this string by the field's *label*. That is the mechanism that makes a
dialog scriptable, and it is also the only reason the field order and the label text
are load-bearing rather than cosmetic. A PyFiji-shaped "don't show, take the
defaults" hook would have been fewer lines and would have reproduced none of that.
So the branch is transcribed and stays *live* — the test suite is what runs it — and
the named absences are the interpreter that would write this string and the
`Recorder` that would record one. Neither is stubbed.


THE TABLE IS KEYED BY THREAD, AND THAT IS NOT DECORATION
========================================================

`Macro.getOptions()` reads `table.get(Thread.currentThread())` (`:86-94`), so the
options belong to one thread rather than to the application. PyFiji needs that for
the same reason `WindowManager`'s temp current image needs it (ADR 0009): a
synchronous `executer.run` and a threaded `do_command` can be in flight at once, and
a single slot would let one see the other's answer. `CONTEXT.md`'s eleventh caution
is about exactly this shape — a mechanism that coordinates plural things looks
correct while there is one of them — and PyFiji has had two threads since #32, so
the plural case is reachable now and not hypothetical.

**One declared divergence: no thread-*name* gate.** ij1 returns options only when
the thread's name starts with `Run$_` or `RMI TCP` (`:89`), which are the macro
interpreter's and the RMI listener's. PyFiji names a command thread after the command
(`executer.start`), so no PyFiji thread can ever match, and transcribing the gate
would make the whole mechanism dead code with a comment claiming otherwise —
`CONTEXT.md`'s twelfth caution. The table membership carries the same meaning without
it: a thread has options exactly when something put options there.

The trailing space *is* transcribed (`:91`), because `getValue`'s bare-token branch
depends on finding one.
"""
from __future__ import annotations

import threading

#: thread -> options string. `Macro.table`, a `Hashtable` (`Macro.java:21`).
_table: dict[threading.Thread, str] = {}

#: `Macro.MACRO_CANCELED` (`Macro.java:18`) — the message `abort` throws with, and the string
#: `IJ.error` tests for before showing anything (`IJ.java:840-841`). Named because the *test*
#: is transcribed: an error whose text ends with it is swallowed rather than reported.
MACRO_CANCELED = "Macro canceled"

#: `Macro.abort` (`:16`), a plain `public static boolean`. **A flag and not an exception**,
#: on every thread but the interpreter's — see `abort()`.
_abort = False

#: `Interpreter.batchMode` (`Interpreter.java:53`), a `public static boolean`. It lives here
#: rather than on `interpreter.Interpreter` because fifteen modules read it and **one** of
#: them is the reason: `ImagePlus.show()` (`:496-503`) registers the image as the temp
#: current one and **returns without a window**, and `ij1/image_plus.py` cannot import the
#: interpreter. That is how every headless reference in this repo reads a command's output —
#: `tools/duplicator_reference.js`' `cmd` group sets it and takes the answer off
#: `WindowManager` — and it is why `Prefs.useInvertingLut` at `:504` is out of reach on that
#: path.
#:
#: ~~*"the only piece of `ij.macro.Interpreter` PyFiji has … It lives here because `macro.py`
#: is the `ij.macro` package's only module"*~~ — **false since
#: [#578](https://github.com/aseeber/PyFiji/issues/578)**, which added `ij1/interpreter.py`
#: and, with it, a *second* `batchMode` class attribute for one ij1 static. The two were
#: never reconciled: `Interpreter.run_with_argument:289-290` wrote one and
#: `ImagePlus.show` read the other, so **a headless macro could set batch mode and still
#: open a window** — unreachable only because nothing had yet called a built-in that shows
#: an image. [#612](https://github.com/aseeber/PyFiji/issues/612) deleted the duplicate and
#: left this as ij1's one static; the finding is a duplication that two correct modules
#: produced independently, which no instrument in this tree looks for.
#:
#: NOT transcribed: nothing of the batch block any more. `imageTable`, `imageActivations`,
#: `addBatchModeImage` and the five statics around them (`:2192-2264`) are
#: `interpreter.Interpreter`'s, where ij1 declares them, and `setBatchMode` is the built-in
#: that drives them.
batch_mode = False

#: `Interpreter.tempShowMode` (`Interpreter.java:54`), the flag that lets **one** `show()`
#: escape batch mode. `Functions.setBatchMode("show")` is the only writer in ij1
#: (`Functions.java:3477`/`:3479`, set and cleared around a single
#: `displayBatchModeImage`) and `is_batch_mode` below is the only reader. Beside
#: `batch_mode` because `isBatchMode` is the conjunction of the two and a reader of that
#: method should find both fields together.
temp_show_mode = False


def abort() -> None:
    """Macro.abort, Macro.java:71-78.

        abort = true;
        if (Thread.currentThread().getName().endsWith("Macro$")) {
            table.remove(Thread.currentThread());
            throw new RuntimeException(MACRO_CANCELED);
        }

    **Two behaviours in one method, chosen by the thread's name.** On the macro
    interpreter's thread it unwinds; on any other it sets a flag nobody unwinds for. So
    `Converter.convert`'s failure path (`Converter.java:138`) *returns normally* on a menu
    click and throws under a macro — and `IJ.error` has already called this once by then
    (`IJ.java:852-853`), so two writers reach one flag.

    PyFiji names a command thread after its command (`executer.start`), so no thread here
    can end `Macro$` — the same argument `get_options`' missing name gate rests on, and the
    same conclusion: transcribing the test would make the throw dead code with a comment
    claiming otherwise (`CONTEXT.md`'s twelfth caution). The flag is the whole of what is
    reachable, and `docs/wayfinder/convert32-reference.tsv`'s `abort` column is what says
    ij1 agrees on the rows PyFiji can reach.
    """
    global _abort

    _abort = True


def aborted() -> bool:
    """Read the flag. ij1 reads the field directly (`IJ.java:329`'s `testAbort`), which a
    module-level name would allow here too — but a function is what makes the reset below
    the only writer, so a test cannot leave it set for the next one."""
    return _abort


def reset_abort() -> None:
    """Clear the flag.

    **ij1 has no such method**, and that is the divergence rather than an omission: its
    writers are `Macro.abort()` and `Interpreter`'s own reset, and PyFiji has no
    interpreter. Without a reset the flag would be set once and stay set for the process,
    which makes it unobservable — so `executer` clears it before each command, exactly where
    `Interpreter.run` would have.
    """
    global _abort

    _abort = False


#: `set_options`' "you did not name a thread" sentinel. `None` cannot be it, because ij1's
#: two-argument overload **raises** on a null thread and this module has to be able to say so.
_CURRENT_THREAD = object()


def set_options(options, thread=_CURRENT_THREAD):
    """Macro.setOptions — **two overloads, and they disagree about the empty string.**

        public static void setOptions(String options) {                       // :97-103
            if (options==null || options.equals(""))
                table.remove(Thread.currentThread());
            else
                table.put(Thread.currentThread(), options);
        }

        public static void setOptions(Thread thread, String options) {        // :105-112
            if (null==thread)
                throw new RuntimeException("Need a non-null thread instance");
            if (null==options)
                table.remove(thread);
            else
                table.put(thread, options);
        }

    The one-argument form treats `""` as *no macro*; the two-argument form **stores** it, so
    `getOptions()` comes back `" "` and every `get_next_*` goes down the parser and finds
    nothing — which is not the same program as a click, because a click reads the widget's
    default and a macro with no keys reads `Macro.getValue(options, label, defaultText)`.

    PyFiji held the one-argument rule for both until
    [#411](https://github.com/aseeber/PyFiji/issues/411), and nothing could tell: no caller
    had ever named a thread. `background_subtracter`'s reference does — its `row` group drives
    the empty options string on purpose, because that is the shape a recorder writes for a row
    whose every parameter is a default — and the first cell of that group said so.

    `thread` defaults to a sentinel rather than to `None`, because `None` is the argument the
    two-argument form raises on.
    """
    if thread is _CURRENT_THREAD:                            # :97-103
        current = threading.current_thread()
        if options is None or options == "":
            _table.pop(current, None)
        else:
            _table[current] = options
        return
    if thread is None:                                       # :107-108
        raise RuntimeError("Need a non-null thread instance")
    if options is None:                                      # :109-110
        _table.pop(thread, None)
    else:                                                    # :111
        _table[thread] = options


def get_options(thread=None):
    """Macro.getOptions, Macro.java:86-94 — the calling thread's options, or None.

    The trailing space is ij1's (`:91`) and is load-bearing: `getValue`'s third
    branch returns the default when it cannot find a space after the value, so an
    unpadded string loses the *last* option in it. Padding here rather than in the
    parser is where ij1 puts it.
    """
    t = thread or threading.current_thread()
    options = _table.get(t)
    return None if options is None else options + " "


def is_batch_mode() -> bool:
    """`Interpreter.isBatchMode()`, Interpreter.java:2188-2190.

        return batchMode && !tempShowMode;

    ~~*"`tempShowMode` is the flag `Image ▸ Show` sets around one `show()` so that a single
    image escapes batch mode; nothing in PyFiji sets it, so the conjunct is named here
    rather than stored."*~~ — **stored as of
    [#612](https://github.com/aseeber/PyFiji/issues/612)**, because
    `Functions.setBatchMode("show")` (`Functions.java:3474-3480`) is the thing that sets
    it and that built-in now exists. It is still false on every path a *click* takes; the
    conjunct is live only inside the three statements of that one macro arm.
    """
    return batch_mode and not temp_show_mode


def reset():
    """Not ij1's. Empties the table, for a test that must not leak into the next.

    **It clears `Interpreter`'s two batch lists as well**, which `setBatchMode(false)`
    does in ij1 (`Interpreter.java:2184-2185`) — so this is not a liberty, it is the
    statement that has to accompany clearing the flag. Without it a test that left batch
    mode on leaves images in `imageTable`, `WindowManager.getImageCount` counts them, and
    the *next* test's `getImage` resolves an id to an image from the one before: found by
    [#612](https://github.com/aseeber/PyFiji/issues/612) as a `test_macro_language`
    failure that only appeared when the file was run whole.
    """
    global batch_mode, temp_show_mode

    from pyfiji.ij1.interpreter import Interpreter

    _table.clear()
    batch_mode = False
    temp_show_mode = False
    Interpreter.imageTable = None
    Interpreter.imageActivations = None


def trim_key(key):
    """Macro.trimKey, Macro.java:159-168 — a label reduced to its lookup key.

    Truncates at the first space *and* at the first colon, then lower-cases. So
    `"Start slice:"` is `start`, and `"Stop slice:"` is `stop` — which is the whole
    reason ij1's javadoc insists the **first word** of each label be unique, and why
    it tells plugin authors to write `Show_Quality` with an underscore when two
    labels would otherwise collide.

    **The order of the two truncations is immaterial**, and that is worth writing
    down because the code's shape suggests otherwise. Taking the prefix to the first
    space and then to the first colon gives the same answer as the reverse for every
    input — both compute the prefix up to whichever delimiter comes first. A mutation
    swapping them survives the suite and cannot be killed, which is
    `CONTEXT.md`'s twelfth caution: the line is faithful to ij1 and the sequencing
    carries no meaning, so a comment claiming the order is load-bearing would be the
    untrue part.
    """
    index = key.find(" ")
    if index > -1:
        key = key[:index]
    index = key.find(":")
    if index > -1:
        key = key[:index]
    return key.lower()


def get_value(options, key, default_value):
    """Macro.getValue, Macro.java:115-156 — one option out of the string.

    Four rules, and three of them are easy to leave out:

    1. **The key must not be preceded by a letter** (`:121-124`). The scan repeats
       until it finds a `key=` whose left neighbour is not alphabetic, so looking up
       `slice` in `"start=1 stop=17"` does not match inside `first_slice=`. Without
       the loop, every key that is a suffix of another silently reads the wrong
       field.
    2. **`'...'` quoting** (`:126-131`), for a value with spaces.
    3. **`[...]` quoting, counted rather than matched** (`:132-147`), so a nested
       bracket does not end the value early. ij1's own choice items need this —
       `Median` does not, but a file path or a title with brackets does.
    4. **Otherwise up to the next space** (`:150-155`), returning the default if
       there is none. `get_options` pads with a trailing space so this branch can
       always find one; a caller passing an unpadded string loses the last option,
       which is a real failure mode and the reason the padding lives upstream.

    `key` arrives raw and is trimmed here (`:116`), so callers pass the label.
    """
    key = trim_key(key)
    if not options.endswith(" "):
        options = options + " "
    key += "="
    index = -1
    while True:                                             # :121-124, a do/while
        index = options.find(key, index + 1)
        if index < 0:
            return default_value
        if index == 0 or not options[index - 1].isalpha():
            break
    options = options[index + len(key):]
    if options.startswith("'"):                              # :126
        index = options.find("'", 1)
        return default_value if index < 0 else options[1:index]
    if options.startswith("["):                              # :132
        count = 1
        index = -1
        for i in range(1, len(options)):
            ch = options[i]
            if ch == "[":
                count += 1
            elif ch == "]":
                count -= 1
            if count == 0:
                index = i
                break
        return default_value if index < 0 else options[1:index]
    index = options.find(" ")                                # :151
    return default_value if index < 0 else options[:index]
