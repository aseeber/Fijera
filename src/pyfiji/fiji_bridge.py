"""MEASURED — the 103 menu rows Fiji's legacy bridge adds, which no ij1 mechanism generates.

[The 103 rows no ij1 mechanism generates, as a measured table that says
so](https://github.com/aseeber/PyFiji/issues/71).

WHICH KIND OF MEASURED THIS IS
==============================
`CONTEXT.md` defines three provenances — **transcription**, **scaffolding**,
**measured** — and calls measured *"the strongest of the three, because it is what the
documents get corrected against"*. That sentence was written about
`pyfiji.fiji_menubar`, `fiji_toolset` and `fiji_status_bar`, and it is true of them. **It
is not true of this file**, and the difference is worth a paragraph rather than a
footnote, because every module here says in its docstring which of the three it is and
this one would otherwise claim a strength it has not got.

Those three measure a **rule**: the popup's insets, the check glyph, the accelerator
column. A rule is a property of AWT-on-Windows at `gui.scale` 1.0, so re-measuring it
tomorrow returns the same number, and a disagreement between the docs and the pixels
really does mean the docs are wrong.

This file measures an **inventory**: which rows one install had, on one day. It is a
property of *that install* — Fiji 2.14.0 / ij1 1.54p, with the update sites the team
happens to have enabled — and `Help ▸ Update...` can change it without anything here
being wrong. So:

  * **it is measured, and it is the weakest of the measured things here**, not the
    strongest. Where a pixel measurement outranks a document, this table does not: it
    outranks nothing, and a disagreement between it and an install is a fact about the
    install, not an error in either.
  * **it is not scaffolding either.** Scaffolding *"renders something plausible and will
    be replaced once the corresponding ij1 class is transcribed"*, and there is no ij1
    class here to wait for — `imagej-legacy`'s bridge is a different project, ruled out
    of scope on [map #64](https://github.com/aseeber/PyFiji/issues/64). Nothing will
    replace this. That is what makes it reference data rather than a stand-in.

`tools/bridge_rows.py --check --ijpath <install>` is what keeps the claim honest, and it
is a stronger check than the usual one: all 54 script rows name a **file**, and the
file's own location in the install implies the row's menu path, so all 54 are compared
against the install's own files rather than against the table itself. That is the
one instrument that can see the state #71 named as the interesting one — the table and
PyFiji agreeing with each other while both disagree with the install.

> **53 until [#238](https://github.com/aseeber/PyFiji/issues/238)**, and the 54th was
> `Image ▸ Adjust ▸ Manual Threshold...` inside `jars/imagej-legacy-1.2.0.jar`, held out by a
> trade priced at 1323 ms to sweep the install's jars. That price was `zipfile`'s and not the
> question's: testing each jar's raw bytes for `scripts/` before opening any of them answers
> it over both class-path jar roots in about 240 ms, so the exemption is gone and with it the
> `OUT_OF_REACH` list, the *"one row the derivation cannot see"* line, and the 53 in the name
> of the test that checked it.

WHY THERE IS A TABLE AT ALL, WHICH IS AN ORDER PROBLEM AND NOT A NAME PROBLEM
============================================================================
The ticket's premise was that these rows can only be measured because *"there is nothing
to transcribe and, measured in the charting session, nothing to derive either"*. Half of
that is wrong and the half that is right is right for a different reason.

**54 of the 103 are derivable, name and path both.** They are the `script:` rows, and a
sweep of the install finds every one of their files: 37 under `plugins/<Dir>/`, 15 under
`plugins/Scripts/<menu path>/`, and **two** inside a jar at `scripts/<menu path>/`. See
`tools/bridge_rows.DERIVATION` for the rule, which is exact on all 54.

> **That split read 38 / 15 / 1 until [#238](https://github.com/aseeber/PyFiji/issues/238),
> and it was a classification error rather than a count error** — the total was always
> right. `plugins/Correct_3D_Drift-1.0.6.jar` sits under `plugins/`, so it was counted as a
> `plugins/<Dir>/` file; the *file* it contributes lives inside the archive at
> `scripts/Plugins/Registration/Correct_3D_drift.py`, and its menu path comes from the jar's
> own `scripts/` prefix rather than from the directory the jar happens to be in. Counting by
> where the jar lives instead of where the file lives is what made the jar root look like it
> held exactly one file, which is what made a one-row exemption look cheap.

**The remaining 49 are not derivable, and the sweep that says so is bigger than the
charting session's.** Those rows' entries are `command:<a SciJava class>` with no file
anywhere. The map recorded *"60 index files, 23 plugin entries, `menuPath` on none"*; the
whole install actually holds **131 annotation index files and 2418 entries**, and **not
one of the 49 classes appears in any of them**. So the route the map called measurably
dead is deader than measured, on a sweep 100× larger.

> **THAT PARAGRAPH IS WRONG, and it is wrong in the direction that costs**
> ([#170](https://github.com/aseeber/PyFiji/issues/170)). The bigger sweep matched
> `{[^{}]*}` — a brace group with no nested brace — and a SciJava index entry is
> `{"class": ..., "values": {...}}`, so every one of its 2421 matches was the inner
> `values` object, **0 carried a `class` key**, and the assertion it carried never once
> evaluated. Its two large numbers were not about what it claimed. Read with
> `json.JSONDecoder().raw_decode` in a loop, the same files name **all 52** of these
> classes *and* their menu paths.
>
> **So the rows are derivable after all, and the paragraph below is why they still come
> from this table**: the *order* is not derivable, which was always the load-bearing half.
> [#199](https://github.com/aseeber/PyFiji/issues/199) built the reader as
> `tools/scijava_index.py` and wired it into `tools/install_drift.py` and
> `tools/bridge_rows.py --check --ijpath`, so the derivation is the **instrument** for
> these 52 exactly as it is for the 54 — which is the job the last paragraph of this
> section already said was the better one for it. Nothing in this module's behaviour
> changes; what changes is that the claim is now checked rather than recorded.

**But the rows come from this table anyway, including the 54, because the *order* is not
derivable.** Within a submenu the bridge's block is a contiguous suffix, and of the 20
blocks holding two or more rows, **16 are in `String.compareTo` order and 4 are not** —
`Edit ▸ Options` leads with `Look and Feel...` before `ImageJ2...`, `Plugins ▸ Utilities`
with `Find Ops...` before `Create Desktop Icon`. Four counterexamples kill the rule, and
a derivation that got 54 labels right and put them in the wrong places would be worse
than a table: it would look generated. So the derivation is not the source of the rows —
it is the instrument that checks them, which is the better job for it.

ONE OF THE 103 IS NOT THE BRIDGE'S ALONE
========================================
`Plugins ▸ wrmtrck ▸ Stack Deflicker` is on PyFiji's bar already:
`Menus.installUserPlugin` put it there out of `plugins/wrmtrck/Stack_Deflicker.class`,
one of [#69](https://github.com/aseeber/PyFiji/issues/69)'s two loose-class rows. Fiji's
bridge then **overwrote its command-table entry** with
`script:wrmtrck/Stack_Deflicker.java` — the sibling source file. So the row is ij1's and
the target is the bridge's, and the ticket's title is false for exactly this one row. The
table carries it with `ij1=yes` and `install` skips it, because a table that simply
omitted it would be indistinguishable from a table that had missed it.
"""
from __future__ import annotations

