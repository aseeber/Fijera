"""Which prose claims a pin's value and names one the pin does not have — [#241](
https://github.com/aseeber/PyFiji/issues/241).

    python tools/prose_pins.py                          # the census
    python tools/prose_pins.py --check                   # the ratchet
    python tools/prose_pins.py --file docs/wayfinder/tree-closed.md   # one file
    python tools/prose_pins.py --unresolved              # the residue, named

WHY THIS ONE IS CHECKABLE WHEN §3 OF `the-stale-count.md` SAYS NO GENERAL CHECK EXISTS
=====================================================================================
[#152](https://github.com/aseeber/PyFiji/issues/152) measured the general case and closed it:
a number written in prose has no oracle — 710 disagreements over 132 owning comment blocks, of
which **2** were real — so *"do not write a count next to a value that can be read"* is the
rule and there is no instrument. `docs/wayfinder/the-stale-count.md` §7 then weighed a
forbidden-spelling sweep and declined it, because *"a pattern broad enough to catch the ninth
is a pattern that fires on quoted history."*

**This narrows that, and the narrowing is a measurement rather than an argument.** A claim of
the shape `` `SYMBOL` is 1274 `` says two things at once, and the second decides the first with
no authored table: `SYMBOL` either is bound to 1274 somewhere in this tree or it is not. Same
principle as `tools/line_citations.py`, which checks the claims that name a *line* and a value
in one statement; the subject here is PyFiji's own module-level integers rather than ij1's
source, which is why it is a second tool and not a branch inside that one —
[#229](https://github.com/aseeber/PyFiji/issues/229) is what two instruments under one verdict
costs.

Measured over this tree while [#241](https://github.com/aseeber/PyFiji/issues/241) decided
whether to build it at all — read the live figures off `--check`, and note the shape of the
progression rather than the numbers:

| pattern | candidates | checkable | alarms | real |
| --- | --- | --- | --- | --- |
| the symbol anywhere near a number | 203 | 101 | 60 | 1 |
| a copula required | 27 | 23 | 2 | 1 |
| and no quantifier, and no *"instead"* | 26 | 22 | **1** | **1** |
| ...and `.py` comments joined to `.md` | 58 | 47 | **1** | **1** |

So the loose form is #152's result all over again — 60 alarms for one defect — and each gate
below removes a false positive it was **measured** to produce. The `.py` half was measured
before it was admitted rather than assumed: on its own it is 25 checkable claims and **zero**
alarms, so it doubles the coverage at no cost in noise.

THE GATES, AND THE FALSE POSITIVE EACH ONE KILLS
================================================
1. **The symbol is in backticks.** That is what separates a claim *about* the pin from the
   pin's own assignment, and it is why reading `.py` files as text is safe: code has no
   backticks, so only comments and docstrings can match.
2. **A present-tense copula is required** — `is`, `reads`, `holds`, `=`, `==`, optionally
   followed by *now*. Without any copula, `docs/wayfinder/the-macro-fork.md`'s
   `` `SETUP_DIALOG_ROWS` 75 instead of 76 `` reads as a claim of 75; it is prose *reporting a
   defect*, and that file's own 76 is right. This gate alone takes 203 candidates to 27.

   **`was` is excluded, and that is the load-bearing half of the gate.** Measured: **zero** of
   the checkable claims use it, so nothing is lost — and the past tense is precisely how this
   repo writes a claim that is *true as history*, `CONTEXT.md`'s *"`POPUP_WIDTH_PAD` stood at
   36 through four tickets"* being the idiom. A ratchet that fired on a dated record is
   `the-stale-count.md` §7's own stated reason for declining a spelling sweep, so admitting
   past tense would rebuild the thing that was refused. **To date a claim, write it in the
   past tense** — that is the contract this tool offers a document, and
   `tests/test_prose_pins.py` asserts the exclusion rather than leaving it to the regex.
3. **No preceding quantifier** — `every`, `each`, `any`. `docs/wayfinder/roi-bounds.md`'s
   *"with `oldWidth == 0` every `CENTER` is 234"* is a claim about the value **at** centre, not
   about `generic_dialog.CENTER`, which is 1. Two things are wrong with that match and this
   gate catches the general one.
4. **No following *"instead"***, which is gate 2's shape written the other way round.
5. **The symbol must resolve** to a module-level `UPPER_CASE` integer somewhere in the tree. A
   name that resolves nowhere carries no oracle and is **counted rather than dropped** —
   `--unresolved` names them, and `report` prints the count, because
   `docs/agents/measuring.md`'s rule is that a sweep asserting an absence owes a count of what
   it read.

WHERE THIS IS DELIBERATELY LENIENT, AND WHY
===========================================
**A name bound in more than one module passes if *any* of its bindings satisfies the claim.**
`CENTER` is the worked case: `generic_dialog.CENTER` is 1 and the word means something else
entirely in a document about ROI arithmetic. Judging a document by whichever module happens to
bind the name would fire on exactly that, so a collision makes the check *weaker* rather than
noisier — and `report` names every colliding symbol so the leniency is visible instead of
assumed. This is the same trade `class_census.assignable` makes at the edge of the jar: stop
walking rather than guess.

**A pin whose value is an expression contributes both readings.**
`ROWS_WITH_INSTALL = 1278 + ROI_POPUP_LEAVES` is satisfied by 1286 (evaluated, resolving names
within the same module) *and* by 1278 (a literal a reader may legitimately be quoting). Without
the evaluated half, a document quoting the true total would read as stale; without the literal
half, `tree-closed.md`'s defect would not have been findable. Both halves are needed and
neither is a guess.

SIZED COLLECTIONS WERE WEIGHED AND DECLINED, ON A MEASUREMENT
=============================================================
`` `OPEN_SAMPLES_BUILT` holds 36 `` is the same shape with `len()` in place of the integer, and
`docs/wayfinder/the-stale-count.md` §1 quotes exactly that claim — so the extension looked free.
It is not: over the 586 module-level sized-collection pins in this tree the gates admit
**one** claim, and that one is a **false positive** (`tests/test_macro_fork.py`'s *"why
`OVERLAP` is 2 and not 0"*, where `OVERLAP` holds three elements and the 2 counts causes). One
checkable claim and one false alarm is strictly worse than nothing, so `pins` stays integers
only. The §1 claim it would have covered does not even resolve — that name is not bound to a
literal collection at module level, which is the second reason the population is thin.

Worth re-measuring if the tree's habits change; the numbers above are how to tell.

WHAT THIS DOES NOT CATCH, AND IT IS THE COMMON CASE
===================================================
A count with **no symbol beside it** — *"105 rows have no class at all"* — has no oracle here
and never will. #241 fixed those by **deleting the number** and pointing at the function that
derives it, which is `the-stale-count.md`'s rule and the only fix that cannot go stale again.
This tool is the narrow half; the habit is still the wide one.
"""
from __future__ import annotations

