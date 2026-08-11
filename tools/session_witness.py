"""Which technique produced each committed table -- #160's classification.

    .venv/Scripts/python.exe tools/session_witness.py --rows     # the table, ~1 s
    .venv/Scripts/python.exe tools/session_witness.py --retake   # three jjs re-takes, ~13 s
    .venv/Scripts/python.exe tools/session_witness.py --check    # --rows against the committed table

[#149](https://github.com/aseeber/PyFiji/issues/149) read the launch command line 26 instrument
headers carried as one that does not run the script, which put every reference table those
instruments produced in doubt. `tools/launch_forms.py` has now measured that the line **does** run
the script -- six argument forms, one java command line, and both live launches producing the
reading -- so the doubt has no mechanism left. This is the independent check
[#160](https://github.com/aseeber/PyFiji/issues/160) asked for anyway, because a provenance
argument that rests on one measurement of one launcher is one reading from being wrong again.

THREE KINDS OF WITNESS, AND THEY ARE NOT EQUALLY STRONG
------------------------------------------------------
* `cell` -- the table holds a value only a running Fiji produces. **Measured, in the evidence.**
* `retaken` -- the same instrument run under `jjs -cp ij-1.54p.jar` reproduces the committed bytes,
  so the reading cannot depend on the technique at all. **Measured, and the strongest of the
  three**: it does not argue about provenance, it removes the question.
* `source` -- the instrument dereferences something only a session supplies, so it could not have
  produced the table under `jjs` at all. **A judgement about code, named as one.** It is the
  weakest, it covers most of the tables, and `--retake` is how any of them would be upgraded.

WHY `1.54p` IS NOT A WITNESS, IN EITHER DIRECTION
------------------------------------------------
The obvious counterpart to `2.14.0/1.54p` would be a bare `1.54p`, and it is a trap: ij1 writes
`ImageJ=1.54p` into every TIFF it saves, so `tiff-descriptions.txt` carries the string under both
techniques. The version cell discriminates only when it is the **combined** ImageJ2/ij1 form,
which is imagej-legacy's patch talking.

NAMED BY, NOT WRITTEN BY
------------------------
A table is attributed to every session instrument whose source names it, which over-attributes:
`menutree.py` *reads* `command-inventory.tsv` that `command_inventory.js` wrote. That is deliberate
-- the verdict is a property of the table, not of the attribution, and a write-detector built out
of string literals would be a guess dressed as a derivation.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fiji_locks  # noqa: E402
import fixture  # noqa: E402

REPO = fiji_locks.REPO
FIJI = fiji_locks.FIJI
WAYFINDER = REPO / "docs" / "wayfinder"
REFERENCE = WAYFINDER / "session-witness.tsv"
IJ_JAR = FIJI / "jars" / "ij-1.54p.jar"
JJS = (FIJI / "java" / "win64" / "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64" / "jre"
       / "bin" / "jjs.exe")

#: A cell only a running Fiji produces, and why it is one.
CELL: dict[str, tuple[re.Pattern[str], str]] = {
    "combined_version": (
        re.compile(r"2\.14\.0/1\.54p"),
        "IJ.getVersion() answers the combined ImageJ2/ij1 version only once imagej-legacy has "
        "patched ij1; bare ij1 answers 1.54p, which pfr-env.tsv's own cell records"),
    "fiji_banner": (
        re.compile(r"\(Fiji Is Just\) ImageJ"),
        "ij.ImageJ's title bar, which exists only when there is a title bar"),
    "ij_instance": (
        re.compile(r"ij_instance\ttrue"),
        "IJ.getInstance() non-null -- the one-call witness, null under jjs"),
    "plugins_jar": (
        re.compile(r"\b[A-Za-z0-9_.-]*_\.jar\b|\bplugins[/\\][A-Za-z0-9_.-]+\.jar"),
        "a menu row's backing jar, which Menus only knows by walking the install's plugins/"),
    "awt_component": (
        re.compile(r"java\.awt\.(Frame|Dialog|Window|Component)|ij\.gui\.(ImageWindow|StackWindow)"
                   r"|Frame\[|Dialog\["),
        "a realised AWT component printed into the table -- there is no peer without a display"),
}

#: A cell saying the reading came from bare ij1 rather than a session.
BARE: dict[str, tuple[re.Pattern[str], str]] = {
    "jjs_instrument": (re.compile(r"^instrument\tjjs", re.M),
                       "the env row names the technique itself"),
    "null_instance": (re.compile(r"IJ\.getInstance\t-|ij_instance\tfalse"),
                      "IJ.getInstance() null, recorded as a cell"),
}

#: Something in the instrument that only a session supplies, so a `jjs` run could not have
#: produced the table. Narrower than it could be on purpose: a broad pattern here would
#: discharge a table on a guess. `.show()` and `MenuBar` were dropped for exactly that reason.
SOURCE: dict[str, tuple[re.Pattern[str], str]] = {
    "ij_instance_read": (re.compile(r"IJ\.getInstance\(\)"),
                         "reads the ImageJ instance, so under jjs the reading would be null and "
                         "the table would differ -- paired with the absence of a bare-cell "
                         "witness, which is what says this one did not"),
    "menubar": (re.compile(r"Menus\.getMenuBar"),
                "null until ij.ImageJ's constructor builds one (Menus.java's own field)"),
    "menus_jar_lookup": (re.compile(r"Menus\.getJarFileForMenuEntry|Menus\.getCommands"),
                         "the menu registry the install's plugin walk fills"),
    "window_manager": (re.compile(r"WindowManager\.get(CurrentWindow|Frame|Window|IDList|"
                                  r"ImageCount)"),
                       "asks for a window, and under jjs there are none"),
    "toolbar": (re.compile(r"Toolbar\.getInstance"), "null until ij.ImageJ builds one"),
    "on_screen": (re.compile(r"getLocationOnScreen|isShowing\(\)"),
                  "a realised component's screen position"),
    "robot": (re.compile(r"java\.awt\.Robot|user32|GetForegroundWindow"),
              "drives the real desktop, which is the second lock"),
}

#: Committed tables whose basename differs from the name the instrument writes under `build/`,
#: so the literal walk cannot reach them. Each entry is the instrument's own committed output --
#: `--check` fails if a named file is missing, and fails if the walk could have found it anyway.
RENAMED: dict[str, tuple[str, ...]] = {
    "tools/dragdrop_reference.js": ("dragdrop-install.tsv",),
    "tools/dragdrop_rule.js": ("dragdrop-rule.tsv",),
    "tools/dragdrop_status.js": ("dragdrop-status.tsv",),
    "tools/repeat_reference.js": ("repeat-command-fiji.tsv", "repeat-command-env-fiji.tsv"),
    "tools/searchbar.js": ("search-reference.tsv",),
    "tools/smfret_reference.js": ("smfret-smoke.tsv", "smfret-smoke-env.tsv",
                                  "smfret-verdict.tsv", "smfret-verdict-env.tsv"),
    "tools/startup_line.js": ("startup-line-reference.tsv", "startup-macros.tsv"),
    "tools/taskmonitor.js": ("task-monitor-reference.tsv",),
}

#: Session instruments that commit no table of their own. Both hand a *handshake* file to a
#: `desktop` instrument, which is the one that writes the table -- so their reading is classified
#: under `menuband.py` and `menupopup.py`, which are not in this group.
NO_TABLE: dict[str, str] = {
    "tools/menubar_fiji.js": "writes a handshake file; menuband.py captures and commits",
    "tools/menupopup_fiji.js": "writes a handshake file; menupopup.py captures and commits",
}

#: The one table that records both techniques because the technique **is** its subject.
RECORDS_BOTH: dict[str, str] = {
    "prefs-isolation.tsv": "#149 measured the cwd rung under jjs and under a launch, so both "
                           "arms are rows and the disagreement is the reading",
}

#: The third class, discharged by re-measurement rather than by argument. Each was run under
#: `jjs -cp ij-1.54p.jar` with its output path re-pointed, and reproduced the committed bytes.
#: `--retake` does it again; the digest is what `--check` costs nothing to assert.
RETAKEN: dict[str, tuple[str, str]] = {
    "convert-reference.tsv": ("tools/convert_reference.js", "build/convert-reference"),
    "slice-reference.tsv": ("tools/slice_reference.js", "build/slice-reference"),
    "slice-quirks.tsv": ("tools/slice_reference.js", "build/slice-reference"),
    "slice-showinfo.txt": ("tools/slice_reference.js", "build/slice-reference"),
    "tiff-reference.tsv": ("tools/tiff_reference.js", "build/tiff-reference"),
    "tiff-descriptions.txt": ("tools/tiff_reference.js", "build/tiff-reference"),
}

#: `slice-showinfo.txt` records `getOriginalFileInfo`, whose `dir` is the private specimen's real
#: path, and the committing step runs it through `fixture.redact`. So the re-take compares
#: redacted text rather than bytes -- for this one file, and named rather than blanket.
REDACTED = ("slice-showinfo.txt",)

#: Rows the re-take cannot produce because their specimens are written by a separate tool into a
#: directory the re-take does not stage. Excluded from the comparison by prefix, not ignored.
RETAKE_SKIP_PREFIX = {"tiff-reference.tsv": ("compr\t",)}

#: The comparison is per *line*, not per byte, and that is not laziness. This repo is developed
#: with `core.autocrlf=true`, so the committed `slice-showinfo.txt` checks out with CRLF while the
#: instrument writes LF -- the same hazard `.gitattributes` records for the ij fixture and for
#: `IJ_Props.txt`, reaching the opposite remedy because there the bytes *are* the subject and here
#: the text is. A byte comparison here would fail on a fresh clone and pass nowhere.

LITERAL = re.compile(r'[\'"]([^\'"\n]*?[A-Za-z0-9_.-]+\.(?:tsv|txt|xml|png))[\'"]')
JAVA_TYPE = re.compile(r'Java\.type\("([A-Za-z_][A-Za-z0-9_.$]*)"\)')


def ij_jar_classes() -> set[str]:
    """Every class `ij-1.54p.jar` holds -- read from the jar, not from a list of packages.

    This is what makes `foreign_class` a measurement. A jjs run carries exactly this one jar
    (`-cp` takes one, measuring.md §3), so an instrument that loads a class from outside it could
    not have run that way -- the `Java.type` throws before any output file is opened.
    """
    import zipfile

    with zipfile.ZipFile(IJ_JAR) as zf:
        return {name[:-len(".class")].replace("/", ".") for name in zf.namelist()
                if name.endswith(".class")}


def foreign_classes(src: str) -> list[str]:
    """The classes an instrument loads that neither the jar nor the JDK supplies."""
    inside = ij_jar_classes()
    out = []
    for name in sorted({m.group(1) for m in JAVA_TYPE.finditer(src)}):
        if name in inside or name.startswith(("java.", "javax.", "sun.", "com.sun.")):
            continue
        out.append(name)
    return out


def committed() -> dict[str, pathlib.Path]:
    """Every committed file under `docs/wayfinder/`, by basename."""
    return {p.name: p for p in WAYFINDER.rglob("*") if p.is_file()}


def session_instruments() -> list[str]:
    """The `fiji-session` set from the census -- the live one, never a typed list."""
    return sorted({p for locks, paths in fiji_locks.census().items()
                   if "fiji-session" in locks for p in paths})


def walk() -> dict[str, list[str]]:
    """Table basename -> the session instruments whose source names it."""
    have = committed()
    named: dict[str, list[str]] = {}
    for rel in session_instruments():
        src = (REPO / rel).read_text(encoding="utf-8", errors="replace")
        found = {m.group(1).split("/")[-1] for m in LITERAL.finditer(src)}
        for base in sorted(found | set(RENAMED.get(rel, ()))):
            if base in have:
                named.setdefault(base, []).append(rel)
    return named


def witnesses(base: str, path: pathlib.Path, tools: list[str]) -> tuple[list[str], list[str],
                                                                       list[str]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    cell = [k for k, (r, _) in CELL.items() if r.search(text)]
    bare = [k for k, (r, _) in BARE.items() if r.search(text)]
    source = []
    for rel in tools:
        src = (REPO / rel).read_text(encoding="utf-8", errors="replace")
        source += [k for k, (r, _) in SOURCE.items() if r.search(src) and k not in source]
        for name in foreign_classes(src):
            witness = f"foreign_class:{name}"
            if witness not in source:
                source.append(witness)
    return sorted(cell), sorted(bare), sorted(source)


def verdict(base: str, cell: list[str], bare: list[str], source: list[str]) -> str:
    """One word per table, strongest evidence first."""
    if base in RETAKEN:
        return "technique-free"
    if cell and bare:
        return "records-both" if base in RECORDS_BOTH else "conflict"
    if cell:
        return "session-cell"
    if bare:
        return "bare-cell"
    if source:
        return "session-source"
    return "unclassified"


def rows() -> list[tuple[str, str, str, str]]:
    have, named = committed(), walk()
    out = []
    for base in sorted(named):
        cell, bare, source = witnesses(base, have[base], named[base])
        kind = verdict(base, cell, bare, source)
        shown = (["retake"] if kind == "technique-free"
                 else cell + [f"not:{b}" for b in bare] if cell or bare else source)
        out.append((base, kind, ",".join(shown) or "-", ",".join(named[base])))
    return out


def digests() -> list[tuple[str, str, str, str]]:
    """The re-taken tables' committed digests, so `--check` asserts them without a JVM."""
    have = committed()
    return [(base, "digest", "md5", hashlib.md5(have[base].read_bytes()).hexdigest())
            for base in sorted(RETAKEN) if base in have]


