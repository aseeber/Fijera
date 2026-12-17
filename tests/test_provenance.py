"""Every module under `src/pyfiji/` opens its docstring with its provenance.

`CONTEXT.md` claimed that for as long as anybody had claimed it, and a census taken while
resolving [What provenance a ported third-party plugin's code has
](https://github.com/aseeber/PyFiji/issues/83) found it true in **substance** and false in
**position**: 88 of 100 modules opened with the word and twelve said the same thing further
down in prose, where a reader can find it and a test cannot.
[#116](https://github.com/aseeber/PyFiji/issues/116) is the enforcement.

WHY THE POSITION IS THE THING BEING ASSERTED
============================================
The claim was never wrong about the *evidence* — `ui/menu.py` really did say *"SCAFFOLDING in
structure, MEASURED in content"*, and `fiji_bridge.py` really did carry a whole
`WHICH KIND OF MEASURED THIS IS` section. What nothing could do was **read** it, so a module
arriving with no provenance at all looked exactly like a module that declared one on line six.
Fixing the position is what turns the convention into a rule, which is `CONTEXT.md`'s own
lesson from the same census: *a convention holds only where something reads it*.

THE GRAMMAR, AND WHY IT IS NOT ONE WORD
=======================================
Everything before the first em dash on the docstring's first line is the **declaration**. It
is one or more comma-separated clauses, each opening with a recognised word:

    TRANSCRIPTION — ij/plugin/Animator.java, the plain-stack branch.
    SCAFFOLDING in structure, MEASURED in content — where a menu goes ...
    PORT — smFRETanalyzer 1.0.0-SNAPSHOT at <commit>, <what this module is>.

The compound form is load-bearing rather than a concession. `ui/menu.py` applies measured
rules through a Qt hook it invented, and flattening that to one word to satisfy a test would
make the test the reason the docstring lies. [ADR 0015
](../docs/adr/0015-evidence-for-another-implementation.md)'s #83 addendum gives a `PORT`
module whose reference has not run the same shape.

`NOT A TRANSCRIPTION` is the one **negative**, and it means the module has a target and the
target is not ij1's source: the JDK's decoders (`ij1/awt_image.py`), java.awt.Graphics
(`painter.py`), another project's bytecode (`fiji_hooks.py`), or nothing upstream at all
(`plugins.py`). Which one it is, is the module's own prose to say — the word only rules ij1
out, and ADR 0015 kept it rather than folding it into `PORT` for exactly that reason.
"""
from __future__ import annotations

import ast
import functools
import pathlib

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji"

#: Longest first, so `NOT A TRANSCRIPTION` is never read as a bare `TRANSCRIPTION`.
WORDS = ("NOT A TRANSCRIPTION", "TRANSCRIPTION", "SCAFFOLDING", "MEASURED", "PORT")

DASH = " — "

#: The two modules with no provenance to declare, and the reason, cited once here rather
#: than left as a judgement call at review time. Both are the package's *front matter*:
#: neither reproduces anything, and the first one is where the convention is stated.
#: ADR 0014's interface floor is the shape — the rule minus an auditable exemption list,
#: so a new module still fails the check.
EXEMPT = {
    "__init__.py":
        "the package docstring, which *states* the convention — it describes the two "
        "layers and sends the reader to CONTEXT.md, and reproduces nothing itself",
    "__main__.py":
        "the entry point: argv, and which window opens with no image. The flags are "
        "PyFiji's own, so there is no ij1 source, no install and no other program to "
        "cite — see its own paragraph on why the default is faithful",
}


def _modules():
    return sorted(SRC.rglob("*.py"))


def _rel(path):
    return path.relative_to(SRC).as_posix()


@functools.lru_cache(maxsize=512)
def _first_line_from_text(text: str) -> str:
    doc = ast.get_docstring(ast.parse(text))
    return (doc or "").split("\n")[0]