import argparse
import ast
import functools
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The prose this tool reads. `.py` is in because it was measured in — 25 checkable claims and
#: zero alarms on its own — and it is safe for the reason gate 1 gives: a claim needs backticks,
#: which code does not have, so only comments and docstrings can match.
SUFFIXES = (".md", ".py")

#: The claim, with one group per gate. Ordered so the lookbehinds sit before the backtick: a
#: quantifier is the word immediately in front of the symbol.
CLAIM = re.compile(
    r"(?<!every )(?<!each )(?<!any )"                 # gate 3
    r"`(?P<sym>[A-Z][A-Z0-9_]{2,})`\s*"               # gate 1
    r"(?:is|reads|holds|==?)\s*"                      # gate 2 -- PRESENT TENSE ONLY
    r"(?:now\s*)?"
    r"\*{0,2}(?P<num>\d{1,6})\*{0,2}"
    r"(?!\s*instead)\b")                              # gate 4
#: **Case-sensitive on purpose, and it is not a detail.** `re.I` here makes
#: `[A-Z][A-Z0-9_]{2,}` match `` `some_local` is 5 `` too, which took the residue from 11
#: claims to 117 while leaving `checkable` at 47 — so the gate still worked and the *count of
#: what carries no oracle* became meaningless. A number nobody can act on is how a reading
#: turns back into a note.

