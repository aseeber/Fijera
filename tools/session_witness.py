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
import time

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
    # A DERIVATION rather than a rename, and the only entry here that is. Since
    # [#185](https://github.com/aseeber/PyFiji/issues/185) `command_effects.js` drives one specimen
    # per launch and writes `command-effects.a.tsv` or `.b.tsv`; the tables every other reader in
    # this repo opens -- `command-effects.tsv` and `command-effects-env.tsv` -- are written by
    # `tools/command_effects_join.py` from those two halves. So no live line of the instrument
    # spells them and the census dropped both rows, silently, which is the failure this module
    # exists to prevent.
    #
    # The attribution is still `command_effects.js` and still honest: every cell in the joined
    # table holds a value only a running Fiji produces, which is what `session-cell` asserts. The
    # joiner adds no measurement -- it computes the union and the tier from what the two launches
    # recorded and refuses if the three witnesses in either half disagree.
    "tools/command_effects.js": ("command-effects.tsv", "command-effects-env.tsv"),
    "tools/dragdrop_reference.js": ("dragdrop-install.tsv",),
    "tools/dragdrop_rule.js": ("dragdrop-rule.tsv",),
    "tools/dragdrop_status.js": ("dragdrop-status.tsv",),
    "tools/repeat_reference.js": ("repeat-command-fiji.tsv", "repeat-command-env-fiji.tsv"),
    "tools/searchbar.js": ("search-reference.tsv",),
    # A COMPOSITION rather than a rename, which is the second shape this dict now holds.
    # `window_census.js` writes `OUT + "/window-census." + ARM + ".tsv"`, so the basename
    # exists only at run time and no literal the walk can see spells it. Four tables, two
    # arms: #172 drives the same seven labels closing nothing and then disposing every
    # showing unregistered window before each pass, and the difference between the two is
    # the ruling on whether the effect reference's reset may close a Script Editor.
    "tools/window_census.js": ("window-census.order.tsv", "window-census.reset.tsv",
                              "window-census-env.order.tsv",
                              "window-census-env.reset.tsv"),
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

#: The sweep's reading: one row per instrument, whether the session it books is one it needs.
SWEEP = WAYFINDER / "session-need.tsv"

#: How long one instrument gets under `jjs` before the sweep calls it a hang. An instrument that
#: needs the session almost always says so in under a second -- a `Java.type` for a Fiji class
#: throws, a null `Menus.getMenuBar()` raises -- so this bound is for the ones that open a window
#: and wait, which is a *different* answer and has to be distinguishable from a slow one.
SWEEP_TIMEOUT_S = 180.0

#: A string literal naming somewhere an instrument writes. `build/` is the convention; the two
#: exceptions matter more than the rule (see `repoint`).
OUT_ROOT = re.compile(r"""(['"])((?:[^'"\n]*?)build/[A-Za-z0-9_.-]+)([^'"\n]*)\1""")

#: Instruments the sweep does not run, and why. `prefs_isolation.js` is #149's own probe: it is
#: *built* to answer under both techniques and its launcher stages the directory it writes into, so
#: running it bare measures the staging rather than the instrument. Sweeping it would report
#: `threw` and mean nothing.
SWEEP_EXEMPT: dict[str, str] = {
    "tools/prefs_isolation.js": "#149's own two-technique probe -- its launcher stages its output",
}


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


def verdict(base: str, cell: list[str], bare: list[str], source: list[str],
            all_python: bool = False) -> str:
    """One word per table, strongest evidence first.

    `outside-the-jvm` is the fourth kind and it arrived by ratchet:
    [#161](https://github.com/aseeber/PyFiji/issues/161) widened the census to include the two Python
    launchers that take `Lock("fiji-session")`, and their env manifests promptly read `unclassified`
    -- correctly, because **no JVM wrote them**. `launch-forms-env.tsv` records the launcher's digest
    and `prefs-isolation-env.tsv` the jar and the JRE: they say what a reading was taken *against*,
    not what it read, so asking which technique produced them is a category error rather than an
    open question.

    **Three conditions, and the third was missing from the first draft**: every instrument naming it
    is Python, it carries no witness either way, *and* its owners dereference nothing session-only.
    Without that last clause the verdict swallowed `menutree.py`'s nine geometry tables — which are
    readings of a live Fiji's menus through Win32, and whose `robot` and `menubar` source witnesses
    say exactly that. No JVM wrote those files either. **"Nothing on the JVM side wrote this file" is
    a different claim from "this is not a reading of a session"**, and only the second licenses
    skipping the question.
    """
    if base in RETAKEN:
        return "technique-free"
    if all_python and not cell and not bare and not source:
        return "outside-the-jvm"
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
        all_python = all(rel.endswith(".py") for rel in named[base])
        kind = verdict(base, cell, bare, source, all_python)
        shown = (["retake"] if kind == "technique-free"
                 else ["no-jvm-wrote-it"] if kind == "outside-the-jvm"
                 else cell + [f"not:{b}" for b in bare] if cell or bare else source)
        out.append((base, kind, ",".join(shown) or "-", ",".join(named[base])))
    return out


