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

This is **not** the fixture `tools/fixture.py` points at. That one is 1.6 GB of
microscope data that is not ours to redistribute and is never committed; callers skip
and say why when it is absent. This one is small, ours, and committed precisely so it
cannot go missing. `CONTEXT.md`'s **Fixture** entry tells the two apart.
