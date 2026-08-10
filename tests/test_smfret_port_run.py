"""The committed driver, asserted against the reference run it has to reproduce.

[#128](https://github.com/aseeber/PyFiji/issues/128) is the ticket and
[#127](https://github.com/aseeber/PyFiji/issues/127) the spec. `tools/smfret_port_run.py`
is the **one file this repository gains for the port**: ADR 0020's #98 addendum §1 forbids
anything here importing the port, and the driver is permitted because it names *menu
labels* rather than classes. That is also what makes it testable — everything asserted
below is about strings, committed reference bytes, and a **synthetic** plugin this file
writes itself.

**What the port's absence costs, stated first.** Nothing here proves the port's dialogs
carry these labels; a checkout has no port. What it proves is that the driver sends the
reference run's own eighteen values, under keys ij1's own parser reads back one-to-one,
into a directory holding the reference's own inputs — so when a row goes red it is about
the analysis. The plugin end of the contract is exercised through
`_STUB`, which is `tests/test_plugins.py`'s pattern and ADR 0020's #98 addendum §2: bytes
this repo writes, proving the **mechanism**, never standing in for the port.

**The load-bearing test is the one that fails without the underscores.** `Macro.trimKey` cuts
a label at its first space, and eight of stage 2's thirteen labels collide under that rule —
six on `spot`, two on `camera`. So the fix is the identity on ten of the eighteen and
load-bearing on eight, which is `CONTEXT.md`'s eighty-first caution exactly:
`test_without_the_underscore_fix_stage_2_loses_six_of_its_thirteen_keys` is the specimen where
it is not the identity, and asserting the fixed keys are distinct cannot see it.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import pytest

from pyfiji.ij1 import macro

ROOT = pathlib.Path(__file__).resolve().parent.parent
REF = ROOT / "docs" / "wayfinder" / "smfret-reference"

sys.path.insert(0, str(ROOT / "tools"))
import smfret_port_run as pr                                     # noqa: E402
import smfret_reference as sr                                    # noqa: E402


@pytest.fixture(autouse=True)
def _no_leaked_macro_options():
    """Empty the per-thread options table after every test, like `_fresh_menu_bar`.

    The driver sets options on the calling thread and `executer.run` is synchronous, so
    a test that ran a stage leaves this test's thread looking to every later test as
    though it were running under a macro — which sends every `get_next_*` in the suite
    down the parser.
    """
    yield
    macro.reset()


def _run_tsv():
    """`run.tsv` as a dict, which is the reference run's own record of what it was sent."""
    rows = REF.joinpath("run.tsv").read_text(encoding="utf-8").splitlines()
    out = {}
    for line in rows:
        if "\t" in line:
            key, _, value = line.partition("\t")
            out[key] = value
    return out


def _reference_params(stage: int) -> dict[str, str]:
    """Stage `stage`'s `@Parameter` name -> value, exactly as `CommandService` was handed it."""
    cells = _run_tsv()[f"stage{stage}.params"].split(" ")
    return dict(cell.split("=", 1) for cell in cells if cell)


def _manifest():
    rows = REF.joinpath("output-manifest.tsv").read_text(encoding="utf-8").splitlines()
    head = rows[0].split("\t")
    return {r["suffix"]: r for r in
            (dict(zip(head, line.split("\t"))) for line in rows[1:] if line)}


# =============================================================================================
# The three rows, and the eighteen parameters
# =============================================================================================

def test_the_three_labels_are_the_reference_runs_own_commands():
    """A label the reference did not use is a row `--compare` could never have judged."""
    for stage in pr.STAGES:
        command = _run_tsv()[f"stage{stage.number}.command"]
        assert command == f"{pr.MENU}>{stage.label}", (
            f"stage {stage.number}'s row is not where the reference ran it")


def test_the_menu_path_is_plugins_smfret_and_the_directory_has_no_dot():
    assert pr.MENU == "Plugins>smFRET"
    assert "." not in pr.PLUGIN_DIR, "docs/plugins.md §2: a dot is a package boundary"


def test_eighteen_parameters_three_thirteen_and_two():
    counts = [len(s.params) for s in pr.STAGES]
    assert counts == [3, 13, 2]
    assert sum(counts) == 18


def test_the_scijava_names_and_their_values_are_the_reference_runs_own():
    """The `params` cells are the values to reproduce — spec #127, *Implementation Decisions*.

    Keyed by the reference's own `@Parameter` name rather than by position, because the
    driver's key is deliberately **not** that name and a positional check would pass while
    two values were swapped.
    """
    for stage in pr.STAGES:
        want = _reference_params(stage.number)
        got = {p.scijava: p.value for p in stage.params}
        assert got == want, f"stage {stage.number} does not send the reference's values"


def test_every_stages_macro_keys_are_distinct_under_ij1s_own_trim_key():
    for stage in pr.STAGES:
        keys = [macro.trim_key(p.label) for p in stage.params]
        assert len(set(keys)) == len(keys), (
            f"stage {stage.number} has colliding macro keys: {sorted(keys)}")


