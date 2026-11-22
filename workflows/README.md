# Workflow acceptance suite

Ten end-to-end user workflows, run without opening visible windows, graded by how many steps actually work.

## Run it

```powershell
.venv\Scripts\python.exe workflows\run.py                        # all ten (about 2 min)
.venv\Scripts\python.exe workflows\run.py 8 10                   # subset of workflows
.venv\Scripts\python.exe workflows\run.py --out-dir DIR 3 7      # write into DIR; keeps other workflows in DIR/tmp/
.venv\Scripts\python.exe workflows\run.py --out-dir DIR --report # rebuild reports from DIR/tmp/*/steps.jsonl
```

Writes `scoreboard.json` (every step) and `scoreboard.md` (table, blockers, wrong steps, full list)
into `--out-dir`. When `--out-dir` is omitted, the runner creates a fresh temporary directory
(`pyfiji-workflows-*`) so running the suite never dirties `git status`. Everything a worker writes,
including the redirected PyFiji preferences directory, lives under `<out-dir>/tmp/wN/`. No network.

## Files

- `defs.py`: the workflows as data. A step is a menu label plus options, or an API call (`api_desc`
  names it), plus a precondition, a check and an optional fallback. Workflow 7 also carries `PROBES`,
  one-line macros graded as row `7L`.
- `run.py`: the runner. Each workflow runs in its own subprocess (`QT_QPA_PLATFORM=offscreen`), and
  every step of workflows 1-9 runs on one long-lived worker thread with a per-step timeout (30 s by
  default, 60 s for 3D Project). Workflow 10 runs on the worker's main thread using the headless Qt
  event harness without calling `.show()` on any widget.

## Grading

- `absent`: the label is in neither `executer.COMMANDS` nor `executer.answers()`. This is checked
  before the step runs, because an unknown label returns without raising.
- `refused`: `NotTranscribed` raised. The first 200 characters of the message and the innermost
  frame are recorded.
- `error`: any other exception. This includes crashes that `Executer.run` catches and writes to
  `IJ.log` (ij1's `catch Throwable`); the runner parses those back out of the log.
- `pass` / `wrong`: the step ran and its check held or failed. Every check proves the step did
  something: changed pixels compared against numpy, a new image, a results row, a file that tifffile
  or PIL reads back identically, or a selection type. If an `IJ.error` fired, it is added to
  `observed`.
- `options-unverified`: the runner hooks `macro.get_value` and `generic_dialog.is_match`, so it
  knows which keys a dialog actually looked up. If one of our keys was never looked up, the step's
  pass/wrong is not trusted (`ran_as` keeps it).
- `blocked`: an earlier step's output is missing. `ungraded`: needs a shown window. `needs-network`:
  declared only.
- `fallback`: a step that does not pass can put the state where it would have left it (for example,
  a numpy mask after a refused Convert to Mask). The step keeps its outcome, gets the note "fallback
  applied", and later steps are graded on their own merits.
- Blockers are refusals and errors normalised to the missing method or mechanism, then ranked by
  steps blocked. Each macro built-in counts as its own blocker.

## Known limits

- Workflows 1-9 run in batch mode with no `QApplication`. ij1's batch mode changes behaviour in
  places: `Set Slice...` does nothing on an unshown stack in ij1 too, and `Orthogonal Views` throws
  on an unshown stack, so both are marked `ungraded`.
- Macros run with a `setBatchMode(true);` prefix. Headless, a top-level macro starts with batch mode
  off, and a non-batch `newImage` lands in no image list. Probe checks read the state that a hook on
  `Interpreter.finish_up` captures, because the macro's images are discarded when it ends.
- Selections in workflows 1-9 are made through the API (`Roi(...)`, `imp.set_roi`), and images are
  activated with `IJ.select_window(id)`. Workflow 10 exercises the interactive toolbar, canvas, ROI
  drag/resize, and editor gestures directly through headless Qt events (`QT_QPA_PLATFORM=offscreen`,
  no `.show()` calls).
- A refusal leaves its image locked (`Executer` re-raises before unlocking), so steps use fresh
  images.
- LZW-compressed TIFF specimens require the optional `codecs` extra (`imagecodecs`); ij1 cannot read
  `compr/jpeg.tif` either.
- Some checks are only "pixels changed" (Rotate, Unsharp Mask, Variance, Find Edges, Sharpen,
  Bandpass).
