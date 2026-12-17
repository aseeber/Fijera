"""Every `PlugInFilter.setup`'s flag word, read off ij1's own source rather than trusted.

For [#525](https://github.com/aseeber/PyFiji/issues/525), which found **two** transcriptions
of a statement that is not in the method, each wearing the citation of the one that is:

    ScaleDialog.java:21   return DOES_ALL+NO_CHANGES;            scale_dialog.py   return 0
    Calibrator.java:50    return DOES_ALL-DOES_RGB+NO_CHANGES;   calibrator.py     return 0

Both docstrings quoted the Java correctly two lines above the wrong number, so a reader
checking the citation would have agreed with it. Nothing failed, either, because a flag word
is not otherwise observable — `plugin_filter`'s own docstring says so, and says it about the
one constant #89 got wrong: *"a filter that returns the wrong number will do the wrong thing
the moment a runner exists, and the number is not otherwise observable"*. The runner exists
now, so the wrong thing was happening: `0` clears `NO_IMAGE_REQUIRED` and every type bit at
once, so `PlugInFilterRunner.check_image_plus` refused both rows with a *wrong type* message
that named no accepted type, and neither reached the widget its `MENU_GAPS` entry names.

WHAT IS DERIVED AND WHAT IS PINNED
==================================
The comparison is between two *static* readings, so no filter is constructed and no image is
needed. On each side a `setup` body is parsed and its `return` expressions collected; a side
**folds** when it has exactly one return and that expression evaluates to an `int` over
nothing but `plugin_filter`'s constants (Java) or the module's own globals (Python). A pair
where both sides fold is compared; any other pair is skipped and counted.

The skipped ones are the interesting half of the population and they are not noise. They are
the filters whose flags are a *field* (`return flags;`), a conditional, or
`IJ.setupDialog(imp, ...)` — which asks the user about a stack and therefore cannot be a
constant. `SETUP_PAIRS` below pins how many of each there are, so a filter moving from one
group to the other shows up here rather than silently leaving the compared set.
"""
from __future__ import annotations

import ast
import functools
import importlib
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import plugin_filter

IJ1 = pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" / "ImageJ-1.54p"
PORT = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"

#: `PlugInFilter`'s twenty bits, as the only names a Java flag word may mention. A `return`
#: naming anything else — a field, a method call, a ternary — does not fold, which is the
#: definition the module docstring gives.
FLAG_NAMES = {name: value for name, value in vars(plugin_filter).items()
              if name.isupper() and isinstance(value, int)}

#: `public int setup(String x, ImagePlus y) {`, which is `PlugInFilter`'s one signature.
#: Matched rather than searched for by name alone because `ij.plugin.filter.Analyzer` also
#: has a `setup(String)` of its own that returns nothing.
SETUP_SIGNATURE = re.compile(
    r"public\s+int\s+setup\s*\(\s*String\s+\w+\s*,\s*ImagePlus\s+\w+\s*\)\s*\{")

#: How the population splits today, derived below and asserted. **Four groups, not three**,
#: and the asymmetric pair is the one worth reading: `port_only` is a filter whose ij1 says
#: `return flags;` and whose transcription spells the bits out, which is a divergence this
#: file cannot grade and a reader should know the size of. `java_only` is empty today and is
#: counted anyway, because it is the group a *new* defect of #525's kind would land in.
#:
#: **`compared` 10 -> 11 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, on
#: `ij.plugin.filter.ThresholdToSelection`, and it is the easiest kind of arrival this pin
#: can have: `:420` is a bare `return DOES_8G|DOES_16|DOES_32|NO_CHANGES;`, four named bits
#: and nothing computed, so it folds on the Java side and the transcription spells the same
#: four. The other three groups are flat, which is the whole claim — a filter that arrives
#: in `compared` is a filter neither `port_only` nor `java_only` had to absorb, and this one
#: is the control for the two asymmetric groups rather than a new member of them.
SETUP_PAIRS = {"compared": 11, "java_only": 0, "port_only": 2, "neither": 21}


def _blank_run(body):
    return "".join(c if c == "\n" else " " for c in body)


def _blank(m):
    if m.group("line") is not None:
        return " " * len(m.group("line"))
    if m.group("bopen") is not None:
        return "  " + _blank_run(m.group("bbody")) + m.group("bclose")
    if m.group("q1"):
        return '"' + _blank_run(m.group("b1")) + m.group("c1")
    return "'" + _blank_run(m.group("b2")) + m.group("c2")


