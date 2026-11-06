"""TRANSCRIPTION — ij/ImageJ.java, the main window.

`ij.ImageJ` is an AWT Frame with a BorderLayout: the toolbar in Center, the
status panel in South, and the menu bar attached as the frame's *native* menu
bar. PyFiji's menu bar is drawn by Qt instead — the one knowing divergence
recorded in docs/adr/0002-gui-toolkit.md.

**Two halves, and the second arrived with
[#630](https://github.com/aseeber/PyFiji/issues/630).** Above the line are the
class's *statics* — the version string, the startup line, `itemStateChanged`'s
one non-command row — which is what this module was for its whole life: facts a
window reports rather than state a window keeps. Below it is **the quit**, which
is the first thing here that holds state other modules read, and that is why
`ImageJ.quit`'s block argues its own existence rather than assuming it.
`to_front`'s docstring is where the argument starts.

No class, for `ij1/editor.py`'s reason: ij1's singleton statics live in the
`ij1/` module named after the file, and the window class lives in `ui/`. Here
that window is `ui/main_window.MainWindow`, whose first line says so.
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

#: `ImageJ.java:82` — `public static final String BUILD = "";`, the empty string in 1.54p
#: and in every released ij1. A compile-time literal with no reader but
#: `IJ.getFullVersion` (`IJ.java:1846`), which turns an empty one into the sentinel `99`.
#:
#: Here for `ij.get_full_version` to read, and a constant rather than a literal at that one
#: call site for `IJ1_VERSION`'s reason: it is a fact about the ij1 release this package was
#: transcribed against, and PyFiji's own build number is the same absence.
#: [#648](https://github.com/aseeber/PyFiji/issues/648).
IJ_BUILD = ""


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

    **~~*"the day a second kind of caller lands is the day it earns one"*~~ — that day was
    [#630](https://github.com/aseeber/PyFiji/issues/630)**, and what it earned is below. The
    paragraph above is left as written because it names the test correctly and got the
    *shape* of the answer wrong: the second caller is `File ▸ Quit`, and what it needs from
    the frame is not a field holding one but **three flags and two more actions**, which is
    why `quit` below is a second seam pair beside this one rather than an `ImageJ` object
    both of them reach through.
    """
    if to_front_listener is not None:                   # IJ.java:213, `if (ij!=null)`
        to_front_listener()


# ---------------------------------------------------------------------------
# The quit half, ImageJ.java:114-123, 665-672, 699-716, 823-896.
#
# **WHAT `ij!=null` ASKS AT `Commands.java:44` IS THE READING THIS PORT ANSWERS YES**
# ([#630](https://github.com/aseeber/PyFiji/issues/630)). #493 found that the expression
# means two different things in ij1's own source and that this port answers it per site;
# `Ij.get_text_panel`'s docstring is where that is argued and `image_window.HAS_APPLICATION`
# is where the *other* reading — one conjunct of a **save prompt** — is pinned `False`.
# `if (ij!=null) ij.quit()` is neither of those two. It is the reading `IJ.getImage` already
# carries in this tree: *am I a headless helper, or is there an application here*. ij1 answers
# it with the frame; PyFiji answers it with `dispose_listener`, which `ui/main_window` installs
# and the suite does not — so a `ij1/` driven with no `ui/` quits exactly as a JVM that never
# built the frame does, which is **nothing at all**, and `HAS_APPLICATION` does not move.
#
# Three flags and two actions is the whole bill, and it is why this is a seam pair beside
# `to_front_listener` rather than an `ImageJ` object: the flags are read from
# `WindowManager.close_all_windows` and from `image_window.prompts_before_closing`'s
# neighbourhood, which is `ij1/`, and the two actions are a toolkit's, which is `ui/`.

#: `ImageJ.java:117`, `private boolean exitWhenQuitting`. **Declared false and set true in
#: exactly one statement**, `main:764`, immediately after `main` builds the frame itself
#: (`:763`) — so a JVM that was handed an existing instance, or that embedded one, quits
#: without ending the process. `pyfiji.__main__` is this port's `ImageJ.main` and is the one
#: place that sets it; `ui/main_window` is the *constructor* and does not, which is why a
#: test that builds a `MainWindow` cannot end the pytest process however the row is driven.
exit_when_quitting = False