def test_without_the_underscore_fix_stage_2_loses_six_of_its_thirteen_keys():
    """The specimen where the fix is not the identity, so the fix is tested rather than assumed.

    Asserting the fixed keys are distinct cannot see this — a suite whose every label happened
    to be one word would pass the same way, which is `CONTEXT.md`'s eighty-first caution.

    **The ticket named one collision and there are two.** Six labels begin `Spot` and collapse
    to `spot`, which is the known one; `Camera_black_level:` and `Camera_gain:` also collapse,
    to `camera`. So eight of the thirteen are involved and thirteen keys become seven — and a
    fix applied only to the six the ticket named would have left stage 2 sending its gain into
    its black level.
    """
    stage2 = next(s for s in pr.STAGES if s.number == 2)
    spelt_with_spaces = [macro.trim_key(p.label.replace("_", " ")) for p in stage2.params]
    assert len(set(spelt_with_spaces)) == 7, (
        "the collision this fix exists for is not in these labels any more")
    assert spelt_with_spaces.count("spot") == 6
    assert spelt_with_spaces.count("camera") == 2


def _reference_labels():
    """`reference-run.md`'s three `@Parameter` tables, in document order.

    The labels there were read off the jar: four `File` parameters and the mapper's two
    slice bounds carry the author's own `label`, and the other twelve fall back to SciJava's
    derived wording — which is why `Start Slice` and `Start slice` both appear in one plugin.
    """
    text = (ROOT / "docs" / "wayfinder" / "reference-run.md").read_text(encoding="utf-8")
    tables, current = [], None
    for line in text.splitlines():
        if line.startswith("| parameter | label |"):
            current = []
            tables.append(current)
        elif current is not None and line.startswith("| `"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            current.append((cells[0].strip("`"), cells[1]))
        elif current is not None and not line.startswith("|"):
            current = None
    return tables


def test_every_label_is_the_one_the_reference_runs_dialog_would_have_shown():
    """The port shows SciJava's dialog, so the labels are read rather than chosen.

    Only the underscores differ, and `GenericDialog` replaces those with spaces for display —
    so this compares the *displayed* label against what was read off the jar. The twelve
    unlabelled parameters fall back to SciJava's derived wording, which
    `docs/wayfinder/plugin-dialog.md` records for stage 2; `reference-run.md` writes those
    cells as *(no label)*, so they are skipped here and pinned there.
    """
    tables = _reference_labels()
    assert len(tables) == 3, "reference-run.md's three parameter tables moved"
    for stage, table in zip(pr.STAGES, tables):
        assert [p.scijava for p in stage.params] == [name for name, _ in table], (
            f"stage {stage.number}'s parameters are not the reference's, in order")
        for p, (_, label) in zip(stage.params, table):
            if label == "*(no label)*":
                continue
            assert p.displayed == f"{label}:", (
                f"{p.scijava} shows {p.displayed!r}, the jar's label is {label!r}")


def test_stage_2s_derived_labels_are_the_ones_plugin_dialog_md_read():
    """The twelve `*(no label)*` cells, pinned where they were actually measured.

    `plugin-dialog.md`'s table is a prototype's reading of what SciJava derives, and it is
    the only record of those wordings — so the port's labels are checked against it rather
    than against a re-derivation of SciJava's camel-case rule, which would be this repo
    guessing at another project's behaviour and then asserting the guess.
    """
    text = (ROOT / "docs" / "wayfinder" / "plugin-dialog.md").read_text(encoding="utf-8")
    read = {}
    for line in text.splitlines():
        if line.startswith("| `") and line.count("|") == 4:
            cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
            if cells[1].endswith(":"):
                read[cells[0]] = cells[1]
    stage2 = next(s for s in pr.STAGES if s.number == 2)
    assert len(read) == 13, "plugin-dialog.md's derived-label table moved"
    for p in stage2.params:
        assert p.displayed == read[p.scijava], (
            f"{p.scijava} shows {p.displayed!r}, the reading says {read[p.scijava]!r}")


def test_the_underscore_fix_leaves_every_displayed_label_byte_identical():
    """`GenericDialog` replaces `_` with a space for display, so the fix costs no pixel.

    `add_numeric_field` and `add_string_field` both do it (`GenericDialog.java:156-158`,
    `:268-269`), which is why ij1's own javadoc recommends the underscore.
    """
    for stage in pr.STAGES:
        for p in stage.params:
            assert p.label.replace("_", " ") == p.displayed
            assert "  " not in p.displayed and p.displayed.endswith(":")


# =============================================================================================
# The option string, read back through ij1's own parser
# =============================================================================================

def test_every_value_reads_back_out_of_the_option_string(tmp_path):
    """`Macro.getValue` is the reader the port's dialog will use, so it is the reader here.

    This is the test that catches a key which is a suffix of another, an unquoted value with
    a space in it, and the missing trailing space `get_options` pads for — none of which is
    visible in the string by eye.
    """
    for stage in pr.STAGES:
        options = pr.options(stage, tmp_path)
        for p in stage.params:
            got = macro.get_value(options, p.label, "<<absent>>")
            assert got == pr.resolve(p.value, tmp_path), (
                f"stage {stage.number}: {p.label} did not read back out of {options!r}")


def test_a_run_directory_with_a_space_in_it_still_reads_back(tmp_path):
    """A path with a space is the case bare `key=value` loses, and `C:\\Program Files` is real."""
    spaced = tmp_path / "a directory with spaces"
    spaced.mkdir()
    stage3 = next(s for s in pr.STAGES if s.number == 3)
    options = pr.options(stage3, spaced)
    p = stage3.params[0]
    assert macro.get_value(options, p.label, "<<absent>>") == pr.resolve(p.value, spaced)


def test_the_option_string_carries_no_run_placeholder(tmp_path):
    for stage in pr.STAGES:
        assert "<run>" not in pr.options(stage, tmp_path)


def test_the_placeholder_is_substituted_with_the_directory_the_outputs_go_in(tmp_path):
    stage1 = next(s for s in pr.STAGES if s.number == 1)
    assert pr.resolve("<run>/hel1.tif", tmp_path) == str(tmp_path / "hel1.tif")
    assert str(tmp_path) in pr.options(stage1, tmp_path)


@pytest.mark.parametrize("value", ["6", "1.8", "30", "", "  ", "C"])
def test_a_value_with_no_placeholder_is_returned_untouched(value, tmp_path):
    """`resolve`'s guard is the identity on all fifteen of today's non-path values.

    Which makes it invisible to every other test here — `str(pathlib.Path("1.8"))` is `"1.8"`,
    so deleting the guard changes nothing the driver currently sends, and a mutation removing
    it survives the rest of this file. `CONTEXT.md`'s eighty-first caution: the specimen that
    matters is one the no-op majority does not cover. `pathlib.Path("")` is `"."`, which is
    what a `File` parameter with no default would become — a number silently turned into a
    relative path because it happened to be handed to a path normaliser.
    """
    assert pr.resolve(value, tmp_path) == value


# =============================================================================================
# Per-stage mode: the reference's own inputs, with real paths in them
# =============================================================================================

def test_materialise_writes_the_mapping_file_byte_for_byte(tmp_path):
    """`_mapping.json` holds no path, so materialising it is a copy and must stay one."""
    pr.materialise(tmp_path, pr.COPIED)
    assert ((tmp_path / "hel1_mapping.json").read_bytes()
            == (REF / "hel1_mapping.json").read_bytes())


def test_materialise_substitutes_the_run_directory_back_into_the_finding_json(tmp_path):
    """The committed copy holds `<run>`, so stage 3 cannot be pointed at it as committed.

    The round trip is the assertion: canonicalising what the driver wrote, against the
    directory it wrote it into, must reproduce the manifest's `canonical_sha256`. A
    substitution that lost the JSON escaping, or wrote forward slashes where the reference
    wrote backslashes, changes those bytes and this digest catches it — where checking
    `"<run>" not in text` would not.
    """
    pr.materialise(tmp_path, pr.COPIED)
    written = (tmp_path / "hel1_spotf_finding.json").read_bytes()
    assert b"<run>" not in written
    canonical = sr._canonicalise(written, tmp_path)
    assert hashlib.sha256(canonical).hexdigest() == \
        _manifest()["_spotf_finding.json"]["canonical_sha256"]


def test_the_finding_json_the_driver_writes_is_still_json_and_names_real_files(tmp_path):
    pr.materialise(tmp_path, pr.COPIED)
    record = json.loads((tmp_path / "hel1_spotf_finding.json").read_text(encoding="utf-8"))
    for key, tail in (("mapping file", "hel1_mapping.json"), ("root name", "hel1"),
                      ("image name", "hel1.tif"), ("spots file", "hel1_spotf_spots.csv")):
        assert record[key].startswith(str(tmp_path)), key
        assert record[key].endswith(tail), key


def test_materialise_writes_exactly_the_three_inputs_the_reference_committed(tmp_path):
    assert sorted(pr.materialise(tmp_path, pr.COPIED)) == [
        "hel1_mapping.json", "hel1_spotf_finding.json", "hel1_spotf_spots.csv"]


def test_stage_3_reads_four_files_where_128_listed_one():
    """The finding JSON *names* three more files, and naming is not planting.

    #128 set `NEEDS[3]` to the finding JSON alone, on the reading that it is stage 3's one
    file parameter. `smFRETAnalyzer.java:266-268` then pulls `mapping file`, `masks file` and
    `spots file` out of it and `smFRETSpotFinder.loadMasks` opens a path without asking whether
    it exists — so `--stage 3` ran against a record naming three files that were not there.
    """
    assert set(pr.NEEDS[3]) == {"_spotf_finding.json", "_mapping.json", "_spotf_spots.csv",
                                "_spotf_masks.tif"}
    record = json.loads((REF / "hel1_spotf_finding.canonical.json").read_text(encoding="utf-8"))
    named = {record[key].rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
             for key in ("mapping file", "masks file", "spots file")}
    assert named == {f"hel1{s}" for s in pr.NEEDS[3] if s != "_spotf_finding.json"}


def test_the_one_input_with_no_committed_copy_is_the_one_that_is_derived():
    """`COPIED` and `DERIVED` partition `MATERIALISED`, so neither can quietly grow alone."""
    assert set(pr.COPIED) | {pr.DERIVED} == set(pr.MATERIALISED)
    assert pr.DERIVED not in pr.COPIED
    for suffix in pr.COPIED:
        source = ("hel1_spotf_finding.canonical.json" if suffix == "_spotf_finding.json"
                  else f"hel1{suffix}")
        assert (REF / source).is_file(), f"{suffix} is in COPIED with nothing to copy"
    assert not (REF / f"hel1{pr.DERIVED}").exists(), (
        "the masks file is committed now, so it should be copied rather than derived")


def test_materialise_refuses_the_derived_input_with_no_plugin_directory(tmp_path):
    """A caller that asked for the masks file without saying where the port lives.

    Named rather than left as the `TypeError` a `None` would become three frames down inside
    a nested `drive`.
    """
    with pytest.raises(ValueError, match="plugin directory"):
        pr.materialise(tmp_path, (pr.DERIVED,))


def test_the_derived_masks_are_checked_against_the_references_own_digest():
    """The check is the whole justification for deriving an input, so it is asserted here.

    `derive_masks` reads the expected digest out of the committed manifest rather than holding a
    copy of it, which is what keeps the two from drifting apart.
    """
    assert pr.manifest_digest(pr.DERIVED) == _manifest()[pr.DERIVED]["canonical_sha256"]
    with pytest.raises(KeyError):
        pr.manifest_digest("_not_an_output.tif")


def test_a_run_directory_with_a_backslash_escape_hazard_round_trips(tmp_path):
    """A directory whose name would break naive JSON escaping, digested the same way."""
    awkward = tmp_path / "run dir"
    awkward.mkdir()
    pr.materialise(awkward, pr.COPIED)
    canonical = sr._canonicalise((awkward / "hel1_spotf_finding.json").read_bytes(), awkward)
    assert hashlib.sha256(canonical).hexdigest() == \
        _manifest()["_spotf_finding.json"]["canonical_sha256"]


# =============================================================================================
# The whole loop, through a plugin this file writes
# =============================================================================================

#: A plugin declaring the three labels the driver names, whose classes compute nothing and
#: record what they were sent. **Not the port and not a stand-in for it** — ADR 0020's #98
#: addendum §2: the toy proves the *reader*, which is a different claim from the map's.
_STUB_CONFIG = """\
# A synthetic plugin. Names nothing real; written by tests/test_smfret_port_run.py.
Plugins>smFRET, "smFRET Channel Mapping", stub.ChannelMapper
Plugins>smFRET, "smFRET Spot Finder", stub.SpotFinder
Plugins>smFRET, "smFRET Time Traces", stub.Analyzer
"""

_STUB_MODULE = '''\
"""Records what each row saw — its label, its options, and whether batch mode was on."""
import os

from pyfiji.ij1 import macro


def _record(label):
    with open(os.environ["SMFRET_STUB_LOG"], "a", encoding="utf-8") as fh:
        fh.write(f"{label}\\t{macro.get_options()}\\t{macro.is_batch_mode()}\\n")


class ChannelMapper:
    def run(self, arg):
        _record("smFRET Channel Mapping")


class SpotFinder:
    def run(self, arg):
        _record("smFRET Spot Finder")


class Analyzer:
    def run(self, arg):
        _record("smFRET Time Traces")
'''


def _stub_install(tmp_path):
    """An ImageJ directory whose `plugins/` holds the stub, and the log the rows write to."""
    directory = tmp_path / "install" / "plugins" / pr.PLUGIN_DIR
    directory.mkdir(parents=True)
    (directory / "pyfiji.config").write_text(_STUB_CONFIG, encoding="utf-8")
    (directory / "stub.py").write_text(_STUB_MODULE, encoding="utf-8")
    return directory.parent, tmp_path / "stub.log"


def _lines(log):
    return [line.split("\t") for line in
            log.read_text(encoding="utf-8").splitlines() if line]


def test_the_driver_runs_the_three_rows_in_order_display_free(tmp_path, monkeypatch):
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"

    assert pr.drive(plugins_dir, out) == 0

    assert [line[0] for line in _lines(log)] == [s.label for s in pr.STAGES]


def test_each_row_receives_its_own_stages_options(tmp_path, monkeypatch):
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"

    pr.drive(plugins_dir, out)

    for (label, options, _batch), stage in zip(_lines(log), pr.STAGES):
        assert label == stage.label
        # `get_options` pads with a trailing space, which `get_value` needs — so compare
        # against the padded form rather than stripping and hiding the padding's absence.
        assert options == pr.options(stage, out) + " "


def test_every_row_runs_with_batch_mode_on(tmp_path, monkeypatch):
    """Read from **inside** a running command, which is the only place it is observable.

    `macro.batch_mode` decides whether `ImagePlus.show()` opens a window, and no stage opens
    an image until #129 — so until then nothing downstream notices the flag and a mutation
    setting it `False` survives every other test here. Recording it beside the options makes
    the flag its own witness rather than waiting for a stage that would trip over it.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))

    pr.drive(plugins_dir, tmp_path / "run")

    assert [batch for _l, _o, batch in _lines(log)] == ["True"] * 3


def test_batch_mode_is_put_back_when_the_run_finishes(tmp_path, monkeypatch):
    """It is a module global, so a driver that left it set would change the next caller."""
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))

    pr.drive(plugins_dir, tmp_path / "run")

    assert macro.is_batch_mode() is False
    assert macro.get_options() is None


@pytest.mark.parametrize("stage,planted", [
    (1, []),
    (2, ["hel1_mapping.json"]),
    (3, ["hel1_mapping.json", "hel1_spotf_finding.json", "hel1_spotf_masks.tif",
         "hel1_spotf_spots.csv", "hel1.tif"]),
])
def test_a_stage_gets_only_the_input_it_reads(tmp_path, monkeypatch, stage, planted):
    """**A planted input is some earlier stage's output**, so planting more is scoring it.

    `--compare` reads a directory and cannot be told which files the driver put there — the
    same property that lets it judge a port it may not import. So a directory holding the
    reference's `hel1_mapping.json` scores stage 1's structural row `pass` and its fit row
    `199 of 199` on a fit the port never computed; measured, three green rows out of a
    directory whose only outputs were planted. This is what keeps that unreachable.

    **Stage 3's derivation is stubbed and its own check is not.** The real `derive_masks` runs
    a port's stage 2 and this file has no port — the synthetic plugin computes nothing, so it
    would produce no masks file. What is under test here is *which* suffixes land in the
    directory; that the derived one is the reference's own is
    `test_the_derived_masks_are_checked_against_the_references_own_digest`'s.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"
    specimen = None
    if stage == 3:
        specimen = tmp_path / "specimen.tif"
        specimen.write_bytes(b"not a TIFF; the stub reads nothing")
        monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                            (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))

    pr.drive(plugins_dir, out, stage=stage, input_image=specimen)

    assert sorted(p.name for p in out.iterdir()) == sorted(planted)
    assert [line[0] for line in _lines(log)] == [
        s.label for s in pr.STAGES if s.number == stage]


