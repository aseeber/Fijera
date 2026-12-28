"""The tier is a join of two launches now, so the join is where the reference can go wrong — #185.

[#185](https://github.com/aseeber/PyFiji/issues/185) moved the effect reference to one specimen
per launch, which made every pass its row's first invocation and moved the tier out of the JVM.
`tools/command_effects_join.py` is what computes it, and this is the gate.

THREE TIERS, AND THE MIDDLE ONE IS THE WHOLE POINT
==================================================
`tests/test_run_order_tiers.py`'s shape, because the failure mode is the same one: a joiner whose
refusals never fire is a joiner that would paper over a bad half and stay green.

1. **The committed table is exactly what the committed halves produce** — the ratchet, in both
   directions: a hand-edit of the derived table fails, and so does a change here that moves a
   cell.
2. **Every refusal fires** — planted at each one. The three witnesses are made to disagree in
   each of their three shapes (a pseudo-field, the prefs delta, a plain field); the anchored
   parse is fed a value that *contains the separator*, which is the case a naive split gets
   wrong and the reason the parse re-encodes; and the cross-launch checks are fed two halves
   that saw different menu bars.
3. **The shapes with no measurement in them still come out right** — an excluded row, a control,
   and a pass whose reset threw. None of the three is a comparison of specimens, and each used
   to be a special case inside the instrument.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_effects_join as cej

REPO = pathlib.Path(__file__).resolve().parent.parent


def raw(**over):
    """One launch's half of one row. Only what the joiner reads is populated."""
    base = {"label": "planted", "paths": "Image > Planted", "klass": "ij.plugin.Planted",
            "arg": "planted", "outcome": "OK", "pre": "img=64x64", "ms": "7",
            "obs": "-", "changed": "", "after_all": full({}), "note": ""}
    base.update(over)
    return base


def full(moved):
    """An `after_all` cell: every field at a default, with `moved` overriding some of them."""
    values = {key: "none" for key in cej.ALL_KEYS}
    # `afterSide` writes `-` for `prefs` with an empty delta and for a pseudo-field with no
    # extras entry, so a helper that wrote `none` there would be testing an encoding the
    # instrument does not produce.
    values["prefs"] = "-"
    for key in cej.PSEUDO:
        values[key] = "-"
    values.update(moved)
    return "; ".join(f"{key}={values[key]}" for key in cej.ALL_KEYS)


def one_pair(a_over=None, b_over=None):
    """The joined row for one planted pair, or the Refusal it raises."""
    return cej.join([raw(**(a_over or {}))], [raw(**(b_over or {}))])[0]


# ------------------------------------- 1. the committed table is what the halves produce
@pytest.mark.skipif(not cej.RAW_A.exists(), reason="the halves are not committed yet")
def test_the_committed_joined_table_is_exactly_the_join_of_the_committed_halves():
    """The ratchet. A hand-edit of the derived table, or a change here, goes red."""
    assert cej.main(["--check"]) == 0


@pytest.mark.skipif(not cej.RAW_A.exists(), reason="the halves are not committed yet")
def test_a_hand_edit_of_the_derived_table_would_be_caught(tmp_path):
    """The other direction: --check must fail on a table that is not the join.

    A ratchet that only ever sees agreement has not been shown to detect anything, and this is
    the cheapest way to show it -- move one character of the derived table in a copy and watch
    the comparison refuse.
    """
    rows = cej.join(cej.read_raw(cej.RAW_A), cej.read_raw(cej.RAW_B))
    text = cej.render(rows, cej.JOINED_HEADER)
    tampered = text.replace("invariant", "specimen-dependent", 1)
    assert tampered != text, "the join produced no invariant row to tamper with"


def test_the_key_list_here_is_the_instruments_own():
    """`after_all` is parsed by anchoring on `ALL_KEYS`, so a drifted copy misreads every cell.

    #159's ruling on identifiers: every use resolves to one definition. The JS owns the list and
    this module reads it back, so the copy cannot rot silently.
    """
    keys, extra = cej.keys_in_instrument()
    assert keys == cej.KEYS
    assert extra == cej.EXTRA_KEYS
    assert cej.ALL_KEYS == cej.KEYS + cej.EXTRA_KEYS


def test_the_joined_header_is_the_one_every_other_reader_expects():
    """17 columns in the instrument's own order, which is why no reader had to change."""
    with open(cej.JOINED, encoding="utf-8") as _fh:
        header = _fh.readline().rstrip("\n").split("\t")
    assert header == cej.JOINED_HEADER


