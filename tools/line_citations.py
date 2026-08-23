"""Which `# :NNN` citations name a line that does not hold what the statement passes (#182).

`src/pyfiji/ij1/` is a line-for-line transcription, and a bare `# :NNN` on a statement is its
claim about ij1's own source: *this line of the file this function's docstring names is the line I
am transcribing.* There are four thousand-odd of them and nothing had ever checked one.

WHY THIS ONE IS CHECKABLE WHEN #152 SAID NO GENERAL CHECK EXISTS
---------------------------------------------------------------
[#152](https://github.com/aseeber/PyFiji/issues/152) measured the general case and closed it: a
number written in prose about ij1 has no oracle here -- 710 disagreements over 132 comment blocks
of which 2 were real -- so *"do not write a count next to a value that can be read"* is the rule
and there is no instrument.

**A citation that names a line and a value in the SAME statement is the exception, and the oracle
is inside the claim.** `add_plug_in_item(file, "Close", ...)  # :131` says two things at once, and
the second checks the first: `Menus.java:131` either contains `"Close"` or it does not. Nothing is
counted, nothing is inferred from prose, and the answer is a substring test against a tree this
repo already vendors for `macro_fork` and `mechanism_reach`.

THE RULE, AND EVERY GATE IT NEEDS
---------------------------------
A citation is **checked** when all four hold, and each of the four earned its place by removing a
false positive it was measured to produce:

1. The comment is a **bare** `# :NNN` or `# :NNN-MMM` at the end of a line. One that names its own
   file (`# Executer.java:130`) carries its anchor and is not this tool's business.
2. The enclosing function's docstring, else the module's, names an `<Name>.java` that the vendored
   tree holds. That is the **anchor** -- what a bare `:NNN` is relative to.
3. The statement's OWN lines -- its extent minus every nested statement's -- pass a string literal
   and call something. Own lines are the load-bearing part: `if path is None:  # :223` spans its
   whole body, and reading the body's literals as the header's claim invents disagreements by the
   dozen.
4. Some name the statement calls is a name ij1 calls too, underscores and case ignored, so
   `add_plug_in_item` matches `addPlugInItem` and `show_status` matches `showStatus`. This gate
   keeps PyFiji's own vocabulary out: `self.refuse("fonts")  # :66` passes a literal ij1 writes in
   a different method, and `refuse` is not a name ij1 has.

Then, for each literal the anchor file writes **anywhere**: at least one occurrence must fall
inside the cited range. A literal ij1 never writes is not evidence either way and is skipped; one
it writes only elsewhere is the finding.

Single-character literals are matched in both quote forms, because java writes a char as `'_'`
where Python has no char type -- `name.replace("_", " ")  # :972` cites the line that does exactly
that, and matching only the double-quoted form reported it as drift.

WHAT IT FOUND, AND THE SHAPE OF THE MISTAKE
-------------------------------------------
Read the figures off the report. The finding that motivated the ticket is that
`Menus.addMenuBar`'s citations were **one mistake propagated, not fifty-five**: the three before
the `Show Folder` submenu landed, that submenu's own loop was cited one line late, and every
citation after it inherited the slip -- then a second line went missing at the `IJ.isMacOSX()`
branch and the rest of the method ran two late. A sequence maintained by counting forward from the
previous comment drifts from the first slip to the end of the function, which is why the check is
worth more than the corrections: the same drift re-forms the next time a row is inserted.

    python tools/line_citations.py                  # the census, per file
    python tools/line_citations.py --check          # the ratchet
    python tools/line_citations.py --file menus.py  # one file, every disagreement named
"""
from __future__ import annotations

import argparse
import ast
import collections
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "pyfiji"
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

CITE = re.compile(r"#\s*:(\d+)(?:-(\d+))?\s*$")
ANCHOR = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\.java\b")


