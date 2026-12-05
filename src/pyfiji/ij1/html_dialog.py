"""TRANSCRIPTION — ij/gui/HTMLDialog.java (`ij.gui.HTMLDialog`), modal or non-modal HTML dialog.

154 lines of `javax.swing.JDialog` + `JEditorPane` (`HTMLDialog.java:17-154`) that ImageJ uses
to show HTML-formatted messages and help panels (`IJ.showMessage`, `GenericDialog.showHelp`,
`Channels` Help, and macros/plugins calling `new HTMLDialog(...)`).

HEADLESS-SAFE TRANSCRIPTION AND `ui/html_dialog` SEAM
====================================================
`HTMLDialog` lives in `ij1/` with zero `PySide6` imports: constructing one records the
instance in module-level `OPENED`, registers non-modal dialogs with `WindowManager` (`:81-82`),
and invokes `show_listener(self)` only when a UI host has installed one (`ui/html_dialog.install()`).
In headless runs and tests (`show_listener is None`), constructors never block or require Qt.

NAMED ABSENCES
==============
- `:39-40, 94` (`Java2.getLookAndFeel` / `setSystemLookAndFeel`): Swing look-and-feel swap;
  not applicable outside Swing.
- `:103, 116` (`IJ.setKeyDown(keyCode)` / `IJ.setKeyUp(keyCode)`): key-state tracking store is
  not held in PyFiji (same ruling as `ij1/yes_no_cancel_dialog.py`).
- `:132-133` (`new MacroRunner("run('URL...', 'url='+url);")`): dispatched directly as
  `IJ.run("URL...", f"url={url}")` because `MacroRunner` runs the same command through `IJ.run`.
"""
from __future__ import annotations

from pyfiji.ij1 import clipboard, window_manager

# Key codes matching `java.awt.event.KeyEvent` used by `HTMLDialog.java:104-111`.
VK_ENTER = 10
VK_ESCAPE = 27
VK_C = 67
VK_W = 87

#: Headless record of every `HTMLDialog` constructed since the last `reset()`.
OPENED: list[HTMLDialog] = []

#: UI hook installed by `ui/html_dialog.install()`. `None` in headless mode.
show_listener = None


class HTMLDialog:
    """`ij.gui.HTMLDialog` (`HTMLDialog.java:17-154`)."""

    #: Marker read by `WindowManager.close_all_windows` (`WindowManager.java:480`).
    IS_AWT_DIALOG = True

    def __init__(
        self,
        title_or_parent: object,
        message_or_title: str | None = None,
        message_or_modal: str | bool | None = None,
        *,
        modal: bool = True,
    ):
        """Transcribe the three `HTMLDialog` constructors (`HTMLDialog.java:22-36`)."""
        if message_or_modal is not None and not isinstance(message_or_modal, bool):
            # `HTMLDialog(Dialog parent, String title, String message)` (`:27-30`)
            self.parent = title_or_parent
            self.title = "" if message_or_title is None else str(message_or_title)
            raw_message = message_or_modal
            self.modal = True
        else:
            # `HTMLDialog(String title, String message)` (`:22-25`) or
            # `HTMLDialog(String title, String message, boolean modal)` (`:32-36`)
            self.parent = None
            self.title = "" if title_or_parent is None else str(title_or_parent)
            raw_message = message_or_title
            if isinstance(message_or_modal, bool):
                self.modal = message_or_modal
            else:
                self.modal = bool(modal)

        self.message = "" if raw_message is None else str(raw_message)  # :43
        self._escape_pressed = False                                    # :18
        self.disposed = False
        self.disposer = None
        self.scroll_reference: str | None = None
        self.copied_text: str | None = None
        self.selected_text = ""

        if not self.modal:                                              # :81
            window_manager.WindowManager.add_window(self)               # :82

        OPENED.append(self)
        if show_listener is not None:                                   # :83, :93
            show_listener(self)

    def get_title(self) -> str:
        """Return the dialog title (`Dialog.getTitle`)."""
        return self.title

    def getTitle(self) -> str:
        """Java-style alias for `get_title`."""
        return self.title

    def get_message(self) -> str:
        """Return the HTML message text (`HTMLDialog.java:43, 53`)."""
        return self.message

    def action_performed(self, _event=None) -> None:
        """OK button action (`HTMLDialog.java:97-99`)."""
        self.dispose()                                                  # :98

    def key_pressed(self, key_code: int, selected_text: str | None = None) -> None:
        """Handle `VK_C`, `VK_ENTER`, `VK_W`, and `VK_ESCAPE` (`HTMLDialog.java:101-112`)."""
        self._escape_pressed = key_code == VK_ESCAPE                    # :104
        if key_code == VK_C:                                            # :105
            text = self.selected_text if selected_text is None else selected_text
            if not text:                                                # :106
                text = self.message                                     # :107
            clipboard.copy_text(text)                                   # :108
            self.copied_text = text
            self.selected_text = ""                                     # :109
        elif key_code == VK_ENTER or key_code == VK_W or self._escape_pressed:  # :110
            self.dispose()                                              # :111

    def key_released(self, _key_code: int) -> None:
        """`HTMLDialog.keyReleased` (`HTMLDialog.java:114-117`); `IJ.setKeyUp` is absent."""

    def escape_pressed(self) -> bool:
        """Return whether Escape was pressed (`HTMLDialog.java:121-123`)."""
        return self._escape_pressed                                     # :122

    def escapePressed(self) -> bool:
        """Java-style alias for `escape_pressed` (`HTMLDialog.java:121`)."""
        return self._escape_pressed

    def hyperlink_update(self, url: str | None, event_type: str = "ACTIVATED") -> None:
        """Handle clicked links (`HTMLDialog.java:125-136`)."""
        if event_type != "ACTIVATED":                                   # :126
            return
        if url is None:                                                 # :128
            return
        if url.startswith("#"):                                         # :129
            self.scroll_reference = url[1:]                             # :130
            return
        from pyfiji.ij1.ij import IJ

        IJ.run("URL...", f"url={url}")                                  # :132-133

    def dispose(self) -> None:
        """Dispose the dialog and unregister non-modal dialogs (`HTMLDialog.java:138-141`)."""
        if not self.disposed:
            self.disposed = True
            if self.disposer is not None:
                self.disposer()                                         # :139
        if not self.modal:                                              # :140
            window_manager.WindowManager.remove_window(self)            # :140

    def close(self) -> None:
        """Close the dialog when `WindowManager.close_all_windows` sweeps."""
        self.dispose()

    def window_closing(self) -> None:
        """Window close-box handler (`HTMLDialog.java:143-145`)."""
        self.dispose()                                                  # :144


def install(opener) -> None:
    """Install the UI opener callback used when a Qt window host is active."""
    global show_listener
    show_listener = opener


def reset(*, clear_listener: bool = True) -> None:
    """Reset recorded headless dialogs (and optionally clear `show_listener`) for tests."""
    global show_listener
    OPENED.clear()
    if clear_listener:
        show_listener = None
