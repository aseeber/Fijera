"""Which `<Class>.java:A-B` citation disagrees with the pinned tree -- [#235](
https://github.com/aseeber/PyFiji/issues/235).

    python tools/range_citations.py                 # the census, per clause
    python tools/range_citations.py --check         # the ratchet
    python tools/range_citations.py --file menus.py # one file, every disagreement named
    python tools/range_citations.py --loose         # the readings this module REFUSES, with counts
    python tools/range_citations.py --clusters      # can one alternate copy explain a run of them?

WHY A RANGE NEEDED ITS OWN ORACLE
=================================
[#182](https://github.com/aseeber/PyFiji/issues/182) found the one class of claim that carries
its own evidence -- a citation naming a line **and a value in the same statement** -- and
`tools/line_citations.py` checks it. A citation naming a **line range and no value** is outside
that population, and until this module nothing in the repo could tell one from a wrong one.

[#220](https://github.com/aseeber/PyFiji/issues/220) shipped one wrong and **it cost a row**.
`cause_bounds` dropped `Capture Image` from the desktop cause on the citation
`ScreenGrabber.java:15-23, :56-60`, glossed *"`captureImage()`, which reads `IJ.getImage()` and
constructs no `Robot`"*. `captureImage()` spans `:57-87` and constructs one at `:78` -- **the
cited range stops eighteen lines short of the thing the ruling says is not there**, and the
reading generalised from where it stopped. Nothing could see it: `line_citations` has no value
to check, `robot_classes()`' class-grained grep was right, and the mutation pass scored a mutant
that planted the *correct* derivation as KILLED. `tests/test_range_citations.py` replays that
exact string as this module's control, because an oracle that does not catch the one citation
known to be wrong is not an oracle.

THE FIVE CLAUSES, AND WHAT EACH ONE CAN DECIDE
==============================================
Read the live counts off the report; what follows is what each clause *is*.

1. **`OFF THE END`** -- a span past the file's last line, or with its end before its start.
   No parsing at all, and it is the cheapest check that exists. It is not hypothetical: the
   census finds lines 3585-3590 of `ImagePlus.java` cited in a file of 3548 lines, from three
   places.
2. **`SITE`** -- `openStream at :128`, the idiom `outside_jvm` writes. A name and a **line** in
   one phrase, so it is [#182](https://github.com/aseeber/PyFiji/issues/182)'s checkable shape
   with a name where the value was: that line either writes the name or it does not.
3. **`METHOD`** -- `Menus.addPlugInItem` cited at lines 443-447 of `Menus.java`: a dotted name written
   **immediately beside** the citation. The claim is that the range points **into** that method,
   and the oracle is the method's real extent, walked by braces.
4. **`REFUSAL`** -- the negative form, and #220's shape. *"constructs no `Robot`"* over a range
   is decided by the **enclosing method** of the range, not by the range: a reading that stops
   short of the construct is exactly the defect, so a check confined to the cited lines would
   agree with it.
5. **`NO SUCH MEMBER`** -- [#230](https://github.com/aseeber/PyFiji/issues/230)'s, and the one
   clause here that is not about a span at all. A dotted name beside the citation that the
   anchor declares no method for **and does not write anywhere in the file**. Clause 3 was
   silent on these by construction: its `if name not in src.methods: continue` was written as
   a gate against English words, and it reads an invented member as a non-claim.

   The finding it was built on is the sharpest this module has, because **the span was right**.
   `src/pyfiji/ij1/prefs.py` cited lines 740-742 of `Prefs.java` -- exactly the javadoc,
   declaration and body of the method that answers there -- and named it `getPropertiesPath`,
   which is the FIELD's name with `get` in front of it and is not a method ij1 has ever
   declared. No span oracle can see that, however good: the span agrees. #230 named
   `TypeConverter.convertShortToShort` as the same shape and `673c5aa` had already corrected
   it, so this one is the class's live representative.

THE GATES, AND THE FALSE POSITIVE EACH ONE WAS MEASURED TO KILL
===============================================================
The loose form of this is [#152](https://github.com/aseeber/PyFiji/issues/152)'s result all over
again -- a first pass over the whole population, taking any construct named anywhere on the line,
scored **3199 checkable and 302 alarms**, which is a to-do list and not an instrument. Each gate
below removes a false positive it was measured to produce.

1. **The statement is the citation's SEGMENT, not its line.** A line is split on tabs,
   semicolons and sentence stops, and a name outside the citation's own segment is somebody
   else's claim. This is what makes the generated `docs/wayfinder/*.tsv` safe to read: a TSV row
   is **one physical line** holding a dozen independent rulings, and without the split
   `empty-cells.tsv`'s citation of lines 1868-1869 of `IJ.java` collected an `error at :230`
   belonging to
   `SimpleCommands`. Measured: the `at :N` clause went from **171** disagreements to 2, and the
   remaining 2 went with gate 5.
2. **A dotted name must be IMMEDIATELY beside its citation** -- nothing but backticks, brackets,
   commas, dashes and spaces between them. Measured across the whole gap range, at #235, when
   the immediate column stood at 484; #230's one correction has since made it 485, and the two
   looser columns were not re-measured, so read the table as the comparison it is:

   | gap | claims | disagreeing |
   | --- | --- | --- |
   | immediate | 484 | 29 |
   | up to 4 other characters | 501 | 38 |
   | anywhere in the segment | 749 | 79 |

   The 265 claims the gate drops bring 50 disagreements, and reading them gives one reason
   twice over: a sentence carrying **two** claims and one citation (*"(`IJ.java:554-561`), and
   `IJ.getLog()` additionally requires..."* -- the range belongs to the first), and a **field
   whose name a method shares** (`IJ.macroRunning` the field, `macroRunning()` the method). A
   gate that admits them buys 55% more reach at nearly triple the noise.
3. **The name has to be one the anchor writes.** `dir at :156`, `arm at :2987`, `so at :2956`,
   `true at :34` are English, and the first pass read all four as claims. `line_citations`'
   rule, with a call where it has a literal: a name the file never writes is not evidence
   either way.
4. **`OFF THE END` short-circuits.** A span past the end of the file cannot be inside anything,
   so reporting it under three clauses at once would make one defect look like three.
5. **An `at :N` counts from the citation it FOLLOWS**, and never past the next one. This is the
   same mis-attribution as gate 1 one level down: `empty-cells.tsv`'s *"`getCanvas()` at :67"*
   counts from a `GelAnalyzer.java` citation in another column, and without the gate the nearest
   `ImagePlus.java` citation collected it. It is the whole of the `SITE` clause's remaining
   noise -- with it, the clause disagrees **nowhere** over 118 claims.
6. **A dotted name INSIDE a citation is part of one, not a claim beside one.** #230's, and it
   is the gate clause 5 could not ship without. Every citation in this repo spells its own file
   as `<Anchor>.java`, which satisfies the dotted shape exactly, so a segment carrying two
   citations reads the first one's extension as a member of the second one's class. Measured:
   **23 sites**, concentrated in `empty-cells.tsv` where a row is one physical line holding a
   dozen rulings. Clause 3 never noticed, because `java` is not a method name and its filter
   dropped them in silence -- which is the same blindness clause 5 exists to end, arriving from
   the other direction. Excluding the literal word `java` would pass today and is the wrong
   rule: it names the extension rather than the reason.

WHAT THE ORACLE FOUND, AND EVERY ROW OF IT WAS READ
===================================================
Thirty distinct disagreements at thirty-five sites, and the ticket's obligation is to rule each
one rather than to pin it. **Twenty-nine are wrong and one is right with the oracle short.**

The one that is right is `Opener.allSameSizeAndType` cited at lines 818-819 of `Opener.java`:
those two lines are
`if (info.length>1 && !allSameSizeAndType(info)) return null;` -- the **call site**, and the
sentence beside it (*"returns null, and the caller reports the file as unopenable"*) is about
the caller. The range points at the method by naming it, not by containing it.

The other twenty-nine are the citation naming one method and the range landing on another:
`IJ.altKeyDown` cited at `:1078-1080`, which is `controlKeyDown`'s javadoc and its `return
controlDown`; `Tools.int2hex` cited at `:17-25`, which is `color2hex`; `Overlay.duplicate` cited
at `:196-203`, which is `translate`. **The shape matters more than the rows.** Neighbouring
methods are off by a *constant* -- `Menus.addPlugInItem` and `addCheckboxItem` both by 8,
`validShortcut` and `shortcutInUse` by 74 and 75, and four `Menus`/`ImagePlus` citations run
clean past the end of the file -- which is #182's finding in another register: a run of
citations agreeing with each other and disagreeing with the tree by a constant is **a
transcription taken against another copy of the file**, not a slip per line. They are pinned in
`CITATION_DEBT` rather than corrected here, for the reason #182 left `Menus.addMenuBar`'s
neighbours alone: a subset-corrected body of citations is worse than an uncorrected one, because
a reader can no longer tell which copy a citation follows.

**That last diagnosis is #235's, and it is right of `Menus` and wrong of `ImagePlus`.** #230 gave
it the order test it had never had; read the section below before quoting it.

#230'S FOUR QUESTIONS, AND WHAT EACH ONE ANSWERED TO
====================================================
[#230](https://github.com/aseeber/PyFiji/issues/230) asked whether a bare span is checkable and
against what, and listed four readings. Two of them #235 had already decided; two were open.

1. **Is the cheap containment check worth doing alone?** *Yes, and it shipped as `OFF THE END`.*
   #230 costed it at "about four lines" and it is; it finds 6 today and one of them is 136 lines
   past the end of a file, which cannot be a slip.
2. **Can a span be checked against a method's real extent?** *Yes, as OVERLAP.* The strong
   reading -- the span IS the extent -- is refused and `UNDERIVABLE` carries the measurement:
   107 disagreements against overlap's 29, and the deltas pile up two lines either side because
   this repo cites a method inclusive of its javadoc and exclusive of its closing brace.
3. **Can a cited method name be checked to exist?** *Yes, and #230 was right that it is the
   sharpest of the four.* It is clause 5 above. The false-positive rate #230 asked about was
   the whole question and it is now measured rather than feared. Read the live figures off the
   report; on the tree #230 left, the adjacency gate admits **494** dotted names in the
   population the clauses reach and they partition into **485** declared methods and **9**
   names the file writes without declaring. Gate 6 excluded a further 23 before any of that,
   and the count this clause reports is **0** -- because the one member no class had was
   `prefs.py`'s, and #230 corrected it rather than pinning it.

   The 9 are why the clause asks whether the file writes the word ANYWHERE rather than whether
   it declares a method. Every one is a real FIELD -- `Menus.pluginsPrefs`, `Opener.types`,
   `ProgressBar.HEIGHT`, `FloatBlitter.divideByZeroValue` -- and brace-walking cannot see a
   field, so the stricter question would invent nine findings for one true one.

   **Two more sat in `tests/test_line_citations.py` and they are the reason that file changed
   too.** `CommandFinder.f` and `Menus.g` are synthetic fixture names, and they stayed out of
   this clause only by accident: `CommandFinder.java` happens to write `File f`, and
   `Menus.java` happens to write "e.g." in three javadocs, so `\\bg\\b` matched a comment. A
   clause whose green rests on a javadoc's wording in an unrelated file is not green. #230
   deferred that file's citation colons to run time -- the same move `spelled` makes here, for
   the same reason, one file over -- which is why the 11 measured mid-ticket read 9 now.
4. **Is the off-by-one cluster a shape worth naming?** *Yes, and naming it derived it, and
   deriving it CONTRADICTED this module's own prose.* Run `--clusters`. #182 and this module
   both wrote that citations agreeing with each other and disagreeing with the tree by a
   constant are "a transcription taken against another copy of the file". That hypothesis has a
   test, and nobody had run it: a copy of a file shifts a method's lines, but it does not
   REORDER the methods relative to one another, so the cited order and the real order must
   agree under any single copy whatever the deltas do.

   Run over the 29 disagreements, 18 (document, class) clusters, and **2 fail the order test**.
   `menus.py`'s `Menus` passes -- `addPlugInItem` and `addCheckboxItem` at +8, `validShortcut`
   and `shortcutInUse` at +74 and +75, `getFont` at -25, all in the same order the file has
   them -- so the alternate-copy reading survives its own test there, as it does for
   `calibration.py`'s `Calibration` at -3 and -4. `image_plus.py` does not: its `ImagePlus`
   deltas run -87, -1041, +44, +479, +127, +7 with **2 pairs out of order**, and its
   `ImageProcessor` with 1. Those are individually wrong citations and no single copy of any
   file explains them, so the diagnosis in `CITATION_DEBT` below is right for the `Menus`
   entries and was over-generalised to the `ImagePlus` ones.

WHAT THIS REFUSES, AND THE MEASUREMENT THAT REFUSED IT
======================================================
`--loose` prints these live. `UNDERIVABLE` below is the list, and it follows
`cause_bounds.UNDERIVABLE`'s habit of naming the reason rather than dropping the row.

**The strong reading of clause 3 -- "this span IS the method's extent" -- is refused.** Over the
same claims, containment disagrees **107** times against overlap's 29, and the 78 it adds are
not mistakes: their (start, end) deltas against the real extent pile up on (-1, 0), (-1, -1),
(0, +1), (-2, -1) and (-2, 0), which is 39 of the 77 inside two lines at each end. That is one
convention, not seventy-seven slips -- **this repo cites a method inclusive of the javadoc above
it and exclusive of the closing brace below**. A checker that failed those would be measuring the
house style. Overlap is what the prose actually claims: *the range points into this method.*

**A negative ruling that names no construct is undecidable and is not counted as reached.**
*"constructs no `Robot`"* is decidable; *"takes the early return"* and *"the macro door OKs the
dialog"* are not, and no gate turns them into claims.

**An anchor the vendored tree has not got is not a finding here**, which is where this module
parts company with `line_citations`. Its anchors are ij1 classes by construction; these are
whatever the prose names, and the ones the tree lacks are **JDK** classes -- `Stroker.java`,
`FontDesignMetrics.java`, `InputStreamImageSource.java` -- cited from `docs/wayfinder`'s reading
of the platform. They are counted and named, not failed.

THE MUTATION PASS, AND THE THREE IT CAUGHT
==========================================
`docs/agents/testing-instruments.md` owes a hand-authored pass for a new derivation, because no
proxy sees a defect there -- #157 scored `check_clauses` at 0 of 5 on exactly this. 22 mutants
over `build/mutate235.py`, subset `tests/test_range_citations.py`, which is the only module that
imports this one, so #41's caution about a subset has no purchase here.

**First run: 18 killed, 3 survived.** All three were the tests' gap and none was this file's:
`//` comments blanked with only a `/** */` test to notice; `enclosing` taking the widest extent
with no nested method in any fixture; and a tab ending a statement, whose only test was **also**
killed by the `at :N` gate, so the tab was never the load-bearing half. Three tests were added
and the second run is **22 of 22**.

The mutant worth naming is the one that plants #220's defect back into this file -- `REFUSAL`
reading the cited range instead of the enclosing method. It dies in one second, against the
control, which is the whole claim this module makes.

TWO POPULATIONS, AND THEY DO NOT INTERSECT
==========================================
`line_citations` reads a **bare** `# :NNN` under `src/pyfiji` and takes its anchor from the
enclosing docstring; its own rule 1 says a citation that names its own file *"carries its anchor
and is not this tool's business."* This module is that business, over every tracked file rather
than one package. `tests/test_range_citations.py` asserts the disjointness rather than asserting
it in prose only.

They agreed where they overlapped in subject, which was the first independent confirmation either
had: `line_citations.DRIFT_DEBT` carried `executer.is_example` as *"#217: `Editor.openExample` is
nowhere near the cited range"*, and this module's `METHOD` clause reached the same citation from
the other side -- `Editor.openExample` is `:959-994` and `src/pyfiji/ij1/executer.py` cited
`Editor.java:1226-1262`.

**[#217](https://github.com/aseeber/PyFiji/issues/217) paid both off in one commit, and finding
the second one is what widened it.** Correcting `is_example`'s bare citation left three OTHER
files citing the same guard at `Editor.java:1227-1232` -- `menus.py` and two docstrings in
`tests/test_menus.py` -- and none of the three was a finding in either tool: the bare form is not
this module's business and the qualified form is not `line_citations`'. Two instruments, four
sites, and the one site both of them could see is the one that got corrected first.
**The overlap is where the confirmation is; the union is where the work is.**
"""
from __future__ import annotations