def _first_line(path):
    # Keyed on the file's text, not its path: a file rewritten in place has new text, so
    # it misses the cache and is parsed again rather than answered from its old docstring.
    return _first_line_from_text(path.read_text(encoding="utf-8"))


def declaration(path):
    """The provenance clauses this module opens with, or `None` if it declares none.

    Deliberately strict about the em dash: the convention is *position*, and a first line
    that merely contains a recognised word somewhere is the state this ticket exists to
    end.
    """
    head, sep, _ = _first_line(path).partition(DASH)
    if not sep:
        return None
    clauses = [c.strip() for c in head.split(",")]
    return clauses if all(_word(c) for c in clauses) else None


def _word(clause):
    for w in WORDS:
        if clause == w or clause.startswith(w + " "):
            return w
    return None


# ------------------------------------------- 1. every module declares, or is exempted
@pytest.mark.parametrize("path", _modules(), ids=_rel)
def test_a_module_opens_its_docstring_with_its_provenance(path):
    """The list is walked, not typed, so a new module cannot escape by not being on it."""
    if _rel(path) in EXEMPT:
        pytest.skip(f"cited exemption: {EXEMPT[_rel(path)]}")
    assert declaration(path) is not None, (
        f"{_rel(path)} opens with {_first_line(path)!r}; it must open with one of "
        f"{', '.join(WORDS)} before an em dash, or be added to EXEMPT with a reason")


def test_the_walk_reaches_the_whole_tree():
    """A parametrised test over an empty list passes, which is the failure mode here.

    So the walk is checked for size and for four modules by name — one per package, and
    each one a shape the rule has to cover: the cited negative, a compound, the plugin arm
    and an inventory.
    """
    found = _modules()
    assert len(found) > 90, "the walk lost the tree"
    assert {_rel(p) for p in found} >= {
        "ij1/awt_image.py", "ui/menu.py", "plugins.py", "fiji_bridge.py"}


# --------------------------------------------------- 2. the exemption list stays honest
def test_every_exemption_names_a_real_module_that_really_has_no_declaration():
    """A stale exemption is worse than none: it reads as a rule with a hole in it.

    So an exempted module that *gains* the word fails here until its entry is removed —
    the list may only ever hold modules the rule genuinely cannot be applied to.
    """
    for name, reason in EXEMPT.items():
        path = SRC / name
        assert path.exists(), f"EXEMPT names {name}, which is not in the tree"
        assert len(reason) > 40, f"{name}'s exemption needs a reason, not a label"
        assert declaration(path) is None, (
            f"{name} now declares {declaration(path)} — drop its EXEMPT entry")


def test_the_exemption_list_is_the_package_front_matter_and_nothing_else():
    """Two entries, both at the root. A `ui/` or `ij1/` exemption would be a gap."""
    assert set(EXEMPT) == {"__init__.py", "__main__.py"}


# ------------------------------------------------------- 3. the grammar the rule allows
def test_a_compound_declaration_is_legal_and_ui_menu_is_the_one_that_needs_it():
    """`ui/menu.py` is SCAFFOLDING in structure and MEASURED in content, and both are true.

    Asserted by name because the pressure a test like this creates is toward flattening
    the honest reading to one word.
    """
    assert declaration(SRC / "ui" / "menu.py") == [
        "SCAFFOLDING in structure", "MEASURED in content"]


def test_port_is_recognised_before_the_first_port_module_exists(tmp_path):
    """ADR 0015 coined the word; the port's first module must be covered on arrival.

    Written against the shape that ADR states, including the second line the record
    requires while [#79](https://github.com/aseeber/PyFiji/issues/79)'s reference is the
    only thing a port could be checked against.
    """
    module = tmp_path / "spot_finder.py"
    module.write_text(
        '"""PORT — smFRETanalyzer 1.0.0-SNAPSHOT at abc1234, the spot finder.\n\n'
        'Reference: NONE\n"""\n', encoding="utf-8")
    assert declaration(module) == ["PORT"]

    compound = tmp_path / "traces.py"
    compound.write_text(
        '"""PORT in arithmetic, TRANSCRIPTION in the dialog — smFRETanalyzer.\n"""\n',
        encoding="utf-8")
    assert declaration(compound) == ["PORT in arithmetic", "TRANSCRIPTION in the dialog"]