#: `ImageJ.java:118`, `private boolean quitting`. Read outside this module by
#: `WindowManager.close_all_windows` (`WindowManager.java:478`) and by `ImageWindow.close`
#: (`ImageWindow.java:452`), which is the second of the two things that made an `ImageJ`
#: object earn its place — a flag only this module writes and other modules read.
_quitting = False

#: `ImageJ.java:119`, `private boolean quitMacro`. Written once, by `quit` below, from
#: `IJ.macroRunning()` at the moment the row was clicked; read only through
#: `quitting_via_macro`.
_quit_macro = False

#: `ImageJ.java:123`, `private boolean windowClosed`. **Written at exactly one statement in
#: 1092 lines — `:670`, inside `windowClosing` — and read at exactly one, `:848`.** So the
#: *Are you sure you want to quit ImageJ?* dialog is reachable from the title-bar X and from
#: nothing else: `File ▸ Quit` runs `Commands.java:43-45`, which never touches this field, so
#: on a session that has not had the X clicked the first conjunct of `:848` is false and the
#: dialog cannot appear. `asks_before_quitting` below carries the rest of that reading.
_window_closed = False

#: `Menus.window.getItemCount() - Menus.WINDOW_MENU_ITEMS` as `:848` computes it — **the
#: number of rows the `Window` menu has gained at run time**, which is how ij1 asks *is
#: anything open*. `Menus.WINDOW_MENU_ITEMS` is 6, the five rows `addMenuBar` adds plus the
#: trailing separator at `Menus.java:240`, and the four methods that push rows past it
#: (`Menus.java:1362-1440`) are named absences in `ij1/menus.py` and in `add_window`'s
#: docstring. **So this is 0 here, always**, and the term is a constant rather than a
#: derivation for the reason `image_window.HAS_APPLICATION` is one: the day
#: `insertWindowMenuItem` lands this is one edit, and a derivation that read a Qt menu would
#: have put the answer in `ui/`.
WINDOW_MENU_RUNTIME_ROWS = 0

#: `ImageJ.java:850`'s message, verbatim. A constant because `asks_before_quitting` decides
#: whether it is asked and `run` is what asks it, and a test grades both halves separately.
ARE_YOU_SURE = "Are you sure you want to quit ImageJ?"

#: `ImageJ.java:849`'s title. `new GenericDialog("ImageJ", this)` — the two-argument
#: constructor, whose second argument is the parent frame; `ij1/generic_dialog` carries a
#: parent it does not use (`ij.py:840-842`'s reading, one dialog over), so only the title
#: crosses.
QUIT_DIALOG_TITLE = "ImageJ"

#: `ImageJ.java:867`'s `dispose()` — the main window being destroyed — installed by
#: `ui/main_window`. **This is also the port's `IJ.getInstance()!=null` for `Commands.java:44`**
#: (`has_application` below): disposing the frame is the one thing in `run` that only a frame
#: can do, so a session that has one has this and a session that has not has neither.
dispose_listener = None

#: `ImageJ.java:869`'s `System.exit(0)`, installed by `ui/main_window` — in Qt, the end of the
#: `app.exec()` loop `pyfiji.__main__:129` is sitting in. Separate from `dispose_listener`
#: because ij1 separates them: `:867` always runs and `:868` is gated on `exit_when_quitting`.
exit_listener = None

#: Every `:848` decision this module has taken, newest last, as
#: `(window_closed, changes, window_menu_rows, macro_running, image_count, asked)`.
#: **Not ij1's** — `Ij.waits`' arrangement and its reason: `quit` runs `run` on a thread that
#: got a ten-millisecond head start over the statement setting `_window_closed`
#: (`windowClosing:669-670`), so *which* arm the live path takes is a race ij1 does not
#: arbitrate, and a test that asserted an outcome would be asserting a scheduler. What is
#: deterministic is the terms the thread actually read, so they are recorded and the test
#: asserts those.
quit_record: list = []