def test_end_to_end_mode_materialises_nothing_because_that_is_what_smoke_means(
        tmp_path, monkeypatch):
    """#120's unit is the stage; end to end each stage must read what the last one wrote.

    Putting the reference's mapping file in front of an end-to-end run would let stage 2
    succeed on a stage 1 that wrote nothing, which is the one thing the smoke run is for.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"

    pr.drive(plugins_dir, out)

    assert list(out.iterdir()) == []
    assert [line[0] for line in _lines(log)] == [s.label for s in pr.STAGES]


def test_running_three_stages_against_planted_inputs_is_not_expressible():
    """The illegal state, asserted absent rather than documented as discouraged.

    `--stage` takes one number and its presence *is* the mode, so there is no combination of
    arguments that plants the reference's inputs and then runs all three into that directory.
    """
    import inspect

    assert "stages" not in inspect.signature(pr.drive).parameters
    assert inspect.signature(pr.drive).parameters["stage"].default is None


def test_a_plugins_directory_with_no_smfret_rows_is_refused_by_name(tmp_path, capsys):
    """The operator error the driver must not turn into an empty run directory.

    Without this the symptom is 23 `missing` rows, which is also what a port that ran and
    wrote nothing produces — so the two would be indistinguishable in the table.
    """
    empty = tmp_path / "install" / "plugins"
    empty.mkdir(parents=True)

    assert pr.drive(empty, tmp_path / "run") == 2

    said = capsys.readouterr().err
    for stage in pr.STAGES:
        assert stage.label in said


def test_a_stage_that_raises_is_reported_rather_than_swallowed(tmp_path, monkeypatch,
                                                               capsys):
    """`Executer.run` catches `Throwable` — ij1's own recovery — so nothing propagates.

    That is right for a click and wrong for a driver: without this the stage dies, the
    directory stays empty, the exit code says 0 and `--compare` reports 23 `missing` rows,
    which is also what a port that ran cleanly and wrote nothing produces. The traceback
    reaches `IJ.logs` (`executer.py`'s `:85-117` note), so watching that list is watching
    ij1's own report rather than a second channel invented here.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    (plugins_dir / pr.PLUGIN_DIR / "stub.py").write_text(
        _STUB_MODULE.replace('_record("smFRET Spot Finder")',
                             '_record("smFRET Spot Finder"); raise ValueError("no mapping")'),
        encoding="utf-8")

    assert pr.drive(plugins_dir, tmp_path / "run") == 1

    said = capsys.readouterr().err
    assert "smFRET Spot Finder" in said and "no mapping" in said


