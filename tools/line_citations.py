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

THE HALF NO ORACLE HERE CAN SEE, AND WHY #217 SAYS SO OUT LOUD
--------------------------------------------------------------
[#217](https://github.com/aseeber/PyFiji/issues/217) paid `DRIFT_DEBT` off -- the eight debted
functions, two siblings they cite, and `menus.add_item`, which the residue reading below found
rather than the debt. Those eleven functions carry **197** citations between them and the literal
oracle reaches **22**: the rest are docstring ranges, inline comments and bare citations passing
no literal ij1 writes, and **nothing in this repository can check one of them.** So the
corrections divide into a checked handful and a hand reading, and `CORRECTED` records which
functions had the hand reading and what shape each one's drift was, because the shape is the part
a later reader can re-derive.

`print_shifts` is the derivable half, and it is a **report and never a gate**. #182 measured why
the name oracle cannot be one and #217 left that alone; what #217 added is that its total gets
partitioned by `shape_of` before anyone quotes it, so a collision on `get(` is named rather than
counted in beside a real slip.

    python tools/line_citations.py                  # the census, per file
    python tools/line_citations.py --check          # the ratchet
    python tools/line_citations.py --shifts         # the weak oracle's residue, by shape
    python tools/line_citations.py --file menus.py  # one file, every disagreement named
"""
from __future__ import annotations

import argparse
import ast
import bisect
import collections
import functools
import itertools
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
        _java[name] = (open(hits[0], encoding="utf-8", errors="replace").read().split("\n")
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


def _literals_by_line(tree: ast.Module,
                      spans: list[tuple[int, int]] | None = None) -> dict[int, list[str]]:
    """Every string literal, by the line it starts on, read off the AST rather than the tokens.

    Two reasons it is the AST. **Implicit concatenation is the literal**, and a transcription uses
    it to keep a long argument inside the line limit: `'ij.plugin.BrowserLauncher'` followed by
    `'("https://...")'` is one string, and ij1 writes the whole of it on one line -- reading the
    two halves as two literals reported the line that holds it as silent. And **an f-string's
    pieces are not literals at all**, so they are skipped: the same row spelled with `IJ.URL2`
    interpolated has no literal for its argument, which is the honest answer rather than a prefix.

    `spans` is the sorted, disjoint `(first, last)` lines the caller will ask about; when given, a
    subtree whose extent misses all of them is not descended, since every literal in it starts on
    a line inside that extent. The answer for a line inside `spans` is the same either way.
    """
    out = collections.defaultdict(list)
    docstrings = set()
    constants = []
    starts = [first for first, _ in spans] if spans is not None else None
    # One pass, in `ast.walk`'s breadth-first order (the order literals sharing a line are kept
    # in). Skip `JoinedStr` subtrees outright so f-string pieces are neither visited nor collected.
    stack = collections.deque([tree])
    while stack:
        node = stack.popleft()
        if isinstance(node, ast.JoinedStr):
            continue
        if starts is not None:
            last = getattr(node, "end_lineno", None)
            if last is not None:
                i = bisect.bisect_right(starts, last) - 1
                if i < 0 or spans[i][1] < node.lineno:
                    continue
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            constants.append(node)
        stack.extend(ast.iter_child_nodes(node))
    for node in constants:
        if id(node) in docstrings:
            continue
        if node.value and "\n" not in node.value:
            out[node.lineno].append(node.value)
    return out


def _own_lines(st: ast.stmt) -> list[int]:
    """A statement's extent minus every nested statement's, so a compound statement's own lines
    are its header and its body's literals stay with the body."""
    span = set(range(st.lineno, (st.end_lineno or st.lineno) + 1))
    # Only the outermost nested statements need subtracting: a deeper one's extent lies inside
    # its parent's, so the descent stops at the first statement or handler on each branch.
    stack = list(ast.iter_child_nodes(st))
    while stack:
        sub = stack.pop()
        if isinstance(sub, (ast.stmt, ast.ExceptHandler)):
            span -= set(range(sub.lineno, (sub.end_lineno or sub.lineno) + 1))
        else:
            stack.extend(ast.iter_child_nodes(sub))
    return sorted(span)


def _calls(st: ast.stmt, keep: set[int]) -> set[str]:
    """Call names in `st`'s own lines (`keep` excludes every nested `stmt`/`ExceptHandler`)."""
    out = set()
    stack = list(ast.iter_child_nodes(st))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.stmt, ast.ExceptHandler)):
            continue
        if isinstance(node, ast.Call) and getattr(node.func, "lineno", None) in keep:
            func = node.func
            if isinstance(func, ast.Name):
                out.add(func.id)
            elif isinstance(func, ast.Attribute):
                out.add(func.attr)
        stack.extend(ast.iter_child_nodes(node))
    return out


