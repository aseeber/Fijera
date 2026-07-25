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
var sub = new Menu("Adjust");
sub.add(new MenuItem("Brightness/Contrast..."));
popup.add(sub);
popup.setFont(Menus.getFont());                     // ij1's 15 px Arial
ij.add(popup);

var writer = new java.io.PrintWriter(MARKER);
writer.println("popup about to show");
writer.close();
java.lang.Thread.sleep(400);

popup.show(ij, 4, 4);                               // modal: nothing below runs yet
java.lang.Runtime.getRuntime().halt(0);