def test_a_clean_run_reports_nothing_on_stderr(tmp_path, monkeypatch, capsys):
    """The converse, so the check above is a check and not a constant."""
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")            # not a stack; the stub opens nothing

    assert pr.drive(plugins_dir, tmp_path / "run", input_image=specimen) == 0
    assert capsys.readouterr().err == ""


def test_the_specimen_is_copied_into_the_run_directory_rather_than_pointed_at(tmp_path,
                                                                             monkeypatch):
    """Every path the plugin records has to be **under** the run directory.

    `_canonicalise` replaces the run directory and nothing else, so an input left elsewhere
    leaves an absolute path in `_spotf_finding.json` and the `.h5` that canonicalising cannot
    reach — and `--compare` reports *"a path survived canonicalising"* on two rows for a
    reason that is about where the file was rather than about the port.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "elsewhere" / "hel1.tif"
    specimen.parent.mkdir()
    specimen.write_bytes(b"II*\0")
    out = tmp_path / "run"

    pr.drive(plugins_dir, out, stage=1, input_image=specimen)

    assert (out / "hel1.tif").read_bytes() == b"II*\0"
    assert str(out / "hel1.tif") in pr.options(pr.STAGES[0], out)


def _stub_that_also(statement):
    """The stub with one extra statement in stage 1's `run`."""
    return (_STUB_MODULE
            .replace("from pyfiji.ij1 import macro",
                     "from pyfiji.ij1 import macro\nfrom pyfiji.ij1.ij import IJ")
            .replace('_record("smFRET Channel Mapping")',
                     f'_record("smFRET Channel Mapping"); {statement}'))


