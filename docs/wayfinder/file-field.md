# One token of difference, and a state asymmetry nothing on screen shows

[#103](https://github.com/aseeber/PyFiji/issues/103). `GenericDialog.addFileField` — both
overloads and the `"file"` arm of `BrowseButtonListener` — the field kind
smFRETanalyzer's four `File` parameters need. It was billed as the cheap one and it is:
three of the four pieces already existed. What it was *not* is a copy of the field beside
it, and the two differences are the whole ticket.

Reference: `tools/file_field_reference.js`, driving real `ij.gui.GenericDialog`s under the
bundled JRE's `jjs` with the ij jar on the classpath — **no Fiji, nothing shown,
`IJ_Prefs.txt` never opened**. `docs/wayfinder/file-field-reference.tsv` (94 scalar rows),
`-widgets.tsv` (67 components) and `-env.tsv`. `tools/file_field_survey.py --compare` and
`tests/test_file_field.py` both diff against it: **134 rows compared, all agreeing.**

## 1. Two methods, four lines each, and one token between them

`addFileField(label, path, columns)` (`:367-385`) and `addDirectoryField(label, path,
columns)` (`:328-353`) are character-for-character identical except:

| | `addDirectoryField` | `addFileField` |
| --- | --- | --- |
| `IJ.addSeparator` on the path | **yes**, `:335` | no |
| `BrowseButtonListener`'s mode | `"dir"`, `:343` | `"file"`, `:375` |

Everything else — the `[25, 60]` column clamp on the one-argument overload, the
`addStringField` call, the headless early return, the `TrimmedButton("Browse", …)`, the
`Panel(FlowLayout(LEFT,0,0))`, the constraints copied off the field, the `saveLabel` on the
panel — is shared. So PyFiji has **one** clamp (`_browse_columns`) and **one** reparent
(`_reparent_into_browse_panel`), and each public method is four lines in which the
difference is visible. A second transcription of the clamp would have been two places to keep a measured
number in, and `docs/wayfinder/file-field-reference.tsv`'s `clamp` group is what says they
agree: nineteen paths through both doors, `columns` equal on all nineteen.

## 2. The separator asymmetry, swept rather than sampled

`text` differs on **fifteen** of those nineteen paths. The four it does not are `null`,
`""`, and the two already ending in a separator — which is `IJ.addSeparator`'s own guard
(`IJ.java:1916-1918`) rather than a coincidence:

| path | file field shows | directory field shows |
| --- | --- | --- |
| `null` | *(empty)* | *(empty)* |
| `""` | *(empty)* | *(empty)* |
| `C:\a\b.tif` | `C:\a\b.tif` | `C:\a\b.tif\` |
| `C:/a/b.tif` | `C:/a/b.tif` | `C:/a/b.tif/` |
| `C:\a\b\` | `C:\a\b\` | `C:\a\b\` |
| `relative.tif` | `relative.tif` | `relative.tif/` |

Note the third and fourth rows: a **directory** field appends `File.separator` when the
path already contains one and `/` otherwise, so the same folder spelled two ways comes back
two ways. And note that a directory field will happily append a separator to something
ending in `.tif` — it does not look at the filesystem.

The clamp belongs to the **overload that derives a width**, not to the method:
`addFileField(label, path, 100)` really does make a hundred-column field, because `:367`
goes straight to `addStringField`. Both ends of the clamp are in the sweep, 24/25 and
60/61, because a clamp measured only in the middle is a clamp nobody checked.

## 3. What `mode` actually decides, which is not only which window appears

Reading `:2038-2053` as "folders here, files there" loses both of the things that separate
the arms, and both are observable in PyFiji.

**The seed.** The `dir` arm reads the field's text and pushes it into
`OpenDialog.defaultDirectory` before choosing, then puts the old value back
(`:2039-2046`). The `file` arm passes a **null** path to `OpenDialog` (`:2048`), so the
chooser opens at `getDefaultDirectory()` and the field's contents are never consulted. A
file field pointing at `D:/runs/spots.json` therefore opens wherever the *application* last
was.

**The statics.** The `dir` arm's bracket means nothing is left moved. The `file` arm has no
bracket, and three writes happen on the way through:

| | after a folder browse | after a file browse |
| --- | --- | --- |
| `OpenDialog.defaultDirectory` | unchanged | the chosen directory (`OpenDialog.java:53-54`) |
| `OpenDialog.lastDir` | unchanged | the chosen directory — **and `null` after a cancel** (`:205`) |
| `OpenDialog.lastName` | unchanged | the chosen name, only when non-null (`:211-214`) |

So one browse for a file moves where `File ▸ Open...` will next point, and one browse for a
folder deliberately does not. That is why the file arm is built out of the already-existing
`ij1/open_dialog.OpenDialog` rather than calling `QFileDialog.getOpenFileName` directly: the
writes *are* the transcription, and a shortcut through Qt would have reproduced the window
and none of the state. `tests/test_generic_dialog_qt.py` asserts the pair, because either
arm alone reads like an accident.

**And this arm lands on better fidelity than the field beside it.** `_browse`'s directory
arm carries a declared divergence — ij1's folder chooser is Swing's `JFileChooser` in
`DIRECTORIES_ONLY` under `setSystemLookAndFeel` (`DirectoryChooser.java:36-64`), so PyFiji
shows Qt's dialog against Swing's with neither being the platform's.
[#561](https://github.com/aseeber/PyFiji/issues/561) built `ij.io.DirectoryChooser` and
**inherited that divergence rather than closing it**: `ui/directory_chooser.py` is where it
is argued, and this paragraph is the earliest statement of it in the tree. The file arm has no
such gap: both toolkits hand off to the shell's own `#32770`, which is
[#61](https://github.com/aseeber/PyFiji/issues/61)'s whole fidelity result and the reason
`ui/open_dialog.py` is fourteen lines. That reasoning is reused rather than re-derived.

## 4. The geometry was already measured, and that is the point

`addFileField` adds **no peer kind**: a `TextField`, a `Button` and a `Panel`, all three of
which `addDirectoryField` already reaches, at the same widths. So nothing in
`ij1/generic_dialog.py`'s peer table moved and no new advance had to be swept. The
`-widgets.tsv` cases exist to check the *arrangement*, and one of them earns its keep on
its own: `mixed` puts a file row among a numeric field, a plain string field, a choice, a
checkbox and a directory field, because every `add*` keys its first-of-kind insets off its
**own** vector — and a file field is a *string* field for that purpose, so it primes the
string rule for whatever follows it and nothing else. Four rules crossing one row, and the
reference agrees on all of them.

## 5. `plugin-dialog.md`'s 782 px becomes 413, and not one pixel of height

The [#82](https://github.com/aseeber/PyFiji/issues/82) prototype had no `add_file_field`, so
it fell back to `add_string_field(label, "", 40)` for smFRET Spot Finder's two `File`
parameters and measured **782x449**. With the real method:

|  | prototype (string-field fallback) | with `add_file_field` |
| --- | --- | --- |
| cells | 27 | **31** |
| client, button-less | — | **377x352** (AWT's own) |
| frame with the button row | 782x449 | **413x449** |

369 px narrower and **exactly as tall** — because a file row *is* a string row's height, and
those two rows were already string rows. The prototype predicted both fields would narrow
and two buttons would appear; it did not predict that the height would not move, and that
is the part worth writing down. The client half is a `frame` reference row; the button panel
that turns 411 into 449 is [#36](https://github.com/aseeber/PyFiji/issues/36)'s, measured as
shown on another dialog.

**What the reference cannot see.** ij1 adds OK/Cancel/Help inside `showDialog`
(`:1515-1553`), which also puts the window on screen — so every `frame` row here is a
packed, button-less dialog. Deliberate: replicating `showDialog`'s panel in the probe would
have measured the probe, which is `docs/agents/measuring.md`'s own warning about
transcribing `add*` calls into a script.

## 6. Two things this found in code that was already there

**A null default was reaching the field as `None`, and a test had frozen it.**
`addFileField(label, null)` is not a curiosity — a SciJava `File` parameter has no default,
so `null` is the spelling all four of smFRETanalyzer's ports pass. ij1 hands it to
`new TextField(null, columns)`, and `java.awt.TextComponent`'s constructor stores `""`;
`defaultStrings` keeps the `null` (`:305`). PyFiji's `Cell` is both of those things at once,
so it has to hold `""` while the stored default holds `None` — measured, `macro` rows `m5`
and `m6`, both `""`.

It was `None` in both. That is a pre-existing divergence in **`add_directory_field`**, found
only by building the other door, and it would have reached `QLineEdit(None, parent)` and
thrown inside Qt. What made it durable is that
`tests/test_folder_opener.py::test_under_a_macro_the_preference_is_not_read_at_all`
asserted `dialog.string_field[0].text is None`. Its claim was *"not the remembered
preference"* — which `""` satisfies perfectly — but the assertion it wrote pinned the
identity, so correcting the value turned a test red and read as a regression.
`CONTEXT.md`'s sixty-eighth caution.

**The `Browse` title rule was in `ui/`.** `browse_title` (`:2032-2037`) is four lines of ij1
that need no toolkit, and `ij1/generic_dialog.py`'s own split — the rules here, the widgets
there — was the one thing `ui/generic_dialog._browse` was not keeping. Moved, and now swept
with no window open, which is the point of the whole seam.

## 7. The macro path, where a file field is read rather than shown

Under macro options `showDialog` calls `dispose()` and shows nothing (`:1509-1512`), so
`getNextString` reads the options string by the field's saved label. Two things the `macro`
group measures:

* **Two labels are saved for one row, and only one is ever read.** `addStringField` saves
  the *field's* (`:310`) and `addFileField` then saves the *panel's* (`:384`), so
  `saveLabel`'s uniquifier fires and ij1's table comes back `path,path_0`. The `_0` is the
  panel's, because the field's was saved first — a transcription that reversed the order
  would put `path_0` on the field and make every macro silently take the default.
* **`Path=` does not answer a lookup of `path`.** `_save_label` lower-cases through
  `macro.trim_key` and `macro.get_value` searches for that key verbatim, so an options
  string written with the label's own capitalisation takes the default. ij1's `Recorder`
  writes lower-cased keys; PyFiji's option strings are hand-written, so PyFiji is where this
  bites. Already recorded for `getValue` in [`generic-dialog.md`](generic-dialog.md); a file
  field inherits it whole and reference row `m3` is the measurement.

One reference row is recorded and deliberately **not** compared: with no macro and no
Recorder ij1's label table is `null` (`:310`, `:383`) where PyFiji fills it always. That is
the declared divergence `_save_label`'s docstring already carries — a table built only under
`macro` would be empty exactly when a future `Recorder` arrives to need it — and
`tests/test_file_field.py` asserts that PyFiji really does diverge, rather than leaving it
as a gap in the diff.

## 8. Mutation pass: 32 mutants, 29 killed

Two survivors were real gaps and both were closed:

* **`title[:-1]` against `rstrip(":")`.** `"A:B:"` cannot tell them apart and `"A::"` can.
  One character between an assertion and a mutant that survived it.
* **`if name is not None` against `if name`.** `FileDialog.getFile()` is null or a real
  name, so ij1 cannot produce an empty one — but PyFiji's seam can: `run_open` hands back a
  joined path and `split_picked` cuts at the last separator, so a pick ending in one gives
  `name == ""` and `directory + name == directory`. The faithful reading writes that
  directory into the field. Pinned.

Three survive and cannot be killed, with proofs rather than apologies:

* **`FlowLayout` at `LEFT` against `CENTER`.** AWT centres by adding half the leftover, and
  at a panel's own *preferred* width the leftover is zero — the coincidence
  `flow_layout_positions`' docstring already records, seen from the mutation side.
* **`else if` against `if` on the colon strip.** The two fallbacks are `"a Folder"` and
  `"a File"`; neither ends in a colon, so a plain `if` strips nothing from either and every
  input gives the same answer. The `else` is ij1's shape and nothing can observe it — which
  is a **correction** to `browse_title`'s first docstring, which claimed the collapse would
  change an answer.
* **`getDirectory()` before `getFileName()`.** Both write a static and they write different
  slots; neither reads the other's. ij1's expression order, unobservable.

Each of the three is now named at its site, so a reader meets the coincidence rather than
mistaking it for coverage.

## 9. What is still absent

`addFileField` leaves `ij1/generic_dialog.py`'s absence list and the three that share its
sentence stay: `addButton`, `addImageChoice`, and the whole `PlugInFilter` preview
machinery. `tests/test_file_field.py` asserts both halves of that, because a method built
with its absence left standing is a fidelity lie in the one direction nothing else checks.

Also still absent, and unchanged by this ticket: the `isHeadless` early return before the
button (`:369-370`), which ADR 0002 puts out of reach; `IJ.getDir`'s Swing chooser on the
directory arm; and the `min` validation and author's-label gaps that
[`plugin-dialog.md`](plugin-dialog.md) lists beside this one. A port written today still
cannot express a `min`, but it no longer types its four paths by hand.
