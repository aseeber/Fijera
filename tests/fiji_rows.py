"""The install's own rows, **built by the product** — the three submenus, at tier 3.

WHAT THIS FILE STOPPED BEING, AND WHY
=====================================
Until [#236](https://github.com/aseeber/PyFiji/issues/236) this module *replayed* the 62
rows an install adds, reading them out of `docs/wayfinder/*-menu.tsv` and appending them to
a bare `menus.add_menu_bar()` tree. Three modules then asserted the result against the same
files it was replayed from, so 62 of their 125 comparisons were the reference against
itself — [#197](https://github.com/aseeber/PyFiji/issues/197)'s finding, and
`CONTEXT.md`'s hundred-and-fourteenth caution: *a comparison whose two sides come from one
file is not a comparison.*

**#197 measured the premise and it inverted.** The replay was not standing in for rows
nobody had built; it was standing in for the **wrong layer**. `menus.add_menu_bar()` is
ij1's build and produces 51 of the 62, and the other 11 are built one layer up by
`fiji_bridge.install` (9) and `fiji_hooks.add_menu_items` (2) —
[#71](https://github.com/aseeber/PyFiji/issues/71) and
[#76](https://github.com/aseeber/PyFiji/issues/76), both landed, both called by
`MainWindow`. So a `MainWindow` pointed at `C:\\Utility\\Fiji.app` already draws 45 / 53 /
27, label for label including every trailing space, with no replay at all. Nothing is
absent, so nothing may refuse: `CONTEXT.md:400` and ADR 0017 §§3-4 rule an absent row
explicitly **not a refusal**.

**And the promise attached to the replay could no longer be kept.** Its docstring said
*"when #69 lands, the assertions do not move — their source does, from a TSV to a jar."*
#69 landed on 2026-07-31 and the source never moved, because it *could not*: `install`'s
own pre-append guard fires on all three submenus against a real install (49≠12, 38≠32,
27≠19) with the message *"a props regression, not something to replay over"*. The suite
stayed green only because `conftest._fresh_menu_bar` resets prefs after every test, so
every test built the install-free floor and `install_jar_plugins` contributed nothing. The
pre-#69 world was preserved by fixture.

THE THREE STATES A LIVE COMPARISON HAS TO TELL APART
====================================================
1. **No install** — `needs_install()` skips and says why. ADR 0017 §6's tier 3, and
   `tools/fixture.py`'s rule: a green tick that measured nothing is worse than a skip.
2. **An install that has moved since the walk** — `allowance()`, below. Not a failure and
   not PyFiji's doing.
3. **The reference expired** — red, and it stays red. Map #140's #201 grounds: a silenced
   reference is how a measurement expires unnoticed.

`measured()` survives all of this unchanged. It never was the problem — reading a row out
of the measurement is right, and is why a row cannot be transcribed wrong; asserting the
tree *against* it while having built the tree *from* it was.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import pytest

REF = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

#: This desktop's install — ADR 0017 §6's third tier, spelled the way the eight other
#: modules that reach for it spell it. Absent on a bare checkout, which is what
#: `needs_install` is for.
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: Which measured file names each submenu, and how many rows of it **ij1 itself** supplies.
#: The second number is no longer a pre-append guard — nothing appends any more — but it is
#: still the one fact about these submenus that comes from ij1's source rather than from an
#: install, so it stays and `tests/test_menus.py`-style bare assertions read it.
SUBMENUS = {
    # 30 props rows + ij1's own separator + `Cache Sample Images ` (`Menus.java:115-116`).
    "File > Open Samples": ("open-samples-menu.tsv", 32),
    # `import01`-`import12`, and nothing ij1 adds in code.
    "File > Import": ("import-menu.tsv", 12),
    # 17 props rows + the `Animation ` and `Tools ` submenus (`Menus.java:178-179`).
    "Image > Stacks": ("stacks-menu.tsv", 19),
}


def measured(path):
    """Every row of one measured submenu, in the order Fiji draws them.

    `(label, entry)` per row, with a separator as `("-", "")` and `entry` empty where the
    measurement found no command-table value.
    """
    name, _n = SUBMENUS[path]
    rows = []
    with open(REF / name, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            label = "-" if r["kind"] == "separator" else r["label"]
            rows.append((label, r.get("entry", "")))
    return rows


def needs_install():
    """Skip, naming the tier, when this machine has no Fiji to build against."""
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the "
                    f"running Fiji this project is measured against, and these rows "
                    f"are the install's rather than the checkout's")


def build():
    """A `MainWindow` built against the install — the layer that produces these rows.

    Constructed and never shown, which is `tests/conftest.py`'s rule for the whole suite
    and `docs/agents/measuring.md`'s for anything that would otherwise take the screen.

    **THE ORDER OF THE FOUR STATEMENTS IS THE WHOLE FUNCTION, and getting it wrong is
    silent.** `pyfiji.ij1.executer` calls `register_menu_rows()` at import
    (`executer.py:1665`), which asks `menus.get_commands()`, which **builds the bar** from
    whatever `prefs` said at that moment. `MainWindow._build_menus` then calls
    `menus.menu_bar()` — *"building it if nothing has yet"* — and happily reuses that bar.
    So a process where the first import of this module's dependency chain happens after the
    home directory is set gets the install; one where it happens before gets a bare tree
    from a window that named an install, with a 900-row command table hanging off a 12-row
    `File ▸ Import`. Measured, not reasoned: #236 reproduced it both ways and bisected it to
    that import. Importing first and resetting the bar last makes the order irrelevant to
    the caller.

    `conftest._fresh_menu_bar` undoes all of it after the test, which is what makes calling
    this per test safe — and it costs about a quarter of a second after the first.
    """
    from pyfiji.ui.main_window import MainWindow

    from pyfiji.ij1 import menus, prefs

    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    return MainWindow()


def allowance(path):
    """This install's drift from the walk, for one submenu — `install_drift.Drift`.

    **The second state, and it is new work rather than a reused check.** #197 measured why
    `install_drift.drift()` cannot serve it: its committed side is `command-inventory.tsv`'s
    `jar` column and the three submenu TSVs have no such column (`KeyError: 'jar'`); 11 of
    the 56 named rows plus all 6 separators have an empty `jar` and are invisible to it —
    and those are exactly the rows that disagree when they disagree; and `Row` is
    `(where, source, label)` with no menu path, so no drifted row can be attributed to a
    submenu at all. `install_drift.submenu_drift` is the per-submenu form, added by #236,
    and both of its sides are manifests of names that are not PyFiji's tree.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    return install_drift.submenu_drift(str(FIJI_APP), path)


