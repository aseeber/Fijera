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

* **the inventory's `iface` and `super` are the install's own**, which is
  [#200](https://github.com/aseeber/PyFiji/issues/200) and the second half of this file. Those
  two columns are pure functions of class bytes, and until #200 nothing asserted a cell of
  either. The tests below drive the real derivations — `install_jars` and `scan_install` over
  jars this module builds, `inventory_provenance` over a hierarchy it authors — rather than
  stubbing them, because `docs/agents/testing-instruments.md` records a `--check` driven with
  its derivation monkeypatched as its own fourth failure shape.

WHAT IT DOES NOT ASSERT, DELIBERATELY
=====================================
That the committed census is *this desktop's* jar, or that the inventory's columns are. Both
are `--check --ijpath`, provenance proofs needing an install, and `tools/jar_plugins.py` draws
the same line for the same reason. **Every test here is offline**: the ones that need an
install build a synthetic one in `tmp_path` out of class files this module assembles byte by
byte, so what runs is the shipped parse over real zip members and only the *install* is
synthetic.

`origin` is the third column `classify` computes off a class object and the one #200 excludes.
The exclusion is measured here rather than asserted: `null_origin_rows` derives the rows whose
`CodeSource` location is null, and `test_every_null_origin_class_is_in_the_committed_census`
shows their bytes are in the jar all along — which is the proof that the column is a fact
about the running JVM's classloaders and not about disk.
"""
from __future__ import annotations

import pathlib
import struct
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import class_census as cc

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Captured at import, because several tests below monkeypatch `cc.INVENTORY` to a synthetic
#: file and still need the committed header to build one the readers will accept.
INVENTORY_PATH = ROOT / cc.INVENTORY


@pytest.fixture(scope="module")
def census():
    return cc.load(ROOT / cc.ASSET)


@pytest.fixture(scope="module")
def inventory():
    return cc.inventory_rows(ROOT)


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
    with open(path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(cc.render(census))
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
    with open(path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(cc.render(census))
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
    # 8 -> 7 (batch/travel-11-12, Brief 8.1): tools/find_maxima_survey.py retired its obsolete oval skip comment.
    assert len(cc.CLAIMS["roi_subclasses"]["sites"]) == 7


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


# ------------------------------------------------------------ #200: the install as an oracle
#: ij1's two contracts and the four base types under them, as a hierarchy a synthetic jar can
#: hold. Authored rather than read out of `ij-1.54p.jar`, because a test that needed the jar
#: would need the install and this half of the file is the offline half. The shape is the one
#: `tests` already measures out of the real bytes above: `PlugInFilter` implements nothing, so
#: it is a second root, and the two frame classes are twins apart from their AWT base.
CONTRACTS = {
    "ij.plugin.PlugIn": ("java.lang.Object", ()),
    "ij.plugin.filter.PlugInFilter": ("java.lang.Object", ()),
    "ij.plugin.filter.ExtendedPlugInFilter":
        ("java.lang.Object", ("ij.plugin.filter.PlugInFilter",)),
    "ij.plugin.frame.PlugInFrame": ("java.awt.Frame", ("ij.plugin.PlugIn",)),
    "ij.plugin.frame.PlugInDialog": ("java.awt.Dialog", ("ij.plugin.PlugIn",)),
    "ij.plugin.tool.PlugInTool": ("java.lang.Object", ("ij.plugin.PlugIn",)),
}


def _jar(path, classes):
    """A jar holding `classes` — `{name: (super, interfaces)}` — plus one non-class member.

    The stray `plugins.config` is not decoration: the committed fixture install's three jars
    hold exactly that and no class file at all, so a scan that assumed every member was a
    class would crash on the bytes this repo already ships.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("plugins.config", "# not a class file\n")
        for name, (sup, ifaces) in classes.items():
            z.writestr(name.replace(".", "/") + ".class",
                       _class_file(name, sup, list(ifaces)))


def _install(tmp_path, jars=(), plugins=(), jre=()):
    """A synthetic install: `(root, ...)` with jars in the three places one can sit."""
    root = tmp_path / "Fiji.app"
    for where, group in (("jars", jars), ("plugins", plugins),
                         ("java/win64/jre/lib", jre)):
        for n, classes in enumerate(group):
            _jar(root / where / f"synthetic-{n}.jar", classes)
    return root


def _inventory(tmp_path, rows, name="inv.tsv"):
    """A synthetic `command-inventory.tsv` carrying the committed file's own header."""
    with open(INVENTORY_PATH, encoding="utf-8", newline="") as _fh:
        head = _fh.readline().rstrip("\n")
    cols = head.split("\t")
    path = tmp_path / name
    with open(path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.writelines(
            [head + "\n"] + ["\t".join(r.get(c, "") for c in cols) + "\n" for r in rows])
    return path


def _row(klass, iface, sup, path="File > Synthetic", origin="synthetic-0.jar"):
    return {"path": path, "label": path.rsplit("> ", 1)[-1], "klass": klass,
            "iface": iface, "super": sup, "origin": origin, "entry": klass}


def test_install_jars_is_the_classpath_and_not_the_bundled_jre(tmp_path):
    """`java/` is the bootstrap, not the classpath, and including it is worse than wasteful.

    Measured on this desktop: adding it takes the parse from 548 jars to 576 and brings six
    more class names two jars disagree about, none of which any `iface` cell needs.
    """
    root = _install(tmp_path, jars=[CONTRACTS], plugins=[{}], jre=[CONTRACTS])
    found = cc.install_jars(root)
    assert len(found) == 2
    assert not [p for p in found if "win64" in p]
    assert {pathlib.Path(p).parent.name for p in found} == {"jars", "plugins"}


def test_install_jars_finds_a_jar_in_a_subdirectory_of_plugins(tmp_path):
    root = _install(tmp_path)
    _jar(root / "plugins" / "nested" / "deep" / "x.jar", CONTRACTS)
    assert [pathlib.Path(p).name for p in cc.install_jars(root)] == ["x.jar"]


def test_install_jars_is_sorted_so_first_wins_is_a_fact_about_the_install(tmp_path):
    """The **nested** jar is what makes this test able to fail, and a mutation pass is how
    that was found.

    `os.walk` yields a directory's own files before it descends, and NTFS hands them back
    alphabetically — so a flat set of names cannot tell `sorted(found)` from `found`, and
    dropping the sort survived with all 58 green. Unsorted, `nested/middle.jar` arrives
    *after* `zulu.jar`; sorted, it arrives before it. Which matters because `scan_install`'s
    first-wins rule has to be a property of the install rather than of whichever filesystem
    the agent is on — `docs/agents/testing-instruments.md` records that a sandbox reads these
    differently.
    """
    root = _install(tmp_path)
    for name in ("zulu.jar", "alpha.jar"):
        _jar(root / "plugins" / name, {})
    _jar(root / "plugins" / "nested" / "middle.jar", {})
    assert [pathlib.Path(p).name for p in cc.install_jars(root)] == [
        "alpha.jar", "middle.jar", "zulu.jar"]


def test_a_jar_holding_no_class_files_is_read_rather_than_refused(tmp_path):
    """The committed fixture install's own shape — `plugins.config` and a manifest."""
    root = _install(tmp_path, plugins=[{}])
    hierarchy, conflicts = cc.scan_install(root)
    assert hierarchy == {} and conflicts == {}


def test_scan_install_reads_every_jar_on_the_classpath(tmp_path):
    root = _install(tmp_path, jars=[CONTRACTS],
                    plugins=[{"vib.Fake_Plugin": ("java.lang.Object",
                                                  ("ij.plugin.PlugIn",))}])
    hierarchy, conflicts = cc.scan_install(root)
    assert set(hierarchy) == set(CONTRACTS) | {"vib.Fake_Plugin"}
    assert conflicts == {}
    assert cc.assignable(hierarchy, "vib.Fake_Plugin", "ij.plugin.PlugIn")


def test_a_class_two_jars_disagree_about_is_reported_rather_than_silently_resolved(tmp_path):
    """Measured on this desktop: four such names on the classpath, and none backs a row.

    `hierarchy` has to answer *something*, so `scan_install` takes the first jar in
    `install_jars` order — a choice, not a reading, which is why `conflicts` sits beside it.
    """
    root = _install(tmp_path)
    _jar(root / "jars" / "a-first.jar", {"org.apache.regexp.RE": ("java.lang.Object", ())})
    _jar(root / "jars" / "b-second.jar",
         {"org.apache.regexp.RE": ("java.lang.RuntimeException", ())})
    hierarchy, conflicts = cc.scan_install(root)
    assert set(conflicts) == {"org.apache.regexp.RE"}
    assert len(conflicts["org.apache.regexp.RE"]) == 2
    assert hierarchy["org.apache.regexp.RE"] == ("java.lang.Object", ())


def test_two_jars_agreeing_about_a_class_is_not_a_conflict(tmp_path):
    """1152 classpath classes sit in more than one jar and 4 disagree, so agreement is the
    common case and reporting it would drown the four that matter."""
    root = _install(tmp_path)
    for name in ("a.jar", "b.jar"):
        _jar(root / "jars" / name, {"shared.Twin": ("java.lang.Object", ())})
    hierarchy, conflicts = cc.scan_install(root)
    assert conflicts == {} and "shared.Twin" in hierarchy


# ------------------------------------------------------------ the inventory's own readers
def test_the_committed_inventory_partitions_into_the_four_shapes(inventory):
    """Every row is resolved, a bridge name, a refused name, or has no entry at all."""
    resolved = cc.resolved_rows(inventory)
    blank = [r for r in inventory if not r["klass"]]
    unresolved = [r for r in inventory
                  if r["klass"] and r["iface"] in cc.UNRESOLVED_IFACE]
    assert len(resolved) + len(blank) + len(unresolved) == len(inventory)
    assert resolved and blank and unresolved


def test_a_resolved_row_never_carries_a_sentinel_in_the_column_it_is_filtered_on(inventory):
    assert not [r for r in cc.resolved_rows(inventory)
                if r["iface"] in cc.UNRESOLVED_IFACE]


def test_both_unresolved_sentinels_are_present_in_the_committed_file(inventory):
    """The filter names two shapes and drops both, so both have to exist to be dropped."""
    seen = {r["iface"] for r in inventory if r["klass"]} & set(cc.UNRESOLVED_IFACE)
    assert seen == set(cc.UNRESOLVED_IFACE)


def test_iface_of_is_the_authored_half_of_inventory_iface(census):
    """#170's two-computation property survives the split #200 made to reuse one of them."""
    for klass in census:
        assert cc.iface_of(census, klass) == cc.inventory_iface(census, klass)[0], klass


# ------------------------------------------------------------ why `origin` is excluded
def test_every_null_origin_class_is_in_the_committed_census(inventory, census):
    """The exclusion, measured. The bytes are in the jar and the column still says null.

    That is the whole argument for leaving `origin` out: it is a fact about the running JVM's
    classloaders — Fiji reloads a patched ij1 through `ij1-patcher` — and no reading of disk
    can reproduce it. If this ever fails, `origin` has become derivable and the docstring's
    reason has expired.
    """
    rows = cc.null_origin_rows(inventory)
    assert rows, "no null-origin rows: the reason `origin` is excluded has gone"
    for row in rows:
        assert row["klass"] in census, row["klass"]


def test_the_null_origin_population_is_thirty_one_rows_over_ten_classes(inventory):
    """Counted rather than described, so a regenerated inventory re-opens the question."""
    rows = cc.null_origin_rows(inventory)
    assert len(rows) == 31
    assert len({r["klass"] for r in rows}) == 10


def test_null_is_the_only_origin_a_resolved_row_carries_that_is_not_a_jar(inventory):
    """So the exclusion is one shape and not a family of them."""
    odd = {r["origin"] for r in cc.resolved_rows(inventory)
           if not r["origin"].endswith(".jar")}
    assert odd == {"null"}


def test_the_two_claimed_columns_are_never_empty_on_a_resolved_row(inventory):
    """`iface` always answers — `OTHER` if nothing matches — and `super` is empty only for a
    class extending nothing, which no menu row's class does."""
    for row in cc.resolved_rows(inventory):
        assert row["iface"] and row["super"], row["klass"]


# ------------------------------------------------------------ why the whole classpath
def test_most_classes_backing_a_menu_row_are_not_in_ij1s_own_jar(inventory, census):
    """The reason this tier parses 548 jars instead of one, and the half a jar-only oracle
    would have dropped without a word.

    Not asserted as a number: the property is that the majority is outside ij1's jar, so the
    cheap oracle answers for a minority. Both figures are read off the committed files.
    """
    classes = {r["klass"] for r in cc.resolved_rows(inventory)}
    outside = {k for k in classes if k not in census}
    assert len(outside) > len(classes - outside), (len(outside), len(classes))


def test_derive_bases_cannot_be_asked_over_an_install(tmp_path):
    """Why the provenance proof reads `INVENTORY_BASES` and not the derived vocabulary.

    `derive_bases`' predicate — a type under one of ij1's contracts that something else is
    assignable to — is exactly right over `ij-1.54p.jar` and answers a different question
    over a classpath, because a third-party plugin base class satisfies it too. Measured on
    this desktop it returns twenty-six names there against six here.
    """
    root = _install(tmp_path, jars=[CONTRACTS], plugins=[{
        "fiji.tool.AbstractTool": ("java.lang.Object", ("ij.plugin.PlugIn",)),
        "fiji.tool.Fake_Tool": ("fiji.tool.AbstractTool", ()),
    }])
    hierarchy, _ = cc.scan_install(root)
    derived = cc.derive_bases(hierarchy)
    assert "fiji.tool.AbstractTool" in derived
    assert set(derived) - set(cc.INVENTORY_BASES) == {"fiji.tool.AbstractTool"}


# ------------------------------------------------------------ the comparison itself
def _hierarchy():
    return dict(CONTRACTS, **{
        "ij.plugin.Fake": ("java.lang.Object", ("ij.plugin.PlugIn",)),
        "vib.Fake_Filter": ("java.lang.Object", ("ij.plugin.filter.PlugInFilter",)),
    })


def test_inventory_provenance_is_silent_when_every_cell_is_the_hierarchys_own():
    rows = [_row("ij.plugin.Fake", "PlugIn", "java.lang.Object"),
            _row("vib.Fake_Filter", "PlugInFilter", "java.lang.Object")]
    assert cc.inventory_provenance(_hierarchy(), rows) == []


def test_a_wrong_iface_cell_is_named_with_both_readings():
    rows = [_row("vib.Fake_Filter", "PlugIn", "java.lang.Object")]
    bad = cc.inventory_provenance(_hierarchy(), rows)
    assert [(d[1], d[2], d[3]) for d in bad] == [
        ("iface", "PlugIn", "PlugInFilter")]


def test_a_wrong_super_cell_is_named_with_both_readings():
    rows = [_row("ij.plugin.Fake", "PlugIn", "ij.plugin.Something")]
    bad = cc.inventory_provenance(_hierarchy(), rows)
    assert [(d[1], d[2], d[3]) for d in bad] == [
        ("super", "ij.plugin.Something", "java.lang.Object")]


def test_both_columns_of_one_row_can_disagree_and_both_are_reported():
    rows = [_row("vib.Fake_Filter", "PlugIn", "ij.plugin.Something")]
    assert {d[1] for d in cc.inventory_provenance(_hierarchy(), rows)} == {"iface", "super"}


def test_a_row_naming_a_class_the_install_lacks_is_reported_rather_than_skipped():
    """A jar-only oracle's failure mode, made loud. Skipping it is what #200 exists to stop."""
    rows = [_row("nowhere.Missing_Plugin", "PlugIn", "java.lang.Object")]
    bad = cc.inventory_provenance(_hierarchy(), rows)
    assert len(bad) == 1 and bad[0][1] == "klass"
    assert bad[0][2] == "nowhere.Missing_Plugin"


def test_a_class_extending_nothing_compares_as_an_empty_super_cell():
    """`classify` writes `""` where `getSuperclass()` is null, so the rebuilt side has to
    normalise `None` the same way or an interface-backed row reads as a false disagreement.

    Nothing reaches this today — measured, zero empty `super` cells over the committed
    inventory's 821 resolved rows — and a mutation pass named it as the one normalisation
    that could be dropped with the suite green. So it is a guard on a reachable branch
    nothing currently reaches, which is the case a planted fault has to cover rather than a
    count.
    """
    hierarchy = dict(_hierarchy(), **{"ij.plugin.Contract": (None, ())})
    assert cc.iface_of(hierarchy, "ij.plugin.Contract") == "OTHER"
    assert cc.inventory_provenance(
        hierarchy, [_row("ij.plugin.Contract", "OTHER", "")]) == []
    bad = cc.inventory_provenance(
        hierarchy, [_row("ij.plugin.Contract", "OTHER", "java.lang.Object")])
    assert [(d[1], d[2], d[3]) for d in bad] == [("super", "java.lang.Object", "")]


def test_a_class_matching_nothing_reads_as_OTHER_the_way_classify_writes_it():
    """`classify`'s fallback, so a plugin under neither contract compares rather than crashes."""
    hierarchy = dict(_hierarchy(), **{"loose.Thing": ("java.lang.Object", ())})
    assert cc.iface_of(hierarchy, "loose.Thing") == "OTHER"
    assert cc.inventory_provenance(hierarchy, [_row("loose.Thing", "OTHER",
                                                    "java.lang.Object")]) == []


# ------------------------------------------------------------ the clauses, planted one at a time
def _drive(census, tmp_path, monkeypatch, rows, extra_plugins=()):
    """`check` with `--ijpath` at a synthetic install, and the said/complained pair.

    The census half of the tier necessarily says `MISMATCH` here — a synthetic install is not
    `ij-1.54p.jar` — so every assertion below is on the tag of the clause being planted, which
    is `docs/agents/testing-instruments.md`'s rule: assert the tag, never the exit code.
    """
    root = _install(tmp_path, jars=[CONTRACTS],
                    plugins=[dict(_hierarchy()), *list(extra_plugins)])
    _jar(root / "jars" / cc.JAR_NAME, CONTRACTS)
    monkeypatch.setattr(cc, "INVENTORY", str(_inventory(tmp_path, rows)))
    said, complained = [], []
    cc.check(census, ROOT, str(root), out=said.append, err=complained.append)
    return "\n".join(said), "\n".join(complained)


def test_a_planted_iface_cell_takes_the_inventory_clause_red(census, tmp_path, monkeypatch):
    _said, complained = _drive(census, tmp_path, monkeypatch,
                              [_row("vib.Fake_Filter", "PlugIn", "java.lang.Object")])
    assert "INVENTORY:" in complained
    assert "'PlugIn'" in complained and "'PlugInFilter'" in complained
    assert "vib.Fake_Filter" in complained
    assert "ABSENT:" not in complained and "AMBIGUOUS:" not in complained


def test_a_planted_super_cell_takes_the_inventory_clause_red(census, tmp_path, monkeypatch):
    _said, complained = _drive(census, tmp_path, monkeypatch,
                              [_row("ij.plugin.Fake", "PlugIn", "ij.plugin.Wrong")])
    assert "INVENTORY:" in complained
    assert "'ij.plugin.Wrong'" in complained and "'java.lang.Object'" in complained
    assert "ABSENT:" not in complained


def test_a_row_whose_class_no_jar_holds_takes_the_absent_clause_red(census, tmp_path,
                                                                   monkeypatch):
    _said, complained = _drive(census, tmp_path, monkeypatch,
                              [_row("nowhere.Missing_Plugin", "PlugIn", "java.lang.Object")])
    assert "ABSENT:" in complained
    assert "nowhere.Missing_Plugin" in complained
    assert "INVENTORY:" not in complained


def test_a_conflict_that_backs_a_row_takes_the_ambiguous_clause_red(census, tmp_path,
                                                                   monkeypatch):
    """The clause fires on the conflict *reaching a row*, which is the only case where
    `scan_install`'s first-wins choice can reach a committed cell."""
    _said, complained = _drive(
        census, tmp_path, monkeypatch,
        [_row("vib.Fake_Filter", "PlugInFilter", "java.lang.Object")],
        extra_plugins=[{"vib.Fake_Filter": ("java.lang.RuntimeException", ())}])
    assert "AMBIGUOUS:" in complained
    assert "vib.Fake_Filter" in complained


def test_a_conflict_no_row_names_leaves_the_ambiguous_clause_silent(census, tmp_path,
                                                                   monkeypatch):
    """This desktop's four conflicts are all of this kind, so the quiet direction is the
    measured one and a clause that fired on them would be off within a week."""
    _said, complained = _drive(
        census, tmp_path, monkeypatch,
        [_row("ij.plugin.Fake", "PlugIn", "java.lang.Object")],
        extra_plugins=[{"org.apache.regexp.RE": ("java.lang.RuntimeException", ())},
                       {"org.apache.regexp.RE": ("java.lang.Object", ())}])
    assert "AMBIGUOUS:" not in complained


def test_a_correct_synthetic_install_leaves_all_three_new_clauses_silent(census, tmp_path,
                                                                        monkeypatch):
    """The other direction, which is the half a ratchet is useless without."""
    said, complained = _drive(census, tmp_path, monkeypatch, [
        _row("ij.plugin.Fake", "PlugIn", "java.lang.Object"),
        _row("vib.Fake_Filter", "PlugInFilter", "java.lang.Object"),
        _row("ij.plugin.frame.PlugInDialog", "PlugInDialog", "java.awt.Dialog"),
    ])
    for tag in ("INVENTORY:", "ABSENT:", "AMBIGUOUS:"):
        assert tag not in complained, tag
    assert "iface and super are this install's own" in said


def test_the_new_clauses_do_not_run_without_an_install(census):
    """The offline tier is unchanged in cost, which is #200's second acceptance criterion:
    no `--check` without `--ijpath` may grow a jar parse."""
    said, complained = [], []
    assert cc.check(census, ROOT, out=said.append, err=complained.append) == 0
    joined = "\n".join(said)
    assert "this install's own" not in joined
    for tag in ("INVENTORY:", "ABSENT:", "AMBIGUOUS:"):
        assert tag not in "\n".join(complained)


# ---------------------------------------------------------------------------
# #214: the offline tier's `--check` seam, one planted fault per tag
#
# `check_clauses` grades a clause by whether its `bad.append(...)` RUNS while this module
# runs. `bases` and `claims` are arguments rather than the module constants for the reason
# `scijava_index` records: both are figures taken over the committed census, so a
# synthetic hierarchy trips every clause at once and no one of them could be planted
# alone. The install tier stays in `check()` — a clause behind `--ijpath` returns no
# verdict in a checkout with no Fiji (#161).
# ---------------------------------------------------------------------------

def _claim(value=0, of=None, pattern="x", sites=(), says="a pinned claim"):
    return {"value": value, "of": of or (lambda hierarchy: value),
            "pattern": pattern, "says": says, "sites": tuple(sites)}


def test_findings_is_silent_over_the_committed_census(census):
    assert cc.findings(census, ROOT) == []


def test_findings_names_a_vocabulary_that_is_not_the_censuss_own(census):
    bad = cc.findings(census, ROOT, bases=("ij.plugin.NotAType",), claims={})
    assert [b.split(":")[0] for b in bad] == ["VOCABULARY"]
    assert "ij.plugin.NotAType" in bad[0]


def test_findings_names_a_base_order_that_first_match_wins_cannot_use(census):
    """`classify` takes the first `isAssignableFrom` match and stops."""
    bad = cc.findings(census, ROOT, bases=tuple(reversed(cc.INVENTORY_BASES)), claims={})
    assert {b.split(":")[0] for b in bad} == {"ORDER"}
    assert "unreachable" in bad[0]


def test_findings_names_a_claim_the_census_no_longer_holds(census):
    bad = cc.findings(census, ROOT,
                      claims={"roi_subclasses": _claim(value=-1, of=lambda h: 11)})
    assert [b.split(":")[0] for b in bad] == ["MOVED"]
    assert "roi_subclasses is 11 in the census and CLAIMS pins -1" in bad[0]


def test_findings_names_a_site_that_quotes_a_claim_and_is_not_there(census):
    bad = cc.findings(census, ROOT,
                      claims={"x": _claim(sites=("docs/no-such-file.md",))})
    assert [b.split(":")[0] for b in bad] == ["MISSING SITE"]
    assert "docs/no-such-file.md" in bad[0]


def test_findings_names_a_site_that_no_longer_spells_the_claim(census):
    bad = cc.findings(census, ROOT,
                      claims={"x": _claim(pattern="zzz-nothing-spells-this",
                                          sites=("CONTEXT.md",))})
    assert [b.split(":")[0] for b in bad] == ["UNQUOTED"]
    assert "CONTEXT.md" in bad[0]
