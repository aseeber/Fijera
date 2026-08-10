"""Drive the ported smFRET plugin's three rows display-free, into a directory `--compare` can judge.

    python tools/smfret_port_run.py --plugins <imagej dir>/plugins --input <hel1.tif> \\
                                    --out <root> --per-stage                    # the bar
    python tools/smfret_reference.py --compare <root> --per-stage --label "the port"

    python tools/smfret_port_run.py --plugins <imagej dir>/plugins --input <hel1.tif> \\
                                    --out <a directory>                         # the witness
    python tools/smfret_reference.py --compare <that directory> --end-to-end --label "the port"

[#128](https://github.com/aseeber/PyFiji/issues/128) is the ticket and
[#127](https://github.com/aseeber/PyFiji/issues/127) the spec. This is the **one file this
repository gains for the port**, and it is permitted here by
[ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s #98 addendum §1 — which forbids
anything committed from importing the port — because it names **menu labels** and never a
class. The port itself lives behind `PYFIJI_FIXTURE_DIR`; where, this file does not know,
which is why `--plugins` is an argument with no default.

WHY IT IS COMMITTED WHEN THE PORT IS NOT
========================================
`docs/wayfinder/smfret-verdict.tsv` is committed evidence, and
[ADR 0015](../docs/adr/0015-evidence-for-another-implementation.md)'s thirty-first caution
says a suite reading it can only confirm it says what it says. The corroboration is
re-running the comparison — and a comparison is only re-runnable if the *run* is. So the
driver is the committed half of a two-command round: this writes the directory,
`smfret_reference.py --compare` judges it.

THE THREE MODES, AND WHY THE FLAG IS THE WHOLE OF THE DIFFERENCE
===============================================================
[#120](https://github.com/aseeber/PyFiji/issues/120) made the bar **bytes**, per stage:

* **`--per-stage`** is the whole round: `<root>/stage1|stage2|stage3`, each holding what that
  stage reads, all three stamped one round. This is the mode whose verdict is committed, and
  [#139](https://github.com/aseeber/PyFiji/issues/139) is the decision.
* **`--stage N`** is one stage of that on its own — the same planting, into `--out` itself. Its
  use is re-running a single stage during a build; it writes no stamp, so a directory it leaves
  in a `--per-stage` root is refused by the comparator rather than quietly merged.
* **no flag** materialises nothing and runs all three: each must read what the last one wrote. A
  **smoke** run, not a comparison — 11 of 199 spots read a different source pixel under any fit
  anyone has, so 10 of the 14 byte rows are expected red end to end. Committed too, as
  `smfret-smoke.tsv`: it is the only round that can catch an error living in the seam between two
  stages, which every per-stage digest passes.

Per stage, byte-equality is available for 12 of 15 outputs; end to end, for 4.

**One stage per directory, and that is a constraint rather than a convenience.** A planted
input is also some *earlier* stage's **output**: `hel1_mapping.json` is stage 1's product and
stage 2's input, `hel1_spotf_finding.json` is stage 2's and stage 3's. So a directory holding
the reference's mapping file and then compared scores stage 1's structural row `pass` and its
fit row `199 of 199` — on a fit the port never computed. Measured, before the port computed
anything: three green rows out of a directory whose only outputs were planted. Running three
stages per-stage into one directory is therefore not expressible here, and running them into
one directory *without* planting is exactly the end-to-end mode. `--compare` reads a directory
and cannot be told which files it put there — which is the same property that lets it judge a
port it may not import — so the discipline has to live at this end.

**And the constraint cost something, named here rather than discovered at #138 — now decided
by [#139](https://github.com/aseeber/PyFiji/issues/139).** Three per-stage directories could
not be judged into one table, because `--compare` takes one directory and writes one committed
file, and *moving* a stage's outputs somewhere they could be judged together would break the
canonicalisation that makes `_spotf_finding.json`'s and the `.h5`'s digests comparable at all.
The answer is that nothing moves: **both halves of the round grow a `--per-stage` flag** over
one root of `stage1|stage2|stage3`, and the comparator canonicalises each row against the
subdirectory that row was written into — so the merge is of *verdicts*, not of files. The
flag's presence is the mode here too; a comparator that sniffed the layout would be reading its
mode off the directory contents, which is the thing the paragraph above says it must never do.
`--per-stage` also writes a **stamp** the comparator refuses to merge across, so three
subdirectories of different vintage cannot become one green table. The end-to-end mode keeps
its own committed table with its predicted reds. `the-bar.md` §5 records all four parts, and
[#138](https://github.com/aseeber/PyFiji/issues/138) built them — `drive_per_stage` below is the
run half, and the stamp it writes is the contract this file spells and the comparator enforces.

`run.tsv`'S `params` CELLS ARE NOT OPTION STRINGS
=================================================
They are SciJava `@Parameter` **field names**: the reference ran through `CommandService`,
which harvests by field name and opened no dialog. The port runs through ij1's
`GenericDialog`, whose macro keys come from the **labels** — `Macro.trimKey` cuts at the
first space and lower-cases. So each `Param` below carries both: `scijava` is what the
reference recorded, `label` is what the port's dialog says, and only the **value** is shared.
`tests/test_smfret_port_run.py` asserts the values against `run.tsv` keyed on `scijava`,
which is the check a positional comparison would pass while two values were swapped.

**Eight of stage 2's thirteen labels collide, not six.** #128 named the six beginning `Spot`;
`Camera_black_level:` and `Camera_gain:` collide too, on `camera`, so with spaces thirteen keys
become seven and `GenericDialog` uniquifies the duplicates positionally. ImageJ's own fix is
the underscore — `Spot_threshold:` keys `spot_threshold` and *displays* `Spot threshold:`,
because `addNumericField` replaces `_` with a space for display (`GenericDialog.java:156-158`)
— and it is applied to **every** label here rather than to the ones a reading found, because
the reading found seven of the eight.

A COMMAND'S INPUTS ARE NOT ITS PARAMETERS, AND STAGE 3 IS WHERE THAT BITES
==========================================================================
#128 read stage 3's dialog — a finding JSON and a frame count — and concluded the stage wants
no image. [#135](https://github.com/aseeber/PyFiji/issues/135) ran the row and found it reads
**five** files: the finding JSON names the mapping file, the masks file, the spots file and
`image name` (`smFRETAnalyzer.java:265-268`), and the plugin opens all of them. So `--stage 3`
needs `--input` as much as the other two do, and there is no parameter that says so.

Two consequences live in the code below rather than in this paragraph: `NEEDS[3]` names four
suffixes where #128 named one, and a `--stage 3` run with no `--input` is **refused** rather
than warned about, because `_spotf_masks.tif` has to be computed and computing it reads the
specimen too.

THE INPUT IMAGE IS COPIED INTO THE RUN DIRECTORY, AND THAT IS NOT TIDINESS
==========================================================================
The reference was handed `inputImageName=<run>/hel1.tif`, so the specimen sat *inside* the
run directory and every path the plugin recorded is under it. `_canonicalise` replaces the
run directory and nothing else — so an input left elsewhere would leave an absolute path in
`_spotf_finding.json` and the `.h5` that canonicalising cannot reach, and `--compare` would
report *"a path survived canonicalising"* on two rows for a reason that is about where the
file was rather than about the port.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import pathlib
import shutil
import sys
import tempfile
import uuid
from typing import NamedTuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
REF = ROOT / "docs" / "wayfinder" / "smfret-reference"

sys.path.insert(0, str(ROOT / "src"))

from pyfiji import plugins                                       # noqa: E402
from pyfiji.ij1 import executer, macro, menus, prefs             # noqa: E402
from pyfiji.ij1.ij import IJ                                     # noqa: E402

#: The specimen's name without `.tif`, which every output is prefixed with.
STEM = "hel1"

#: The plugin directory's name, under `<imagej dir>/plugins/`. No dot — `docs/plugins.md` §2.
PLUGIN_DIR = "smFRET"

#: Where the three rows sit. `run.tsv`'s `stageN.command` cells are `<MENU>><label>`.
MENU = "Plugins>smFRET"

#: The token `run.tsv` and `hel1_spotf_finding.canonical.json` both spell the run directory as.
PLACEHOLDER = "<run>"

#: ij1's two failure markers in `IJ.logs`, and the reason the driver watches for *these*
#: rather than for the list growing at all. `Executer.run`'s recovery writes
#: `"Exception\n \n" + traceback` (`executer.py:85-117`) and `IJ.error` writes `<<error>> `
#: (`ij.py:695`) — the second matters because a command that refuses politely raises nothing,
#: so a stage that declined would otherwise exit 0 over an empty directory. Everything else a
#: plugin logs is its own output surface: `IJ.log` is a place to say what happened, and a
#: driver treating that as a crash would make the plugin's own reporting cost it exit 0.
FAILED = ("Exception", "<<error>>")

#: The stamp `--per-stage` writes into every stage subdirectory, and the file
#: `smfret_reference.py --compare --per-stage` refuses a root without.
#:
#: **The two halves cannot import each other**, so this name and its two keys are a contract
#: spelled twice — `tests/test_smfret_port_run.py` round-trips a stamp this file writes through
#: the reader that enforces it, which is what keeps the two spellings one fact. The comparator
#: takes no third-party import and this file imports `pyfiji`, so neither is free to reach the
#: other; a shared module for two keys would be a third file to keep in step.
STAMP = "round.tsv"

#: What a port digest is **not** taken over. Both change whenever the port's own suite runs,
#: which happens between two stages of one round routinely — a digest that noticed them would
#: refuse sound rounds, and the refusal would be about a `.pyc`.
NOT_THE_PORT = ("__pycache__", ".pytest_cache")


class Param(NamedTuple):
    """One dialog field: what the reference called it, what the port calls it, what to send.

    `scijava` exists only so a test can key on it. Nothing sends it, and nothing should —
    it is the reference's `@Parameter` field name and the port has no field of that name.
    """

    scijava: str
    label: str
    value: str

    @property
    def displayed(self) -> str:
        """What the dialog shows — `GenericDialog`'s own `_`-to-space substitution."""
        return self.label.replace("_", " ")


