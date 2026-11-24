"""Entry point.

    python -m pyfiji                  the main window alone, as ij1 opens
    python -m pyfiji --open FILE      plus that image, then Image > Type > 8-bit
    python -m pyfiji --demo           plus one window on a synthetic image
    python -m pyfiji --no-prefs       ignore IJ_Prefs.txt, run on ij1's defaults
    python -m pyfiji --ijpath DIR     say where the ImageJ directory is
    python -m pyfiji --version        print PyFiji version and exit
    python -m pyfiji --batch [SCRIPT [ARG]] run a macro, --eval, or --run headless and exit
    python -m pyfiji --macro SCRIPT [ARG]   run a macro or script after startup
    python -m pyfiji --eval CODE      evaluate a macro string and print any return value
    python -m pyfiji --run COMMAND    run a menu command

The default is deliberately faithful: ij1 opens with no image, and a project whose
premise is that visible deviation from Fiji is a bug should not open one either.

**`--open` is milestone 1** (`docs/wayfinder/first-milestones.md`): open a 16-bit
image and convert it with `Image ▸ Type ▸ 8-bit`, matching ij1's pixels exactly.
**TIFF and PGM are read** (ADR 0012) — both formats the team's own folder holds, and
the format is decided by the file's first bytes rather than by its name, as
`Opener.getFileType` does it. `--demo` stays for now because it is the one input that
needs no file on disk, which is what a fidelity review on another machine has — but
it is no longer the only way to see the canvas.

**The preferences files are read here and nowhere else** (ADR 0011, ADR 0022). Two of
them since #649: `~/.imagej/IJ_Prefs.txt`, which is Fiji's and is **never written**, and
`~/PyFiji/PyFiji_Prefs.txt`, which is PyFiji's own and is written once, at quit, by
`imagej.run`. PyFiji's wins for any key it holds and Fiji's supplies the rest.
`--no-prefs` skips both, which is what a fidelity review on a machine whose Fiji is
configured differently wants. On the team's own install the read changes exactly one
visible thing: `Plugins ▸ Shortcuts` gains four rows with accelerators.

**`IJ_Props.txt` is a second file and `--no-prefs` does not skip it** (ADR 0017): it is
the application's own data — a third of the menu tree — and PyFiji ships a copy as ij1's
own second rung, `src/pyfiji/ij1/IJ_Props.txt`. An install's loose copy wins, so
`--ijpath` moves which one is read; the launch prints whichever answered.

**`--ijpath` is ij1's own `-ijpath`** (`ImageJ.java:741-743`), and ADR 0017 makes it
the way PyFiji is told where an install is — the tree is read out of that directory
rather than out of bytes the repo ships. One flag moves four things at once: the
plugins directory, the macros directory, the preferences search's middle rung, and
`IJ.getDirectory("imagej")`. Absent, the answer is the working directory, exactly as
ij1's `user.dir` rung leaves it, and a checkout with no `plugins/` beside it gets
ij1's own short menu rather than an error. Try it with no Fiji at all:

    python -m pyfiji --ijpath docs/wayfinder/ij-fixture

**One dash, not two, in ij1.** The flag is spelled `--ijpath` here because every other
option on this parser is, and a launcher that has to remember which of two conventions
each flag follows is worse than a one-character divergence. `argparse` accepts an
unambiguous `--ijpath=DIR` or `--ijpath DIR`; ij1 takes the value as the next argument
and blanks it (`:745`) so its own macro-file scan does not then try to open the path
as a macro, which is a problem `argparse` does not have.
"""
import argparse
import sys


def _run_macro_file(script_args):
    """Run a macro or script file with optional argument (`ImageJ.java:772-777`)."""
    from pyfiji.ij1.ij import IJ

    arg = script_args[1] if len(script_args) > 1 else None       # :773
    rtn = IJ.run_macro_file(script_args[0], arg)                 # :777
    if rtn is not None:
        print(rtn)


def _eval_macro(code):
    """Evaluate a macro string and print any return value (`ImageJ.java:779-783`)."""
    from pyfiji.ij1.macro_runner import Macro_Runner

    rtn = Macro_Runner().run_macro(code, "")                     # :780
    if rtn is not None:                                          # :781
        print(rtn)                                               # :782


def _run_batch(script_args, eval_code=None, run_cmd=None):
    """Run `--batch` headlessly without Qt (`ImageJ.java:734-736, 765-778, 798`)."""
    from pyfiji import ext
    from pyfiji.ij1 import executer, macro  # importing executer registers COMMANDS
    from pyfiji.ij1.ij import IJ

    ext.install(None)
    prev_batch_mode = macro.batch_mode
    prev_log_listener = IJ.log_listener
    macro.batch_mode = True                                      # ImageJ.java:736
    if IJ.log_listener is None:
        IJ.log_listener = lambda s: print(s)
    try:
        if script_args:
            _run_macro_file(script_args)
        if eval_code is not None:
            _eval_macro(eval_code)
        if run_cmd is not None:
            executer.run(run_cmd)                                # ImageJ.java:784-786
    finally:
        IJ.log_listener = prev_log_listener
        macro.batch_mode = prev_batch_mode
    return 0                                                     # ImageJ.java:798