def has_application():
    """`ImageJ ij = IJ.getInstance(); if (ij!=null)`, Commands.java:44-45.

    **The third reading of `ij!=null` this port makes, and the first to answer yes.** The
    module comment above this block argues it against #493's two; the short form is that the
    other two ask *is there somewhere to put a window* (`IJ.getTextPanel:731`, answered by
    `text_window.show_listener`) and *is there an application to run a save prompt from*
    (`ImageWindow.close:426`, answered `False` outright by `image_window.HAS_APPLICATION`),
    and this one asks whether there is an application **to end**.

    `dispose_listener` and not `exit_listener` is the seam, because `:867`'s `dispose()` is
    the statement in `run` that only a frame can answer and `:869`'s exit is gated on a flag
    that is false in every session but a launched one. A port that keyed this on the exit
    would say *there is no ImageJ* inside a running `MainWindow` whenever `exit_when_quitting`
    happened to be false, which is ij1's **embedded** mode and not its headless one.
    """
    return dispose_listener is not None


def quitting():
    """`quitting()`, ImageJ.java:709-711 — `return quitting`, and ij1's own *"Returns true if
    ImageJ is exiting."*

    Its two readers in ij1 are both outside this class and both decide whether a window
    teardown is a teardown or the last act of a quit: `WindowManager.closeAllWindows:478`
    uses it to **stop early**, leaving every `PlugInFrame` and `TextWindow` for `dispose()`
    rather than closing them one at a time, and `ImageWindow.close:452-453` uses it to skip
    the `image.loc` preference write. The second is a named absence here
    (`image_window.save_location_reached`) and the first is built.
    """
    return _quitting


def quitting_via_macro():
    """`quittingViaMacro()`, ImageJ.java:714-716 — `return quitting && quitMacro`.

    **Two flags and not one**, because `quitMacro` is latched at `quit:701` whether or not a
    quit follows: `windowClosing` can start one with no macro running at all, and a cancelled
    *Are you sure* leaves `quitting` false with `quitMacro` still holding the last answer. The
    conjunction is what keeps a later reader from seeing a stale latch.

    Its readers are the two `IJ.wait(100)` guards in `WindowManager.closeAllWindows`
    (`:460`, `:473`) and `ImageWindow.close`'s `prompts_before_closing` disjunct, which
    `image_window.py:159-164` rules out as *"not a fifth parameter, because it is not a fifth
    absence"* — that paragraph is still right and is now right for a different reason: the
    method has a receiver as of this module, and the disjunct it sits in is already decided
    by `has_application` being the save-prompt reading's `False`.
    """
    return _quitting and _quit_macro


def window_closed():
    """`windowClosed`, ImageJ.java:123 — a reader so a test can say what `:670` wrote.

    Not ij1's: the field is private with no accessor, because its one reader is thirty lines
    down in the same class. Here the writer is a thread's caller and the reader is a thread,
    so the thing a test needs to see is whether the flag was set *before* the thread looked —
    which is `quit_record`'s question and this is the other half of it.
    """
    return _window_closed


