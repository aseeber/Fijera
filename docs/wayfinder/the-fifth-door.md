# The fifth door, and it was greppable all along

[#176](https://github.com/aseeber/PyFiji/issues/176). `tools/write_census.py`,
`tools/command_effects.js` under `PYFIJI_CEF_WRITES=1`, `docs/wayfinder/write-census.tsv`,
`samples-cache.tsv`, `write-census-env.tsv`, `tests/test_write_census.py`.

The ticket asked what `File ▸ Open Samples ▸ Cache Sample Images ` closes on, and **how many other
rows write where nobody watches**. The second half is the one that made it more than a row, because
[#156](https://github.com/aseeber/PyFiji/issues/156) had declared the door unqueryable:

> A fifth door is not greppable and is declared out of reach here rather than left implied: a write
> to a file *outside* the harness's working directory. Every writer in ij1 looks like every other
> writer; what differs is the destination, which is a runtime value.

Both sentences are true. The conclusion does not follow, and it does not follow **twice** — once
statically and once at run time.

## 1. The answer in one table

| | | |
| --- | --- | --- |
| classes in the pinned tree with a writer **and** a fixed-destination accessor | **14** | of 352 files |
| of those, classes that back a reference row | **6** | 45 candidate rows |
| candidate rows that reach a write on the click arm | **2** | 1 of them `excluded()` |
| rows the running JVM saw ask to write outside `W` | **4** | of 424, 127 events |
| of those, rows that **put bytes on disk** outside `W` | **3** | the fourth only asked |
| the two queries' disagreement | **both directions** | 2 one way, 0 the other |

## 2. The static half: aim the query at the destination, not the writer

A destination is a runtime value; the **expression that produces it** is not. `IJ.getDirectory(key)`
(`IJ.java:1867-1906`) has **fourteen literal keys** and every one names a fixed place; `IJ.getDir`
is its alias; `Prefs.getImageJDir`/`getPrefsDir`/`getHomeDir`, `Menus.getPlugInsPath`/
`getMacrosPath` and `System.getProperty` of `user.home`/`java.io.tmpdir`/`user.dir` are the same
thing spelled shorter. The fifteenth case is a `DirectoryChooser` — the user naming a place, which
under this harness is the `path=` option and therefore inside `W`, where the `files` key already
watches it.

So the query is a **conjunction**: a class holding a writer *and* one of those accessors. 34
classes hold a writer, 36 a fixed destination, **14 both**. `write_census.py --scan` re-derives the
literal.

**Where it lands is the whole argument.** `ij.plugin.URLOpener` is in the 14, and `URLOpener` at
`arg=cache` is `Cache Sample Images ` — the row #156 named as the standing instance of what no
query can see. The 45 candidate rows narrow to **2** by a recorded per-arm ruling, one of which is
`excluded()`, and the survivor is that row.

**Two of the six classes are in the conjunction because of a false positive, and both are kept.**
`ij.plugin.Compiler`'s three `new PrintWriter(log)` wrap a `StringWriter` and write to no file;
all three of `ij.plugin.AVI_Reader`'s `RandomAccessFile`s are opened `"r"`. A scan narrowed until
those disappeared would have been narrowed by the answer — and the `"r"` case then came back as a
*measurement*, because a `RandomAccessFile` opened `"r"` produces no `checkWrite` event at all.

## 3. The runtime half: the JVM knows where the bytes went

`checkExec` gets a command line because that is all a command line is. **`checkWrite(String)` is
handed a path.** So the oracle is a `SecurityManager` that permits everything and records
`checkWrite` and `checkDelete` with the calling thread — armed for the command and its settle,
disarmed before the reset, so the attribution is per row.

What it took is in `measuring.md`'s technique 7 and in the harness's own header. Three of the five
requirements were only findable by trying:

* **A Nashorn adapter cannot be a `SecurityManager`.** `Java.extend(java.lang.SecurityManager)`
  installs and then dies on the first check with `ClassCircularityError: java/lang/invoke/
  MethodHandle`. Warming every override before installing fixes it, and fixes the wrong problem: an
  adapter puts a JS call on every permission check the JVM makes, from every thread. `javassist` is
  on Fiji's classpath because `ij1-patcher` uses it in every launch, so the recorder is compiled
  from source at run time and nothing on the hot path is JS.
* **`checkPermission` needs both arities.** The two-argument form's default consults the
  `AccessControlContext` rather than the one-argument form, so omitting it hands the decision to a
  policy that denies almost everything.
* **The manager must be proved geometrically transparent.** Under a `SecurityManager` AWT adds a
  warning banner to a window whose caller lacks `AWTPermission("showWindowWithoutWarningBanner")` —
  the *other* permission #156 saw — and a banner moves every geometry reference in this repo. The
  census reads ij1's own main window either side of the install and the two lines are in
  `write-census-env.tsv`, so the control is committed rather than asserted here.

## 4. A gate is not an effect

`checkWrite` fires whenever something **asks** to write. `java.io.File.canWrite()` asks, and so do
`createTempFile`, `setWritable` and `setReadOnly`.

`getClassContext()` is *protected* on `SecurityManager`, so the generated subclass can name its own
caller, and the `via` column separates the two: a `java.io.FileOutputStream`, a
`java.io.RandomAccessFile` or a `sun.nio.fs.*` frame is bytes going to disk, and a bare
`java.io.File` frame is that class being asked a question **or** told to change a path. That last
residue — `canWrite()` against `mkdir()` — is not separable from the stack and is left stated. It
matters for no row here, because for both rows that put bytes down a second instrument says so
independently.

This is `CONTEXT.md`'s hundred-and-twenty-second caution and the census is its second instance in
one session; #156's `checkExec` generalisation is the first.

## 5. The two halves disagree in both directions

| | the static conjunction | the running JVM |
| --- | --- | --- |
| `File ▸ Open Samples ▸ Cache Sample Images ` | **has it** | wrote bytes, 36 into `<samples>` |
| `File ▸ Save As ▸ AVI... ` | cannot see it | **wrote bytes**, 51 into `<temp>` |
| `Edit ▸ Copy to System` | cannot see it | **wrote bytes**, 6 into `<temp>` |
| `Process ▸ Batch ▸ Measure...` | cannot see it | **asked only**, 1 in `<home>` |

**Two of the four write through a library that is not ij1's to grep.**
`ij.plugin.filter.AVI_Writer` and `ij.plugin.Clipboard` write nothing themselves: `javax.imageio`
calls `File.createTempFile` while encoding, so the destination is chosen outside the tree the scan
reads. No depth of scan over `ij/` fixes that; nothing in ij1's source mentions those files. (They
are cleaned up: no `imageio*.tmp` survives the launch.)

**`Edit ▸ Copy to System` is the tidiest thing here.** `outside_jvm.QUERY_FOUND` *already names that
row* — for the **clipboard** door. So it is one row through two doors, found by two queries neither
of which can see the other's, and that is the plainest argument this repo has for keeping both.

**`ij.plugin.BatchMeasure` is the other direction and the sharper one.** Thirty lines, no writer in
them, and its first statement is `IJ.getDirectory("Choose a Folder")` — `getDirectory`'s fifteenth
case, the one the static half deliberately excludes as *the user naming a place*. The exclusion is
right about the destination and wrong about the footprint: a `DirectoryChooser` is a Swing
`JFileChooser`, and a chooser calls `canWrite()` on what it lists. **A row can reach outside `W`
through its dialog rather than through its own code**, which no scan over ij1 can predict and no
reading of `BatchMeasure` would have suggested.

That is the same conclusion `outside_jvm.py` reaches about its own two queries, arrived at
independently: **a flag needs a query beside it, and the query needs another query beside it.**

## 6. Whether the row may be driven, stated as a rule

The ticket asked this third and it is the part that had to be measured rather than argued.

1. **The destination is not part of the install.** Fiji keeps two manifests: `.checksums`, whose
   1,556 lines carry a path each (446 of them under `jars/`), and `db.xml.gz`, the file database
   proper, with 9,631 `filename=` entries. **Neither names anything under `samples/`.**
   `cacheSampleImages` creates the directory itself (`URLOpener.java:157-164`).
   `write_census.py --manifests` re-derives both; the `jars/` count is pinned beside the `samples/`
   one because it is the clause that proves the field was found — the first draft read the wrong
   column and reported zero for both.
2. **The write is idempotent in content, and there are four readings of that, three of which were
   already committed.** `samples-cache.tsv` holds the per-file name, length and digest before the
   walk, straight after the row, and at the end, and `--check` asserts the before and after agree
   file for file; a disagreement names the file. Beside it,
   `tools/samples_survey.py --check --fiji-dir C:/Utility/Fiji.app` answers **36/36 identical** —
   against a digest table fetched from `imagej.net` on **2026-07-29** and already recorded as
   *"corroborated 36/36 identical against the 36 files ij1's OWN Cache Sample Images row left in the
   team's Fiji install on 2026-07-28"*. So the bytes are the same across a fetch, the reference
   drive, #185's re-take on 2026-08-20 and this one — and that cross-check had been sitting behind a
   flag nobody passed, printing *"not run — pass `--fiji-dir` to compare (an omission, not a
   pass)"*. #111's lesson again: a reading you already own is cheaper than a launch.