#: A floor rather than a target, and it is the guard #156's eleven deletable clauses ask for: a
#: pattern edit that silently stops matching leaves every other clause green. Measured at 47
#: when #241 built this, so the floor is comfortably under it and moves only when the corpus
#: really shrinks. **Not** pinned to the exact figure, which would go red on every doc added.
CHECKABLE_FLOOR = 35


def tracked(suffixes=SUFFIXES, root=None):
    """Every tracked file with one of `suffixes` — the population is the repo's own."""
    root = root or ROOT
    out = subprocess.run(["git", "ls-files"], capture_output=True, cwd=str(root))
    return [f for f in out.stdout.decode("utf-8").split("\n")
            if f.strip() and f.endswith(tuple(suffixes))]


def _int_pins_in(tree):
    """`{name: value}` for the module-level `UPPER_CASE = <int literal>` bindings."""
    found = {}
    for node in tree.body:
        target, value = None, None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        if not (isinstance(target, ast.Name) and target.id.isupper()):
            continue
        if isinstance(value, ast.Constant) and isinstance(value.value, int) \
                and not isinstance(value.value, bool):
            found[target.id] = value.value
    return found


def _expr_pins_in(tree, literals):
    """`{name: {values}}` for a pin whose value is an expression over ints and local pins.

    Both readings, for the reason the module docstring gives: the evaluated total and every
    integer literal in the expression. `literals` is the same module's plain bindings, so
    `1278 + ROI_POPUP_LEAVES` resolves without reaching across files — a name that does not
    resolve locally simply leaves the evaluated half out.
    """
    found = {}
    for node in tree.body:
        target, value = None, None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        if not (isinstance(target, ast.Name) and target.id.isupper()):
            continue
        if not isinstance(value, ast.BinOp):
            continue
        seen = set()
        can_eval = True
        for n in ast.walk(value):
            if isinstance(n, ast.Constant):
                if isinstance(n.value, int) and not isinstance(n.value, bool):
                    seen.add(n.value)
                elif not isinstance(n.value, float):
                    can_eval = False
            elif isinstance(n, ast.Name) and n.id not in literals:
                can_eval = False
        if can_eval:
            try:
                seen.add(eval(compile(ast.Expression(value), "<pin>", "eval"),
                              {"__builtins__": {}}, dict(literals)))
            except Exception:                      # a name from elsewhere, or not arithmetic
                pass
        if seen:
            found[target.id] = {v for v in seen if isinstance(v, int)}
    return found


#: Pre-filter for module-level `UPPER_CASE = ...` or `UPPER_CASE: ... = ...` bindings.
#: Any valid Python module-level assignment whose target satisfies `target.id.isupper()` must
#: contain an unindented (or semicolon-separated) `=` with an uppercase identifier before it.
_PIN_LINE = re.compile(r"(?:^|;)[ \t]*[^\W\da-z][^\Wa-z]*[ \t]*(?::[^=\n]*)?=", re.M)


@functools.lru_cache(maxsize=2048)
def _file_pins(src: str) -> tuple[tuple[str, int], ...]:
    """Every `(symbol, value)` integer pin bound at module level in `src`, content-cached."""
    if not _PIN_LINE.search(src):
        return ()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return ()
    pairs: set[tuple[str, int]] = set()
    plain = _int_pins_in(tree)
    for name, value in plain.items():
        pairs.add((name, value))
    for name, values in _expr_pins_in(tree, plain).items():
        for value in values:
            pairs.add((name, value))
    return tuple(sorted(pairs))


def pins(paths=None, root=None):
    """`{name: {(module, value), ...}}` over every module-level integer pin in the tree."""
    root = root or ROOT
    paths = paths if paths is not None else tracked((".py",), root)
    out = {}
    for rel in paths:
        try:
            with open(os.path.join(str(root), rel), encoding="utf-8") as _fh:
                src = _fh.read()
        except (UnicodeDecodeError, OSError):
            continue
        for name, value in _file_pins(src):
            out.setdefault(name, set()).add((rel, value))
    return out


