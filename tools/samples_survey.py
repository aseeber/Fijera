"""The 36 sample images: fetch them once, then verify them anywhere.

    python tools/samples_survey.py --fetch
    python tools/samples_survey.py --check
    python tools/samples_survey.py --check --fiji-dir <a Fiji install>

`Cache Sample Images ` is the one `File ▸ Open Samples` row that puts bytes on disk,
and #48's problem is that its observable is empty — nothing about the running Fiji
changes when you click it except a directory filling up. So the row is evidenced by
its *result*: `--fetch` runs PyFiji's own transcription of `cacheSampleImages`
(`ij/plugin/URLOpener.java:152-183`) and writes
`docs/wayfinder/open-samples-digests.tsv` — label, argument, URL, byte count and
SHA-256 for all 36. Findings in `docs/wayfinder/open-samples.md`.

**Needs the network exactly once.** After `--fetch`, the digest table is committed and
`--check` runs offline against the bytes in `build/`, which git ignores. 63.0 MiB —
measured, 66,067,704 bytes, not the 24.1 MB three tickets claim — against 5.8 MiB of
tracked content is why the bytes themselves are not tracked; ADR 0012 refused a 15.1 MB
dependency on the same arithmetic, and eleven times the repository carries that further
rather than less far.

NO FIJI ANYWHERE IN HERE, WHICH IS NEW
--------------------------------------
Every other `*_survey.py` in this directory reads back a TSV that a Fiji-side script
wrote. This one has no counterpart in `tools/*_reference.js`, because there is nothing
to measure *inside* Fiji: the names come from PyFiji's own menu tables (#47 put the
submenu on screen), the URLs from the `images.location` preference, and the bytes from
the same public hosts Fiji fetches them from. `--fiji-dir` is the one place a Fiji
enters, and it is a **cross-check** rather than a source — see below.

WHY `--fiji-dir` HAS NO DEFAULT
------------------------------
The team's install left a full `samples/` directory behind when #43's effect reference
clicked this row, so those 36 files are an independent copy of what **ij1's own** row
produced — worth diffing a fresh fetch against, because a file that changed upstream is
much cheaper to find here than later, as an unexplained pixel-digest mismatch in a row
that is otherwise correct.

No default, for two reasons that are not the redaction sweep — `CLAUDE.md` already names
the install root, so the path is no secret. First, a **cross-check source should be named
by whoever runs it**: this pane compares against whatever install you point it at, and a
baked-in path would quietly compare against nothing on any other machine. Second, an
omitted cross-check must not read as a passing one, so with no flag the pane prints *not
run* and says in those words that this is an omission. With the flag, anything short of
36/36 exits non-zero — absences included, which it did not until a review noticed
`return 1 if differ else 0` letting a `0/36` run pass.

`--fetch` DELIBERATELY RE-DOWNLOADS
----------------------------------
`cacheSampleImages` has no existence check, so a second `--fetch` pulls all 63.0 MiB
again. That is ij1's behaviour and ADR 0005 makes it the target. The *test* fixture
tops up only what is missing, using `fetch` below rather than the transcription, and
says so — repairing a build tree is not the same act as clicking the row.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build"
SAMPLES = BUILD / "samples"

MENU = WAYFINDER / "open-samples-menu.tsv"
QUIRKS = WAYFINDER / "open-samples-quirks.tsv"
DIGESTS = WAYFINDER / "open-samples-digests.tsv"
DIGESTS_ENV = WAYFINDER / "open-samples-digests-env.tsv"

COLUMNS = ("label", "argument", "url", "file", "bytes", "sha256")


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    """A TSV as dicts, explicit UTF-8 — the writers here and in `*_reference.js` both
    write UTF-8 on purpose, and Python would otherwise read windows-1252."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    header = lines[0].split("\t")
    out = []
    for line in lines[1:]:
        if not line:
            continue
        cells = line.split("\t")
        cells += [""] * (len(header) - len(cells))
        out.append(dict(zip(header, cells)))
    return out


def read_menu() -> list[dict[str, str]]:
    """#47's measurement: one row per `getItemCount()` index of the live submenu."""
    return _rows(MENU)


def read_digests() -> list[dict[str, str]]:
    return _rows(DIGESTS)


def read_digests_env() -> list[dict[str, str]]:
    """The digest table's own provenance, in the `what/input/result` shape every
    `*-env.tsv` under `docs/wayfinder` uses.

    It exists because of the caution the same ticket added to `CONTEXT.md`: a digest
    table written from the bytes it certifies has agreed with nothing, so **what
    corroborated it has to travel with it** rather than living only in prose. The row
    that matters is `WHAT AGREED WITH THIS TABLE`. A separate file rather than a comment
    line in the table itself, because `_rows` takes line 0 as the header and a `#` line
    would quietly become the column names.
    """
    return _rows(DIGESTS_ENV)


def env(what: str) -> str:
    for row in read_digests_env():
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def quirk(what: str) -> str:
    """One scalar out of #47's quirks table, by its `what` column.

    The value column is called `result`, matching every other `*-quirks.tsv` in
    `docs/wayfinder`: a quirk row is *what was asked, with what input, and what came
    back*.
    """
    for row in _rows(QUIRKS):
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def matches(path: pathlib.Path, row: dict[str, str]) -> str | None:
    """`None` if the file is the bytes the row names, else why not.

    One shape rather than three: both `--check` panes and `tests/test_cache_samples.py`
    asked the same question — exists, right length, right digest — and a review found
    the comparison written out three times over.
    """
    if not path.exists():
        return "absent"
    data = path.read_bytes()
    if len(data) != int(row["bytes"]):
        return f"{len(data)} bytes, {row['bytes']} expected"
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        return "digest differs"
    return None


