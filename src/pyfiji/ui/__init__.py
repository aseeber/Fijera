"""SCAFFOLDING — the Qt widgets that put the ij1 transcription on screen.

PySide6 / Qt 6, per docs/adr/0002-gui-toolkit.md.

Marked scaffolding as a whole, and the distinction matters: the *appearance* these
widgets produce comes from `pyfiji.ij1` and is evidenced against ij1 source, but
their own structure — which widget owns what, how events are routed — was built
to prove Qt could do the job during the toolkit bake-off. Nothing has checked that
it is the right structure. Expect to replace it; do not cite it.

The exception is `painter.QtPainter`, whose every quirk is a measured finding.
"""
