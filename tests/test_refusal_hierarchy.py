"""`except NotTranscribed` is one clause, and it has to catch all of them (#102, ADR 0008).

The name is bound in 32 of `pyfiji.ij1`'s modules and it is not one class: `shortfall`
defines it, twenty one import it unchanged, ten subclass it to narrow the sentence, and
three of those ten used to define their own on `RuntimeError` — sharing no ancestor with
the rest but `RuntimeError` itself.

That mattered in two places at once, which is why the invariant lives here rather than
in any one module's file:

  1. **`Executer.run` catches by identity** (`executer.py:364`, and `_run_reporting`'s
     at `:299`) so that PyFiji's own shortfall propagates as a refusal instead of being
     filed as an ij1 exception report. A refusal outside the hierarchy misses that catch
     and lands in the `catch (Throwable)` recovery instead — logged as a **traceback**,
     which is the shape a *crash* has. Six raise sites were in that state.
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

import ast
import importlib
import inspect
import pathlib

import pytest

from pyfiji.ij1 import executer, image_converter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed as BASE

PKG = pathlib.Path(executer.__file__).parent

#: Where the base is *defined*, as against the 32 modules here that bind the name.
#: [#118](https://github.com/aseeber/PyFiji/issues/118) moved it here out of
#: `image_converter`, whose docstring is about converting one image's type.
HOME = "pyfiji.ij1.shortfall"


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
        "`except shortfall.NotTranscribed` cannot catch: "
        + ", ".join(f"{m}.{cls.__qualname__}(base {cls.__mro__[1].__name__})"
                    for m, cls in sorted(outside.items()))
    )


def test_the_base_is_not_a_bare_runtime_error():
    """`RuntimeError` is the common ancestor a plugin must NOT have to fall back on.

    Guards the fix from the other direction: moving `shortfall.NotTranscribed`
    up to `RuntimeError` would make the test above pass for the wrong reason, since
    every one of them is a `RuntimeError` already.
    """
    assert issubclass(BASE, NotImplementedError)
    assert BASE is not RuntimeError and BASE is not NotImplementedError


def test_the_base_is_defined_in_shortfall_and_the_eleven_narrowings_are_the_only_others():
    """#118: one class, defined once, and eleven subclasses that each narrow the sentence.

    Ten until #123, whose `roi_encoder` is the eleventh — and it is the one pair where
    both halves of a format narrow it separately, because *reading a file PyFiji cannot
    represent* and *writing a `Roi` PyFiji cannot serialise* are different problems with
    different fixes.

    That the module it lives in is *about* the shortfall is two other tests' —
    `test_the_home_imports_nothing_from_the_package` below, and `test_provenance.py`'s
    closed list of the two modules under `ij1/` that transcribe nothing.

    `image_converter` still binds the name — it raises four of them — but binding is
    what every other module here does, and the thing this asserts is where the `class`
    statement is. A second definition, or a module keeping the old one as an alias
    beside the new, is how one exception becomes two that look like one.
    """
    assert BASE.__module__ == HOME
    # `image_converter` retired all `NotTranscribed` refusals; other ij1 modules bind `BASE`.
    assert not hasattr(image_converter, "NotTranscribed")
    bound = _bound_everywhere()
    assert any(cls is BASE and cls.__module__ == HOME for m, cls in bound.items() if m != "shortfall")

    defining = [m for m, cls in bound.items()
                if cls.__module__ == f"pyfiji.ij1.{m}" and cls is not BASE]
    # v0.5.0 retired custom `NotTranscribed` subclasses in `dicom`, `filters3d`, and `pgm_reader`.
    assert sorted(defining) == [
        "concatenator", "gaussian_blur", "maximum_finder",
        "opener", "rgb_stack_merge", "roi_decoder", "roi_encoder",
        "text_roi"], (
        "the only modules that may define a `NotTranscribed` of their own are the eight "
        "that narrow the sentence; everything else binds the base")


def test_the_home_imports_nothing_from_the_package():
    """A plugin's `except` clause should cost it one import, not a dependency graph.

    This is the property the old home did not have, and `ij1/fonts.py` had already
    priced it: it raises nothing partly because `image_converter.NotTranscribed` would
    have *"drag[ged] the whole conversion graph into the UI layer for one exception
    class"*. `ui/main_window.py` imports this name to answer a click, so the cost was
    real rather than hypothetical.
    """
    tree = ast.parse((PKG / "shortfall.py").read_text(encoding="utf-8"))
    from_pyfiji = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                   and (n.module or "").startswith("pyfiji")]
    assert not from_pyfiji, (
        "the module a refusal is caught from must drag nothing else in; it imports "
        + ", ".join(n.module for n in from_pyfiji))


def test_the_conversion_error_stays_in_the_conversion_module():
    """Only the shortfall moved. `UnsupportedConversion` is ij1's own error path.

    `Converter.convert` catches it and shows the *Supported Conversions* list, so it
    belongs beside the conversions — and ADR 0008's Decision turns on the two being
    uncatchable together, which is what the last two lines check from both sides.
    """
    unsupported = image_converter.UnsupportedConversion
    assert unsupported.__module__ == "pyfiji.ij1.image_converter"
    assert not issubclass(BASE, unsupported)
    assert not issubclass(unsupported, BASE)


@pytest.mark.parametrize("module", ["concatenator", "rgb_stack_merge"])
def test_the_three_that_were_outside_now_reach_the_refusal_path(module):
    """The behavioural half: a refusal escapes `run`, a crash is logged.

    `Executer.run` catches `NotTranscribed` only to re-raise it (`executer.py:364`), so
    a refusal reaches the caller and nothing goes in the log. These three
    were caught by the `catch (Throwable)` recovery instead and logged as tracebacks —
    indistinguishable, to a plugin and to a person, from PyFiji falling over.
    """
    exc = importlib.import_module(f"pyfiji.ij1.{module}").NotTranscribed

    class Raiser:
        def run(self, arg):
            raise exc("a branch PyFiji has not built")

    label = f"#102 {module} raiser"
    executer.register(label, Raiser)
    IJ.logs.clear()
    with pytest.raises(BASE):
        executer.run(label)
    assert IJ.logs == [], "a refusal is not a traceback in the log"
