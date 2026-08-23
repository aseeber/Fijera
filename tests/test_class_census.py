"""ij1's class hierarchy as a committed census, and the claim table over it — [#152](
https://github.com/aseeber/PyFiji/issues/152).

`tools/class_census.py` exists because two of #152's six wrong claims are claims about **ij1**,
and nothing inside this repository could ever have been red against them. `CONTEXT.md`'s
hundred-and-thirty-first caution is the asymmetry: a claim about the fidelity target is not
a claim about this repository. *"ij1 has ~40 `Roi` subclasses"* therefore stood in eight files
for a year. It has eleven.

WHAT THIS FILE IS FOR
=====================
Three things, and the first is the least obvious:

* **the parse is right for the reason it is easy to get wrong.** `Long` and `Double` occupy
  **two** constant-pool slots (JVMS 4.4.5), and a walker that misses that reads a later
  entry as a name — producing a *plausible* hierarchy rather than an exception. Asserted
  against a hand-built class file with a `Long` in the pool, so the failure mode is covered
  rather than hoped about.
* **the two questions the census answers are different questions.** `subclasses` walks
  `super_class` only; `assignable` walks interfaces too. Claim 6 turns entirely on that gap —
  `PlugInDialog` is assignable to `PlugIn` and is not a subclass of it.
* **the `CLAIMS` table asserts in both directions**, the shape ADR 0018 §2 took for
  `NO_FAITHFUL_FORM`: a claim whose value moves goes red, and a claim whose sites stop quoting
  it goes red too. The second half is the one that makes it a staleness check rather than a
  restatement, and the planted-defect tests below are all of that half.

WHAT IT DOES NOT ASSERT, DELIBERATELY
=====================================
That the committed census is *this desktop's* jar. That is `--check --ijpath`, a provenance
proof needing an install, and `tools/jar_plugins.py` draws the same line for the same reason.
Every test here runs off the committed TSV, so the suite is offline.
"""
from __future__ import annotations

import io
import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import class_census as cc                                          # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def census():
    return cc.load(ROOT / cc.ASSET)


# ------------------------------------------------------------------ the parse
def _class_file(this_name, super_name, ifaces=(), with_long=False):
    """A minimal but legal class file, so the parser is tested rather than the jar.

    `with_long` puts a `CONSTANT_Long` **before** the class entries, which is the whole
    point: it consumes two pool slots, so a parser that advances one reads every later
    index off by one and answers with a name that exists.
    """
    pool, body = [], b""

    def utf8(s):
        nonlocal body
        raw = s.encode("utf-8")
        body += bytes([1]) + struct.pack(">H", len(raw)) + raw
        pool.append(None)
        return len(pool)

    def klass(name_index):
        nonlocal body
        body += bytes([7]) + struct.pack(">H", name_index)
        pool.append(None)
        return len(pool)

    if with_long:
        body += bytes([5]) + struct.pack(">q", 1234567890123)
        pool.append(None)
        pool.append(None)                                  # the unusable second slot
    this_i = klass(utf8(this_name.replace(".", "/")))
    super_i = klass(utf8(super_name.replace(".", "/"))) if super_name else 0
    iface_is = [klass(utf8(i.replace(".", "/"))) for i in ifaces]

    out = b"\xca\xfe\xba\xbe" + struct.pack(">HH", 0, 61)
    out += struct.pack(">H", len(pool) + 1) + body
    out += struct.pack(">HHH", 0x0021, this_i, super_i)
    out += struct.pack(">H", len(iface_is))
    out += b"".join(struct.pack(">H", i) for i in iface_is)
    out += struct.pack(">HHHH", 0, 0, 0, 0)                # no fields, methods, attributes
    return out


def test_the_parse_reads_a_name_a_super_and_the_interfaces():
    data = _class_file("ij.gui.Arrow", "ij.gui.Line", ["java.io.Serializable"])
    assert cc.parse_class(data) == ("ij.gui.Arrow", "ij.gui.Line", ["java.io.Serializable"])


def test_a_long_in_the_pool_takes_two_slots_and_the_parse_survives_it():
    """The one quirk whose failure mode is a plausible answer rather than an exception."""
    data = _class_file("ij.gui.Arrow", "ij.gui.Line", with_long=True)
    assert cc.parse_class(data) == ("ij.gui.Arrow", "ij.gui.Line", [])


