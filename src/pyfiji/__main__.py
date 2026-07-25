"""Entry point.

    python -m pyfiji            the main window alone, as ij1 opens
    python -m pyfiji --demo     plus one image window on a synthetic image

The default is deliberately faithful: ij1 opens with no image, and a project whose
premise is that visible deviation from Fiji is a bug should not open one either.
`--demo` exists because PyFiji cannot read a file yet, so it is the only way to
see the canvas, the zoom ladder and the ROI overlay working — which is what a
side-by-side fidelity review needs. It goes away when a file reader arrives.
"""
import argparse
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pyfiji",
        description="PyFiji — a pure-Python ImageJ/Fiji with an identical GUI.")
    ap.add_argument("--demo", action="store_true",
                    help="also open a synthetic 2048x2048 16-bit image")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    win = MainWindow()
    win.move(60, 60)
    win.show()

    if args.demo:
        from pyfiji.demo import make_test_image
        iw = win.open_image(make_test_image(), "demo_cam0_green.tif")
        iw.move(60, win.y() + win.frameGeometry().height() + 5)
        iw.canvas.roi = (60, 40, 300, 190)
        iw.canvas.update()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
