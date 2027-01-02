# Issue tracker: GitHub

Issues and PRDs for this repo live as GitHub issues on [`aseeber/Fijera`](https://github.com/aseeber/Fijera) (public). Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --comments`, filtering comments by `jq` and also fetching labels.
- **List issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Comment on an issue**: `gh issue comment <number> --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: `gh issue close <number> --comment "..."`

Infer the repo from `git remote -v` — `gh` does this automatically when run inside a clone.

## Pull requests as a triage surface

**PRs as a request surface: yes.** _(External PRs are welcome and triaged/reviewed by the maintainer; automated `ready-for-agent` worker loops never auto-execute untrusted external PRs.)_

When set to `yes`, PRs run through the same labels and states as issues, using the `gh pr` equivalents:

- **Read a PR**: `gh pr view <number> --comments` and `gh pr diff <number>` for the diff.
- **List external PRs for triage**: `gh pr list --state open --json number,title,body,labels,author,authorAssociation,comments` then keep only `authorAssociation` of `CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR`, or `NONE` (drop `OWNER`/`MEMBER`/`COLLABORATOR`).
- **Comment / label / close**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either — resolve with `gh pr view 42` and fall back to `gh issue view 42`.

## When a skill says "publish to the issue tracker"

Create a GitHub issue.

## When a skill says "fetch the relevant ticket"

Run `gh issue view <number> --comments`.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single issue with **child** issues as tickets.

- **Map**: a single issue labelled `wayfinder:map`, holding the Notes / Fog body and a pointer to the tracked index, `docs/map/decisions.md`, which *was* the body's Decisions-so-far section until the body reached GitHub's 256 KiB ceiling (2026-09-14). `gh issue create --label wayfinder:map`.
- **Child ticket**: an issue linked to the map as a GitHub sub-issue (`gh api` on the sub-issues endpoint). Where sub-issues aren't enabled, add the child to a task list in the map body and put `Part of #<map>` at the top of the child body. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Once claimed, the ticket is assigned to the driving dev.
- **Blocking**: GitHub's **native issue dependencies** — the canonical, UI-visible representation. Add an edge with `gh api --method POST repos/aseeber/Fijera/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is the blocker's numeric **database id** (`gh api repos/aseeber/Fijera/issues/<n> --jq .id`, _not_ the `#number` or `node_id`). GitHub reports `issue_dependencies_summary.blocked_by` (open blockers only — the live gate). Where dependencies aren't available, fall back to a `Blocked by: #<n>, #<n>` line at the top of the child body. A ticket is unblocked when every blocker is closed.

  **The summary is eventually consistent; the list endpoint is not.** Reading `issue_dependencies_summary` in the same command as the POST that created the edge returned `blocked_by: 0` while `issues/<n>/dependencies/blocked_by` already listed the blocker, and the summary caught up moments later ([#44](https://github.com/aseeber/Fijera/issues/44)). It fails the same *quiet* way the pagination trap does: a freshly-wired ticket reads as unblocked and lands on the frontier. So **verify a new edge against the list endpoint**, not the summary.
- **Frontier query**: list the map's open children (`gh issue list --state open`, scoped to the map's sub-issues / task list), drop any with an open blocker (`issue_dependencies_summary.blocked_by > 0`, or an open issue in the `Blocked by` line) or an assignee; first in map order wins.

  **Always pass `--paginate` when reading the sub-issues endpoint.** It returns **30 per page**, and Fijera's map passed 30 children during [#32](https://github.com/aseeber/Fijera/issues/32), so a bare `gh api repos/.../issues/1/sub_issues` now silently omits the newest tickets — which are exactly the ones a session has just raised and is least likely to notice missing. It fails as a *quiet* omission, not an error: the ticket looks unwired, and re-adding it returns a 422 whose message (`Sub issue may only have one parent`) reads as though something is genuinely wrong. Verify with a count, not a glance: `gh api --paginate repos/aseeber/Fijera/issues/1/sub_issues --jq '.[].number' | wc -l`.
- **Splicing the map body: read it with an explicit UTF-8 decode, and check what you read before you edit it.** The map body is the one artifact here that is repeatedly **read, modified and written back**, and that is the whole of why it is the only one that has ever been corrupted. Measured on 2026-08-19 while resolving [#163](https://github.com/aseeber/Fijera/issues/163): of 702 tracked files, 185 issue bodies and 264 comments, **exactly one surface carried double-encoded text — this map's body** — because everything else is written once from a `--body-file` and never read back. A write-once artifact cannot acquire this defect; a read-modify-write one accumulates it. **CORRECTED BY [#172](https://github.com/aseeber/Fijera/issues/172), and it is the missing half rather than a contradiction: a write-once artifact cannot *acquire* this defect and it can INHERIT one.** That ticket swept all 645 tracked files that decode as UTF-8 and found **4 sites over 2 files**: `tools/empty_cells.py`'s `Cache Sample Images ` ruling, twice, and the two rows `--write` copies from it into `docs/wayfinder/empty-cells.tsv`. One shape, the em dash's, repaired through the counted table below with the ASCII skeleton and the non-ASCII run count asserted either side. `empty-cells.tsv` is written once and never read back, which is the property this sentence says makes a file safe — the damage was in the Python that authors it. So the sweep is over **every** tracked file rather than over the read-modify-write ones, it is about twenty lines, and `docs/wayfinder/the-window-census.md` §9 has it.

  The damage is a UTF-8 byte sequence decoded as windows-1252 and re-encoded, so `—` (E2 80 94) becomes the three characters `U+00E2 U+20AC U+201D`. It had reached **210 damaged sites over 9 distinct sequences** — 190 repaired in a first pass and a 20-site residue in a second — and the two together account for **every** damaged codepoint in the pre-repair snapshot with nothing unexplained, so the body is provably clean rather than clean as far as one sweep could see. The leading site was a double-encoded BOM sitting in front of `## Destination`, so GitHub was rendering the map's first heading as a paragraph — 4 of its 5 `<h2>` elements, measured off `body_html`, and 5 of 5 after.

  **Those three characters are named by codepoint and not spelled here on purpose**, and so is every other damaged form below: a document about a defect must not contain the defect, or it plants in the tree the exact thing it warns about and becomes a false positive for anything that ever sweeps for it. Same rule as `docs/wayfinder/the-numbers-and-their-readers.md`, which declines to spell the dangling caution ordinals for the same reason.

  Four rules follow, and the first is the one that matters:

  - **Capture `gh` output with `encoding="utf-8"`.** `subprocess.run(..., text=True)` uses the box's default (cp1252) and *is* the bug. Write the new body with the Write tool or `io.open(..., encoding="utf-8", newline="\n")` and pass it with `--body-file`.
  - **Before editing a body you fetched, assert it is clean.** The test needs no table: take each run of non-ASCII characters, `encode("cp1252")` then `decode("utf-8")`, and if **both succeed** the run is damage and the result is the original. A genuine character almost never survives that round trip — `—` alone encodes to the single byte 0x97, which is not valid UTF-8 — so the round trip is its own discriminator. Refuse to edit rather than write the damage forward.
  - **But the round trip is a *detector*, not a safe bulk rewriter, and this is the one place it bites.** Two *genuine* adjacent non-ASCII characters can encode to a valid UTF-8 pair and be collapsed into one wrong character: `U+00D7 U+00B7` (a multiplication sign beside a middle dot, both of which this map already uses) becomes the single Hebrew codepoint U+05F7, and the run `caf` + `U+00E9 U+2014 U+00A7` (spelled by codepoint for the reason above — it collapsed the first draft of this very sentence, which is the rule demonstrating itself) loses two characters outright. So **repair through a counted substitution table**: name every sequence and its expected count, and refuse to publish on an unexpected substitution, a count that does not match, the ASCII-only skeleton changing, or a result that is not a fixed point. #163's repair was gated that way and the gate was exercised in five failure directions, including this one. The published body is not exposed today — all four of its multiplication signs are followed by ASCII — but it is one edit away.
  - **Never judge encoding from printed output.** This console renders every one of these as `U+FFFD`. Print codepoints (`f"U+{ord(c):04X}"`) and `unicodedata.name`, and verify a repair by arithmetic: the ASCII-only skeleton must be byte-identical, the number of non-ASCII runs must not change, and the repair must be a fixed point.

  One kind of damage is **unrecoverable**, so it is worth knowing you have not got it: windows-1252 leaves 0x81, 0x8D, 0x8F, 0x90 and 0x9D undefined, so a character whose UTF-8 contains one of them — `”` (U+201D) is E2 80 9D — comes back as `U+FFFD` or a C1 control with the original gone. Zero of either is the all-clear.
- **Claim**: `gh issue edit <n> --add-assignee @me` — the session's first write.
- **Resolve**: `gh issue comment <n> --body "<answer>"`, then `gh issue close <n>`, then append a context pointer (gist + link) to `docs/map/decisions.md`, in the same branch as the work — never to the map's body, whose ceiling is why the index is a file.

The `wayfinder:*` labels are **not** pre-created — `/wayfinder` creates each one on first use (`gh label create wayfinder:map` etc.).
