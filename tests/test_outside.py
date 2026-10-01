"""The two doors, and the twelve rows that leave through them — #158.

`tools/outside_jvm.py` derives which rows reach the machine and
`docs/wayfinder/the-door-and-the-argument.md` ruled the *effect* unobservable, so what is left to
assert is the **request**: which door, the fully-resolved argument, ij1's own wait discipline and
the line that asked. `ij1/outside.py` records exactly that, and this file is the pair to #156's
`tests/test_outside_jvm.py` — that one asserts the population, this one asserts what PyFiji does
with it.

WHY NOTHING HERE LAUNCHES ANYTHING
==================================
`conftest._no_launch_off_this_suite` replaces `outside.PERFORM` for every test in the suite, and
the first test below is a guard on that guard. The failure mode it exists for is not a red test:
a file that ran the real performer would pass while opening thirty-three windows on whoever ran
it.

The real performer's failure arms were measured once, by hand, without opening anything — a
missing path and an unregistered URL scheme both fail quietly — and the figures are in
`ij1/outside.py`'s docstring. They are not re-measured here, because doing so would put a
`subprocess` in the suite to learn something the module already records.
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import outside_jvm as oj                                          # noqa: E402

from pyfiji.ij1 import browser_launcher, executer, outside, simple_commands  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                   # noqa: E402

#: The doors `tools/outside_jvm.py` greps ij1 for. `outside.py` serves two of them; the other
#: three are named so that a `Handoff` inventing a fourth spelling fails rather than passing.
DOORS = ("desktop", "process")


#: `label -> door`, for the rows this module is responsible for. Twelve today: seven
#: `File ▸ Show Folder` through the desktop door and five `BrowserLauncher` through the process
#: door. The two clipboard rows cross through a door `outside.py` does not serve and are excluded
#: by the `DOORS` filter rather than by name.
#:
#: The door comes off `outside_jvm.build()`'s own column — the **authored per-arm ruling**, not
#: the class's greppable sites, which is a distinction #158 is the reason to care about: a class
#: can hold two doors and take one. See
#: `test_simple_commands_holds_both_doors_and_takes_the_desktop_one`.
CROSSING = {r["label"]: r["door"] for r in oj.build()
            if r["reaches"] == "yes" and r["excluded"] == "no" and r["door"] in DOORS}


# ------------------------------------------------------- tier 1: the facility on its own

def test_the_suite_replaced_the_performer():
    """The guard on `conftest._no_launch_off_this_suite`, and it is not paranoia.

    Every other test in this file asserts a *record*, so all of them pass whether or not the
    real performer ran. Only this one can tell, and without it the suite's promise that nothing
    here paints on anybody's desktop would be unenforced.
    """
    assert outside.PERFORM is not outside._perform, (
        "the real performer is installed; a test here would open a window")


def test_a_handoff_is_recorded_before_it_is_performed():
    """The order is the assertion, because both callers have an error arm ij1 reaches *through*
    the exception.

    `showDirectory`'s `catch (Exception e)` at `:258-262` builds a message out of the failure,
    and a test for that arm has to be able to see what the failed call was given. A record
    written after a successful call could not.
    """
    def refuse(handoff):
        raise OSError(2, "The system cannot find the file specified")

    outside.PERFORM = refuse
    try:
        with pytest.raises(OSError):
            outside.desktop_open("F:/PyFiji/no-such-folder", "SimpleCommands.java:256-257")
    finally:
        outside.PERFORM = lambda handoff: 0
    handoff, = outside.HANDOFFS
    assert handoff.door == "desktop"
    assert handoff.argv == ("F:/PyFiji/no-such-folder",)


@pytest.mark.parametrize("command,argv", [
    # Measured under `jjs`, which is where `Runtime.exec(String)`'s tokenizer is decidable
    # without a Fiji: `new StringTokenizer(command)` on the default delimiters.
    ("rundll32 url.dll,FileProtocolHandler http://imagej.net/ij",
     ("rundll32", "url.dll,FileProtocolHandler", "http://imagej.net/ij")),
    # **ij1's latent defect, transcribed rather than fixed.** A URL holding a space arrives as
    # two arguments and the tail is dropped. None of the five URLs ij1's menu carries has one.
    ("rundll32 url.dll,FileProtocolHandler http://x/a b.html",
     ("rundll32", "url.dll,FileProtocolHandler", "http://x/a", "b.html")),
    # `run("")` never reaches here — `:62-63` substitutes `IJ.URL2` first — so this shape is
    # ij1's tokenizer being asked what it does, not a row.
    ("rundll32 url.dll,FileProtocolHandler ",
     ("rundll32", "url.dll,FileProtocolHandler")),
])
def test_exec_of_a_string_tokenises_the_way_java_does(command, argv):
    """`exec(String)` and `exec(String[])` are different calls, and only the first tokenises."""
    outside.runtime_exec(command, "BrowserLauncher.java:95,98-100", waits=True)
    handoff, = outside.HANDOFFS
    assert handoff.argv == argv


def test_exec_of_a_vector_is_handed_over_whole():
    """`Runtime.exec(new String[] {"xdg-open", path})` — `SimpleCommands.java:249`.

    The path ij1 passes here still carries the trailing separator `IJ.getDirectory` put on it,
    so a vector element holding a space is not tokenised and must not be. Planted with one,
    because that is the case the string form gets wrong and the difference between the two calls
    is the whole reason `runtime_exec` takes either.
    """
    outside.runtime_exec(("xdg-open", "/home/a b/luts/"), "SimpleCommands.java:249")
    handoff, = outside.HANDOFFS
    assert handoff.argv == ("xdg-open", "/home/a b/luts/")
    assert handoff.waits is False, "`exec` itself never waits; only :98-100 does"


def test_the_wait_discipline_is_the_arms_and_not_the_facilitys():
    """#158 asked for a launcher that *"does not wait"*, and five of its twelve rows wait.

    `BrowserLauncher.java:98-103` blocks on `process.waitFor()` with ij1's own reason above it,
    and `SimpleCommands.java:249,256-257` does not. So `waits` is a field of the handoff read off
    the arm that asks, and a facility that promised either would have to diverge from ij1 on one
    of its two callers. The status is returned only when ij1 asks for one — `openURL`'s Linux arm
    keeps the first browser whose `which` answers `0` (`:114`).
    """
    assert outside.runtime_exec(("which", "firefox"), "BrowserLauncher.java:113-115",
                                waits=True) == 0
    assert outside.runtime_exec(("firefox", "http://x"), "BrowserLauncher.java:120") is None
    assert [h.waits for h in outside.HANDOFFS] == [True, False]


def test_every_handoff_cites_a_java_line():
    """#156's rule is that these rows close on the argument **plus a citation**, so the citation
    travels with the argument rather than living in a docstring above it.

    Driven over every arm that can reach a door on this platform, which is the four
    `File ▸ Show Folder` rows that run plus the four `Help` rows.
    """
    for label in sorted(set(simple_commands.BUILT_LABELS) & set(CROSSING)):
        executer.run(label)
    for label in browser_launcher.BUILT_LABELS:
        executer.run(label)
    assert outside.HANDOFFS, "nothing crossed, so this asserts nothing"
    for handoff in outside.HANDOFFS:
        assert re.match(r"^\w+\.java:\d+", handoff.cite), handoff
        assert handoff.door in DOORS
        assert handoff.argv and all(handoff.argv), "an empty argument is not a resolved one"


# ------------------------------------------------ tier 2: the population, against the query

def test_simple_commands_holds_both_doors_and_takes_the_desktop_one():
    """#158's central correction, in the query's own vocabulary.

    The ticket called this mechanism *"one detached-process launcher"* for all twelve rows.
    `ij.plugin.SimpleCommands` really does contain a `Runtime.exec` — `:249` — so the greppable
    sites give it **both** doors, and #156's authored per-arm ruling gives its rows `desktop`,
    because `:249` sits inside `if (IJ.isLinux())` at `:247`. On the platform ADR 0001 pins the
    seven `File ▸ Show Folder` rows spawn no process at all.

    So a per-class door read off the sites would have agreed with the ticket's wording and been
    wrong about seven rows. That is the argument for the arm ruling being authored, which is the
    thing #156's own §9 says it cannot prove — this is one case where it is right and checkable.
    """
    assert sorted(oj.EXIT_SITES["ij.plugin.SimpleCommands"]) == ["desktop", "process"]
    assert oj.arm_for("ij.plugin.SimpleCommands").door == "desktop"
    assert oj.EXIT_SITES["ij.plugin.SimpleCommands"]["process"] == (249,)
    assert set(CROSSING[label] for label in ("Image", "ImageJ", "LUTs")) == {"desktop"}



def test_the_population_is_twelve_rows_over_two_doors():
    """Read off `outside_jvm.build()`, so a row that joins a door class joins this file too.

    The count is pinned as well as derived for the reason #157 gives: a partition that holds
    while its members change is a partition nothing noticed changing.
    """
    assert len(CROSSING) == 12
    assert sorted(collections.Counter(CROSSING.values()).items()) == [("desktop", 7),
                                                                      ("process", 5)]
    live = [r for r in oj.build() if r["reaches"] == "yes" and r["excluded"] == "no"]
    assert len(live) == oj.CROSSES_LIVE == 14
    assert [r["door"] for r in live if r["door"] not in DOORS] == ["clipboard"] * 2, (
        "the remainder is the clipboard pair, which is a door with a reader as well as a writer")


def test_every_crossing_row_either_goes_through_this_door_or_refuses_by_name():
    """The criterion #158 was written on, made a query rather than a list.

    *"`MECHANISM_GAPS` gains no new entry: the rows that were refusing against this mechanism by
    name now run, or refuse against something else named."* Both halves are here, per row, and
    the population is the tool's rather than this file's — so a thirteenth crossing row cannot
    arrive unanswered.

    The one row that does neither is `Plugins ▸ Bio-Formats ▸ Help`: it comes from a jar's
    `plugins.config` and exists only when an install is read, so with no `--ijpath` it is not in
    `COMMANDS` at all. Named here rather than filtered silently —
    [#181](https://github.com/aseeber/PyFiji/issues/181) owns it.
    """
    answered, absent = {}, []
    for label, door in sorted(CROSSING.items()):
        if label not in executer.COMMANDS:
            absent.append(label)
            continue
        factory, arg = executer.COMMANDS[label]
        if factory.__name__ == "NeedsMechanism":
            answered[label] = "refuses"
            assert re.search(r"\w+\.java:\d", arg), f"{label} refuses without a citation"
            assert "detached-process" not in arg, "the door is built"
            continue
        before = len(outside.HANDOFFS)
        try:
            executer.run(label)
        except NotTranscribed as exc:                  # pragma: no cover - none today
            pytest.fail(f"{label} raises rather than refusing by name: {exc}")
        made = outside.HANDOFFS[before:]
        answered[label] = "runs"
        assert all(h.door == door for h in made), f"{label} used a door {door} is not"
    assert absent == ["Help"], absent
    assert sorted(answered) == sorted(set(CROSSING) - {"Help"})
    #: **Both answers until [#500](https://github.com/aseeber/PyFiji/issues/500)**, which built the
    #: three `IJ.getDirectory` arms the last three refusing rows were short of. Every
    #: crossing row now takes the door, so the *disjunction* this test is named for has
    #: collapsed to its first half — #158's criterion met in full, three hundred and
    #: forty-two tickets after it was written.
    #:
    #: Asserted as the exact set rather than relaxed to a subset, because the
    #: interesting direction is now the other one: a crossing row that starts refusing
    #: again is a row that lost a mechanism, and this is where that would show.
    assert set(answered.values()) == {"runs"}
    assert sum(1 for v in answered.values() if v == "runs") == 11


# --------------------------------------------- tier 3: this desktop's own install

#: ADR 0001's install, and ADR 0017 §6's third tier. Spelled here rather than imported from
#: `test_menus.py`, which is another module's constant.
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")


def test_which_show_folder_rows_reach_the_door_is_a_property_of_the_launch():
    """All four built arms open a window under `-ijpath`, and one of them does without it.

    **This is the claim `simple_commands.BUILT_LABELS`' comment makes, measured rather than
    reasoned.** `IJ.getDirectory`'s `imagej`, `luts`, `macros` and `plugins` arms all resolve
    through `Prefs.getImageJDir` or `Menus.getPlugInsPath`, so with no install they are the repo
    root and three misses — `LUTs` names a folder that is not there and `Macros` and `Plugins`
    name nothing at all, and a click gets ij1's own `IJ.error("Folder not found: …")`, which is
    what ij1 would do with the same directory. Point PyFiji at a real Fiji and all four resolve.

    So *"which rows work"* is not a property of this ticket; it is ADR 0017's *"PyFiji's menu
    length is now a property of the launch"* reaching the rows' behaviour rather than their
    count. Skips and says why when the install is absent — `tools/fixture.py`'s rule.
    """
    from pyfiji.ij1 import menus, prefs

    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the running Fiji "
                    f"this project is measured against")
    arms = {"ImageJ": "imagej", "LUTs": "luts", "Macros": "macros", "Plugins": "plugins"}
    prefs.reset()
    try:
        prefs.set_home_dir(str(FIJI_APP))
        menus.setup_plugins_and_macros_paths()
        for label, arm in sorted(arms.items()):
            before = len(outside.HANDOFFS)
            executer.run(label)
            handoff, = outside.HANDOFFS[before:]
            assert handoff.door == "desktop"
            assert pathlib.Path(handoff.argv[0]).is_dir(), f"{label} handed a folder that is not"
            assert pathlib.Path(handoff.argv[0]) == pathlib.Path(FIJI_APP if arm == "imagej"
                                                                 else FIJI_APP / arm)
    finally:
        prefs.reset()
        menus.setup_plugins_and_macros_paths()
    # And the tier-1 half, so the pair is the claim rather than each half separately: with the
    # install gone, three of the four stop before the door.
    reached = []
    for label in sorted(arms):
        before = len(outside.HANDOFFS)
        executer.run(label)
        reached += [label] * (len(outside.HANDOFFS) - before)
    assert reached == ["ImageJ"], reached


# ------------------------------------- the performer itself, which the suite otherwise replaces

def test_the_real_performer_uses_one_call_per_door(monkeypatch):
    """`_perform` is the one thing here the suite's own guard hides, so it is driven directly.

    **Named by the mutation pass.** Replacing `os.startfile` with `subprocess.Popen` in the
    desktop arm survived twenty-four other assertions, because
    `conftest._no_launch_off_this_suite` swaps `PERFORM` out and nothing else ever reaches it.
    That is not a hole the suite can close by running the real thing — the effect *is* a window
    on somebody's desktop — so what is asserted is the **call**, which for this door is also the
    claim: `Desktop.getDesktop().open(File)` on Windows is `ShellExecute` with the `open` verb,
    and `os.startfile` is `ShellExecuteW` with the same verb. `#156` ruled the effect
    unobservable; the call is what is left.

    The process arm is asserted in the same test because the pair is the point: two doors, two
    calls, and a status only from the one ij1 waits on.
    """
    started, spawned = [], []

    class FakeProc:
        def __init__(self, argv):
            spawned.append(argv)

        def wait(self):
            return 7

    monkeypatch.setattr(outside.os, "startfile", started.append)
    monkeypatch.setattr(outside.subprocess, "Popen", FakeProc)
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    assert outside.desktop_open("F:/PyFiji", "SimpleCommands.java:256-257") is None
    assert started == ["F:/PyFiji"] and spawned == [], "the desktop door spawns nothing"

    assert outside.runtime_exec(("xdg-open", "/tmp/"), "SimpleCommands.java:249") is None
    assert outside.runtime_exec("rundll32 url.dll,FileProtocolHandler http://x",
                               "BrowserLauncher.java:95,98-100", waits=True) == 7
    assert spawned == [("xdg-open", "/tmp/"),
                       ("rundll32", "url.dll,FileProtocolHandler", "http://x")]
    assert started == ["F:/PyFiji"], "and the process door opens nothing through the shell"