def asks_before_quitting(window_closed_, changes, window_menu_rows, macro_running,
                         image_count):
    """`ImageJ.java:848`'s condition, term for term — **four conjuncts, and the first one
    rules the menu row out on its own.**

        if (windowClosed && !changes && Menus.window.getItemCount()>Menus.WINDOW_MENU_ITEMS
                && !(IJ.macroRunning()&&WindowManager.getImageCount()==0)) {

    A free function taking its terms rather than reading them, which is
    `image_window.prompts_before_closing`'s arrangement and its reason: the condition is
    ij1's, and a port that hard-coded the outcome would lose the statement that produces it.
    Here it buys more than it does there, because **two** of the four terms are decided
    elsewhere in this port and a reader needs to see which.

    * **`windowClosed`** is `_window_closed`, written at `:670` and nowhere else. `File ▸
      Quit` reaches `ImageJ.quit` through `Commands.java:43-45`, which does not write it, so
      on any session whose title-bar X has not been clicked this conjunct is false and the
      dialog **cannot** be asked. That is the sharpest single fact about this row: the
      *Are you sure you want to quit ImageJ?* box the ticket, the refusal sentence and
      `ImageJ.java` itself all put in front of `File ▸ Quit` belongs to the other door.
    * **`!changes`** is the poll at `:826-847`, and its sense is the surprising one: ij1 asks
      *Are you sure* only when there is **nothing** unsaved, because an unsaved image gets its
      own prompt from `closeAllWindows` further down and two boxes in a row would be one too
      many.
    * **`Menus.window.getItemCount()>Menus.WINDOW_MENU_ITEMS`** is `window_menu_rows > 0`
      here; `WINDOW_MENU_RUNTIME_ROWS` says why it is 0 in this port and what would move it.
    * **`!(IJ.macroRunning() && WindowManager.getImageCount()==0)`** is the only conjunct
      whose two halves are both live here. It suppresses the box for a macro that has nothing
      open — `tools/command_effects.js` drives every row through `IJ.run`, which sets that
      flag, so it is also the term that would have kept the box off a reference run.

    The underscore on the first parameter is to keep the module's own flag readable beside
    it; every other name is ij1's.
    """
    if not window_closed_:                                     # :848, first conjunct
        return False
    if changes:                                                # :848, `!changes`
        return False
    if window_menu_rows <= 0:                                  # :848, the Menus term
        return False
    return not (macro_running and image_count == 0)            # :848, the macro term


def has_unsaved_changes():
    """`ImageJ.run`'s two polls, ImageJ.java:826-847 — **every image, then every Editor.**

        boolean changes = false;
        int[] wList = WindowManager.getIDList();
        if (wList!=null) for (...) if (imp!=null && imp.changes==true) {changes=true; break;}
        Frame[] frames = WindowManager.getNonImageWindows();
        if (frames!=null) for (...) if (frames[i] instanceof Editor
                && ((Editor)frames[i]).fileChanged()) {changes=true; break;}

    Separated from `run` because it is the one part of that method with an answer, and
    because the two loops are the whole of what *unsaved* means to ij1 at this point: an
    image's `changes` field and an `Editor`'s, and nothing else. A `TextWindow` with an
    unsaved Results table is not polled, and neither is a `RoiManager` — both of which can
    lose work, and both of which ij1 leaves to `closeAllWindows`' own prompts.

    **`:838`'s `frames!=null` is unreachable here and the reason is the port's, not ij1's**:
    `get_all_non_image_windows` *"is never `None`, where `get_id_list` is"* — its own
    docstring — because ij1 returns a zero-length array there and `None` here. So the first
    guard is transcribed as a branch and the second as a comment.

    **The `Editor` half is live.** `editor.is_editor` is the protocol test #528 built and
    `ui/editor.Editor.file_changed` is `Editor.java:1804-1806`; what `ui/editor.py:121-131`
    records is that the `TextListener` which would set `changes` is not built, so the field
    is false on every editor this port opens and the loop walks real windows to a real
    answer that happens to be `False`. That is ij1's own condition deciding, not an absence.
    """
    from pyfiji.ij1 import editor
    from pyfiji.ij1.window_manager import WindowManager

    changes = False                                            # :826
    id_list = WindowManager.get_id_list()                      # :827
    if id_list is not None:                                    # :828
        for image_id in id_list:                               # :829
            imp = WindowManager.get_image(image_id)            # :830
            if imp is not None and imp.changes:                # :831
                changes = True                                 # :832
                break                                          # :833
    # `:837-838` — `getNonImageWindows()` and its null guard. See the docstring.
    for frame in WindowManager.get_all_non_image_windows():    # :839
        if editor.is_editor(frame) and frame.file_changed():   # :840-841
            changes = True                                     # :842
            break                                              # :843
    return changes


