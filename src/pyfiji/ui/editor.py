"""TRANSCRIPTION — ij/plugin/frame/Editor.java's window half, the third class under one name.

`ij1/editor.py` holds the statics, the arithmetic and the seam; this file holds the frame, the
text area and the six methods that move either. The split is `ij1/text_window.py` ▸
`ui/text_window.py`'s and its reason is ADR 0002's: `ij1/` names no toolkit.

**This one really is a `PlugInFrame` subclass**, which `ui/text_window.py` is not.
`Editor.java:19` is `public class Editor extends PlugInFrame implements ActionListener,
ItemListener, TextListener, KeyListener, MouseListener, ClipboardOwner, MacroConstants,
Runnable, Debugger` — nine interfaces over the frame #406 built — so `close`,
`windowActivated`, `to_front` and the registered-window protocol are inherited and only the
two ij1 *overrides* are written again below.

THE ONE THING INHERITANCE GETS WRONG HERE, AND IT IS THE WHOLE COMMITTED CELL
=============================================================================
`ui/plug_in_frame.PlugInFrame.get_title` returns the `:15` field and its docstring says
*"a subclass that renames its window with `setTitle` moves Qt's and leaves ij1's … No
subclass here renames."* This class renames on every `create`, and in ij1 `getTitle()` is
`java.awt.Frame`'s — it follows `setTitle` and the field does not. So `get_title` is
overridden below to read Qt's title, and `self.title` is left at `"Editor"` exactly as ij1
leaves it at `:134`'s `super("Editor")`.

That is not a nicety. `wins=` in `docs/wayfinder/command-effects.tsv` is
`WindowManager.getNonImageTitles()`, which asks each registered window for `getTitle()`, and
all six of this class's committed cells name the *file*: `Results|Script.js`,
`Results|My_Plugin.java`, `Results|Untitled` and three more. Inheriting the field would have
produced `Results|Editor` six times.

`show()` IS THE APPLICATION'S, AND EVERYTHING ELSE THE CONSTRUCTOR DOES IS HERE
===============================================================================
`ui/main_window._build_plug_in_frame` shows the window, for the reason it already states:
`tests/conftest.py`'s rule is that nothing in the suite paints on anybody's desktop. What the
constructor keeps is everything ij1 does before it, and that includes `:135`'s
`WindowManager.addWindow(this)` — so a window built and not shown is already registered and
`get_non_image_titles()` answers with it. `create` is the second half of the same argument:
ij1's `create:351-352` guards `show()` on `IJ.getInstance()!=null`, and the statement moved
out of here is that one.

THE TEXT AREA IS A `QPlainTextEdit` AND THE TWO DIFFERENCES ARE NAMED
=====================================================================
`java.awt.TextArea(rows, columns)` (`:161`) sizes itself in *characters* and carries its own
scrollbars. `QPlainTextEdit` is the closest Qt has — a plain-text document with no rich-text
model, which is what `getText()`/`append()`/`setCaretPosition()` assume — and it sizes itself
in pixels, so `rows` and `columns` are kept as fields and used for nothing but `pack()`'s
answer, which this port does not compute. Both facts are recorded rather than smoothed over:
a reader comparing `Editor.java:161` with this file will look for the character metric.

`ta.setCaretPosition(0)` (`:286`) is `QTextCursor` at position 0, which is built; the
`IJ.wait(25)` beside it (`:285`) is macOS's and ADR 0001 pins the target at Windows.
"""
from __future__ import annotations

import locale
import os
import pathlib

from PySide6.QtGui import QGuiApplication, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QVBoxLayout

from pyfiji.ij1 import editor
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `new FileWriter(path)` writes the **platform** charset, windows-1252 on this desktop — the
#: dependency `text_panel.PLATFORM_CHARSET` records for the `PrintWriter` one class over, and
#: `docs/agents/measuring.md` for `FileWriter` by name. `Editor.save:459` is the one writer
#: here and every byte of the four shipped templates is ASCII, so the choice is unevidenced
#: and is made the faithful way rather than the convenient one.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

#: `Editor.java:1370` — the thirteen characters `updateClassName` searches for and then
#: skips, spelled as `index+13` twice in one expression at `:1373`. Here so that the 13 is
#: `len()` of the string a reader can see.
CLASS_DECLARATION = "public class "


