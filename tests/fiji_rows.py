"""The rows an **install** adds, replayed into the built tree — a test-side stand-in
for [#69](https://github.com/aseeber/PyFiji/issues/69).

WHY THIS IS A TEST HELPER AND NOT PART OF `ij1/menus.py`
=======================================================
Until [#68](https://github.com/aseeber/PyFiji/issues/68), `menus.py` carried 62 rows
measured off the running Fiji in `FIJI_SUBMENU_ITEMS` — 41 in `File ▸ Import`, 13 in
`File ▸ Open Samples`, 8 in `Image ▸ Stacks` — beside a hand-written `MENUS` table, and
its own docstring called both scaffolding. Porting `Menus.addMenuBar` deleted the table;
the 62 rows went with it, because **every one comes from a jar's own `plugins.config` or
from a script file in an install**, and ADR 0017 §4 makes the bare menu ij1's own short
one rather than a shortfall. A hand-listed 62 inside a module whose new claim is *"the
tree is generated"* would reintroduce the one lie that port exists to remove.

But the rows are still *evidence*, and thirty-odd tests assert Fiji's submenus against
them. So they move here, and two things change for the better:

  * **They are read from the measurement, not retyped.** The old table was typed out of
    `docs/wayfinder/*-menu.tsv` by hand, which is how `FIB-SEM ...`'s space landed on the
    wrong side of the ellipsis at the first attempt. These come out of the same files
    directly, so a row cannot be transcribed wrong.
  * **The seam is where #69's is.** `install` appends after everything the props loop and
    `installPlugins` built, which is exactly where `installJarPlugins` runs
    (`Menus.java:652`, last). When #69 lands, the assertions do not move — their *source*
    does, from a TSV to a jar.

A test that calls `install` is saying *"given an install supplies these measured rows"*.
A test that does not is asserting the vendored floor, which is the tier ADR 0017 says
holds on every checkout.
"""
from __future__ import annotations

import csv
import pathlib

REF = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

#: Which measured file names each submenu, and how many rows of it ij1 itself supplies.
#: The count is a **guard, not an offset**: `install` asserts that the tree already holds
#: exactly that many rows before appending, so a props regression fails here loudly
#: instead of being papered over by a replayed row landing in the gap.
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
    measurement found no command-table value — which is most of them, since Fiji's rows
    name Fiji's classes and `props_value` is empty for all 62.
    """
    name, _n = SUBMENUS[path]
    rows = []
    with open(REF / name, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            label = "-" if r["kind"] == "separator" else r["label"]
            rows.append((label, r.get("entry", "")))
    return rows


def install(path):
    """Append the rows an install would add to one submenu of the built tree.

    Returns the `menus.Menu`. Idempotent per build only in the sense that
    `menus.add_menu_bar` starts from nothing — call it after a build, once.

    The command-table entries go in too, where the measurement has one: six of
    `File ▸ Open Samples`' rows are `ij.plugin.URLOpener` at an absolute URL and those
    are the only Fiji-added rows anywhere that ij1 names a class for. Everything else
    lands labelled, enabled and **silent**, which is what Fiji's own rows are in PyFiji
    and what `test_command_marshal`'s sweep is there to notice.
    """
    from pyfiji.ij1 import menus

    menu = menus.find_menu(path)
    assert menu is not None, f"{path} is not in the built tree"
    ij1_rows = SUBMENUS[path][1]
    assert len(menu.items) == ij1_rows, (
        f"{path} holds {len(menu.items)} rows before the install's, expected "
        f"{ij1_rows} — a props regression, not something to replay over")
    for label, entry in measured(path)[ij1_rows:]:
        if label == "-":
            menu.add_separator()
            continue
        menu.add(menus.MenuItem(label))
        if entry:
            menus.get_commands()[label] = entry
    return menu


def install_all():
    """All three submenus, for a test that wants Fiji's whole measured surface."""
    return {path: install(path) for path in SUBMENUS}
