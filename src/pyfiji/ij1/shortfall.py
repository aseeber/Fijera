"""NOT A TRANSCRIPTION — the one exception PyFiji raises for something it has not built.

**There is no ij1 file to cite, because ij1 has no shortfalls.** Every other module here
is named after an ij1 source file and answers to it (`ij1/__init__.py`'s rule); this one
answers to the *gap between* ij1 and PyFiji, which is a thing only a partial reproduction
has. That is why the first word is the negative rather than `SCAFFOLDING`: scaffolding is
a plausible stand-in waiting for the class it imitates to arrive, and nothing upstream
will ever replace this. `plugins.py` opens the same way for the same reason.

WHY IT LIVES HERE, WHICH IS [#118](https://github.com/aseeber/PyFiji/issues/118)
================================================================================
It lived in `image_converter.py` from PyFiji's first command until #118, and that was
true when it was written — `Converter` was the only command there was, so *a conversion
ij1 supports and PyFiji has not built* was the general case and the specific case at
once. It stopped being true early and the home never moved: by the time
[#102](https://github.com/aseeber/PyFiji/issues/102) measured it, the name was bound in
31 of this package's modules and the docstring a reader landed on was about converting
one image's type.

**A third party writes `except NotTranscribed` too**, which is what made the address part
of a contract rather than a matter of taste. [ADR 0020](
../../../docs/adr/0020-python-plugin-contract.md)'s #102 addendum §6 lets hosted code
call a row that refuses, so the import line above a plugin's `except` clause is surface
PyFiji publishes — and it used to read `from pyfiji.ij1.image_converter import
NotTranscribed   # to catch a Filters3D refusal`, which tells a plugin author something
false about where refusals come from.

**And this module imports nothing from `pyfiji`**, which the old home could not manage:
`image_converter` pulls in `prefs`, `image_plus`, `lut` and `type_converter`.
`ij1/fonts.py` had already priced that — it raises nothing at all, partly because taking
`image_converter.NotTranscribed` would *"drag the whole conversion graph into the UI layer
for one exception class"* — and `ui/main_window.py` catches this exception to answer a
click, so the cost was real rather than hypothetical. `tests/test_refusal_hierarchy.py`
asserts the emptiness rather than trusting it: an import added later is invisible until
something measures.

WHAT IS **NOT** HERE
====================
`image_converter.UnsupportedConversion` stayed where it is, and the split is [ADR 0008
](../../../docs/adr/0008-command-layer.md)'s Decision rather than tidiness. That one is
**ij1's own error path** — `Converter.convert` catches it and shows the *Supported
Conversions* list — so it belongs beside the conversions it is about, and the two must
stay uncatchable together: one is a `NotImplementedError` and the other a `ValueError`,
because catching both would report Fiji's own supported conversions as unsupported,
which is a fidelity lie that looks like faithfulness.

`executer.NotIj1` is not here either, and ADR 0018 §1 is why: the refusal classes are promises
a **row** makes — wait for a ticket, stop waiting, wait for a mechanism, and (since
[#151](https://github.com/aseeber/PyFiji/issues/151)) *stop waiting, and the class is ours* — and
`NotTranscribed` is the exception all of them raise. Their bases are `object` deliberately.

**#151 asked for its fourth class, `NoFaithfulForm`, to live here, and this paragraph is why it
does not.** It went beside the other three in `executer.py`, inside `REFUSALS`. The criterion was
measured against the module it named and the module said no: a promise a row makes is not the
exception those promises raise, and putting one here would also break
`test_the_home_imports_nothing_from_the_package`.
"""
from __future__ import annotations


class NotTranscribed(NotImplementedError):
    """Something ij1 does that PyFiji has not built yet.

    **Several modules narrow this by subclassing it**, so that a reader of the traceback
    learns which part of PyFiji fell short. `except NotTranscribed` catches every one of
    them and the base, which is the invariant `tests/test_refusal_hierarchy.py` holds over
    *whatever* the package binds, because the failure it pins is one a module added later
    reintroduces for free by typing `class NotTranscribed(RuntimeError)` (#102).

    **Which modules, and how many, is that test's list and not this docstring's.** This
    sentence used to name ten of them; #123 made it eleven and the list stayed at ten for
    two tickets, because a census copied into a file that does not own it moves only when
    somebody remembers. That is `CONTEXT.md`'s caution about copied counts and the defect
    [#124](https://github.com/aseeber/PyFiji/issues/124) exists to catch — and the fix for
    a restatement is to delete it, not to correct it, which is the only version that
    cannot go stale again.

    **Two sites catch it by identity, and neither treats it as a command failing.**
    `Executer.run` catches it only to `raise` again (`executer.py:364`), one clause
    ahead of the `except Exception` that reproduces ij1's `catch (Throwable)` recovery
    — so a refusal steps past the recovery instead of being logged as a **traceback**,
    which is the shape a *crash* has. `Executer._run_reporting` then catches it for
    real (`:299`) and hands it to `report_shortfall`, which says so in words through
    `IJ`, because on the threaded path there is no caller left to catch it.

    A class outside this hierarchy misses both, which is what #102 measured: six raise
    sites were landing in the recovery.
    """