class Editor(PlugInFrame):
    """`Editor`, Editor.java:19-1817 — a registered top-level window over a text area.

    Ten labels of the mechanism queue's largest entry named this class and six of them are
    rows that now run. The class ij1 wrote is 1,817 lines; what is here is the window, the
    text and the menu census, and `ij1/editor.NOT_TRANSCRIBED` is the seven mechanisms the
    rest of it stands on.
    """

    def __init__(self, rows=24, columns=80, font_size=0, options=editor.MENU_BAR,
                 parent=None):
        """`Editor(int rows, int columns, int fontSize, int options)`, Editor.java:133-176.

        `super("Editor")` at `:134` is `PlugInFrame.__init__`, so the window is titled
        `Editor` until `create` renames it — which is what `getTitle()` reports in between and
        is why `display:437` can rename a window that was never `create`d.

        **`WindowManager.addWindow(this)` is `:135`, the second statement**, and it is the
        only line of this class that feeds `wins=`. It is here rather than in `create` because
        ij1 puts it here: an editor built and never given text is in the registry under the
        name `Editor`, which is the state `NewPlugin.createMacro` leaves behind when its
        template read comes back null.

        `fontSize` is ij1's fourth argument and **no caller passes anything but 0**:
        `NewPlugin.createMacro:88` passes 0, `Editor()` passes 0, `Editor(String)` passes 0.
        `:167`'s `setFont()` reads `fontSizeIndex` instead, which is the preference
        `ij1/editor.py`'s docstring rules on, so the argument is stored and unread — ij1's own
        arrangement, transcribed rather than tidied.
        """
        super().__init__("Editor", parent)                        # :134
        WindowManager.add_window(self)                            # :135
        #: `:133`'s first two arguments. `java.awt.TextArea(rows, columns)` measures itself in
        #: characters and `QPlainTextEdit` does not; the module docstring has the reading.
        self.rows = rows
        self.columns = columns
        #: `:133`'s third, stored and unread — see the docstring above.
        self.font_size = font_size
        #: `:133`'s fourth. `addMenuBar` reads `MENU_BAR` and `MONOSPACED` out of it and the
        #: constructor reads `RUN_BAR` and `INSTALL_BUTTON`.
        self.options = options
        #: `:76` — the path `save` writes to, `None` until `open` or `saveAs` sets one.
        self.path = None
        #: `:77` — `protected boolean changes`, ij1's dirty flag. Written by
        #: `textValueChanged:1061` (not built), cleared by `create:354`, `open:414` and
        #: `display:436`, and read by `close:1295` to decide whether to prompt. The prompt is
        #: a `YesNoCancelDialog` this port has no form for — the same absence #493 recorded at
        #: `TextWindow.saveContents:350` — so `close` below takes the no-prompt arm, which is
        #: exactly ij1's when `changes` is false.
        self.changes = False
        #: `:96` — set by `installMacros:386` when the text says `//@AutoInstallAndHide`, read
        #: by `create:351,356`. Always false here: `installMacros` is a named absence.
        self.dont_show_window = False
        #: `:101` — `isMacroWindow`, written by `setIsMacroWindow:1695` and read by
        #: `runMacro:1152`. Kept for the setter's sake; the reader is not built.
        self.is_macro_window = False
        #: `:98` — the index into `ij1/editor.SIZES`, the preference read ruled in that
        #: module. An instance field in ij1, where `TextWindow`'s is a static.
        self.font_size_index = editor.DEFAULT_FONT_SIZE_INDEX
        #: Not ij1's, and not a widget: which of `ij1/editor.MENU_CENSUS`' seven menus this
        #: window got. `addMenuBar` gives four unconditionally and `create` adds one or two
        #: more on the name, so the set **is** an observable of `create` and is the only way a
        #: test can assert `wants_macros_menu` and `wants_debug_menu` through the window
        #: rather than beside it. See `_add_menu_bar`.
        self.menus = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._add_menu_bar(options)                               # :136
        # `:137-159` the run bar — a Panel with a Run button, an optional Install button and
        # the four-language `Choice`, added only when `options&RUN_BAR` is set. Three of its
        # four controls are `actionPerformed` arms over `ij.macro.Interpreter` and the fourth
        # is `itemStateChanged:1255-1268`, which renames the file. Declared in
        # `MENU_CENSUS`-shaped terms by `self.run_bar` below rather than drawn, for the reason
        # `_add_menu_bar` gives.
        #: Whether `:137`'s `(options&RUN_BAR)!=0` took the arm, and whether `:147`'s
        #: `(options&INSTALL_BUTTON)!=0` took the one inside it. Read by tests and by
        #: `language_for`'s caller in `create`.
        self.run_bar = (options & editor.RUN_BAR) != 0            # :137
        self.install_button = self.run_bar and (                  # :147
            options & editor.INSTALL_BUTTON) != 0
        #: `:161`'s `new TextArea(rows, columns)`. `ta` is ij1's name for the field and is
        #: kept, because eleven methods of the Java class read it and a reader following one
        #: of them here needs the same name to land on.
        self.ta = QPlainTextEdit(self)
        self.ta.setFont(ij_font(editor.SIZES[self.font_size_index]))
        outer.addWidget(self.ta)                                  # :167, add(ta)
        # `:162-163` ta.addTextListener(this) / ta.addKeyListener(this) — `textValueChanged`
        # sets `changes` and `keyPressed` runs macros; neither is built, and Qt's equivalent
        # would be `textChanged` and `keyPressEvent`.
        # `:164` if (IJ.isLinux()) ta.setBackground(Color.white) — ADR 0001 pins Windows.
        # `:165-166` addKeyListener(ij) / ta.addMouseListener(this) — AWT routing a key press
        # to the application and a click to `showLinePos:1101`, the line-number status line.
        # `ui/main_window` owns the shortcuts and Qt delivers to the focused widget.
        # `:168` pack() — AWT asking the layout for its preferred size. Qt's layout does it.
        self._set_font()                                          # :169
        self.position_window()                                    # :170
        # `:171-172` if (addRunBar) ta.requestFocus() — *"needed for selections to show"*,
        # says ij1's own comment. A focus grab on an unshown window is a no-op in Qt and a
        # visible change on a shown one, so it belongs with `show()` in `ui/main_window`.
        # `:173-174` if (!IJ.isJava18() && !IJ.isLinux()) insertSpaces = false — a JVM fact
        # over a preference neither of which this port reads; `ij1/java_properties.py`'s
        # ruling, applied to a static `ij1/editor.py` declares as its default.

    # -- the title, and the one inherited method that had to be overridden ---
    def get_title(self):
        """`java.awt.Frame.getTitle()` — Qt's window title, which `set_window_title` moves.

        **Overrides `ui/plug_in_frame.PlugInFrame.get_title` on purpose**, and the module
        docstring is the whole argument: ij1's `getTitle()` is the peer's and follows
        `setTitle`, where `PlugInFrame`'s `:15` field does not. `self.title` is deliberately
        left at `"Editor"`, which is what ij1's field holds for the life of every editor.
        """
        return self.windowTitle()

    def set_window_title(self, title):
        """setWindowTitle(String), Editor.java:279-282.

            Menus.updateWindowMenuItem(getTitle(), title);
            setTitle(title);

        `:280` renames this window's entry in the application's `Window` menu, reading the
        **old** title off the frame before `:281` moves it — so the order is load-bearing and
        is kept. `ij1/menus.py` has no `update_window_menu_item`: the `Window` menu is built
        from `WindowManager` at open time and PyFiji has no live item to rename, which is a
        gap in that module rather than in this one and is named here because a reader of
        `:280` will look for the call.
        """
        # `:280` — Menus.updateWindowMenuItem(getTitle(), title).
        self.setWindowTitle(title)                                # :281

    # -- the two ways text arrives, :284-419 --------------------------------
    def create(self, name, text):
        """create(String name, String text), Editor.java:284-355 — the method every row ends in.

        Nineteen statements, and the six committed cells of this class are made by three of
        them: the append, the rename at `:287`, and the registration the constructor already
        did. The rest decide which menus the window gets.

        **The menu decision is two tests and they are not each other's negation.**
        `ij1/editor.wants_macros_menu` is `:289-290` — the four macro extensions *or a name
        with no dot at all* — and `wants_debug_menu` is `:310`, asked only inside the first
        arm and excluding exactly `.js`, `.bsh` and `.py`. So `Untitled` gets both menus,
        `Script.js` gets Macros alone, and `My_Plugin.java` gets neither and takes `:323-324`'s
        `Compile and Run` item on the File menu instead. All three are committed cells of this
        ticket and all three are asserted.

        **`:334-339`'s `//@AutoInstall` arm is measured out rather than assumed out.** It
        fires on text starting with that string, and none of the four shipped templates and
        neither of the two empty-text rows carries it — so `installMacros`, which is a named
        absence, is unreachable from every row of `ij.plugin.NewPlugin`. `_refuse` is raised
        if a caller does reach it, because silently skipping the install would make the window
        claim an outcome it did not produce.

        **`:346-350`'s interactive arm is likewise unreachable from a row**: `INTERACTIVE_NAME`
        is `"Interactive Interpreter"` and Fiji answers that label from its own Script Editor,
        which is a different class (`new_plugin.py`'s table). The refusal names the
        interpreter, which is the mechanism, rather than this method.

        `:340-341`'s `show()` is `ui/main_window`'s — see the module docstring — and
        `:342-345`'s `dispose()` beside it is the `dontShowWindow` arm that only
        `installMacros` sets.
        """
        # `:285` — `ta.append(text)`. `appendPlainText` inserts a paragraph separator before
        # the text when the document is not empty, which `TextArea.append` does not; the
        # document is always empty here (`open:410-412` clears it and the constructor makes a
        # fresh one), so the two agree — but `insertPlainText` at the end is the statement that
        # agrees for a reason rather than by circumstance, and it is what is written.
        cursor = self.ta.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)                                   # :285
        # `:286` — IJ.isMacOSX() and IJ.wait(25). ADR 0001 pins the target at Windows.
        self.ta.moveCursor(QTextCursor.Start)                     # :287, setCaretPosition(0)
        self.set_window_title(name)                               # :288
        self.menus = ["File", "Edit", "Font", "Examples"]         # what :188-260 built
        if editor.wants_macros_menu(name):                        # :289-290
            self.menus.append("Macros")                           # :291-308
            if editor.wants_debug_menu(name):                     # :310
                self.menus.append("Debug")                        # :311-321
        else:
            # `:323-324` — the File menu grows a separator and `Compile and Run`.
            self.menus.append("File/Compile and Run")
        #: `:326-333` — the run bar's `Choice`, moved to whichever language the name's
        #: extension names. `None` when the bar is absent or no extension matches, which is
        #: `language_for`'s own answer and leaves AWT's first item selected.
        self.language = (editor.language_for(name)                # :327-333
                         if self.run_bar else None)
        if text.startswith("//@AutoInstall") and name.endswith((".ijm", ".txt")):   # :334
            editor.refuse("installer")                           # :336
        # `:340-345` — show(), the dontShowWindow dispose, and the interactive arm.
        if name == editor.INTERACTIVE_NAME:                       # :346
            editor.refuse("interpreter")                         # :347
        WindowManager.set_window(self)                            # :351
        #: `:354` — `checkForCurlyQuotes = true`, read by `textValueChanged:1063` and by
        #: nothing else. The listener is not built, so this is a flag with no reader; kept
        #: because ij1 sets it here and a reader of `:1063` is owed the write.
        self.check_for_curly_quotes = True                        # :352
        self.changes = False                                      # :353

    def create_macro(self, name, text):
        """createMacro(String,String), Editor.java:355-357 — `create(name, text)` and nothing else.

        A second public name for one method. Transcribed because it is what
        `ij.plugin.Macro_Runner` and `ij.plugin.MacroInstaller` call, so a reader following
        either lands here rather than on a method that does not exist.
        """
        self.create(name, text)                                   # :356

    def open(self, directory, name):
        """open(String dir, String name), Editor.java:389-419 — the file, then `create`.

        ij1 reads the file **line by line and appends `"\\n"` to each**, which is not the same
        as reading it whole: a file with no final newline gains one, and a file with CRLF
        endings loses the CR because `BufferedReader.readLine` strips both. Both are
        transcribed — the read is `splitlines()` and the join puts one `"\\n"` after every
        line including the last, which is exactly `sb.append(s+"\\n")` over `readLine`.

        **`:391-394`'s not-found arm is `IJ.error` and a return**, not a raise: ij1 answers a
        missing file with a message box and leaves the editor as it was. `ij1/compiler.edit`
        reaches this only through a chooser that has already picked an existing file, so the
        arm is live for `ij.io.Opener` and for a direct caller.

        `:406-409` clears a non-empty text area before `create` appends to it, which is what
        makes `create`'s append safe to write as an insert-at-end.
        """
        from pyfiji.ij1.ij import IJ

        self.path = directory + name                              # :390
        file = pathlib.Path(self.path)
        if not file.exists():                                     # :392
            IJ.error("File not found: " + self.path)              # :393
            return                                                # :394
        # `:396-405` — a BufferedReader over a FileReader, line by line. `:413-415`'s
        # `catch (Exception e) { IJ.handleException(e); return; }` is **not** transcribed as a
        # catch: `ij1/ij.py` has no exception handler and no log to write one into, so an
        # unreadable file raises here where ij1 logs and returns. Named rather than swallowed
        # — a silent return would file a shortfall as an ij1 outcome, ADR 0018 §1.
        raw = file.read_text(encoding="utf-8")                     # :397-405
        text = "".join(line + "\n" for line in raw.splitlines())  # :400-404
        if self.ta is not None and len(self.ta.toPlainText()) > 0:   # :406
            self.ta.setPlainText("")                              # :407
            # `:408` — eventCount = 0, the TextListener's counter. Not built.
        self.create(name, text)                                   # :410
        self.changes = False                                      # :411

    def display(self, title, text):
        """display(String title, String text), Editor.java:431-440 — replace, rename, front.

        The **replace** is `selectAll` then `replaceRange`, which is a document-wide
        `setPlainText` here, and it is the one path that does not go through `create` — so a
        window displayed rather than created keeps whichever menus it already had. ij1's
        callers are `ij.plugin.Compiler.showErrors:201` and `ij.plugin.Text`, neither of which
        is built; transcribed because both are named absences whose own transcriptions will call
        this method, and a method whose only caller is a refusal is still the method they call.
        """
        self.ta.setPlainText(text)                                # :432-434
        self.ta.moveCursor(QTextCursor.Start)                     # :434
        self.set_window_title(title)                              # :435
        self.changes = False                                      # :436
        # `:437-438` — if (IJ.getInstance()!=null) show(). `ui/main_window`'s, see the docstring.
        WindowManager.set_window(self)                            # :439

    # -- the text area's own surface, :420-430 and :1683-1698 ---------------
    def get_text(self):
        """getText(), Editor.java:420-425 — `""` when there is no text area.

        The null test is ij1's and is kept even though `self.ta` is never `None` here: it is
        the reason `TextWriter` and `Macro_Runner` can ask a half-built editor for its text
        without a guard of their own.
        """
        if self.ta is None:                                       # :421
            return ""                                             # :422
        return self.ta.toPlainText()                              # :424

    def get_text_area(self):
        """getTextArea(), Editor.java:427-429 — the widget itself.

        ij1 hands out the `TextArea` so that `ij.macro.Functions` can drive the caret. Kept as
        the accessor it is; what it returns here is a `QPlainTextEdit` and the module
        docstring says what that changes.
        """
        return self.ta                                            # :428

    def append(self, s):
        """append(String), Editor.java:1691-1693 — `ta.append(s)`.

        Insert-at-end rather than `appendPlainText` for `create`'s reason: AWT's `append` adds
        no separator and Qt's paragraph-appending method does.
        """
        cursor = self.ta.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(s)                                      # :1692

    def insert_text(self, text):
        """insertText(String), Editor.java:1246-1250 — three statements, and two surprises.

            if (ta==null) return;
            int start = ta.getSelectionStart( );
            ta.replaceRange("  "+text+"\n", start, start);

        **ij1 adds two spaces and a newline to whatever it is given** (`:1249`), and it inserts
        at the *selection start* with a zero-length range — so a live selection is not replaced,
        it is pushed right. Both are ij1's and both are easy to lose: a transcription that wrote
        `insert(text, start)` would look right and would produce different text.

        `ij.plugin.frame.Functions` is the caller — it inserts a macro function's signature —
        and it is a named absence, so nothing here reaches this. Transcribed for
        `new_plugin.plugin_source`'s reason: a computation below a refusal is invisible unless
        something can call it without the refusal.
        """
        if self.ta is None:                                       # :1247
            return
        cursor = self.ta.textCursor()
        start = cursor.selectionStart()                           # :1248
        cursor.setPosition(start)
        cursor.insertText("  " + text + "\n")                     # :1249
        self.ta.setTextCursor(cursor)

    # -- the file, :442-470, :1315-1344 and :1361-1375 ----------------------
    def save(self):
        """save(), Editor.java:442-470 — the text area, line by line, through a `BufferedWriter`.

            if (path==null) { saveAs(); return; }
            File f = new File(path);
            if (f.exists() && !f.canWrite()) { IJ.showMessage("Editor", "..."); return; }
            String text = ta.getText();
            char[] chars = new char[text.length()];
            text.getChars(0, text.length(), chars, 0);
            try {
                BufferedReader br = new BufferedReader(new CharArrayReader(chars));
                BufferedWriter bw = new BufferedWriter(new FileWriter(path));
                while (true) {
                    String s = br.readLine();
                    if (s==null) break;
                    bw.write(s, 0, s.length());
                    bw.newLine();
                }
                bw.close();
                IJ.showStatus(text.length()+" chars saved to " + path);
                changes = false;
            } catch (IOException e) {}

        **The round trip through a `CharArrayReader` is what rewrites the line endings**, and
        it is the whole reason this method is not `write(text)`. ij1 copies the text into a
        char array, reads it back a line at a time with `BufferedReader.readLine` — which
        accepts `\\n`, `\\r` and `\\r\\n` and keeps none of them — and writes each line with
        `bw.newLine()`, which is the *platform's* separator. So **an editor's text is
        normalised to CRLF on this desktop whatever it held**, and a file with no final
        newline gains one. `ij1/text_window.read_lines` is the same `readLine` contract on the
        reading side and is reached here rather than respelt.

        **`IJ.showStatus` reports `text.length()`, which is the length before the rewrite**
        (`:464`), so the number on the status bar is the character count of the *text area* and
        not of the file — they differ by one per line on Windows, plus one for a missing final
        newline. ij1's, and it is the only observable this method has besides the bytes.

        **The `catch (IOException e) {}` is empty** (`:468-469`), so a failed write is silent
        and `changes` stays armed — the one signal a caller gets. Transcribed as a swallow
        with the flag left alone, because `changes` *is* ij1's report.

        `:448-451`'s write-protection check is `f.exists() && !f.canWrite()`, a
        `java.io.File.canWrite` whose Python counterpart is `os.access(path, os.W_OK)`; it
        reaches `IJ.showMessage("Editor", …)`, which `ij1/ij.py` records and logs.
        """
        from pyfiji.ij1 import text_window
        from pyfiji.ij1.ij import IJ

        if self.path is None:                                     # :443
            self.save_as()                                        # :444
            return                                                # :445
        file = pathlib.Path(self.path)                            # :447
        if file.exists() and not os.access(self.path, os.W_OK):   # :448
            IJ.show_message(                                      # :449
                "Editor",
                "Unable to save because file is write-protected. \n \n" + self.path)
            return                                                # :450
        text = self.get_text()                                    # :452
        try:                                                      # :456
            payload = "".join(                                    # :458-463
                line + os.linesep for line in text_window.read_lines(text))
            file.write_bytes(payload.encode(PLATFORM_CHARSET, errors="replace"))
            IJ.show_status(f"{len(text)} chars saved to {self.path}")      # :464
            self.changes = False                                  # :465
        except OSError:                                           # :466-467
            pass                                                  # and it is empty in ij1

    def save_as(self):
        """saveAs(), Editor.java:1315-1344 — **the default directory is chosen by the suffix**.

            String name1 = getTitle();
            if (name1.indexOf(".")==-1) name1 += ".txt";
            if (defaultDir!=null && name1.endsWith(".java")
                    && !defaultDir.startsWith(Menus.getPlugInsPath()))
                defaultDir = null;
            if (defaultDir==null)
                defaultDir = name1.endsWith(".txt")||name1.endsWith(".ijm")
                             ? Menus.getMacrosPath() : Menus.getPlugInsPath();
            SaveDialog sd = new SaveDialog("Save As...", defaultDir, name1, null);
            ...

        **`defaultDir` is a static of `ij1/editor.py` and this method writes it twice**:
        `:1320` can null it and `:1337`'s `setDefaultDirectory(dir)` puts the chooser's answer
        back, so where the *next* editor offers to save is decided by where this one did. The
        middle arm is the one worth reading: a window whose title ends `.java` and whose
        remembered directory is **not** under `plugins/` has that directory thrown away, so a
        plugin cannot be saved next to the last macro by accident.

        **`Menus.getPlugInsPath()` can be null and `String.startsWith(null)` throws.** That is
        ij1's, on an install with no plugins directory, and it is a `TypeError` here for the
        same three conjuncts. Transcribed rather than guarded: a guard would be this port
        inventing an arm, and `menus.plugins_path()` answers `None` only before
        `setup_plugins_and_macros_paths` has run.

        **The chooser is the four-argument constructor** (`:1327`), which is
        `save_dialog.SaveDialog.with_default_dir` and **not** the three-argument one — so it
        reads no `OpenDialog.getDefaultDirectory()`, writes none back, and puts no title on the
        status bar ahead of the dialog. Its extension argument is `null`, which is the only
        `SaveDialog` call in this tree that passes one.

        `:1340-1341`'s `Recorder.record("saveAs", "Text", path)` is not transcribed — no macro
        recorder — and `:1338-1339`'s `Prefs.set(DEFAULT_DIR, defaultDir)` has no counterpart
        either: `ij1/editor.DEFAULT_DIR_KEY` is declared and **not read**, which is that
        module's own ruling on all six of its preference names.
        """
        from pyfiji.ij1 import menus
        from pyfiji.ij1.save_dialog import SaveDialog

        name1 = self.get_title()                                  # :1316
        if "." not in name1:                                      # :1317
            name1 += ".txt"
        default_dir = editor.default_directory()                  # :1318, the static
        if (default_dir is not None and name1.endswith(".java")    # :1318
                and not default_dir.startswith(menus.plugins_path())):
            default_dir = None                                    # :1319
            editor.set_default_dir(None)
        if default_dir is None:                                   # :1321
            if name1.endswith(".txt") or name1.endswith(".ijm"):  # :1322
                default_dir = menus.macros_path()                 # :1323
            else:
                default_dir = menus.plugins_path()                # :1325
            editor.set_default_dir(default_dir)
        sd = SaveDialog.with_default_dir(                         # :1327
            "Save As...", default_dir, name1, None)
        name2 = sd.get_file_name()                                # :1328
        directory = sd.get_directory()                            # :1329
        if name2 is not None:                                     # :1330
            if name2.endswith(".java"):                           # :1331
                self.update_class_name(name1, name2)              # :1332
            self.path = directory + name2                         # :1333
            self.save()                                           # :1334
            self.changes = False                                  # :1335
            self.set_window_title(name2)                          # :1336
            editor.set_default_directory(directory)               # :1337
            # `:1338-1339` Prefs.set(DEFAULT_DIR, defaultDir) — see the docstring.
            # `:1340-1341` Recorder.record("saveAs", "Text", path) — no recorder here.

    def update_class_name(self, old_name, new_name):
        """updateClassName(String,String), Editor.java:1361-1375 — **it edits the source.**

            if (newName.indexOf("_")<0)
                IJ.showMessage("Plugin Editor", "Plugins without an underscore ...");
            if (oldName.equals(newName) || !oldName.endsWith(".java") || !newName.endsWith(".java"))
                return;
            oldName = oldName.substring(0,oldName.length()-5);
            newName = newName.substring(0,newName.length()-5);
            String text1 = ta.getText();
            int index = text1.indexOf("public class "+oldName);
            if (index<0) return;
            String text2 = text1.substring(0,index+13)+newName
                           +text1.substring(index+13+oldName.length(),text1.length());
            ta.setText(text2);

        **The message box at `:1362-1364` is above the guard that returns**, so a file saved
        as `Foo.java` with no underscore gets the warning even when nothing is renamed — and a
        file saved as `Foo.txt` gets it too, because `saveAs:1331` only calls this when the
        *new* name ends `.java` and this method re-tests both. One warning, two guards, and
        they are in that order.

        **`index+13` is `"public class "`'s length spelled as a number** (`:1373`), twice in
        one expression. Kept as the literal it is with the string beside it, because a reader
        checking the arithmetic needs to see both; `CLASS_DECLARATION` below is the string and
        `len()` is where the 13 comes from here.

        Only the **first** `public class <old>` is renamed, and only if the text has one.
        """
        from pyfiji.ij1.ij import IJ

        if "_" not in new_name:                                   # :1362
            IJ.show_message(                                      # :1363-1364
                "Plugin Editor",
                "Plugins without an underscore in their name will not\n"
                "be automatically installed when ImageJ is restarted.")
        if (old_name == new_name or not old_name.endswith(".java")    # :1365
                or not new_name.endswith(".java")):
            return                                                # :1366
        old_name = old_name[:-5]                                  # :1367
        new_name = new_name[:-5]                                  # :1368
        text1 = self.get_text()                                   # :1369
        index = text1.find(CLASS_DECLARATION + old_name)          # :1370
        if index < 0:                                             # :1371
            return                                                # :1372
        head = index + len(CLASS_DECLARATION)                     # :1373, index+13
        text2 = text1[:head] + new_name + text1[head + len(old_name):]
        self.ta.setPlainText(text2)                               # :1374

    def get_font_size(self):
        """getFontSize(), Editor.java:1687-1689 — `sizes[fontSizeIndex]`.

        16 on every editor this port opens, because `fontSizeIndex` is the preference read
        `ij1/editor.py`'s docstring rules on and 6 is its default.
        """
        return editor.SIZES[self.font_size_index]                 # :1688

    def set_is_macro_window(self, mw):
        """setIsMacroWindow(boolean), Editor.java:1695-1697 — one assignment.

        `ij.plugin.MacroInstaller` is the caller and it is a named absence, so nothing here
        sets it. Transcribed because the field it writes is read by `runMacro:1152` and a
        reader of that arm needs to find the writer.
        """
        self.is_macro_window = mw                                 # :1696

    def file_changed(self):
        """fileChanged(), Editor.java:1804-1806 — `return changes`.

        ij1's callers are outside this class (`ij.plugin.frame.Functions`), and `changes` is
        false on every editor this port opens because the `TextListener` that would set it is
        not built. Named rather than dropped: a method that is constant *because a listener is
        missing* is a different thing from a method that is constant.
        """
        return self.changes                                       # :1805

    # -- the two PlugInFrame methods ij1 overrides, :1285-1313 --------------
    def window_activated(self):
        """windowActivated(WindowEvent), Editor.java:1285-1290 — **overrides `PlugInFrame`**.

            if (IJ.debugMode) IJ.log("Editor.windowActivated");
            WindowManager.setWindow(this);
            instance = this;

        The superclass makes the first of those two statements and this class adds the static.
        `super().window_activated()` rather than a second `set_window` call, so the two files
        cannot drift; ij1 repeats the statement because Java has no way not to.
        """
        # `:1286` — IJ.debugMode logging. `ij1/ij.py` has `debug_mode` and no editor logs it.
        super().window_activated()                                # :1287
        editor.set_instance(self)                                 # :1288

    def close(self):
        """close(), Editor.java:1292-1313 — **overrides `PlugInFrame`**, and its own javadoc says so.

        Twenty-two lines, of which this port reaches the second half. The first half is the
        save prompt:

            if (!getTitle().equals("Errors") && changes && !IJ.isMacro() && ij!=null
                    && !ij.quittingViaMacro()) { ... YesNoCancelDialog ... }

        and it is unreachable here for a reason that is **not** the absent dialog: `changes`
        is the second conjunct and it is false on every editor this port opens, because the
        `TextListener` that sets it (`textValueChanged:1061-1085`) is not built. So the arm is
        skipped by ij1's own condition rather than by a port decision — which is the
        distinction ADR 0018 §1 draws, and it is the opposite of `ij1/ij.py`'s `ij!=null`
        reading at `TextWindow.saveContents:350`, where the conjunct that decides is the one
        this port answers with the literal null. Two save prompts, two reasons they do not
        fire, and only one of them is about the missing form.

        `dispose()` and `WindowManager.removeWindow(this)` are `PlugInFrame.close`'s two
        statements, so `super().close()` makes them; the four that follow are this class's.
        """
        # `:1293-1302` — the save prompt. See the docstring: `changes` is false, so ij1's own
        # condition takes the no-prompt arm and the YesNoCancelDialog is not reached.
        super().close()                                           # :1305-1306
        editor.window_closed()                                    # :1307
        editor.set_instance(None)                                 # :1308
        self.changes = False                                      # :1309
        # `:1310-1311` — functionFinder.close(), the second window `showMacroFunctions` opens.
        # A named absence; there is never one to close.

    # -- the bar and the font, declared rather than drawn --------------------
    def _add_menu_bar(self, options):
        """addMenuBar(int), Editor.java:188-260 — **declared, not built.**

        `ij1/editor.MENU_CENSUS` is the forty-five items and what each would need, and
        `ui/text_window._add_menu_bar` is the precedent with its reason: every item is an
        `actionPerformed` arm and `actionPerformed:843-958` is almost entirely below the seven
        mechanisms `ij1/editor.NOT_TRANSCRIBED` names. A bar of forty-five dead items is a stub
        that satisfies the eye, which is exactly what this repo's no-placeholder rule is about.

        **`options&MENU_BAR` decides whether the bar is attached at all** (`:243-244`), and the
        three menus above that line are built either way — ij1 constructs `fileMenu`,
        `editMenu` and the `MenuBar` and then only *maybe* calls `setMenuBar(mb)`. So an editor
        opened without the bit still has the menus as objects, which is what lets
        `create:323-324` add `Compile and Run` to a `fileMenu` nobody can click. That is why
        `self.menus` below is set by `create` for every window rather than guarded on the bit,
        and why the bit is recorded as its own field.

        `:250-251`'s `monospaced` CheckboxMenuItem reads `options&MONOSPACED` on top of
        the preference, which is the one place the fourth bit is read.
        """
        #: `:252` — whether `setMenuBar(mb)` was called. The three menus exist either way.
        self.menu_bar = (options & editor.MENU_BAR) != 0          # :243-244
        #: `:246-248` — the Font menu's checkbox, `Prefs.get(FONT_MONO, false)` ORed with the
        #: `MONOSPACED` bit. The preference is the default `ij1/editor.py` rules on.
        self.monospaced = (editor.DEFAULT_MONOSPACED_PREF
                           or (options & editor.MONOSPACED) != 0)   # :250-251

    def _set_font(self):
        """setFont(), Editor.java:1675-1677 — one face at one size, and both are defaults.

        ij1 picks the face in `getFontName:1679-1681` — `monospaced.getState()?"Monospaced":
        "SansSerif"` — and the size out of `sizes[fontSizeIndex]`; the checkbox is the
        preference this port reads as its default, so the face is `SansSerif` and the size is 16
        on every editor here. `ui/fonts.ij_font` is the same accessor
        `ui/text_window._set_font` uses.

        **Not `setFont(Font)` at `:1683-1685`**, which is a different method with the same name:
        that one is the public setter a caller hands a font to, and this one is the private
        no-argument `setFont()` the constructor and the Font menu call.
        """
        self.ta.setFont(ij_font(editor.SIZES[self.font_size_index]))

    def position_window(self):
        """positionWindow(), Editor.java:262-277 — the arithmetic is `ij1/editor`'s.

        This method is the two `Dimension`s: `IJ.getScreenSize()`, which has no counterpart in
        `ij1/` because that package names no toolkit, and `getSize()`, which is the widget's
        own. `ij1/editor.position_window` is everything between, including the three statics
        the cascade walks.

        **`sizeHint()` and not `size()`**, because ij1 calls this after `pack()` (`:168-170`)
        and a Qt widget that has never been shown reports its layout's preferred size through
        the hint. `:265`'s `window.width==0` guard is therefore still live: a widget with no
        screen to ask returns a null size and this returns without moving anything.

        **`QGuiApplication.primaryScreen()` and not `QWidget.screen()`**, which is not a style
        preference. `QWidget.screen()` on a top-level widget that has never been shown asks the
        window handle this widget does not have, and in PySide6 6.x that is an access violation
        rather than a null — the interpreter dies with no traceback, which is the failure mode
        `tests/conftest.py`'s `app` fixture paragraph already warns about from the other end.
        `IJ.getScreenSize()` is `Toolkit.getDefaultToolkit().getScreenSize()`, a *display*
        fact and not a window's, so the primary screen is also the closer reading.
        """
        screen = QGuiApplication.primaryScreen()
        if screen is None:                                        # :263, IJ.getScreenSize()
            return
        available = screen.availableGeometry()
        hint = self.sizeHint()
        location = editor.position_window(
            (available.width(), available.height()),               # :263
            (hint.width(), hint.height()))                         # :264
        if location is not None:                                   # :265-266
            self.move(*location)                                   # :274