class Stage(NamedTuple):
    number: int
    label: str
    params: tuple[Param, ...]


#: The three rows, their labels and their values. **The labels are the reference's own**,
#: from `reference-run.md`'s `@Parameter` table and `plugin-dialog.md`'s derived-label
#: reading, with underscores put in for the macro keys and nothing else changed — so the
#: dialog a user sees is the dialog SciJava built, character for character. Two wordings
#: that look like typos are the plugin's: the mapper labels its bounds `Start Slice` (the
#: author's, capitalised) where the spot finder leaves them to SciJava and gets
#: `Start slice`, and `Spot Finder JSON file` is the author's spelling on stage 3.
STAGES: tuple[Stage, ...] = (
    Stage(1, "smFRET Channel Mapping", (
        Param("inputImageName", "Image:", f"{PLACEHOLDER}/{STEM}.tif"),
        Param("startSlice", "Start_Slice:", "1"),
        Param("endSlice", "End_Slice:", "30"),
    )),
    Stage(2, "smFRET Spot Finder", (
        Param("inputImageName", "Image:", f"{PLACEHOLDER}/{STEM}.tif"),
        Param("mappingFile", "Mapping_JSON_file:", f"{PLACEHOLDER}/{STEM}_mapping.json"),
        Param("startSlice", "Start_slice:", "1"),
        Param("endSlice", "End_slice:", "30"),
        # The six that key on `spot` with spaces and the two that key on `camera`, which
        # `plugin-dialog.md`'s table shows SciJava uniquifying to `spot_0`..`spot_4` and
        # `camera_0` — **positionally**, so reordering the dialog moves the names.
        Param("spotThreshold", "Spot_threshold:", "6"),
        Param("spotTolerance", "Spot_tolerance:", "10"),
        Param("spotProminence", "Spot_prominence:", "1.8"),
        Param("spotSigma", "Spot_sigma:", "2"),
        Param("cameraBlackLevel", "Camera_black_level:", "0"),
        Param("cameraGain", "Camera_gain:", "1"),
        Param("spotSpacing", "Spot_spacing:", "3"),
        Param("spotMargin", "Spot_margin:", "4"),
        Param("edgeMargin", "Edge_margin:", "5"),
    )),
    Stage(3, "smFRET Time Traces", (
        Param("spotJSONFile", "Spot_Finder_JSON_file:",
              f"{PLACEHOLDER}/{STEM}_spotf_finding.json"),
        Param("backgroundAverageNFrames", "Background_average_N_frames:", "30"),
    )),
)