@pytest.mark.parametrize("first", [
    "Entry point.",                                  # no declaration at all
    "The Qt adapter for `pyfiji.painter.Painter`.",  # prose, no em dash
    "One image's window — the Qt half of ij.gui.ImageWindow.",   # prose before it
    "NOT a transcription — the arm that puts a plugin's rows on the bar.",  # case
    "TRANSCRIPTION, the plain-stack branch.",        # no em dash, so no declaration
    "SCAFFOLDING in structure, plus some measuring — a menu.",   # second clause
])
def test_the_shapes_this_rule_refuses(first, tmp_path):
    """Each of these is a real first line one of the twelve had, or one word off it.

    The last two are the ones worth having: a declaration is only as good as what it
    excludes, and a grammar that accepted either would pass every module the census found.
    """
    module = tmp_path / "m.py"
    module.write_text(f'"""{first}\n"""\n', encoding="utf-8")
    assert declaration(module) is None


# --------------------------------------------- 4. what the declarations say as a whole
def test_nothing_under_ij1_is_scaffolding():
    """`CONTEXT.md`: the last one went with #68, and what remains there are *seams*.

    A seam is a named absence with a ticket; scaffolding is a plausible stand-in. The
    distinction is only checkable now that the word is in a position something reads.
    """
    scaffolding = [_rel(p) for p in _modules()
                   if any(c.startswith("SCAFFOLDING") for c in declaration(p) or [])]
    assert scaffolding, "the instrument found no scaffolding anywhere, which is wrong"
    assert not [n for n in scaffolding if n.startswith("ij1/")]


