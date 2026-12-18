"""`File ▸ Import ▸ Image Sequence…` — the *sequence*, against Fiji's own answers (#41).

Every number here comes out of a committed TSV rather than out of this file, because a
reference nobody diffs against is not evidence. Two references are in play and they were
written by different tickets for different questions:

  * `zproject-source.tsv` (#35) — the 17 source-plane digests in Fiji's own order. A max
    projection is order-independent, so this is the *only* asset that can catch a wrong
    slice order, and #35 wrote it for exactly that reason.
  * `import-*.tsv` (#41) — the four cases where two plausible transcriptions of #35's
    outcome disagree: `start=3`'s inverted reference size, the regex route to the same
    seventeen slices with an empty Log, `getFilteredList`'s non-exclusive regex arm, and
    the slice-label chain.

**The sweep is driven through macro options, and the reference used
`FolderOpener.open(path, options)`.** That is deliberate and the difference is one key:
`setOptions` reads `bitdepth=` where the dialog reads the `Type:` choice
(`FolderOpener.java:93` against `:581,612-613`), and everything else — `filter`, `start`,
`step`, `count`, `scale` — is spelled the same on both doors. The macro door is the one a
teammate's macro takes, so it is the one asserted; the `bitdepth=32` row is the one case
that cannot be replayed and it gets its own test.

Anything needing the team's folder skips when the folder is absent, as
`tests/test_convert.py` does — it is a private specimen folder no checkout carries, so
`tools/fixture.py` resolves it from `PYFIJI_FIXTURE_DIR` or `fixture.local` and is
`None` when neither says where it is.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import fixture

from pyfiji.ij1 import executer, folder_opener as fo, image_plus, macro, menus, opener
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

FOLDER = fixture.folder()


def rows(name):
    """One reference TSV as a list of dicts, keyed by its own header."""
    lines = (WAYFINDER / name).read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]


def quirk(what):
    for row in rows("import-quirks.tsv"):
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


@pytest.fixture(autouse=True)
def _clean():
    """Every test starts with no macro options, an empty Log and a show listener.

    The listener matters: `_finish` calls `imp.show(...)` on the click path, and
    `ImagePlus.show` raises rather than no-opping when nothing is installed — which is
    the guard #39 added and the reason a test that forgets this fails loudly.
    """
    IJ.logs.clear()
    macro.set_options(None)
    prev_listener = image_plus.show_listener
    shown = []
    image_plus.show_listener = lambda imp: shown.append(imp) or object()
    yield shown
    macro.set_options(None)
    image_plus.show_listener = prev_listener


def _needs_folder():
    why = fixture.absent(FOLDER)
    if why:
        pytest.skip(why)


def _import(options):
    macro.set_options(options)
    return fo.FolderOpener().run("")


# ---------------------------------------------------------------------------
# The menu the row lives in — 53 rows, 12 of them ij1's
# ---------------------------------------------------------------------------

def test_the_import_submenu_is_the_53_rows_fiji_shows(app):
    """`docs/wayfinder/import-menu.tsv`, every row, in order, with its kind — against a
    `MainWindow` built on this desktop's install.

    ij1's twelve come from the vendored `IJ_Props.txt` through `addSubMenu`'s own loop,
    reached by `getMenu("File>Import", true)` at `Menus.java:118` — one of the 26 such
    calls the port makes.

    **The other forty-one are Fiji's, and until
    [#236](https://github.com/aseeber/PyFiji/issues/236) they were replayed out of the file
    this test compares against** — so 41 of these 53 comparisons were the reference against
    itself, which is `CONTEXT.md`'s hundred-and-fourteenth caution and
    [#197](https://github.com/aseeber/PyFiji/issues/197)'s finding. They are not replayed
    now: `install_jar_plugins` reads them out of the install's own `plugins.config` lines
    and `fiji_bridge.install` appends the last two, both from inside `MainWindow`, so all 53
    are a comparison between PyFiji's build and Fiji's measured bar.

    A separator is `"-"` and everything else is its own label — including `QuickPALM`,
    which is one of Fiji's nested submenus and is a `Menu` in the tree, so a label is only
    ever a label.
    """
    import fiji_rows

    fiji_rows.needs_install()
    fiji_rows.build()
    live, want = fiji_rows.against_the_install("File > Import")
    assert live == want
    # The measurement's own count, so the number this module prints does not move with an
    # install that has drifted — #168's lesson, where a removal that shrank a printed count
    # read as a regression for three weeks.
    assert len(fiji_rows.measured("File > Import")) == 53


def test_ij1s_twelve_rows_come_from_the_props_table_and_not_from_a_list():
    """The first twelve rows of the measurement are `import01`-`import12` verbatim, so
    the label *and* the class are the file's.

    The trailing spaces are the check that matters: six of the twelve end in one and
    `addPluginItem` strips nothing, so a table that tidied them would silently break
    the labels-as-keys mechanism this module's docstring warns about.
    """
    measured = rows("import-menu.tsv")[:12]
    parsed = menus.props_rows("Import")
    assert len(parsed) == 12
    for row, (label, _token, _shift, class_name) in zip(measured, parsed, strict=False):
        assert label == row["label"]
        assert row["props_value"].startswith(f'"{label}"')
        assert class_name and class_name in row["props_value"]
    assert [r["label"] for r in measured[2:8]] == [
        "LUT... ", "Text Image... ", "Text File... ", "Results... ", "Table... ",
        "URL..."]


def test_the_forty_one_fiji_rows_have_no_props_value_at_all():
    """Which is what makes "Fiji injected this row" a subtraction and not a claim, and
    what makes them unrefusable by class — the same absence `Image ▸ Stacks`'s last
    seven have, at six times the size."""
    injected = rows("import-menu.tsv")[12:]
    assert len(injected) == 41
    assert all(row["props_value"] == "" for row in injected)
    assert sum(row["kind"] == "separator" for row in injected) == 3
    assert sum(row["kind"] == "submenu" for row in injected) == 1


def test_the_survey_tools_menu_pane_is_green_and_the_suite_is_what_runs_it(capsys):
    """`tools/import_survey.py --check --pane menu`, driven from here because nothing did.

    It was red for three weeks and its three mismatches had two different causes
    ([#168](https://github.com/aseeber/PyFiji/issues/168)). Two were **progress figures
    typed into a fidelity instrument**, so they went stale as the work landed rather than
    when anything broke: `URL...` was built by #56 and never added to the expectation, and
    #147 moved `Results... ` and `Table... ` onto `NeedsMechanism` where a hand-rolled
    `is not NotBuilt` counted them as built. The third is older — `row count` compared the
    live menu against Fiji's 53 from **#68** on, the commit where `add_menu_bar` began
    building the vendored floor instead of reading a hand-listed table of all 53.

    None of that was visible to the suite, because no test ran the tool. This is that
    test, and it is the `menu` pane only: the other three need the team's folder, and the
    whole point of this one is that a bare checkout can run it.

    It asserts no count. The tool prints the built/refused partition and asserts none of
    it either — a build ticket is supposed to move those numbers, and a number a build
    ticket moves does not belong in a gate.
    """
    import import_survey

    assert import_survey.main(["--check", "--pane", "menu"]) == 0
    out = capsys.readouterr().out
    assert "all 12 vendored rows identical, in order" in out
    assert "printed, not asserted" in out


def test_the_built_refused_split_has_one_home_and_the_tool_does_not_reimplement_it():
    """`pane_menu` asks `command_survey.is_built` and names no refusal class itself.

    Read off the **AST** and not the text, because the tool's docstring has to *quote* the
    predicate it removed in order to explain it — the same reason
    `docs/agents/issue-tracker.md` spells a damaged byte sequence by codepoint rather than
    writing it out: a document about a defect must not contain the defect where something
    sweeping for it can see it.

    The ratchet is on the second tool rather than the first because
    [#141](https://github.com/aseeber/PyFiji/issues/141) fixed `command_survey` and left
    this one standing, and because a class-level test only agrees about one of these twelve
    by coincidence: `URL...` is answered by `is_built`'s per-arm rung, `url_opener` declaring
    `BUILT_LABELS` because it registers 38 labels through two doors, so the day an arm is
    registered before it is built the class-level half calls it built.
    """
    import ast

    tools = pathlib.Path(__file__).resolve().parent.parent / "tools"
    source = (tools / "import_survey.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(source))
              if isinstance(n, ast.FunctionDef) and n.name == "pane_menu")
    named = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
    assert not named & {"NotBuilt", "NeedsMechanism", "NotIj1", "NoFaithfulForm"}, (
        "pane_menu names a refusal class again; the split belongs to "
        "command_survey.is_built")
    reached = {ast.unparse(n) for n in ast.walk(fn)
               if isinstance(n, (ast.Call, ast.Attribute))}
    assert "command_survey.is_built(entry[0], row['label'])" in reached
    # And the *vocabulary* has one home too, or a fifth refusal class would be invisible
    # here while `command_survey` counted it.
    assert "command_survey.REFUSALS" in reached


# ---------------------------------------------------------------------------
# getFilteredList — the arm that is not an else
# ---------------------------------------------------------------------------

def test_every_filter_case_in_the_reference_comes_back_the_same():
    """`docs/wayfinder/import-filter.tsv`, all eleven rows.

    The load-bearing one is `regex bare, legacy`: `matches("green_cam0")` is false for
    every name, and eighteen survive anyway through the substring arm on the
    paren-stripped filter. A transcription written as `if isRegex: … else: …` returns
    `None` there and errors.
    """
    _needs_folder()
    names = fo.trim_file_list(fo._listing(FOLDER))
    for row in rows("import-filter.tsv"):
        filter_text = None if row["filter"] == "<null>" else \
            row["filter"][1:row["filter"].rindex("]")]
        title = None if row["title"] == "<null>" else row["title"]
        got = fo.get_filtered_list(list(names), filter_text, title)
        if row["kept"] == "null":
            assert got is None, row["case"]
            continue
        assert got is not None, row["case"]
        assert len(got) == int(row["kept"]), row["case"]
        assert got == row["names"].split(","), row["case"]


def test_the_regex_arm_adds_a_test_rather_than_replacing_one():
    """The rule, isolated from the fixture folder so it is readable as a rule.

    `(abc)` is a regex *and* a substring test for `abc`; `(a.c)` matches `abc` by regex
    where the substring `a.c` does not. Legacy turns the regex half into a whole-string
    match and leaves the substring half alone, which is the whole finding.
    """
    names = ["abc.tif", "xabcx.tif", "zzz.tif"]
    assert fo.get_filtered_list(list(names), "(a.c)", "T") == ["abc.tif", "xabcx.tif"]
    # Legacy needs the **whole** name, and the surviving substring arm is testing the
    # paren-stripped `a.c` literally — which appears in none of these. So legacy
    # `(a.c)` keeps nothing, where non-legacy keeps two.
    assert fo.get_filtered_list(list(names), "(a.c)", "T(legacy)") is None
    assert fo.get_filtered_list(list(names), "(abc\\.tif)", "T(legacy)") == ["abc.tif"]
    # And this is why the measured `regex bare, legacy` keeps eighteen rather than
    # nothing: `green_cam0` fails `matches` on every name and then succeeds as a
    # literal substring. The fall-through is the whole finding.
    assert fo.get_filtered_list(["a_green_cam0.pgm", "zz.pgm"], "(green_cam0)",
                                "T(legacy)") == ["a_green_cam0.pgm"]
    # `()` is length 2, so it strips to the empty regex — false from `containsRegex`,
    # and then `"" in name` keeps everything.
    assert fo.get_filtered_list(list(names), "()", "T") == names
    # **`replaceAll(...).length()!=length()` is not a search**, and this is the only
    # input that shows it: `x*` matches the empty string at every position, so deleting
    # every match changes no length and `containsRegex` reports **false**. A
    # `re.search` in its place returns true. `q` appears in none of these names, so the
    # pattern can *only* ever match empty and the literal `q*` fails the substring arm
    # too — which is what `()` above hides, since `"" in name` is always true. `x*`
    # would not do: it deletes the real `x`s in `xabcx.tif` and changes that length.
    assert fo.contains_regex("abc.tif", "q*", False) is False
    assert fo.get_filtered_list(list(names), "(q*)", "T") is None
    # A malformed regex is swallowed and returns true, so nothing is dropped.
    assert fo.get_filtered_list(list(names), "([)", "T") == names
    # `""` and `"*"` both become no filter; `"*"` is not a glob.
    assert fo.get_filtered_list(list(names), "*", "T") == names
    assert fo.get_filtered_list(list(names), "", "T") == names
    assert fo.get_filtered_list(None, "abc", "T") is None


def test_a_null_title_copies_the_list_and_a_real_one_does_not():
    """`:651-656`, and the sense is the surprising way round: the call that can report
    an error is the one that mutates its input. The import passes a plugin name."""
    given = ["a.tif", "b.png"]
    fo.get_filtered_list(given, "tif", None)
    assert given == ["a.tif", "b.png"]                  # untouched
    # With a title ij1 nulls entries in place. PyFiji builds a new list either way —
    # the *observable* difference is only that ij1's caller must not reuse the array,
    # so what is asserted is that neither call corrupts the input.
    fo.get_filtered_list(given, "tif", "T")
    assert given == ["a.tif", "b.png"]


# ---------------------------------------------------------------------------
# The sort, the title, the parent
# ---------------------------------------------------------------------------

def test_sort_numerically_matches_fiji_on_all_three_measured_cases():
    """`import-quirks.tsv`'s three `sortNumerically` rows.

    The fixture folder cannot test this — five-digit z values make numeric and lexical
    order agree, and #35 measured them agreeing. These three separate the per-ordinal
    padding from a plain zero-pad, and cover a digitless name and a leading digit.
    """
    cases = {
        "sortNumerically per-ordinal padding": ["a1b22.pgm", "a11b2.pgm",
                                                "a2b111.pgm"],
        "sortNumerically with a digitless name": ["nodigits.pgm", "z9.pgm", "z10.pgm"],
        "sortNumerically leading digits": ["1.pgm", "10.pgm", "2.pgm"],
    }
    for what, given in cases.items():
        want = [s.strip() for s in quirk(what).strip("[]").split(",")]
        assert fo.sort_numerically(given) == want, what


def test_the_padding_is_per_ordinal_and_the_rank_is_case_insensitive():
    """The two halves of the sort, each on its own.

    `Tools.rank` uses `compareToIgnoreCase` (`Tools.java:308`), which nothing about
    `sortNumerically`'s name suggests and which no measured case above reaches. The
    comparator is stable, so names that fold equal keep their input order.
    """
    assert fo.padded_names(["a1b22", "a11b2", "a2b111"]) == ["a01b022", "a11b002",
                                                             "a02b111"]
    assert fo.padded_names(["nodigits", "z9", "z10"]) == ["nodigits", "z09", "z10"]
    assert fo.padded_names([]) == []
    assert fo.sort_numerically(["B.tif", "a.tif"]) == ["a.tif", "B.tif"]
    # Stable on a fold-equal pair: input order survives.
    assert fo.sort_numerically(["B.tif", "b.tif"]) == ["B.tif", "b.tif"]
    assert fo.rank(["b", "a", "C"]) == [1, 0, 2]
    # And the comparator's **length** tail, which no case above reaches: one name a
    # prefix of the other. `compareToIgnoreCase` walks to the shorter length and then
    # compares lengths, so the prefix sorts first however the input was ordered — a
    # comparator returning 0 there would leave a stable sort echoing the input.
    assert fo.rank(["z1.pgm.bak", "z1.pgm"]) == [1, 0]
    assert fo.sort_numerically(["z1.pgm.bak", "z1.pgm"]) == ["z1.pgm", "z1.pgm.bak"]


def test_trim_title_matches_fiji_on_all_five_measured_cases():
    """`import-quirks.tsv`'s five `trimTitle` rows, including `C:\\` → `C`.

    The two folder rows are keyed on `fixture.redacted()` and not on the live path,
    for two reasons that happen to point the same way: the reference records the
    redacted spelling, and this test runs on machines that have no folder at all.
    `trimTitle` returns the last path component either way, so the redacted key
    measures exactly what the absolute one did.
    """
    for what, given in (("trimTitle", fixture.redacted()),
                        ("trimTitle trailing slash", fixture.redacted() + "/"),
                        ("trimTitle backslashes", "C:\\a\\b\\"),
                        ("trimTitle drive only", "C:\\"),
                        ("trimTitle no separator", "plain")):
        assert fo.trim_title(given) == quirk(what), what
    # **One** separator, not every one — and a doubled one makes the difference
    # visible: after stripping a single `/` the last separator is the final character,
    # so everything after it is the empty string. `rstrip` in its place would answer
    # `b`. Not in the reference because no real path has it; read from `:488-489`,
    # where `substring(0, length()-1)` removes exactly one character.
    assert fo.trim_title("C:/a/b//") == ""
    assert fo.trim_title("C:/a/b/") == "b"


def test_the_parent_retry_is_null_at_a_root_and_not_the_working_directory():
    """`File.getParent()` is lexical and `null` at a root, where `os.path.dirname`
    gives `""` — which would then be *listed*, importing the working directory."""
    assert fo._parent("C:/a/b/") == "C:/a"
    assert fo._parent("C:/a/b") == "C:/a"
    assert fo._parent("C:/") is None
    assert fo._parent("C:") is None
    assert fo._parent("plain") is None


# ---------------------------------------------------------------------------
# open_temp_image — null for a non-image, all READER_TYPES dispatched
# ---------------------------------------------------------------------------

def test_a_non_image_is_none_and_a_missing_reader_raises(tmp_path):
    """#41's choice, and the reason the fixture folder imports at all.

    `run_args.json` is `TEXT` and `zstack_index.csv` is `TABLE`; `openImage` returns
    null for both, so the import skips them. All eleven `READER_TYPES` are now in
    `TRANSCRIBED_TYPES`, so `open_temp_image` routes every reader format to `open_image`
    without raising a missing-reader `NotTranscribed`.
    """
    (tmp_path / "run_args.json").write_text('{"exposures": 1000, "cam": 0}')
    (tmp_path / "zstack_index.csv").write_text("z,mean,max\n1,2,3\n")
    (tmp_path / "notes.lut").write_bytes(b"\x00" * 20)
    assert opener.get_file_type(tmp_path / "run_args.json") == opener.TEXT
    assert opener.get_file_type(tmp_path / "zstack_index.csv") == opener.TABLE
    for name in ("run_args.json", "zstack_index.csv", "notes.lut"):
        assert opener.open_temp_image(str(tmp_path), name) is None, name

    # All eleven `READER_TYPES` (including DICOM/TIFF_AND_DICOM since B37-4) are now in
    # `TRANSCRIBED_TYPES`; a truncated stub `.dcm` routes to `dicom.open_dicom` and returns
    # `None` rather than raising `NotTranscribed`.
    assert opener.READER_TYPES <= opener.TRANSCRIBED_TYPES
    (tmp_path / "scan.dcm").write_bytes(b"\x00" * 128 + b"DICM")
    assert opener.open_temp_image(str(tmp_path), "scan.dcm") is None
    assert issubclass(opener.NotTranscribed, NotTranscribed)

    # And a PGM comes back, with the empty slice label that decides the import's own.
    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    imp = opener.open_temp_image(str(tmp_path), "a.pgm")
    assert imp is not None and imp.slice_labels == [""]


def test_open_temp_image_handles_all_reader_types_and_skips_non_images(tmp_path, monkeypatch):
    """Regression: all `READER_TYPES` route to `open_image` without `NotTranscribed`; non-images return `None`."""
    assert opener.READER_TYPES == opener.TRANSCRIBED_TYPES
    sentinel = object()
    dispatched = []

    def fake_open_image(path, silent_mode=True):
        dispatched.append((path.name, silent_mode))
        return sentinel

    monkeypatch.setattr(opener, "open_image", fake_open_image)
    monkeypatch.setattr(opener, "_try_extra_readers", lambda _path: None)

    for ftype in sorted(opener.READER_TYPES):
        monkeypatch.setattr(opener, "get_file_type", lambda _path, ft=ftype: ft)
        assert opener.open_temp_image(str(tmp_path), f"sample_{ftype}.dat") is sentinel

    assert len(dispatched) == len(opener.READER_TYPES)
    assert all(silent for _, silent in dispatched)

    dispatched.clear()
    for ftype in (opener.LUT, opener.ROI, opener.OJJ, opener.TABLE,
                  opener.TEXT, opener.UNKNOWN, opener.RAW):
        monkeypatch.setattr(opener, "get_file_type", lambda _path, ft=ftype: ft)
        assert opener.open_temp_image(str(tmp_path), f"sidecar_{ftype}.bin") is None

    monkeypatch.setattr(opener, "get_file_type", lambda _path: opener.JAVA_OR_TEXT)
    assert opener.open_temp_image(str(tmp_path), "Macro.ijm") is None
    assert opener.open_temp_image(str(tmp_path), "notes.txt") is sentinel
    assert dispatched == [("notes.txt", True)]


# ---------------------------------------------------------------------------
# The label chain
# ---------------------------------------------------------------------------

def test_a_multi_page_file_appends_its_own_label_up_to_fifteen_characters(tmp_path):
    """`:343-349`, the arm the fixture folder can only reach through its fallback.

    For `stackSize>1` the label-replacement branch is skipped entirely and each slice
    gets `label + ":" + <its own slice label>` — but **only when that label is 15
    characters or fewer**; longer, and it is `label + ":" + <slice number>`. The
    deconvolved TIFF in the team's folder has null labels, so `start=3` measures the
    numeric fallback and nothing measures the bound. An ij1-header TIFF written here
    carries one label of each length, which is the only way to separate `<=15` from
    `<15`.
    """
    import numpy as np
    import tifffile

    arr = np.array([[[1, 2]], [[3, 4]]], dtype=np.uint16)
    tifffile.imwrite(tmp_path / "pair.tif", arr, imagej=True,
                     metadata={"Labels": ["fifteen_chars__", "sixteen_chars___"]})
    imp = _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert imp.stack_size() == 2
    assert imp.slice_labels == ["pair.tif:fifteen_chars__", "pair.tif:2"]


def test_the_slice_label_chain_link_by_link_as_fiji_reported_it():
    """`docs/wayfinder/import-labels.tsv`.

    The blank labels are **PGM's** doing: `PGM_Reader.openFile` writes
    `addSlice("", ip)`, and `useInfo("")` is true, so `FolderOpener` throws the file
    name away for the empty string. Every link is checked because a `""`, a `None` and
    a dropped column print identically — which is how #35's blank column read as
    "labels are empty" for a whole ticket.
    """
    _needs_folder()
    link = {row["link"]: row["value"] for row in rows("import-labels.tsv")}
    imp = opener.open_temp_image(str(FOLDER), "z35000_green_cam0.pgm")
    assert link["openTempImage getTitle()"] == "[z35000_green_cam0.pgm] len=21"
    assert imp.title == "z35000_green_cam0.pgm"
    assert link["getProperty(Info)"] == "<null>" and imp.info is None
    assert link["getProp(Slice_Label)"] == "<null>" and imp.slice_label_prop is None
    assert link["getStack().getSliceLabel(1)"] == "[] len=0"
    assert fo._slice_label(imp, 1) == ""
    # The branch that discards the name, evaluated rather than predicted.
    assert link['useInfo("")'] == "[true] len=4" and fo.use_info("") is True
    assert link["useInfo(null)"] == "[false] len=5" and fo.use_info(None) is False
    assert link['useInfo("Software x")'] == "[false] len=5"
    assert fo.use_info("Software x") is False
    assert fo.use_info("ImageDescription y") is False


# ---------------------------------------------------------------------------
# The sweep — every case in import-sequence.tsv
# ---------------------------------------------------------------------------

#: The reference's own options string, respelled for the macro door. `bitdepth=32` has
#: no macro-door equivalent (the dialog reads `Type:`), so it is absent here and gets
#: its own test below.
SWEEP = {
    "filter only": "filter=green_cam0 sort",
    "start=3": "filter=green_cam0 start=3 sort",
    "start=2": "filter=green_cam0 start=2 sort",
    "step=2": "filter=green_cam0 step=2 sort",
    "count=5": "filter=green_cam0 count=5 sort",
    "start=2 count=3 step=2": "filter=green_cam0 start=2 count=3 step=2 sort",
    "start=999": "filter=green_cam0 start=999 sort",
    "no filter": "sort",
    "regex .pgm suffix": "filter=(green_cam0\\.pgm$) sort",
}


@pytest.mark.parametrize("case", list(SWEEP))
def test_every_sweep_case_matches_fiji(case):
    """`docs/wayfinder/import-sequence.tsv` — count, size, depth, range, title, both
    end labels, and **the Log**.

    The Log is the point. `filter only` and `regex .pgm suffix` agree on all nine other
    columns and differ only in whether a file was skipped, so a PyFiji that reached
    seventeen by filtering harder passes everything except this.
    """
    _needs_folder()
    want = {row["case"]: row for row in rows("import-sequence.tsv")}[case]
    imp = _import(f"dir=[{FOLDER.as_posix()}] {SWEEP[case]}")
    assert imp is not None
    assert imp.stack_size() == int(want["slices"])
    assert (imp.width, imp.height) == (int(want["w"]), int(want["h"]))
    assert imp.bit_depth() == int(want["bitDepth"])
    lo, hi = imp.display_range()
    assert (lo, hi) == (float(want["dispMin"]), float(want["dispMax"]))
    assert imp.title == want["title"]
    assert f"[{imp.slice_labels[0]}] len={len(imp.slice_labels[0])}" == want["label1"]
    last = imp.slice_labels[-1]
    assert f"[{last}] len={len(last)}" == want["labelLast"]
    want_log = [] if want["log"].strip() in ("", "(empty)") else [
        s.strip() for s in want["log"].split("|") if s.strip()]
    assert IJ.logs == want_log


def test_start_3_inverts_which_files_are_the_wrong_size():
    """The case that separates *reproducing the skip* from *reproducing its outcome*.

    The main loop takes its reference size from `list[start-1]` (`:257-258`), not from
    the dimension loop, so at `start=3` the deconvolved TIFF becomes the reference and
    the fifteen PGMs after it are skipped — with the expected/found pair the other way
    round in every Log line. Its two slices also exercise the `stackSize>1` label arm,
    which is the only place a file name survives into a label.
    """
    _needs_folder()
    imp = _import(f"dir=[{FOLDER.as_posix()}] filter=green_cam0 start=3 sort")
    assert imp.stack_size() == 2 and (imp.width, imp.height) == (2048, 2048)
    assert imp.slice_labels == ["z35250_green_cam0_l12decon.tif:1",
                                "z35250_green_cam0_l12decon.tif:2"]
    assert len(IJ.logs) == 15
    assert all("2048x2048 expected, 4302x2862 found" in line for line in IJ.logs)


def test_the_seventeen_source_planes_are_fijis_own_bytes_in_fijis_own_order():
    """`zproject-source.tsv` (#35), which is the only asset that can catch a wrong
    order: a max projection is order-independent, so the projected pixels are the same
    whatever order the slices arrived in."""
    _needs_folder()
    want = [row["planeMd5"] for row in rows("zproject-source.tsv")]
    imp = _import(f"dir=[{FOLDER.as_posix()}] filter=green_cam0 sort")
    got = [hashlib.md5(imp.planes.plane(0, z, 0).tobytes()).hexdigest()
           for z in range(imp.n_slices)]
    assert got == want


def test_the_whole_folder_is_a_plain_68_slice_stack_and_not_a_hyperstack():
    """Four channel/camera combos in the folder and `FolderOpener` never calls
    `setDimensions`, so importing it whole gives one z axis of 68 — 71 entries less two
    sidecars that fail to open and one file skipped for its size. Two different skip
    reasons from the same loop, and only one of them logs."""
    _needs_folder()
    imp = _import(f"dir=[{FOLDER.as_posix()}] sort")
    assert imp.stack_size() == 68
    assert imp.dimensions() == (4302, 2862, 1, 68, 1)
    assert not imp.is_hyperstack()
    assert len(IJ.logs) == 1                     # the size skip; the sidecars are mute


def test_the_type_choice_is_refused_where_fiji_builds_a_contradictory_stack():
    """The one sweep row that cannot be replayed through the macro door, and the reason.

    Fiji's `bitdepth=32` came back as 17 slices reporting **32-bit** over unconverted
    16-bit planes, because `stack.setBitDepth` is advisory: `ImageStack.getProcessor`
    dispatches on the pixel array's runtime type. ADR 0007 makes that unrepresentable,
    so PyFiji refuses and names the measurement.
    """
    _needs_folder()
    want = {row["case"]: row for row in rows("import-sequence.tsv")}["bitdepth=32"]
    assert want["slices"] == "17" and want["bitDepth"] == "32"
    macro.set_options(f"dir=[{FOLDER.as_posix()}] filter=green_cam0 type=32-bit sort")
    with pytest.raises(NotTranscribed) as e:
        fo.FolderOpener().run("")
    msg = str(e.value)
    assert "is 16-bit where the stack is 32-bit" in msg
    assert "`Type:` asked for 32-bit" in msg
    assert "ImageStack.getProcessor" in msg


def test_the_preference_is_written_only_by_a_click_and_only_in_the_session(tmp_path):
    """`:161-162`, guarded by `arg==null && !isMacro` — so neither scripted door
    reaches it, which is why the reference run left the key untouched.

    ADR 0011 keeps the write in the session either way. The divergence is smaller here
    than for `.zproject.method`: this key is written *after* a successful open rather
    than by the dialog, so a cancelled import never had a value to lose.
    """
    from pyfiji.ij1 import prefs

    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    before = prefs.get(prefs.IMPORT_SEQUENCE_DIR)
    # Under macro options: not written.
    _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert prefs.get(prefs.IMPORT_SEQUENCE_DIR) == before
    # With a path as the argument: not written either.
    fo.FolderOpener().run(str(tmp_path))
    assert prefs.get(prefs.IMPORT_SEQUENCE_DIR) == before
    assert quirk("import.sequence.dir at entry") == quirk("import.sequence.dir at exit")


def test_the_escape_flag_is_reset_before_the_loop_and_polled_inside_it(tmp_path,
                                                                       monkeypatch):
    """Two sites, and the first is why a test cannot simply pre-set the flag.

    `IJ.resetEscape()` runs at `:195`, *before* either loop, so a stale Escape left by
    an earlier command cannot cancel an import — which is the behaviour, and the
    reason the obvious version of this test passed for the wrong reason. The poll
    itself is at `:372`, **after** a slice has been added and after the `count>=nFiles`
    test, so an interrupted import keeps what it already read.
    """
    for i in range(4):
        (tmp_path / f"z{i}.pgm").write_bytes(b"P5\n2 1\n255\n" + bytes([i, i]))
    # `IJ.beeps` is a counter on the shared singleton, so it is read as a delta —
    # every other test in the suite contributes to it.
    beeps = IJ.beeps
    IJ.set_escape_pressed()
    imp = _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert imp.stack_size() == 4                 # the reset at `:195` cleared it
    assert IJ.beeps == beeps

    # Now fire it from inside the loop, which is the only way it can be seen.
    IJ.logs.clear()
    calls = []
    monkeypatch.setattr(IJ, "escape_pressed", lambda: bool(calls.append(1)) or True)
    imp = _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert imp.stack_size() == 1                 # one added, then the poll broke out
    assert IJ.beeps == beeps + 1 and len(calls) == 1


def test_a_folder_with_no_openable_image_is_ij1s_own_error(tmp_path):
    """`:216-221`, and it is the dimension loop's one live product: `width==0` is how
    "this folder has no images" is detected, since the size it computes is then thrown
    away by the main loop."""
    (tmp_path / "notes.json").write_text('{"a": 1, "b": 2, "c": 3}')
    assert _import(f"dir=[{tmp_path.as_posix()}] sort") is None
    assert any("does not appear to contain" in line for line in IJ.logs), IJ.logs
    assert any("Import>Image Sequence" in line for line in IJ.logs), IJ.logs


def test_a_missing_directory_takes_the_parent_and_says_so_when_there_is_none(tmp_path):
    """`:146-158` — `File.list()` is null for a missing path *and* for a plain file, and
    both take the retry. So dragging a file in imports its folder."""
    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    # A plain file as the directory: the parent is adopted.
    plugin = fo.FolderOpener()
    macro.set_options(f"dir=[{(tmp_path / 'a.pgm').as_posix()}] sort")
    imp = plugin.run("")
    assert imp is not None and imp.stack_size() == 1
    assert plugin.directory.rstrip("/") == tmp_path.as_posix()
    # No parent at all: ij1's own error, and it names the path it could not find.
    IJ.logs.clear()
    assert fo.FolderOpener().run("Q:/") is None
    assert any("Directory not found: Q:/" in line for line in IJ.logs), IJ.logs


def test_the_directory_keeps_a_trailing_separator(tmp_path):
    """`:159-160` appends `/` when the directory has neither separator at its end.

    In ij1 the line is load-bearing twice over, because every path below it is built by
    **string concatenation** — `directory+list[i]` at `:166` and `:275`. Here it is not:
    `pathlib` joins correctly either way, so the only thing the line still decides is the
    value of `directory` itself — which `Prefs.set` stores (`:162`) and every refusal
    message prints. Asserted on that, because a mutation removing the append changed no
    pixel and no title.
    """
    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    plugin = fo.FolderOpener()
    macro.set_options(f"dir=[{tmp_path.as_posix()}] sort")     # no trailing separator
    assert plugin.run("") is not None
    assert plugin.directory == tmp_path.as_posix() + "/"
    # And one already ending in a separator is left alone rather than doubled.
    plugin2 = fo.FolderOpener()
    macro.set_options(f"dir=[{tmp_path.as_posix()}/] sort")
    assert plugin2.run("") is not None
    assert plugin2.directory == tmp_path.as_posix() + "/"


def test_an_eight_bit_import_keeps_slice_ones_range_and_not_the_stacks(tmp_path):
    """`:378-379` sets the range **only** for 16- and 32-bit, which is not "no range".

    An 8-bit stack keeps whatever `ImageStack.addSlice` recorded from its *first* slice
    (`ImageStack.java:60-63`) and `getProcessor` applies it to every one — and for a
    `ByteProcessor` that is the fixed `0..255` of its field initialisers, since it has
    no `findMinAndMax` behind `getMin` (#29 pinned that). So the visible rule is
    `0..255` whatever the pixels are, where a 16-bit import of the same folder would
    have got the accumulated extent.

    Written because the guard survived a mutation to `if True`: every case asserting a
    display range was 16-bit, so nothing had ever watched the other arm.
    """
    for i, body in enumerate((b"\x01\x02", b"\x03\x04")):
        (tmp_path / f"z{i}.pgm").write_bytes(b"P5\n2 1\n255\n" + body)
    imp = _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert imp.bit_depth() == 8
    assert imp.display_range() == (0.0, 255.0)
    # And the 16-bit arm on the same shape of folder, for the contrast: a maxval above
    # 255 makes PGM_Reader return 16-bit, and then the accumulated extent is kept.
    for i, body in enumerate((b"\x00\x64", b"\x03\xe8")):
        (tmp_path / f"w{i}.pgm").write_bytes(b"P5\n2 1\n65535\n" + body)
    (tmp_path / "z0.pgm").unlink()
    (tmp_path / "z1.pgm").unlink()
    imp = _import(f"dir=[{tmp_path.as_posix()}] sort")
    assert imp.bit_depth() == 16
    assert imp.display_range() == (0.0, 1000.0)


def test_the_calibration_reaching_the_stack_is_a_copy(tmp_path):
    """`:408` is `imp2.setCalibration(cal)` and ij1's `setCalibration` stores
    `cal.copy()` — so the finished stack does not share a `Calibration` with the file
    the loop happened to read first.

    Unobservable through pixels, because every calibration in evidence is the default
    `1,1,1,pixel` and `:405-407`'s adopt-the-width rule therefore never fires. Asserted
    on the objects instead, which is what the copy actually guarantees: the plugin's own
    `_calibration` still points at the first opened file's, and `imp2`'s must not be the
    same object. Written because the mutation that shares it survived.
    """
    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    macro.set_options(f"dir=[{tmp_path.as_posix()}] sort")
    plugin = fo.FolderOpener()
    imp = plugin.run("")
    assert imp.calibration is not plugin._calibration
    assert imp.calibration == plugin._calibration        # equal, not identical


def test_the_command_reaches_a_stack_window_through_show(tmp_path):
    """The Destination's own shape, minus the projection: the click path ends in
    `imp.show(time)` (`:445`) and the listener is what puts a window on screen."""
    for i in range(3):
        (tmp_path / f"z{i}.pgm").write_bytes(b"P5\n2 1\n255\n" + bytes([i, i]))
    shown = []
    image_plus.show_listener = lambda imp: shown.append(imp) or object()
    macro.set_options(f"dir=[{tmp_path.as_posix()}] sort")
    plugin = executer.run("Image Sequence...")
    imp = plugin.image
    assert imp.stack_size() == 3 and imp.n_slices == 3
    assert [s is imp for s in shown] == [True]
    # `imp.show(time)` passes ij1's own status string: **integer** milliseconds over
    # 1000.0, so at most three decimals, and Java's `Double.toString` prints the
    # shortest round-tripping form — which is what Python's `str` of a float does. So
    # `0.49 seconds`, never `0.490 seconds`.
    message = IJ.statuses[-1]
    assert message.endswith(" seconds")
    seconds = message[:-len(" seconds")]
    assert seconds == str(float(seconds)) and len(seconds.split(".")[1]) <= 3


# ---------------------------------------------------------------------------
# The Destination, whole
# ---------------------------------------------------------------------------

def test_the_import_feeds_the_projection_and_the_max_window_is_fijis_own_bytes():
    """One command into the next, which nothing else in the suite does.

    Both halves are already asserted against Fiji — this file proves the import
    reproduces the stack #35 measured, and `test_zproject.py` proves all six
    projections match #35's digests byte for byte. But `test_zproject.py`'s `imported`
    fixture is an explicit **stand-in**: it builds the `ImagePlus` from the planes and
    sets the dimensions and display range by hand, because #41 did not exist when it
    was written. So the two halves meet at a fixture rather than at a command, and the
    joint is the one thing neither test covers.

    It is worth its own test because the joint is where a plausible mismatch would
    live: the projection reads `getStackSize`, `getBitDepth`, `getCalibration` and the
    display range off whatever it is handed, and an import that produced the right
    *pixels* under a wrong dimension or an un-copied calibration would pass every
    assertion above and still project something else. Here the real `FolderOpener`
    hands the real `ZProjector` its own output, through `executer` both times.

    `e04819ad83d0a2af1714520aa8398b5f` is Fiji's own MAX plane digest from
    `zproject-reference.tsv` — the map's Destination in one number.
    """
    _needs_folder()
    from pyfiji.ij1 import window_manager, z_projector  # noqa: F401

    shown = []
    image_plus.show_listener = lambda imp: (
        shown.append(imp), window_manager.WindowManager.set_current_image(imp),
        object())[2]

    macro.set_options(f"dir=[{FOLDER.as_posix()}] filter=green_cam0 sort")
    stack = executer.run("Image Sequence...").image
    assert (stack.width, stack.height, stack.stack_size()) == (4302, 2862, 17)
    assert stack.bit_depth() == 16 and stack.display_range() == (244.0, 2966.0)

    window_manager.WindowManager.set_current_image(stack)
    macro.set_options(f"start=1 stop={stack.stack_size()} projection=[Max Intensity]")
    proj = executer.run("Z Project...").proj_image

    want = {r["case"]: r for r in rows("zproject-reference.tsv")}["MAX"]
    assert hashlib.md5(proj.plane().tobytes()).hexdigest() == want["planeMd5"]
    assert proj.title == want["title"]
    # Two windows, in order, each through `ImagePlus.show` — the stack then the MAX_.
    assert [i.title for i in shown] == [stack.title, proj.title]