def test_a_class_with_no_super_reads_as_none():
    """Only `java.lang.Object` has `super_class == 0`, and it must not read as a name."""
    assert cc.parse_class(_class_file("java.lang.Object", None))[1] is None


def test_something_that_is_not_a_class_file_is_refused_rather_than_guessed():
    with pytest.raises(ValueError, match="bad magic"):
        cc.parse_class(b"PK\x03\x04" + b"\x00" * 40)


# ------------------------------------------------------------------ the census asset
def test_the_committed_census_holds_the_whole_jar(census):
    assert len(census) == cc.CLAIMS["classes_in_jar"]["value"]


def test_every_row_round_trips_through_render_and_load(census, tmp_path):
    """The asset is the interchange, so the two halves have to agree on empty fields.

    A class with no interfaces and a class with no super both write an empty column, and a
    reader that returns `""` where the writer meant `None` breaks `assignable`'s walk
    silently — it would follow a class named the empty string.
    """
    path = tmp_path / "round.tsv"
    io.open(path, "w", encoding="utf-8", newline="\n").write(cc.render(census))
    assert cc.load(path) == census
    bare = [c for c in census if not census[c][1]]
    assert bare and all(cc.load(path)[c][1] == () for c in bare)


def test_the_one_entry_with_no_super_round_trips_as_none_and_not_as_empty(census, tmp_path):
    """`module-info.class` is the only entry in the jar with `super_class == 0`.

    So the 469 is 468 classes plus one **module descriptor**, which is what the count counts
    and is worth pinning because it is the population half of the claim rather than the
    number half. `render` writes an empty column for it and `load` must read that back as
    `None`: a reader returning `""` puts a class named the empty string into `assignable`'s
    walk and `subclasses`' parent index. Found by a mutation pass — the round-trip test
    above cannot reach it, because the shape has exactly one instance and it is this one.
    """
    assert census["module-info"] == (None, ())
    assert [c for c in census if census[c][0] is None] == ["module-info"]
    path = tmp_path / "one.tsv"
    io.open(path, "w", encoding="utf-8", newline="\n").write(cc.render(census))
    assert cc.load(path)["module-info"][0] is None


def test_the_census_names_no_class_outside_the_jar_as_a_key(census):
    """Keys are what the jar holds; `java.awt.Frame` appears only as a *value*."""
    assert "java.awt.Frame" not in census
    assert census["ij.plugin.frame.PlugInFrame"][0] == "java.awt.Frame"


# ------------------------------------------------------------------ the two questions
def test_roi_has_eleven_subclasses_six_of_them_direct(census):
    """Claim 1. The number four documents called ~40, and eight actually did."""
    subs = cc.subclasses(census, "ij.gui.Roi")
    assert len(subs) == 11
    direct = {c for c in subs if census[c][0] == "ij.gui.Roi"}
    assert len(direct) == 6
    assert subs - direct == {"ij.gui.Arrow", "ij.gui.EllipseRoi", "ij.gui.FreehandRoi",
                             "ij.gui.PointRoi", "ij.gui.RotatedRectRoi"}


def test_the_indirect_five_are_why_a_grep_for_extends_roi_would_have_lied(census):
    """Replacing one wrong number with another is the failure this test is against."""
    direct_only = {c for c in census if census[c][0] == "ij.gui.Roi"}
    assert len(direct_only) == 6 < len(cc.subclasses(census, "ij.gui.Roi"))


def test_subclasses_walks_super_only_and_assignable_walks_interfaces_too(census):
    """The gap claim 6 lives in, stated as an assertion rather than as prose."""
    assert cc.assignable(census, cc.DIALOG_BASE, "ij.plugin.PlugIn")
    assert cc.DIALOG_BASE not in cc.subclasses(census, "ij.plugin.PlugIn")


def test_assignable_stops_at_the_edge_of_the_jar(census):
    """`PlugInDialog` extends `java.awt.Dialog`, which is not in the census."""
    assert cc.assignable(census, cc.DIALOG_BASE, "java.awt.Dialog")
    assert not cc.assignable(census, cc.DIALOG_BASE, "java.awt.Frame")


def test_the_two_frame_base_classes_are_twins_apart_from_their_awt_base(census):
    """Why the `iface` column files one of them as a frame and the other as a command."""
    frame, dialog = census["ij.plugin.frame.PlugInFrame"], census[cc.DIALOG_BASE]
    assert frame[1] == dialog[1]                       # identical interface lists
    assert (frame[0], dialog[0]) == ("java.awt.Frame", "java.awt.Dialog")


