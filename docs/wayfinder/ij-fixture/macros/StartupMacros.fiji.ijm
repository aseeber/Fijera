// StartupMacros.fiji.ijm — synthetic, written by tools/ij_fixture.py.
//
// Shaped like Fiji's own file rather than copied from it: Fiji's is a third party's
// 500-odd lines, and what a reader here needs is the two structures Menus and
// MacroInstaller actually look for — a named macro, and the popup block that
// MacroInstaller rebuilds the right-click menu out of.

macro "Fixture Macro One" {
    print("one");
}

macro "Fixture Macro Two [F1]" {
    print("two");
}

var pmCmds = newMenu("Popup Menu",
    newArray("Fixture Popup One", "Fixture Popup Two", "-", "Fixture Popup Three"));

macro "Popup Menu" {
    cmd = getArgument();
    print(cmd);
}
