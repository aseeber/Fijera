"""The clipboard ruling, held to being a derivation -- #211.

`tools/clipboard_fidelity.py` rules that PyFiji's system clipboard is **eager**. A ruling is the
one thing a ratchet cannot check, so what this module holds is everything the ruling is made of:

THE ARGUMENT IS A COUNT, NOT A PREFERENCE
=========================================
The ticket framed eager against faithful as *what a user wants* against *what ij1 does*. The
ruling's answer is that ij1 publishes to the system clipboard from nine sites and seven of them
are eager, and that exactly one of its 469 classes implements `Transferable`. Both halves are
asserted here by value, and the second is asserted off the **committed** class census rather than
off the gitignored source tree, so it survives a checkout with no ij1 sources.

THE QT MEASUREMENT IS THE CHEAPEST PREMISE AND THE EASIEST TO FAKE
==================================================================
`test_the_toolkit_is_eager_and_the_source_moved_underneath_it` asserts three digests, and the
third of them -- the *source* digest, after the overwrite -- is what makes the other two a
measurement. Without it `read_back == set` is true of a probe that never mutated anything.

THE ERROR BRANCH IS REACHABLE AND THE TICKET SAID IT WAS NOT
============================================================
`test_a_payload_can_offer_the_image_format_without_decoding` is the measurement that keeps
`Clipboard.java:121-124` transcribed. The ticket's second checkbox assumed eagerness made it
unreachable; a `QMimeData` carrying bytes that are not an image answers `hasImage()` true, so it
is not, and the ruling transcribes the branch instead of refusing it.

WHY SOME TESTS ALSO POINT THE ASSET AT THE DERIVATION
=====================================================
`docs/wayfinder/clipboard-fidelity.tsv` is the derivation, so a planted fault moves the table too
and the `asset` clause fires beside the clause under test. `asset_follows` keeps it quiet without
silencing it -- `test_the_asset_is_the_derivation` holds it on its own.
"""
from __future__ import annotations

import ast
import copy
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import clipboard_fidelity as cf
import empty_cells
import sampled_cells
import unreset_channel

#: The figures the ruling, the resolution comment and `CONTEXT.md` all quote. Spelled here as
#: well as in `PINS`, because a ratchet the suite cannot see is a ratchet the suite does not hold.
ROWS = 6
CROSSES = 2
SET_CONTENTS = 9
EAGER_SITES = 7
LAZY_SITES = 2

#: The row the whole ruling is about, and the one it does not touch beside it.
WRITER = "Copy to System"
READER = "System Clipboard"


#: Two read-only scans were repeated by every fault-planting test and nothing else: `_read` (the
#: committed tables behind `rows()`, `build()` and `transferable_classes()`) and
#: `set_contents_sites` (a read of every `.java` under the pinned ij1 tree -- 69 calls, ~25 000
#: file reads). A test plants a fault by replacing `RULINGS`, `PINS`, `rows`, `committed`,
#: `set_contents_sites` and the like, or by pointing `TREE` somewhere that is not there -- never by
#: editing the files -- so `_read` is memoised on a file's path, mtime and size, and the tree scan
#: only while `TREE` and the pattern it matches with are still the original objects. Any
#: argument, a patched input or a patched scan bypasses the memo, and a hit is always a copy, which
#: also makes `built` cheap: `build()` over a memoised `_read` is a copy of six small rows.
_ORIGINAL_READ = cf._read
_ORIGINAL_SITES = cf.set_contents_sites
_SITE_INPUTS = ("TREE", "_SET_CONTENTS")
_ORIGINAL_SITE_INPUTS = tuple(getattr(cf, name) for name in _SITE_INPUTS)


def _memoised_read():
    cache: dict[tuple, list] = {}

    def read(path):
        stat = pathlib.Path(path).stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size)
        if key not in cache:
            cache[key] = _ORIGINAL_READ(path)
        return copy.deepcopy(cache[key])

    return read


def _memoised_sites():
    cache: list = []

    def sites(*args, **kwargs):
        pristine = all(getattr(cf, n) is o
                       for n, o in zip(_SITE_INPUTS, _ORIGINAL_SITE_INPUTS, strict=True))
        if args or kwargs or not pristine:
            return _ORIGINAL_SITES(*args, **kwargs)
        if not cache:
            cache.append(_ORIGINAL_SITES())
        return copy.deepcopy(cache[0])

    return sites