def test_every_plugindialog_subclass_files_as_a_dialog_and_both_halves_agree(census):
    """Claim 6, inverted by [#170](https://github.com/aseeber/PyFiji/issues/170).

    Read `says == "PlugIn"` and `honest == "PlugInDialog"` until the name went into
    `INVENTORY_BASES`. Kept as the same two-sided assertion rather than reduced to one,
    because the disagreement is what the fix removed and a test that stopped looking at
    both halves could not tell it had come back.
    """
    subs = cc.subclasses(census, cc.DIALOG_BASE)
    assert len(subs) == 4
    for klass in subs:
        says, honest = cc.inventory_iface(census, klass)
        assert says == "PlugInDialog"
        assert honest == "PlugInDialog"


def test_says_and_honest_agree_on_every_class_in_the_jar(census):
    """The general form, and the reason `inventory_iface` still returns a pair.

    `says` reads the authored list in the authored order; `honest` reads `derive_bases`,
    where both the names and the order come from the census. Two computations, so their
    agreement is evidence -- `CONTEXT.md`'s hundred-and-fifteenth caution is that two
    readings sharing a key are not. Before #170 they disagreed on four classes and the six
    menu rows those classes back.
    """
    disagree = {c: cc.inventory_iface(census, c) for c in census
                if cc.inventory_iface(census, c)[0] != cc.inventory_iface(census, c)[1]}
    assert disagree == {}


def test_dropping_a_name_from_the_list_separates_the_two_halves_again(census, monkeypatch):
    """The direction that matters, planted: #152's live defect restored, and detected."""
    five = tuple(b for b in cc.INVENTORY_BASES if b != cc.DIALOG_BASE)
    monkeypatch.setattr(cc, "INVENTORY_BASES", five)
    for klass in cc.subclasses(census, cc.DIALOG_BASE):
        assert cc.inventory_iface(census, klass) == ("PlugIn", "PlugInDialog")
    said = []
    assert cc.check(census, ROOT, out=lambda s: None, err=said.append) >= 1
    assert any("VOCABULARY" in s for s in said)
    assert any(cc.DIALOG_BASE in s for s in said)


def test_a_plugin_frame_row_is_not_misfiled_so_the_defect_is_the_lists_contents(census):
    """The control that stops claim 6 reading as *"`iface` is broken"*."""
    for klass in cc.subclasses(census, "ij.plugin.frame.PlugInFrame"):
        assert cc.inventory_iface(census, klass)[0] == "PlugInFrame"


def test_the_generators_list_is_the_censuss_own_six_names(census):
    """Membership, derived. `PlugInDialog` was absent from it until #170, and is claim 6.

    The list is authored because the generator's is -- it is a mirror, and a JVM is where
    the real one lives. What is *not* authored any more is the answer it is checked
    against, which is the whole of what #170 added.
    """
    assert cc.DIALOG_BASE in cc.INVENTORY_BASES
    assert len(cc.INVENTORY_BASES) == 6
    assert set(cc.derive_bases(census)) == set(cc.INVENTORY_BASES)


def test_all_six_names_are_most_specific_first(census):
    """The order is load-bearing: `classify` takes the first match and stops.

    `ExtendedPlugInFilter` extends `PlugInFilter`, so the reverse order would file all 50
    extended rows as plain `PlugInFilter` and lose the distinction 105 rows turn on. This
    ran over the first **four** until #170, because the fifth entry broke it -- see
    `test_the_fifth_name_was_unreachable_which_was_claim_6_a_second_time`.
    """
    assert cc.bases_out_of_order(census, cc.INVENTORY_BASES) == []
    for i, base in enumerate(cc.INVENTORY_BASES):
        for later in cc.INVENTORY_BASES[i + 1:]:
            assert not cc.assignable(census, later, base), f"{later} is under {base}"