import csv
import io
import pathlib

#: The measured table, beside this module so it ships in the wheel — the precedent is
#: `ij1/IJ_Props.txt` and `ij1/dicom_dictionary.txt`, both another project's data carried
#: as a file rather than as a Python literal. `.gitattributes` marks it `-text`.
TABLE = pathlib.Path(__file__).resolve().parent / "fiji_bridge_rows.tsv"

_rows: list[dict] | None = None


def rows() -> list[dict]:
    """Every line of the table, in the order Fiji draws them.

    `QUOTE_NONE`, and no stripping anywhere: three labels end in a significant space
    (`Spirals `, `chess `, `downsample `) and two more begin the same way, so a reader
    that tidied would put rows on screen Fiji's bar does not have. `csv` with
    `QUOTE_NONE` leaves the field exactly as written; the `#` lines are skipped by hand
    because `csv` has no comment support.
    """
    global _rows
    if _rows is None:
        with io.open(TABLE, encoding="utf-8", newline="") as f:
            lines = [ln for ln in f if not ln.startswith("#")]
        _rows = list(csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE))
    return _rows


def install(menus) -> int:
    """Append the bridge's rows to the built tree, and return how many leaves landed.

    **Appending is faithful, and that is measured rather than convenient.** Every one of
    the 37 blocks is a contiguous suffix of its submenu, so appending in table order
    reproduces Fiji's own order — even though PyFiji's indices are lower than Fiji's,
    because six rows that sit *before* the bridge's blocks are still absent (five from a
    `plugins.config` inside `jars/`, plus `Plugins ▸ Install PlugIn...`; see
    `docs/wayfinder/bridge-rows.md`). Those live before the suffix, so they cannot
    disturb it.

    Takes the `menus` module rather than importing it, so `ij1/` keeps its one-way
    dependency: nothing under `ij1/` may import this file, since `ij1/` is transcription
    and this is not.
    """
    added = 0
    for r in rows():
        parent = menus.find_menu(r["parent"])
        if parent is None:
            # **A submenu this install does not have**, and the case is real rather than
            # defensive — which took two goes to establish. A mutant that removed this
            # branch survived every test, so it was deleted as dead code; the full suite
            # then failed in `test_ij_path.py`, which builds a window against #75's
            # **synthetic fixture install**. That install has a `plugins/` folder, so the
            # bridge runs, but none of the jars whose `plugins.config` creates
            # `Plugins ▸ BigDataViewer` and its kin — so 20-odd of these rows have no
            # parent to hang from.
            #
            # So the lesson is the inverse of `CONTEXT.md`'s fortieth caution: a surviving
            # mutant can mean the **tests** are thin rather than the line dead, and here it
            # meant exactly that. `tests/test_bridge_rows.py` covers the fixture tier now,
            # which is what makes this a branch with a test rather than a guard with a
            # story. Skipping is right: ADR 0017 §4 says a row an install does not supply
            # is simply absent.
            continue
        if r["kind"] == "separator":
            parent.add_separator()
        elif r["kind"] == "submenu":
            parent.add(menus.Menu(r["label"]))
        elif r["ij1"]:
            # ij1's own mechanism already built this row. Its *entry* is still the
            # bridge's, so register that and leave the row alone — otherwise the label
            # would be on screen twice and `--check` would report an invented row.
            menus.get_commands()[r["label"]] = r["entry"]
        else:
            parent.add(menus.MenuItem(r["label"]))
            menus.get_commands()[r["label"]] = r["entry"]
            added += 1
    return added