@functools.lru_cache(maxsize=2048)
def _file_cites(text: str) -> tuple:
    """Every bare citation in one file's source, as immutable rows -- a pure function of `text`,
    so a file the walk has already read is answered without re-walking its AST."""
    lines = text.split("\n")
    cite_lines = [i + 1 for i, line in enumerate(lines) if CITE.search(line)]
    if not cite_lines:
        return ()

    def cited_in(first: int, last: int) -> bool:
        """Does any citation line fall in `first..last`? A statement's own lines lie inside its
        extent, so one with none inside cannot have a citation and need not be read."""
        i = bisect.bisect_left(cite_lines, first)
        return i < len(cite_lines) and cite_lines[i] <= last

    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ()
    out = []
    module_anchor = _anchor_of(ast.get_docstring(tree))
    # Single breadth-first pass over statement containers only (`ast.FunctionDef`/`ast.stmt` cannot
    # appear inside expressions), avoiding 90% of `ast.iter_child_nodes` overhead.
    funcs: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    func_stmts: dict[int, list[ast.stmt]] = {}
    queue: collections.deque[tuple[ast.AST, ast.FunctionDef | ast.AsyncFunctionDef | None]] = \
        collections.deque([(tree, None)])
    while queue:
        node, owner = queue.popleft()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not cited_in(node.lineno, node.end_lineno or node.lineno):
                continue
            funcs.append(node)
            func_stmts[id(node)] = []
            next_owner: ast.FunctionDef | ast.AsyncFunctionDef | None = node
        else:
            if (owner is not None and isinstance(node, ast.stmt)
                    and cited_in(node.lineno, node.end_lineno or node.lineno)):
                func_stmts[id(owner)].append(node)
            next_owner = owner
        for attr in ("body", "orelse", "handlers", "finalbody", "cases"):
            children = getattr(node, attr, None)
            if children:
                for child in children:
                    queue.append((child, next_owner))

    # The literals are only read off the lines of a statement that holds a citation.
    spans: list[tuple[int, int]] = []
    for first, last in sorted((st.lineno, st.end_lineno or st.lineno)
                              for node in funcs for st in func_stmts[id(node)]):
        if spans and first <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], last))
        else:
            spans.append((first, last))
    literals = _literals_by_line(tree, spans)

    for node in funcs:
        anchor = _anchor_of(ast.get_docstring(node)) or module_anchor
        for st in func_stmts[id(node)]:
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
                have = tuple(dict.fromkeys(l for ln in keep for l in literals.get(ln, [])))
                out.append((node.name, anchor, c, a, b, have, frozenset(_calls(st, set(keep)))))
    return tuple(out)


