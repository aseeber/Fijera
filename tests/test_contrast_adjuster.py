"""Three rows, one window, refused — and the evidence that there is nothing above it — #451.

`Image > Adjust > Brightness/Contrast...`, `Window/Level...` and `Color Balance...` are
`ij.plugin.frame.ContrastAdjuster` at three arguments. The ticket's question was whether any
part of the three is buildable, and the answer is in the order of two methods: the
constructor is `super("B&C")` and `IJ.runPlugIn` runs it before `run(String)`, so by the time
the argument is read the `java.awt.Dialog` exists and the argument only decides its title and
which widgets go in it. All three refuse under `a non-image top-level window`, naming
`ij.plugin.frame.PlugInDialog`, and the vocabulary does not grow.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
* **ij1's own source**, for the constructor/`run` order, the per-argument widget sets, the
  four button labels and the two statements below `show()` that move the cell. Each reads
  the pinned tree and skips when `build/ij1src` is not unpacked, which is
  `tests/test_overlay_labels.py`'s rule.
* **The committed effect cells**, for what a click moved: `command-effects.tsv:155-157` on
  both specimens, and the two per-pass tables beside it for the one field they disagree on.
* **`tools/run_order_tiers.py`**, for the ruling that `Color Balance...`'s tier is a coin —
  which is why this ticket took no purpose-built reference for the one row that owes one.
* **The declarations**, for the registration: three rows answer `NeedsMechanism`, each
  sentence is the registry's own object, and `command_survey.MECHANISM_NAMES` declares
  exactly one name for each.
* **The package itself**, by `ast`, for the claim this ticket wrote into `auto_range`'s
  docstring: nothing in `src/pyfiji` calls it.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`tools/silent_arms.py` sweeps `src/pyfiji/ij1/` only, so this file is outside its corpus.
`line_citations`, `range_citations` and `bullet_citations` read `git ls-files` and this file
is in it — so every `File.java:NNN` below is a real citation that resolves, and every figure
is read off the thing that derives it rather than quoted. **No refusal sentence is ever
spelled here**, only read off `contrast_adjuster.NOT_TRANSCRIBED`, so this file cannot become
a second home for a refusal `tools/claim_audit.py` would then find twice — and
`test_no_sentence_is_spelled_in_this_file` is the assertion that keeps it that way rather
than the intention.
"""
from __future__ import annotations

import ast
import csv
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                        # noqa: E402
import run_order_tiers                                             # noqa: E402
from pyfiji.ij1 import contrast_adjuster, executer                 # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The mechanism these three join. Spelled in halves for `tests/test_plug_in_frame.py`'s
#: reason: the whole string is what a live refusal sentence is matched on, and a test file
#: holding it entire is indistinguishable from a module declaring it to any sweep walking
#: the tree.
MECHANISM = "a non-image top-level " + "window"