def fetch(url: str) -> bytes:
    """One file, raising on failure.

    **Not the transcription.** `plugin_installer.download` reports through
    `IJ.error` and returns `None`, which is right for a menu row and useless for a
    fixture that has to say *which* file it could not get and why. This is the repair
    path; `--fetch` below is the faithful one.
    """
    with urllib.request.urlopen(url, timeout=120) as response:     # noqa: S310
        return response.read()


def _pyfiji():
    """`src/` onto the path, once. The tool lives beside the package rather than inside
    it, and both panes below need the transcription."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))


def digest_rows() -> list[dict[str, str]]:
    """The table, built from the bytes now in `build/samples`.

    Ordered by the walk rather than by name, so the file reads in menu order and a
    diff against `open-samples-menu.tsv` lines up.
    """
    _pyfiji()
    from pyfiji.ij1 import url_opener

    out = []
    for label, name in url_opener.sample_image_rows():
        path = SAMPLES / url_opener.sample_file_name(name)
        data = path.read_bytes()
        out.append({"label": label,
                    "argument": name,
                    "url": url_opener.image_url(name),
                    "file": path.name,
                    "bytes": str(len(data)),
                    "sha256": hashlib.sha256(data).hexdigest()})
    return out


def write_digests() -> pathlib.Path:
    rows = digest_rows()
    lines = ["\t".join(COLUMNS)]
    lines += ["\t".join(row[c] for c in COLUMNS) for row in rows]
    DIGESTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return DIGESTS


def pane_fetch() -> int:
    """Click the row, into the build tree.

    The chdir is the mechanism and it is #46's own documented consequence rather than
    a trick: `Prefs.getImageJDir` reaches `user.dir`, so *launch PyFiji from a
    different working directory and you get a different sample cache*. `prefs.reset`
    afterwards is what makes this a fresh launch rather than a directory change
    mid-session, which ij1 cannot do at all.
    """
    _pyfiji()
    from pyfiji.ij1 import prefs, url_opener

    BUILD.mkdir(parents=True, exist_ok=True)
    os.chdir(BUILD)
    prefs.reset()
    print(f"fetching 36 samples into {SAMPLES.name}/ under the build tree")
    url_opener.URLOpener().run("cache")
    got = sorted(p.name for p in SAMPLES.iterdir()) if SAMPLES.is_dir() else []
    print(f"  {len(got)} files, {sum((SAMPLES / n).stat().st_size for n in got):,} bytes")
    if len(got) != 36:
        print(f"  INCOMPLETE — 36 expected, {len(got)} present")
        return 1
    path = write_digests()
    print(f"  wrote {path.relative_to(ROOT).as_posix()}")
    total = sum(int(r["bytes"]) for r in read_digests())
    if total != int(env("total bytes")):
        print(f"  {DIGESTS_ENV.name} says {env('total bytes')} bytes and this run got "
              f"{total} — the bytes have MOVED UPSTREAM, which is a finding. Update that "
              f"file by hand, including what still corroborates the new digests.")
        return 1
    return 0


def pane_check(fiji_dir: str | None) -> int:
    """Verify the table, then optionally the install's own copies."""
    rows = read_digests()
    print(f"digest table: {len(rows)} rows, "
          f"{sum(int(r['bytes']) for r in rows):,} bytes total")
    print(f"  fetched by {env('fetched by')} on {env('fetched on')}")
    agreed = "WHAT AGREED WITH THIS TABLE"
    print(f"  corroborated {env(agreed)} against "
          f"{next(r['input'] for r in read_digests_env() if r['what'] == agreed)}")
    if len(rows) != 36:
        print("  FAIL — 36 rows expected")
        return 1

    print(f"bytes in {SAMPLES.name}/ under the build tree:")
    if not SAMPLES.is_dir():
        print("  not fetched — run --fetch (this is not a failure of the table)")
    else:
        bad = [f"{row['file']}: {why}" for row in rows
               if (why := matches(SAMPLES / row["file"], row))]
        print(f"  {len(rows) - len(bad)}/{len(rows)} match")
        for line in bad:
            print(f"  FAIL {line}")
        if bad:
            return 1

    print("cross-check against a Fiji install's own samples/:")
    if fiji_dir is None:
        print("  not run — pass --fiji-dir to compare (an omission, not a pass)")
        return 0
    install = pathlib.Path(fiji_dir) / "samples"
    if not install.is_dir():
        print(f"  FAIL — no samples/ under the directory given")
        return 1
    bad = [(row["file"], why) for row in rows
           if (why := matches(install / row["file"], row))]
    print(f"  {len(rows) - len(bad)}/{len(rows)} identical")
    for name, why in bad:
        print(f"  DIFFERS {name}: {why}")
    # **Anything short of all 36 is a failed cross-check, absences included.** This read
    # `return 1 if differ else 0` and let a `0/36 identical` run exit 0, which is exactly
    # the shape this pane exists to refuse: a cross-check that measured nothing must not
    # look like one that agreed.
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="download all 36 and rewrite the digest table")
    parser.add_argument("--check", action="store_true",
                        help="verify the table, and the bytes if they are present")
    parser.add_argument("--fiji-dir", default=None,
                        help="a Fiji installation to cross-check samples/ against")
    args = parser.parse_args(argv)
    if args.fetch:
        return pane_fetch()
    if args.check:
        return pane_check(args.fiji_dir)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
