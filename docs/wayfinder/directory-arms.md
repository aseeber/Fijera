# `IJ.getDirectory`'s fourteen arms, and the system properties under three of them

[#500](https://github.com/aseeber/PyFiji/issues/500). The mechanism ticket for
`IJ.getDirectory's unbuilt arms`, which gated **7 labels** when it was raised and gates none
now. No Fiji launch; every figure here is derived from `build/ij1src/ImageJ-1.54p/`, from the
committed references, or from this desktop with the paths substituted.

## 1. The ruling the ticket owed

> **A system property is answered when the runtime underneath PyFiji has a fact of the same
> kind, and is absent otherwise** — and *absent* is `None`, which is `System.getProperty`'s
> own answer for a name the JVM does not carry.

`ij1/system_properties.py` is where that lives, with each name's Python source and its
divergence. `ij1/java_properties.py` had already ruled the presentation half — *where ij1
names the JVM, PyFiji names the interpreter, key and value together* — and the two agree:
nothing fabricates a value on the way in either, so a caller cannot tell *PyFiji has not
built this* from *the JVM would not have had it either*. That is deliberate. At all three
call sites ij1's own code already handles the null, and a second sentinel would make every
reader branch on a distinction ij1 never draws.

**Three names, not eighteen.** #500 owns `IJ.getDirectory`; it does not own `JavaProperties`'
eighteen `show` keys, and a table that answered `os.name` because it is easy would be the
*arm taken for free* that `ij.get_directory`'s docstring has refused four times.

| name | source | the divergence, measured on this desktop 2026-10-01 |
|---|---|---|
| `user.home` | `os.path.expanduser("~")` | Java reads `USERPROFILE`; Python reads `USERPROFILE`, then `HOMEDRIVE`+`HOMEPATH`, then `HOME`. One rung's difference, and the first is set here. Both spell `<home>` with **no** trailing separator. |
| `java.io.tmpdir` | `tempfile.gettempdir()` | **The search orders genuinely differ** — Java's `GetTempPathW` is `TMP`, `TEMP`, `USERPROFILE`, the Windows directory; Python's is `TMPDIR`, `TEMP`, `TMP`, then candidates. `TMP` and `TEMP` hold the same string here, so they agree. Windows' `GetTempPath` returns a path **ending** in a backslash and `tempfile.gettempdir()` does not. |
| `user.dir` | `os.getcwd()`, per call | Java's is a snapshot at JVM start — there is no `chdir` in the language. `prefs.imagej_dir` already carried that divergence for the rung that reads it (`prefs.py:423`) and `tests/test_prefs.py` drives it with `monkeypatch.chdir`, so the live read is this tree's existing behaviour and is cited rather than changed. |

**The trailing-separator row is the one worth keeping.** `IJ.getDirectory`'s `:1911` runs
every arm through `addSeparator`, and this module's docstring has argued since #46 that
keeping that call on the `imagej` arm — where it is a provable no-op — *"puts the trailing
separator in this method's contract rather than in `Prefs.getImageJDir`'s"*. `java.io.tmpdir`
is where that stops being hypothetical: **Java and Python disagree about the property and
agree about the method's answer.** Six of the fourteen arms are bare paths that `:1911` is
load-bearing for.

## 2. The ten arms, and the two refusals that had gone false

| arm | ij1 | what it needed |
|---|---|---|
| `home` | `:1878-1879` | `user.home` |
| `downloads` | `:1880-1881` | `user.home` + separator + the folder name |
| `startup` | `:1882-1883` | `Prefs.getImageJDir` — the identical expression to `imagej` |
| `current` / `default` | `:1886-1887` | `OpenDialog.getDefaultDirectory`, built since #61 |
| `preferences` | `:1888-1889` | `Prefs.getPrefsDir` — a new function, see §3 |
| `temp` | `:1890-1892` | `java.io.tmpdir`, with the macOS override |
| `image` | `:1893-1899` | the current image's `FileInfo.directory` |
| `file` | `:1900-1901` | `OpenDialog.getLastDirectory`, built since #61 |
| `cwd` | `:1902-1903` | `user.dir` |

Two of the ten had stated reasons that were already false or went false inside the method,
which is the shape the *arm taken for free* rule exists to prevent:

* **`downloads`** needed *"user.home plus ij1's own folder name (IJ.java:1881)"*. Half of
  that was wrong — the folder name is the **operating system's**, hardcoded by ij1 rather
  than invented by it — and the other half stopped being missing the moment `home` was built
  four lines above it. **An arm cannot honestly refuse on a property its sibling just read.**
* **`cwd`** refused because it *"would return the same string as `imagej`"* and building it
  *"would bake PyFiji's accident in as ij1's rule"*. That was right while `user.dir` had no
  counterpart: the only way to write the arm was `prefs.imagej_dir()`, a different expression
  that happens to agree. With `system_properties.get_property("user.dir")` the arm is ij1's
  own statement, and **the agreement is ij1's too** — `Prefs.getImageJDir`'s rung 2 holds
  `user.dir` on any launch without `--ijpath`.

**ij1's folder literal at `:1881` is spelled in halves and that is not style.**
`tools/redaction_sweep.py` forbids the capitalised word in any tracked file — it is a folder on a teammate's machine as
often as it is an API constant, and the sweep's own `_DL` is spelled the same way. The
lowercase `downloads` of `IJ.getDir("downloads")` is explicitly *not* a hit. So
`ij.DOWNLOADS_FOLDER_NAME` is the one place ij1's literal appears in this repo.

**Two readings came out of the source while writing the arms, and neither is about an arm.**

* `IJ.addSeparator:1918` is `if (IJ.isWindows() && path.contains(File.separator))` and the
  port had dropped the first conjunct. It **cannot change the answer on either platform ij1
  runs on** — on Windows it is true, and on POSIX `File.separator` is `/` so the guard above
  has already returned — but `ij1/ij.py`'s `FILE_SEPARATOR` is `ntpath.sep` whatever the
  platform, so on a POSIX box the port went on asking ij1's *Windows* question. Restored.
* `addSeparator`'s `length()>0` guard lets `""` through, and **`FileInfo.directory` is `""`
  and not null** for an image whose reader left it unset. So `get_directory("image")` can
  answer `""`, `File("")` does not exist, and `simple_commands.show_directory` fails its
  `exists()` test rather than its null test. Which of ij1's error messages a row lands on is
  decided three lines apart.

## 3. `Prefs.getPrefsDir` is not `prefs.prefs_path`

`ij._UNBUILT_ARMS` had this exactly right and it is the only arm that needed a new function:
*"`prefs.prefs_path` answers a narrower question, the path to the file rather than to its
directory"*. The two contracts differ at the end as well as in the middle — `getPrefsDir`'s
third rung is an unconditional `user.home + File.separator + ".imagej"` with **no `exists()`
test at all** (`Prefs.java:430-438`), so ij1 always has a string to hand back, where
`prefs_path` answers `None` because its caller is `load`. `prefs.prefs_dir` is the new one,
and the two rungs they share are written twice rather than routed through each other,
because ij1 writes them twice inside one method.

## 4. What happened to the seven labels

| label | before | after |
|---|---|---|
| `Home` (File ▸ Show Folder) | refuses | **runs** |
| `temp` (File ▸ Show Folder) | refuses | **runs** |
| `Image` (File ▸ Show Folder) | refuses | **runs** |
| `Image Sequence... ` (File ▸ Save As) | refuses | **runs**, reproducing `command-effects.tsv:76` |
| `AVI...` (File ▸ Import) | refuses | → `ij.gui.MultiLineLabel` — `import-rows.md` §5a |
| `ImageJ Properties` | refuses | → `the JVM's own property table` — `utilities-rows.md` §3 |
| `Measure...` (Process ▸ Batch) | refuses | → `ij.io.DirectoryChooser` |

Queue **113 → 109**; `MECHANISM_NAMES` retires one and declares two.

**`File ▸ Show Folder` is the first submenu in the tree where both halves of a two-mechanism
queue have been paid.** #147 predicted that paying the launcher would free all seven rows;
#158 paid it and four were freed, because three were behind two mechanisms and a table keyed
by label counts a row once. That was written down as *a mechanism's rows-gated figure is an
upper bound*, and #500 is where the bound can be checked rather than reasoned about: it is an
upper bound **on one ticket** and an exact count over all of them. The three were not freed
late; they were freed by the second ticket, as predicted, 342 tickets later.

**`Measure...` was never on this mechanism at all.** `"Choose a Folder"` is not one of the
fourteen titles, so `BatchMeasure.run:12` has always been the `else` at `IJ.java:1904-1910`.
The re-filing moves no work and corrects a classification that was wrong from the day it was
made — #327's tightening arriving from the dispatch side rather than from the regex side: a
name over a *set* of mechanisms collects rows that are not in the set, and nothing notices
while the set is unpaid.

**`ij.io.DirectoryChooser` is named rather than built, and `QFileDialog.getExistingDirectory`
sitting in `ui/generic_dialog._browse` is the reason that needs saying.** Two reasons, both
about ownership rather than cost — **and
[#561](https://github.com/aseeber/PyFiji/issues/561) built it, discharging the second and
confirming the first.** The second reason's three pieces of state are all in
`ij1/directory_chooser.py`; the first is now a **declared divergence on two rows that run**
rather than a reason four rows do not, and `ui/directory_chooser.py` is where it is argued.
What the two reasons turned out to be, read backwards, is that the *state* was transcribable
and the *window* was not. The argument as it stood:

First, it is the one arm of `IJ.getDirectory` that is a
*dialog*, and `_browse`'s own docstring has the fidelity question standing open against it —
ij1's is Swing's `JFileChooser` under `Java2.setSystemLookAndFeel()`, *"a Java widget wearing
the Windows theme, not the shell's own folder picker"*, and nothing measured settles the
difference. That is a declared divergence on a Browse button today and would be this row's
whole recorded behaviour (`command-effects.tsv:341` is `threw=…Macro canceled;
dlg=JDialog[Choose a Folder]` and nothing else). Second, the class has state no `_browse`
call exercises: a macro arm with **no `path=` fallback** (`DirectoryChooser.java:22-24`,
unlike `SaveDialog` — which is why the harness driving this row by `IJ.run` got a real dialog
and twenty times the milliseconds of its three siblings), the `setDefaultDirectory`
save-and-restore `IJ.getDirectory` wraps it in, and `Recorder.recordPath` on the way out.

## 5. Two divergences closed and one declared note corrected

`prefs.IMPORT_SEQUENCE_DIR`'s default was `""` against ij1's
`IJ.getDir("downloads")+"stack/"`, a DECLARED DIVERGENCE whose stated reason was *"`IJ.getDir`
resolves a per-user folder and PyFiji has no transcription of it, so a default that guessed
would be a path this repo invented"*. It is closed: the value is the same expression,
composed from the arm rather than typed. `ij1/ij.py` carried a second copy of that note
saying it *"stays declared rather than being closed here"*, and that paragraph is gone with
it. `prefs.SAVE_SEQUENCE_DIR` and `prefs.AVI_READER_PATH` are the two keys that join the
registry alongside, both of which were bare module strings with comments explaining that a
key nothing reads or writes would be a claim about this port's preference model — true while
`:189` and `:513` could not be executed, and false now.

`simple_commands.show_directory`'s note on `:238-243` said the second `"image"` guard is
unreachable *"because `path` cannot be non-null at `:238` and null at `:239`"*. **The
conclusion holds and the reading does not**: `:240` is `if (!imgPath.exists())`, an existence
test, and the guard it duplicates is `:233`'s `if (!dir.exists())` five lines above — not
`:223`'s null test at all. Found by reading the lines while building the arm that makes them
live; nothing in the tree could have told the sentence from the truth, because the arm above
it raised.

## 6. What the instruments said

* `command_survey --check` green; queue 113 → 109, and by exactly the four labels that run.
* `mechanism_reach`: 43 x 6 → 44 x 6, one entry retired and two declared, 252 surviving rows
  byte-identical. The retired entry's site was `ij.IJ.getDirectory` — **a dispatcher**, one
  node all ten arms went through — so every reading it produced was a reading of the
  dispatch. Its `name` reading ruled out **17** rows of 422, the weakest in the table outside
  the `class` column, where the two replacing it rule out 332 and 421. A site set over a
  dispatcher cannot tell its arms apart, and the only instrument that could was building them.
* `port_barrier`: `MODULES` 261 → 262 and **both refusal counts unmoved**, which no entry in
  that ledger had recorded before. Ten arms were ten dict keys and one `raise` at the end of
  one chain; four `def`s were touched and the pins net to zero.
* `silent_arms`: `ROW_EXPOSURE` 141 → 145, exactly the four labels freed — the cleanest
  specimen that bound has of its own arithmetic, against #497's seven-freed-one-risen.
* `claim_audit --check` green, and `tests/test_simple_commands.py`'s exempt set loses
  `IJ.getDirectory` — the first entry to leave it by the gap being **paid** rather than by a
  sentence being reworded.

## 7. What is not done

* ~~**`ij.io.DirectoryChooser`**, 133 lines, one row. §4 is the argument.~~ — **built at
  [#561](https://github.com/aseeber/PyFiji/issues/561)**, by which point the entry gated
  **four** labels rather than one (#553 re-filed three onto it off `GenericDialog.addPanel`).
  Two of the four now run and two moved to `GenericDialog.addTextAreas`. The window is a
  declared divergence — ij1 shows Swing's `JFileChooser` and this shows the shell's folder
  picker — which is §4's first reason surviving the landing intact.
* **The AVI demuxer**, 1,578 lines behind a `MultiLineLabel`, still with no specimen anywhere
  in this repository's evidence.
* **`CompositeImage.getLuts`**, named in `ij1/stack_writer.py` at `:65`. It is the one
  absence behind the four freed rows that a human click can actually reach — a composite
  hyperstack in front of `File ▸ Save As ▸ Image Sequence... ` — and no reference specimen
  can, because both are plain stacks. `silent_arms`' ledger carries the reading.
* **`IJ.saveAs`** and the nine encoders under it, which `StackWriter`'s write loop needs and
  which no committed cell reaches: the reference's folder does not exist, so `:80`'s
  `IJ.error` returns three statements earlier.