def save_window_locations():
    """`saveWindowLocations()`, ImageJ.java:872-896 — **the guard, not the write**, and this
    is the second method in this tree to take that shape (`image_window
    .save_location_reached` is the first).

    Nine statements over five windows, and every one of them is a `Prefs.saveLocation` or a
    `Prefs.set`: `b&c.loc`, `threshold.loc`, `results.loc` with `results.width`/`.height`,
    `log.loc` with `log.width`/`.height`, and `manager.loc`. **ADR 0011 rules the write out**
    — PyFiji reads `IJ_Prefs.txt` and never writes it — so what is left to transcribe is
    which of the five windows ij1 would have found, which is five `WindowManager.getWindow`
    calls on five literal titles and is exactly what this returns.

    **It stops one step short of #631's `record_geometry`, and the step is the port's window
    protocol rather than the ADR.** `ControlPanel` can answer with the pair ij1 would have
    stored because `ui/control_panel.ControlPanel` carries a `bounds()`; not one of these
    five can, because the non-image window protocol is `get_title()` and `to_front()` and
    those two alone (`window_manager.add_window`'s docstring is where that protocol is
    written down). So the honest answer here is the subset of titles, and the geometry is a
    declared absence with a named cause rather than an invented number.

    The five titles are ij1's literals and are not constants on those classes: `"B&C"`,
    `"Threshold"`, `"Results"`, `"Log"` and `"ROI Manager"` are typed into `:873`, `:876`,
    `:879`, `:886` and `:893`, where the *keys* beside them are the classes' `LOC_KEY`
    statics. `WINDOW_TITLES` below pairs them so a reader sees both halves of each statement.
    """
    from pyfiji.ij1.window_manager import WindowManager

    return tuple(title for title, _keys in WINDOW_TITLES          # :873-895
                 if WindowManager.get_window(title) is not None)


#: `saveWindowLocations`' five windows, in ij1's order, each with the preference keys the
#: statement beside it would have written. The keys are read off the classes that own them so
#: that a rename there is a failure here rather than a silent drift; `text_window` owns two
#: triples because `Results` and `Log` are one class twice.
WINDOW_TITLES = (
    ("B&C", ("b&c.loc",)),                                     # :873-875
    ("Threshold", ("threshold.loc",)),                         # :876-878
    ("Results", ("results.loc", "results.width", "results.height")),    # :879-885
    ("Log", ("log.loc", "log.width", "log.height")),           # :886-892
    ("ROI Manager", ("manager.loc",)),                         # :893-895
)


def quit():                                               # noqa: A001 — ij1's own name
    """`quit()`, ImageJ.java:699-706 — ij1's own *"Called by ImageJ when the user selects
    Quit."*

        quitMacro = IJ.macroRunning();
        Thread thread = new Thread(this, "Quit");
        thread.setPriority(Thread.NORM_PRIORITY);
        thread.start();
        IJ.wait(10);

    **The thread is returned where ij1 keeps it in a local, and that is the one divergence in
    this method.** `executer.Executer.start` made the same one for the same reason and says
    so: a JVM keeps a non-daemon thread alive and `System.exit(0)` ends everything, where a
    pytest process has to be able to join. ij1's priority line has no counterpart — Python
    threads have no settable priority — and is a named absence rather than a silent one.
    `daemon=True` is `executer.Executer.start`'s choice repeated: ij1's `Quit` thread is
    non-daemon because `System.exit(0)` is how that JVM ends anyway, and a non-daemon thread
    here would keep a pytest process alive past the last test if a quit ever stalled.

    **`IJ.wait(10)` is what makes the *Are you sure* dialog unreachable from the other door
    too.** `windowClosing:669-670` calls this method and *then* sets `_window_closed`, so the
    flag is written ten milliseconds after the thread that reads it started. Whether `run`
    sees it is a race ij1 does not arbitrate, and this port reproduces the order rather than
    repairing it — `quit_record` is where a test reads what the thread actually saw.
    """
    import threading

    from pyfiji.ij1.ij import IJ

    global _quit_macro

    _quit_macro = IJ.macro_running()                      # :701
    thread = threading.Thread(target=run, name="Quit", daemon=True)   # :702
    # `:703` — `thread.setPriority(Thread.NORM_PRIORITY)`. No counterpart: Python threads
    # carry no priority, and `executer.Executer.start`'s `getPriority()-2` is the same
    # absence one class over.
    thread.start()                                        # :704
    IJ.wait(10)                                           # :705
    return thread


