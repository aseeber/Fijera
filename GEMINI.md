# PyFiji: read the handover first

> **Maintainer's runbook.** This file steers the AI agents that work on PyFiji on the maintainer's own Windows workstation; its paths (`F:\PyFiji`, `C:\Utility\Fiji.app`) are that machine's. Contributors don't need it — start with [`CONTRIBUTING.md`](CONTRIBUTING.md).

Before doing anything in this repository, read `docs/agents/handover.md` in full and follow
it. It says what the project is, the rules you must never break (above all: never launch Fiji
or open a window, never commit `hel1.tif`, `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` or
`AGENTS.md`, never push or merge without the owner's yes), where the plan and the scripts
are, and what to do next.

Use `F:\PyFiji\.venv\Scripts\python.exe` for Python, and Git Bash at
`C:\Program Files\Git\bin\bash.exe` for the scripts in `.claude/exec/`.