BC = "Brightness/Contrast..."
WL = "Window/Level..."
BALANCE = "Color Balance..."
OURS = (BC, WL, BALANCE)


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip.

    `build/` is gitignored (`check_sweep.py:126`), so a test that quietly stopped comparing
    would be exactly the failure a ratchet is for.
    """
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return [""] + path.read_text(encoding="utf-8", errors="replace").splitlines()


def _effects():
    return {row["label"]: row for row in cs.effects()}


def _pass_table(letter):
    path = WAYFINDER / f"command-effects.{letter}.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["label"]: row for row in csv.DictReader(handle, delimiter="\t")}


# ---------------------------------------------------------------------------
# 1. The rows: three labels, one mechanism, and the registry's own sentences
# ---------------------------------------------------------------------------

def test_all_three_rows_refuse_by_a_mechanism_the_survey_declares_and_owns_the_sentence():
    """`NeedsMechanism` on all three, and each sentence is one object rather than two spellings.

    Identity against `executer.MECHANISM_GAPS` for `test_overlay_labels.py`'s reason: the
    module and the registry cannot hold two wordings of one refusal. `cs.mechanism_named`
    for the other half, which is what `--pane mechanism` fails on.
    """
    for label in OURS:
        factory, _entry = executer.COMMANDS[label]
        assert factory.__name__ == "NeedsMechanism", label
        sentence = contrast_adjuster.MENU_GAPS[label]
        assert executer.MECHANISM_GAPS[label] is sentence, label
        assert cs.mechanism_named(sentence) == MECHANISM, label


def test_each_sentence_matches_exactly_one_declared_name():
    """The disjointness `tests/test_command_registry.py` asserts tree-wide, read here.

    `mechanism_named` takes the **first** matching pattern, so a second name matching any of
    these three would move the row rather than describe it — and these sentences are dense
    with widget nouns, which is exactly where a second match comes from. Checked per
    sentence so the failure names the arm.
    """
    for label in OURS:
        sentence = contrast_adjuster.MENU_GAPS[label]
        matched = [name for name, pattern in cs.MECHANISM_NAMES
                   if re.search(pattern, sentence)]
        assert matched == [MECHANISM], (label, matched)


def test_the_click_and_the_class_refuse_in_the_same_words_on_every_argument():
    """`ContrastAdjuster.run` raises the sentence `MENU_GAPS` publishes, per argument.

    `NeedsMechanism.run` prints *"PyFiji has no {arg} yet"* around the same noun phrase, so
    a reader who reaches the class by calling it and a reader who reaches it by clicking are
    told the same thing. Three arguments, three sentences, and the pairing is `LABELS`.
    """
    for label, arg in contrast_adjuster.LABELS.items():
        with pytest.raises(NotTranscribed) as raised:
            contrast_adjuster.ContrastAdjuster().run(arg)
        assert contrast_adjuster.NOT_TRANSCRIBED[arg] in str(raised.value), label


def test_an_argument_the_command_table_cannot_send_is_a_key_error_and_not_a_refusal():
    """The module refuses the three rows it has and invents no fourth.

    ij1's `:68-69` would treat an unknown argument as `B&C`, so a refusal here would be a
    sentence about a window no row asks for — `class_census`' *dead vocabulary* one level
    down. A `KeyError` out of `NOT_TRANSCRIBED` says the table is the population.
    """
    with pytest.raises(KeyError):
        contrast_adjuster.ContrastAdjuster().run("histogram")


def test_menu_gaps_is_derived_from_labels_so_the_two_tables_cannot_disagree():
    """`MENU_GAPS` is a comprehension over `LABELS`, not a second literal.

    The failure this forecloses is the one `join_keys` exists for: two tables keyed on the
    same labels, edited one at a time. Asserted by identity on the values as well as by
    equality on the keys, because a copy of the right string would pass a `==`.
    """
    assert set(contrast_adjuster.MENU_GAPS) == set(contrast_adjuster.LABELS)
    for label, arg in contrast_adjuster.LABELS.items():
        assert contrast_adjuster.MENU_GAPS[label] is contrast_adjuster.NOT_TRANSCRIBED[arg]
    assert not hasattr(contrast_adjuster, "MENU_ROWS"), (
        "a gaps-only module: `executer._register_module` forbids a label in both")


def test_the_three_sentences_differ_and_share_one_constructor():
    """Three sentences, because the three arms are three different windows — and one `super(`.

    **This is the shape of the whole ticket in one assertion.** The arms differ: `:112`,
    `:131` and `:146` drop the minimum/maximum half for `wl`, `:177` drops the contrast
    scrollbar for `balance`, `:195` adds a `Choice` for it. So a shared sentence would have
    to describe the union and be false of each of the three rows it answered, which is why
    `writer.MENU_GAPS`' one-sentence-for-eleven idiom does not apply here. What they *do*
    share is the constructor, because the three rows are one object.
    """
    sentences = [contrast_adjuster.NOT_TRANSCRIBED[a]
                 for a in contrast_adjuster.LABELS.values()]
    assert len(set(sentences)) == 3
    quoted = {s.split("super(", 1)[1].split(")", 1)[0] for s in sentences}
    assert quoted == {'"B&C"'}, quoted


def test_no_sentence_is_spelled_in_this_file():
    """The self-sweep guard, asserted rather than intended.

    A test file that spelled a live refusal is a second home for it, and
    `tools/claim_audit.py` would then find one ruling twice. Every sentence above is read
    off the module; this checks that no substantial run of any of them is also here.
    """
    text = pathlib.Path(__file__).read_text(encoding="utf-8")
    for sentence in contrast_adjuster.NOT_TRANSCRIBED.values():
        for word in sentence.split(" — ")[0].split(", "):
            assert word.strip() not in text or len(word.strip()) < 24, word


# ---------------------------------------------------------------------------
# 2. The ruling: the window is built before the argument is read
# ---------------------------------------------------------------------------

def test_the_constructor_is_the_window_and_it_runs_before_the_argument_is_read():
    """`ContrastAdjuster.java:16`, `:63-65` and `:67-69` — the whole of why nothing is buildable.

    `IJ.runPlugIn` builds the object and then calls `run`, so `super("B&C")` at `:64` has
    already made a `java.awt.Dialog` (`PlugInDialog.java:9`) by the time `:68` asks what the
    argument is. There is no prefix of `run` PyFiji can take: `setTitle` needs the window the
    constructor made. `ij1/channels.py` and `ij1/color_picker.py` say *the refusal is at
    statement one* because for them `run` **is** the constructor; this class overrides `run`
    and the refusal is above it anyway, which is the one thing about these three rows that no
    earlier `PlugInDialog` row in the port could have shown.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "extends PlugInDialog" in src[16]
    assert "public ContrastAdjuster()" in src[63]
    assert 'super("B&C")' in src[64]
    assert "public void run(String arg)" in src[67]
    assert 'arg.equals("wl")' in src[68]
    assert 'arg.equals("balance")' in src[69]

    dialog = _lines("plugin/frame/PlugInDialog.java")
    assert "extends Dialog" in dialog[9]

    # The module header's one bare figure, given an oracle rather than left to rot. It was
    # typed as 1,357 before this assertion existed and the file is 1,362 -- a number is only
    # as fresh as the thing that last produced it (#195), and a docstring is never that.
    header = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert f"{len(src) - 1:,} lines" in header
    assert "} // ContrastAdjuster class" in src[1220], "the class ends where the docstring says"


