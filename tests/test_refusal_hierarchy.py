"""`except NotTranscribed` is one clause, and it has to catch all of them (#102, ADR 0008).

The name is bound in 31 of `pyfiji.ij1`'s modules and it is not one class: most
modules re-export `image_converter.NotTranscribed`, seven subclass it to narrow the
sentence, and three used to define their own on `RuntimeError` — sharing no ancestor
with the rest but `RuntimeError` itself.

That mattered in two places at once, which is why the invariant lives here rather than
in any one module's file:

  1. **`Executer.run` catches by identity** (`executer.py:299`, `:356`) so that PyFiji's
     own shortfall propagates as a refusal instead of being filed as an ij1 exception
     report. A refusal outside the hierarchy misses that catch and lands in the
     `catch (Throwable)` recovery instead — logged as a **traceback**, which is the
     shape a *crash* has. Six raise sites were in that state.
  2. **A third-party plugin writes the clause too** ([#102](
     https://github.com/aseeber/PyFiji/issues/102)). ADR 0020's contract lets hosted
     code call a row that refuses, so `except NotTranscribed` is a sentence a plugin
     author writes — and it has to mean the same thing whichever module they imported
     the name from.

`NotIj1` is deliberately absent below: it is a **row classifier** in `executer.py` with
`object` for a base, not an exception, and ADR 0018 §1 is why. The three classes that
ADR 0018 names are the promises a *row* makes; `NotTranscribed` is the exception all
three raise.
"""
from __future__ import annotations

import importlib
import inspect
import pathlib

import pytest

from pyfiji.ij1 import executer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import NotTranscribed as BASE

PKG = pathlib.Path(executer.__file__).parent


def _bound_everywhere():
    """{module name: the class it binds to `NotTranscribed`}, over the whole package.

    Discovered rather than listed, so a module added later is covered by construction —
    which is the point: the failure this pins is one a new module reintroduces for free
    by writing `class NotTranscribed(RuntimeError)`.
    """
    found = {}
    for path in sorted(PKG.glob("*.py")):
        if path.stem == "__init__":
            continue
        mod = importlib.import_module(f"pyfiji.ij1.{path.stem}")
        obj = getattr(mod, "NotTranscribed", None)
        if inspect.isclass(obj):
            found[path.stem] = obj
    return found


def test_every_not_transcribed_in_the_package_is_the_same_hierarchy():
    """One `except` clause, every module. The measurement #102 started from.

    Before the three bases were unified this caught 8 of 11 distinct classes and missed
    `concatenator`, `filters3d` and `rgb_stack_merge` — so the assertion is written over
    *whatever* the package binds rather than over a list, and it names the offenders in
    the message because that is the only useful thing to say about a new one.
    """
    bound = _bound_everywhere()
    assert len(bound) > 25, "the name should be reachable from most of the package"

    outside = {m: cls for m, cls in bound.items() if not issubclass(cls, BASE)}
    assert not outside, (
        "these modules bind a `NotTranscribed` that "
        "`except image_converter.NotTranscribed` cannot catch: "
        + ", ".join(f"{m}.{cls.__qualname__}(base {cls.__mro__[1].__name__})"
                    for m, cls in sorted(outside.items()))
    )


def test_the_base_is_not_a_bare_runtime_error():
    """`RuntimeError` is the common ancestor a plugin must NOT have to fall back on.

    Guards the fix from the other direction: moving `image_converter.NotTranscribed`
    up to `RuntimeError` would make the test above pass for the wrong reason, since
    every one of them is a `RuntimeError` already.
    """
    assert issubclass(BASE, NotImplementedError)
    assert BASE is not RuntimeError and BASE is not NotImplementedError


@pytest.mark.parametrize("module", ["concatenator", "filters3d", "rgb_stack_merge"])
def test_the_three_that_were_outside_now_reach_the_refusal_path(module):
    """The behavioural half: a refusal escapes `run`, a crash is logged.

    `Executer.run` deliberately does not catch `NotTranscribed` (`executer.py:286`,
    `:326`), so a refusal reaches the caller and nothing goes in the log. These three
    were caught by the `catch (Throwable)` recovery instead and logged as tracebacks —
    indistinguishable, to a plugin and to a person, from PyFiji falling over.
    """
    exc = getattr(importlib.import_module(f"pyfiji.ij1.{module}"), "NotTranscribed")

    class Raiser:
        def run(self, arg):
            raise exc("a branch PyFiji has not built")

    label = f"#102 {module} raiser"
    executer.register(label, Raiser)
    IJ.logs.clear()
    with pytest.raises(BASE):
        executer.run(label)
    assert IJ.logs == [], "a refusal is not a traceback in the log"