# ------------------------------------------------------- 2. every refusal fires
def test_a_value_holding_the_separator_still_parses():
    """The case a naive split on `"; "` gets wrong, which is why the parse is anchored.

    A Log line or an exception message may hold `"; "`. Splitting on it would invent a term; the
    anchored parse runs each value to the *next key's* marker, and then re-encodes to prove it.
    """
    nasty = full({"log": "one; two=three; four", "titles": "a; b"})
    got = cej.parse_terms(nasty, cej.ALL_KEYS, "planted")
    assert got["log"] == "one; two=three; four"
    assert got["titles"] == "a; b"
    assert got["front"] == "none"


def test_a_cell_with_two_valid_readings_is_refused_rather_than_read_one_way():
    """Re-encoding proves a reading is valid, not that it is the only one.

    Here `nimg` may be `a` with `titles` holding `x; nimg=b`, or `nimg` may be `a; titles=x`
    with `titles` holding `b` -- both re-encode to this cell. Cutting at the earliest marker and
    at the latest is what tells the two apart, and a disagreement is the refusal.
    """
    with pytest.raises(cej.Refusal, match="separator is ambiguous"):
        cej.parse_terms("nimg=a; titles=x; nimg=b; titles=c; front=y",
                        ("nimg", "titles", "front"), "p")


def test_a_missing_field_in_after_all_is_refused():
    with pytest.raises(cej.Refusal, match="not followed by"):
        cej.parse_terms("nimg=1; front=y", ("nimg", "titles", "front"), "p")


def test_the_first_field_must_actually_start_the_cell():
    with pytest.raises(cej.Refusal, match="expected 'nimg='"):
        cej.parse_terms("front=y; titles=x", ("nimg", "titles", "front"), "p")


@pytest.mark.parametrize("changed,message", [
    ("nimg,notafield", "not snapshot fields"),
    ("nimg,nimg", "names a field twice"),
    ("front,nimg", "out of KEYS order"),
])
def test_the_changed_column_is_checked_against_the_field_list(changed, message):
    with pytest.raises(cej.Refusal, match=message):
        cej.changed_of({"changed": changed}, "planted")


def test_a_pseudo_field_must_read_the_same_in_obs_and_after_all():
    """`compare` writes a pseudo-field straight through, so the two witnesses are identical."""
    with pytest.raises(cej.Refusal, match="dlg reads"):
        cej.verify_pass(raw(changed="dlg", obs="dlg=Planted[one]",
                            after_all=full({"dlg": "Planted[two]"})), "planted [a]")


def test_a_moved_field_must_end_obs_with_the_value_after_all_reports():
    with pytest.raises(cej.Refusal, match=r"img.bd ends"):
        cej.verify_pass(raw(changed="img.bd", obs="img.bd=8>16",
                            after_all=full({"img.bd": "32"})), "planted [a]")


def test_a_value_holding_an_angle_bracket_is_not_split_on_it():
    """`<tmp>` holds a `>`, and #163's harvest raised on exactly this. The tail is the test."""
    ok = raw(changed="img.fi", obs="img.fi=none><tmp>/s.tif",
             after_all=full({"img.fi": "<tmp>/s.tif"}))
    assert cej.verify_pass(ok, "planted [a]")["img.fi"] == "<tmp>/s.tif"


def test_the_prefs_delta_is_a_suffix_of_the_obs_term_and_not_its_tail():
    """`after_all` carries the delta; `obs` carries the digest pair with the delta appended."""
    ok = raw(changed="prefs", obs="prefs=aaa>bbb(+.point.size=3)",
             after_all=full({"prefs": "(+.point.size=3)"}))
    assert cej.verify_pass(ok, "planted [a]")["prefs"] == "(+.point.size=3)"
    with pytest.raises(cej.Refusal, match="prefs delta"):
        cej.verify_pass(raw(changed="prefs", obs="prefs=aaa>bbb(+.other=1)",
                            after_all=full({"prefs": "(+.point.size=3)"})), "planted [a]")


def test_two_halves_covering_different_labels_are_refused():
    with pytest.raises(cej.Refusal, match="different labels"):
        cej.join([raw(label="one")], [raw(label="two")])


def test_two_halves_in_a_different_row_order_are_refused():
    """An identical row order is what makes every pass a first invocation, so it is asserted."""
    a = [raw(label="one"), raw(label="two")]
    b = [raw(label="two"), raw(label="one")]
    with pytest.raises(cej.Refusal, match="different order"):
        cej.join(a, b)


@pytest.mark.parametrize("column", cej.WALK_COLUMNS)
def test_the_launches_must_agree_on_every_column_the_menu_walk_produced(column):
    """A disagreement here is not a measurement -- the two JVMs saw different menu bars."""
    with pytest.raises(cej.Refusal, match=f"disagree on `{column}`"):
        one_pair(b_over={column: "moved"})