def resolve(value: str, run: pathlib.Path) -> str:
    """`<run>/x` as a real path in `run`; anything else unchanged.

    Through `pathlib` rather than string concatenation, so the separators are the ones this
    machine's `open` writes into a recorded path — which is what the canonical digest is of.
    """
    if PLACEHOLDER not in value:
        return value
    return str(pathlib.Path(value.replace(PLACEHOLDER, str(run))))


def options(stage: Stage, run: pathlib.Path) -> str:
    """The macro option string for one stage's dialog.

    `[...]` around a value holding a space, which is `Macro.getValue`'s third branch
    (`Macro.java:132-147`) and the only thing standing between this and a run directory
    under Program Files. Bracketing unconditionally would work too and is not done, so the
    string a person reads in a log is `run.tsv`'s shape.
    """
    parts = []
    for p in stage.params:
        value = resolve(p.value, run)
        parts.append(f"{macro.trim_key(p.label)}={f'[{value}]' if ' ' in value else value}")
    return " ".join(parts)


#: What each stage **reads** from an earlier one, by suffix — the whole of what per-stage
#: mode can put in a directory. Stage 1 reads only the specimen, which is why `--stage 1`
#: plants nothing and its directory is honest for free.
#:
#: **Stage 3 needs four files and #128 listed one**, which
#: [#135](https://github.com/aseeber/PyFiji/issues/135) found by being the first ticket to run
#: the row. `_spotf_finding.json` is the entry point and it *names* the other three
#: (`smFRETAnalyzer.java:266-268`); naming them is not putting them in the directory, and
#: `smFRETSpotFinder.loadMasks` opens a path rather than asking whether it exists. Three of
#: the four have committed copies and the fourth does not — see `DERIVED` below.
NEEDS: dict[int, tuple[str, ...]] = {
    1: (),
    2: ("_mapping.json",),
    3: ("_spotf_finding.json", "_mapping.json", "_spotf_spots.csv", "_spotf_masks.tif"),
}

