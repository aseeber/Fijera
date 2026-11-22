"""TRANSCRIPTION — ij/plugin/Memory.java, `Edit > Options > Memory & Threads...`.

164 lines, one menu row (`Memory & Threads...`, `IJ_Props.txt:107`). Presents the
dialog for `Maximum memory:` (MB), `Parallel threads:` (`Prefs.getThreads()`),
`Keep multiple undo buffers` (`Prefs.keepUndoBuffers`), and `Run garbage collector
on status bar click` (`!Prefs.noClickToGC`).

In ImageJ 1.x, changing `Maximum memory:` rewrites the JVM `-Xmx` flag in
`ImageJ.cfg` (or `Info.plist` on macOS). Python has no JVM heap launcher file and
PyFiji never writes into `C:\\Utility\\Fiji.app` or `~/.imagej/IJ_Prefs.txt`; the
configured limit is instead recorded in module state (`get_memory_setting()`) while
`Prefs.threads`, `Prefs.keepUndoBuffers`, and `Prefs.noClickToGC` update in-session
preferences cleanly.
"""
from __future__ import annotations

import math

#: `Prefs.NO_CLICK_TO_GC` (`Prefs.java:50`), bit 28 of `prefs.OPTIONS`.
NO_CLICK_TO_GC_MASK = 1 << 28

#: Configured maximum memory limit in bytes (`Memory.getMemorySetting()`), 0 until set.
_memory_setting_bytes: int = 0


def _java_int(value: float) -> int:
    """Java `(int)(double)` narrowing cast, turning NaN into 0."""
    if math.isnan(value):
        return 0
    if value >= 2147483647.0:
        return 2147483647
    if value <= -2147483648.0:
        return -2147483648
    return int(value)


def _get_option_bit(word_key, mask: int) -> bool:
    from pyfiji.ij1 import prefs

    return bool(prefs.get(word_key) & mask)


def _set_option_bit(word_key, mask: int, value: bool) -> None:
    from pyfiji.ij1 import prefs

    word = prefs.get(word_key)
    if value:
        word |= mask
    else:
        word &= ~mask
    prefs.set(word_key, word)


def _set_threads(n: int) -> None:
    """`Prefs.setThreads(int)`, `Prefs.java:702-705`."""
    from pyfiji.ij1 import prefs

    if n < 1:                                                      # Prefs.java:703
        n = 1
    prefs.set(prefs.THREADS, int(n))                               # Prefs.java:704


def max_memory() -> int:
    """`Memory.maxMemory()`, `Memory.java:160-162` — physical RAM ceiling in bytes."""
    from pyfiji.ij1 import ij

    return ij.max_memory()                                         # :161


def current_memory() -> int:
    """`IJ.currentMemory()`, `IJ.java:942-946` — process resident working set in bytes."""
    from pyfiji.ij1 import ij

    return ij.current_memory()


def get_memory_setting() -> int:
    """`Memory.getMemorySetting()`, `Memory.java:91-104` — configured limit in bytes.

    Returns 0 until configured in this session; PyFiji does not read or modify
    `ImageJ.cfg` or `Info.plist` on disk.
    """
    return _memory_setting_bytes                                   # :103


def reset() -> None:
    """Clear the in-session memory setting for test isolation."""
    global _memory_setting_bytes

    _memory_setting_bytes = 0


class Memory:
    """`ij.plugin.Memory`, `Memory.java:9-164`."""

    def run(self, arg: str = "") -> None:
        """`Memory.run(String)`, `Memory.java:16-20`."""
        self.change_memory_allocation()                            # :17

    def change_memory_allocation(self) -> None:
        """`Memory.changeMemoryAllocation()`, `Memory.java:22-89`."""
        global _memory_setting_bytes

        from pyfiji.ij1 import prefs
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.ij import IJ, URL2

        max_memory()                                               # :23 — IJ.maxMemory()
        max_mb = int(get_memory_setting() // 1048576)              # :24
        if max_mb == 0:                                            # :26
            max_mb = int(max_memory() // 1048576)
        title = "Memory " + ("(64-bit)" if IJ.is_64_bit() else "(32-bit)")  # :27
        gd = GenericDialog(title)                                  # :28
        gd.add_numeric_field("Maximum memory:", max_mb, 0, 6, "MB")  # :29
        gd.add_numeric_field("Parallel threads:", prefs.get_threads(), 0, 6, "")  # :30
        gd.set_insets(12, 0, 0)                                    # :31
        gd.add_checkbox(                                           # :32
            "Keep multiple undo buffers",
            _get_option_bit(prefs.OPTIONS, prefs.KEEP_UNDO_BUFFERS_BIT.mask),
        )
        gd.set_insets(12, 0, 0)                                    # :33
        gd.add_checkbox(                                           # :34
            "Run garbage collector on status bar click",
            not _get_option_bit(prefs.OPTIONS, NO_CLICK_TO_GC_MASK),
        )
        gd.add_help(URL2 + "/docs/menus/edit.html#memory")         # :35
        gd.show_dialog()                                           # :36
        if gd.was_canceled:                                        # :37
            return
        max2 = _java_int(gd.get_next_number())                     # :38
        threads = _java_int(gd.get_next_number())                  # :39
        keep_undo = gd.get_next_boolean()                          # :40
        run_gc = gd.get_next_boolean()                             # :41
        if gd.invalid_number:                                      # :42
            IJ.show_message("Memory", "The number entered was invalid.")  # :43
            return                                                 # :44
        _set_threads(threads)                                      # :39
        _set_option_bit(prefs.OPTIONS, prefs.KEEP_UNDO_BUFFERS_BIT.mask, keep_undo)  # :40
        _set_option_bit(prefs.OPTIONS, NO_CLICK_TO_GC_MASK, not run_gc)  # :41
        if IJ.is_mac_osx() and max2 < 256:                         # :48-49
            max2 = 256
        elif max2 < 32:                                            # :50-51
            max2 = 32
        if max2 == max_mb:                                         # :52
            return
        limit = 1600 if IJ.is_windows() else 1700                  # :53
        if max2 >= limit and not IJ.is_64_bit():                   # :55
            if not IJ.show_message_with_cancel(                    # :56-63
                title,
                "Note: setting the memory limit to a value\n"
                + f"greater than {limit}MB on a 32-bit system\n"
                + "may cause ImageJ to fail to start. The title of\n"
                + "the Edit>Options>Memory & Threads dialog\n"
                + 'box changes to "Memory (64-bit)" when ImageJ\n'
                + "is running on a 64-bit version of Java.",
            ):
                return
        # :65-89 — JVM `ImageJ.cfg` / `Info.plist` `-Xmx` rewrite and restart notice are
        # JVM-specific and skipped in Python (PyFiji never modifies Fiji's install or
        # `IJ_Prefs.txt`); record the configured limit in session state instead.
        _memory_setting_bytes = int(max2) * 1048576

    def get_memory_setting(self) -> int:
        """`Memory.getMemorySetting()`, `Memory.java:91-104`."""
        return get_memory_setting()

    def max_memory(self) -> int:
        """`Memory.maxMemory()`, `Memory.java:160-162`."""
        return max_memory()

    def current_memory(self) -> int:
        """`IJ.currentMemory()`, `IJ.java:942-946`."""
        return current_memory()


MENU_ROWS = {"Memory & Threads...": ""}
MENU_COMMAND = Memory