def test_the_fifth_name_was_unreachable_which_was_claim_6_a_second_time(census):
    """`PlugInTool` sat *after* `PlugIn`, and every tool implements `PlugIn`.

    Written as the test above and went red, which is how the defect was found: the list was
    most-specific-first for four entries and not for the fifth. Latent rather than live —
    ij1's six tool classes install on the toolbar and back no menu row -- so #170's fix
    moved no committed cell, and what it moved is the *reachability*, which is what this
    asserts now.

    **The old order is replayed rather than described**, because the property is about an
    ordering and prose cannot go red: with `PlugIn` before `PlugInTool` all six tool classes
    read `PlugIn`, and `bases_out_of_order` names the one offending pair.
    """
    assert cc.INVENTORY_BASES[-1] == "ij.plugin.PlugIn"
    assert cc.assignable(census, "ij.plugin.tool.PlugInTool", "ij.plugin.PlugIn")
    tools = cc.subclasses(census, "ij.plugin.tool.PlugInTool")
    assert len(tools) == 6
    assert all(cc.inventory_iface(census, c)[0] == "PlugInTool" for c in tools)

    old = ("ij.plugin.filter.ExtendedPlugInFilter", "ij.plugin.filter.PlugInFilter",
           "ij.plugin.frame.PlugInFrame", "ij.plugin.PlugIn", "ij.plugin.tool.PlugInTool")
    assert cc.bases_out_of_order(census, old) == [
        ("ij.plugin.PlugIn", "ij.plugin.tool.PlugInTool")]


# ------------------------------------------------------------------ the claim table
def test_every_pinned_claim_holds_over_the_committed_census(census):
    for name, claim in cc.CLAIMS.items():
        assert claim["of"](census) == claim["value"], name


def test_every_site_exists_and_matches_its_claims_pattern(census):
    assert cc.check(census, ROOT, out=lambda s: None, err=lambda s: None) == 0


def test_the_eight_roi_sites_are_the_measured_spread_not_the_tickets_four():
    """#152's body said four documents. Recording eight is the finding, not a detail."""
    assert len(cc.CLAIMS["roi_subclasses"]["sites"]) == 8


def test_a_claim_whose_value_moves_names_every_site_that_quotes_it(census, monkeypatch):
    """A moved number must produce the re-read list, which is the whole point of `sites`."""
    said = []
    monkeypatch.setitem(cc.CLAIMS["roi_subclasses"], "value", 40)
    assert cc.check(census, ROOT, out=lambda s: None, err=said.append) == 1
    joined = "\n".join(said)
    assert "MOVED" in joined and "is 11 in the census and CLAIMS pins 40" in joined
    for site in cc.CLAIMS["roi_subclasses"]["sites"]:
        assert site in joined


def test_a_site_that_stops_quoting_the_number_goes_red(census, monkeypatch, tmp_path):
    """The staleness half. A prose fix that misses a site must not read as green."""
    said = []
    innocent = "docs/agents/issue-tracker.md"
    assert (ROOT / innocent).exists()
    monkeypatch.setitem(cc.CLAIMS["roi_subclasses"], "sites",
                        cc.CLAIMS["roi_subclasses"]["sites"] + (innocent,))
    assert cc.check(census, ROOT, out=lambda s: None, err=said.append) >= 1
    assert any(f"UNQUOTED: {innocent}" in s for s in said)


def test_a_site_that_has_been_deleted_goes_red_rather_than_being_skipped(census, monkeypatch):
    said = []
    monkeypatch.setitem(cc.CLAIMS["roi_subclasses"], "sites", ("docs/no-such-file.md",))
    assert cc.check(census, ROOT, out=lambda s: None, err=said.append) == 1
    assert any("MISSING SITE" in s for s in said)


def test_a_bare_number_would_have_passed_where_the_pattern_does_not(census):
    """Why the pattern names a class of sentence rather than searching for a digit.

    Measured on this tool's first run: `docs/adr/0007-image-data-model.md` cites a line
    `:117`, so a search for `11` was green while the sentence still said *"~40"*. The
    regression is that the pattern must require the number **beside the noun it counts**.
    """
    text = "the ~40 `Roi` subclasses, and a citation to ADR 0007 at :117"
    import re
    assert "11" in text
    assert not re.search(cc.CLAIMS["roi_subclasses"]["pattern"], text, re.I)
    assert re.search(cc.CLAIMS["roi_subclasses"]["pattern"],
                     "the eleven `Roi` subclasses", re.I)


def test_the_pattern_survives_a_copy_edit_of_the_sentence_around_it(census):
    """A ratchet that fires on rewording gets deleted, so this is a requirement."""
    import re
    pattern = cc.CLAIMS["roi_subclasses"]["pattern"]
    for wording in ("eleven subclasses",
                    "eleven `Roi` subclasses",
                    "11 Roi subclasses",
                    "ij1 has eleven subclasses and PyFiji has one value object"):
        assert re.search(pattern, wording, re.I), wording