class Claim:
    """One prose statement naming a pin and a value."""

    def __init__(self, path, line, symbol, claimed, text):
        self.path, self.line = path, line
        self.symbol, self.claimed, self.text = symbol, claimed, text

    def __repr__(self):
        return f"Claim({self.path}:{self.line}, {self.symbol}={self.claimed})"


def claims(corpus=None, root=None):
    """Every claim the gates admit, in file then line order.

    `corpus` is `[(path, text)]` so a test can hand over a synthetic one; the default reads
    the tracked tree.
    """
    root = root or ROOT
    if corpus is None:
        corpus = []
        for rel in tracked(SUFFIXES, root):
            try:
                with open(os.path.join(str(root), rel), encoding="utf-8") as _fh:
                    corpus.append((rel, _fh.read()))
            except (UnicodeDecodeError, OSError):
                continue
    found = []
    for path, text in corpus:
        if "`" not in text:
            continue
        for n, sym, num, stripped in _claims_in(text):
            found.append(Claim(path, n, sym, num, stripped))
    return found


#: Every claim names a backticked symbol on ONE line (gate 1's class holds no newline), so a
#: text with no such span holds no claim and the per-line scan can be skipped outright.
_SYMBOL_SPAN = re.compile(r"`[A-Z][A-Z0-9_]{2,}`")


@functools.lru_cache(maxsize=8192)
def _claims_in(text: str) -> tuple[tuple[int, str, int, str], ...]:
    """`(line, symbol, claimed, stripped line)` for every claim in `text`, content-cached."""
    if not _SYMBOL_SPAN.search(text):
        return ()
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        if "`" not in line:
            continue
        for m in CLAIM.finditer(line):
            out.append((n, m.group("sym"), int(m.group("num")), line.strip()))
    return tuple(out)


def audit(claims_=None, pins_=None, root=None):
    """The census: what was read, what was checkable, and what disagrees."""
    root = root or ROOT
    claims_ = claims(root=root) if claims_ is None else claims_
    pins_ = pins(root=root) if pins_ is None else pins_
    checkable, unresolved, stale = [], [], []
    for c in claims_:
        bindings = pins_.get(c.symbol)
        if not bindings:
            unresolved.append(c)
            continue
        checkable.append(c)
        if not any(v == c.claimed for _module, v in bindings):
            stale.append((c, sorted(bindings)))
    # A real collision is one NAME meaning different things in different MODULES. A single
    # module contributing several values is not one -- that is the expression pin's two
    # readings (`1278 + ROI_POPUP_LEAVES` gives 1278 and 1286), and counting those as clashes
    # reported 40 where the tree holds far fewer.
    collisions = {}
    for name, bindings in pins_.items():
        by_module = {}
        for module, value in bindings:
            by_module.setdefault(module, set()).add(value)
        if len(by_module) > 1 and len({frozenset(v) for v in by_module.values()}) > 1:
            collisions[name] = sorted(bindings)
    return {"claims": claims_, "checkable": checkable, "unresolved": unresolved,
            "stale": stale, "collisions": collisions, "pins": pins_}


