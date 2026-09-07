"""TRANSCRIPTION — ij/ImageJ.java, the main window.

`ij.ImageJ` is an AWT Frame with a BorderLayout: the toolbar in Center, the
status panel in South, and the menu bar attached as the frame's *native* menu
bar. PyFiji's menu bar is drawn by Qt instead — the one knowing divergence
recorded in docs/adr/0002-gui-toolkit.md.
"""

# ImageJ.java:83 — one grey, reused for the frame, the status panel and the
# progress bar's empty state. Not a system colour: a literal.
BACKGROUND = (237, 237, 237)

STATUS_FONT_SIZE = 13     # ImageJ.java:179 — (int)(13*guiScale), so 13 at 1.0
UI_FONT_SIZE = 12         # ImageJ.SansSerif12

#: ADR 0005's pin — the ij1 release the team's Fiji wraps, and what the version
#: string reports after the slash. Not read from anywhere at run time: it is the
#: version this package was *transcribed against*, so a constant is the honest form.
IJ1_VERSION = "1.54p"


def version():
    """ImageJ.version, ImageJ.java:416-417 — the prefix of both status strings.

        private String version() {
            return "ImageJ "+VERSION+BUILD + "; "+"Java "+System.getProperty("java.version")
                   +(IJ.is64Bit()?" [64-bit]; ":" [32-bit]; ");
        }

    **Fiji does not run that method, and finding out cost two wrong answers.**
    `docs/wayfinder/fiji-vs-imagej1.md` recorded this line as never captured, because
    `--run` overwrites the status label before a script can read it, and offered a
    reconstruction. Calling the private method by reflection inside Fiji
    (`tools/startup_line.js`) gives:

        (Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit];

    So Fiji patches `version()` bodily — `ImageJ.VERSION` still reads `1.54p` there
    and `IJ.getVersion()` reads `2.14.0/1.54p`, and **neither** is what the line
    shows. Reconstructing from either was wrong: once on the count, once on the
    `(Fiji Is Just) ` prefix, which is the same string as the window title.

    PyFiji keeps the shape and every field is true (ADR 0013):

        PyFiji 0.0.1/1.54p; Python 3.10.11 [64-bit];

    Two substitutions, both deliberate. The application's own name replaces ij1's
    literal `"ImageJ "`, which is **the window-title divergence appearing a second
    time** — ADR 0005 allowed it once for the title, and this is the same call in
    the same spirit: claiming to be ImageJ 2.14.0 is the one thing worse than
    admitting not to be. And the runtime clause names Python where ij1 names the
    JVM, because there is no JVM and a blank there would read as a missing value
    rather than an absent one.
    """
    import sys
    from pyfiji import __version__

    bits = " [64-bit]; " if sys.maxsize > 2 ** 32 else " [32-bit]; "
    return f"PyFiji {__version__}/{IJ1_VERSION}; Python {_python_version()}{bits}"


def _python_version():
    """`platform.python_version()`, isolated so a test can pin the whole string.

    ij1 reads `System.getProperty("java.version")`, which is a fixed property of a
    running JVM; this is the same fact about a running interpreter. Separated only
    because `version()` is otherwise pure and a test that asserts the format should
    not also have to know which Python is running it.
    """
    import platform

    return platform.python_version()


def startup_status(command_count=None, macro_count=0):
    """ImageJ.java:242-247 — the line the window shows before anything else does.

        String str = m.getMacroCount()==1?" macro":" macros";
        ...
        IJ.showStatus(version()+ m.getPluginCount() + " commands; " + m.getMacroCount() + str);

    **The count is `getPluginCount()`, not the command table's size**, which is why
    stock ij1's line reads `414 commands` while `Menus.getCommands()` holds 416.
    `fiji-vs-imagej1.md` recorded that discrepancy as unexplained and reconstructed
    Fiji's line with the wrong accessor: Fiji's real figure is **843**, not the 913
    its command table holds. Both are `private static int` on `Menus` (`:65`) behind
    instance getters (`:1223,1227`), which is how they were measured.

    PyFiji's analogue of "plugins registered" is the command registry, since that is
    the whole of what it can run — 10 today, and it moves when ADR 0008's registry
    does rather than needing a second count kept in step.

    The singular branch is reproduced even though `macro_count` is always 0 here:
    PyFiji has no macro interpreter, and a `" macros"` that could never read
    `" macro"` would be a plural hard-coded as a plural rather than ij1's rule.
    """
    from pyfiji.ij1 import executer

    if command_count is None:
        command_count = len(executer.COMMANDS)
    unit = " macro" if macro_count == 1 else " macros"
    return f"{version()}{command_count} commands; {macro_count}{unit}"


def click_status():
    """ImageJ.mousePressed's visible half, ImageJ.java:407 — `version()+IJ.freeMemory()`.

    The reason anyone clicks the status bar on purpose. The other two things that
    handler does are `Undo.reset()`, which `ui/status_bar.py` already has, and a
    `System.gc()` unless `Prefs.noClickToGC` — which has no counterpart worth
    writing: `gc.collect()` on a reference-counted interpreter is not the same
    operation, and the memory figure this line reports would then be reporting the
    effect of a collection PyFiji had just invented.
    """
    from pyfiji.ij1.ij import free_memory

    return f"{version()}{free_memory()}"