#: The one input with no committed copy — 524 633 bytes of binary, which
#: `docs/wayfinder/smfret-reference/README.md` keeps out of the repository on size. So it is
#: **derived** rather than planted: `--stage 3` runs the port's own stage 2 into a throwaway
#: directory first and copies this out of it.
#:
#: **What makes that sound is the digest and not the argument.** The reference's
#: `output-manifest.tsv` carries this file's `canonical_sha256`, so the derived copy is checked
#: against the Java plugin's own before stage 3 is allowed to read it — and if it ever
#: disagrees the driver refuses instead of running stage 3 against an input nobody has priced.
#: A planted input is an earlier stage's output (`drive`'s docstring), and here that hazard is
#: converted into an equality that either holds or stops the run. #135 measured it holding:
#: `e2300aaf…`, byte for byte, on the reference's own mapping file.
DERIVED = "_spotf_masks.tif"

#: Every suffix any stage can be handed, which is `NEEDS`' own values rather than a second
#: list — the two went out of step once already while both were written by hand.
MATERIALISED: tuple[str, ...] = tuple(dict.fromkeys(s for v in NEEDS.values() for s in v))

#: The three of those with a committed copy in the reference, so planting them is a file read
#: and needs no port. `DERIVED` is the complement of one and `derive_masks` is why.
COPIED: tuple[str, ...] = tuple(s for s in MATERIALISED if s != DERIVED)