import argparse
import collections
import difflib
import io
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

#: A citation: an optional package path, a class, and a line range. The trailing group takes the
#: continuations this repo writes -- `Menus.java:1362-1440, :1369-1376` and `Options.java:97,103-104`.
CITE = re.compile(r"(?:\b[a-z][a-z0-9_]*/)*([A-Z][A-Za-z0-9_]*)\.java:"
                  r"(\d+)(?:-(\d+))?((?:\s*,\s*:?\d+(?:-\d+)?)*)")
MORE = re.compile(r":?(\d+)(?:-(\d+))?")

#: Gate 1. A tab, a semicolon or a sentence stop ends a statement. The lookbehind keeps
#: `ij/plugin/Benchmark.java` and `1.54p` whole -- a stop counts only after a word character,
#: a backtick or a closing bracket, and only when a space follows it.
SEGMENT = re.compile(r"\t|;|(?<=[A-Za-z0-9)`*])\.\s")

#: Clause 2's shape: `openStream at :128`, `write at :169-175`, `Desktop.open at :257`.
AT = re.compile(r"`?(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*)`?(?:\(\))?"
                r"\s+at\s+:(\d+)(?:-(\d+))?")

#: Clause 4's shape. Both spellings this repo uses -- *"never constructs a `Robot`"* and
#: *"constructs no Robot"* -- and the object is unquoted in the second, which is why backticks
#: are optional here where `prose_pins` requires them: the string that cost #220 a row has none.
VERBS = r"(?:constructs?|calls?|reads?|writes?|touches|reaches|opens?|names?|sets?)"
NEG = re.compile(r"(?:\b(?:never|not|cannot|neither)\b\s+(?:\w+\s+){0,2}?" + VERBS +
                 r"|\b" + VERBS + r"\s+no\b)"
                 r"\s+(?:a|an|any|no|the|its)?\s*`?([A-Za-z_][A-Za-z0-9_.]*)`?", re.I)