def citations(root: pathlib.Path | None = None) -> list[Cite]:
    """Every bare `# :NNN` under `src/pyfiji`, with its anchor, its literals and its call names."""
    out = []
    for path in sorted((root or SRC).rglob("*.py")):
        text = open(path, encoding="utf-8").read()
        # Fresh `list` and `set` per call: the cache holds tuples, so no caller can taint it.
        out.extend(Cite(path, func, anchor, c, a, b, list(have), set(calls))
                   for func, anchor, c, a, b, have, calls in _file_cites(text))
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
    if len(forms) == 1:
        f0 = forms[0]
        return [i + 1 for i, line in enumerate(src) if f0 in line]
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
    # The answers are pure functions of (anchor file, name) and (anchor file, literal), asked
    # tens of thousands of times over a few hundred distinct pairs, so each is asked once per
    # audit. Local to the call and not module state, so a moved TREE can never be answered stale.
    callees: dict[str, set[str]] = {}
    texts: dict[str, str] = {}
    written: dict[tuple[str, str], list[int]] = {}

    def calls_any(anchor: str, src: list[str], names) -> bool:
        """`calls_ij1`, with the file's called names read off once: `\\bname\\s*\\(` holds exactly
        when `name` is a whole identifier followed by an open paren, case ignored."""
        if anchor not in callees:
            callees[anchor] = {m.group(1).lower()
                               for m in re.finditer(r"\b(\w+)\s*\(", "\n".join(src))}
        return any(bare.lower() in callees[anchor]
                   for bare in (n.replace("_", "") for n in names) if bare)

    def written_at(anchor: str, src: list[str], literal: str) -> list[int]:
        """`occurrences`, skipping the per-line scan for a literal the file never writes."""
        if (anchor, literal) not in written:
            if anchor not in texts:
                texts[anchor] = "\n".join(src)
            written[anchor, literal] = (occurrences(src, literal)
                                        if any(f in texts[anchor] for f in java_forms(literal))
                                        else [])
        return written[anchor, literal]

    for cite in cites:
        if not cite.anchor:
            out["no_anchor"].append(cite)
            continue
        src = java(cite.anchor)
        if src is None:
            out["no_tree"].append(cite)
            continue
        if not cite.calls or not calls_any(cite.anchor, src, cite.calls):
            out["no_call"].append(cite)
            continue
        bad, oracle = [], False
        for literal in cite.literals:
            occ = written_at(cite.anchor, src, literal)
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
    names = tuple(sorted({n.replace("_", "") for n in cite.calls if n}))
    if not names:
        return None
    called = _call_pattern(names).search
    forms: list[list[str]] | None = None          # what java writes of the literals it holds
    for shift in _by_distance(reach):
        a, b = cite.a + shift, cite.b + shift
        if a < 1 or b > len(src):
            continue
        window = "\n".join(src[a - 1:b])
        if not called(window):
            continue
        if forms is None:
            forms = [java_forms(l) for l in cite.literals if _is_written(src, l)]
        if forms and not all(any(f in window for f in fs) for fs in forms):
            continue
        return shift
    return None


#: `(id(src), literal)` -> `(src, written?)`. The `src` is kept beside its answer so a recycled `id`
#: can never be mistaken for the list it was taken from.
_WRITTEN: dict[tuple[int, str], tuple[list[str], bool]] = {}


def _is_written(src: list[str], literal: str) -> bool:
    """Does `occurrences(src, literal)` find anything? Asked once per (file, literal), not once per
    citation that passes it."""
    hit = _WRITTEN.get((id(src), literal))
    if hit is None or hit[0] is not src:
        hit = _WRITTEN[id(src), literal] = (src, bool(occurrences(src, literal)))
    return hit[1]


@functools.cache
def _by_distance(reach: int) -> tuple[int, ...]:
    """`-reach..reach` nearest zero first, the lower of two equidistant shifts first."""
    return tuple(sorted(range(-reach, reach + 1), key=abs))


@functools.lru_cache(maxsize=4096)
def _call_pattern(names: tuple[str, ...]) -> re.Pattern:
    """`\\bname\\s*\\(` for any of `names`, case ignored -- one search where there were one per name,
    which finds a match exactly when one of them would."""
    return re.compile(r"\b(?:" + "|".join(re.escape(n) for n in names) + r")\s*\(", re.I)


# Every function whose citations disagree today, with the count `--check` holds it to. A drift is
# a wrong claim in the tree, so this is a DEBT and not a licence: #182 fixed `Menus.addMenuBar`,
# which is what it was scoped to, and left the rest measured rather than half-corrected -- a
# subset-corrected function is worse than an uncorrected one, because a reader can no longer tell
# which convention a comment follows. The count is what moves: red when it grows, and red when it
# falls, because an unread pin is how a debt stops being one.
#
# **EMPTY since [#217](https://github.com/aseeber/PyFiji/issues/217)**, which paid off all eight
# entries -- and empty is the state to be suspicious of, not the state to celebrate: it makes
# `DRIFT` the only clause the real tree can reach, and the three clauses below it fire on planted
# debt alone. `tests/test_line_citations.py` plants one for each rather than reading a live entry,
# so the mechanism stays exercised while nothing owes it anything. A future ticket that measures a
# drift it cannot correct in the same commit adds its entry back here, with its count and reason.
DRIFT_DEBT: dict[str, tuple[int, str]] = {}