def test_a_row_that_writes_to_the_log_is_not_a_crash(tmp_path, monkeypatch, capsys):
    """`IJ.log` is a plugin's own output surface, not a failure channel.

    Watching `IJ.logs` grow is how ij1's swallowed traceback is caught, but growth **alone**
    is the wrong test: a plugin calling `IJ.log` would be reported as having died and the run
    would exit 1 with nothing wrong. Only ij1's two failure markers count — `Executer.run`'s
    recovery writes `"Exception\\n \\n" + traceback` and `IJ.error` writes `<<error>> `. The
    line still reaches stderr, because a driver that swallows a plugin's output helps nobody.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    (plugins_dir / pr.PLUGIN_DIR / "stub.py").write_text(
        _stub_that_also('IJ.log("30 slices averaged")'), encoding="utf-8")

    assert pr.drive(plugins_dir, tmp_path / "run", stage=1) == 0
    assert "30 slices averaged" in capsys.readouterr().err


def test_an_ij_error_is_a_crash_even_though_nothing_was_raised(tmp_path, monkeypatch):
    """`IJ.error` is how a transcribed command refuses, and it raises nothing at all.

    So a stage that refuses politely would otherwise exit 0 over an empty directory — the
    same indistinguishable-from-success failure the traceback arm exists for.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    (plugins_dir / pr.PLUGIN_DIR / "stub.py").write_text(
        _stub_that_also('IJ.error("smFRET", "no stack")'), encoding="utf-8")

    assert pr.drive(plugins_dir, tmp_path / "run", stage=1) == 1


