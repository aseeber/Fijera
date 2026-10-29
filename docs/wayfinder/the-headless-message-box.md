# The headless message box — #509

`IJ.showMessage` is built. Six rows left the mechanism queue and no dialog was drawn, because
ij1's own method has an arm for a JVM with no application and a headless PyFiji is that JVM.

Raised as *"A modal message box: `IJ.showMessage` still shows under a macro, so four reference
cells were recorded with a box on screen"*
([#509](https://github.com/aseeber/PyFiji/issues/509)). The title is right about ij1 and the
inference the queue had drawn from it was wrong, which is §1.

---

## 1. The finding, in one statement

`ij/IJ.java:804-818`:

```java
public static void showMessage(String title, String msg) {
    if (ij!=null) {
        if (msg!=null && (msg.startsWith("<html>")||msg.startsWith("<HTML>"))) {
            HTMLDialog hd = new HTMLDialog(title, msg);
            if (isMacro() && hd.escapePressed())
                throw new RuntimeException(Macro.MACRO_CANCELED);
        } else {
            MessageDialog md = new MessageDialog(ij, title, msg);
            if (isMacro() && md.escapePressed())
                throw new RuntimeException(Macro.MACRO_CANCELED);
        }
        IJ.wait(25); // fix GenericDialog non-editable text field
    } else
        System.out.println(msg);
}
```

The javadoc three lines above it (`:803`) says so in as many words: *"Writes to the Java
console if ImageJ is not present."*

**Thirteen** `IJ.showMessage` call sites across **seven** modules had been refusing on this
method, and every one of their sentences was a version of the same clause — `ij.gui.MessageDialog` *"is a raw modal
`java.awt.Dialog` and genuinely has no stand-in here"*. **That clause is still true, and it
is about a class.** `IJ.showMessage` is a method, and the method has an arm the constructor
cannot have.

So `ij.show_message` is transcribed: `_has_application()` false → `print(msg)`, which is
`:817`; `_has_application()` true → a raise naming `ij.gui.MessageDialog` and
`ij.gui.HTMLDialog`, the two classes that really are absent. The refusal moved from thirteen
call sites to the one statement that would build the dialog.

**`ij!=null` is read here the way #493 ruled it must be read — per site, by what the conjunct
is asking.** `:810` passes `ij` as the dialog's **parent `Frame`**, so the question is *"is
there an application to hang a modal window off"*: `get_text_panel`'s reading, not
`get_image:1810`'s literal null. `_has_application()` is that seam (`ij.py`), and this is its
fourth caller and the first where the expression cannot be read as doing nothing the
`textPanel==null` conjunct beside it already does.

---

## 2. What the queue thought, and for how long

| ticket | what it filed | what was true |
|---|---|---|
| #147 | `About This Submenu...` → *a modal message box for `IJ.showMessage`* | the class was absent; the method was not |
| #167 | ruled `showMessageWithCancel` is a `GenericDialog` and **is not** `MessageDialog` | correct, and it is the ruling the others quoted past |
| #194 | declined to split the vocabulary entry: *"the queue is a queue of rows and `MECHANISM_GAPS` holds one row"* | correct arithmetic, and it came back true |
| #290 | `Select Next Lane` → the box; `Plot Lanes`, `Re-plot Lanes`, `Label Peaks` → `ij.gui.ProfilePlot` | the split was right and its arithmetic was not — §5 |
| #336 | `Insert...` → the box, *"the split is one line of ij1"* | it was one line, and not the line named |
| #334 | `Open Next` → the box, through `ij.gui.YesNoCancelDialog` | correct, and it is the one row left — until [#620](https://github.com/aseeber/PyFiji/issues/620) built the class and the entry retired |

Three separate tickets each read `ij.py`'s ruling about `ij.gui.MessageDialog` as a ruling
about `IJ.showMessage`, and `lut_editor.py` did it by quoting `contrast_enhancer.py`, which
had quoted `ij.py`. One misreading reached three raise sites through two hops.

---

## 3. The thirteen sites, and the two in the same files that are not paid

| module | ij1 sites paid | what it is now |
|---|---|---|
| `simple_commands` | `:131` (`about`), `:195` (`missing`) | both call `ij.show_message` |
| `stack_inserter` | `:19`, `:23`, `:53`, `:57` | `_notice(line)` plus ij1's four `return`s |
| `gel_analyzer` | `:469`, reached from `:95`, `:110`, `:125`, `:224` | `show` calls `ij.show_message`; all four callers take their returns |
| `lut_editor` | `:22`, `:27`, `:37` | three notices and three returns |
| `macro_installer` | `:392` | a notice and `return None` |
| `xy_reader` | `:24` | a notice and a return |
| `contrast_enhancer` | `:254` | a notice and a return |

**Thirteen is derived, and the first figure written here was eleven.** Those seven files hold
**fifteen** `IJ.showMessage` call sites in ij1 and two are not paid, named rather than netted:

* **`GelAnalyzer.java:534`**, inside `PlotsCanvas` — package-private at `:507`, assigned only
  by `plotLanes`, so nothing in this port can construct the object the call is a member of.
* **`MacroInstaller.java:189`**, guarded on `shortcutsInUse != null` — a string `:373-380`
  accumulates when a shortcut loses to an existing entry, which `macro_installer.py:628`
  **returns** on without collecting. Still a named absence, and the box was never its reason;
  `macros-rows.md` had filed it beside `:392` for eight tickets because they shared a call.

The thirteen reach the method through **ten** statements, because `stack_inserter._notice`
and `gel_analyzer.show` each serve several arms.

The count matters more than it looks. `simple_commands.py:137` records
[#289](https://github.com/aseeber/PyFiji/issues/289) finding *"each of the eleven sites"* in
that very file where the tree held fifteen, and listing it as one of four defects that went
past four different blind spots — *a count in a shape `prose_pins` does not read*. This
section's first draft said eleven for the same reason: it was a sum of what the author
remembered touching rather than a count of what the tree holds.

**`lut_applier`'s display-range gate is a fourteenth site and was never `showMessage` at
all**: its refusal said *"PyFiji has no modal message box"* over an `IJ.error` call the port
has had since #92. It was found by the sweep for stale `showMessage` prose rather than by
anything looking at that arm — a refusal citing a mechanism it does not use is invisible to
every instrument here, and it is the one defect in this set no tool could have reported.

---

## 4. The four `dlg=` terms the ticket said to read first

The ticket's instruction was *"Read each cell's `dlg=` term before deciding what the port must
do."* The four terms, from `docs/wayfinder/command-effects.tsv`:

| row | line | outcome | `dlg=` | ms |
|---|---|---|---|---|
| `Open Next` | 10 | OK | `YesNoCancelDialog[(Fiji Is Just) ImageJ]` | 131 / 204 |
| `Insert...` | 199 | OK | `MessageDialog[Stack Inserter]` | 149 / 158 |
| `Select Next Lane` | 360 | **TIMED OUT** | `-` | 305031 / 305046 |
| `About This Submenu...` | 424 | OK | `-` | 2164 / 1320 |

They disagree four ways over one mechanism, and **three of the four disagreements are
properties of the instrument rather than of ij1**. `tools/command_effects.js:855-866` says so
by row number:

> the corpus's row 340 is the LAST row that records a `dlg=` sighting in all five full-walk
> readings of this table, `Select Next Lane` (357) then times out, `Plot Lanes` (360) takes
> 73 s and 99.5 s, and `About This Submenu...` (421) reads `-` where two 19-row smoke runs
> record its box four times out of four.

So:

* **`About This Submenu...`'s `-` is not evidence of no dialog.** The sweep's dismisser thread
  was dead by row 421; two smoke runs saw the box four times out of four. The 2164 ms and
  1320 ms are what a box going up and being hidden by a dying dismisser costs.
* **`Select Next Lane`'s 305 seconds is ij1 waiting on a human**, not ij1 hanging.
  `gel_analyzer.py` had read that cell as *"the one row where the box outlived the
  instrument"* and drew the right inference from it; what the cell cannot do is grade a port.
* **`Insert...`'s term is real** and the port does not produce it. `dlg` is not a state key —
  `command_effects.js:1799` lists it among three `EXTRA_KEYS` beside `threw` and `stopped`,
  and `dialogsSeen()` (`:2364`) reads the reference JVM's own window registry. A headless ij1
  would record nothing there either, because `:816` builds no dialog. The row reproduces every
  watched key of its cell; the one term it cannot produce is the term that says a frame was
  present.
* **`Open Next`'s term is real and so is its mechanism.** §6.

**The port must not learn to answer `dlg=`.** It is the first entry on
`tests/test_gel_analyzer.py`'s *unanswerable* list whose key the serialiser should never be
taught: a `dlg=` term from a headless PyFiji would report a window ij1 would not have opened
either.

---

## 5. #290's split was right and its arithmetic was wrong

`gel_analyzer`'s module docstring, written for #290, opens with this:

> **Four of the seven rows never reach any of it.** `plotLanes` is entered only with
> `nLanes > 0` … So from the state `docs/wayfinder/command-effects.tsv` recorded … `plot`,
> `replot`, `label` and `next` all fall into a guard whose whole body is `show(msg)`.

Its `MENU_GAPS`, forty lines later in the same file, filed `Select Next Lane` under the
message box and the other three under `ij.gui.ProfilePlot`.

Both statements stood for ten tickets and **nothing in the tree could compare them**. Paying
the box settled it: all four rows reach `show` before they reach anything that wants a plot,
so all four run. `ij.gui.ProfilePlot` goes 5 labels → 2, and `gel_analyzer.MENU_GAPS` is
deleted.

The three `ProfilePlot` sentences were not *wrong* — `Plot Lanes` does draw a per-lane
profile, and the arm that does it is still refused by name. They were filed against the
**class** where the queue counts **rows**, which is the distinction ADR 0018 §2 exists for and
the one a reader of a class from the top will always get wrong.

`gel_analyzer` is now `silent_arms.ROW_EXPOSURE`'s sharpest entry: seven labels on a module
whose `MENU_GAPS` is empty and whose `run` still raises five times, every raise behind a
`plotsCanvas` or a `saveNLanes` only `plotLanes` writes.

---

## 6. `Open Next` stays, and the queue does not split

> **`Open Next` LEFT AT [#620](https://github.com/aseeber/PyFiji/issues/620), 2026-10-29,
> and the entry retired with it.** Everything below held for the 111 tickets it covered.
> Two of its three bullets are now readings with an outcome. The first — *no site moves* —
> was true and is the one that aged badly: the **three** nodes it counted included
> `("ij.IJ", "showMessageWithCancel")`, which #167 had already ruled is a `GenericDialog`
> two sections up this very page, so the entry's reach was inflated for 286 tickets by a
> site contradicted in writing in the same document. The second bullet is the sharpest
> confirmation available: all three `DERIVES` citations really did pin through that node,
> which is why `Reset... ` is now re-pointed off `--witness` and the other two are deleted.
> `the-message-box.md` §10 has the whole reading.

`ij.gui.YesNoCancelDialog`'s constructor is unconditional at `NextImageOpener.java:92`, takes
`imp0.getWindow()` rather than the application as its parent, and has **no `ij==null` arm**.
There is no answer to print: the three buttons are the return value.

So the entry keeps its name and its one row. The alternative — renaming it
`ij.gui.YesNoCancelDialog` now that it names one class — was rejected:

* `mechanism_reach.SITES["a modal message box"]` already lists
  `("ij.gui.YesNoCancelDialog", "<init>")` as one of its three nodes, so no site moves;
* `mechanism_reach.DERIVES` pins three labels — `Reset... `, `Remove Shortcut...`,
  `Stack to Images` — through `IJ.showMessageWithCancel`, which is **built** and is not
  `YesNoCancelDialog`. A rename orphans all three citations and its `--check` clause;
* `the-message-box.md` §8 declined the split in #194 on the arithmetic that *"the queue is a
  queue of rows and `MECHANISM_GAPS` holds one row under that name"*. Three labels landing
  made that true again. The reason to split expired by being paid rather than by being argued.

`MECHANISM_NAMES` is unmoved at 47, and `docs/wayfinder/mechanism-reach.tsv` is **byte for
byte identical** after `--write`: this landing changed which *port* rows reach the sites, and
the calibration is a walk over ij1's call graph, which did not move.

---

## 7. What a headless run loses

`:817` is `System.out.println(msg)` — the **caption is dropped**. Every title is therefore
named as a constant in the module that passes it, because that is now the only place it is
readable:

`simple_commands.ABOUT_PLUGINS_TITLE` (`"About Plugins" Submenu`, ij1's own escaped quotes),
`simple_commands.PATH_RANDOMIZATION_TITLE`, `stack_inserter.MESSAGE_TITLE`,
`gel_analyzer.NOTICE_TITLE`, `lut_editor.TITLE`, `macro_installer.MESSAGE_TITLE` (which is
**not** its `DIALOG_TITLE` — the `OpenDialog` two lines up is captioned `Install Macros` and
the box is captioned `Macro Installer`), `xy_reader.MESSAGE_TITLE`,
`contrast_enhancer.MESSAGE_TITLE`.

Transcribed rather than improved. A port that printed `"Stack Inserter: The source and
destination must be different."` would be writing a line ij1 never writes.

The macro fork is also not reached: `:808-809` and `:812-813` turn an *Escape press* into
`Macro.MACRO_CANCELED`, and `:816`'s `IJ.wait(25)` runs after the box closes — all three are
inside the `ij!=null` arm. Named in `show_message`'s docstring rather than written, because a
transcription of an unreachable statement is a claim no test can tell from its absence.

**What a headless run gains is the thing that made the landing worth doing**: each arm now
emits a *different line*. When four arms raised one sentence, which of them a row reached was
a claim nothing could check; `tests/test_stacks_tools_rows.py` now drives all four and grades
them against ij1's own strings.

---

## 8. The numbers

Read off the tools, not off this list.

| figure | was | now | where |
|---|---|---|---|
| mechanism queue | 104 | **98** | `command_survey --pane mechanism` |
| `a modal message box` | 4 labels | **1** (`Open Next`) | same |
| `ij.gui.ProfilePlot` | 5 labels | **2** | same |
| `MECHANISM_NAMES` | 47 | 47 | `command_survey.py` |
| `mechanism-reach.tsv` | — | byte-identical | `mechanism_reach --write` |
| `MODULES` | 262 | 262 | `port_barrier.py` |
| `REFUSING_DEFS` | 295 | **292** | same |
| `WHOLE_BODY_REFUSALS` | 97 | **94** | same |
| `ROW_EXPOSURE` | 153 | **158** | `silent_arms.py` |
| `claim_audit` residue | 71 | **70** | `claim_audit --check` |
| `claim_audit` ceiling | 62 | 62 | `claim_audit.TRIAGE_CEILING` |

**Thirteen sites paid and the two refusal pins moved by 3 and 3**, which is the blind spot
`port_barrier`'s #327 ledger entry predicted, measured from the paying side for the first
time: five sites declined by *calling* a helper rather than raising, and three sat in `def`s
that kept other raises. The entry at `port_barrier.py` has the arithmetic.

**`ROW_EXPOSURE` rose by 5 against a queue that fell by 6**, and the missing one is the whole
reading: `stack_inserter`'s only named absence was the sentence the refusal was built out of,
so the module left the corpus and took its row's exposure with it. A module whose last absence
goes with the ticket costs this bound nothing; `simple_commands` (24 rows) and `gel_analyzer`
(7) always cost +1 per row, however completely the row was paid.

---

## 9. What this did not do

* **No Fiji launch, no `jjs`, no reference taken.** Every figure is derived from committed
  assets or from `build/ij1src`.
* **`ij.gui.MessageDialog` and `ij.gui.HTMLDialog` are still unbuilt**, and the one row that
  needs a dialog — `Open Next` — still refuses.
* **No reference cell was re-measured**, and none needed to be: the six rows that landed
  reproduce their committed cells' state columns on both specimens.
* **`Select Next Lane`'s `TIMED OUT` cell is not reproduced and is not claimed to be.** It is
  a measurement of a dead dismisser. Its row is graded on the two state columns instead, and
  `BUILT_LABELS` carries the reason.
