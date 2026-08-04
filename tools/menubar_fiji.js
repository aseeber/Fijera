// Keep Fiji up, with its real native menu bar, while `tools/menupopup.py --dropdown`
// measures a drop-down that a PERSON opens. Runs in Fiji's own script interpreter:
//
//     PYFIJI_FIJI_AT=1552,1137 ImageJ-win64.exe -- --allow-multiple \
//         --run tools/menubar_fiji.js
//
// WHY A PERSON -- AND AS OF #108's SECOND PASS, ONLY FOR THE CLICK
// `menupopup.py --dropdown-drive` opens every drop-down on this bar by message, with
// nobody at the desk, so this script serves an AFK run just as well as a HITL one. The
// paragraph below used to argue that a person was the ONLY way, and its four facts are all
// still true:
//
//   * Nothing in ij1 can be asked to open a drop-down. `MenuBar` has no such API, and
//     `java.awt.Robot` returns black and cannot take the foreground here anyway.
//   * `SC_KEYMENU` has no mnemonic to match. `AwtMenu::AddItem` passes `(LPCTSTR) this`
//     -- the peer pointer -- as `lpNewItem` under MF_OWNERDRAW, so a Fiji menu item's
//     label is never a *string* in the HMENU at all.
//   * `WM_NCLBUTTONDOWN`/HTMENU and `SC_MOUSEMENU` return instantly when sent, even to
//     our own foreground window: menu-bar tracking wants real input state.
//   * The MN_* family addresses a #32768 window, which does not exist until the menu is
//     already open -- so it cannot be what opens one.
//
// Every one of those is about NAMING an item to `SC_KEYMENU`. None of them is about
// ENTERING the bar: `SC_KEYMENU` with wParam 0 matches nothing, activates the menu bar as
// F10 does, and the keyboard walks from there -- cross-process, and without the foreground,
// which is what `SendInput` could never have.
//
// A person is still wanted for the CLICK, because the two gestures are measured not to
// agree: in `dropdown_origin`'s third branch a clicked drop-down slides clear of its bar
// item and a keyboard-opened one keeps the item's left edge, 62 px apart. A click is map
// #64's door, so the finger measures the shipping gesture and the driven sweep measures
// everything a park can reach. Either way this script's job is the same: hold the real
// application still.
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