def run():
    """`run()`, ImageJ.java:823-870 — the body of the `Quit` thread, and ij1's own *"Quit
    using a separate thread, hopefully avoiding thread deadlocks."*

    Eleven statements, and the order is the whole method:

        :825      quitting = true
        :826-847  the two unsaved polls            `has_unsaved_changes`
        :848-854  the Are-you-sure dialog          `asks_before_quitting`
        :855-856  the cancelled-quit return
        :857-860  WindowManager.closeAllWindows()  and the cancelled-close return
        :861      if (applet==null)
        :862      saveWindowLocations()            `save_window_locations`
        :863-864  Prefs.set(image.loc,null); Prefs.savePreferences()
        :866      IJ.cleanup()
        :867      dispose()                        `dispose_listener`
        :868-869  if (exitWhenQuitting) System.exit(0)   `exit_listener`

    **`public` in ij1 and callable here**, which is how the stopping arms are graded without
    a scheduler: `quit` is the threaded door and this is the method, exactly as
    `Thread(this,"Quit")` makes it. A test that wants to know what a cancelled *Save
    changes?* does calls this.

    **It returns a bool where ij1 returns void.** Not ij1's, and it is the same kind of
    addition `ImageWindow.close`'s return is in ij1 itself: there are two ways to stop here
    and both of them are a bare `return`, so a port that answered nothing would make the two
    cancellations indistinguishable from a completed quit by anything but their side effects.

    **`:849-853` IS TRANSCRIBED AND STOPS ONE LEVEL DOWN, AND THE WALL IS SHARED.** With
    `asks_before_quitting`'s first two conjuncts forced true, `show_dialog` reaches
    `GridBagLayout`'s column-growth pass — *"not transcribed because no measured ij1 dialog
    reaches it"* — which **any** `GenericDialog` holding nothing but a message reaches,
    because both of its columns come out 0 px wide. `File ▸ Save`'s overwrite prompt stops at
    the identical statement and that row runs, so this is not this row's wall: it is the
    form's, and it is reached rather than skipped for #622's rule, that a primitive refuses
    where the toolkit would have drawn. A third independent reason the box is unreachable
    from here, on top of `windowClosed` and `WINDOW_MENU_RUNTIME_ROWS`.

    **`:861`'s `if (applet==null)` is true and is a branch with nothing on the other side.**
    PyFiji has no applet — `ij.py`'s `IJ.getApplet` has no counterpart and `commands.py`'s
    `startup` arm is the one place in the tree that names one — so the three statements it
    guards all run. It is transcribed as a comment for that reason rather than as an `if`
    over a constant.

    **`:864` is the statement this row was excluded from the effect reference for, and it is
    a decision rather than an absence.** `docs/wayfinder/empty-cells.tsv:12` records the
    harness writing `NOT RUN ... excluded: ends the JVM` against `Quit` because
    `Prefs.savePreferences` *"rewrites IJ_Prefs.txt"* and the reference's own foundation went
    with it.

    **That statement is built as of [#649](https://github.com/aseeber/PyFiji/issues/649) and
    the exclusion is untouched**, which is the sharpest thing this method says about
    [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md). `prefs.save` writes
    `PyFiji_Prefs.txt` and refuses any destination named `IJ_Prefs.txt`, so the reason the
    harness gave for not driving `Quit` — *it rewrites the file every other row is measured
    against* — is a fact about Fiji that PyFiji no longer shares, and the row is still
    excluded because it ends the process. Two reasons were doing one job and only one of
    them is left.
    """
    from pyfiji.ij1 import generic_dialog, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    global _quitting, _window_closed

    _quitting = True                                      # :825
    changes = has_unsaved_changes()                       # :826-847
    # The four terms are read **once** and both the condition and the record are built from
    # the same reading, which is not fussiness: `IJ.macroRunning()` and the image count are
    # live state that a second thread can move between two calls, and a record disagreeing
    # with the branch it is supposed to explain would be worse than no record.
    terms = (_window_closed, changes, WINDOW_MENU_RUNTIME_ROWS,
             IJ.macro_running(), len(WindowManager.images))
    asked = asks_before_quitting(*terms)                  # :848
    quit_record.append(terms + (asked,))
    if asked:
        gd = generic_dialog.GenericDialog(QUIT_DIALOG_TITLE)   # :849
        gd.add_message(ARE_YOU_SURE)                      # :850
        gd.show_dialog()                                  # :851
        _quitting = not gd.was_canceled()                 # :852
        _window_closed = False                            # :853
    if not _quitting:                                     # :855
        return False                                      # :856
    if not WindowManager.close_all_windows():             # :857
        _quitting = False                                 # :858
        return False                                      # :859
    # `:861` — `if (applet==null)`. True here; see the docstring.
    save_window_locations()                               # :862
    # `:863` — `Prefs.set(ImageWindow.LOC_KEY, null)`, ij1's own *"don't save image window
    # location"*. A **suppression** of a write, and it stays a comment rather than becoming
    # a `prefs.set_string(…, None)`: `save_window_locations` above still writes nothing
    # (ADR 0022 section 3 leaves the geometry keys to #657), so there is no `image.loc` in
    # the table for this statement to remove. It becomes live with that ticket and not
    # before — removing a key nothing writes would be a statement with no effect dressed as
    # a transcription.
    prefs.save()                                          # :864
    IJ.cleanup()                                          # :866
    if dispose_listener is not None:                      # :867
        dispose_listener()
    if exit_when_quitting and exit_listener is not None:  # :868-869
        exit_listener()
    return True


