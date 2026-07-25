// Keep Fiji up, with its real native menu bar, while `tools/menupopup.py --dropdown`
// measures a drop-down that a PERSON opens. Runs in Fiji's own script interpreter:
//
//     PYFIJI_FIJI_AT=1552,1137 ImageJ-win64.exe -- --allow-multiple \
//         --run tools/menubar_fiji.js
//
// WHY A PERSON, WHEN #23 NEEDED NOBODY
// `menupopup_fiji.js` opens its own `PopupMenu` and `tools/menupopup.py --submenu` then
// drives its submenu from outside with MN_SELECTITEM and MN_OPENHIERARCHY. Neither move
// is available for a menu-bar drop-down, and the reason is in AWT rather than in this
// desktop:
//
//   * Nothing in ij1 can be asked to open a drop-down. `MenuBar` has no such API, and
//     `java.awt.Robot` returns black and cannot take the foreground here anyway.
//   * `SC_KEYMENU` needs a mnemonic, and there is none to find. `AwtMenu::AddItem`
//     passes `(LPCTSTR) this` -- the peer pointer -- as `lpNewItem` under MF_OWNERDRAW,
//     so a Fiji menu item's label is never a *string* in the HMENU at all.
//   * `WM_NCLBUTTONDOWN`/HTMENU and `SC_MOUSEMENU` return instantly when sent, even to
//     our own foreground window: menu-bar tracking wants real input state.
//   * The MN_* family addresses a #32768 window, which does not exist until the menu is
//     already open -- so it cannot be what opens one.
//
// So the strongest available evidence is somebody clicking, and this script's whole job
// is to hold the real application still while they do.
//
// WHY THE WINDOW GETS MOVED
// PYFIJI_FIJI_AT parks the frame, and parking it low is what makes ONE click measure TWO
// branches of the rule: a short drop-down (`Window`, 180 px) still fits below the band
// while a tall one (`Plugins`, 1168 px) has to flip above it. Nothing persists the
// position, because this exits through halt(0).
//
// halt(0) rather than quit(), which would rewrite IJ_Prefs.txt -- editing the user's
// recent-command list as a side effect of a measurement. Back the file up in any case.
var IJ = Packages.ij.IJ;
var ij = IJ.getInstance();
var TEMP = java.lang.System.getenv("TEMP");
var READY = new java.io.File(TEMP + "/pyfiji_dropdown_ready.txt");
var DONE = new java.io.File(TEMP + "/pyfiji_dropdown_done.txt");

ij.pack();                          // no geometry is to be believed unpacked
var at = java.lang.System.getenv("PYFIJI_FIJI_AT");
if (at) {
    var xy = at.split(",");
    ij.setLocation(parseInt(xy[0], 10), parseInt(xy[1], 10));
}
ij.setVisible(true);
ij.toFront();

// Written after the move and before the wait, so the driver reads a frame that has
// already settled -- unlike menupopup_fiji.js's marker, which has to announce an
// intention because `popup.show()` is modal.
var writer = new java.io.PrintWriter(READY);
writer.println(ij.getBounds().toString());
writer.close();

for (var i = 0; i < 1800; i++) {    // fifteen minutes, then give up regardless
    if (DONE.exists()) { break; }
    java.lang.Thread.sleep(500);
}
READY['delete']();
java.lang.Runtime.getRuntime().halt(0);
