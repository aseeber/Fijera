"""PreToolUse hook: refuse, at the mechanism, any command that takes a singleton lock.

The loop's standing decision is that an unattended iteration does not touch the screen.
PROMPT.md says so, and `docs/agents/measuring.md` says a hazard you have written down is
not a hazard you have prevented -- so this is the half that prevents it. A `--launch`
takes the `fiji-session` lock and puts a real Fiji on somebody's desktop; a capture reads
whatever is on top; a driven menu takes a mouse grab. None of those is a thing to do to a
machine whose owner is asleep.

The population is not hardcoded taste. `tools/fiji_locks.py --census` derives it, and
these are its `desktop` and `fiji-session + desktop` buckets plus the two Python files
that take `Lock("fiji-session")` and launch. Where the census grows a name, add it here;
`--refresh` prints the census so the two can be compared.

Wired by `.claude/ralph/settings.ralph.json`. Exit 2 blocks the call and shows stderr to
the model, which is what lets it recognise a refusal and take the DESKTOP branch rather
than retry.

Stdlib only, deliberately: a hook that cannot run is a hook that silently allows.
"""
import json
import re
import sys

#: Instruments that take `desktop`, or `fiji-session` + `desktop`, per --census.
DESKTOP_TOOLS = (
    "capture.py",
    "menuband.py",
    "menupopup.py",
    "native_filedialog.py",
    "menubar_fiji.js",
    "menupopup_fiji.js",
    "roi_popup_reference.js",
)

#: Any launch at all. These put a Fiji window up, which is desktop work whatever
#: produced it -- #162's note: two Fiji windows will be up, so treat it as a capture.
LAUNCH_PATTERNS = (
    r"fiji_locks\.py\s+.*--launch",
    r"menutree\.py\s+.*--drive",
    r"launch_forms\.py",
    r"prefs_isolation\.py\s+.*--launch",
    r"ImageJ-win64\.exe",
    r"\bjava\b.*\bij\.ImageJ\b",
)

#: Unrelated to the screen; these are the destructive shapes an unattended loop should
#: not reach for on its own. `git add -A` is here because two large fixtures at the repo
#: root are untracked on purpose and a blind add commits them.
DESTRUCTIVE_PATTERNS = (
    r"git\s+add\s+(-A|--all|\.)(\s|$)",
    r"git\s+push\s+.*--force(?!-with-lease)",
    r"git\s+reset\s+--hard\s+origin",
    r"\brm\s+-rf\s+/",
    r"\btaskkill\b",
    r"git\s+clean\s+-[a-z]*f",
)


def verdict(command):
    """Return a refusal string, or None if the command may run."""
    for tool in DESKTOP_TOOLS:
        if tool in command:
            return (
                f"REFUSED: `{tool}` holds the `desktop` lock -- it takes the pointer or "
                f"reads the screen, and this iteration is running unattended on somebody's "
                f"actual desktop.\n"
                f"This ticket is not AFK-takeable. Unassign yourself, add the "
                f"`needs-desktop` label, comment which instrument it needs, and emit "
                f"<promise>DESKTOP</promise>."
            )
    for pattern in LAUNCH_PATTERNS:
        if re.search(pattern, command):
            return (
                "REFUSED: this launches Fiji, which takes the `fiji-session` lock and "
                "puts a window on the screen.\n"
                "This ticket is not AFK-takeable. Unassign yourself, add the "
                "`needs-desktop` label, comment which instrument it needs, and emit "
                "<promise>DESKTOP</promise>."
            )
    for pattern in DESTRUCTIVE_PATTERNS:
        if re.search(pattern, command):
            return (
                "REFUSED: destructive or over-broad command in an unattended loop.\n"
                "If you meant to stage changes, stage the files by name -- `hel1.tif` and "
                "the smFRET jar at the repo root are untracked on purpose and a blind add "
                "commits them."
            )
    return None


def main():
    if "--refresh" in sys.argv:
        import subprocess

        subprocess.run(
            [".venv/Scripts/python.exe", "tools/fiji_locks.py", "--census"], check=False
        )
        return 0

    if "--self-test" in sys.argv:
        cases = [
            (".venv/Scripts/python.exe tools/capture.py --shot", True),
            ("python tools/fiji_locks.py --launch tools/menu_census.js", True),
            ("git add -A", True),
            ("git add .", True),
            ("git add CLAUDE.md docs/adr/0017.md", False),
            (".venv/Scripts/python.exe -m pytest -q", False),
            (".venv/Scripts/python.exe tools/check_sweep.py --check", False),
            ("python tools/fiji_locks.py --census", False),
            ("gh issue edit 218 --add-assignee @me", False),
        ]
        bad = 0
        for command, should_refuse in cases:
            refused = verdict(command) is not None
            if refused != should_refuse:
                print(f"FAIL {command!r}: refused={refused} want={should_refuse}")
                bad += 1
        print("self-test: {} case(s) failed".format(bad) if bad else "self-test: all pass")
        return 1 if bad else 0

    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        # A hook that cannot read its input must not silently allow.
        print("deny_desktop: unreadable hook payload", file=sys.stderr)
        return 2

    if payload.get("tool_name") != "Bash":
        return 0

    command = (payload.get("tool_input") or {}).get("command", "")
    refusal = verdict(command)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
