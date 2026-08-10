"""TRANSCRIPTION — ij/plugin/filter/Writer.java, eleven `File ▸ Save As` rows in 24 lines.

The class is marked `@deprecated` and `Obsolete` in its own Javadoc and it still backs
eleven of the twenty-nine rows of `File ▸ Save As`: `IJ_Props.txt`'s `save01`..`save06`
and `save09`..`save13` are all `ij.plugin.filter.Writer` at a format argument, and
`run(ImageProcessor)` is an eleven-arm `arg.equals` chain onto `FileSaver`.

**ONE ARM IS BUILT AND THE ROW STILL REFUSES.** `tiff` reaches
`new FileSaver(imp).saveAsTiff()` — the *no-argument* arm, which is a `SaveDialog` —
and `Writer` is a `PlugInFilter`, so a click cannot reach `run` at all without
`PlugInFilterRunner`. So `File ▸ Save As ▸ Tiff...` is `executer.MECHANISM_GAPS`' second
entry, beside `Find Maxima...`, for exactly the reason that table exists: the class is
transcribed, so `NotBuilt`'s *"ij1 answers this row with ij.plugin.filter.Writer"* would
send a user looking for something that is already here.

The gap is **two mechanisms deep** and the deeper one is named where it lives: with a
runner in place this row would then refuse at `ij.io.SaveDialog`
(`file_saver.FileSaver.get_path`). The twelve smFRETanalyzer call sites reach neither,
because they pass a path.

WHY THE OTHER TEN ARMS ARE HERE AT ALL
=====================================
`Converter`'s precedent (`executer._register_builtins`): a row whose class exists and
whose *method* does not is better served by a refusal naming the method than by a branch
that is missing. All eleven arms are transcribed; ten of them call a `FileSaver` method
that raises by name, so `run("gif")` says *"FileSaver.saveAsGif needs
ij.plugin.GifWriter"* rather than falling off the end of the chain — which is what ij1's
own `run` does for an unrecognised argument, silently and with no file written.
"""
from __future__ import annotations

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.file_saver import FileSaver

#: `Writer.setup`'s return value, `PlugInFilter.DOES_ALL+NO_CHANGES` (`Writer.java:17`)
#: — **159**, and it read 63 until #87.
#:
#: This line said `NO_CHANGES = 0x20` and its test asserted the sum as `0x3F`. The value
#: is 128 (`PlugInFilter.java:57`); #89 transcribed the bit's *position in the list*
#: rather than its value. Nothing read it, because `PlugInFilterRunner` is the only
#: consumer of a setup flag and this row is waiting on exactly that mechanism — so the
#: error was invisible until #87 needed the same table for `GaussianBlur`.
#: `plugin_filter` is now the one place the twenty bits are written down.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES

#: `Writer.run`'s chain, `:21-42`, in ij1's order — argument to `FileSaver` method. The
#: order is not alphabetical and not `IJ_Props.txt`'s; it is the source's, kept so a
#: citation resolves and so the one built arm stays first as it is there.
ARGUMENTS = {
    "tiff": "save_as_tiff",
    "gif": "save_as_gif",
    "jpeg": "save_as_jpeg",
    "text": "save_as_text",
    "lut": "save_as_lut",
    "raw": "save_as_raw",
    "zip": "save_as_zip",
    "bmp": "save_as_bmp",
    "png": "save_as_png",
    "pgm": "save_as_pgm",
    "fits": "save_as_fits",
}


class Writer:
    """`Writer implements PlugInFilter` — `setup` then `run(ip)`."""

    def __init__(self, arg=""):
        self.arg = arg
        self.imp = None

    def setup(self, arg, imp):
        """Writer.setup, Writer.java:14-18 — stores both and returns the flags.

        **`arg` overwrites the constructor's**, which is ij1's shape: `PlugInFilterRunner`
        passes the command table's argument here rather than to a constructor, so a filter
        instantiated with one argument and set up with another uses the second.
        """
        self.arg = arg
        self.imp = imp
        return SETUP_FLAGS

    def run(self, ip=None):
        """Writer.run, Writer.java:20-43 — the eleven-arm chain.

        `ip` is ignored, exactly as ij1 ignores it: the filter's whole job is to call a
        `FileSaver` method on `imp`, and `NO_CHANGES` is why the runner hands it a
        processor it will not touch.

        **An unrecognised argument does nothing at all** — no `else`, no error, no file.
        Reproduced rather than raised, because that silence is the behaviour a macro
        calling `run("Tiff...", "wrongarg")` gets, and `executer` registers only the one
        argument any menu row supplies.
        """
        method = ARGUMENTS.get(self.arg)
        if method is None:                                         # no `else` at `:42`
            return
        getattr(FileSaver(self.imp), method)()

#: `File ▸ Save As ▸ Tiff...` waits on `ij.io.SaveDialog`, and this is
#: `executer.MECHANISM_GAPS`' entry for it — declared beside the arm that is built and waiting,
#: which is #143. It carries no `MENU_COMMAND`: the row is registered by
#: `executer.register_menu_rows`, so a gap can only ever answer a label ij1's command table has.
#:
#: `Writer` is a plain `PlugInFilter`, so a click reaches `Writer.run` — and the no-argument
#: `saveAsTiff()` needs somewhere to ask for a path. `file_saver.FileSaver.get_path` already names
#: it; this row is where a user meets it.
MENU_GAPS = {"Tiff...": "ij.io.SaveDialog"}
