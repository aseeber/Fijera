"""SCAFFOLDING — the Qt widgets that put the ij1 transcription on screen.

PySide6 / Qt 6, per docs/adr/0002-gui-toolkit.md.

Marked scaffolding as a whole, and the distinction matters: the *appearance* these
widgets produce comes from `pyfiji.ij1` and is evidenced against ij1 source, but
their own structure — which widget owns what, how events are routed — was built
to prove Qt could do the job during the toolkit bake-off. Nothing has checked that
it is the right structure. Expect to replace it; do not cite it.

The exception is `painter.QtPainter`, whose every quirk is a measured finding.

**`command_thread.py` is the one module here that exists because of a decision rather
than because of a widget.** Since a menu command runs on its own thread
(docs/adr/0009-command-threading.md), every notification a command sends is raised off
the GUI thread, and Qt forbids touching a widget from there. So `ij1/` stays
thread-unaware — it calls its listeners synchronously as ij1 does — and the hop lives
here, as a signal per seam. Anything new that a command can tell the user about wants
a seam in that module, not a direct call from `ij1/`.
"""