def test_a_stage_that_needs_the_specimen_says_so_when_it_was_not_given_one(
        tmp_path, monkeypatch, capsys):
    """Stages 1 and 2 send `<run>/hel1.tif`, so omitting `--input` sends a path to nothing.

    Silent until now: the port would fail to open it and ij1's recovery would file that as
    the port's problem. One line puts the operator error where it happened.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))

    assert pr.drive(plugins_dir, tmp_path / "run", stage=1) == 0
    assert "hel1.tif" in capsys.readouterr().err


def test_stage_3_reads_the_specimen_with_no_parameter_naming_it(tmp_path, monkeypatch, capsys):
    """**The correction #135 made**, and it is a refusal rather than the warning above.

    Its two dialog fields are the finding JSON and a frame count, which is why #128's driver
    said stage 3 wanted no image and this test used to assert that. The plugin reads
    `image name` out of the finding JSON (`smFRETAnalyzer.java:265`) and opens it — and the
    masks file it also reads has no committed copy, so getting one means running stage 2, which
    reads the specimen a second time. A command's inputs are not its parameters.

    Fatal rather than warned, because `materialise` cannot start: there is nothing to plant.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"

    assert pr.drive(plugins_dir, out, stage=3) == 2

    message = capsys.readouterr().err
    assert "--input" in message and "hel1.tif" in message
    assert not log.exists(), "the row ran, so the refusal came too late to be one"
    assert not (out / f"{pr.STEM}_spotf_finding.json").exists(), (
        "the refusal has to happen before anything is planted")


def test_the_run_directory_is_printed_once_so_the_two_halves_compose(tmp_path, monkeypatch,
                                                                     capsys):
    """`tools/smfret_reference.js` prints its RUN_DIR; `--compare` takes one. So does this.

    **Through `main` rather than `drive`**, which is where #135 moved the line: `--stage 3`
    derives its masks file by nesting a `drive` of its own, and a `print` inside `drive` put a
    throwaway scratch directory on stdout beside the real one. One run, one line.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    out = tmp_path / "run"
    monkeypatch.setattr(sys, "argv", ["smfret_port_run.py", "--plugins", str(plugins_dir),
                                      "--out", str(out), "--stage", "1"])

    assert pr.main() == 0

    assert capsys.readouterr().out.splitlines() == [str(out)]


# =============================================================================================
# `--per-stage`: three subdirectories of one root, and one round they all agree about
# =============================================================================================

def test_per_stage_writes_one_subdirectory_per_stage_holding_that_stages_own_input(
        tmp_path, monkeypatch):
    """#139's layout, which is the whole of the mode: nothing is ever copied between stages.

    Each subdirectory is what `--stage N` would have written on its own, so the planting rule
    `test_a_stage_gets_only_the_input_it_reads` pins is the rule here too — and the merge the
    comparator does is of *verdicts*, not of files, which is what keeps the two path-bearing
    outputs comparable.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")
    monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                        (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))
    root = tmp_path / "round"

    assert pr.drive_per_stage(plugins_dir, root, specimen) == 0

    assert sorted(p.name for p in root.iterdir()) == ["stage1", "stage2", "stage3"]
    planted = {n: sorted(p.name for p in (root / f"stage{n}").iterdir()
                         if p.name != pr.STAMP) for n in (1, 2, 3)}
    assert planted == {
        1: ["hel1.tif"],
        2: ["hel1.tif", "hel1_mapping.json"],
        3: ["hel1.tif", "hel1_mapping.json", "hel1_spotf_finding.json",
            "hel1_spotf_masks.tif", "hel1_spotf_spots.csv"],
    }


