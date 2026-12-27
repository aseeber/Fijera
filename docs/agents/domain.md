# Domain Docs

How the engineering skills should consume Fijera's (formerly PyFiji's) domain documentation when exploring the codebase.

This repo is **single-context**: one glossary and cautions file (`CONTEXT.md`) plus one ADR directory (`docs/adr/`), both at the root.

## Before exploring, read these

- **`CONTEXT.md`** at the repo root — split into two parts: **Part I (Domain Glossary)** at the top (search or read the top section for project terms) and **Part II (158 Historical Engineering Cautions Archive)** below it (preserved verbatim for `tools/caution_numbers.py` and `tools/bullet_citations.py`).
- **`docs/adr/`** — read ADRs that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## File structure

```
/
├── CONTEXT.md
├── docs/adr/
│   ├── 0001-gui-toolkit.md
│   └── 0002-imagej-bridge-vs-rewrite.md
└── src/
```

If Fijera (formerly PyFiji) later splits into subsystems with genuinely divergent vocabularies, this becomes a multi-context repo: add `CONTEXT-MAP.md` at the root pointing at one `CONTEXT.md` per context, keep system-wide decisions in `docs/adr/`, and add context-scoped `src/<context>/docs/adr/` directories. Don't do this pre-emptively — the presence of `CONTEXT-MAP.md` is what switches the skills into multi-context mode.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal — either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders) — but worth reopening because…_