class Cite:
    """One bare citation, and everything a verdict on it needs."""

    def __init__(self, path, func, anchor, line, a, b, literals, calls):
        self.path, self.func, self.anchor = path, func, anchor
        self.line, self.a, self.b = line, a, b
        self.literals, self.calls = literals, calls

    @property
    def where(self) -> str:
        return f"{self.path.relative_to(ROOT).as_posix()}:{self.line}"

    @property
    def cited(self) -> str:
        return f":{self.a}" + (f"-{self.b}" if self.b != self.a else "")


_java: dict[str, list[str] | None] = {}


def java(name: str) -> list[str] | None:
    """The vendored `<Name>.java` split into lines, or None where the tree has not got it."""
    if name not in _java:
        hits = sorted(TREE.rglob(name)) if TREE.exists() else []
        _java[name] = (io.open(hits[0], encoding="utf-8", errors="replace").read().split("\n")
                       if hits else None)
    return _java[name]


def _anchor_of(doc: str | None) -> str | None:
    """The `<Name>.java` a docstring's FIRST PARAGRAPH names, which is where this repo puts the
    method it transcribes: *"`Executer.openRecent`, `Executer.java:242-253`, without the open."*

    The first paragraph and not the whole docstring, because a long one cites other files in
    prose and the first of those is not what a bare `:NNN` counts from. `url_opener`'s
    `open_url_image` opens *"`:83-103` -- the fifth arm"* and names `Opener.java` thirty lines
    down; reading that as the anchor put every one of its citations against the wrong file.
    """
    if not doc:
        return None
    head = doc.split("\n\n", 1)[0]
    m = ANCHOR.search(head)
    return m.group(1) + ".java" if m else None


def _literals_by_line(tree: ast.Module) -> dict[int, list[str]]:
    """Every string literal, by the line it starts on, read off the AST rather than the tokens.

    Two reasons it is the AST. **Implicit concatenation is the literal**, and a transcription uses
    it to keep a long argument inside the line limit: `'ij.plugin.BrowserLauncher'` followed by
    `'("https://...")'` is one string, and ij1 writes the whole of it on one line -- reading the
    two halves as two literals reported the line that holds it as silent. And **an f-string's
    pieces are not literals at all**, so they are skipped: the same row spelled with `IJ.URL2`
    interpolated has no literal for its argument, which is the honest answer rather than a prefix.
    """
    out = collections.defaultdict(list)
    inside_fstring = {id(n) for parent in ast.walk(tree)
                      if isinstance(parent, ast.JoinedStr)
                      for n in ast.walk(parent) if n is not parent}
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if id(node) in inside_fstring or id(node) in docstrings:
            continue
        if node.value and "\n" not in node.value:
            out[node.lineno].append(node.value)
    return out


def _own_lines(st: ast.stmt) -> list[int]:
    """A statement's extent minus every nested statement's, so a compound statement's own lines
    are its header and its body's literals stay with the body."""
    span = set(range(st.lineno, (st.end_lineno or st.lineno) + 1))
    for sub in ast.walk(st):
        if sub is not st and isinstance(sub, (ast.stmt, ast.ExceptHandler)):
            span -= set(range(sub.lineno, (sub.end_lineno or sub.lineno) + 1))
    return sorted(span)


def _calls(st: ast.stmt, keep: set[int]) -> set[str]:
    out = set()
    for node in ast.walk(st):
        if isinstance(node, ast.Call) and getattr(node.func, "lineno", None) in keep:
            func = node.func
            if isinstance(func, ast.Name):
                out.add(func.id)
            elif isinstance(func, ast.Attribute):
                out.add(func.attr)
    return out