def window_closing():
    """`windowClosing(WindowEvent)`, ImageJ.java:665-672 — **the title-bar X on the main
    window, and the only writer of `_window_closed` in 1092 lines.**

        if (Executer.getListenerCount()>0)
            doCommand("Quit");
        else {
            quit();
            windowClosed = true;
        }

    Two arms and they are not the same quit. A session with a `CommandListener` registered
    gets the row pushed through the **command layer**, so the listener sees `Quit` go past
    and may veto it; a session with none calls the method directly. `executer
    .get_listener_count` is built and is zero in this port, so the `else` is the live arm —
    which is also the arm that writes the flag, so the one door that can ask *Are you sure*
    is the one that goes round the command layer.

    **The write is one statement too late and the port reproduces it.** `quit()` returns only
    after `IJ.wait(10)`, by which time the thread it started has had ten milliseconds to reach
    `:848` and read this flag as false. `quit`'s docstring carries the finding; what is here
    is that moving the assignment above the call would have been a repair and not a
    transcription, and ADR 0005's rule is that Fiji's defects are reproduced rather than
    improved on.

    Not wired to a Qt `closeEvent` by this ticket. `ui/main_window` has none, and giving it
    one is a second door onto the same method — the thing [#630](https://github.com/aseeber/PyFiji/issues/630)
    owed was the row, and a close handler that raised would turn closing the window into a
    stack trace, which is #631's own argument about `ControlPanel`'s `windowClosing`.
    """
    from pyfiji.ij1 import executer

    global _window_closed

    if executer.get_listener_count() > 0:                 # :666
        executer.do_command("Quit")                       # :667
        return None
    thread = quit()                                       # :669
    _window_closed = True                                 # :670
    return thread


def reset():
    """Put the three flags and the record back where a fresh process has them.

    Not ij1's: ij1 gets a fresh `ImageJ` per JVM and the flags are instance fields, where
    these are module state a test process keeps between tests. `window_manager.reset`'s
    arrangement and its reason, and that method's docstring says the same thing from the
    other side — *"there is no way to empty ij1's window list, because quitting the
    application is how ij1 does it."*

    The two listeners are **not** cleared here, because they are a door and
    `tests/conftest._no_leaked_application_door` is what shuts a door.
    """
    global _quitting, _quit_macro, _window_closed

    _quitting = False
    _quit_macro = False
    _window_closed = False
    quit_record.clear()