def main(argv=None):
    from pyfiji import __version__

    ap = argparse.ArgumentParser(
        prog="pyfiji",
        description="PyFiji — a pure-Python ImageJ/Fiji with an identical GUI.")
    ap.add_argument("-V", "--version", action="version",
                    version=f"PyFiji {__version__}")
    ap.add_argument("--open", metavar="FILE",
                    help="open a TIFF or PGM (milestone 1's fixture, or any)")
    ap.add_argument("--demo", action="store_true",
                    help="also open a synthetic 2048x2048 16-bit image")
    ap.add_argument("--no-prefs", action="store_true",
                    help="ignore IJ_Prefs.txt and run on ij1's own defaults")
    ap.add_argument("--ijpath", metavar="DIR",
                    help="the ImageJ directory to read plugins and macros from")
    ap.add_argument("--batch", nargs="*", metavar="SCRIPT",
                    help="run a macro or script headless in batch mode and exit ([SCRIPT [ARG]])")
    ap.add_argument("--macro", nargs="+", metavar="SCRIPT",
                    help="run a macro or script after startup (SCRIPT [ARG])")
    ap.add_argument("--eval", metavar="CODE",
                    help="evaluate a macro string and print any return value")
    ap.add_argument("--run", metavar="COMMAND",
                    help="run a menu command")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])
    if args.batch is not None and len(args.batch) > 2:
        ap.error("--batch takes SCRIPT [ARG] (at most 2 arguments)")
    if args.batch is not None and not args.batch and args.eval is None and args.run is None:
        ap.error("--batch requires SCRIPT, --eval, or --run")
    if args.macro is not None and len(args.macro) > 2:
        ap.error("--macro takes SCRIPT [ARG] (at most 2 arguments)")

    # FIRST, before importing anything that reads a preference at import time —
    # `ij1/roi.py` and `ij1/toolbar.py` both do, which is the transcription of
    # ij1's static initialisers. `ImageJ.java:160` calls `Prefs.load` as the
    # opening statement of its constructor for the same reason, ahead of `Menus`
    # (`:162`) and `Toolbar` (`:168`). Get it wrong and `prefs.load` raises
    # `PrefsLoadedTooLate` rather than quietly serving defaults. ADR 0011.
    from pyfiji.ij1 import prefs

    # And `--ijpath` before `load`, which is where ij1 puts it: `-ijpath` is parsed in
    # `ImageJ.main` (`ImageJ.java:741-743`) and `Prefs.load` does not run until the
    # constructor (`:160`). It matters for a reason `prefs.set_home_dir` spells out —
    # not because a later assignment would lose, but because `load` searches the ImageJ
    # directory for `IJ_Prefs.txt` (`prefs.prefs_path`'s middle rung) and would search
    # the wrong one. Applied whether or not `--no-prefs` was passed: the flag says
    # where the install is, and skipping the preferences file does not change that.
    if args.ijpath:
        prefs.set_home_dir(args.ijpath)
    if args.no_prefs:
        # **`--no-prefs` names `IJ_Prefs.txt`, and `IJ_Props.txt` is a different file.**
        # ij1 reads both inside one method (`Prefs.load`) and has no flag to skip either,
        # so the split is PyFiji's; what makes it the right split is that one file is the
        # user's settings and the other is the application's own menu data (ADR 0017).
        # Skipping the props file would empty the menu bar, which is not what a fidelity
        # review on a differently-configured machine is asking for.
        prefs.load_props()
    else:
        loaded = prefs.load()
        if loaded is not None:
            print(f"prefs: {loaded}", file=sys.stderr)
        props_from = prefs.properties_path()
        print(f"props: {props_from or prefs.VENDORED_PROPS}", file=sys.stderr)

    if args.batch is not None:
        return _run_batch(args.batch, eval_code=args.eval, run_cmd=args.run)

    from PySide6.QtWidgets import QApplication

    from pyfiji import ext
    from pyfiji.ij1 import imagej
    from pyfiji.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    win = MainWindow()
    ext.install(None)
    # `ImageJ.java:764` — `ij.exitWhenQuitting = true`, the statement immediately after
    # `main:763` builds the frame itself. Here and not in `MainWindow.__init__` because that
    # is where ij1 puts it: a JVM that was handed an existing instance, or that embedded one,
    # quits without ending the process. This is the only assignment in the tree, which is
    # what keeps `File ▸ Quit` from ending a pytest run
    # ([#630](https://github.com/aseeber/PyFiji/issues/630)).
    imagej.exit_when_quitting = True
    win.move(60, 60)
    win.show()

    # ImageJ.java:247 — the startup line, written once the registry is populated.
    # Here rather than in the constructor for the same reason `prefs.load` is here:
    # it reports a count, and a constructor that reports state can report it early.
    # Whatever opens next overwrites it, exactly as in Fiji.
    win.show_startup_status()

    below = win.y() + win.frameGeometry().height() + 5
    if args.open:
        from pyfiji.ij1.opener import open_image
        iw = win.open_image(open_image(args.open))
        iw.move(60, below)
    if args.demo:
        from pyfiji.demo import make_test_image
        from pyfiji.ij1.image_plus import ImagePlus
        imp = ImagePlus.from_array("demo_cam0_green.tif", make_test_image())
        # `Opener`'s own rule for a freshly opened image, so the demo starts where
        # a real file would rather than at some other range.
        imp.reset_display_range()
        iw = win.open_image(imp)
        iw.move(60 if not args.open else 700, below)
        iw.canvas.roi = (60, 40, 300, 190)
        iw.canvas.update()
    if args.macro:
        from pyfiji.ij1 import macro

        prev_batch_mode = macro.batch_mode
        macro.batch_mode = True                                  # ImageJ.java:737-738
        try:
            _run_macro_file(args.macro)
        finally:
            macro.batch_mode = prev_batch_mode
    if args.eval is not None:
        _eval_macro(args.eval)
    if args.run is not None:
        from pyfiji.ij1 import executer

        executer.run(args.run)                                   # ImageJ.java:784-786

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
