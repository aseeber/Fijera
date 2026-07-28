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


def set_options(options, thread=None):
    """Macro.setOptions, Macro.java:97-104.

    An empty or `None` string **removes** the entry rather than storing one, which
    is what makes `get_options() is None` the single test for "not running under a
    macro" — a stored `""` would read as a macro with no arguments and send every
    `get_next_*` down the parser for nothing.
    """
    t = thread or threading.current_thread()
    if options is None or options == "":
        _table.pop(t, None)
    else:
        _table[t] = options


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


def reset():
    """Not ij1's. Empties the table, for a test that must not leak into the next."""
    _table.clear()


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
