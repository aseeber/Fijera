"""Read JHDF5's own specimens back with h5py, and write the reference table for the `.h5`.

    python tools/hdf5_writer_survey.py --specimens <the dir hdf5_writer_reference.js wrote>
    python tools/hdf5_writer_survey.py --specimens <that dir> --check

Writes `docs/wayfinder/hdf5-writer.tsv` and `-env.tsv`; `--check` regenerates and diffs
against the committed copies instead, so a table that has drifted from the writer fails
rather than being quietly believed.

**A `--check` failure is not always a defect.** The `container` group prices JHDF5's bytes
against *this* h5py's, so a different `h5py` or bundled HDF5 library moves those rows and the
`-env.tsv` versions with them. Read the env file first: a drift with the versions unchanged is a
finding, and a drift that arrived with a new wheel is the measurement being re-taken. The
`dataset`, `committed` and `canonical` groups are JHDF5's own and should not move at all.

**This is the one tool in `tools/` that imports `h5py`**, and it is deliberately not
`smfret_reference.py`: that tool judges a port's whole directory and `the-bar.md` §3 promises
it needs no HDF5 reader. The promise is kept by putting the reader here, where it reads a
*specimen* and produces a table, rather than there, where it would become a dependency of
every comparison.

Reading the reference's file with the same library that will read the port's is the point.
An `.h5`'s bytes are the writing library's; its **datasets** are the plugin's, and only an
instrument-for-instrument reading separates the two.

WHAT THIS MEASURES, AND WHY EACH ROW EXISTS
===========================================
`dataset` — the seven datasets `saveToHDF5File` writes (`:193-224`), by name, in the order
HDF5 reports them: rank, dims, dtype, storage layout, and for the three strings the padding
rule and character set. Two of these a port gets wrong by taking a default: the matrix writes
come back **chunked** where `h5py.create_dataset(data=...)` is contiguous, and a fixed-length
string dataset is sized to the string with **no room for a terminator**.

`committed` — `__DATA_TYPES__`, a group JHDF5 creates in every file it opens for writing,
holding a committed `Enum_Boolean` and a committed variable-length string type. Nothing in
`saveToHDF5File` asks for either. It is the writer's bookkeeping, and it is 500 of the 2 552
bytes of a file whose only payload is one `int32`.

`container` — what that bookkeeping costs, measured: the same one-`int32` file from both
writers, and again with `__DATA_TYPES__` replicated in h5py by hand. This row is what turns
*"the bytes will never match"* from an assertion into a number.

`canonical` — the finding that decides this row's bar. `the-bar.md` §3 canonicalises an
unportable file by replacing the run directory with `<run>`, which is **shorter than what it
replaces**. On a text file that is sound. On an `.h5` the recorded object sizes and offsets
still describe the original lengths, so two runs whose directories differ in length cannot
produce the same canonical digest — measured here on three specimens, two of the same length
and one a character longer.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from smfret_reference import _canonicalise

#: `tools/check_sweep.py` reads this (#196). **Two preconditions and neither is a
#: defect**: `--check` needs `--specimens`, and `h5py` is imported lazily by `survey`
#: and fails under `.venv`, which has not got one — the smFRET port runs on the system
#: interpreter, and that is a standing fact about this box rather than something to
#: fix. A `ModuleNotFoundError` reaching a sweep unannounced is indistinguishable
#: from a broken import, which is what this line is for.
BARE_CHECK = "needs: --specimens <dir>, on an interpreter with h5py (not .venv)"

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
TABLE = OUT / "hdf5-writer.tsv"
TABLE_ENV = OUT / "hdf5-writer-env.tsv"
COLUMNS = ("group", "subject", "property", "value")

#: `H5T_STR_*` and `H5T_CSET_*` as words, because `1` and `0` in a committed table are two
#: facts nobody can check. The names are the HDF5 C API's own.
STRPAD = {0: "nullterm", 1: "nullpad", 2: "spacepad"}
CSET = {0: "ascii", 1: "utf8"}
LAYOUT = {0: "compact", 1: "contiguous", 2: "chunked", 3: "virtual"}

#: `H5T_class_t`, for the three classes these seven datasets use. A separate column from
#: `dtype` because a fixed-length string's dtype carries **the specimen's own string length** —
#: `|S34` here, `|S69` for the finding JSON — and is therefore the one property of the table a
#: port cannot compare itself against. The class is what transfers.
def _h5():
    """`h5py`, imported on first use so that importing this module needs none."""
    import h5py
    return h5py


def _klass() -> dict:
    h5t = _h5().h5t
    return {h5t.INTEGER: "integer", h5t.FLOAT: "float", h5t.STRING: "string",
            h5t.ENUM: "enum"}

#: The run directories `tools/hdf5_writer_reference.js` writes each `pathlen_*` specimen
#: with. Synthetic on purpose: the digests below are then reproducible anywhere the install's
#: jars are, and name nobody's home directory.
RUNS = {"pathlen_a": "C:/aaa/bbb", "pathlen_c": "C:/aaa/ccc", "pathlen_b": "C:/aaa/bbbb"}


def _specimen_properties(path: pathlib.Path) -> list[tuple[str, str, str]]:
    """Every dataset in a specimen, in the order HDF5 lists them."""
    h5py, klass = _h5(), _klass()
    rows = []
    with h5py.File(path, "r") as handle:
        for index, name in enumerate(handle):
            obj = handle[name]
            rows.append((name, "order", str(index)))
            if isinstance(obj, h5py.Group):
                rows.append((name, "kind", "group"))
                continue
            kind = obj.id.get_type()
            rows.append((name, "rank", str(len(obj.shape))))
            rows.append((name, "dims", "x".join(str(d) for d in obj.shape) or "scalar"))
            rows.append((name, "class", klass.get(kind.get_class(),
                                                str(kind.get_class()))))
            rows.append((name, "dtype", obj.dtype.str))
            rows.append((name, "size", str(kind.get_size())))
            layout = obj.id.get_create_plist().get_layout()
            rows.append((name, "layout", LAYOUT.get(layout, str(layout))))
            rows.append((name, "chunk",
                         "x".join(str(d) for d in obj.chunks) if obj.chunks else "none"))
            if kind.get_class() == h5py.h5t.STRING:
                rows.append((name, "strpad", STRPAD.get(kind.get_strpad(), "?")))
                rows.append((name, "cset", CSET.get(kind.get_cset(), "?")))
    return rows


def _committed_types(path: pathlib.Path) -> list[tuple[str, str, str]]:
    """`__DATA_TYPES__`, which is the writer's and not the plugin's."""
    h5py = _h5()
    rows = []
    with h5py.File(path, "r") as handle:
        if "__DATA_TYPES__" not in handle:
            return [("__DATA_TYPES__", "present", "no")]
        group = handle["__DATA_TYPES__"]
        rows.append(("__DATA_TYPES__", "members", str(len(group))))
        for name in group:
            kind = group[name].id
            rows.append((name, "class", str(kind.get_class())))
            rows.append((name, "size", str(kind.get_size())))
            if kind.get_class() == h5py.h5t.ENUM:
                members = ",".join(
                    f"{kind.get_member_name(i).decode()}={kind.get_member_value(i)}"
                    for i in range(kind.get_nmembers()))
                rows.append((name, "enum_members", members))
            if kind.get_class() == h5py.h5t.STRING:
                rows.append((name, "variable_length",
                             "yes" if kind.is_variable_str() else "no"))
    return rows


def _write_minimal_h5py(path: pathlib.Path, data_types: bool) -> bytes:
    """h5py's answer to `writeInt("background-average-n-frames", 30)` and nothing else.

    `data_types=True` replicates JHDF5's `__DATA_TYPES__` group by hand — the same committed
    enum and variable-length string, in the order the group lists them — so the remaining
    difference is the writing library's and not the missing bookkeeping's.
    """
    h5py = _h5()
    path.unlink(missing_ok=True)
    with h5py.File(path, "w", libver="earliest") as handle:
        if data_types:
            group = handle.create_group("__DATA_TYPES__")
            enum = h5py.h5t.enum_create(h5py.h5t.STD_I8LE)
            enum.enum_insert(b"FALSE", 0)
            enum.enum_insert(b"TRUE", 1)
            enum.commit(group.id, b"Enum_Boolean")
            text = h5py.h5t.C_S1.copy()
            text.set_size(h5py.h5t.VARIABLE)
            text.commit(group.id, b"String_VariableLength")
        handle.create_dataset("background-average-n-frames", data=np.int32(30))
    return path.read_bytes()


def _differences(a: bytes, b: bytes) -> tuple[int | None, int]:
    """The first differing offset and the number of differing runs, over the overlap."""
    overlap = min(len(a), len(b))
    first, runs, i = None, 0, 0
    while i < overlap:
        if a[i] != b[i]:
            if first is None:
                first = i
            runs += 1
            while i < overlap and a[i] != b[i]:
                i += 1
        else:
            i += 1
    return first, runs


def survey(specimens: pathlib.Path) -> tuple[list[tuple], dict[str, str]]:
    h5py = _h5()
    rows: list[tuple] = []

    for subject, prop, value in _specimen_properties(specimens / "specimen.h5"):
        rows.append(("dataset", subject, prop, value))
    for subject, prop, value in _committed_types(specimens / "specimen.h5"):
        rows.append(("committed", subject, prop, value))

    # -- the container's own cost --------------------------------------------------------
    jhdf5 = (specimens / "minimal.h5").read_bytes()
    again = (specimens / "minimal_again.h5").read_bytes()
    bare = _write_minimal_h5py(specimens / "minimal_h5py.h5", data_types=False)
    dressed = _write_minimal_h5py(specimens / "minimal_h5py_datatypes.h5", data_types=True)
    rows.append(("container", "jhdf5", "bytes", str(len(jhdf5))))
    rows.append(("container", "jhdf5", "deterministic", "yes" if jhdf5 == again else "no"))
    rows.append(("container", "h5py", "bytes", str(len(bare))))
    rows.append(("container", "h5py_with_data_types", "bytes", str(len(dressed))))
    for label, other in (("h5py", bare), ("h5py_with_data_types", dressed)):
        first, runs = _differences(jhdf5, other)
        rows.append(("container", label, "first_differing_offset",
                     "none" if first is None else str(first)))
        rows.append(("container", label, "differing_runs", str(runs)))
        rows.append(("container", label, "identical", "yes" if jhdf5 == other else "no"))

    # -- is the canonical rule well-posed on this format? ---------------------------------
    digests = {}
    for name in ("pathlen_a", "pathlen_c", "pathlen_b"):
        run = RUNS[name]
        raw = (specimens / f"{name}.h5").read_bytes()
        canonical = _canonicalise(raw, pathlib.Path(run))
        digests[name] = hashlib.sha256(canonical).hexdigest()
        rows.append(("canonical", name, "run_chars", str(len(run))))
        rows.append(("canonical", name, "raw_bytes", str(len(raw))))
        rows.append(("canonical", name, "canonical_bytes", str(len(canonical))))
        rows.append(("canonical", name, "canonical_sha256", digests[name]))

    env = {
        "h5py": h5py.__version__,
        "hdf5_reader": h5py.version.hdf5_version,
        "jhdf5_jar": "jhdf5-19.04.1.jar",
        "rows": str(len(rows)),
        # Eight, because `__DATA_TYPES__` is one of them and is the writer's own.
        "specimen_entries": str(sum(1 for r in rows
                                    if r[0] == "dataset" and r[2] == "order")),
        # The two verdicts the table exists to deliver, spelled out so a reader does not
        # have to compare digests by eye.
        "canonical_survives_same_length":
            "yes" if digests["pathlen_a"] == digests["pathlen_c"] else "no",
        "canonical_survives_one_more_char":
            "yes" if digests["pathlen_a"] == digests["pathlen_b"] else "no",
        "container_bytes_reachable": "yes" if jhdf5 == dressed else "no",
    }
    return rows, env


def _render(rows: list[tuple], env: dict[str, str]) -> tuple[str, str]:
    table = "\n".join(["\t".join(COLUMNS), *["\t".join(r) for r in rows]]) + "\n"
    lines = ["key\tvalue", *[f"{k}\t{v}" for k, v in env.items()]]
    return table, "\n".join(lines) + "\n"


_DRIFT_FILES = {"table-drift": "hdf5-writer.tsv", "env-drift": "hdf5-writer-env.tsv"}


def findings(
    specimens: pathlib.Path,
    *,
    rows: list[tuple] | None = None,
    env: dict[str, str] | None = None,
    committed: tuple[str, str] | None = None,
) -> list[str]:
    """Diff the regenerated tables against the committed ones; empty means clean.

    `rows`/`env` default to a fresh `survey(specimens)` (which needs h5py) and `committed` to
    the two files on disk, so a test can inject all three and need neither.
    """
    bad: list[str] = []
    if not pathlib.Path(specimens).is_dir():
        bad.append(f"missing-specimens: not a directory ({str(specimens)!r})")
        return bad
    if rows is None or env is None:
        rows, env = survey(pathlib.Path(specimens))
    table, table_env = _render(rows, env)
    if committed is None:
        committed = (TABLE.read_text(encoding="utf-8"),
                     TABLE_ENV.read_text(encoding="utf-8"))
    if committed[0] != table:
        bad.append(f"table-drift: {_DRIFT_FILES['table-drift']} no longer matches the "
                   f"regenerated table ({len(rows)} rows)")
    if committed[1] != table_env:
        bad.append(f"env-drift: {_DRIFT_FILES['env-drift']} no longer matches the "
                   f"regenerated env (read it first: a new wheel moves the versions)")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--specimens", required=True,
                    help="the directory tools/hdf5_writer_reference.js wrote into")
    ap.add_argument("--check", action="store_true",
                    help="diff against the committed tables instead of writing them")
    args = ap.parse_args()
    specimens = pathlib.Path(args.specimens)
    if not specimens.is_dir():
        print(f"not a directory: {specimens}", file=sys.stderr)
        return 2

    rows, env = survey(specimens)
    if not args.check:
        table, table_env = _render(rows, env)
        TABLE.write_text(table, encoding="utf-8")
        TABLE_ENV.write_text(table_env, encoding="utf-8")
        print(f"wrote {TABLE.name} ({len(rows)} rows) and {TABLE_ENV.name}")
        return 0

    bad = findings(specimens, rows=rows, env=env)
    if bad:
        drift = [name for tag, name in _DRIFT_FILES.items()
                 if any(b.startswith(f"{tag}:") for b in bad)]
        print(f"DRIFTED: {' '.join(drift)}", file=sys.stderr)
        return 1
    print(f"{len(rows)} rows match the committed tables")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