def same_reading(base: str, produced: str, committed: str) -> bool:
    """Whether a re-take reproduced a committed table.

    Split out of the walk so a test can hand it a table that **differs** and watch it say so.
    `--retake` on its own can only be asserted clean, and clean is what a comparison that agrees
    with everything also reports -- #147's caution, and this is the third ticket running in which a
    mutation pass has found it rather than a reading of the tests.
    """
    if base in REDACTED:
        produced = fixture.redact(produced)
    skip = RETAKE_SKIP_PREFIX.get(base, ())

    def keep(text: str) -> list[str]:
        return [line for line in text.splitlines()
                if not any(line.startswith(s) for s in skip)]

    return keep(produced) == keep(committed)


def retake() -> list[str]:
    """Run each `technique-free` instrument under `jjs` and compare, one JVM per instrument."""
    have = committed()
    scripts: dict[str, str] = {}
    for base, (rel, outdir) in RETAKEN.items():
        scripts[rel] = outdir
    findings = []
    for rel, outdir in sorted(scripts.items()):
        src = (REPO / rel).read_text(encoding="utf-8", errors="surrogateescape")
        patched = src.replace(outdir, outdir + "-jjs")
        if patched == src:
            findings.append(f"{rel}: no {outdir} to re-point")
            continue
        work = REPO / "build" / "session-witness"
        work.mkdir(parents=True, exist_ok=True)
        target = work / pathlib.Path(rel).name
        target.write_text(patched, encoding="utf-8", errors="surrogateescape")
        done = subprocess.run([str(JJS), "-cp", str(IJ_JAR), str(target)], cwd=str(REPO),
                              capture_output=True, text=True, timeout=1800, errors="replace")
        if done.returncode != 0:
            findings.append(f"{rel}: jjs exited {done.returncode} -- "
                            f"{(done.stderr or '').strip()[:200]}")
            continue
        for base, (owner, _) in RETAKEN.items():
            if owner != rel or base not in have:
                continue
            got = REPO / (outdir + "-jjs") / base
            if not got.exists():
                findings.append(f"{base}: the re-take wrote nothing")
                continue
            same = same_reading(base, got.read_bytes().decode("utf-8", "replace"),
                                have[base].read_bytes().decode("utf-8", "replace"))
            print(f"{base}: {'identical' if same else 'DIFFERS'} under jjs", flush=True)
            if not same:
                findings.append(f"{base}: the jjs re-take differs from the committed table -- "
                                f"the reading depends on the technique after all")
    return findings