3. **It is not new.** The reference drive and #185's re-take both ran the row already; the directory
   predates this ticket.

**The rule: a row may be re-driven into the Fiji tree when the destination is absent from both
manifests and the content is idempotent, and both halves are measured in the same run rather than
assumed.** What remains is a cost and not a hazard: 66 MB over 36 files, every drive.

## 7. Two things that came free

**The recorder and the `files` key agree about `W`, with exactly one exception and it is the right
one.** Every row the manager saw write inside the working directory is a row whose `files` digest
the reference records as having moved — 15 of them, two mechanisms, different runs, same set. The
exception is `Measure...`, whose inside-`W` event is a **gate** and whose `files` key did **not**
move. `via` is tallied for outside-`W` events only, so that is the only evidence available for an
inside-`W` gate, and it points the same way as §4.

**Both controls wrote nothing.** `<no command>` and `<unrecognised command>` record zero events, so
the precondition's own footprint inside an armed window is measured at zero rather than subtracted
by argument.

**Nothing was written on `main`.** `runCommand` blocks it in `th.join` for the whole command, so a
write attributed to a row could only have come from the command's own thread or the EDT working on
its behalf. `--check` asserts it per row, which turns the attribution from a design intention into
a measurement.

**And the manager is transparent, measured twice.** The geometry control is in §3. The stronger half
is that this launch's own 424-row `command-effects.a.tsv` is a **third run of #185's design**:
**17 rows differ from the committed half, 10 of them already in `cell_reproducibility.CENSUS`, and
8 of that census's 18 reproduced.** Churn in both directions is what makes it evidence — a manager
that changed behaviour would push rows one way. Of the 7 that differ and are not in the census, six
fall into classes it already names (four modals the dismisser may or may not see, one OS clipboard,
one Gel row) and the seventh is `Add Slice` recording one extra field, `img.pos`, beside the
`img.slice` both runs have: `getPosition()` had caught up with the slice change here and not there.
So #176 also extends that module's own stated limit — *"a row absent from this census is not
certified stable, it is merely not caught yet"* — by seven rows.
`write_census.py --control` re-derives the comparison.

