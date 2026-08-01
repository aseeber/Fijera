// Open a real AWT PopupMenu inside Fiji, so another process can measure and
// photograph it. Runs in Fiji's own script interpreter (Plugins > Scripting >
// Script Interpreter, or `ImageJ-win64 --headless=false -eval`), and pairs with
// `tools/menupopup.py --capture`.
//
// WHY A PopupMenu AND NOT A MENU-BAR DROP-DOWN
// Because a drop-down could not be opened at all on the target desktop. An external
// keybd_event Alt+I, a cross-process WM_SYSCOMMAND/SC_KEYMENU, and java.awt.Robot
// from inside Fiji itself all failed: nothing here takes the foreground away from an
// always-on-top window. `popup.show()` needs no focus.
//
// It is the same renderer, which is what makes the measurement transferable.
// java.awt.PopupMenu is a native HMENU whose items AWT owner-draws through
// AwtMenuItem::DrawSelf with IsTopMenu() false -- exactly the branch a menu-bar
// drop-down takes. Same #32768 window class, same font, same 13 px check gutter.
//
// TWO TRAPS
// `popup.show()` is MODAL on Windows: it wraps TrackPopupMenu, so nothing after it
// runs until the menu closes. The marker file is therefore written BEFORE the show,
// not after -- a marker after it never fires and the driver times out believing the
// menu never opened.
//
// And `halt(0)` rather than `quit()`: quitting saves IJ_Prefs.txt, which edits the
// user's recent-command list as a side effect of a measurement. Back the file up
// before running this in any case.
//
// THE SUBMENU IS OPENED FROM OUTSIDE, WITHOUT ANY SYNTHETIC INPUT (#23)
// Nothing here opens it. `tools/menupopup.py --submenu` posts MN_SELECTITEM and
// MN_OPENHIERARCHY to this popup's own #32768 window -- the same undocumented family
// as the MN_GETHMENU the driver already relies on. That is a message to one named
// window rather than input to the desktop, which is why it works where keybd_event,
// WM_SYSCOMMAND/SC_KEYMENU and java.awt.Robot all failed. Neither message can
// *activate* an item -- activation is MN_BUTTONUP and MN_DBLCLK, which the driver
// never sends -- and every item below is one this script created with no listener
// attached, so there is nothing for a stray activation to run.
var IJ = Packages.ij.IJ;
var Menus = Packages.ij.Menus;
var ij = IJ.getInstance();
var PopupMenu = java.awt.PopupMenu, Menu = java.awt.Menu;
var MenuItem = java.awt.MenuItem, CheckboxMenuItem = java.awt.CheckboxMenuItem;
var MenuShortcut = java.awt.MenuShortcut, KeyEvent = java.awt.event.KeyEvent;
var MARKER = java.lang.System.getenv("TEMP") + "/pyfiji_menupopup_open.txt";

ij.pack();
ij.setVisible(true);

// One of every item state a drop-down can show, so a single capture measures them
// all: a checked CheckboxMenuItem for the gutter, a separator, two accelerator items,
// a disabled one for the emboss, and a submenu for the arrow. The labels are ij1's
// own Image > Type entries, so the widths are ones ij1 really asks for.
var popup = new PopupMenu("pyfiji-menupopup");
function add(label, key, shift) {
    var item = key ? new MenuItem(label, new MenuShortcut(key, !!shift))
                   : new MenuItem(label);
    popup.add(item);
    return item;
}
popup.add(new CheckboxMenuItem("8-bit", false));
popup.add(new CheckboxMenuItem("16-bit", true));
add("32-bit");
add("8-bit Color");
popup.add(new MenuItem("-"));                       // Menus.java:164's separator
add("Show Info...", KeyEvent.VK_I, false);
add("Properties...", KeyEvent.VK_P, true);
add("a disabled item").setEnabled(false);
// The submenu's own length is the one thing that varies between runs, because it is
// what decides whether Windows can honour its first choice of position. Five items fit
// below the parent item and measure the ordinary rule; forty cannot, and measure the
// mirror. The popup's OWN item list never changes, so the parent's geometry -- and
// therefore `menupopup-fiji-169x239.png` and every test indexing its rows -- is the
// same either way. See `tools/menupopup.py --submenu`.
var sub = new Menu("Adjust");
var count = parseInt(java.lang.System.getenv("PYFIJI_SUBMENU_ITEMS") || "5", 10);
var ADJUST = ["Brightness/Contrast...", "Window/Level...", "Color Balance...",
              "Threshold...", "Size..."];                  // ij1's own Image > Adjust
for (var i = 0; i < count; i++) {
    sub.add(new MenuItem(i < ADJUST.length ? ADJUST[i] : ADJUST[0] + " " + i));
}
popup.add(sub);
popup.setFont(Menus.getFont());                     // ij1's 15 px Arial
ij.add(popup);

// Where it opens matters for two measurements now. The submenu's mirrored placement only
// happens when there is no room *below* the parent item, so that case needs the popup low
// on the screen. And #72 needs the popup's own origin against the point it was asked for,
// which is what `--origin` reads back out of the marker below. The popup's size is
// unaffected by either, which is what the committed reference asset depends on.
//
// `edge` is #72's third case: a point close enough to the monitor's bottom-right corner
// that Windows cannot honour it, computed here because only this side knows where the
// frame is. `getGraphicsConfiguration().getBounds()` is the frame's own monitor and not
// the desktop, which matters on a two-monitor desktop.
var loc = ij.getLocationOnScreen();
var want = java.lang.System.getenv("PYFIJI_POPUP_AT") || "4,4";
var at;
if (want == "edge") {
    var b = ij.getGraphicsConfiguration().getBounds();
    at = [b.x + b.width - 20 - loc.x, b.y + b.height - 20 - loc.y];
} else if (want == "corner") {
    // Off the monitor's LEFT edge, which is the other side of the horizontal rule: the
    // `edge` case above only shows what Windows does when the popup overruns on the
    // right. `y` is left with plenty of room below, so this case moves one axis.
    var b2 = ij.getGraphicsConfiguration().getBounds();
    at = [b2.x - 8 - loc.x, b2.y + 8 - loc.y];
} else {
    var parts = want.split(",");
    at = [parseInt(parts[0], 10), parseInt(parts[1], 10)];
}

// The marker carries the numbers the driver cannot obtain from outside: where the origin
// *component* is on screen, and what point this side asked for. Written BEFORE the show
// for the reason at the top of this file, so every line has to be here already.
var writer = new java.io.PrintWriter(MARKER);
writer.println("popup about to show");
writer.println("case " + want);
writer.println("component " + loc.x + " " + loc.y);
writer.println("at " + at[0] + " " + at[1]);
writer.println("requested " + (loc.x + at[0]) + " " + (loc.y + at[1]));
writer.close();
java.lang.Thread.sleep(400);

popup.show(ij, at[0], at[1]);                               // modal: nothing runs yet
java.lang.Runtime.getRuntime().halt(0);