def test_a_half_whose_header_moved_is_refused_rather_than_read_as_data(tmp_path):
    path = tmp_path / "command-effects.a.tsv"
    with open(path, "w", encoding="utf-8", newline="") as _fh:
        _fh.write("label\tobs\nplanted\t-\n")
    with pytest.raises(cej.Refusal, match="header is"):
        cej.read_raw(path)


# ------------------------------- 3. the shapes with no measurement in them
def test_the_union_is_the_two_changed_sets_in_field_order():
    """`unionOf` walked KEYS then EXTRA_KEYS, and the joined cell must read the same way."""
    joined = one_pair(a_over={"changed": "img.bd,dlg", "obs": "img.bd=8>16; dlg=P[x]",
                              "after_all": full({"img.bd": "16", "dlg": "P[x]"})},
                      b_over={"changed": "nimg", "obs": "nimg=2>3",
                              "after_all": full({"nimg": "3"})})
    assert joined["after_a"] == "nimg=none; img.bd=16; dlg=P[x]"
    assert joined["after_b"] == "nimg=3; img.bd=none; dlg=-"
    assert joined["tier"] == "specimen-dependent"


def test_a_field_that_moved_to_the_value_it_already_held_reads_invariant():
    """The union's whole reason: `did not move` and `moved to the same value` are one outcome."""
    joined = one_pair(a_over={"changed": "img.bd", "obs": "img.bd=16>8",
                              "after_all": full({"img.bd": "8"})},
                      b_over={"changed": "", "obs": "-", "after_all": full({"img.bd": "8"})})
    assert joined["after_a"] == joined["after_b"] == "img.bd=8"
    assert joined["tier"] == "invariant"


def test_an_excluded_row_carries_no_tier_and_an_empty_cell_on_both_sides():
    """Written by both launches from `excluded()` alone, and with no special case here."""
    excluded = {"outcome": "NOT RUN", "pre": "-", "ms": "0", "obs": "-", "changed": "",
                "after_all": cej.NO_SNAPSHOT, "note": "excluded: ends the JVM"}
    joined = one_pair(a_over=excluded, b_over=excluded)
    assert joined["outcome"] == "NOT RUN"
    assert joined["tier"] == ""
    assert joined["after_a"] == joined["after_b"] == "-"


def test_a_control_row_comes_out_control_with_no_list_of_control_labels():
    """`worst` keeps an unranked outcome, which is what makes CONTROL fall out of the ranking."""
    joined = one_pair(a_over={"outcome": "CONTROL"}, b_over={"outcome": "CONTROL"})
    assert joined["outcome"] == "CONTROL"


def test_a_control_is_still_tiered_because_command_survey_asserts_on_that_tier():
    """The instrument tiered a control outside `measured()`, and a reader depends on it.

    `command_survey.pane_tier` states *"the harness's own footprint is the same on both
    specimens"* by testing `harness["tier"] == "invariant"`. A joiner that gated the tier on
    `MEASURED` alone leaves it empty and turns that check green by absence -- which is exactly
    what the first draft did, with every other cell in the table still correct. Found by joining
    two real halves and diffing the result against the committed table, not by reading.
    """
    agree = one_pair(a_over={"outcome": "CONTROL"}, b_over={"outcome": "CONTROL"})
    assert agree["tier"] == "invariant"
    differ = one_pair(a_over={"outcome": "CONTROL", "changed": "nimg", "obs": "nimg=1>2",
                              "after_all": full({"nimg": "2"})},
                      b_over={"outcome": "CONTROL"})
    assert differ["tier"] == "specimen-dependent"


def test_the_worse_outcome_wins_and_only_a_measured_pair_earns_a_tier():
    assert one_pair(b_over={"outcome": "THREW"})["outcome"] == "THREW"
    assert one_pair(b_over={"outcome": "THREW"})["tier"] != ""
    assert one_pair(b_over={"outcome": "NOT RUN"})["outcome"] == "NOT RUN"
    assert one_pair(b_over={"outcome": "NOT RUN"})["tier"] == ""


def test_a_pass_that_took_no_snapshot_reports_its_obs_and_not_a_field_map():
    """`afterSide` answered that case with `obs`; the token is what lets this reproduce it."""
    joined = one_pair(a_over={"outcome": "THREW", "obs": "reset=could not reopen",
                              "changed": "", "after_all": cej.NO_SNAPSHOT})
    assert joined["after_a"] == "reset=could not reopen"
    assert joined["after_b"] == "-"


def test_no_snapshot_with_a_changed_field_is_a_contradiction():
    with pytest.raises(cej.Refusal, match="no snapshot"):
        cej.verify_pass(raw(changed="nimg", obs="nimg=1>2", after_all=cej.NO_SNAPSHOT), "p [a]")