def citations(root: pathlib.Path | None = None) -> list[Cite]:
    """Every bare `# :NNN` under `src/pyfiji`, with its anchor, its literals and its call names."""
    out = []
    for path in sorted((root or SRC).rglob("*.py")):
        text = io.open(path, encoding="utf-8").read()
        lines = text.split("\n")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        literals = _literals_by_line(tree)
        module_anchor = _anchor_of(ast.get_docstring(tree))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            anchor = _anchor_of(ast.get_docstring(node)) or module_anchor
            # A nested function's statements belong to IT, not to this one. Without this,
            # `command_finder.command_paths`' inner `parse` had its two citations read twice --
            # once against its own anchor and once against the enclosing function's, which is a
            # different file whenever the two docstrings disagree.
            nested = set()
            for sub in ast.walk(node):
                if sub is not node and isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    nested |= set(range(sub.lineno, (sub.end_lineno or sub.lineno) + 1))
            for st in ast.walk(node):
                if not isinstance(st, ast.stmt) or st is node or st.lineno in nested:
                    continue
                own = _own_lines(st)
                cited = [ln for ln in own if CITE.search(lines[ln - 1])]
                if not cited:
                    continue
                # One citation owns the whole statement; several split its own lines between them,
                # so a tuple with a citation per row is read a row at a time.
                if len(cited) == 1:
                    groups = [(own, cited[0])]
                else:
                    groups, prev = [], -1
                    for c in cited:
                        groups.append(([ln for ln in own if prev < ln <= c], c))
                        prev = c
                for keep, c in groups:
                    m = CITE.search(lines[c - 1])
                    a = int(m.group(1))
                    b = int(m.group(2) or m.group(1))
                    have = list(dict.fromkeys(l for ln in keep for l in literals.get(ln, [])))
                    out.append(Cite(path, node.name, anchor, c, a, b, have, _calls(st, set(keep))))
    return out


def java_forms(literal: str) -> list[str]:
    """How java would have to write this string, as source text.

    Two asymmetries, and both were measured as false positives before they were handled. **Java
    writes a char in single quotes** where Python has only a one-character string, so
    `name.replace("_", " ")` transcribes `replace('_', ' ')` and a double-quoted-only search reads
    the line it cites as silent. And **the escaping is the java source's, not Python's**: the
    literal `\\` is one character to `ast.literal_eval` and two to the file it must be found in, so
    `directory.endsWith("\\\\")` holds a one-character string and does not contain `"\\"`.
    """
    esc = literal.replace("\\", "\\\\")
    forms = ['"' + esc.replace('"', '\\"') + '"']
    if len(literal) == 1:
        forms.append("'" + esc.replace("'", "\\'") + "'")
    return forms


def occurrences(src: list[str], literal: str) -> list[int]:
    """Every 1-based line of `src` writing `literal`, in any form java could write it in."""
    forms = java_forms(literal)
    return [i + 1 for i, line in enumerate(src) if any(f in line for f in forms)]


def calls_ij1(src: list[str], names: set[str]) -> bool:
    """Does ij1 call any of these names, underscores and case ignored?"""
    text = "\n".join(src)
    for name in names:
        bare = name.replace("_", "")
        if bare and re.search(r"\b" + re.escape(bare) + r"\s*\(", text, re.I):
            return True
    return False


class Verdict:
    """A checked citation and the literals whose only occurrences are outside its range."""

    def __init__(self, cite: Cite, drifted: list[tuple[str, list[int]]]):
        self.cite, self.drifted = cite, drifted

    def __repr__(self) -> str:
        return f"<{self.cite.where} cited {self.cite.cited} {self.drifted}>"


def audit(cites: list[Cite] | None = None) -> dict:
    """Partition the citations, and of the checked ones name those that disagree."""
    cites = cites if cites is not None else citations()
    out = {k: [] for k in ("checked", "drift", "no_anchor", "no_tree", "no_call", "no_oracle")}
    out["all"] = cites
    for cite in cites:
        if not cite.anchor:
            out["no_anchor"].append(cite)
            continue
        src = java(cite.anchor)
        if src is None:
            out["no_tree"].append(cite)
            continue
        if not cite.calls or not calls_ij1(src, cite.calls):
            out["no_call"].append(cite)
            continue
        bad, oracle = [], False
        for literal in cite.literals:
            occ = occurrences(src, literal)
            if not occ:
                continue
            oracle = True
            if not any(cite.a <= o <= cite.b for o in occ):
                bad.append((literal, occ))
        if not oracle:
            out["no_oracle"].append(cite)
            continue
        out["checked"].append(cite)
        if bad:
            out["drift"].append(Verdict(cite, bad))
    return out