@pytest.fixture(scope="module", autouse=True)
def _memoised_scans():
    """Read the committed tables and ij1's `.java` tree once per module, not once per planted fault."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cf, "_read", _memoised_read())
        mp.setattr(cf, "set_contents_sites", _memoised_sites())
        yield


@pytest.fixture()
def built():
    return cf.build()


@pytest.fixture()
def asset_follows(monkeypatch):
    """Point `committed()` at the derivation, so only the clause under test can fire."""
    monkeypatch.setattr(cf, "committed", lambda: cf.render(cf.build()))


def tags(rows=None):
    return {f.split(":", 1)[0] for f in cf.findings(rows)}


def pins(**moved):
    return {**cf.PINS, **moved}


# ------------------------------------------------------------------- the ruling stands as read

def test_the_ruling_is_green_over_the_whole_class(built):
    assert cf.findings(built) == []
    assert len(built) == ROWS
    assert {r["arg"] for r in built} == set(cf.RULINGS)
    # `RULINGS` is keyed on `arg`, so `arg` has to be a key over these six rows -- asserted
    # rather than assumed, which is `join_keys`' question asked of an authored dict.
    assert len({r["arg"] for r in built}) == len(built)


def test_two_of_the_six_rows_cross_the_door_and_the_ruling_is_about_one_of_them(built):
    assert cf.crossing() == ["scopy", "showsys"]
    assert len(cf.crossing()) == CROSSES
    eager = [r for r in built if r["pyfiji"] == "eager write"]
    assert [r["label"] for r in eager] == [WRITER]
    assert eager[0]["reaches"] == "yes"


def test_the_four_rows_that_stay_in_the_process_carry_no_divergence(built):
    inside = [r for r in built if r["pyfiji"] == "internal clipboard"]
    assert len(inside) == ROWS - CROSSES
    assert {r["reaches"] for r in inside} == {"no"}
    assert {r["diverges"] for r in inside} == {"-"}


def test_the_committed_pins_are_what_the_derivation_says():
    assert cf.counts() == cf.PINS


def test_every_behaviour_and_every_divergence_is_claimed_by_a_row(built):
    assert {r["pyfiji"] for r in built} == set(cf.BEHAVIOURS)
    carried = {t for r in built for t in r["diverges"].split(",") if t != "-"}
    assert carried == set(cf.DIVERGENCES)


# --------------------------------------------------- the argument, which is a count and not a taste

def test_ij1_publishes_eagerly_from_seven_of_its_nine_setcontents_sites():
    sites = cf.set_contents_sites()
    assert len(sites) == SET_CONTENTS
    assert sum(1 for s in sites if s[3]) == EAGER_SITES
    assert cf.TREE_PINS == {"set_contents_sites": SET_CONTENTS,
                            "publishes_self": LAZY_SITES, "eager_sites": EAGER_SITES}


def test_both_lazy_sites_are_this_one_class_and_they_are_the_two_copytosystems():
    lazy = cf.publishes_self()
    assert len(lazy) == LAZY_SITES
    assert {rel for rel, _ in lazy} == {"ij/plugin/Clipboard.java"}
    assert sorted(number for _, number in lazy) == [47, 106]


def test_the_seven_eager_sites_all_publish_a_stringselection():
    for rel, number, published, eager in cf.set_contents_sites():
        if eager:
            assert published in ("contents", "ss", "cont"), f"{rel}:{number}"


def test_exactly_one_ij1_class_implements_transferable_and_it_is_this_one():
    assert cf.transferable_classes() == [cf.KLASS]
    assert cf.class_count() == cf.PINS["classes"]


def test_the_sole_transferable_reading_comes_off_a_committed_table():
    """The half of the argument that survives a checkout with no ij1 source tree."""
    assert cf.CLASSES.exists()
    assert cf.CLASSES.is_relative_to(cf.WAYFINDER)


def test_clipboard_run_branches_on_exactly_the_six_args_the_rows_send():
    assert sorted(set(cf.arms())) == sorted(cf.RULINGS)
    assert set(cf.arms()) == {r["arg"] for r in cf.rows()}


# --------------------------------------------------------------------- the toolkit, measured live

def test_the_toolkit_is_eager_and_the_source_moved_underneath_it():
    got = cf.toolkit_eager()
    assert got == cf.EAGER
    assert got["read_back"] == got["set"], "QMimeData did not take a value copy"
    assert got["source"] != got["set"], "the probe never mutated the source, so it proved nothing"


def test_a_payload_can_offer_the_image_format_without_decoding():
    """`Clipboard.java:117-124`'s shape in Qt's vocabulary: supported, and no image."""
    got = cf.toolkit_null_route()
    assert got == cf.NULL_ROUTE
    assert got["has_image"] is True
    assert got["type"] != "QImage"


def test_neither_toolkit_measurement_touches_the_system_clipboard():
    """Asked of the CALLS rather than of the text, so the prose above them may name what they
    do not do -- #156 refused a harness that writes the operator's clipboard and the reason is
    worth writing down beside the code that honours it."""
    tree = ast.parse(cf.HERE.joinpath("clipboard_fidelity.py").read_text(encoding="utf-8"))
    named = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("toolkit_"):
            for call in ast.walk(node):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
                    named.add(call.func.attr)
                elif isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                    named.add(call.func.id)
    assert named, "the walk found no calls at all, so it is asserting nothing"
    assert "clipboard" not in named
    assert "QGuiApplication" not in named


def test_the_error_branch_and_ij1s_own_sentence_are_both_still_there():
    has_test, has_message = cf.error_branch()
    assert has_test and has_message
    assert cf.ERROR_MESSAGE == "Unable to convert image on system clipboard"


# ------------------------------------------------- what the reference measured, reused not redone

def test_launch_b_started_holding_what_launch_a_published():
    assert cf.carry_is_the_previous_launch()
    assert unreset_channel.CARRY["b"].endswith(unreset_channel.CROP["a"])


def test_every_door_row_the_reused_derivation_names_is_a_row_of_this_class():
    """#227's rule: a reused derivation owes a check against the population it is pointed at."""
    assert set(cf.door_rows()) <= {r["label"] for r in cf.rows()}
    assert cf.door_rows() == [WRITER]


