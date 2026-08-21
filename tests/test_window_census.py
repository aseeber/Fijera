"""A window ij1 did not open: the term, its four filters, and the ordering key it refuses.

[#172](https://github.com/aseeber/PyFiji/issues/172). `tools/window_census.js` is the instrument
and its header owns the ruling; `tools/window_census.py --check` holds the two committed tables to
it. This module is the part a `--check` cannot be: it plants the ways the ruling could rot.

FOUR TIERS
==========
1. **The ruling holds.** One call to `window_census.findings()`, which is every claim the tables
   are supposed to carry, and it must come back empty.
2. **The two corrections to the ticket's own spelling are in the instrument's live code**, not
   only in its prose: the filter is `isShowing()` and not a carried `isVisible`, and the exclusion
   is `WindowManager` membership and identity against `IJ.getInstance()` and not an `ij.` prefix
   on a class name. A prose-only correction is one edit from being undone by somebody reading the
   ticket instead of the instrument.
3. **The refusal is falsifiable, and this is the tier that matters most.** `Show All` and
   `Main Window [enter]` are in the tables *to be refused*: their whole effect is a
   `Window.toFront()` and no in-JVM accessor reports the result. `docs/agents/measuring.md`'s #170
   section is the rule being applied — an absence, once measured, becomes a licence to stop
   looking, so it needs a check that fails when its own method stops working. So the focus columns
   are asserted to exist, to be non-trivial, and to be equal.
4. **The tree carries no double-encoded text, and the detector is proved on a plant.** #172 swept
   every tracked file and found 4 sites over 2 files, both of them one generator and its output.
   Zero is now a standing claim, and a sweep that asserts an absence owes a demonstration that it
   can still see one.
"""
from __future__ import annotations

import io
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import window_census as wc                                        # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "window_census.js"

#: The damage `docs/agents/issue-tracker.md` names: a UTF-8 em dash decoded as windows-1252 and
#: re-encoded. **Spelled by codepoint and never as characters**, because a test about a defect must
#: not contain the defect -- it would be its own finding, and the sweep below would fail on this
#: file. Same rule as that document's, and the first draft of this line broke it: the literal was
#: typed out, and the sweep passed anyway because the file was not yet tracked.
DAMAGE = "\u00e2\u20ac\u201d"


# ------------------------------------------------------------------ tier 1: the ruling holds
def test_the_committed_tables_say_what_the_ruling_says_they_say():
    """`window_census.findings()`, which is `--check` without the printing."""
    assert wc.findings() == []


def test_both_arms_are_present_and_neither_is_the_other():
    """Two arms driven in one row order; the difference between them is the whole answer."""
    order, reset = wc.read("order"), wc.read("reset")
    assert len(order) == len(reset) == 1 + 2 * len(wc.EXPECTED)
    moved_order = {r["label"] for r in wc.driven(order) if wc.moved(r)}
    moved_reset = {r["label"] for r in wc.driven(reset) if wc.moved(r)}
    assert moved_order < moved_reset, (
        "the `reset` arm must move the term on strictly more labels than the `order` arm, or "
        "the arms are not measuring what the reset would buy")
    assert set(wc.MOVES_IN_ORDER) == moved_order
    assert set(wc.RAISERS) & moved_reset == set(), \
        "a toFront() row moved the census, which is not something a raise can do"


# --------------------------------------- tier 2: the corrections are in the code, not the prose
def test_the_term_filters_on_showing_rather_than_carrying_visible():
    """`getWindows()` never forgets, so a carried `isVisible` is a monotonic accumulator.

    #172's own tables measure the size of it: the arm that closes nothing ends at 8 entries and
    the arm that disposes before every pass ends at 22, with the showing set down to 2.
    """
    source = io.open(INSTRUMENT, encoding="utf-8").read()
    body = source[source.index("function unregStr()"):source.index("function knownToManager")]
    assert "isShowing()" in body
    assert "isVisible" not in body, \
        "a census that carries isVisible records every disposal for the rest of the run"

    for arm in wc.ARMS:
        allwin = [int(r["allwin"]) for r in wc.read(arm)]
        assert allwin == sorted(allwin), f"{arm}: the array shrank, so it does forget"
    order_end = int(wc.read("order")[-1]["allwin"])
    reset_end = int(wc.read("reset")[-1]["allwin"])
    assert reset_end > order_end, (
        "disposing must GROW the array -- that is the finding. "
        f"order ends at {order_end}, reset at {reset_end}")
    assert int(wc.read("reset")[-1]["showing"]) < int(wc.read("order")[-1]["showing"])


def test_the_exclusion_is_the_registry_and_not_a_class_name_prefix():
    """The inversion the term rests on: nothing can hide from it by not registering.

    #172 was chartered asking for `class is not ij.*`, which is a guess about who wrote a class
    standing in for a fact about what is already recorded. `CONTEXT.md`'s hundred-and-eighteenth
    caution is the general form.
    """
    source = io.open(INSTRUMENT, encoding="utf-8").read()
    body = source[source.index("function unregStr()"):source.index("function knownToManager")]
    assert "knownToManager(win)" in body
    assert "win === ij" in body, "the ij1 main window is excluded by identity"
    assert 'indexOf("ij.")' not in body and 'startsWith("ij.")' not in body, \
        "excluding by class-name prefix is the axis #172 refused"
    manager = source[source.index("function knownToManager"):source.index("function winsStr")]
    assert "getAllNonImageWindows" in manager and "getIDList" in manager, \
        "WindowManager keeps two lists and an image window is only in one of them"