def nearest_landing(cite: Cite, reach: int = 40) -> int | None:
    """The smallest shift at which java holds a name the statement calls and every literal it
    passes -- the WEAKER, name-based oracle, and it is a report and never a gate.

    The literal oracle asks whether the cited line holds a value; this asks whether it holds a
    call. It sees far more citations, because most statements pass no literal at all, and it is
    much looser: `get(`, `add(` and `size(` are everywhere, so a lone citation can land on a
    coincidence forty lines away. Read the histogram and not a single row: a *constant* shift over
    a function is a whole transcription taken against another copy of the file, and a run of 0,
    then 1, then 2 is somebody counting forward from the previous comment.
    """
    src = java(cite.anchor) if cite.anchor else None
    if src is None or not cite.calls:
        return None
    names = [n.replace("_", "") for n in cite.calls if n]
    for shift in sorted(range(-reach, reach + 1), key=abs):
        a, b = cite.a + shift, cite.b + shift
        if a < 1 or b > len(src):
            continue
        window = "\n".join(src[a - 1:b])
        if not any(re.search(r"\b" + re.escape(n) + r"\s*\(", window, re.I) for n in names):
            continue
        wrote = [l for l in cite.literals if occurrences(src, l)]
        if wrote and not all(any(f in window for f in java_forms(l)) for l in wrote):
            continue
        return shift
    return None


# Every function whose citations disagree today, with the count `--check` holds it to. A drift is
# a wrong claim in the tree, so this is a DEBT and not a licence: #182 fixed `Menus.addMenuBar`,
# which is what it was scoped to, and left these measured rather than half-corrected -- a
# subset-corrected function is worse than an uncorrected one, because a reader can no longer tell
# which convention a comment follows. The count is what moves: red when it grows, and red when it
# falls, because an unread pin is how a debt stops being one.
DRIFT_DEBT = {
    "folder_opener.show_dialog": (4, "#217: the dialog's rows read one line late"),
    "macro_installer.install": (3, "#217: an off-by-one run through the AutoRun arms"),
    "macro_installer.add_shortcut": (1, "#217: the whole function reads against another copy of "
                                       "the file, not a slip -- its own docstring cites a "
                                       "declaration line that is not the declaration"),
    "executer.is_example": (1, "#217: `Editor.openExample` is nowhere near the cited range"),
    "generic_dialog.add_string_field": (1, "#217: a range one line short of the replace it names"),
    "image_plus.crop_options": (1, "#217: the option parser reads two lines late"),
    "opener.convert_gray_jpeg_to_8_bits": (1, "#217: cites the javadoc above the method"),
    "url_opener.open_sample": (1, "#217: the mid-slice jump reads one line late"),
}


def _key(cite: Cite) -> str:
    return f"{cite.path.stem}.{cite.func}"