#: One pass over the grammar the original char-by-char walk read: line comment, block comment
#: (its closing `*/` is kept) and quoted literals (delimiters kept, may span newlines).
_LITERALS = re.compile(
    r"(?P<line>//[^\n]*)"
    r"|(?P<bopen>/\*)(?P<bbody>.*?)(?P<bclose>\*/|\Z)"
    r"|(?P<q1>\")(?P<b1>(?:\\[\s\S]?|[^\"\\])*)(?P<c1>\"?)"
    r"|(?P<q2>')(?P<b2>(?:\\[\s\S]?|[^'\\])*)(?P<c2>'?)",
    re.DOTALL)


def _mask_literals(text):
    """`text` with every string literal, char literal and comment blanked, same length.

    The balanced-brace walk below counts `{` and `}`, and `ij.plugin.filter.Analyzer.setup`
    contains `arg.equals("set")` — a literal with no brace in it, but the first evidence that
    counting raw source is counting the wrong thing. Masking keeps every offset, so a match
    found here can be sliced out of the original.
    """
    return _LITERALS.sub(_blank, text)


def _brace_body(masked, start):
    """`(from, to)` for the source between the `{` at `start` and the `}` that closes it."""
    depth = 0
    for i in range(start, len(masked)):
        if masked[i] == "{":
            depth += 1
        elif masked[i] == "}":
            depth -= 1
            if depth == 0:
                return start + 1, i
    raise AssertionError("unbalanced braces in the pinned ij1 tree")


def java_setup_returns(java_path):
    """The `return` expressions of `setup(String, ImagePlus)` in one ij1 file, or `None`.

    Both the brace walk and the `return` scan run over the **masked** text, so a `;` or a
    brace inside a literal cannot end a statement or a body. The expression itself is sliced
    out of the original, because that is what has to be evaluated.
    """
    text = java_path.read_text(encoding="utf-8", errors="replace")
    masked = _mask_literals(text)
    found = SETUP_SIGNATURE.search(masked)
    if found is None:
        return None
    start, end = _brace_body(masked, found.end() - 1)
    return [text[start + m.start(1):start + m.end(1)].strip()
            for m in re.finditer(r"return\s+([^;]+);", masked[start:end])]


def fold_java(expressions):
    """One constant `int`, or `None` — the definition in the module docstring."""
    if len(expressions) != 1:
        return None
    identifiers = set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", expressions[0]))
    if identifiers - set(FLAG_NAMES):
        return None
    try:
        value = eval(expressions[0], dict(FLAG_NAMES))
    except Exception:
        return None
    return value if isinstance(value, int) else None


def port_setups():
    """A fresh list of `_port_setups()`, which is derived once."""
    return list(_port_setups())