def digests() -> list[tuple[str, str, str, str]]:
    """The re-taken tables' committed digests, so `--check` asserts them without a JVM."""
    have = committed()
    return [(base, "digest", "md5", hashlib.md5(have[base].read_bytes()).hexdigest())
            for base in sorted(RETAKEN) if base in have]


def jjs_instruments() -> list[str]:
    """The `fiji-session` instruments a `jjs` run could even be attempted on.

    `menutree.py` is Python driving the Windows menu API with a `Robot`, so it is not a script a
    JVM can be handed; it is reported rather than swept.
    """
    return [rel for rel in session_instruments() if rel.endswith(".js")]


def owned_tables() -> dict[str, list[str]]:
    """Instrument -> the committed tables its source names. `walk()` inverted."""
    out: dict[str, list[str]] = {}
    for base, tools in walk().items():
        for rel in tools:
            out.setdefault(rel, []).append(base)
    return {rel: sorted(names) for rel, names in out.items()}


def live_lines(src: str) -> str:
    """`src` with whole-line comments dropped.

    The refusal guard below asks whether an instrument still names the committed directory, and
    **twenty-two of these files name it in their header prose** — the findings doc each one points
    at. A guard that read the comments refused eleven instruments on the strength of a sentence,
    including three #160 had already measured as reproducing. Crude, and it has to be: a `//` at the
    start of a line is the only comment form these headers use.
    """
    return "\n".join(line for line in src.splitlines()
                     if not line.lstrip().startswith(("//", "*", "#")))


def repoint(src: str, stem: str) -> tuple[str, list[str]]:
    """Redirect the one thing that must not be written, and say where to look for output.

    **`build/` is left exactly where it is**, and that is the whole design. The first draft moved
    every `build/...` path an instrument named to a `-jjs` twin, on the reasonable-sounding theory
    that a re-take should not disturb anything -- and it changed the measurement: `build/convert-synth`
    is where `convert_reference.js` keeps synthetic *specimens*, so moving it took the inputs away
    and the instrument produced a shorter table, which the sweep then reported as `differs` for an
    instrument #160 had measured as byte-identical. **A path an instrument names is not necessarily
    a path it writes**, telling the two apart from source is guesswork, and `build/` is gitignored
    scratch that costs nothing to overwrite. So nothing is moved for its own protection.

    What *does* have to move is a write into `docs/wayfinder/`, because that is committed evidence.
    `open_dialog_reference.js` sets `OUT = REPO + '/docs/wayfinder/'` and `menutree.py` names its nine
    geometry tables there, so **those runs overwrite the reference in place** with no diff step and
    nothing to notice. That spelling is redirected into `build/<stem>-jjs/`, and `sweep_one` refuses
    to run any instrument whose patched source still names the committed directory.
    """
    scratch = f"build/{stem}-jjs"
    roots = sorted({m.group(2).split("build/", 1)[1].split("/")[0]
                    for m in OUT_ROOT.finditer(live_lines(src))})
    look = [f"build/{r}" for r in roots]
    if "docs/wayfinder" in live_lines(src):
        for spelling in ("/docs/wayfinder/", "/docs/wayfinder"):
            src = src.replace(spelling, "/" + scratch + "/")
        look.append(scratch)
    return src, sorted(set(look))


def committed_digests() -> dict[str, str]:
    """Every committed file under `docs/wayfinder/`, digested.

    The sweep's safety net, and deliberately a *net* rather than an analysis: it does not matter
    where an instrument writes or whether `repoint` understood it, because this says afterwards
    whether any committed byte moved. Three instruments name no output root this module can find,
    and this is why running them anyway is safe.
    """
    return {p.relative_to(WAYFINDER).as_posix(): hashlib.md5(p.read_bytes()).hexdigest()
            for p in WAYFINDER.rglob("*") if p.is_file()}


#: A cell that records *which build took the reading* rather than what the reading is.
VERSION_STAMP = re.compile(r"2\.14\.0|1\.54p|1\.8\.0_|Java 1\.")