#: Gate 2. What may sit between a dotted name and its citation and still leave them adjacent.
ADJACENT = set("`'\"()[],. \t*-—–")

#: A `{` whose header is a method declaration. `static_writers._method_start` explains at length
#: why a regex over the whole file cannot do this job -- over `Thresholder.java` its `_METHOD`
#: matches 23 "methods", four called `f`, because `if (` and `for (` satisfy the shape. The
#: header here is only ever the text between the previous `;{}` and this brace, and the keywords
#: below are excluded by name, so `if (x) {` cannot become a method called `if`.
HEADER = re.compile(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*\([^()]*\)\s*(?:throws[\w\s,.]*)?$")
NOT_A_METHOD = frozenset(("if", "for", "while", "switch", "catch", "synchronized", "do",
                          "else", "try", "return", "new", "case", "default"))

#: The readings this module can state and cannot decide, with the reason. `--loose` prints the
#: live count beside each, so a reason that stops being true stops being invisible.
UNDERIVABLE = (
    ("the span IS the method's extent",
     "refused: against overlap's 29 over the same 485 claims, and the deltas pile up on (-1,0), "
     "(-1,-1), (0,+1), (-2,-1) -- this repo cites a method inclusive of its javadoc and "
     "exclusive of its closing brace, so the strong reading measures the house style"),
    ("a dotted name anywhere in the segment",
     "refused: 265 more claims for 50 more disagreements, and reading them gives two reasons -- "
     "a sentence carrying two claims and one citation, and a field whose name a method shares"),
    ("a negative ruling naming no construct",
     "underivable: *takes the early return*, *the macro door OKs the dialog*. Nothing turns a "
     "clause about control flow into a claim about a name"),
    ("a bare `:NNN` counting from an anchor in another cell",
     "underivable here: `empty-cells.tsv`'s `getCanvas() at :67` counts from a `GelAnalyzer.java` "
     "citation in a different column of the same row, and a row is one line"),
    ("a dotted name the anchor writes but does not declare as a method",
     "refused: brace-walking finds methods, and every one of these sites is a real FIELD -- "
     "`Menus.pluginsPrefs`, `Opener.types`, `ProgressBar.HEIGHT`, "
     "`FloatBlitter.divideByZeroValue`. `NO SUCH MEMBER` therefore fires only where the file "
     "does not write the word AT ALL, which is the half no field can be hiding in"),
    ("a range that WRITES the name counts as pointing at it",
     "refused: it would silence 2 of the 30, and one of those 2 is real -- "
     "`Calibration.setUnit` cited `:106-111` lands on `setXUnit`, which happens to call "
     "`setUnit` at :109, so the gate buys one true silence for one FALSE GREEN. The other, "
     "`Opener.allSameSizeAndType@818-819`, is the call site and is pinned as short instead"),
)


def _run_git(args: list[str], cwd: pathlib.Path) -> str:
    out = subprocess.run(["git"] + args, capture_output=True, cwd=str(cwd))
    return out.stdout.decode("utf-8", errors="replace")


def tracked(root: pathlib.Path | None = None) -> list[str]:
    """Every tracked file -- the population is the repo's own, as `prose_pins.tracked` has it."""
    return [f for f in _run_git(["ls-files"], root or ROOT).split("\n") if f.strip()]


def strip_java(text: str) -> str:
    """Comments, strings and chars blanked to spaces, with every newline kept.

    Both halves matter. Blanking is what stops a `{` inside `"a {"` from moving the brace depth
    and a `//` line from declaring a method; keeping the newlines is what lets an offset in the
    blanked text still name a line of the real one. A regex cannot do this -- `"/*"` is a string
    holding a comment opener, and ij1 writes exactly that.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        ch, two = text[i], text[i:i + 2]
        if two == "//":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif two == "/*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in text[i:j]))
            i = j
        elif ch in "\"'":
            j = i + 1
            while j < n and text[j] != ch and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append("".join(c if c == "\n" else " " for c in text[i:j]))
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


class Java:
    """One vendored `.java`, with its method extents and where it writes a name."""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.split("\n")
        self.bare = strip_java(text)
        self.bare_lines = self.bare.split("\n")
        self._line_of = self._line_index()
        self.methods = self._walk()
        self._occ: dict[str, list[int]] = {}
        self._word: dict[str, bool] = {}

    def _line_index(self) -> list[int]:
        out, line = [], 1
        for ch in self.bare:
            out.append(line)
            if ch == "\n":
                line += 1
        out.append(line)
        return out

    def _walk(self) -> dict[str, list[tuple[int, int]]]:
        """`{name: [(first line, last line), ...]}` by brace depth, overloads and all.

        The extent opens at the START of the declaration's line rather than at the `{`, because
        a signature that wraps would otherwise begin one line late, and it closes at the
        matching `}`. Every `{` is considered, not only the class body's, so a method of an
        inner class is found where a depth-2 rule would miss it.

        **An anonymous class registers as a pseudo-method named for its interface** --
        `new Runnable() {` satisfies the header shape and lands here as `Runnable`. That is a
        widening and it is the safe direction for both readers: `enclosing` takes the innermost
        extent, so a real method inside the anonymous class still wins, and `method_claims`
        only ever asks about a name the prose wrote beside the citation.
        """
        out: dict[str, list[tuple[int, int]]] = collections.defaultdict(list)
        stack: list[tuple[str | None, int]] = []
        for i, ch in enumerate(self.bare):
            if ch == "{":
                head = self.bare[max(0, i - 400):i]
                cut = max(head.rfind(";"), head.rfind("{"), head.rfind("}"))
                m = HEADER.search(head[cut + 1:].strip())
                name = m.group(1) if m and m.group(1) not in NOT_A_METHOD else None
                stack.append((name, i))
            elif ch == "}" and stack:
                name, start = stack.pop()
                if name:
                    out[name].append((self._line_of[self._decl_start(start)], self._line_of[i]))
        return dict(out)

    def _decl_start(self, brace: int) -> int:
        """Where the declaration whose body opens at `brace` begins.

        The line of the `{` is not the answer: `void f(int a,\\n int b) {` would open one line
        late, and this repo cites the line the modifiers are on. Walk back to the previous
        `;`, `{` or `}` -- the end of whatever came before -- and skip the whitespace after it.
        A javadoc is whitespace by then, `strip_java` having blanked it, so the start lands on
        `public` and not on `/**`, which is what separates a method's extent from the comment
        this repo so often cites instead.
        """
        prev = max(self.bare.rfind(";", 0, brace), self.bare.rfind("{", 0, brace),
                   self.bare.rfind("}", 0, brace))
        out = prev + 1
        while out < brace and self.bare[out] in " \t\r\n":
            out += 1
        return out

    def occurrences(self, name: str) -> list[int]:
        """Every 1-based line writing `name` as a call, a declaration or a constructor.

        Read off the BLANKED text, so a name inside a comment or a string literal is not an
        occurrence -- which is the difference between `captureImage()` the call and
        `captureImage()` the word in the javadoc above it.
        """
        if name not in self._occ:
            pat = re.compile(r"\b" + re.escape(name) + r"\s*\(")
            self._occ[name] = [i + 1 for i, line in enumerate(self.bare_lines) if pat.search(line)]
        return self._occ[name]

    def writes(self, name: str) -> bool:
        """Does the file contain this word ANYWHERE -- code, comment or javadoc alike?

        The deliberate opposite of `occurrences`, which reads the blanked text because a name
        in a comment is not a call. Here the question is whether the class has a member of
        this name at all, and the conservative answer takes the comment as evidence: ij1's
        javadoc names its own fields constantly, and a field is exactly what brace-walking
        cannot see. `NO SUCH MEMBER` fires only where the word is absent from all of it.
        """
        if name not in self._word:
            self._word[name] = bool(re.search(r"\b" + re.escape(name) + r"\b", self.text))
        return self._word[name]

    def enclosing(self, a: int, b: int) -> tuple[str, int, int] | None:
        """The innermost method extent the span touches, or None where it touches none."""
        best = None
        for name, spans in self.methods.items():
            for lo, hi in spans:
                if (lo <= a <= hi or lo <= b <= hi or (a <= lo and hi <= b)) \
                        and (best is None or hi - lo < best[2] - best[1]):
                    best = (name, lo, hi)
        return best


_cache: dict[str, Java | None] = {}
_index: dict[str, str] | None = None


def _tree_index() -> dict[str, str]:
    global _index
    if _index is None:
        _index = {}
        if TREE.exists():
            for dirpath, _dirs, names in os.walk(str(TREE)):
                for name in names:
                    if name.endswith(".java"):
                        _index.setdefault(name, os.path.join(dirpath, name))
    return _index


def java(name: str) -> Java | None:
    """The vendored `<Name>.java`, parsed once, or None where the tree has not got it."""
    if name not in _cache:
        hit = _tree_index().get(name)
        _cache[name] = Java(io.open(hit, encoding="utf-8", errors="replace").read()) if hit \
            else None
    return _cache[name]


def _reset_cache() -> None:
    """Forget the parsed tree. `TREE` is a module global a test moves, and a cache that outlived
    the move made the second reading a copy of the first."""
    global _index
    _index = None
    _cache.clear()


class Cite:
    """One `<Class>.java:A-B`, with the segment of prose that owns it."""

    def __init__(self, path: str, line: int, anchor: str, spans: list[tuple[int, int]],
                 segment: str, at: int, end: int):
        self.path, self.line, self.anchor = path, line, anchor
        self.spans, self.segment = spans, segment
        self.at, self.end = at, end

    @property
    def where(self) -> str:
        return f"{self.path}:{self.line}"

    @property
    def cited(self) -> str:
        return ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in self.spans)

    def __repr__(self) -> str:
        return f"<{self.where} {self.anchor}.java:{self.cited}>"


def citations(root: pathlib.Path | None = None,
              corpus: list[tuple[str, str]] | None = None) -> list[Cite]:
    """Every range citation in the tracked tree, each carrying its own segment.

    `corpus` is `[(path, text)]` so a test can hand over a synthetic one without a git tree,
    which is `prose_pins.claims`' seam and the reason its gates are testable in isolation.
    """
    root = root or ROOT
    if corpus is None:
        corpus = []
        for rel in tracked(root):
            try:
                corpus.append((rel, io.open(os.path.join(str(root), rel),
                                            encoding="utf-8").read()))
            except (UnicodeDecodeError, OSError):
                continue
    out = []
    for path, text in corpus:
        for n, line in enumerate(text.split("\n"), 1):
            pos = 0
            pieces = []
            for m in SEGMENT.finditer(line):
                pieces.append((pos, line[pos:m.start()]))
                pos = m.end()
            pieces.append((pos, line[pos:]))
            for _off, segment in pieces:
                for m in CITE.finditer(segment):
                    if m.group(3) is None and not m.group(4):
                        continue                     # a single line, not a range
                    spans = [(int(m.group(2)), int(m.group(3) or m.group(2)))]
                    for mm in MORE.finditer(m.group(4) or ""):
                        a = int(mm.group(1))
                        spans.append((a, int(mm.group(2) or a)))
                    out.append(Cite(path, n, m.group(1), spans, segment, m.start(), m.end()))
    return out


def _adjacent(segment: str, i: int, j: int) -> bool:
    """Is the text between offsets `i` and `j` nothing but the punctuation the idiom uses?"""
    return all(c in ADJACENT for c in segment[i:j])


def site_claims(cite: Cite, src: Java) -> list[tuple[str, int, int]]:
    """Clause 2's claims: `(name, a, b)` for each `name at :A[-B]` after the citation.

    After it, and before the next citation -- an `at :N` that follows a second `<Class>.java:`
    counts from that one. The name must be one the anchor writes, which is gate 3.
    """
    tail = cite.segment[cite.end:]
    nxt = CITE.search(tail)
    if nxt:
        tail = tail[:nxt.start()]
    out = []
    for m in AT.finditer(tail):
        name = m.group(1)
        if src.occurrences(name):
            a = int(m.group(2))
            out.append((name, a, int(m.group(3) or a)))
    return out


def _dotted(cite: Cite) -> list[str]:
    """Each `Anchor.name` written IMMEDIATELY beside this citation, the citations themselves
    excluded. Gate 2 is the adjacency; the exclusion is gate 6 and it is #230's.

    `<Anchor>.java` satisfies the dotted shape, so a segment carrying two citations reads the
    first one's own file extension as a member of the second one's class. Measured: 23 sites,
    every one of them a citation and not prose, concentrated in `empty-cells.tsv` where a row
    is one line holding a dozen rulings. Clause 3 never noticed because `java` is not a method
    name and its filter dropped them silently; clause 5 asks the opposite question and would
    have reported all 23 as invented members.

    Excluding by the literal word `java` would work today and is the wrong rule: it describes
    the extension rather than the reason. A match that lies INSIDE a citation is part of one.
    """
    spans = [(m.start(), m.end()) for m in CITE.finditer(cite.segment)]
    out = []
    for m in re.finditer(r"\b" + re.escape(cite.anchor) + r"\.([A-Za-z_][A-Za-z0-9_]*)",
                         cite.segment):
        if any(lo <= m.start() < hi for lo, hi in spans):
            continue
        if m.end() <= cite.at and _adjacent(cite.segment, m.end(), cite.at):
            out.append(m.group(1))
        elif m.start() >= cite.end and _adjacent(cite.segment, cite.end, m.start()):
            out.append(m.group(1))
    return out


def method_claims(cite: Cite, src: Java) -> list[str]:
    """Clause 3's claims: each `Anchor.method` written immediately beside the citation."""
    return [n for n in _dotted(cite) if n in src.methods]


def member_claims(cite: Cite, src: Java) -> list[str]:
    """Clause 5's claims: each `Anchor.name` beside the citation that the class has no member
    of -- not a method it declares, and not a word the file writes anywhere at all.

    This is the question a span oracle cannot ask. Clause 3 checks where a range points and is
    silent when the name does not resolve, because `if name not in src.methods: continue` was
    written as a gate against English words and reads an invented member as a non-claim.
    """
    return [n for n in _dotted(cite) if n not in src.methods and not src.writes(n)]


def field_like(cite: Cite, src: Java) -> list[str]:
    """The refused middle: a name beside the citation that the file writes but does not declare
    as a method. Counted so `--loose` can print it, never a finding -- see `UNDERIVABLE`."""
    return [n for n in _dotted(cite) if n not in src.methods and src.writes(n)]


def refusal_claims(cite: Cite, src: Java) -> list[str]:
    """Clause 4's claims: each construct the segment says the cited code does NOT reach."""
    out = []
    for m in NEG.finditer(cite.segment):
        name = m.group(1).rsplit(".", 1)[-1]
        if src.occurrences(name):
            out.append(name)
    return out


#: Every part `audit` partitions the citations into, named once. A synthetic audit in a test has
#: to hold all of them or `findings` reads a key that is not there -- and it was three tests that
#: had typed the list out, which is #180's *"read it off the module"* in a second register.
BUCKETS = ("all", "no_tree", "off_end", "site", "method", "refusal", "member",
           "site_ok", "method_ok", "refusal_ok", "contained_bad", "field_like", "silent")


class Verdict:
    """One disagreement: a citation, the clause that caught it, and the evidence."""

    def __init__(self, cite: Cite, kind: str, key: str, detail: str):
        self.cite, self.kind, self.key, self.detail = cite, kind, key, detail

    def __repr__(self) -> str:
        return f"<{self.kind} {self.key} at {self.cite.where}>"


def audit(cites: list[Cite] | None = None) -> dict:
    """Partition the citations and name every disagreement, clause by clause."""
    cites = cites if cites is not None else citations()
    out: dict = {k: [] for k in BUCKETS}
    out["all"] = cites
    for cite in cites:
        src = java(cite.anchor + ".java")
        if src is None:
            out["no_tree"].append(cite)
            continue
        last = len(src.lines)
        bad = [(a, b) for a, b in cite.spans if b > last or a > b]
        if bad:
            # Gate 4: a span off the end cannot be inside anything, so it is one finding and
            # not three. The other clauses do not see this citation at all.
            out["off_end"].append(Verdict(
                cite, "OFF THE END", f"{cite.anchor}@{cite.cited}",
                f"{cite.anchor}.java has {last} lines"))
            continue
        sites, methods = site_claims(cite, src), method_claims(cite, src)
        members, refusals = member_claims(cite, src), refusal_claims(cite, src)
        out["field_like"] += [(cite, n) for n in field_like(cite, src)]
        if not (sites or methods or members or refusals):
            # #230's acceptance criterion 1: the size of the class NO oracle reaches, derived
            # rather than estimated. A citation lands here when nothing beside it names a
            # method, a site or a construct -- a bare span in a sentence of prose.
            out["silent"].append(cite)
        for name, a, b in sites:
            occ = src.occurrences(name)
            key = f"{cite.anchor}.{name}@{a}" + (f"-{b}" if b != a else "")
            if any(a <= o <= b for o in occ):
                out["site_ok"].append(cite)
            else:
                out["site"].append(Verdict(
                    cite, "SITE", key,
                    f"{cite.anchor}.java writes {name!r} at {occ[:5]}, not in :{a}-{b}"))
        for name in members:
            near = difflib.get_close_matches(name, sorted(src.methods), n=3, cutoff=0.6)
            out["member"].append(Verdict(
                cite, "NO SUCH MEMBER", f"{cite.anchor}.{name}",
                f"{cite.anchor}.java declares no method {name!r} and does not write that word "
                f"anywhere in the file"
                + (f". The closest names it does declare, by string distance, are {near}"
                   if near else "")))
        for name in methods:
            ext = src.methods[name]
            key = f"{cite.anchor}.{name}@{cite.cited}"
            if any(lo <= b and a <= hi for a, b in cite.spans for lo, hi in ext):
                out["method_ok"].append(cite)
            else:
                out["method"].append(Verdict(
                    cite, "METHOD", key, f"{cite.anchor}.{name} is {_fmt(ext)}"))
            if not any(lo <= a and b <= hi for a, b in cite.spans for lo, hi in ext):
                out["contained_bad"].append(cite)     # the refused strong reading, counted only
        for name in refusals:
            occ = src.occurrences(name)
            hits = []
            for a, b in cite.spans:
                enc = src.enclosing(a, b)
                if enc and any(enc[1] <= o <= enc[2] for o in occ):
                    hits.append((enc, [o for o in occ if enc[1] <= o <= enc[2]]))
            if hits:
                enc, where = hits[0]
                out["refusal"].append(Verdict(
                    cite, "REFUSAL", f"{cite.anchor}.{name}@{cite.cited}",
                    f"the enclosing method {enc[0]} is :{enc[1]}-{enc[2]} and writes {name!r} "
                    f"at {where}"))
            else:
                out["refusal_ok"].append(cite)
    return out


def _fmt(ext: list[tuple[int, int]]) -> str:
    return ", ".join(f":{a}-{b}" for a, b in ext)


#: Every disagreement the tree holds today, with the count `--check` pins it to. A citation that
#: disagrees with the pinned tree is a wrong claim somewhere -- in the citation or in the
#: sentence beside it -- so this is a DEBT and not a licence, and it moves the way
#: `line_citations.DRIFT_DEBT` moves: red when a count grows, and red when it falls, because an
#: unread pin is how a debt stops being one.
#:
#: **The shape in the `Menus` entries is worth more than the entries.** Several neighbouring
#: methods are off by a CONSTANT -- `addPlugInItem` and `addCheckboxItem` both by 8,
#: `validShortcut` and `shortcutInUse` both by 74 -- which is #182's finding again and its own
#: diagnosis: a run of citations agreeing with each other and disagreeing with the tree by a
#: constant is a transcription taken against another copy of the file, not a slip per line.
#:
#: **That diagnosis was stated of the `ImagePlus` entries too, and `--clusters` refutes it
#: there.** #230 gave the hypothesis the test it had never had -- one copy of a file shifts
#: methods, it does not reorder them -- and `image_plus.py`'s six `ImagePlus` citations put two
#: pairs out of order and its two `ImageProcessor` citations one. They are individually wrong,
#: not one transcription. The `Menus` and `Calibration` entries pass the same test and keep the
#: reading. The entries below are unchanged: which copy a citation followed is a question about
#: how to CORRECT them, and correcting any of them lowers a pin in the same commit.
#:
#: Every entry was read against the pinned tree before it was written down. **One of them is not
#: a wrong citation** and says so: `Opener.allSameSizeAndType@818-819` cites the call site, and
#: the oracle is the thing that is short there.
#:
#: That sentence said *"one of the thirty"* until
#: [#320](https://github.com/aseeber/PyFiji/issues/320), which read it while paying an entry and
#: found the table held **29** — a running total in prose, going stale exactly the way
#: `CLAUDE.md`'s own tool-count sentence has, and for the same reason: nothing derives it. The
#: count belongs to `len()` and to the report this module prints, so the word is gone rather
#: than corrected. **The entry count and the site count are different numbers** and always were
#: — several entries carry two or three sites — so a sentence naming one of them would be
#: ambiguous even while it was true.
CITATION_DEBT: dict[str, tuple[int, str]] = {
    "Calibration.calibrated@326-328":
        (1, "#235: `calibrated` is :322-324; :326 is `getFunction`'s javadoc, four lines late"),
    "Calibration.setUnit@106-111":
        (1, "#235: `setUnit` is :103-105; :106-111 is `setXUnit`, which merely calls it at :109"),
    "IJ.altKeyDown@1078-1080":
        (1, "#235: `altKeyDown` is :1084-1086; :1078-1080 is `controlKeyDown`, the method above"),
    "IJ.getDir@1865-1913":
        (1, "#235: `getDir` is :1928-1930; :1865-1913 is `getDirectory`, which is the older "
            "name and may be what the sentence meant"),
    "ImageJ.itemStateChanged@343-352":
        (3, "#235: `itemStateChanged` is :391-401; :343-352 is `modifiers`. Three sites carry "
            "the same wrong span, which is one mistake copied and not three"),
    "ImageJ.itemStateChanged@346-347":
        (1, "#235: `itemStateChanged` is :391-401; :346-347 is inside `modifiers`"),
    # **`ImagePlus.deleteRoi@1710-1723` left with
    # [#538](https://github.com/aseeber/PyFiji/issues/538)**, which corrected it to
    # `:2189-2204` while building the `DELETED` notify into that method. #235 recorded it as
    # `479 lines from the cited start` — the largest span error in the whole debt — and
    # nothing had read it in the three years of tickets since, because `:1710` is a live line
    # of a real file and only a tool that knows where methods *begin* can tell. The entry's
    # own retirement is what this debt is for: it is a list of known-wrong citations that
    # somebody is expected to come back to, and the `DEAD DEBT ENTRY` finding is how it says
    # one has been.
    "ImagePlus.getProp@1512-1518":
        (1, "#235: `getProp` is :1556-1565, 44 lines from the cited start"),
    "ImagePlus.isThreshold@3060-3062":
        (1, "#235: `isThreshold` is :3187-3189, 127 lines from the cited start"),
    "ImagePlus.repaintWindow@1466-1469":
        (1, "#235: `repaintWindow` is :425-430; :1466-1469 is a hex-digit loop"),
    "ImagePlus.setDimensions@1349-1362":
        (1, "#235: `setDimensions` is :1262-1291; :1349-1362 is `verifyDimensions`"),
    "ImagePlus.setDisplayRange@3117-3120":
        (2, "#235: `setDisplayRange` is :3124-3127 and :3150-3155; the cited span stops on the "
            "javadoc above the first, seven lines early, at two sites"),
    "ImagePlus@3585-3590":
        (3, "#235: past the end -- ImagePlus.java has 3548 lines. Cited from three files for "
            "`getCompositeMode`, so one wrong span travelled"),
    # ~~`ImageProcessor.resetThreshold@598-602`~~ **PAID at
    # [#555](https://github.com/aseeber/PyFiji/issues/555)**, which rewrote the method's
    # second half (`cm = baseCM; baseCM = null`) and corrected the citation to `:777-785` in
    # the same edit. It read *"#235: `resetThreshold` is :777-785, 179 lines from the cited
    # start"*, and it is the second entry of this table to be paid by a ticket that was
    # touching the sentence for another reason — which is the only way a citation debt ever
    # gets paid, because nothing re-reads a span that still parses.
    "ImageProcessor.setLut@1214-1221":
        (1, "#235: `setLut` is :207-215, 1007 lines from the cited start"),
    "LutLoader@596-610":
        (1, "#235: past the end -- LutLoader.java has 460 lines, so the cited span is 136 lines "
            "beyond it and cannot be a slip"),
    # **`MacroInstaller.runMacroCommand@505-518` was here and is PAID**
    # ([#320](https://github.com/aseeber/PyFiji/issues/320)), the first entry of this table to
    # leave it. #235 measured the span as *"`runMacroCommand` is :466-479, 39 lines from the
    # cited start"* and the correction turned out to be a rename rather than a renumber: the
    # body `ij1/macro_installer.is_macro_command` transcribes is ij1's **`isMacroCommand`**
    # (`:482-492`), a method three lines below the one the sentence named and the one whose
    # name the function already had. So the site now cites `MacroInstaller.isMacroCommand` at
    # a span that points into it, and this table has one fewer wrong citation rather than one
    # relocated.
    #
    # Worth a line rather than a silent deletion, because it is this table's own limit read
    # from inside: the `METHOD` clause asks whether a range points into the method written
    # beside it, so it could see that the span was wrong and could not see that the *method*
    # was. A debt entry is a measurement of a disagreement, not a diagnosis of it.
    "Menus.addCheckboxItem@449-456":
        (1, "#235: `addCheckboxItem` is :457-465 -- eight lines, the same eight as "
            "`addPlugInItem` below, which is one copy of the file and not two mistakes"),
    "Menus.addPlugInItem@443-447":
        (1, "#235: `addPlugInItem` is :451-455, eight lines from the cited start"),
    "Menus.getFont@1688-1700":
        (1, "#235: `getFont` is :1659-1661 and :1663-1676; the cited span is 25 lines late"),
    "Menus.getFont@1688-1701":
        (1, "#235: the same span one line longer, in `docs/wayfinder/font-faces.md`"),
    "Menus.shortcutInUse@1562-1568":
        (1, "#235: `shortcutInUse` is :1637-1643 -- 75 lines, one off `validShortcut`'s 74"),
    "Menus.validShortcut@1550-1560":
        (1, "#235: `validShortcut` is :1624-1634, 74 lines from the cited start"),
    "Menus@1751-1761":
        (1, "#235: past the end -- Menus.java has 1745 lines"),
    "Menus@1763-1767":
        (1, "#235: past the end -- Menus.java has 1745 lines, and this is the second such span "
            "in the same document"),
    "Opener.allSameSizeAndType@818-819":
        (1, "#235: RIGHT, and the oracle is short. :818-819 is the CALL site "
            "`if (info.length>1 && !allSameSizeAndType(info)) return null;`, which is what the "
            "sentence beside it describes. The method is :795-813"),
    # **`Overlay.duplicate@196-203` was here and is paid.**
    # [#235](https://github.com/aseeber/PyFiji/issues/235) pinned it as *"`duplicate` is
    # :334-340; :196-203 is `translate`"*, and
    # [#447](https://github.com/aseeber/PyFiji/issues/447) corrected `ij1/overlay.py:53` while
    # reading that class for `Overlay.translate(double,double)` — the method the wrong span was
    # pointing at. So the entry is deleted rather than repinned, which is what `DEAD DEBT
    # ENTRY` above asks for.
    #
    # Worth the paragraph because of *how* it was paid. This table's debts are citations
    # nobody had a reason to open; the reason arrived when a ticket needed the method one span
    # away, and it then found three more of the same shape that this tool cannot see at all —
    # `Overlay.java:452-460` and `Roi.java:1017-1035`, which point into *other* methods of the
    # right class, and `IJ_Props.txt:84`, which is not a `.java` citation. The first two are
    # now right and `tests/test_translator.py` is their oracle. A debt list is a record of
    # what one clause can measure, and a neighbour's ticket is what pays it.
    "Tools.int2hex@17-25":
        (1, "#235: `int2hex` is :43-50; :17-25 is `color2hex`, the method above it"),
    "WindowManager.getCurrentImage@96-105":
        (1, "#235: `getCurrentImage` is :69-76, 27 lines from the cited start"),
}


def findings(a: dict | None = None) -> list[str]:
    """Everything `--check` fails on. Both directions on the debt, and every undebted verdict."""
    a = a if a is not None else audit()
    out = []
    if not TREE.exists():
        # unfireable: a NOTE, and `main` keeps it out of the exit code on purpose -- without the
        # vendored tree there is no oracle, and an instrument that goes red in every clone is one
        # nobody runs. Its test fires it by moving TREE, so it is not exempt from the census.
        out.append(f"NOTE: no source tree at {TREE.relative_to(ROOT).as_posix()}, so there is "
                   f"no oracle and nothing below was checked")
        return out
    verdicts = a["off_end"] + a["site"] + a["method"] + a["refusal"] + a["member"]
    seen = collections.Counter(v.key for v in verdicts)
    for verdict in verdicts:
        if verdict.key in CITATION_DEBT:
            continue
        out.append(f"{verdict.kind}: {verdict.cite.where} cites "
                   f"{verdict.cite.anchor}.java:{verdict.cite.cited} -- {verdict.detail}. "
                   f"Either the citation is wrong or the sentence beside it is.")
    for key, (want, why) in sorted(CITATION_DEBT.items()):
        got = seen.get(key, 0)
        if got > want:
            out.append(f"DEBT GREW: {key} disagrees at {got} site(s) against a pinned {want} "
                       f"({why}). A new wrong citation landed on a claim nobody has corrected.")
        elif got < want and got:
            out.append(f"DEBT PAID: {key} disagrees at {got} against a pinned {want}. If the "
                       f"citation was corrected, correct the pin in the same commit.")
        elif not got:
            out.append(f"DEAD DEBT ENTRY: {key} is pinned at {want} and disagrees nowhere. "
                       f"Delete the entry and the sentence that quotes it.")
    return out


def report(a: dict, out=sys.stdout) -> None:
    reach = len(a["site"]) + len(a["site_ok"]) + len(a["method"]) + len(a["method_ok"]) \
        + len(a["refusal"]) + len(a["refusal_ok"]) + len(a["member"])
    print(f"{len(a['all'])} range citation(s) over {len({c.path for c in a['all']})} file(s); "
          f"{reach} claim(s) reached by an oracle", file=out)
    # #230's first acceptance criterion. The claim count above is per CLAIM and one citation
    # can carry several, so it cannot say how big the unreached class is; this line can.
    print(f"  per citation: {len(a['silent'])} carry no claim any clause can read, "
          f"{len(a['all']) - len(a['silent']) - len(a['no_tree']) - len(a['off_end'])} carry "
          f"one, {len(a['no_tree'])} name a class off the tree, {len(a['off_end'])} run off "
          f"the end of their file", file=out)
    print(f"  OFF THE END {len(a['off_end'])}   "
          f"SITE {len(a['site'])}/{len(a['site']) + len(a['site_ok'])}   "
          f"METHOD {len(a['method'])}/{len(a['method']) + len(a['method_ok'])}   "
          f"REFUSAL {len(a['refusal'])}/{len(a['refusal']) + len(a['refusal_ok'])}   "
          f"NO SUCH MEMBER {len(a['member'])}"
          f"   (disagreeing / claims)", file=out)
    ghosts = collections.Counter(c.anchor for c in a["no_tree"])
    print(f"  refused: {len(a['no_tree'])} citation(s) name a class the vendored tree has not "
          f"got -- {', '.join('%s %d' % kv for kv in ghosts.most_common(6))}", file=out)
    by = collections.Counter(v.key for v in a["off_end"] + a["site"] + a["method"]
                             + a["refusal"] + a["member"])
    for key, n in by.most_common():
        debt = CITATION_DEBT.get(key)
        print("  %-46s %d site(s)%s" % (key, n, "  (debt)" if debt else "  ** UNDEBTED **"),
              file=out)


def clusters(a: dict | None = None) -> list[dict]:
    """Every (document, anchor) whose `METHOD` disagreements can be read together, with the one
    thing that can falsify *"this was transcribed against another copy of the file"*.

    The fourth reading #230 listed, answered here rather than deferred: the hypothesis
    has a test. A copy of a file
    shifts a method's lines; it does not REORDER the methods relative to each other. So take
    the disagreements of one document against one class, sort them by the line they cite, and
    ask whether the lines they really are at rise in the same order. They must, under one copy,
    whatever the deltas do -- a block inserted above shifts everything below it down, a block
    deleted shifts it up, and neither swaps two methods round.

    An inversion is therefore a citation that cannot be explained by any single alternate copy,
    and the count of them is what this returns beside the deltas.
    """
    a = a if a is not None else audit()
    per = collections.defaultdict(list)
    for v in a["method"]:
        name = v.key.split("@")[0].split(".", 1)[1]
        src = java(v.cite.anchor + ".java")
        for ca, _cb in v.cite.spans:
            # An overloaded name has several extents and the cited span disagrees with all of
            # them; the nearest start is the one that makes the delta smallest, which is the
            # reading most favourable to the citation and so the honest one to test.
            lo, _hi = min(src.methods[name], key=lambda e: abs(e[0] - ca))
            per[(v.cite.path, v.cite.anchor)].append((name, ca, lo))
    out = []
    for (path, anchor), rows in sorted(per.items()):
        rows.sort(key=lambda r: r[1])
        real = [r[2] for r in rows]
        inversions = sum(1 for i in range(len(real)) for j in range(i + 1, len(real))
                         if real[i] > real[j])
        deltas = [r[2] - r[1] for r in rows]
        if len(rows) < 2:
            verdict = "single citation, no cluster to read"
        elif inversions:
            verdict = (f"NOT ONE COPY -- {inversions} pair(s) out of order, so no single "
                       f"alternate file explains these")
        elif len(set(deltas)) == 1:
            verdict = f"ONE COPY, CONSTANT SHIFT of {deltas[0]:+d}"
        else:
            verdict = "order preserved, so one alternate copy remains possible"
        out.append({"path": path, "anchor": anchor, "rows": rows, "deltas": deltas,
                    "inversions": inversions, "verdict": verdict})
    return out


def print_clusters(a: dict, out=sys.stdout) -> None:
    """The cluster reading, per document and class, with the deltas in cited-line order."""
    rows = clusters(a)
    reorder = [c for c in rows if c["inversions"]]
    print(f"{len(rows)} (document, class) cluster(s) over the METHOD disagreements; "
          f"{len(reorder)} cannot be one alternate copy of the file", file=out)
    for c in rows:
        print("  %-52s %-15s %s" % (c["path"], c["anchor"],
                                    ", ".join("%s %+d" % (n, d)
                                              for (n, _ca, _lo), d in zip(c["rows"],
                                                                          c["deltas"]))),
              file=out)
        print("  %-68s %s" % ("", c["verdict"]), file=out)


def print_loose(a: dict, out=sys.stdout) -> None:
    """The readings this module refuses, each with the count it would have produced."""
    live = {
        "the span IS the method's extent": len(a["contained_bad"]),
        "a dotted name the anchor writes but does not declare as a method": len(a["field_like"]),
        "a dotted name anywhere in the segment": None,
        "a negative ruling naming no construct": None,
        "a bare `:NNN` counting from an anchor in another cell": None,
    }
    for name, why in UNDERIVABLE:
        n = live.get(name)
        print("  %-46s %s" % (name, "%d today -- %s" % (n, why) if n is not None else why),
              file=out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 on an undebted disagreement, or on a debt that moved either way")
    ap.add_argument("--file", default=None, help="name every disagreement in one file")
    ap.add_argument("--loose", action="store_true",
                    help="the readings this module refuses, with their counts")
    ap.add_argument("--clusters", action="store_true",
                    help="the METHOD disagreements grouped by document and class, with the "
                         "order test that falsifies `another copy of the file`")
    args = ap.parse_args(argv)
    a = audit()
    bad = findings(a)
    if args.check:
        for line in bad:
            print(line)
        hard = [f for f in bad if not f.startswith("NOTE:")]
        print(f"{len(a['all'])} range citation(s), "
              f"{len(a['off_end']) + len(a['site']) + len(a['method']) + len(a['refusal'])} "
              f"disagreeing, {len(bad)} finding(s)")
        return 1 if hard else 0
    report(a)
    if args.clusters:
        print_clusters(a)
    if args.loose:
        print_loose(a)
    if args.file:
        for verdict in a["off_end"] + a["site"] + a["method"] + a["refusal"] + a["member"]:
            if args.file in verdict.cite.path:
                print("  %-34s %-12s %-40s %s" % (verdict.cite.where, verdict.kind,
                                                  verdict.key, verdict.detail))
    for line in bad:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
