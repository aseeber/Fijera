# Fiji workflow survey

> **This instrument was not used, and the ticket it belongs to is closed.** The two
> workflows PyFiji reproduces first were named directly as typical rather than observed,
> and the framing this survey assumed — that the chosen slice fixes the scope of the whole
> map — has been withdrawn. See [`first-milestones.md`](first-milestones.md) for what was
> decided and on what evidence.
>
> It is kept unfilled, not deleted: the reasoning below for why recording beats interviewing
> stands on its own, and a later milestone that genuinely needs the team's distribution of
> workflows — rather than one representative one — can pick it up as written.

Collection instrument for [Enumerate the team's Fiji workflows and choose the first slice](https://github.com/aseeber/PyFiji/issues/2).

One `## Workflow` block per workflow. Aim for **5–8 blocks** — enough to choose a first slice from, not a complete audit of the team. Stop when adding another workflow stops changing which one you'd pick.

## How to fill this in

1. Sit with the colleague. Open **`Plugins ▸ Macros ▸ Record…`** before they start.
2. Let them run the workflow start to finish **without narrating it**. Don't prompt, don't help, don't ask what they're doing.
3. Paste the Recorder contents into **Recording**, verbatim.
4. For every image opened: **`Ctrl+I`** (`Image ▸ Show Info…`), paste into **Inputs**.
5. Ask the two questions at the end of the block. Those are the only questions you ask.

Copy the block below once per workflow.

---

## Workflow: `<short name>`

**Owner:** `<who>`
**Frequency:** `<daily / weekly / per experiment / rarely>`
**Purpose in one line:** `<what question it answers>`

### Recording

Verbatim Recorder output. **Do not tidy it** — the parameter values are the contract, including the ones nobody ever changes.

```
<paste>
```

### Inputs

| Field | Value |
| --- | --- |
| Path or pattern | |
| Format / extension | |
| How it got there | `<microscope export / collaborator / archive>` |
| Typical size on disk | |

`Image ▸ Show Info…` dump:

```
<paste>
```

### Non-stock plugins

Any command in the recording that isn't in stock ImageJ1's menus.

| Command as recorded | Plugin / update site | Could the workflow survive without it? |
| --- | --- | --- |
| | | |

### Output

| Field | Value |
| --- | --- |
| What comes out | `<Results table / saved image / figure / number written down>` |
| Where it goes | |
| Results columns actually read | |
| Compared against past results? | `<yes / no>` — if yes, numeric fidelity becomes a **blocking** requirement |

### The two questions

**If I rebuilt this and got one thing subtly wrong, what would you spot first?**

> `<verbatim>`

**What about doing this in Fiji annoys you?**

> `<verbatim>`

---

## Choosing the slice

Once the blocks are filled, the slice is the workflow that:

1. **Spans the full pipeline** — open → process → measure → save. One that only opens an image and looks at it proves nothing about the backbone.
2. **Has the shortest recording.** Fewest distinct commands wins; every command is something to reimplement.
3. **Opens a format with a pure-Python reader.** Cross-check against [Map pure-Python image reading against the formats Bio-Formats covers](https://github.com/aseeber/PyFiji/issues/5) — a slice whose files can't be opened at all isn't a slice.
4. **Uses no non-stock plugins,** or at most one. Plugin reimplementation is its own project.
5. **Doesn't require numeric comparison against historical results,** if that's avoidable. Otherwise a fidelity nice-to-have becomes a hard constraint on every algorithm.

Record the choice **and the runners-up** in the ticket's resolution comment. The runners-up matter: they're the second and third slices, and they tell the map where it goes after this one.