#: `ImageJ.itemStateChanged`'s first arm, `ImageJ.java:346-347` — the one label in the whole
#: tree whose click is **not a command**. A set rather than a literal because the branch is
#: keyed on the label, and because `is_item_state_only` is what `tools/command_survey.py`
#: asks so the row does not read as silent.
ITEM_STATE_ONLY = frozenset({"Autorun Examples"})


def is_item_state_only(label):
    """Is a click on this row answered by `itemStateChanged`'s own first arm, rather than by
    a command? True for `Help ▸ Examples ▸ Autorun Examples` and nothing else."""
    return label in ITEM_STATE_ONLY


def item_state_changed(label, checked):
    """`ImageJ.itemStateChanged`, `ImageJ.java:343-352` — **the other event a menu row can
    send**, and the reason a checkbox is not just an action with a tick.

        MenuItem item = (MenuItem)e.getSource();
        MenuComponent parent = (MenuComponent)item.getParent();
        String cmd = e.getItem().toString();
        if ("Autorun Examples".equals(cmd)) Prefs.autoRunExamples = e.getStateChange()==1;
        else if ((Menu)parent==Menus.window) WindowManager.activateWindow(cmd, item);
        else doCommand(cmd);

    A `CheckboxMenuItem` fires `ItemEvent` and not `ActionEvent`, so all ten checkboxes in
    the tree arrive here. Three arms, and only one of them runs a command:

    * **`Autorun Examples` sets a preference and returns.** `Prefs.autoRunExamples` is
      `options2` bit 6, and this is the only row on the menu bar whose click changes state
      without going through `Executer` at all — which is why it is the one row #70 could not
      answer with a refusal and why `executer.answers` does not know about it.
    * **A row on the Window menu activates that window** (`:348-349`).
      `Menus.window` is the identity test, so it is the *menu* and not the label that
      decides — and the rows it fires on are the **runtime** ones. Their mechanism is
      `Menus`' own and not `WindowManager`'s, four methods at `Menus.java:1362-1440`
      (`insertWindowMenuItem`, `addWindowMenuItem`, `removeWindowMenuItem`,
      `updateWindowMenuItem`) that `WindowManager` calls as windows open, close and are
      renamed, all of them indexing against `WINDOW_MENU_ITEMS = 6` — the five rows
      `addMenuBar` adds plus the trailing separator at `:240`. Still not on map #64, but
      for the reason that PyFiji has no window to list until the commands that open one
      run. **`Window ▸ Console` is not one of these rows**: it is a bridge row,
      `fiji_bridge_rows.tsv` line 145 with its separator on 144, and it is on screen on
      any install.
    * **Everything else is `doCommand(cmd)`** (`:350-351`), which is how `Image ▸ Type`'s
      nine reach `Converter`.

    Returns True when this call handled the row itself, so a caller knows whether to fall
    through to the command layer. The preference is set in memory only: ij1 writes it back
    in `Prefs.savePreferences`, and PyFiji never writes `IJ_Prefs.txt` (ADR 0011).
    """
    from pyfiji.ij1 import prefs
    if label in ITEM_STATE_ONLY:                        # :346
        prefs.set_auto_run_examples(bool(checked))      # :347
        return True
    # `:348-349`'s Window arm and `:350-351`'s `doCommand` are the caller's: the first needs
    # `WindowManager.activateWindow`, which is not on this map, and the second is the command
    # layer the caller already has.
    return False


#: `IJ.getInstance().toFront()`'s far end, installed by `ui/main_window`. The seam shape is
#: `image_plus.show_listener`'s and the reason is the same one: `ij1/` holds no toolkit, so
#: the only thing it can do with the main window is ask the application to raise it.
to_front_listener = None


def to_front():
    """`ImageJ.toFront()` — `java.awt.Window.toFront` on the main window, and nothing else.

    **This is `IJ.getInstance()` collapsed into the one thing PyFiji's callers do with it.**
    ij1's `getInstance()` returns the `ImageJ` frame or null (`IJ.java:212-214`) and is called
    all over ij1 for a dozen different reasons; what `ij1/` reaches it for is **two sites, both
    in one class, both a raise** — `WindowOrganizer.showImageJ`'s whole body is
    `if (ij!=null) ij.toFront()` (`WindowOrganizer.java:165-169`) and `showAll` ends on the
    same call (`:185`). So PyFiji names the *action* rather than the frame; an `ImageJ` object
    that existed only to be raised would be a field with a single reader, and the day a second
    kind of caller lands is the day it earns one.

    **The null arm is the unset listener**, and it is not decorative: ij1's `getInstance()`
    is null under `--headless` and in any JVM that never built the frame, and PyFiji's
    equivalent is a `ij1/` driven by the test suite with no `MainWindow`. Both mean *no
    main window to raise*, and both return without doing anything — which is why this is a
    quiet return where `gui.max_window_bounds` raises. A missing screen rectangle has no
    answer; a missing main window has ij1's own.

    **Nothing in the JVM can see this happen**, which is `docs/wayfinder/empty-cells.tsv`'s
    row for `Window ▸ Main Window [enter]`: #172 drove that row twice per arm with the main
    window genuinely behind the specimen and every one of `getActiveWindow()`,
    `getFocusedWindow()`, per-window `isVisible`/`isShowing`/`isActive`/`isFocused` and the
    `getWindows()` array's length *and order* read identically before and after. `toFront`
    is a request to the native window manager; the answer comes back on the screen and not
    through an accessor. That is why the row's measured cell is empty and why this method
    has nothing to return.
    """
    if to_front_listener is not None:                   # IJ.java:213, `if (ij!=null)`
        to_front_listener()