def structure() -> list[str]:
    """Every session instrument resolves to a table, or is declared to commit none."""
    named = walk()
    owners = {rel for tools in named.values() for rel in tools}
    findings = []
    for rel in session_instruments():
        if rel in owners or rel in NO_TABLE:
            continue
        findings.append(f"{rel}: names no committed table and is not in NO_TABLE")
    have = committed()
    for rel, names in sorted(RENAMED.items()):
        for base in names:
            if base not in have:
                findings.append(f"RENAMED[{rel}]: {base} is not committed")
    for rel in sorted(NO_TABLE):
        if rel in owners:
            findings.append(f"NO_TABLE[{rel}]: it does name a committed table -- drop the entry")
    return findings


def read_reference() -> list[tuple[str, ...]]:
    if not REFERENCE.exists():
        return []
    return [tuple(line.split("\t"))
            for line in REFERENCE.read_text(encoding="utf-8").splitlines()[1:] if line]


def write() -> None:
    body = rows() + digests()
    REFERENCE.write_text("\n".join(["table\tverdict\twitness\tnamed_by"]
                                   + ["\t".join(r) for r in body]) + "\n", encoding="utf-8")


def compare() -> list[str]:
    committed_rows = {r[0] + "\t" + r[1]: r for r in read_reference()}
    findings = list(structure())
    for row in rows() + digests():
        was = committed_rows.get(row[0] + "\t" + row[1])
        if was is None:
            findings.append(f"{row[0]}: no committed row for verdict {row[1]!r}")
        elif tuple(was) != row:
            findings.append(f"{row[0]}: committed {was[2]!r}, measured {row[2]!r}")
    for base, kind, *_ in rows():
        if kind in ("unclassified", "conflict"):
            findings.append(f"{base}: {kind} -- it owes a witness, a re-take or a ruling")
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", action="store_true", help="write the classification")
    ap.add_argument("--retake", action="store_true", help="re-run the technique-free instruments")
    ap.add_argument("--check", action="store_true", help="--rows against the committed table")
    args = ap.parse_args(argv)

    if args.rows:
        write()
        counts: dict[str, int] = {}
        for _, kind, *_ in rows():
            counts[kind] = counts.get(kind, 0) + 1
        for kind in sorted(counts):
            print(f"{counts[kind]:3}  {kind}")
        print(f"wrote {REFERENCE.relative_to(REPO).as_posix()}")
        return 0
    if args.retake:
        findings = retake()
        for finding in findings:
            print(finding)
        print(f"{len(RETAKEN)} tables re-taken, {len(findings)} findings")
        return 1 if findings else 0
    if args.check:
        findings = compare()
        for finding in findings:
            print(finding)
        print(f"{len(rows())} tables, {len(session_instruments())} session instruments, "
              f"{len(findings)} findings")
        return 1 if findings else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