def findings(a=None, floor=None):
    """The complaints, tagged so a test can plant a fault only one of them catches.

    `floor` is injectable for the reason `check_clauses.CLAUSE_DEBT` records against
    `scijava_index`: an absolute count over the real tree trips on *any* synthetic fixture,
    so every other clause becomes untestable alone until the count can be passed in.
    """
    a = audit() if a is None else a
    floor = CHECKABLE_FLOOR if floor is None else floor
    out = []
    # f-strings rather than `%`: `check_clauses._tag` reads the literal at the front of an
    # appended `JoinedStr`, so a `%`-formatted complaint reports as `(untagged)` and the tag a
    # test asserts stops being the tag the sweep sees.
    for c, bindings in a["stale"]:
        live = ", ".join(f"{m}={v}" for m, v in bindings)
        out.append(f"stale: {c.path}:{c.line} says `{c.symbol}` is {c.claimed}; "
                   f"it is bound to {live}")
    if len(a["checkable"]) < floor:
        out.append(f"population: only {len(a['checkable'])} claims are checkable, under the "
                   f"floor of {floor} -- a pattern that has stopped matching leaves every "
                   f"other clause green")
    # Always appended, and `main` keeps it out of the exit code on purpose: the residue is a
    # reading and not a defect, because a claim naming no pin has no oracle. NOT marked
    # `unfireable` -- it fires on every run and
    # `test_a_claim_naming_no_pin_is_counted_rather_than_dropped` kills its deletion. What
    # measuring.md asks for is the count, not a complaint.
    out.append(f"NOTE {len(a['unresolved'])} claim(s) name no pin in the tree, so they carry "
               f"no oracle; --unresolved names them")
    return out


def report(a, out=None):
    # Resolved at CALL time, not in the signature: `out=sys.stdout` as a default binds the
    # stream that existed at import, so anything replacing `sys.stdout` afterwards -- pytest's
    # `capsys`, a redirect, a caller collecting the report -- gets nothing and looks green.
    out = sys.stdout if out is None else out

    def say(s=""):
        out.write(s + "\n")

    say(f"{len(a['claims'])} prose claim(s) of the shape `SYMBOL` <copula> <number>")
    say(f"  {len(a['checkable'])} checkable -- the symbol is a module-level integer pin somewhere in the tree")
    say(f"  {len(a['unresolved'])} naming no pin, so no oracle (see --unresolved)")
    say(f"  {len(a['stale'])} DISAGREEING with every binding of their symbol")
    say()
    for c, bindings in a["stale"]:
        say(f"  {c.path}:{c.line}")
        say(f"    says `{c.symbol}` is {c.claimed}")
        say(f"    bound to {', '.join(f'{m}={v}' for m, v in bindings)}")
        say(f"    {c.text[:110]}")
        say()
    if a["collisions"]:
        say(f"{len(a['collisions'])} symbol(s) bound to different values in different modules. A claim on one of")
        say("these passes if ANY binding satisfies it, which makes the check weaker rather")
        say("than noisier -- `CENTER` is the worked case, in the module docstring:")
        for name, bindings in sorted(a["collisions"].items())[:12]:
            say(f"  {name!s:<26} {', '.join(f'{m}={v}' for m, v in bindings)}")
        if len(a["collisions"]) > 12:
            say(f"  ... and {len(a['collisions']) - 12} more")
        say()
    say(f"{len(a['pins'])} integer pin(s) in the tree are the oracle")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ratchet")
    ap.add_argument("--file", help="restrict the prose to one path")
    ap.add_argument("--unresolved", action="store_true",
                    help="name the claims that resolve to no pin")
    args = ap.parse_args(argv)

    corpus = None
    if args.file:
        with open(os.path.join(str(ROOT), args.file), encoding="utf-8") as _fh:
            corpus = [(args.file, _fh.read())]
    a = audit(claims_=claims(corpus=corpus))

    if args.unresolved:
        for c in a["unresolved"]:
            print(f"{c.path}:{c.line}  `{c.symbol}` is {c.claimed}")
        print(f"-> {len(a['unresolved'])} claim(s) with no pin to check against")
        return 0

    if args.check:
        hard = [f for f in findings(a) if not f.startswith("NOTE")]
        for f in findings(a):
            print(f, file=sys.stdout if f.startswith("NOTE") else sys.stderr)
        if hard:
            print("\n  A pin's value is the pin's to state. Fix the prose, or delete the "
                  "number\n  and point at what derives it -- docs/wayfinder/"
                  "the-stale-count.md's rule.", file=sys.stderr)
            return 1
        print(f"ok    {len(a['checkable'])} checkable claim(s) over {len(a['pins'])} pin(s), and every one still names the "
              f"value its pin holds")
        return 0

    report(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