# What #217 corrected, and it is a table of SHAPES rather than of counts, because the shape is
# what tells the next reader which question to ask. The module docstring above has the ratio these
# entries are worth reading against: the literal oracle reaches a small minority of the citations
# these functions carry, and every other one of them is a hand reading no oracle here can see.
# Kept as prose because that is honest about what it is -- a reading, dated by its ticket -- and
# `print_shifts` is where the part that IS derivable gets re-derived on every run.
CORRECTED = {
    "menus.add_item": "NOT debted, and not a coincidence either: §5 offered its `{8: 3}` as the "
                      "worked example of a collision on `add(` from #182 to #217, and every one "
                      "of its citations into `addItem` is eight to twelve lines early. The 0 in "
                      "the histogram that refuted the constant reading was itself the collision",
    "folder_opener.show_dialog": "two runs: the head two (then one) lines early, and one line "
                                 "late from the `Scale:` field to the end -- and the boundary is "
                                 "the comment naming the untranscribed TextListener block, whose "
                                 "range had swallowed the `Scale:` line",
    "macro_installer.install": "one line late through the `AutoRun`, `Popup Menu` and "
                               "`Tool Selected` arms, correct on either side of them",
    "macro_installer._add_to_sub_menu": "not debted, and corrected anyway: it is `install`'s own "
                                        "`inSubMenu` arm extracted, and #182's `addSubMenu` is "
                                        "the precedent for taking a sibling in the same run",
    "macro_installer.reset_menu": "one citation, and only because `install`'s docstring names "
                                  "the same method: correcting one and not the other is the "
                                  "half-converted state this whole debt exists to prevent",
    "macro_installer.add_shortcut": "not a slip -- a flat 19 lines past the pinned tree over 15 "
                                    "citations, docstring included, so the whole function was "
                                    "read against another copy of the file",
    "executer.is_example": "a flat 267 lines past `Editor.openExample`, over two citations. The "
                           "same shape as `add_shortcut` and almost none of the evidence: two "
                           "adjacent citations agreeing is one hand-written pair, not a copy",
    "generic_dialog.add_string_field": "no run at all -- four separate slips of one and two lines "
                                       "in one method, whose own extent was already right",
    "image_plus.crop_options": "one line early through the `whole` arm, two from `crop()` on",
    "opener.convert_gray_jpeg_to_8_bits": "a flat four lines early, docstring included: the range "
                                          "named the javadoc line and the four above it",
    "url_opener.open_sample": "one late over two runs with a two-citation island between them "
                              "that was right all along, and two prose citations one line EARLY. "
                              "No single copy of the file explains both directions",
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
          f"{', '.join(f'{name} {n}' for name, n in files.most_common(5))}", file=out)
    for key, n in by.most_common():
        debt = DRIFT_DEBT.get(key)
        print(f"  {key!s:<40} {n}{(f' (debt: {debt[1]})' if debt else '')}", file=out)


def landings(a: dict) -> dict[str, list[tuple[int, int | None]]]:
    """Every citation's weak-oracle landing, per function, in the order the file writes them.

    `(line, shift)` where `shift` is 0 if the cited range already holds a name the statement
    calls, None where the oracle cannot answer -- the statement calls nothing, or no shift within
    reach satisfies it -- and a signed offset otherwise. File order is the load-bearing part:
    §5's shapes are about how a function's citations move *relative to each other*, and a
    histogram has thrown that away before you can ask.
    """
    per = collections.defaultdict(list)
    for cite in a["all"]:
        per[_key(cite)].append((cite.line, nearest_landing(cite)))
    return {key: sorted(rows) for key, rows in per.items()}


#: The order `shape_of` tries them in, narrowest description first.
SHAPES = ("CONSTANT", "RUN", "LONE", "MIXED")