def test_ij1_is_transcription_apart_from_the_cited_negatives():
    """Four modules under `ij1/` transcribe nothing, and all four say so in the negative.

    `awt_image.py` is ADR 0015's: its target is the JDK's own six decoders rather than
    ij1's source. `shortfall.py` is [#118](https://github.com/aseeber/PyFiji/issues/118)'s
    and has no target at all — **ij1 has no shortfalls**, so the exception every module
    here raises when PyFiji falls short is named after nothing upstream.

    **`system_properties.py` is the third and
    [#500](https://github.com/aseeber/PyFiji/issues/500) is the argument this docstring
    asked a third to bring.** It has a target and the target is not ij1's source: it is the
    *Python runtime*, against the three `System.getProperty` names `IJ.getDirectory` reads.
    Nothing in `java.lang.System` is transcribed and nothing in `ij/IJ.java` is either —
    the arms that read it are in `ij1/ij.py`, where the one-module-per-ij1-source-file rule
    puts them, and this module is the rule those arms share. So it is `awt_image.py`'s
    shape (a target outside ij1) rather than `shortfall.py`'s (no target at all), and the
    guarantee a reader loses is none: no citation of an ij1 line resolves here.

    **`zip_output_stream.py` is the fourth and
    [#546](https://github.com/aseeber/PyFiji/issues/546) brought the argument this docstring
    asked for.** It is `awt_image.py`'s shape rather than the other two's — a target outside
    ij1 whose *output* is what has to be reproduced — and the evidence is ADR 0015's kind:
    six archives Fiji's own JVM wrote, in `writer-reference.tsv`'s `bytes` group, reproduced
    byte for byte outside the four-byte DOS timestamp that measurement showed is the only
    part of an archive the image does not decide. `FileSaver.java:321` constructs the stream
    and `:323-326` hands it a `TiffEncoder`, so there is no ij1 arithmetic here at all;
    `saveAsZip`'s own statements are in `ij1/file_saver.py` where the rule puts them.

    **`png_image_writer.py` is the fifth and
    [#572](https://github.com/aseeber/PyFiji/issues/572) is the argument the paragraph below
    asked for — and it is the first that does not bring a new shape.** It is
    `zip_output_stream.py`'s exactly: another implementation's *output*, written rather than
    read, with no ij1 arithmetic in it at all, because `PNG_Writer.java`'s five
    `ImageIO.write(…, "png", …)` calls hand the whole problem to
    `com.sun.imageio.plugins.png` and `PNG_Writer`'s own statements live in
    `ij1/png_writer.py` where the one-module rule puts them.

    **What is new is the evidence, and it is the strongest kind this list has.** `awt_image`
    and `zip_output_stream` are both graded against files the JDK produced, and
    `zip_output_stream`'s grading had to carve out four bytes of DOS timestamp that the image
    does not decide. Here nothing is carved out: 115 cases over seven `BufferedImage` shapes,
    each written twice seconds apart, **byte for byte on every one** — which is what makes
    the *target outside ij1* shape a reproducible claim rather than an approximate one. A
    stand-in for another runtime is gradeable exactly when that runtime's output is a function
    of its input alone, and this list now holds one of each.

    **Three of the five share one shape and the other two share nothing**, which is what the
    list is for: `awt_image`, `zip_output_stream` and `png_image_writer` are another
    implementation's output — one read and two written — while `shortfall` has no target and
    `system_properties` has a runtime. A **sixth** wants an argument in the diff, and a sixth
    of the third shape wants less of one than the fifth did, because the shape is now a
    category with a grading rule rather than a pair.

    **And the sixth is `ij1/jpeg_image_writer.py`, which wanted less of an argument than the
    paragraph above expected** ([#628](https://github.com/aseeber/PyFiji/issues/628)). It is
    `png_image_writer`'s shape exactly — another implementation's output, written rather than
    read, with `JpegWriter`'s own statements in `ij1/jpeg_writer.py` where the one-module rule
    puts them — and the grading rule the fifth established transfers whole: 72 designed cases
    over two `BufferedImage` kinds, each written twice 2.1 s apart, **byte for byte on every
    one**, plus 32 across a quality sweep and 101 quantisation tables. So the category is now
    four to two, and nothing is carved out for either of the two written ones.

    **What this entry adds is the first case where the other implementation is not the one the
    source says it is.** `png_image_writer` reproduces `com.sun.imageio.plugins.png`'s choices
    and nobody had a competing specification to read. Here IJG's libjpeg 6b is both vendored
    documentation and the thing the JDK actually links, and on the quantisation tables **the
    two disagree** — so a `NOT A TRANSCRIPTION` module can have a published source that is
    wrong about it, which is a sharper reason for the declaration than *this is not ij1*.

    Asserted as a closed list because the one-module-per-ij1-source-file rule in
    `ij1/__init__.py` is what makes a citation resolve to exactly one module, and each
    exception to it costs a reader that guarantee.
    """
    negatives = [_rel(p) for p in _modules() if _rel(p).startswith("ij1/")
                 and declaration(p) != ["TRANSCRIPTION"]]
    assert negatives == ["ij1/awt_image.py", "ij1/jpeg_image_writer.py",
                         "ij1/png_image_writer.py", "ij1/shortfall.py",
                         "ij1/system_properties.py", "ij1/zip_output_stream.py"]
    for name in negatives:
        assert declaration(SRC / name) == ["NOT A TRANSCRIPTION"]


# ------------------------------------- 5. the cache never answers for a file's old text
def test_first_line_reflects_in_place_file_rewrites(tmp_path):
    """`_first_line` caches on the file's text, so an overwrite must not return the old line.

    The same path is rewritten, which is the case a path-keyed cache would get wrong.
    """
    p = tmp_path / "rewritten.py"
    p.write_text('"""First docstring — the original.\n"""\n', encoding="utf-8")
    assert _first_line(p) == "First docstring — the original."

    p.write_text('"""Second docstring — the rewrite.\n"""\n', encoding="utf-8")
    assert _first_line(p) == "Second docstring — the rewrite."
