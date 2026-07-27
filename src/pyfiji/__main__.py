"""Entry point.

    python -m pyfiji                  the main window alone, as ij1 opens
    python -m pyfiji --open FILE      plus that image, then Image > Type > 8-bit
    python -m pyfiji --demo           plus one window on a synthetic image
    python -m pyfiji --no-prefs       ignore IJ_Prefs.txt, run on ij1's defaults

The default is deliberately faithful: ij1 opens with no image, and a project whose
premise is that visible deviation from Fiji is a bug should not open one either.

**`--open` is milestone 1** (`docs/wayfinder/first-milestones.md`): open a 16-bit
image and convert it with `Image ▸ Type ▸ 8-bit`, matching ij1's pixels exactly.
**TIFF and PGM are read** (ADR 0012) — both formats the team's own folder holds, and
the format is decided by the file's first bytes rather than by its name, as
`Opener.getFileType` does it. `--demo` stays for now because it is the one input that
needs no file on disk, which is what a fidelity review on another machine has — but
it is no longer the only way to see the canvas.

**The preferences file is read here and nowhere else** (ADR 0011). Read, never
written; `--no-prefs` skips it, which is what a fidelity review on a machine whose
Fiji is configured differently wants. On the team's own install it changes exactly
one visible thing: `Plugins ▸ Shortcuts` gains four rows with accelerators.
"""
import argparse
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pyfiji",
        description="PyFiji — a pure-Python ImageJ/Fiji with an identical GUI.")
    ap.add_argument("--open", metavar="FILE",
                    help="open a TIFF or PGM (milestone 1's fixture, or any)")
    ap.add_argument("--demo", action="store_true",
                    help="also open a synthetic 2048x2048 16-bit image")
    ap.add_argument("--no-prefs", action="store_true",
                    help="ignore IJ_Prefs.txt and run on ij1's own defaults")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    # FIRST, before importing anything that reads a preference at import time —
    # `ij1/roi.py` and `ij1/toolbar.py` both do, which is the transcription of
    # ij1's static initialisers. `ImageJ.java:160` calls `Prefs.load` as the
    # opening statement of its constructor for the same reason, ahead of `Menus`
    # (`:162`) and `Toolbar` (`:168`). Get it wrong and `prefs.load` raises
    # `PrefsLoadedTooLate` rather than quietly serving defaults. ADR 0011.
    from pyfiji.ij1 import prefs
    if not args.no_prefs:
        loaded = prefs.load()
        if loaded is not None:
            print(f"prefs: {loaded}", file=sys.stderr)

    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    win = MainWindow()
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

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