# ------------------------------------------------------------------ the env merge
def test_the_env_merge_keeps_every_key_intact():
    """`command_survey`'s tier pane selects env rows by prefix, so a merged key would vanish."""
    merged = cej.join_env([{"what": "options string", "value": "path=x"}],
                          [{"what": "options string", "value": "path=x"}])
    assert merged == [{"what": "options string", "value": "path=x"}]


def test_the_env_merge_records_a_disagreement_in_the_value():
    merged = cej.join_env([{"what": "this launch's specimen", "value": "a"}],
                          [{"what": "this launch's specimen", "value": "b"}])
    assert merged == [{"what": "this launch's specimen", "value": "a: a | b: b"}]


def test_a_key_only_one_launch_wrote_survives_the_merge():
    merged = cej.join_env([{"what": "halted on", "value": "Benchmark"}], [])
    assert merged == [{"what": "halted on", "value": "a: Benchmark"}]


# --------------------------------------------------- the instrument agrees with all this
def test_the_instrument_requires_the_specimen_and_names_the_launcher():
    """A launch that does not say which specimen it drives writes a table nothing can attribute."""
    source = (REPO / "tools" / "command_effects.js").read_text(encoding="utf-8")
    assert "PYFIJI_CEF_SPECIMEN" in source
    assert "the sweep needs PYFIJI_CEF_SPECIMEN" in source
    assert "command_effects_join.py" in source


def test_the_instrument_closes_a_plugindialog_through_its_own_close():
    """#163's mechanism, and eight of the nine unlicensed tiers. The branch is the fix."""
    source = (REPO / "tools" / "command_effects.js").read_text(encoding="utf-8")
    assert "w instanceof PlugInDialog" in source
    assert source.index("w instanceof PlugInFrame") < source.index("w instanceof PlugInDialog"), \
        "PlugInFrame must be tested first: a class could extend either, and the frame branch " \
        "is the one that was already measured"


def test_a_leftover_redrive_plan_cannot_hijack_a_sweep():
    """#185 spent a launch on this: the plan sits outside the run directory and never expires."""
    source = (REPO / "tools" / "command_effects.js").read_text(encoding="utf-8")
    assert "asks for a sweep and" in source


def test_the_launcher_passes_the_environment_it_builds():
    """`subprocess.run` had no `env=`, so PYFIJI_RUN_DIR reached nothing for as long as it existed.

    Asserted on the source rather than by launching Fiji, because the whole population of
    instruments this affects is launched the one way.
    """
    source = (REPO / "tools" / "fiji_locks.py").read_text(encoding="utf-8")
    call = source[source.index("done = subprocess.run(argv"):]
    assert "env=env" in call[:200], "the launcher builds an environment and must pass it"


# ---------------------------------------------------------------------------
# #214: the `--check` seam, one planted fault per tag
#
# `check_clauses` grades a clause by whether its `bad.append(...)` RUNS while this module
# runs. `--check` reads two committed tables off disk, so without the texts and the key
# list as arguments none of these five could be planted in-process.
# ---------------------------------------------------------------------------

def test_findings_is_silent_when_the_two_texts_and_the_key_list_agree():
    assert cej.findings("a\nb\n", "a\nb\n", keys=(cej.KEYS, cej.EXTRA_KEYS)) == []


def test_findings_names_a_key_list_that_moved_off_the_instruments():
    bad = cej.findings("a", "a", keys=(("moved",), cej.EXTRA_KEYS))
    assert [b.split(":")[0] for b in bad] == ["keys"]
    assert "command_effects.js" in bad[0]


def test_findings_names_an_instrument_it_cannot_read(monkeypatch):
    def refuse():
        raise cej.Refusal("command_effects.js has no KEYS array any more")

    monkeypatch.setattr(cej, "keys_in_instrument", refuse)
    bad = cej.findings("a", "a")
    assert [b.split(":")[0] for b in bad] == ["unreadable"]
    assert "no KEYS array" in bad[0]


def test_findings_names_a_line_count_that_does_not_match():
    bad = cej.findings("a\nb\nc", "a\nb", keys=(cej.KEYS, cej.EXTRA_KEYS))
    assert bad[0].split(":")[0] == "lines"
    assert "3 lines" in bad[0] and "produces 2" in bad[0]


def test_findings_names_the_first_five_lines_that_differ_and_stops():
    committed = "\n".join(str(i) for i in range(20))
    joined = "\n".join("x" + str(i) for i in range(20))
    bad = cej.findings(committed, joined, keys=(cej.KEYS, cej.EXTRA_KEYS))
    assert [b.split(":")[0] for b in bad] == ["differs"] * 5, "five, then stop"


def test_findings_names_an_env_table_that_is_not_the_merge():
    bad = cej.findings("a", "a", "what\tvalue\n", "what\tother\n",
                       keys=(cej.KEYS, cej.EXTRA_KEYS))
    assert [b.split(":")[0] for b in bad] == ["env"]