def test_the_second_of_ij1s_two_answers_is_measured_in_the_hundreds():
    assert cf.owned_readings() == sum(unreset_channel.OWNED.values())
    assert cf.owned_readings() > 0


def test_one_of_the_four_rows_carrying_the_key_is_this_classs():
    assert len(cf.sysclip_rows()) == cf.PINS["sysclip_rows"]
    ours = [lab for lab in cf.sysclip_rows() if lab in {r["label"] for r in cf.rows()}]
    assert ours == [WRITER]


# ------------------------------------------------------- the ruling agrees with the rulings beside it

def test_the_writers_discharge_is_the_one_188_already_ruled():
    """The ticket said neither cell is an assertion target; #188 says this one's after-value is."""
    discharge, _ = sampled_cells.RULINGS[WRITER]
    assert discharge == "the after-value"
    assert "the after-value" in dict(cf.RULINGS)["scopy"][2]


def test_the_readers_cell_is_not_an_assertion_target_and_the_ruling_says_so():
    assert "not a target" in dict(cf.RULINGS)["showsys"][2]
    assert READER not in sampled_cells.RULINGS


def test_copy_and_paste_are_identity_arms_in_the_empty_cell_ruling():
    filed = {r["label"]: r for r in empty_cells.load() if r["klass"] == cf.KLASS}
    assert sorted(filed) == ["Copy", "Paste"]
    assert {r["kind"] for r in filed.values()} == {"identity arm"}
    for arg in ("copy", "paste"):
        assert "identity arm" in dict(cf.RULINGS)[arg][2]


# ------------------------------------------------------------------------- one test per clause

def test_a_row_with_no_ruling_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "RULINGS", {k: v for k, v in cf.RULINGS.items() if k != "show"})
    assert tags() == {"unruled"}


def test_a_behaviour_outside_the_vocabulary_is_a_finding(monkeypatch, asset_follows):
    bent = dict(cf.RULINGS)
    bent["show"] = ("whatever feels right", (), "prose")
    monkeypatch.setattr(cf, "RULINGS", bent)
    assert tags() == {"vocabulary"}


def test_a_behaviour_with_no_prose_saying_what_to_assert_is_a_finding(monkeypatch, asset_follows):
    bent = dict(cf.RULINGS)
    bent["show"] = ("internal clipboard", (), "")
    monkeypatch.setattr(cf, "RULINGS", bent)
    assert tags() == {"asserts"}


def test_a_divergence_tag_nothing_defines_is_a_finding(monkeypatch, asset_follows):
    bent = dict(cf.RULINGS)
    bent["scopy"] = ("eager write", ("render-once", "roi-at-copy", "moon-phase"),
                     bent["scopy"][2])
    monkeypatch.setattr(cf, "RULINGS", bent)
    assert tags() == {"tag"}


def test_a_ruling_for_an_arg_no_row_sends_is_a_finding(monkeypatch, asset_follows):
    bent = dict(cf.RULINGS)
    bent["spaste"] = ("internal clipboard", (), "prose")
    monkeypatch.setattr(cf, "RULINGS", bent)
    assert tags() == {"spare"}


def test_a_behaviour_no_row_claims_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "BEHAVIOURS", (*cf.BEHAVIOURS, "lazy but ROI-frozen"))
    assert tags() == {"dead"}


def test_a_divergence_no_row_carries_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "DIVERGENCES", {**cf.DIVERGENCES, "moon-phase": "nothing does this"})
    assert tags() == {"dead"}


def test_a_second_transferable_implementor_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "transferable_classes", lambda: [cf.KLASS, "ij.gui.PlotWindow"])
    monkeypatch.setattr(cf, "PINS", pins(transferable_classes=2))
    assert tags() == {"sole"}