def findings(a: dict | None = None) -> list[str]:
    """Everything `--check` fails on. Both directions on the debt, and every undebted drift."""
    a = a if a is not None else audit()
    out = []
    if not TREE.exists():
        # A NOTE, and `check` keeps it out of the exit code on purpose: without the tree there
        # is no oracle, and an instrument that goes red in every clone is one nobody runs. Its
        # test fires it by moving TREE, so it is not exempt from the clause census.
        out.append(f"NOTE: no source tree at {TREE.relative_to(ROOT).as_posix()}, so there is "
                   f"no oracle and nothing below was checked")
        return out
    seen = collections.Counter(_key(v.cite) for v in a["drift"])
    for verdict in a["drift"]:
        if _key(verdict.cite) in DRIFT_DEBT:
            continue
        literal, occ = verdict.drifted[0]
        out.append(f"DRIFT: {verdict.cite.where} cites {verdict.cite.anchor}{verdict.cite.cited} "
                   f"and passes {literal!r}, which that file writes at "
                   f"{occ[:4]} and not there. Either the citation is wrong or the statement is.")
    for key, (want, why) in sorted(DRIFT_DEBT.items()):
        got = seen.get(key, 0)
        if got > want:
            out.append(f"DEBT GREW: {key} disagrees on {got} citation(s) against a pinned {want} "
                       f"({why}). A new wrong citation landed in a function nobody has corrected.")
        elif got < want and got:
            out.append(f"DEBT PAID: {key} disagrees on {got} against a pinned {want}. If the "
                       f"function was corrected, correct the pin in the same commit.")
        elif not got:
            out.append(f"DEAD DEBT ENTRY: {key} is pinned at {want} and disagrees on nothing. "
                       f"Delete the entry and the sentence that quotes it.")
    for cite in a["no_tree"]:
        out.append(f"UNKNOWN ANCHOR: {cite.where} counts from {cite.anchor}, which the vendored "
                   f"tree has not got. A bare citation against a file nobody can open is "
                   f"unfalsifiable, which is the whole thing this tool exists to end.")
    return out


def report(a: dict, out=sys.stdout) -> None:
    print(f"{len(a['all'])} bare citations, {len(a['checked'])} checked by the literal oracle, "
          f"{len(a['drift'])} disagreeing", file=out)
    print(f"  not checked: {len(a['no_anchor'])} whose function and module name no .java, "
          f"{len(a['no_tree'])} counting from a file not in the tree, "
          f"{len(a['no_call'])} calling nothing ij1 calls, "
          f"{len(a['no_oracle'])} passing no literal ij1 writes", file=out)
    by = collections.Counter(_key(v.cite) for v in a["drift"])
    files = collections.Counter(c.path.name for c in a["checked"])
    print(f"  checked over {len(files)} file(s); the five widest: "
          f"{', '.join('%s %d' % kv for kv in files.most_common(5))}", file=out)
    for key, n in by.most_common():
        debt = DRIFT_DEBT.get(key)
        print("  %-40s %d%s" % (key, n, "  (debt: %s)" % debt[1] if debt else ""), file=out)


def print_shifts(a: dict, out=sys.stdout) -> None:
    """The weaker name oracle over every citation, as a per-function histogram."""
    per = collections.defaultdict(collections.Counter)
    for cite in a["all"]:
        per[_key(cite)][nearest_landing(cite)] += 1
    moved = {k: h for k, h in per.items() if any(s for s in h if s)}
    total = sum(v for h in moved.values() for s, v in h.items() if s)
    print(f"{len(moved)} function(s) hold a citation the name oracle lands elsewhere, "
          f"{total} citation(s) in all", file=out)
    for key, hist in sorted(moved.items(), key=lambda kv: -sum(v for s, v in kv[1].items() if s)):
        shown = {s: n for s, n in sorted(hist.items(), key=lambda x: (x[0] is None, x[0]))}
        print("  %-40s %s" % (key, shown), file=out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 on an undebted drift, or on a debt that moved either way")
    ap.add_argument("--file", default=None, help="name every disagreement in one file")
    ap.add_argument("--shifts", action="store_true",
                    help="the weaker name oracle, per function, as a histogram of shifts")
    args = ap.parse_args(argv)
    a = audit()
    bad = findings(a)
    if args.check:
        for line in bad:
            print(line)
        hard = [f for f in bad if not f.startswith("NOTE:")]
        print(f"{len(a['checked'])} citation(s) checked, {len(a['drift'])} disagreeing, "
              f"{len(bad)} finding(s)")
        return 1 if hard else 0
    report(a)
    if args.shifts:
        print_shifts(a)
    if args.file:
        for verdict in a["drift"]:
            if args.file in verdict.cite.path.name:
                for literal, occ in verdict.drifted:
                    print("%-30s %-28s cited %-10s %-28r at %s"
                          % (verdict.cite.where, verdict.cite.func, verdict.cite.cited,
                             literal, occ[:6]))
    for line in bad:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