def test_the_three_arguments_are_the_three_the_command_table_sends():
    """`command-inventory.tsv:293-295`, not `IJ_Props.txt`, and the labels come with them.

    `adjust01` is spelled `"Brightness/Contrast...[C]"` in the props file and `Menus` parses
    the `[C]` out, so the command table's key is the bracketless label. Joining on the
    inventory rather than on the props text is what keeps `LABELS` keyed the way
    `command-effects.tsv` is.
    """
    by_label = {}
    with (WAYFINDER / "command-inventory.tsv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            if row["klass"] == "ij.plugin.frame.ContrastAdjuster":
                by_label[row["label"]] = row
    assert set(by_label) == set(OURS)
    assert {label: row["arg"] for label, row in by_label.items()} == contrast_adjuster.LABELS
    for row in by_label.values():
        assert row["super"] == "ij.plugin.frame.PlugInDialog"


def test_each_argument_gets_a_different_window_and_the_guards_are_in_the_source():
    """`:112`, `:131`, `:146`, `:177` and `:195` — the five branches that make three windows.

    Read as guards rather than as a widget count, because the count is what the sentences
    state and the guards are what make the count true. `wl` loses the minimum/maximum half,
    `balance` loses the contrast scrollbar and gains the channel `Choice`, and everything
    else is common.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    for line in (112, 131, 146):
        assert "if (!windowLevel)" in src[line], line
    assert "if (!balance)" in src[177]
    assert "if (balance)" in src[195]
    assert "choice = new Choice()" in src[198]
    assert src[161].strip().startswith("brightnessSlider = new Scrollbar("), (
        "the one scrollbar every arm has")
    assert 'addLabel("Level: "' in src[172] and 'addLabel("Window: "' in src[189]


def test_the_four_buttons_are_the_ones_this_module_declares():
    """`:217-229`, and `Auto` is the only one whose arithmetic is in `ij1/`.

    Derived off the source rather than trusted, because `BUTTONS` is what the refusals count
    and `auto_range` below is what makes one of the four interesting.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    found = tuple(re.search(r'new TrimmedButton\("([^"]+)"', src[line]).group(1)
                  for line in (217, 221, 225, 229))
    assert found == contrast_adjuster.BUTTONS


def test_the_constants_this_module_declares_are_ij1s():
    """`:19`, `:20-21`, `:22`, `:23`, `:24`, `:25` and `:32`, each against its line.

    Declared constants with no reader are `memory_monitor.SIZE`'s case — a later reader
    finding them absent would have to guess whether that was a reading or an oversight — and
    a declared constant with no *check* is the other failure, so each is compared here.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert f'LOC_KEY = "{contrast_adjuster.LOC_KEY}"' in src[19]
    assert f"AUTO_THRESHOLD = {contrast_adjuster.AUTO_THRESHOLD}" in src[22]
    assert f"sliderRange = {contrast_adjuster.SLIDER_RANGE}" in src[32]
    ranges = re.findall(r'"([^"]+)"', src[20] + src[21])
    assert tuple(ranges) == contrast_adjuster.SIXTEEN_BIT_RANGES
    assert tuple(re.findall(r'"([^"]+)"', src[23])) == contrast_adjuster.CHANNEL_LABELS
    assert tuple(re.findall(r'"([^"]+)"', src[24])) == contrast_adjuster.ALT_CHANNEL_LABELS
    assert tuple(int(n) for n in re.findall(r"\d+", src[25].split("=", 1)[1])) == \
        contrast_adjuster.CHANNEL_CONSTANTS
    assert set(contrast_adjuster.WINDOW_TITLES) == set(contrast_adjuster.LABELS.values())
    for line, title in ((64, "B&C"), (71, "W&L"), (73, "Color")):
        assert f'"{title}"' in src[line]
    assert set(contrast_adjuster.WINDOW_TITLES.values()) == {"B&C", "W&L", "Color"}


# ---------------------------------------------------------------------------
# 3. The cell: four watched terms, and all four below the window
# ---------------------------------------------------------------------------

def test_all_three_cells_move_the_same_four_terms_and_no_pixel_key():
    """`command-effects.tsv:155-157`, both specimens.

    A refusal cannot reproduce a cell that moves, and this one does not try: the point of
    reading it is the **shape** of what moved. Four terms, three of which are the window
    itself and one of which is an edit to the image — and no `img.px`, so the class that
    exists to change how an image looks changed nothing about it on the click that opens it.
    """
    rows = _effects()
    for label in OURS:
        row = rows[label]
        assert row["klass"] == "ij.plugin.frame.ContrastAdjuster", label
        assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK", label
        for cell in (row["obs_a"], row["obs_b"]):
            terms = {t.split("=", 1)[0] for t in cell.split("; ")}
            assert terms <= {"wins", "undo", "img.thr", "dlg"}, (label, cell)
            assert {"wins", "undo", "img.thr"} <= terms, (label, cell)
            assert "img.px" not in cell, (label, cell)
        assert "undo=1>0" in row["obs_a"] and "undo=1>0" in row["obs_b"], label


def test_the_two_terms_that_are_not_the_window_are_written_below_show():
    """`:246` is `show()` and `:251` is `setup()`, and `Undo.reset()` is at `:339`.

    **This is the argument against building half the row.** `undo` and `img.thr` are the two
    watched terms a windowless port could reproduce — `Undo.reset()` at `:339` and the
    threshold that `ImagePlus.setDisplayRange` clears from `:365` — and both are reached from
    `setup()`, which ij1 calls *after* `show()`. A port that produced them would be doing the
    two things the window does to the image while doing none of the three the reader sees,
    which is #318's false green from the other direction.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert src[246].strip() == "show();"
    assert src[251].strip() == "setup();"
    assert src[339].strip() == "Undo.reset();"
    assert "setMinAndMax(imp, min2, max2);" in src[365]
    assert "setupNewImage(imp, ip);" in src[331]


def test_the_threshold_term_is_two_statements_in_two_processors_one_per_specimen():
    """`ByteProcessor.java:472` and `ShortProcessor.java:276`, for an 8-bit a and a 16-bit b.

    `img.thr` is the same observable on both cells and not the same line: one processor
    assigns `NO_THRESHOLD` inline at the end of its LUT rebuild and the other calls
    `resetThreshold()`. Checked because the module's header states it, and a header that
    names two lines is a header that can be wrong about either.
    """
    rows = _effects()
    assert "8bit" in rows[BC]["pre_a"] and "16bit" in rows[BC]["pre_b"]
    byte_src = _lines("process/ByteProcessor.java")
    short_src = _lines("process/ShortProcessor.java")
    assert byte_src[472].strip() == "minThreshold = NO_THRESHOLD;"
    assert short_src[276].strip() == "resetThreshold();"
    assert "public void setMinAndMax" in short_src[267]
    for label in OURS:
        assert ">none" in rows[label]["obs_a"] and ">none" in rows[label]["obs_b"], label


# ---------------------------------------------------------------------------
# 4. The reference this ticket did not take, and why
# ---------------------------------------------------------------------------

def test_the_one_specimen_dependent_row_is_a_coin_this_project_has_already_ruled_one():
    """`run_order_tiers.KNOWN["Color Balance..."]`, `stands: False`.

    #451 owes *"1 purpose-built reference"* because `Color Balance...` is at the
    specimen-dependent tier. It takes none, and this is the ruling it takes none on: the
    tier is already recorded as one the specimens do not license, caused by the dismisser's
    poll, and `stands` is `False` — the tool's own word for *this tier is not right*. The
    field the two launches disagree on is asserted below rather than quoted from that entry.
    """
    rows = _effects()
    assert rows[BC]["tier"] == "invariant"
    assert rows[WL]["tier"] == "invariant"
    assert rows[BALANCE]["tier"] == "specimen-dependent"

    known = run_order_tiers.KNOWN[BALANCE]
    assert known["stands"] is False
    assert known["cause"] in run_order_tiers.CAUSES


def test_the_only_field_the_two_launches_disagree_on_is_the_window_itself():
    """`command-effects.a.tsv:157` against `command-effects.b.tsv:157`, field by field.

    The derivation, not the sentence: pass a saw `dlg=ContrastAdjuster[Color]` and pass b saw
    `dlg=-`, and every other field of the two snapshots that could differ is the specimen's.
    So the tier this ticket would have measured against turns on whether a 120 ms sweep
    caught a window — which is the one term a refusal provably cannot produce, and the reason
    a purpose-built reference here would have measured the harness.
    """
    a, b = _pass_table("a")[BALANCE], _pass_table("b")[BALANCE]
    assert "dlg=ContrastAdjuster[Color]" in a["after_all"]
    assert "dlg=-" in b["after_all"]
    assert set(a["changed"].split(",")) - set(b["changed"].split(",")) == {"dlg"}
    # And the same race the other way up, which is what makes it a race rather than a
    # difference in behaviour: `Brightness/Contrast...` carries `dlg` on both passes here
    # and *gained* it in the drive table `tools/recorded_defaults.py` grades.
    assert "dlg=ContrastAdjuster[B&C]" in _pass_table("a")[BC]["after_all"]
    assert "dlg=ContrastAdjuster[B&C]" in _pass_table("b")[BC]["after_all"]


def test_none_of_the_three_reaches_the_singleton_door_that_would_have_made_them_cheap():
    """`docs/wayfinder/the-sixth-door.tsv`, all three `reaches=no` at `:83`.

    `:77-86` is the one arm of this class that opens no window: a second click whose title
    matches calls `toFront()` and returns. It is unreachable from these three rows because
    they ask for three *different* titles, so the second one a user clicks takes `:78-81` and
    **closes** the live window instead. One window, three labels, and no two of them on
    screen at once — which is also why the refusal cannot be narrowed to two of the three.
    """
    path = WAYFINDER / "the-sixth-door.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = {row["label"]: row for row in csv.DictReader(handle, delimiter="\t")
                if row["label"] in OURS}
    assert set(rows) == set(OURS)
    for label, row in rows.items():
        assert row["reaches"] == "no", label

    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "instance.toFront();" in src[83]
    assert "ca.close();" in src[81]


