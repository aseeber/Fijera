# The drifting citation

The working for [#182](https://github.com/aseeber/PyFiji/issues/182). `tools/line_citations.py` is
the instrument, `tests/test_line_citations.py` the per-clause suite, and `CONTEXT.md`'s
hundred-and-twenty-eighth caution the ruling. Every figure here is `python tools/line_citations.py`
or `--shifts`; nothing below is retyped from a run that has since expired.

## 1. Why one class of claim about ij1 is checkable when the general one is not

[#152](https://github.com/aseeber/PyFiji/issues/152) is the general case and it is closed: a number
written in prose about ij1 has no oracle in this repository. Its own measurement is the argument —
the tightest honest rule it could state found **710 disagreements over 132 comment blocks, of which
2 were real** — so the rule is *"do not write a count next to a value that can be read"* and there
is no instrument.

This is the exception, and what makes it one is not that the claim is smaller:

```python
add_plug_in_item(file, "Close", 'ij.plugin.Commands("close")', VK_W, False)   # :131
```

The statement says **two things at once**, and the second decides the first: `Menus.java:131` either
contains `"Close"` or it does not. So the test for a checkable class of claim is whether the
evidence sits *inside* the claim, not how precise the claim looks.

## 2. The rule, and the four gates that are the actual work

The rule is one sentence. A citation is **checked** when its comment is a bare `# :NNN`, its
function's (else module's) docstring first paragraph names an `<Name>.java` the vendored tree holds,
its own lines pass a literal and call something, and some name it calls is a name ij1 calls too.
Then every literal that file writes anywhere must occur inside the cited range.

Each of the four gates removed a class of invented disagreement, and each was measured before it
was written:

| gate | what it stops | what it cost while missing |
| --- | --- | --- |
| **own lines** — a statement's extent minus every nested statement's | `if path is None:  # :223` spanning its whole body, so the body's literals read as the header's claim | dozens; the single largest source |
| **java's quotes and escapes** — `'_'` for a char, `"\\"` for one backslash, `"\""` for one quote | `name.replace("_", " ")  # :972` reading the line that does exactly that as silent | 5 over 4 files |
| **implicit concatenation is one literal, an f-string's pieces are none** | a long argument wrapped across two lines read as two half-literals ij1 never writes | 2, both `Help ▸` rows |
| **the anchor is the docstring's first paragraph** | a long docstring naming another file in prose thirty lines down | 1 — and in the *other* direction |

That last row is the one worth carrying. It did not remove a false positive; it **revealed a real
disagreement**. `url_opener.open_url_image` opens with a bare `` `:83-103` `` and names
`Opener.java` deep in its prose, so every citation in it was being checked against the wrong file
— where the wrong file's answers happened to read as agreement, and one genuine slip in a sibling
function was invisible. **Imprecision fails in both directions, and the direction that hides a
defect is the one you will not notice.**

A fifth defect of the same family is not a gate but a **double read**: the walk visits every
function, so a nested one's statements were read twice — once against its own anchor and once
against the enclosing function's, which is a different file whenever the two docstrings disagree.
`command_finder.command_paths`' inner `parse` is the case, and two anchors for one citation is two
verdicts.

Precision, end to end: the readings ran **307**, then **145**, then **102** as the gates went in,
and every one of the 102 was then judged by hand against the java. **Zero false positives
survived** -- 88 of them `Menus.addMenuBar`'s drift and 14 real slips in six other files.

## 3. What `Menus.addMenuBar` actually had: three slips, not eighty-eight

The ticket said *"55 of 58 citations name the wrong line"* and framed it as one mistake propagated.
Both halves needed correcting.

**The population is wider than 58.** The oracle checks 226 citations in `menus.py`, because
`get_menu("File>Open Samples", True)` and `Menu("Show Folder")` carry a label exactly as
`add_plug_in_item` does. 88 of them disagreed.

**The drift is three slips and it does not run to the end of the function.**

| region | shift | why |
| --- | --- | --- |
| the head, through `file.add(showFolderMenu)` | 0 | read directly; the three the ticket named are here |
| the `Show Folder` loop to `Calibrate...` | **one line late** | the loop's seven rows are `:122-128` and were cited `:123-129` |
| `Histogram` to `About ImageJ...` | **two lines late** | a second line goes missing at the `if (IJ.isMacOSX())` branch |
| `Lena`/`Bridge`, the error accumulation | 0 | read directly again, so the drift **recovers** |

That recovery is what rules out the other hypothesis. A vendored file of the wrong version shifts
*monotonically*; a head and a tail that both land with a drifting middle is somebody counting
forward from the previous comment. The vendored tree is 1.54p (`ImageJ.java`'s own `VERSION`), the
seven loose `.java` copies beside it are byte-identical to their counterparts in it, and the jar
Fiji runs carries no sources at all — so there is one oracle and this is it.

`Menus.addSubMenu` had a fourth run of its own, one line late from `new Menu` to `addPluginItem`,
and it is corrected in the same commit because half a file agreeing is worse than none of it.

**142 lines changed in `menus.py`, every one of them a citation** — 108 trailing citations derived
from the oracle, 24 in prose and in the two docstrings read by hand, 11 in `addSubMenu`. The
method's own extent was cited `95-283`: the signature is 96 and `return error;` is 283, so only the
start was wrong, and the file's own convention (`addSubMenu` is cited `467-489` with its brace at
490) says the end stands.

## 4. The residue, and why it is a debt rather than a partial pass

The oracle sees **13** disagreements in six other files, and every one is real:

| function | what it is |
| --- | --- |
| `folder_opener.show_dialog` | the dialog's rows read one line late |
| `macro_installer.install` | an off-by-one run through the `AutoRun` arms |
| `macro_installer.add_shortcut` | **not a slip**: its own docstring cites a declaration line that is not the declaration, so the whole function was read against another copy of the file |
| `executer.is_example` | `Editor.openExample` is at `:959`, cited `:1227-1232` |
| `generic_dialog.add_string_field` | a range one line short of the `replace` it names |
| `image_plus.crop_options` | the option parser reads two lines late |
| `opener.convert_gray_jpeg_to_8_bits` | cites the javadoc above the method |
| `url_opener.open_sample` | the mid-slice jump reads one line late |

None of those functions is *only* the citations the literal oracle can see. Ask the weaker
question — does the cited line hold a **call** the statement makes — and `--shifts` finds **50
functions and 113 citations** that land elsewhere, `menus.install_popup_menu` among them at three
citations the literal oracle cannot reach. So correcting the 13 would leave eight functions each
half-converted, and a reader could no longer tell which convention a comment follows.
`line_citations.DRIFT_DEBT` names each function and pins its count instead — red when it grows,
red when it falls — and [#217](https://github.com/aseeber/PyFiji/issues/217) is the residue.

## 5. The weaker oracle, and how to read it

`nearest_landing` asks for a call rather than a value. It is a **report and never a gate**: `get(`,
`add(` and `size(` are everywhere, so a lone citation can land on a coincidence forty lines away —
`menus.add_item {8: 3}` is exactly that. Read the per-function histogram:

* **a constant shift** over a function is a transcription taken against another copy of the file,
  and the shift is its size — `macro_installer.add_shortcut` reads `{-19: 1, -18: 1}`;
* **0, then 1, then 2** is counting forward — `folder_opener.show_dialog` reads
  `{-1: 19, 0: 12, 1: 1}`;
* **a single non-zero row** in a function of two citations is probably the coincidence.

The first of those three is a **diagnosis**, and §7 gives it the test it went four tickets without.

## 7. The alternate-copy reading has a test, and it does not always pass

[#230](https://github.com/aseeber/PyFiji/issues/230) asked whether *citations that agree with each
other and disagree with the tree by a constant* is a detectable pattern. It is, and detecting it
cost the diagnosis some of its territory.

**One copy of a file shifts a method's lines; it does not reorder the methods.** A block inserted
above pushes everything below it down and a block deleted pulls it up, but neither swaps two
methods round. So take the disagreements of one document against one class, sort them by the line
they *cite*, and ask whether the lines they really are at rise in the same order. Under any single
alternate copy they must, whatever the deltas do. An inversion is a citation no copy explains.

`python tools/range_citations.py --clusters` runs it. Over the 29 `METHOD` disagreements it finds
18 (document, class) clusters and **2 fail**:

| where | deltas, in cited order | verdict |
| --- | --- | --- |
| `menus.py` / `Menus` | +8, +8, +74, +75, −25 | order preserved — one copy remains possible |
| `calibration.py` / `Calibration` | −3, −4 | order preserved |
| `image_plus.py` / `ImagePlus` | −87, −1041, +44, +479, +127, +7 | **2 pairs out of order** |
| `image_plus.py` / `ImageProcessor` | +179, −1007 | **1 pair out of order** |

So the reading survives where it was first made — the `Menus` pairs #182 and
[#235](https://github.com/aseeber/PyFiji/issues/235) both quote are in the file's own order — and
it does not survive where it was later extended to. The `ImagePlus` citations are individually
wrong, and `range_citations.CITATION_DEBT` said "another copy of the file" of them until #230.

Two things follow for anyone reading a histogram in §5. The order test needs **two disagreements
against one class in one document**, and only 4 of those 18 clusters have them — the other 14 are
a single citation, so the test is silent over most of the population it is offered. And a constant
shift *passing* the test is not proof of an alternate copy: it is the absence of the one piece of
evidence that would have refuted it.

Every figure in this section moves with the tree and with `CITATION_DEBT`. Read them off
`--clusters`, which derives all of them, and not off this table.

## 6. One figure that had already gone stale, found by adding to it

`CLAUDE.md` and `docs/agents/testing-instruments.md` both said *"45 tools take `--check`"*. At the
commit before this one the tree held **46**. Nothing was red, because nothing in this repository
evaluates to 46 — the same asymmetry #152 measured, in the document that exists to record it. Both
sentences now name the census that partitions them (`check_clauses`' `CLAUSE_DEBT`, `INLINE_CHECK`
and `NO_TEST_MODULE`) and say what they said while the tree disagreed.