def test_per_stage_runs_each_row_once_and_in_order(tmp_path, monkeypatch):
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")
    monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                        (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))

    pr.drive_per_stage(plugins_dir, tmp_path / "round", specimen)

    assert [line[0] for line in _lines(log)] == [s.label for s in pr.STAGES]


def test_all_three_stages_carry_the_same_stamp(tmp_path, monkeypatch):
    """#139 part 4: one table, one *round*, and the stamp is what makes that checkable.

    Three subdirectories produced hours apart from different port code would merge into one
    green table for a port that never existed in one piece. The stamp is written by the mode
    that produces the layout, so a stage re-run on its own — `--stage N` into the same root —
    lands with no stamp at all and the comparator refuses.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")
    monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                        (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))
    root = tmp_path / "round"

    pr.drive_per_stage(plugins_dir, root, specimen)

    stamps = [(root / f"stage{n}" / pr.STAMP).read_text(encoding="utf-8") for n in (1, 2, 3)]
    assert len(set(stamps)) == 1, "the three stages disagree about the round they are from"
    recorded = dict(line.split("\t") for line in stamps[0].splitlines()[1:] if line)
    assert set(recorded) == {"round", "port_sha256"}
    assert recorded["port_sha256"] == pr.port_digest(plugins_dir)


def test_two_rounds_of_the_same_port_get_different_round_ids(tmp_path, monkeypatch):
    """The digest alone cannot see this, and it is the case the stamp exists for.

    An operator who ran `--per-stage` twice and then mixed a subdirectory from each has two
    directories whose port digests agree — same code, two runs — and whose outputs are from
    two different processes. So the round id is per invocation and not derived from the port.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")
    monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                        (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))

    pr.drive_per_stage(plugins_dir, tmp_path / "a", specimen)
    pr.drive_per_stage(plugins_dir, tmp_path / "b", specimen)

    def rid(root):
        return dict(line.split("\t") for line in
                    (root / "stage1" / pr.STAMP).read_text(encoding="utf-8")
                    .splitlines()[1:] if line)["round"]

    assert rid(tmp_path / "a") != rid(tmp_path / "b")


def test_the_port_digest_moves_with_the_ports_source_and_not_with_its_caches(tmp_path):
    """What the digest is *of*, asserted from both sides — it has to move and it has to not.

    Bytecode and `pytest`'s cache change whenever the port's own suite runs, which happens
    between two stages of one round routinely. A digest that noticed them would refuse
    perfectly good rounds, and the refusal would be about a `.pyc`.
    """
    plugins_dir = tmp_path / "plugins"
    (plugins_dir / pr.PLUGIN_DIR).mkdir(parents=True)
    source = plugins_dir / pr.PLUGIN_DIR / "analyzer.py"
    source.write_text("x = 1\n", encoding="utf-8")

    before = pr.port_digest(plugins_dir)

    cache = plugins_dir / pr.PLUGIN_DIR / "__pycache__"
    cache.mkdir()
    (cache / "analyzer.cpython-310.pyc").write_bytes(b"\0\1\2\3")
    (plugins_dir / pr.PLUGIN_DIR / ".pytest_cache").mkdir()
    (plugins_dir / pr.PLUGIN_DIR / ".pytest_cache" / "lastfailed").write_text("{}", "utf-8")
    assert pr.port_digest(plugins_dir) == before, "a cache moved the port's identity"

    source.write_text("x = 2\n", encoding="utf-8")
    assert pr.port_digest(plugins_dir) != before, "an edit to the port did not move it"


def test_the_port_digest_notices_a_file_that_only_moved(tmp_path):
    """Renaming a module changes the port and changes nothing about any file's bytes.

    So the relative path is digested beside the contents. Without it a port whose two modules
    swapped names would stamp identically to the port before the swap.
    """
    plugins_dir = tmp_path / "plugins"
    (plugins_dir / pr.PLUGIN_DIR).mkdir(parents=True)
    (plugins_dir / pr.PLUGIN_DIR / "a.py").write_text("pass\n", encoding="utf-8")
    before = pr.port_digest(plugins_dir)

    (plugins_dir / pr.PLUGIN_DIR / "a.py").rename(plugins_dir / pr.PLUGIN_DIR / "b.py")

    assert pr.port_digest(plugins_dir) != before