def difference_kind(produced: str, committed: str) -> tuple[str, int]:
    """Whether the lines that differ are only provenance stamps. Returns (kind, how many).

    A reading that differs from the committed one **only** in its version banner did not need the
    session for its substance -- the session merely signed it. That is a different answer from a
    reading the session changed, and `differs` on its own does not distinguish them, so it is
    measured rather than eyeballed: two tables were inspected by hand and both turned out
    substantive, which is exactly the sample size that talks a session into a general claim.
    """
    was, now = committed.splitlines(), produced.splitlines()
    moved = [ln for ln in set(was) ^ set(now) if ln.strip()]
    if not moved:
        return "identical", 0
    if all(VERSION_STAMP.search(ln) for ln in moved):
        return "stamp-only", len(moved)
    return "substantive", len(moved)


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


def sweep_skip(rel: str) -> tuple[str, str] | None:
    """The verdict for an instrument the sweep must not run, or `None` to run it.

    Split out of the walk for the reason every predicate in this module has been: a mutation pass
    can only reach it here. Inside `sweep_one` the exemption was only exercised by a real sweep, so
    removing it changed nothing any test could see.
    """
    if rel in SWEEP_EXEMPT:
        return "records-both", SWEEP_EXEMPT[rel]
    return None


def safe_to_run(patched: str) -> bool:
    """Whether a re-pointed instrument still names the committed directory in live code.

    The last thing standing between a sweep and a reference table it would overwrite, and -- like
    `sweep_skip` -- only reachable by a test once it is out here. A `False` from this is a gap in
    coverage rather than a reading, which is why `refused` is a verdict and not a silence.
    """
    return "docs/wayfinder" not in live_lines(patched)


def written_since(roots: list[pathlib.Path], started: float) -> list[pathlib.Path]:
    """The files under `roots` that were written after `started`.

    Split out of the sweep so a test can put a stale file beside a fresh one and watch only the
    fresh one come back. Without that filter the sweep would match the **last launch's** leftovers
    in `build/` -- which agree with the committed table by construction -- and report `reproduced`
    for every instrument, which is precisely the answer #161 was hoping for. A check that can only
    confirm is not a check, and this is the one place in the sweep where that failure was silent.
    """
    return [p for root in roots for p in root.rglob("*")
            if p.is_file() and p.stat().st_mtime >= started]


