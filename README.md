# PyFiji

A pure-Python reimplementation of [ImageJ 1.x](https://imagej.net/ij/)'s desktop GUI, built to be
**pixel-identical** to a specific running Fiji rather than merely similar to it.

No JVM. PyFiji is Python and Qt: it does not embed, bridge to, or shell out to Java, and it does
not use `pyimagej`, `scyjava` or Bio-Formats. Where it reproduces ij1 behaviour it does so by
transcription, and where it reproduces ij1 *pixels* it does so against a measurement committed to
this repository.

## Status: early. Most menu rows do not work yet.

That is the honest headline, and the numbers behind it are computed rather than typed, so you can
check them yourself:

```bash
.venv/Scripts/python.exe tools/command_survey.py --pane pyfiji
```

That prints the partition — every leaf PyFiji shows, sorted by what a click actually reaches. At
the time of writing it showed **527** of Fiji's 1077 leaves, of which **175** do their work. The
rest either take a rung of the command ladder, refuse by name with a stated reason, or are not
built at all.

```bash
.venv/Scripts/python.exe tools/command_survey.py --pane backlog
```

That prints the backlog — the rows that do not do their job — as a query rather than a list, with
its first line the count. **Do not quote either figure from this file.** Numbers written into prose
here go stale, usually faster than anyone expects; this project has a long, documented history of
it, and the rule that came out of it is *read it off the tool, never off the sentence.*

## What it is for

The fidelity target is a **running** Fiji at `C:\Utility\Fiji.app` — Fiji 2.14.0 with ij1 1.54p, on
Windows. "Identical" here means measured: menu geometry compared rect for rect, labels asserted
byte for byte, and converted image planes compared by digest against the same operation performed
in Fiji on the same input.

PyFiji is not yet a replacement for ImageJ or Fiji, and this README will say so until the survey
above says otherwise.

## Running it

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .
.venv/Scripts/python.exe -m pyfiji
```

Python 3.10 or newer. The only runtime dependency is `PySide6-Essentials` — deliberately not the
`PySide6` metapackage, which drags in 437 MB of add-ons including a full Chromium that PyFiji never
loads. See [ADR 0004](docs/adr/0004-lgpl-compliance.md).

Most of the tooling needs the venv's interpreter specifically, because it builds a real Qt menu bar
to measure it. Bare `python` will fail on the import.

## How it is built

Every claim about Fiji's behaviour in this repository is supposed to be a *reading* — something a
command re-derives — rather than a sentence someone wrote. Three things follow from that:

- **`docs/wayfinder/`** holds the committed measurements: menu inventories, command effects,
  geometry, image digests. These are the references the tests assert against.
- **`docs/adr/`** holds the decisions, including the ones that were made and later measured to be
  wrong. ADRs are not deleted when that happens; the correction is recorded in place.
- **`tools/`** holds the instruments. Most take `--check` and grade some property of the tree. Read
  the current count off the tool that derives it rather than from any sentence:

  ```bash
  .venv/Scripts/python.exe tools/check_sweep.py
  ```

Two ratchets ask two different questions — `check_sweep.py --check` asks whether every tool's
`--check` runs and reports what its tool declared, and `check_clauses.py --check` asks whether a
test can tell each clause from being deleted. A tool can pass one and fail the other.

The test suite is large and runs on the native Qt platform rather than offscreen, because the
offscreen plugin ships no font database on Windows and every font-dependent measurement would be
meaningless without one. Nothing is shown: widgets are constructed and never `show()`n.

```bash
.venv/Scripts/python.exe -m pytest -q
```

## Where to start reading

- **`CONTEXT.md`** is the working corpus — a long index of cautions, each one written after an
  actual incident, referenced by ordinal from across the tree. It is not meant to be read
  end to end.
- **`docs/adr/0001-fidelity-target.md`** is the shortest route to what "identical" is taken to
  mean here.
- **`docs/adr/0008-command-layer.md`** is how a menu row is added, which is the unit almost all
  remaining work is measured in.
- **`docs/agents/measuring.md`** is required reading before taking any new measurement against the
  reference install.

## Licence

**PyFiji's own licence is not yet chosen**, and that is a known gap rather than an oversight.

What is settled: PyFiji depends on PySide6 under **LGPLv3**, elected from the wheels' disjunction,
and complies as if conveying regardless of audience. The obligations and the evidence behind them
are in [ADR 0004](docs/adr/0004-lgpl-compliance.md); the texts and the required notice ship in
[`licenses/`](licenses/). One consequence is a hard constraint on packaging: Qt must be distributed
as separate replaceable files, so a PyInstaller *one-file* bundle is ruled out and one-dir is not.

ImageJ 1.x itself is in the public domain, which is what makes transcription from its source
possible at all. Fiji's wider component set is not uniformly so, and PyFiji targets ij1's own
classes rather than the plugins an install contributes.

## Contributing

There is no contribution process yet. The issue tracker is currently used as an internal working
queue, and most open items are generated from the backlog query rather than written by hand.
