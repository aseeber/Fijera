"""Entry point.

    python -m pyfiji                  the main window alone, as ij1 opens
    python -m pyfiji --open FILE.tif  plus that image, then Image > Type > 8-bit
    python -m pyfiji --demo           plus one window on a synthetic image

The default is deliberately faithful: ij1 opens with no image, and a project whose
premise is that visible deviation from Fiji is a bug should not open one either.

**`--open` is milestone 1** (`docs/wayfinder/first-milestones.md`): open a 16-bit
image and convert it with `Image ▸ Type ▸ 8-bit`, matching ij1's pixels exactly.
Only TIFF is read so far; PGM is milestone 2's. `--demo` stays for now because it
is the one input that needs no file on disk, which is what a fidelity review on
another machine has — but it is no longer the only way to see the canvas.
"""
import argparse
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pyfiji",
        description="PyFiji — a pure-Python ImageJ/Fiji with an identical GUI.")
    ap.add_argument("--open", metavar="FILE",
                    help="open a 16-bit TIFF (milestone 1's fixture, or any)")
    ap.add_argument("--demo", action="store_true",
                    help="also open a synthetic 2048x2048 16-bit image")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    win = MainWindow()
    win.move(60, 60)
    win.show()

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
