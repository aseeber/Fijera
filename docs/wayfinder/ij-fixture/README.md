# A synthetic ImageJ install

Every byte here is written by [`tools/ij_fixture.py`](../../tools/ij_fixture.py) and
none of it came from Fiji. It exists so a checkout with no ImageJ installed can still
read a plugins tree:

    python -m pyfiji --ijpath docs/wayfinder/ij-fixture

`python tools/ij_fixture.py --check` rebuilds it and compares digests, so this
directory being what the tool writes is a proof of provenance rather than a staleness
guard. Do not hand-edit anything under it — edit the tool and rebuild.

The class names inside the jars' `plugins.config` files are `fixture.*` and match
nothing real, deliberately: a fixture that named an actual plugin would eventually be
mistaken for a measurement of it.

`plugins/Fixture_Plugin/` is a third-party **Python** plugin declared by a
`pyfiji.config`, per [ADR 0020](../../adr/0020-python-plugin-contract.md). It is the
only importable code under this directory, and it is imported *only* when one of its
rows is clicked — discovery reads bytes and never executes. Its two `.py` files are the
one thing here a reader might mistake for part of PyFiji: they are not, they are a toy
that proves the reader, and the real ported plugin is never committed.

This is **not** the fixture `tools/fixture.py` points at. That one is 1.6 GB of
microscope data that is not ours to redistribute and is never committed; callers skip
and say why when it is absent. This one is small, ours, and committed precisely so it
cannot go missing. `CONTEXT.md`'s **Fixture** entry tells the two apart.