# ---------------------------------------------------------------------------
# 5. `auto_range`, and the sentence #451 corrected
# ---------------------------------------------------------------------------

def _call_sites(name):
    """Every `ast.Call` under `src/pyfiji` whose callee is spelled `name`, as `path:line`.

    By `ast` and not by grep, so a docstring naming the function is not a call — which is
    the whole distinction the claim below rests on, and the one a text sweep cannot make.
    """
    out = []
    for path in sorted((ROOT / "src" / "pyfiji").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            spelled = getattr(func, "id", None) or getattr(func, "attr", None)
            if spelled == name:
                out.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    return out


def test_auto_range_has_no_caller_in_the_port_which_is_what_451_corrected():
    """The oracle for the docstring sentence this ticket rewrote.

    `contrast_adjuster.py`'s header said `auto_range` *"earns its place early because without
    it a 16-bit image opens near-black"* until #451. Opening an image does not come through
    here at all: `ImagePlus.resetDisplayRange`'s third branch is `resetMinAndMax`, the
    plane's true min and max, which `ij1/image_plus.py` and ADR 0007 §75 both say in as many
    words. So the port has been doing the thing the old sentence called the failure mode, and
    the function's one door is the *Auto* button inside the window these three rows refuse.

    Pinned in both directions. A caller arriving is a finding — it would mean the old
    sentence became true, or that somebody wired Auto's histogram into a path ij1 does not —
    and the function disappearing is a finding too.
    """
    assert _call_sites("auto_range") == []
    assert callable(contrast_adjuster.auto_range)
    # The control: the derivation can find a call when there is one, so the empty list above
    # is a reading and not a broken walk. `_refuse` is this module's own and is called three
    # times over — once from `run` and twice more is what a future arm would add.
    assert any(site.startswith("src/pyfiji/ij1/contrast_adjuster.py")
               for site in _call_sites("_refuse"))


def test_the_header_no_longer_promises_the_role_the_port_does_not_give_it():
    """The negative half of the assertion above, over the module's own text.

    A count that goes to zero is only half the correction; the other half is that the
    sentence which asserted the opposite is gone. Kept as a substring test on the two words
    that carried the claim rather than on the whole paragraph, so rewording the paragraph
    does not fail this and reinstating the claim does.
    """
    text = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert "earns its place early" not in text
    assert "NO CALLER IN" in text, "the corrected claim is stated where the old one was"