def test_the_census_is_a_list_because_control_panel_is_nobody_s_singleton():
    """Two invocations leave two showing frames; a set would call the second one inert."""
    row = next(r for r in wc.read("order")
               if r["label"] == "Control Panel..." and r["pass"] == "2")
    assert row["after"].count("javax.swing.JFrame[Control Panel]") == 2, row["after"]
    assert wc.moved(row), "the second invocation must move the term"


# ------------------------------------------------ tier 3: the refusal is falsifiable, or it is a claim
@pytest.mark.parametrize("arm", ["order", "reset"])
@pytest.mark.parametrize("label", list(wc.RAISERS))
def test_no_focus_term_sees_a_toFront_and_the_columns_are_what_say_so(arm, label):
    """The ordering key #172 asked for, refused in a column rather than in prose.

    Deleting this pair of columns would leave the refusal an assertion nobody can check, which is
    the shape `measuring.md`'s #170 section rules against.
    """
    rows = [r for r in wc.driven(wc.read(arm)) if r["label"] == label]
    assert len(rows) == 2
    for row in rows:
        assert "active=" in row["focus_before"] and "focused=" in row["focus_before"], \
            "the column has to carry both of KeyboardFocusManager's accessors"
        assert "[0]=" in row["focus_before"] and "[n]=" in row["focus_before"], \
            "and the array's ends, or a permutation would not show"
        assert row["focus_before"] == row["focus_after"], (
            f"{label} moved a focus term, so an in-JVM ordering key is NOT refuted and both "
            f"#172's ruling and empty-cells.tsv's `outside the JVM` sub have to be re-taken")
        assert not wc.moved(row)


def test_the_sampler_is_what_retired_the_registration_residue():
    """A before/after pair cannot tell "never happened" from "happened and was undone"."""
    for arm in wc.ARMS:
        rows = wc.read(arm)
        assert all(r["wins_seen"] == "-" for r in rows), \
            "a 2 ms sampler saw a registered non-image window, so the ij1 Editor IS constructed"
        assert any(r["unreg_seen"] != "-" for r in rows), \
            "the sampler saw nothing at all, so it is not running and the absence above is empty"


def test_one_rewritten_method_body_explains_all_nine_newplugin_rows():
    """The join, asserted here as well as in `--check`, because it needs no launch to fail.

    The patcher's replaced `NewPlugin.createMacro` returns on `.ijm` before `new Editor(...)`, so
    a row whose name ends `.ijm` after its own `.txt` rewrite registers nothing and one whose name
    does not, registers. Nine committed cells, no re-drive.
    """
    assert wc.rewritten("Untitled.txt") == "Untitled.ijm"
    assert wc.rewritten("Script.js") == "Script.js"
    silent = {arg for arg, name in wc.NEWPLUGIN_NAME.items()
              if wc.rewritten(name).endswith(".ijm")}
    assert silent == {"text", "macro", "macro-tool"}, \
        "the three rows of #172 are exactly the ones the patcher's .ijm arm swallows"
    assert wc.findings() == []


# ------------------------------------- tier 4: the tree is clean, and the detector still works
def damaged_runs(text: str) -> list[str]:
    """Every run of non-ASCII characters that survives a cp1252 -> UTF-8 round trip.

    A genuine character almost never does -- an em dash encodes to the single byte 0x97, which is
    not valid UTF-8 -- so the round trip is its own discriminator. It is a **detector** and not a
    rewriter: two genuine adjacent non-ASCII characters can encode to a valid pair, which is why
    the repair in #172 went through a counted substitution table instead of this function.
    """
    runs, cur = [], ""
    for ch in text:
        if ord(ch) > 127:
            cur += ch
        elif cur:
            runs.append(cur)
            cur = ""
    if cur:
        runs.append(cur)
    out = []
    for run in runs:
        try:
            run.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        out.append(run)
    return out


def test_the_detector_fires_on_a_plant_and_this_is_the_half_that_can_rot():
    """An absence is a licence to stop looking, so its method needs a test of its own."""
    assert damaged_runs("a plain ASCII line") == []
    assert damaged_runs("an em dash — and nothing wrong") == []
    assert damaged_runs("a planted one " + DAMAGE + " here") == [DAMAGE]


def test_no_tracked_file_carries_double_encoded_text():
    """#172 found 4 sites over 2 files and repaired them; zero is a standing claim now.

    Every tracked file, not only the read-modify-write ones: both damaged files were a generator
    and its write-once output, which is the half `docs/agents/issue-tracker.md`'s sentence did not
    have. Files that do not decode as UTF-8 are images, TIFFs and a jar, and they are counted so
    the population is stated rather than assumed.
    """
    listed = subprocess.run(["git", "ls-files"], cwd=str(REPO), capture_output=True,
                            encoding="utf-8", check=True).stdout.split("\n")
    tracked = [rel for rel in listed if rel]
    read, binary, findings = 0, 0, []
    for rel in tracked:
        try:
            text = io.open(REPO / rel, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            binary += 1
            continue
        read += 1
        for run in damaged_runs(text):
            findings.append((rel, [f"U+{ord(c):04X}" for c in run]))
    assert read > 600, f"only {read} files read as UTF-8; the sweep is not covering the tree"
    assert binary > 0, "no binary files at all, so the split is not being exercised"
    assert findings == [], findings