def test_per_stage_without_the_specimen_is_refused_before_anything_runs(tmp_path, monkeypatch,
                                                                        capsys):
    """All three stages read `hel1.tif`, so this is `--stage 3`'s refusal for the whole round.

    Refused up front rather than two stages in, because the two directories a partial round
    leaves behind are exactly the ones the stamp exists to keep out of a table.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    root = tmp_path / "round"

    assert pr.drive_per_stage(plugins_dir, root, None) == 2

    assert "--input" in capsys.readouterr().err
    assert not log.exists(), "a row ran, so the refusal came too late to be one"
    assert not root.exists() or list(root.iterdir()) == []


def test_a_stage_that_fails_does_not_stop_the_other_two(tmp_path, monkeypatch):
    """Which is per-stage mode's whole point: each stage reads the reference's own input.

    A stage 1 that died says nothing about stage 2, so stopping the round there would cost two
    stages' evidence to report one failure. The stamp is written either way — a directory with
    no stamp reads as a vintage problem, and this is not one.
    """
    plugins_dir, log = _stub_install(tmp_path)
    monkeypatch.setenv("SMFRET_STUB_LOG", str(log))
    (plugins_dir / pr.PLUGIN_DIR / "stub.py").write_text(
        _STUB_MODULE.replace('_record("smFRET Channel Mapping")',
                             '_record("smFRET Channel Mapping"); raise ValueError("no stack")'),
        encoding="utf-8")
    specimen = tmp_path / "hel1.tif"
    specimen.write_bytes(b"II*\0")
    monkeypatch.setattr(pr, "derive_masks", lambda run, plugins, image:
                        (run / f"{pr.STEM}{pr.DERIVED}").write_bytes(b"stub"))
    root = tmp_path / "round"

    assert pr.drive_per_stage(plugins_dir, root, specimen) == 1

    assert [line[0] for line in _lines(log)] == [s.label for s in pr.STAGES]
    for n in (1, 2, 3):
        assert (root / f"stage{n}" / pr.STAMP).is_file()


def test_per_stage_and_stage_cannot_both_be_asked_for(tmp_path, monkeypatch):
    """One is a round and the other is one stage of one, so the combination means nothing.

    `argparse`'s own refusal, which exits 2 with a message naming both flags — the same shape
    #128 used to make three-stages-with-planted-inputs unrepresentable rather than discouraged.
    """
    monkeypatch.setattr(sys, "argv", ["smfret_port_run.py", "--plugins", str(tmp_path),
                                      "--out", str(tmp_path / "r"), "--per-stage",
                                      "--stage", "1"])
    with pytest.raises(SystemExit) as exit_code:
        pr.main()
    assert exit_code.value.code == 2


def test_the_driver_imports_nothing_but_the_standard_library_and_pyfiji():
    """ADR 0020's #98 addendum §1, asserted rather than promised in a docstring.

    The driver is the one committed file that exists *for* the port, so it is the one file
    where an import would be easy to write and invisible afterwards.

    **An allowlist rather than a search for `smfret`.** The first version of this scanned
    import lines for that substring, which a port module named anything else walks straight
    past — and `importlib.import_module(name)` has no import line at all. `CONTEXT.md`'s
    sixty-ninth caution is the rule: a control is only a control if something checks it, and
    a control that can only see one spelling of the thing it forbids is checking the
    spelling. So: every module this file imports must be `pyfiji` or standard library, and
    the two dynamic doors must not appear anywhere in it.
    """
    import ast
    import sys as _sys

    source = (ROOT / "tools" / "smfret_port_run.py").read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Attribute) and node.attr in ("import_module", "__import__"):
            pytest.fail(f"the driver reaches a dynamic import door: {ast.dump(node)[:80]}")
        elif isinstance(node, ast.Name) and node.id == "__import__":
            pytest.fail("the driver reaches __import__")

    allowed = set(_sys.stdlib_module_names) | {"pyfiji"}
    assert imported <= allowed, (
        f"the driver imports something that is neither pyfiji nor standard library, which "
        f"is the only way the port could get in: {sorted(imported - allowed)}")


def test_importing_the_driver_pulls_no_plugin_module_into_sys_modules():
    """The runtime half of the check above — what an AST walk cannot see.

    **In a fresh interpreter, because this one is not clean and cannot be.** The tests above
    install a synthetic plugin and click its rows, so `pyfiji._plugins.smFRET.stub` is in
    *this* process's `sys.modules` by the time anything gets here — put there by the tests
    rather than by the driver, which is precisely the confusion a subprocess removes.
    `pyfiji.plugins` imports every plugin under one private parent, so that prefix is a
    complete test rather than a guess at a name.
    """
    import subprocess

    probe = ("import sys; sys.path.insert(0, r'{tools}'); sys.path.insert(0, r'{src}'); "
             "import smfret_port_run; "
             "print([m for m in sys.modules if m.startswith('pyfiji._plugins.')])").format(
                 tools=ROOT / "tools", src=ROOT / "src")
    result = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]", (
        f"importing the driver imported a plugin: {result.stdout.strip()}")


def test_the_driver_names_no_absolute_path():
    """`--plugins` is an argument because a checkout must not know where the port lives."""
    source = (ROOT / "tools" / "smfret_port_run.py").read_text(encoding="utf-8")
    assert not sr._PATHISH.search(source.encode("utf-8"))