def shape_of(rows: list[tuple[int, int | None]]) -> str | None:
    """Which of `docs/wayfinder/the-drifting-citation.md` §5's three shapes these landings are.

    §5 has been a **reading** for four tickets -- something a person did to a histogram -- and
    [#217](https://github.com/aseeber/PyFiji/issues/217) needed it derived, because its third
    acceptance criterion is that the residue's coincidences are *named rather than counted into
    the total*. A total that adds citations of real drift to collisions on `get(` is a number
    nobody can act on, and the shape is what says which one you are looking at.

    **Each name is a description and not a conclusion**, which is the correction #217 made to §5.
    `CONSTANT` says every citation that moved moved by the same amount; it does NOT say *another
    copy of the file*, because §7 measured that a constant shift passing its order test is only
    the absence of the evidence that would refute it, and a constant shift of ONE is
    indistinguishable from a single slip. Read the size and then decide.

    None where nothing moved. Otherwise, in order:

    * **CONSTANT** -- two or more land elsewhere, all at the same offset, and *none* lands at 0.
      A citation that already agrees refutes the reading, because one copy of a file shifts a
      method's lines and does not leave some of them behind -- and a 0 that turns out to be a
      collision therefore hides this shape rather than merely diluting it, which is what
      `menus.add_item` did from #182 to #217 (§5).
    * **RUN** -- two or more land elsewhere and no two consecutive answered landings differ by
      more than one line. That is the MECHANISM rather than a threshold: counting forward from
      the previous comment slips one line at a time, so `0, 1, 2` and a block of `-1` that
      recovers to `0` and slips again are both this, and `0` next to `8` is not.
    * **LONE** -- exactly one citation in the whole function lands elsewhere. §5's third shape
      and the weakest evidence of anything: `get(`, `add(` and `size(` are everywhere, so one
      row on its own is more likely a collision than a slip.
    * **MIXED** -- none of the three fits, so nobody has read it and the histogram is the answer.

    **Bounded by how few citations the oracle answers, and `macro_installer.add_shortcut` is the
    demonstration.** Its whole function was a flat -19 against the pinned tree -- the hand reading
    over all 15 of its citations, and it was right -- while `nearest_landing` answered on two of
    them and read `{-19: 1, -18: 1}`, because one cited a range a line short of what it names. Two
    values one apart is RUN. So this disagreed with the truth on the clearest CONSTANT case in the
    tree, for the honest reason that it was shown two rows out of fifteen. A shape is a question to
    ask; the answer is in the java.
    """
    moved = [s for _, s in rows if s]
    if not moved:
        return None
    if len(moved) == 1:
        return "LONE"
    if len(set(moved)) == 1 and not any(s == 0 for _, s in rows):
        return "CONSTANT"
    seq = [s for _, s in rows if s is not None]
    if all(abs(b - a) <= 1 for a, b in itertools.pairwise(seq)):
        return "RUN"
    return "MIXED"


def shift_shapes(a: dict) -> dict[str, list[tuple[str, list[tuple[int, int | None]]]]]:
    """The residue, partitioned by shape, biggest function first within each."""
    out: dict[str, list] = {shape: [] for shape in SHAPES}
    for key, rows in landings(a).items():
        shape = shape_of(rows)
        if shape:
            out[shape].append((key, rows))
    for rows in out.values():
        rows.sort(key=lambda kv: -len([s for _, s in kv[1] if s]))
    return out


def print_shifts(a: dict, out=sys.stdout) -> None:
    """The weaker name oracle over every citation, as a per-function histogram and a partition.

    A **report and never a gate**, which is what #182 measured and what #217 left alone: the
    reading below is precise enough to tell a reader which question to ask and nowhere near
    precise enough to fail a build on.
    """
    per = shift_shapes(a)
    moved = [kv for shape in SHAPES for kv in per[shape]]
    total = sum(len([s for _, s in rows if s]) for _, rows in moved)
    print(f"{len(moved)} function(s) hold a citation the name oracle lands elsewhere, "
          f"{total} citation(s) in all", file=out)
    for shape in SHAPES:
        n = sum(len([s for _, s in rows if s]) for _, rows in per[shape])
        print(f"  {shape}: {len(per[shape])} function(s), {n} citation(s)", file=out)
    for shape in SHAPES:
        for key, rows in per[shape]:
            hist = collections.Counter(s for _, s in rows)
            shown = {s: n for s, n in sorted(hist.items(), key=lambda x: (x[0] is None, x[0]))}
            print(f"  {shape!s:<9} {key!s:<40} {shown}", file=out)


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
                    print(f"{verdict.cite.where!s:<30} {verdict.cite.func!s:<28} cited {verdict.cite.cited!s:<10} {literal!r:<28} at {occ[:6]}")
    for line in bad:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
