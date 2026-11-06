"""Audit an IJ_Prefs.txt key by key, and build the committed fixture from it.

    python tools/prefs_audit.py                 audit ~/.imagej/IJ_Prefs.txt
    python tools/prefs_audit.py --doc            rewrite docs/wayfinder/ij-prefs-audit.md
    python tools/prefs_audit.py --fixture        rewrite docs/wayfinder/ij-prefs-fixture.txt
    python tools/prefs_audit.py --file PATH      audit some other file

Written for [#30](https://github.com/aseeber/PyFiji/issues/30). The audit answers
one question per key — *can this change what PyFiji does?* — and it is a command
rather than a session's notes because the answer moves whenever a new command is
built: a key that fed nothing yesterday feeds `ZProjector` tomorrow.

Three columns carry the whole thing. **category** sorts the 196 keys into the six
kinds that matter. **site** cites where ij1 1.54p reads the key, so no claim here
has to be taken on trust. **default** is the literal default at that read site,
which makes `is_default` computed rather than asserted — and that is the column
that does the work: a key sitting at ij1's default cannot change what a PyFiji
serving defaults does, however important the setting sounds.

The fixture is this file with **filesystem paths replaced** and nothing else
touched, so the test suite gets all 196 keys, every escape, and every behaviour
value without the repository carrying a listing of anyone's drive.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import prefs  # noqa: E402  — after the path insert

DOC = ROOT / "docs" / "wayfinder" / "ij-prefs-audit.md"
FIXTURE = ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt"

# key pattern, category, ij1 read site, literal default at that site (None = ij1
# ships none, so any value is the user's).
RULES: list[tuple[str, str, str, str | None]] = [
    (r"^plugin\d\d$", "hotkey", "Menus.java:603 installPlugins, at startup", None),

    (r"^prefs\.options$", "bitfield", "Prefs.java:554 loadOptions", "549457938"),
    (r"^prefs\.options2$", "bitfield", "Prefs.java:585 loadOptions", "2"),

    (r"^roicolor$", "behaviour", "Roi.java:71 static init", "#FFFF00"),
    (r"^showcolor$", "behaviour", "ImageCanvas.java:50 static init", "#00FFFF"),
    (r"^fcolor$", "behaviour", "Toolbar.java:102 static init", "#FFFFFF"),
    (r"^bcolor$", "behaviour", "Toolbar.java:103 static init", "#000000"),
    (r"^measurements$", "behaviour", "Analyzer.java:40, AREA+MEAN+MIN_MAX", "19"),
    (r"^precision$", "behaviour", "Analyzer.java:42 static init", "3"),
    (r"^menu\.size$", "behaviour", "Menus.java:93; Menus.java:80 is 15 on Windows", "15"),
    (r"^ap\.options$", "behaviour", "ParticleAnalyzer.java:98, CLEAR_WORKSHEET", "64"),
    (r"^new\.width$", "behaviour", "NewImage.java:26 static init", "512"),
    (r"^new\.height$", "behaviour", "NewImage.java:27 static init", "512"),
    (r"^new\.slices$", "behaviour", "NewImage.java:28 static init", "1"),
    (r"^new\.type$", "behaviour", "NewImage.java:29, GRAY8", "0"),
    (r"^new\.fill$", "behaviour", "NewImage.java:30, FILL_BLACK", "1"),
    (r"^raw\.type$", "behaviour", "ImportDialog.java:32 static init", "0"),
    (r"^raw\.width$", "behaviour", "ImportDialog.java:33 static init", "512"),
    (r"^raw\.height$", "behaviour", "ImportDialog.java:34 static init", "512"),
    (r"^raw\.offset$", "behaviour", "ImportDialog.java:35 static init", "0"),
    (r"^raw\.n$", "behaviour", "ImportDialog.java:36 static init", "1"),
    (r"^raw\.gap$", "behaviour", "ImportDialog.java:37 static init", "0"),
    (r"^raw\.options$", "behaviour", "ImportDialog.java:59 static init", "0"),
    (r"^pp\.width$", "behaviour", "PlotWindow.java:108; WIDTH is :24", "600"),
    (r"^pp\.height$", "behaviour", "PlotWindow.java:109; HEIGHT is :25", "340"),
    (r"^pp\.fontsize$", "behaviour", "PlotWindow.java:52; FONT_SIZE is :26", "14"),
    (r"^pp\.options$", "behaviour", "PlotWindow.java:106, SAVE_X_VALUES", "1"),
    (r"^jpeg$", "behaviour", "FileSaver.java:24, DEFAULT_JPEG_QUALITY", "85"),
    (r"^fps$", "behaviour", "Animator.java:12", "7.0"),
    (r"^noise\.sd$", "behaviour", "Filters.java:11", "25.0"),
    (r"^div-by-zero$", "behaviour", "FloatBlitter.java:15", "Infinity"),

    (r"^\.zproject\.method$", "behaviour", "ZProjector.java:27, per instance; AVG", "0"),
    (r"^\.resizer\.zero$", "behaviour", "CanvasResizer.java:14, per instance", "false"),
    (r"^\.threshold\.mode$", "behaviour", "ThresholdAdjuster.java:97, RED", "0"),
    (r"^\.threshold\.dark$", "behaviour",
     "ThresholdAdjuster.java:211 — default IS blackBackground, itself a pref", "true"),
    (r"^\.threshold\.no-reset$", "behaviour", "ThresholdAdjuster.java:220", "true"),
    (r"^\.threshold\.raw$", "behaviour", "ThresholdAdjuster.java:229", "false"),

    (r"^ij\.[xy]$", "geometry", "ImageJ.java:106, saved at :721-722", None),
    (r"\.loc$", "geometry", "Prefs.getLocation, Prefs.java:645-670", None),
    (r"^\.(log|results)\.(width|height)$", "geometry", "TextWindow / TextPanel", None),
    (r"^\.Control_Panel\.", "geometry", "ControlPanel, 'x y w h' in one value", None),

    (r"^\.recent\.command", "recent-commands", "fiji.util.Recent_Commands (Fiji)", None),
    (r"^recent\d\d$", "recent-files", "Menus.java:1700, File > Open Recent", None),
    (r"^dir\.image$", "last-path", "OpenDialog.getDefaultDirectory", None),
    (r"^\.import\.sequence\.dir$", "last-path", "FolderOpener", None),
    # A last-used *file*, not a directory, which is why the bucket is
    # "last-path" rather than "last-dir".
    (r"^\.avi\.reader\.path$", "last-path", "AVI_Reader", None),

    (r"^\.bioformats\.", "bio-formats", "loci.plugins — out of scope, no JVM", None),
]

#: Keys whose value is a filesystem path. Redacted in the fixture: the point of
#: committing it is the parser and the behaviour values, not anyone's drive.
PATH_KEYS = ("last-path", "recent-files")


def redact_home(path) -> str:
    """`path` with the running user's home replaced by `<home>`.

    The per-key redaction above covered the *values* and missed the one path that is
    not a value: `write_doc` printed the `IJ_Prefs.txt` it read from into the
    document's first line, so `docs/wayfinder/ij-prefs-audit.md` published the home
    directory under a heading about redaction. `tools/redaction_sweep.py` is what
    found it, which is the argument for sweeping committed source and not only
    freshly generated TSVs.
    """
    s = str(path).replace("\\", "/")
    home = str(Path.home()).replace("\\", "/").rstrip("/")
    return "<home>" + s[len(home):] if home and s.startswith(home) else s


def classify(key: str) -> tuple[str, str, str | None]:
    for pattern, category, site, default in RULES:
        if re.search(pattern, key):
            return category, site, default
    return "UNCLASSIFIED", "", None


def audit(path: Path):
    values = prefs.parse_properties(path.read_text(encoding="latin-1"))
    rows = []
    for key in sorted(values):
        category, site, default = classify(key)
        value = values[key]
        rows.append({
            "key": key, "value": value, "category": category, "site": site,
            "default": default,
            "is_default": None if default is None else value == default,
            "dotted": key.startswith("."),
        })
    return rows


def decided(rows):
    """The keys whose value is the user's rather than ij1's — the short list the
    whole audit exists to produce."""
    return [r for r in rows
            if r["category"] in ("behaviour", "bitfield", "hotkey")
            and r["is_default"] is not True]


def write_fixture(rows, out: Path) -> None:
    lines = [
        "# A REDACTED COPY of the team's ~/.imagej/IJ_Prefs.txt, 1.54p, for tests.",
        "# Every key and every behaviour value is the real one. The values of the",
        "# recent-files and last-directory keys are replaced with synthetic paths,",
        "# escaped the same way, because committing them would publish a listing of",
        "# somebody's drive and the tests need the escaping rather than the paths.",
        "# Regenerate with: python tools/prefs_audit.py --fixture",
    ]
    for i, r in enumerate(rows):
        key, value = r["key"], r["value"]
        if r["category"] in PATH_KEYS:
            stem = "dir" if r["category"] == "last-path" else f"file{i:02d}"
            value = f"C:\\fixture\\{stem}" + ("\\" if r["category"] == "last-path"
                                              else ".tif")
        lines.append(f"{_escape_key(key)}={_escape_value(value)}")
    out.write_text("\n".join(lines) + "\n", encoding="latin-1")


def _escape_key(k: str) -> str:
    """`Properties.saveConvert(key, escapeSpace=true, escapeUnicode=true)`.

    **Was a four-character regex here until
    [#649](https://github.com/aseeber/PyFiji/issues/649)**, which gave the port a file to
    write and therefore a real `Properties.store` in `prefs.save_convert`. Two spellings of
    one escape rule is the shape #636 paid for in `TextRoi`'s baseline, so this is the
    shared one — and the committed fixture is byte-identical through the change, because
    no key in it carries a tab or a character outside ASCII.
    """
    return prefs.save_convert(k, True)


def _escape_value(v: str) -> str:
    """`Properties.saveConvert(value, escapeSpace=false, escapeUnicode=true)`.

    The asymmetry is the second argument: a key escapes every space and a value escapes
    only a leading one. See `_escape_key` for why both now call one function."""
    return prefs.save_convert(v, False)


def write_doc(rows, path: Path, out: Path) -> None:
    from collections import Counter
    counts = Counter(r["category"] for r in rows)
    dec = decided(rows)
    body = [
        "# Every key in the team's IJ_Prefs.txt, and whether it can change PyFiji",
        "",
        f"{len(rows)} keys, from `{redact_home(path)}` at ImageJ 1.54p. Regenerate with",
        "`python tools/prefs_audit.py --doc`; the decision this feeds is",
        "[ADR 0011](../adr/0011-preferences.md) and the *effect* of the same file on a",
        "running Fiji is measured separately in [`prefs-reference.txt`](prefs-reference.txt).",
        "",
        "**The audit's answer in one line: of 196 keys, "
        f"{len(dec)} hold a value the team chose rather than ij1's default**, and every",
        "one of those belongs either to the shortcut mechanism or to a command PyFiji has",
        "not built. Nothing in the file reaches milestone 1.",
        "",
        "| category | keys | what it can change |",
        "| --- | --- | --- |",
        f"| recent-commands | {counts['recent-commands']} | Fiji's own"
        " `Recent_Commands` list; [#15](https://github.com/aseeber/PyFiji/issues/15)'s |",
        f"| behaviour | {counts['behaviour']} | a setting a command reads |",
        f"| bio-formats | {counts['bio-formats']} | nothing: no JVM, so no"
        " `loci.plugins` |",
        f"| recent-files | {counts['recent-files']} | `File ▸ Open Recent`'s rows |",
        f"| geometry | {counts['geometry']} | where a window opens |",
        f"| hotkey | {counts['hotkey']} | **menu rows and accelerators** |",
        f"| last-path | {counts['last-path']} | which folder or file a dialog starts at |",
        f"| bitfield | {counts['bitfield']} | 46 packed bits, 11 of them inert |",
        "",
        "## The keys whose value is the team's, not ij1's",
        "",
        "| key | value | ij1's default | read at |",
        "| --- | --- | --- | --- |",
    ]
    for r in dec:
        default = "—" if r["default"] is None else f"`{r['default']}`"
        body.append(f"| `{r['key']}` | `{r['value']}` | {default} | {r['site']} |")
    body += [
        "",
        "`prefs.options` is on that list and should not be read as configuration:",
        "its four differing bits are all ones `loadOptions` does not read, and",
        "`549457938 - (1<<1) - (1<<12) + (1<<14) + (1<<17)` is exactly `549601296`.",
        "The team's value *is* ij1's default put through one save. See",
        "`ij1/prefs.py`'s `Bit.loaded`.",
        "",
        "## Every key",
        "",
        "| key | value | category | at ij1's default? | read at |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        flag = {True: "yes", False: "**no**", None: "n/a"}[r["is_default"]]
        value = r["value"]
        if r["category"] in PATH_KEYS:
            value = "<path, redacted>"
        body.append(f"| `{r['key']}` | `{value}` | {r['category']} | {flag} "
                    f"| {r['site']} |")
    out.write_text("\n".join(body) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", type=Path, default=None,
                    help="the file to audit; default is ij1's own search")
    ap.add_argument("--doc", action="store_true", help=f"rewrite {DOC.name}")
    ap.add_argument("--fixture", action="store_true", help=f"rewrite {FIXTURE.name}")
    args = ap.parse_args(argv)

    path = args.file or prefs.prefs_path()
    if path is None:
        print("no IJ_Prefs.txt found", file=sys.stderr)
        return 1
    rows = audit(path)
    unclassified = [r["key"] for r in rows if r["category"] == "UNCLASSIFIED"]
    if unclassified:
        print(f"UNCLASSIFIED keys, add a rule: {unclassified}", file=sys.stderr)
        return 2

    if args.doc:
        write_doc(rows, path, DOC)
        print(f"wrote {DOC}")
    if args.fixture:
        write_fixture(rows, FIXTURE)
        print(f"wrote {FIXTURE}")
    if not (args.doc or args.fixture):
        from collections import Counter
        print(f"{len(rows)} keys in {path}")
        for category, n in Counter(r["category"] for r in rows).most_common():
            print(f"  {category:<16} {n}")
        print(f"\nthe team's own choices ({len(decided(rows))}):")
        for r in decided(rows):
            default = "no ij1 default" if r["default"] is None else f"vs {r['default']}"
            print(f"  {r['key']:<22} = {r['value'][:44]:<46} {default}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