def test_the_ruling_losing_its_subject_is_a_finding(monkeypatch, asset_follows):
    """No row both across the door and eager -- the ruling would be about nothing."""
    bent = [{**r, "reaches": "no"} if r["arg"] == "scopy" else r for r in cf.rows()]
    monkeypatch.setattr(cf, "rows", lambda: bent)
    monkeypatch.setattr(cf, "PINS", pins(reaches=1))
    assert tags() == {"write"}


def test_launch_b_no_longer_carrying_launch_as_bytes_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "carry_is_the_previous_launch", lambda: False)
    assert tags() == {"published"}


def test_a_door_row_that_is_not_this_classs_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "door_rows", lambda: ["Home"])
    assert tags() == {"population"}


def test_no_owned_readings_left_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "owned_readings", lambda: 0)
    assert tags() == {"owned"}


def test_a_moved_count_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "PINS", pins(rows=ROWS + 1))
    assert tags() == {"pin"}


def test_a_toolkit_that_stopped_taking_a_value_copy_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "toolkit_eager",
                        lambda: {"set": "aaaaaaaa", "source": "bbbbbbbb", "read_back": "bbbbbbbb"})
    assert tags() == {"eager"}


def test_a_payload_that_can_no_longer_lie_about_its_format_is_a_finding(
        monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "toolkit_null_route", lambda: {"has_image": False, "type": "NoneType"})
    assert tags() == {"route"}


def test_a_seventh_arm_in_clipboard_run_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "arms", lambda: [*sorted(cf.RULINGS), "sparkle"])
    assert tags() == {"arms"}


def test_a_moved_setcontents_split_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "set_contents_sites",
                        lambda: [("ij/x.java", n, "contents", True) for n in range(8)])
    assert tags() == {"sites"}


def test_a_lazy_publish_outside_this_class_is_a_finding(monkeypatch, asset_follows):
    moved = ([("ij/x.java", n, "contents", True) for n in range(EAGER_SITES)]
             + [("ij/gui/PlotWindow.java", n, "self", False) for n in range(LAZY_SITES)])
    monkeypatch.setattr(cf, "set_contents_sites", lambda: moved)
    assert tags() == {"lazy"}


def test_the_null_test_going_out_of_ij1_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "error_branch", lambda: (False, True))
    assert tags() == {"branch"}


def test_ij1_rewording_its_own_sentence_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(cf, "error_branch", lambda: (True, False))
    assert tags() == {"message"}


def test_a_missing_asset_is_a_finding(monkeypatch):
    monkeypatch.setattr(cf, "committed", lambda: "")
    assert tags() == {"asset"}


def test_the_asset_is_the_derivation():
    assert cf.committed() == cf.render(cf.build())
    assert cf.ASSET.exists()


# ------------------------------------------------------------------------------- the lenses

def test_the_report_names_the_ruling_and_the_count_it_rests_on():
    text = cf.report()
    assert "EAGER" in text
    assert f"{SET_CONTENTS} sites and {EAGER_SITES} of them are eager" in text
    assert f"{cf.KLASS} is 1 of" in text


def test_the_toolkit_lens_prints_both_halves_and_says_it_touched_nothing():
    text = cf.toolkit_text()
    assert cf.EAGER["read_back"] in text
    assert "Neither half reads or writes the system clipboard." in text


def test_the_sites_lens_names_the_two_that_are_not_eager():
    text = cf.sites_text()
    assert text.count("NO -- the plugin itself") == LAZY_SITES
    assert "ij/plugin/Clipboard.java:106" in text


def test_a_bare_check_is_green():
    assert cf.main(["--check"]) == 0


def test_a_checkout_with_no_ij1_source_declines_rather_than_going_red(monkeypatch, capsys):
    """The three source derivations are an omission a reader can undo, not a failure (#228)."""
    monkeypatch.setattr(cf, "TREE", cf.ROOT / "build" / "no-such-tree")
    assert cf.main(["--check"]) == 0
    printed = capsys.readouterr().out
    assert "DECLINED premises:" in printed
    assert "unpack build/ij1src" in printed
    assert "NOTE no pinned tree" in printed
    assert [f for f in cf.findings() if not f.startswith("NOTE")] == []


def test_the_declined_tag_is_a_literal_the_sweep_can_read():
    """`check_sweep`'s `unprintable:` clause reads the SOURCE, so an f-string hides the tag."""
    source = cf.HERE.joinpath("clipboard_fidelity.py").read_text(encoding="utf-8")
    for entry in cf.DECLINES:
        tag = entry.split(":", 1)[0]
        assert f"DECLINED {tag}" in source
        assert entry.split(":", 1)[1].strip(), f"{tag} declares no restorer"