def suppliers(path):
    """`{label: jar}` — which of the install's jars declares each of one submenu's rows.

    The attribution a replayed row could not have. It is read out of the install's own
    `plugins.config` lines rather than typed into a docstring, which is what
    [#236](https://github.com/aseeber/PyFiji/issues/236) found two committed sentences
    wrong by: `Image ▸ Stacks`' rows were said to come from two jars and come from five,
    and `File ▸ Open Samples`' six were said to come from two and are five plus one that
    arrives through `fiji_hooks`' class-path sweep instead. Neither claim had anything that
    could contradict it.

    Same ordering rule as `against_the_install`: call it after the build.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    return install_drift.live_submenu_rows(str(FIJI_APP), path)


def against_the_install(path):
    """`(live, want)` for one submenu, ready to compare — this install's drift taken out.

    `live` is what the `MainWindow` build draws, `want` is the measurement, and neither is
    derived from the other. The allowance removes a gained row from `live` and a lost one
    from `want`, so a plugin that arrived after the walk moves no assertion, while a row
    PyFiji invents is in neither manifest and still fails — `install_drift`'s own property,
    one scope down.

    Call it **after** the build: `install_drift.live_submenu_rows` goes through
    `jar_plugins.scan`, which calls `menus.get_plugins()` and so writes the very module
    state the window has just finished reading. Reading the rows first is why this function
    exists at all rather than being two calls at the call site.
    """
    from pyfiji.ij1 import menus

    live = menus.menu_rows(path)
    want = [label for label, _entry in measured(path)]
    drift = allowance(path)
    if drift:
        gained = {row.label for row in drift.gained}
        lost = {row.label for row in drift.lost}
        live = [label for label in live if label not in gained]
        want = [label for label in want if label not in lost]
    return live, want
