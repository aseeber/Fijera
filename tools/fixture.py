"""Where the team's private specimen folder is, on a machine that has it.

NOT THE OTHER FIXTURE. `tools/ij_fixture.py` writes a small synthetic ImageJ install
that **is** committed, and the two patterns are opposites: that one exists because this
repo wrote the bytes and a digest proves it, this one because someone else did and the
licence does not travel. Nothing reading that one may skip; everything reading this one
must. `CONTEXT.md`'s **Fixture** entry is where the two senses are told apart.

    set PYFIJI_FIXTURE_DIR=D:\\wherever\\it\\lives        # per machine, or
    echo D:\\wherever\\it\\lives > fixture.local          # per checkout, gitignored

Most references under `docs/wayfinder/` were measured from one folder of microscope
data that is **deliberately not committed**: 1.6 GB of a specimen that is not ours
to redistribute. So the tools and tests that measure against the files themselves
need a pointer to it — and for four tickets that pointer was an absolute path under
one teammate's home directory, written out longhand in nine committed files.

That is the thing the project's own redaction discipline forbids. `measuring.md`
records that every committed artifact is grepped for absolute paths and the team's
folder names, and `tools/redaction_sweep.py` is now that grep; these nine files
predate it, and it is what would have caught them.

WHY A POINTER THAT IS NOT A PATH
================================
The fixture is a property of **one machine**, so a checkout cannot carry its
location and must not pretend to. Two doors, in this order:

    1. `PYFIJI_FIXTURE_DIR` in the environment — the one CI or a shell can set.
    2. `fixture.local` at the repo root — one line, gitignored, for a checkout
       that would rather not export a variable. Blank lines and `#` comments are
       skipped so a teammate can annotate which specimen it points at.

Absent both, every caller **skips and says why**, which is the behaviour the old
comment already claimed ("everything that needs it skips when absent") and the
behaviour `tests/test_zproject_reference.py` argues for at length: a green tick
that measured nothing is worse than a skip.

WHY `absent()` AND NOT `.exists()`
==================================
The nine call sites each spelled their own guard as `if not FIXTURE.exists()` and
each printed the missing path into the message. Two things were wrong with that.
`FIXTURE` is now `None` when nothing is configured, so there is no path to call
`.exists()` on — and the two cases a caller wants to tell apart are *nothing is
configured* (fix your machine) and *the configured folder is missing this file*
(fix your pointer), which one boolean cannot say. `absent()` returns the sentence
or `None`, so the guard is one line and the message is written once.

It also keeps the leak from moving into stdout: the message names the file by its
**redacted** spelling, so pasting a skip into an issue publishes nothing.

WHY THE SUBPATH STAYS IN THE SOURCE
===================================
Only the root is redacted. `zstack_Y65p498_bottom_fine_1000exposures/…` and the
file names under it are all over the committed references already — they are what
`trimTitle` returned, what the slice labels say, what the Log named when a file was
skipped for being the wrong size. Redacting them would invalidate measured
evidence to hide something the evidence *is*. The teammate's home directory is
the leak; the specimen's own name is a measurement.
"""
from __future__ import annotations

import os
import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The environment variable, and the gitignored file that stands in for it.
ENV_VAR = "PYFIJI_FIXTURE_DIR"
LOCAL_FILE = REPO / "fixture.local"

#: How the fixture root is spelled in anything committed — a TSV cell, a skip
#: message, a document. One definition, because `redacted()` builds the strings the
#: references are keyed on and a second spelling would silently stop matching.
PLACEHOLDER = "<fixture>"

#: The specimen folder, relative to the root. Two levels because that is how the
#: acquisition was exported: a dated archive directory holding one named folder.
SPECIMEN = ("zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001",
            "zstack_Y65p498_bottom_fine_1000exposures")

#: The three files inside it that references were measured from, named here so a
#: caller asks for a file rather than assembling one.
STACK_TIF = "z35250_green_cam0_l12decon.tif"     # two planes, 16-bit
PLANE_PGM = "z35250_green_cam0.pgm"              # one plane, 16-bit
OTHER_PGM = "z35250_green_cam1.pgm"              # the foreign image, for #33


def _from_local_file() -> str | None:
    """The first non-comment, non-blank line of `fixture.local`, if it exists."""
    if not LOCAL_FILE.exists():
        return None
    for line in LOCAL_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return None


def root() -> pathlib.Path | None:
    """The private folder the specimen was exported into, or None.

    Not cached: a test that sets the variable and a shell that exports it between
    two runs of a tool should both be believed, and reading one environment
    variable costs nothing next to opening a 1.6 GB stack.
    """
    text = os.environ.get(ENV_VAR) or _from_local_file()
    return pathlib.Path(text.strip().strip('"')) if text and text.strip() else None


def folder() -> pathlib.Path | None:
    """The specimen folder itself — what `FolderOpener` was pointed at."""
    r = root()
    return r.joinpath(*SPECIMEN) if r is not None else None


def file(name: str) -> pathlib.Path | None:
    """One file inside the specimen folder, by name."""
    f = folder()
    return f / name if f is not None else None


def absent(path: pathlib.Path | None) -> str | None:
    """Why `path` cannot be measured here, or None when it can.

    The whole guard, so a caller is `if fixture.absent(p): skip(...)` and the two
    reasons are told apart in one place. `None` in means *nothing is configured*,
    which is a different failure from a configured root missing a file.
    """
    if path is None:
        return (f"no specimen folder on this machine: set {ENV_VAR}, or put its "
                f"path on one line in {LOCAL_FILE.name} (see tools/fixture.py)")
    if not path.exists():
        return (f"{redact(path)} is not there — {ENV_VAR} or {LOCAL_FILE.name} "
                f"points somewhere without it")
    return None


def redacted(*parts: str) -> str:
    """The committed spelling of a path inside the fixture: `<fixture>/a/b`.

    Forward slashes and no root, so it is identical on every machine and can be
    the key a reference row is looked up by. `tests/test_zproject_reference.py` and
    `tests/test_import_sequence.py` both key rows on this, which is why it is a
    function here and not a literal in each of them.
    """
    return "/".join((PLACEHOLDER, *SPECIMEN, *parts))


def redact(text: object) -> str:
    """`text` with the configured root replaced, whichever way its slashes lean.

    `split().join()` rather than a regex, the same reason `command_effects.js`
    gives: a folder name holding a regex metacharacter cannot silently fail to
    redact. Unconfigured, there is nothing to substitute and the text is returned
    as it came.
    """
    s = str(text).replace("\\", "/")
    r = root()
    if r is None:
        return s
    return PLACEHOLDER.join(s.split(str(r).replace("\\", "/").rstrip("/")))


def main() -> int:
    """`python tools/fixture.py` — where this machine thinks the fixture is.

    Prints the root because a person debugging their own pointer needs to see it;
    everything else prints the redacted spelling.
    """
    r = root()
    door = ("the environment" if os.environ.get(ENV_VAR)
            else f"{LOCAL_FILE.name}" if _from_local_file() else "nothing")
    print(f"{ENV_VAR:<22} {os.environ.get(ENV_VAR) or '(unset)'}")
    print(f"{LOCAL_FILE.name:<22} {_from_local_file() or '(absent)'}")
    print(f"{'configured by':<22} {door}")
    if r is None:
        print(f"\n{absent(None)}")
        return 1
    for name in (STACK_TIF, PLANE_PGM, OTHER_PGM):
        p = file(name)
        why = absent(p)
        print(f"  {'MISSING' if why else 'ok     '}  {redacted(name)}")
    print(f"\nroot: {r}")
    return 0 if absent(folder()) is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