def manifest_digest(suffix: str) -> str:
    """One output's `canonical_sha256` from the committed manifest.

    The reference's own digest of that file after the run directory is replaced by `<run>` —
    the identity on a path-free file, which `_spotf_masks.tif` is. Read rather than restated,
    so `derive_masks` cannot hold a stale copy of a number the reference owns.
    """
    lines = (REF / "output-manifest.tsv").read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    for line in lines[1:]:
        row = dict(zip(head, line.split("\t")))
        if row["suffix"] == suffix:
            return row["canonical_sha256"]
    raise KeyError(f"{suffix} is not in the reference manifest")


def derive_masks(run: pathlib.Path, plugins_dir: pathlib.Path,
                 input_image: str | None) -> pathlib.Path:
    """Produce a `_spotf_masks.tif` for `--stage 3`, by running `--stage 2` in a throwaway.

    The one thing stage 3 reads that has no committed copy, so this is the only place the
    driver *computes* an input instead of copying one. Three properties make that acceptable
    and none of them is "it is convenient":

    * **It is checked.** The result is digested against the reference manifest's
      `canonical_sha256` before it is copied in, so what stage 3 reads is the Java plugin's own
      masks file or the run stops. The check is the whole justification — remove it and this
      becomes stage 3 being graded on stage 2's homework.
    * **It happens outside the run directory and is deleted.** A stage-2 directory *inside* the
      stage-3 one would put five more of stage 2's outputs where a reader would have to know
      they do not count — and `--compare` looks each output up by exact name, so it would not
      see them, which is precisely why they must not be there. The discipline lives at the
      writing end (see `drive`), so only the one file stage 3 reads is copied across.
    * **It runs per-stage itself**, on the reference's own `_mapping.json`, so the masks are the
      ones the Java plugin's fit produced rather than the ones this port's fit would. End to end
      that difference is 11 spots and one molecule; here it is the difference between a
      comparable input and an incomparable one.

    The nesting is one level and cannot deepen: `NEEDS[2]` holds no derived suffix.
    """
    if input_image is None:
        raise ValueError(
            f"--stage 3 needs --input: {STEM}{DERIVED} is committed nowhere, so it is derived "
            f"by running stage 2, and stage 2 reads the specimen. Stage 3 reads it too")
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="smfret-stage2-"))
    try:
        if drive(plugins_dir, scratch, stage=2, input_image=input_image) != 0:
            raise RuntimeError(
                f"stage 2 failed while deriving {STEM}{DERIVED} for --stage 3; its log is "
                f"above. Stage 3 reads a masks file that is committed nowhere, so it has to "
                f"be computed — fix stage 2 first")
        got = hashlib.sha256((scratch / f"{STEM}{DERIVED}").read_bytes()).hexdigest()
        want = manifest_digest(DERIVED)
        if got != want:
            raise RuntimeError(
                f"the derived {STEM}{DERIVED} is not the one the reference run wrote.\n"
                f"  got  {got}\n  want {want}\n"
                f"Stage 3 would then be judged against a plane the Java "
                f"plugin never saw. This is the check that makes deriving an input honest, "
                f"so it refuses rather than warns")
        shutil.copyfile(scratch / f"{STEM}{DERIVED}", run / f"{STEM}{DERIVED}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return run / f"{STEM}{DERIVED}"


def materialise(run: pathlib.Path, suffixes: tuple[str, ...],
                plugins_dir: pathlib.Path | None = None,
                input_image: str | None = None) -> list[str]:
    """Put the named reference inputs in `run`, with real paths in place of `<run>`.

    Three shapes, and the difference between them is what the reference could commit:

    * `_mapping.json` and `_spotf_spots.csv` hold no path, so they are copies.
    * The finding JSON holds five, and is committed with `<run>` in their place — so it cannot
      be used as committed, and its paths are re-spelled by substituting the run directory back
      in **JSON-escaped**, which is the same spelling `_canonicalise` removes. Canonicalising
      what this writes therefore reproduces the manifest's `canonical_sha256` exactly, and
      `tests/test_smfret_port_run.py` asserts that round trip rather than checking the token is
      gone.
    * `_spotf_masks.tif` has no committed copy at all and is `derive_masks`', which needs the
      plugin directory and the specimen — hence the two arguments, which only `--stage 3` uses.
    """
    run.mkdir(parents=True, exist_ok=True)
    for suffix in suffixes:
        if suffix in ("_mapping.json", "_spotf_spots.csv"):
            shutil.copyfile(REF / f"{STEM}{suffix}", run / f"{STEM}{suffix}")
        elif suffix == "_spotf_finding.json":
            canonical = (REF / f"{STEM}_spotf_finding.canonical.json").read_text(
                encoding="utf-8")
            (run / f"{STEM}{suffix}").write_text(
                canonical.replace(PLACEHOLDER, str(run).replace("\\", "\\\\")),
                encoding="utf-8", newline="")
        elif suffix == DERIVED:
            if plugins_dir is None:
                raise ValueError(f"{suffix} has to be derived and needs the plugin directory")
            derive_masks(run, plugins_dir, input_image)
        else:                                                    # pragma: no cover
            raise ValueError(f"no committed reference copy of {suffix}")
    return [f"{STEM}{suffix}" for suffix in suffixes]


def drive(plugins_dir, out, stage: int | None = None, input_image=None) -> int:
    """Install the plugin, then run one row or all three. Returns an exit code.

    `stage=None` is the end-to-end smoke run; `stage=N` plants what N reads and runs N alone.
    The mode follows from the unit rather than from a second flag, so the combination that is
    wrong — three stages, planted inputs, one directory — cannot be asked for.

    The install is `ui/main_window`'s own order — `menus.menu_bar()` first, then
    `plugins.install`, which is what lets a declared row register into a gap rather than be
    refused. Nothing is shown: `macro.batch_mode` makes `ImagePlus.show()` register without
    a window, and per [#101](https://github.com/aseeber/PyFiji/issues/101) macro options are
    **thread-keyed**, so this goes through `executer.run` — the synchronous door — and never
    through a click, which would hand the work to a worker thread with no options set.
    """
    plugins_dir, out = pathlib.Path(plugins_dir), pathlib.Path(out)
    wanted = [s for s in STAGES if stage is None or s.number == stage]
    out.mkdir(parents=True, exist_ok=True)

    prefs.reset()
    prefs.set_home_dir(str(plugins_dir.parent))
    menus.reset_menu_bar()
    menus.menu_bar()
    plugins.install(menus)

    absent = [s.label for s in wanted if s.label not in executer.COMMANDS]
    if absent:
        print(f"no such row: {', '.join(absent)}\n"
              f"  {plugins_dir} holds no plugin declaring them. The port lives behind "
              f"PYFIJI_FIXTURE_DIR;\n  --plugins wants the `plugins` directory holding "
              f"`{PLUGIN_DIR}/pyfiji.config`.", file=sys.stderr)
        return 2

    if input_image is not None:
        shutil.copyfile(input_image, out / f"{STEM}.tif")
    elif stage == 3:
        # **Fatal for this one stage**, because `materialise` cannot even start without it:
        # `_spotf_masks.tif` is derived by running stage 2, and stage 2 reads the specimen.
        print(f"--stage 3 needs --input. It reads {STEM}.tif twice over — once through the "
              f"`image name` its finding JSON records, and once to derive "
              f"{STEM}{DERIVED}, which is committed nowhere", file=sys.stderr)
        return 2
    elif any(PLACEHOLDER in p.value and p.value.endswith(".tif")
             for s in wanted for p in s.params):
        # Not fatal — the port is entitled to fail on a path that is not there, and #128's
        # rows write nothing anyway. But ij1's recovery would file the operator's omission
        # as the port's traceback, so it is named here where it happened.
        #
        # **This condition reads the dialog, and the dialog is not the stage's input list.**
        # Stage 3 opens the specimen with no parameter naming it — see the module docstring —
        # which is why it needs the branch above rather than this one.
        print(f"no --input, so {STEM}.tif is not in the run directory and the rows that "
              f"ask for it will be handed a path to nothing", file=sys.stderr)
    if stage is not None:
        materialise(out, NEEDS[stage], plugins_dir=plugins_dir, input_image=input_image)

    # ij1's `Executer.run` catches `Throwable` and writes the traceback to `IJ.log` rather
    # than re-raising, which is the right recovery for a **click** and the wrong one for a
    # driver: the stage would die, the directory would stay empty, and `--compare` would
    # report 23 `missing` rows — indistinguishable from a port that ran and wrote nothing.
    # So the log is watched. Watching ij1's own report rather than wrapping `executer.run`
    # in a second `try` keeps the command path byte-identical to a click's.
    said, crashed = [], False
    macro.batch_mode = True
    try:
        for row in wanted:                       # not `stage` — that is this call's mode
            before = len(IJ.logs)
            macro.set_options(options(row, out))
            executer.run(row.label)
            for line in IJ.logs[before:]:
                said.append(f"{row.label}: {line}")
                crashed |= line.startswith(FAILED)
    finally:
        macro.set_options(None)
        macro.batch_mode = False

    if said:
        print("\n".join(said), file=sys.stderr)
    return 1 if crashed else 0


# =============================================================================================
# --per-stage: three subdirectories of one root, and one round they all agree about
# =============================================================================================

def stage_dir(root, stage: int) -> pathlib.Path:
    """Where stage `stage` of a `--per-stage` round writes.

    A formula rather than a table of three names, because the comparator computes the same
    string and cannot import this file — a formula is harder to let drift than three cells.
    """
    return pathlib.Path(root) / f"stage{stage}"


def port_digest(plugins_dir) -> str:
    """A digest of the port's own source, so a stamp records *which* port wrote the outputs.

    The relative path is digested beside each file's contents, because renaming a module
    changes the port and changes no file's bytes. Sorted on the POSIX spelling of that path so
    two machines agree, and it is the whole `plugins` directory rather than one plugin — what
    is being identified is the install the rows were resolved out of.
    """
    plugins_dir = pathlib.Path(plugins_dir)
    files = []
    for path in plugins_dir.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(plugins_dir)
        if any(part in NOT_THE_PORT for part in rel.parts):
            continue
        files.append((rel.as_posix(), path))
    whole = hashlib.sha256()
    for rel, path in sorted(files):
        whole.update(rel.encode("utf-8") + b"\0")
        whole.update(hashlib.sha256(path.read_bytes()).digest())
    return whole.hexdigest()


def new_round_id() -> str:
    """One round's identity: when it started, and enough randomness to make it unique.

    **Per invocation and not derived from the port**, which is the case the digest beside it
    cannot see — two runs of the same code produce two sets of outputs from two processes, and
    mixing a subdirectory from each is exactly what #139 part 4 refuses.
    """
    started = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{started}-{uuid.uuid4().hex[:8]}"


def write_stamp(directory: pathlib.Path, round_id: str, digest: str) -> None:
    """The round this directory's outputs are from, in the shape the comparator reads."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / STAMP).write_text(
        f"key\tvalue\nround\t{round_id}\nport_sha256\t{digest}\n", encoding="utf-8")


def drive_per_stage(plugins_dir, root, input_image) -> int:
    """Run all three rows, each into its own subdirectory of `root`, all stamped one round.

    [#139](https://github.com/aseeber/PyFiji/issues/139)'s mode. Each subdirectory is exactly
    what `--stage N` would have written alone — same planting, same one-stage-per-directory
    rule — so nothing is ever copied between them and the comparator merges *verdicts* rather
    than files. That is what keeps `_spotf_finding.json`'s and the `.h5`'s digests comparable,
    since both record the directory they were written into.

    **A stage that fails does not stop the other two**, because per-stage mode's whole premise
    is that each stage reads the reference's own input: a dead stage 1 says nothing about stage
    2, and stopping would cost two stages' evidence to report one failure. The stamp is written
    either way — a directory with no stamp reads as a vintage problem, and a crash is not one.

    `--input` is required for the round rather than only for the stage that cannot start
    without it: all three read the specimen, and a round refused two stages in leaves behind
    exactly the mixed-vintage directories the stamp exists to keep out of a table.
    """
    if input_image is None:
        print(f"--per-stage needs --input. All three rows read {STEM}.tif — stages 1 and 2 by "
              f"parameter, stage 3 through the `image name` in its finding JSON and again to "
              f"derive {STEM}{DERIVED}", file=sys.stderr)
        return 2
    stamp = (new_round_id(), port_digest(plugins_dir))
    worst = 0
    for stage in sorted(NEEDS):
        directory = stage_dir(root, stage)
        worst = max(worst, drive(plugins_dir, directory, stage=stage,
                                 input_image=input_image))
        write_stamp(directory, *stamp)
    return worst


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plugins", required=True,
                    help="the `plugins` directory holding the port; it has no default "
                         "because a checkout must not know where the port lives")
    ap.add_argument("--out", required=True, help="the run directory to write into")
    ap.add_argument("--input", help=f"the specimen, copied in as {STEM}.tif so every path "
                                    f"the plugin records is under the run directory")
    # Mutually exclusive because one is a *round* and the other is one stage of one, so the
    # combination names nothing — #128's shape for the illegal three-stages-planted state, which
    # is unrepresentable rather than discouraged.
    unit = ap.add_mutually_exclusive_group()
    unit.add_argument("--stage", type=int, choices=(1, 2, 3),
                      help="run this one row against the reference's own input for it — #120's "
                           "unit, one stage per directory. Omitted, all three run end to end "
                           "against each other's output, which is a smoke run and not a "
                           "comparison")
    unit.add_argument("--per-stage", action="store_true",
                      help="run all three rows, each into its own `stageN` subdirectory of "
                           "--out against the reference's own input for it, and stamp the "
                           "round. #139's mode, and the one whose verdict is committed")
    args = ap.parse_args()

    plugins_dir = pathlib.Path(args.plugins)
    if not plugins_dir.is_dir():
        print(f"not a directory: {plugins_dir}", file=sys.stderr)
        return 2
    if args.input is not None and not pathlib.Path(args.input).is_file():
        print(f"not a file: {args.input}", file=sys.stderr)
        return 2
    out = pathlib.Path(args.out)
    if args.per_stage:
        code = drive_per_stage(plugins_dir, out, args.input)
    else:
        code = drive(plugins_dir, out, stage=args.stage, input_image=args.input)
    # **Here rather than in `drive`**, so the nested stage-2 run `derive_masks` makes does not
    # print a scratch directory nobody can use. One run, one line, which is what makes the two
    # halves of the round compose: this prints what `--compare` is pointed at.
    #
    # `2` is the usage-error code the two checks above already return, and gating on it also
    # silences the line for `drive`'s own two — a plugin directory with no rows, and `--stage 3`
    # with no specimen. Both leave a directory `--compare` should not be pointed at, so not
    # printing it is the change rather than a side effect of moving the call.
    if code != 2:
        print(out)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