def sweep_one(rel: str, have: dict[str, pathlib.Path],
              tables: list[str]) -> tuple[str, str]:
    """Run one instrument under `jjs` with its output re-pointed. Returns (outcome, detail).

    Every outcome is an answer, including the two failures: a `Java.type` for a Fiji class or a
    null `Menus.getMenuBar()` is the instrument saying it needs the session, which is a **measured**
    census entry where the header comment was a declared one.
    """
    skip = sweep_skip(rel)
    if skip is not None:
        return skip
    stem = pathlib.Path(rel).stem
    src = (REPO / rel).read_text(encoding="utf-8", errors="surrogateescape")
    patched, look = repoint(src, stem)
    for root in look:
        (REPO / root).mkdir(parents=True, exist_ok=True)
    if not safe_to_run(patched):
        return "refused", "the patched source still names the committed directory"
    work = REPO / "build" / "session-need"
    work.mkdir(parents=True, exist_ok=True)
    target = work / pathlib.Path(rel).name
    target.write_text(patched, encoding="utf-8", errors="surrogateescape")
    # Only files this run wrote count. `build/` keeps the last *launch*'s output, which of course
    # matches the committed table -- so without this every instrument would read `reproduced` and
    # the sweep would be measuring its own scratch directory. The mtime is taken before the JVM
    # starts, not after, so a file written in the first millisecond still counts.
    started = time.time()
    try:
        done = subprocess.run([str(JJS), "-cp", str(IJ_JAR), str(target)], cwd=str(REPO),
                              capture_output=True, text=True, errors="replace",
                              timeout=SWEEP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return "timed-out", f"no exit in {SWEEP_TIMEOUT_S:.0f}s -- it is waiting for something"
    if done.returncode != 0:
        first = [ln.strip() for ln in (done.stderr or "").splitlines() if ln.strip()]
        return "threw", (first[0][:160] if first else f"exit {done.returncode}")
    if not tables:
        return "no-committed-table", "nothing of its own to compare"

    # Matched by CONTENT, not by filename. Eight instruments write a build-side basename that
    # differs from the committed one (`searchbar.js` writes `searchbar.tsv` and the repo commits
    # `search-reference.tsv`), and the first draft of this sweep looked for the committed name and
    # reported `no-output` for three instruments that had written a perfectly good table. Matching
    # on content needs no name mapping in either direction and cannot be wrong about a rename.
    wrote = written_since([REPO / root for root in look], started)
    matched, unmatched = [], []
    for base in tables:
        want = have[base].read_bytes().decode("utf-8", "replace")
        if any(same_reading(base, p.read_bytes().decode("utf-8", "replace"), want)
               for p in wrote):
            matched.append(base)
        else:
            unmatched.append(base)
    if not wrote:
        return "no-output", f"wrote nothing into {', '.join(look) or '<nowhere>'}"
    kinds = []
    for base in unmatched:
        twin = next((p for p in wrote if p.name == base), None)
        if twin is None:
            kinds.append("not-written")
            continue
        kind, count = difference_kind(twin.read_bytes().decode("utf-8", "replace"),
                                      have[base].read_bytes().decode("utf-8", "replace"))
        kinds.append(f"{kind}({count})")
    if not matched:
        return "differs", (f"{len(wrote)} file(s) written, none of {len(tables)} committed "
                           f"matched: {', '.join(kinds[:4])}")
    if unmatched:
        return "partial", (f"{len(matched)} of {len(tables)} reproduced; "
                           f"{', '.join(f'{b} {k}' for b, k in zip(unmatched, kinds))[:120]}")
    return "reproduced", f"all {len(matched)} identical"


def sweep() -> list[tuple[str, str, str]]:
    """Every jjs `fiji-session` instrument, run without the session it books.

    The committed tables are digested either side. A sweep that changed one would have replaced
    launch-produced evidence with a `jjs` reading, which is the failure this whole line of tickets
    exists to prevent, so it stops rather than reports.
    """
    have, tables = committed(), owned_tables()
    before = committed_digests()
    rows = []
    # The `desktop` lock, and it was learned by watching: `open_dialog_reference.js` under `jjs`
    # gets as far as showing a modal native file dialog, which owns the screen until the timeout
    # expires. An instrument stripped of its Fiji can still reach the desktop, so a sweep that took
    # no lock would sit on top of whatever else was being captured -- which is the one collision
    # `desktop` exists for. `fiji-session` is deliberately *not* taken: nothing here launches Fiji.
    with fiji_locks.Lock("desktop"):
        for rel in jjs_instruments():
            outcome, detail = sweep_one(rel, have, tables.get(rel, []))
            rows.append((rel, outcome, detail))
            print(f"{outcome:19} {rel}  {detail}", flush=True)
            after = committed_digests()
            if after != before:
                # Named by direction, because the three cases want different fixes and the first
                # draft's "restore it from git" is wrong advice for two of them. `added` is the
                # likeliest and the least alarming: this net digests the *whole* directory, so a
                # findings doc written while the sweep runs is indistinguishable from an instrument
                # overwriting a reference. It stops either way -- that is the point of a net.
                changed = sorted(k for k in before if k in after and before[k] != after[k])
                added = sorted(set(after) - set(before))
                gone = sorted(set(before) - set(after))
                raise SystemExit(
                    f"{rel}: docs/wayfinder changed under the sweep and it stopped rather than "
                    f"report. changed={changed} added={added} removed={gone}. A `changed` or "
                    f"`removed` entry is an instrument writing over a reference -- restore it from "
                    f"git. An `added` entry is usually somebody editing docs while this ran; leave "
                    f"the file alone and rerun.")
    for rel in session_instruments():
        if not rel.endswith(".js"):
            rows.append((rel, "not-a-script",
                         "not a Nashorn script -- there is nothing to hand a JVM"))
    return sorted(rows)


def read_sweep() -> list[tuple[str, ...]]:
    if not SWEEP.exists():
        return []
    return [tuple(line.split("\t"))
            for line in SWEEP.read_text(encoding="utf-8").splitlines()[1:] if line]


def write_sweep(rows: list[tuple[str, str, str]]) -> None:
    SWEEP.write_text("\n".join(["instrument\toutcome\tdetail"] + ["\t".join(r) for r in rows])
                     + "\n", encoding="utf-8")


def needs_session_measured() -> dict[str, bool]:
    """Per instrument, whether the sweep says the session is needed -- the measured census.

    `reproduced` is the only outcome that says *no*, and it says it about the **committed
    specimens** rather than about the instrument for all time.
    """
    return {rel: outcome != "reproduced" for rel, outcome, _ in read_sweep()}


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
    ap.add_argument("--sweep", action="store_true",
                    help="run every jjs session instrument without the session it books")
    ap.add_argument("--check", action="store_true", help="--rows against the committed table")
    args = ap.parse_args(argv)

    if args.sweep:
        # Not named `rows`: that is this module's own function, and a local of the same name
        # shadows it for the whole of `main`, so `--rows` died with an UnboundLocalError.
        swept = sweep()
        write_sweep(swept)
        counts: dict[str, int] = {}
        for _, outcome, _ in swept:
            counts[outcome] = counts.get(outcome, 0) + 1
        print()
        for outcome in sorted(counts):
            print(f"{counts[outcome]:3}  {outcome}")
        print(f"wrote {SWEEP.relative_to(REPO).as_posix()}")
        return 0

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