## 8. What this does not settle

* **`canWrite()` against `mkdir()`.** Both arrive as `java.io.File` and the stack does not say
  which. It affects one row here and the split is decided for that row by reading thirty lines.
* **Nothing, about how many rows open a `DirectoryChooser`** — that one *is* settled here, and by
  measurement rather than by the grep. The fifteenth `getDirectory` case has **7 call sites over 6
  classes** (`GenericDialog:2044`, `Functions:1797`, `BatchConverter:146`, `BatchMeasure:12`,
  `BatchProcessor:372,376`, `SimpleCommands:222`), and of the rows they back exactly one shows up in
  the census: `Measure...`. Its three siblings under `Process ▸ Batch` — `Convert... `, `Macro... `
  and `Virtual Stack...` — record **zero** events between them, and
  `SimpleCommands:222`'s `IJ.getDir(arg)` passes a *variable* that is one of the fourteen literal
  keys at run time, so it is not the chooser at all. A non-literal call site is not a chooser, which
  the grep alone would not have said.
* **A row that writes *sometimes*.** This is one run, and `cell_reproducibility.py` counts 18 of the
  424 rows whose cell does not reproduce at all. A row absent from the population is not certified
  to write nothing.
* **Native code and child processes.** Neither goes through `java.io`, so neither trips
  `checkWrite`; that population is `outside_jvm.py`'s `process` and `desktop` doors, and the two
  modules are complementary rather than nested.
* **What the one `<home>` event touched.** The bucket is recorded and the leaf is not, deliberately:
  a leaf under a person's home says everything, which is `command_effects.js`'s redaction header.