@functools.lru_cache(maxsize=1)
def _port_setups():
    """Every `(module, class, setup node, ij1 path)` this package transcribes.

    The ij1 path comes off the module's **own** first docstring line, which every module in
    `ij1/` opens with — so the pairing is the port's own claim about what it transcribes and
    not a table somebody typed here. A module whose header named the wrong class would fail
    the comparison rather than quietly drop out of it.
    """
    out = []
    for path in sorted(PORT.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "def setup(" not in text:
            continue
        tree = ast.parse(text)
        doc = (ast.get_docstring(tree) or "").splitlines()
        if not doc:
            continue
        header = re.search(r"TRANSCRIPTION — (ij/[A-Za-z0-9_/]+\.java)", doc[0])
        if header is None:
            continue
        java_path = IJ1 / header.group(1)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            for member in node.body:
                if (isinstance(member, ast.FunctionDef) and member.name == "setup"
                        and [a.arg for a in member.args.args] == ["self", "arg", "imp"]):
                    out.append((path, node.name, member, java_path))
    return tuple(out)


def fold_port(path, setup_node):
    """One constant `int` out of the port's `setup`, or `None`.

    Evaluated against the **module's** globals plus whatever `setup` imports for itself:
    `plugin_filter.DOES_ALL`, a bare `DOES_ALL` imported by name, or a module-level
    `SETUP_FLAGS`. The function-local import matters — `avi_writer.setup` does
    `from pyfiji.ij1 import plugin_filter` inside the method, and a namespace built from the
    module alone would have read its perfectly good flag word as *does not fold*, which is a
    silent hole in exactly the group this file exists to grade.

    A `self.SETUP_FLAGS` or a `self.flags` does not resolve and so does not fold, which is
    correct rather than a limitation — a class attribute is a value the class may rewrite,
    and ij1 spells those `return flags;` on its side too.
    """
    returns = [node for node in ast.walk(setup_node)
               if isinstance(node, ast.Return) and node.value is not None]
    if len(returns) != 1:
        return None
    module = importlib.import_module("pyfiji.ij1." + path.stem)
    namespace = dict(vars(module))
    for node in ast.walk(setup_node):
        if isinstance(node, ast.ImportFrom):
            imported = importlib.import_module(node.module)
            for alias in node.names:
                namespace[alias.asname or alias.name] = getattr(imported, alias.name)
    try:
        value = eval(compile(ast.Expression(returns[0].value), "<setup>", "eval"),
                     namespace)
    except Exception:
        return None
    return value if isinstance(value, int) else None


def pairs():
    """A fresh list of `_pairs()`, which is derived once."""
    return list(_pairs())


@functools.lru_cache(maxsize=1)
def _pairs():
    """`(label, java_value, port_value)` for every `setup` this file can grade."""
    out = []
    for path, class_name, node, java_path in port_setups():
        if not java_path.exists():
            continue
        expressions = java_setup_returns(java_path)
        if expressions is None:
            continue
        java_value = fold_java(expressions)
        port_value = fold_port(path, node)
        out.append((f"{path.name}:{class_name}", java_value, port_value))
    return tuple(out)


def _ref_mask_literals(text):
    """The original char-by-char walk, kept as the reference `_mask_literals` must equal."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            out[i] = out[i + 1] = " "
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            i += 2
        elif c in "\"'":
            quote = c
            i += 1
            while i < n and text[i] != quote:
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                if i < n and text[i] != "\n":
                    out[i] = " "
                i += 1
            i += 1
        else:
            i += 1
    return "".join(out)


MASK_CASES = [
    "", "a;b", "x // c {;}\ny", "x // no newline", "a /* b\n c */ d", "a /* open\n never",
    "a /*/ b */ c", "/**/", "/* a */ /* b */", 's = "a\\"b{";', 's = "a\\\\" + "{";',
    "c = '\\''; d = '{';", 's = "multi\nline{" x', 's = "unterminated', "c = 'x", 's = "tail\\',
    's = "a\\\nb"', '"// not a comment" // "real"', "// \"q\n'}'", "/* \" ' */ \"x\"",
    "a / b * c", "x /", "x /* y *", '"\\', "'\\'", "///", "/*/",
]


def test_mask_literals_is_the_original_walk_on_edge_cases_and_on_the_real_tree():
    for text in MASK_CASES:
        assert _mask_literals(text) == _ref_mask_literals(text), repr(text)
    if IJ1.exists():
        for java in sorted((IJ1 / "ij" / "plugin" / "filter").glob("*.java")):
            text = java.read_text(encoding="utf-8", errors="replace")
            assert _mask_literals(text) == _ref_mask_literals(text), java.name


def test_every_folding_setup_returns_the_flag_word_ij1_returns():
    """The ratchet, and the one that would have caught both of #525's defects.

    Each side is derived: the Java from `build/ij1src/`, the Python by evaluating the port's
    own expression in the port's own namespace. Neither number is written down here, so a
    filter whose flags change in a later ij1 fails this rather than agreeing with a constant
    somebody copied.
    """
    wrong = [(label, java, port) for label, java, port in pairs()
             if java is not None and port is not None and java != port]
    assert wrong == []


def test_the_two_setups_525_found_are_the_flag_words_their_own_docstrings_quote():
    """Named explicitly as well as derived, because a general ratchet that happens to pass
    is not evidence about the two rows the ticket was raised for.

    `DOES_ALL+NO_CHANGES` is 159 and `DOES_ALL-DOES_RGB+NO_CHANGES` is 143 — the subtraction
    is ij1's idiom for *everything except*, and it is only equal to a sum of the four because
    `DOES_ALL` is a sum in which no bit appears twice.
    """
    graded = {label: (java, port) for label, java, port in pairs()}
    assert graded["scale_dialog.py:ScaleDialog"] == (159, 159)
    assert graded["calibrator.py:Calibrator"] == (143, 143)
    assert plugin_filter.DOES_ALL - plugin_filter.DOES_RGB + plugin_filter.NO_CHANGES == 143


def test_neither_of_the_two_can_reach_the_runners_wrong_type_refusal_any_more():
    """What the wrong number *did*, asserted in the direction that fails if it comes back.

    `PlugInFilterRunner.check_image_plus` reads `NO_IMAGE_REQUIRED` first and then asks for
    the image's own type bit. A flag word of `0` clears both, so the refusal was not *"this
    filter does not take 8-bit"* — it was a `wrong_type` message built from an empty flag
    word, naming no accepted type at all. Both rows now carry every type bit.
    """
    from pyfiji.ij1 import calibrator, scale_dialog

    for flags in (scale_dialog.ScaleDialog().setup("", None),
                  calibrator.Calibrator().setup("", None)):
        assert flags & plugin_filter.DOES_8G
        assert flags & plugin_filter.DOES_16
        assert flags & plugin_filter.NO_CHANGES
    assert not (calibrator.Calibrator().setup("", None) & plugin_filter.DOES_RGB), \
        "Calibrator.java:50 subtracts DOES_RGB and ScaleDialog.java:21 does not"


def test_the_two_rows_now_reach_the_mechanism_their_gap_entry_names():
    """Where the two rows go next — #507 asked and could not answer, #525 measures it.

    `docs/wayfinder/multi-line-label-rows.md` §6 filed eleven labels against four widgets and
    said of three of them that *"their filings are unverified rather than wrong: whether
    `addPanel` and `addTextAreas` and `addToSameRow` are what those rows wait on cannot be
    answered until the three defects above are fixed"*. Both filings turn out to be right.

    **Two defects per row, not one**, which is why fixing the flag word alone would have
    moved nothing visible. `setup` returning `0` stopped each row at
    `PlugInFilterRunner.check_image_plus`; with the flag word right the runner goes on to
    *call* `run`, and both classes had ij1's `run(ip)` signature where
    `PlugInFilterRunner._call` passes `run(plane, roi=…, mask=…, snapshot=…)`. The second
    defect is only reachable once the first is fixed, so a ticket that fixed one would have
    traded a wrong refusal for a `TypeError` in `IJ.logs` — #518's shape, and the reason both
    halves land together here.

    Driven through the runner rather than through `executer.run`, because both labels are
    still `MENU_GAPS` entries: a click gets the gap's sentence from the registry and never
    reaches the class at all. That is `silent_arms.ROW_EXPOSURE`'s subject — a module whose
    row is declined for an unrelated reason can hold a defect indefinitely — and this test is
    the thing that was missing.
    """
    import threading

    import numpy as np

    from pyfiji.ij1 import calibrator, macro, plugin_filter_runner, scale_dialog
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    # **`Set Scale...` stopped reaching a mechanism at
    # [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built `addPanel`, so the
    # pair this test was named for is now one row that refuses and one that runs. Both are
    # still driven, because the *two defects* the docstring is about are what the drive
    # proves and they are proved by a row completing exactly as well as by one refusing —
    # better, in fact: a `run(self, ip)` signature would still be a `TypeError` here, and now
    # there is no refusal above it to hide one.
    # **And `Calibrate...` stopped reaching one at
    # [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built `addTextAreas`
    # and the two Buttons beside it — so the pair is **two** rows that run and the
    # `expected` column is `None` on both. That is this test at its weakest-looking and its
    # strongest: with no refusal above either row, a `run(self, ip)` signature or a `setup`
    # returning the wrong flag word becomes a `TypeError` the runner swallows into
    # `IJ.logs`, and the `assert IJ.logs == []` below is the only thing between that and a
    # green suite. #518 found exactly that shape on `ij.plugin.filter.Analyzer` after
    # landing its row.
    wanted = {"Set Scale...": (scale_dialog.ScaleDialog, None),
              "Calibrate...": (calibrator.Calibrator, None)}
    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_plugin_filter_flags"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        for label, (factory, expected) in wanted.items():
            imp = ImagePlus("s.tif", np.zeros((17, 64, 64), np.uint8))
            WindowManager.set_temp_current_image(imp)
            IJ.logs.clear()
            try:
                if expected is None:
                    plugin_filter_runner.PlugInFilterRunner(factory(), label, imp)
                else:
                    with pytest.raises(NotTranscribed) as caught:
                        plugin_filter_runner.PlugInFilterRunner(factory(), label, imp)
                    assert expected in str(caught.value), label
                    # Not the type gate, and not a `TypeError` swallowed into the log.
                    assert "requires an image of type" not in str(caught.value), label
                assert IJ.logs == [], label
            finally:
                WindowManager.set_temp_current_image(None)
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved
        IJ.logs.clear()


def test_the_population_splits_the_way_it_is_pinned():
    """`SETUP_PAIRS`, derived here and compared to the dictionary above.

    The groups that are *not* compared are the interesting half. A filter whose ij1 says
    `return flags;` computes its word at run time and there is nothing constant to compare
    against; `port_only` is the two filters whose transcription spells the bits out anyway —
    `lut_applier`, where ij1 reads a `baseOptions` field, and `image_math`, the same shape.
    Both are deliberate, both are invisible to the comparison, and the count is pinned so
    that a third one has to be noticed.

    `java_only` is 0 and is counted because it is where #525's two defects sat: ij1 folding
    and the port not. A new one lands there and moves this number.
    """
    found = pairs()
    derived = {
        "compared": sum(1 for _, java, port in found
                        if java is not None and port is not None),
        "java_only": sum(1 for _, java, port in found
                         if java is not None and port is None),
        "port_only": sum(1 for _, java, port in found
                         if java is None and port is not None),
        "neither": sum(1 for _, java, port in found if java is None and port is None),
    }
    assert derived == SETUP_PAIRS
    assert sum(derived.values()) == len(found)
    # `benchmark.py:FilterBenchmark` defines `setup` on a helper class inside a `PlugIn`
    # module (`Benchmark.java` has no `PlugInFilter.setup`), so `pairs()` skips it.
    skipped = {f"{p.name}:{c}" for p, c, _, _ in port_setups()} - {k for k, _, _ in found}
    assert skipped == {"benchmark.py:FilterBenchmark"}


def test_the_literal_mask_is_what_makes_the_brace_walk_right():
    """`_mask_literals`, exercised on the file that needs it.

    `ij.plugin.filter.Analyzer.setup` dispatches on `arg.equals("set")` and seven more
    literals, so its body is the first in the pinned tree where a raw scan is reading source
    it should not. No literal in that tree hides a brace *today*; the mask is what makes that
    an irrelevance rather than a dependency, and this asserts the mask actually fires there
    and that every extracted body balances under it.
    """
    analyzer = IJ1 / "ij" / "plugin" / "filter" / "Analyzer.java"
    text = analyzer.read_text(encoding="utf-8", errors="replace")
    masked = _mask_literals(text)
    assert len(masked) == len(text)
    # The **delimiters stay and the contents go**, which is what keeps every offset usable:
    # a match found in the masked text can be sliced out of the original.
    assert 'equals("set")' in text and 'equals("   ")' in masked
    assert "//" not in masked and "/*" not in masked, "comments go the same way"
    # Fewer quotes survive than the file holds, because a comment is blanked whole and this
    # one has 38 quote characters inside comments. Not pinned as a pair of numerals: the
    # inequality is the property, and the two counts are facts about ij1's prose.
    assert masked.count('"') < text.count('"')
    # And the thing the mask is actually for, which the pinned tree does not happen to
    # contain: a brace inside a literal must not be counted.
    assert _mask_literals('f() { s = "}"; return 1; }').count("}") == 1

    checked = 0
    for _path, _class_name, _node, java_path in port_setups():
        if not java_path.exists():
            continue
        body_masked = _mask_literals(java_path.read_text(encoding="utf-8", errors="replace"))
        found = SETUP_SIGNATURE.search(body_masked)
        if found is None:
            continue
        start, end = _brace_body(body_masked, found.end() - 1)
        inside = body_masked[start:end]
        assert inside.count("{") == inside.count("}"), java_path.name
        checked += 1
    assert checked == len(pairs())


@pytest.mark.parametrize("expression,expected", [
    ("DOES_ALL+NO_CHANGES", 159),
    ("DOES_ALL-DOES_RGB+NO_CHANGES", 143),
    ("DOES_ALL|NO_CHANGES", 159),            # LineGraphAnalyzer.java, the one `|` in the set
    ("flags", None),
    ("IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING)", None),
    ("processStack?DOES_ALL+DOES_STACKS:DOES_ALL", None),
])
def test_fold_java_admits_a_flag_word_and_nothing_else(expression, expected):
    """The six shapes `setup` actually returns in the pinned tree, each one spelled.

    `|` and `+` agree here only because no bit is set twice, which is the same fact
    `DOES_ALL-DOES_RGB` depends on; the ternary and the `IJ.setupDialog` call are the two
    reasons the skipped group exists at all.
    """
    assert fold_java([expression]) == expected
