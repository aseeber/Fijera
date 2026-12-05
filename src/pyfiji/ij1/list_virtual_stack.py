"""TRANSCRIPTION — ij/plugin/ListVirtualStack.java, `File > Import > Stack From List...`.

222 lines, one row, and `extends VirtualStack` — so `getProcessor`, `getSize`,
`getSliceLabel`, `deleteSlice` and `reduce` (`:128-220`) are the stack's own interface and
not the row's. **The row's whole recorded behaviour is `run`'s first eleven lines**, and
they stop before the stack exists.

WHAT THE COMMITTED CELL REACHES, AND THE FILE IT WAS HANDED
===========================================================
`docs/wayfinder/command-effects.tsv:56`, both specimens:

    outcome=THREW
    log=none>Stack From List: The first file on the list does not exist: \\n   \\n
        MM * þ ’ <nbsp> @ ImageJ=1.54p
    threw=java.lang.RuntimeException: Macro canceled

The reference hands every `File ▸ Import` row `path=<tmp>/o.tif`
(`tools/command_effects.js:517`), a 224-byte TIFF, and this class reads it as **a list of
file paths**: `open` (`:94-117`) takes `readLine`'s first line — the 158 bytes before the
file's first `0x0A`, which lands just past the `ImageJ=1.54p` in the ImageDescription tag —
and `:39-42` reports that no such file exists, echoing the line into the message. So the
cell grades the list reader, the `exists` test, `IJ.error`'s macro arm and its abort, and
grades nothing about a stack.

**THIS IS THE ROW THAT MEASURES THE CHARSET FOR THE WHOLE SUBMENU.** `new FileReader(file)`
(`:100`) decodes with the platform default, and the echoed line is the only place in
`command-effects.tsv` where a byte above 127 from one of these files reaches a recorded
string: the file's `0xFE` and `0x92` come back as `þ` (U+00FE) and `’` (U+2019), and
**U+2019 for `0x92` is windows-1252's mapping and no other candidate's** — `ISO-8859-1`
gives U+0092 and `UTF-8` gives U+FFFD. `text_reader.REFERENCE_CHARSET` is that reading, and
`text_reader`'s own cell could not have taken it: all three charsets reach its message.

`docs/wayfinder/macro-fork.tsv:56` marks this row **`refused`** — the only one of the seven
— because its fork is `checkbox+open-dialog` and the reference left `Use Virtual Stack`
unticked where a click gets the shipped default. That verdict is about the *stack* arm below
and not about the eleven lines above it, which no checkbox reaches.

WHAT IS TRANSCRIBED
===================
All of `ListVirtualStack.java:13-222` is transcribed: `open_url` (via
`opener.url_bytes`), `ListVirtualStack` as a `VirtualStack` subclass (`get_processor`,
`get_size`, `get_slice_label`, `get_width`, `get_height`, `delete_slice`, `reduce`),
`show_dialog` (with the `virtual` static checkbox), `convert_to_real_stack`, and `run`.
"""
from __future__ import annotations

import io
import os

import numpy as np

from pyfiji.ij1 import ij as ij_module, image_processor, type_converter
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, DTYPE, GRAY8, GRAY16,
                                   GRAY32, ArrayPlanes, ImagePlus, Lut)
from pyfiji.ij1.image_stack import Stack
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.text_reader import default_charset
from pyfiji.ij1.virtual_stack import TYPE_FOR_BIT_DEPTH, VirtualStack
from pyfiji.ij1.window_manager import WindowManager

#: `IJ.error`'s title on three of this class's four messages, `:34`, `:40`, `:122`. The
#: fourth (`:114`) has none — see `open`.
ERROR_TITLE = "Stack From List"

#: `:40`'s body, with the two-newline gap ij1 writes between the sentence and the path.
#: `\n \n` is a newline, a space and a newline, which is what the reference's own escaping
#: renders as ` \\n   \\n ` in the cell.
MISSING_FIRST_FILE = "The first file on the list does not exist:\n \n"

#: `:34`'s body, for a list file that held no usable line at all.
EMPTY_LIST = "The file path list is empty"

#: `OpenDialog("Open Image List", arg)`, `:22` — the title, which is also the macro key
#: `OpenDialog` looks for before it falls back to `path=`.
DIALOG_TITLE = "Open Image List"

#: `:37`'s prefix. `startsWith("http://")` and not `https`, so a list of secure URLs takes
#: the `exists` branch and fails on every entry — ij1's, unchanged.
URL_PREFIX = "http://"


def file_exists(path):
    """`new File(list[0]).exists()`, ListVirtualStack.java:38-39.

    A function because Python and Java disagree about what a path *is*, on exactly the
    string the committed cell puts here. `File.exists()` answers **false** for a name the
    filesystem cannot hold; `os.path.exists` raises `ValueError: embedded null byte` for
    one, and the cell's line 1 is 158 bytes of TIFF header with sixty-odd NULs in it. So
    the raise is ij1's `false`, and without this the row would end in a Python traceback
    where Fiji logs a sentence.
    """
    try:
        return os.path.exists(path)                           # :39
    except ValueError:
        return False


def open_list(path, charset=None):
    """open(String), ListVirtualStack.java:94-117 — the list file's leading lines.

        while (true) {
            String s = r.readLine();
            if (s==null || s.equals("") || s.startsWith(" ")) break;
            else v.addElement(s);
        }

    **The loop breaks and never continues**, so the list is the file's leading run of
    non-empty lines that do not start with a space — one blank line ends it and everything
    after is dropped in silence. A tab-indented line is kept, because the test is a space.

    `readLine`'s line endings are Java's three: `\\n`, `\\r` and `\\r\\n`, which is what
    `io.open(..., newline=None)` gives with universal newlines, and the decode is
    `FileReader`'s platform default — `text_reader.default_charset`, whose measurement this
    row is (see the module docstring).

    The `catch (Exception e)` at `:113-115` is `IJ.error` with **no title**, and its message
    is built as `"Open List Error \\n\\"" + e.getMessage() + "\\"\\n"` — so the quotes and
    the newlines are in the body and the Log line carries no `Title: ` prefix at all. That
    asymmetry with this class's other three messages is ij1's.
    """
    if path.startswith(URL_PREFIX):                           # :95
        return open_url(path)                                 # :96
    entries = []                                              # :97
    try:
        with io.open(path, "r", encoding=charset or default_charset(),
                     errors="replace", newline=None) as stream:            # :100
            while True:                                       # :101
                line = stream.readline()                      # :102
                if line == "":                                # readLine's null at EOF
                    break                                     # :104
                line = line.rstrip("\n").rstrip("\r")
                if line == "" or line.startswith(" "):         # :103
                    break                                     # :104
                entries.append(line)                          # :106
        return tuple(entries)                                 # :109-111
    except OSError as exc:                                    # :113
        IJ.error("Open List Error \n\"" + str(exc) + "\"\n")  # :114
        return None                                           # :116


def open_url(url):
    """openUrl(String), ListVirtualStack.java:119-126.

    Reads the list over HTTP via `opener.url_bytes` (reproducing `IJ.openUrlAsString`,
    `IJ.java:2009-2036`, and `Tools.split(str, "\\n")`, `Tools.java:250-280`).
    """
    from pyfiji.ij1 import opener

    resolved = opener.update_url(url).replace(" ", "%20")       # IJ.java:2011, 2014
    try:
        raw = opener.url_bytes(resolved)                        # IJ.java:2017-2028
    except Exception as exc:                                    # IJ.java:2029-2030
        content = f"<Error: {exc}>"
    else:
        if len(raw) > 5242880:                                  # IJ.java:2020-2021
            content = "<Error: file is larger than 5MB>"
        else:
            content = raw.decode("utf-8", errors="replace")     # IJ.java:2023
    if content.startswith("<Error: "):                         # :121
        IJ.error(ERROR_TITLE, content)                          # :122
        return None                                             # :123
    return tuple(content.splitlines())                          # :125


def reset():
    """Reset the `virtual` static to ij1's initial `False` for test isolation."""
    ListVirtualStack.virtual = False


class ListVirtualStack(VirtualStack):
    """ListVirtualStack, ListVirtualStack.java:13-222. `PlugIn` **and** `VirtualStack`.

    `virtual` is `static` in ij1 (`:14`), so the checkbox's answer outlives the plugin
    instance and the *next* click's dialog opens with the last one's choice.
    """

    #: `private static boolean virtual`, `:14`.
    virtual = False

    def __init__(self):
        super().__init__()
        self.list = None                                      # :15
        self.labels = None                                    # :16
        self.n_images = 0                                     # :17
        self.image_width = 0                                  # :18
        self.image_height = 0                                 # :18
        self.imp2 = None                                      # :19

    def run(self, arg):
        """run(String), ListVirtualStack.java:21-57."""
        od = OpenDialog(DIALOG_TITLE, arg)                    # :22
        name = od.get_file_name()                             # :23
        if name is None:                                      # :24
            return
        directory = od.get_directory()                        # :25
        entries = open_list(directory + name)                 # :27
        if entries is None:                                   # :28
            return
        self.list = list(entries)
        self.n_images = len(self.list)                        # :29
        self.labels = [None] * self.n_images                  # :30
        if len(self.list) == 0:                               # :33
            IJ.error(ERROR_TITLE, EMPTY_LIST)                 # :34
            return                                            # :35
        if not self.list[0].startswith(URL_PREFIX):           # :37
            if not file_exists(self.list[0]):                 # :38-39
                IJ.error(ERROR_TITLE, MISSING_FIRST_FILE + self.list[0])   # :40
                return                                        # :41
        imp = IJ.open_image(self.list[0])                     # :44
        if imp is None:                                       # :45
            return
        self.image_width = imp.width                          # :46
        self.image_height = imp.height                        # :47
        self.set_bit_depth(imp.bit_depth())                   # :48
        if not self.show_dialog(imp):                         # :50
            return
        if not ListVirtualStack.virtual:                      # :51
            stack = self.convert_to_real_stack(imp)           # :52
            volume = stack.volume()
            luts = None if stack.palette is None else [Lut(stack.palette)]
            imp2 = ImagePlus(
                name,
                ArrayPlanes(volume.reshape(1, stack.size(), 1, stack.height, stack.width)),
                stack.image_type,
                luts=luts,
            )                                                 # :53
            if any(label is not None for label in stack.labels):
                imp2.slice_labels = list(stack.labels)
        else:
            ip1 = self.get_processor(1)                       # ImagePlus.java:846
            self._derived_type = ip1.image_type
            luts = None if ip1.palette is None else [Lut(ip1.palette)]
            imp2 = ImagePlus(name, self, ip1.image_type, luts=luts)   # :53
        self.imp2 = imp2
        self.imp2.set_calibration(imp.calibration)            # :54
        self.imp2.file_info = imp.original_file_info()        # :55
        self.imp2.show()                                      # :56

    def show_dialog(self, imp):
        """showDialog(ImagePlus), ListVirtualStack.java:59-79."""
        bytes_per_pixel = 1                                   # :60
        itype = imp.image_type                                # :61
        if itype == GRAY16:                                   # :62-63
            bytes_per_pixel = 2
        elif itype in (COLOR_RGB, GRAY32):                    # :64-66
            bytes_per_pixel = 4
        size = (self.image_width * self.image_height * bytes_per_pixel) / (1024.0 * 1024.0)  # :68
        digits = 1 if size * self.get_size() < 10.0 else 0    # :69
        size1 = ij_module.d2s(size * self.get_size(), digits) + " MB"   # :70
        size2 = ij_module.d2s(size, 1) + " MB"                # :71
        gd = GenericDialog("Open Stack From List")            # :72
        gd.add_checkbox("Use Virtual Stack", ListVirtualStack.virtual)  # :73
        gd.add_message(
            f"This {self.image_width}x{self.image_height}x{self.get_size()} "
            f"stack will require {size1},\n or {size2} if opened as a virtual stack."
        )                                                     # :74
        gd.show_dialog()                                      # :75
        if gd.was_canceled:                                   # :76
            return False
        ListVirtualStack.virtual = gd.get_next_boolean()      # :77
        return True                                           # :78

    def convert_to_real_stack(self, imp):
        """convertToRealStack(ImagePlus), ListVirtualStack.java:81-92."""
        palette = imp.color_model.palette if imp.color_model is not None else None
        stack2 = Stack(self.image_width, self.image_height, None, palette=palette)  # :82
        n = self.get_size()                                   # :83
        for i in range(1, n + 1):                             # :84
            IJ.show_progress_index(i, n)                      # :85
            IJ.show_status(f"Opening: {i}/{n}")               # :86
            ip2 = self.get_processor(i)                       # :87
            if ip2 is not None:                               # :88
                stack2.add_slice_processor(ip2, self.get_slice_label(i))  # :89
        return stack2                                         # :91

    def delete_slice(self, n: int) -> None:
        """deleteSlice(int), ListVirtualStack.java:129-137."""
        if n < 1 or n > self.n_images:                        # :130
            raise ValueError(f"Argument out of range: {n}")   # :131
        if self.n_images < 1:                                 # :132
            return
        for i in range(n, self.n_images):                     # :133
            self.list[i - 1] = self.list[i]                   # :134
        self.list[self.n_images - 1] = None                   # :135
        self.n_images -= 1                                    # :136

    def get_processor(self, n: int):
        """getProcessor(int), ListVirtualStack.java:142-181."""
        if n < 1 or n > self.n_images:                        # :143
            raise ValueError(f"Argument out of range: {n}")   # :144
        url = self.list[n - 1]                                # :146
        imp = None                                            # :147
        if len(url) > 0:                                      # :148
            if url.startswith(("http://", "https://")) or file_exists(url):
                imp = IJ.open_image(url)                      # :149
        if imp is not None:                                   # :150
            info = imp.get_property("Info")
            info_str = "null" if info is None else str(info)
            self.labels[n - 1] = f"{os.path.basename(url)}\n{info_str}"   # :151
            ip = imp.processor()                              # :152
            bit_depth = self.get_bit_depth()                  # :153
            if imp.bit_depth() != bit_depth:                  # :154
                if bit_depth == 8:                            # :156
                    ip = type_converter.convert_to_byte(ip, True)
                elif bit_depth == 16:                         # :157
                    ip = type_converter.convert_to_short(ip, True)
                elif bit_depth == 24:                         # :158
                    ip = type_converter.convert_to_rgb(ip)
                elif bit_depth == 32:                         # :159
                    ip = type_converter.convert_to_float(ip)
            if ip.width != self.image_width or ip.height != self.image_height:  # :162
                ip = image_processor.resize(ip, self.image_width, self.image_height)  # :163
            if self.imp2 is not None:                         # :165
                self.imp2.file_info = imp.original_file_info()   # :166
            return ip                                         # :168
        depth = self.get_bit_depth()                          # :171
        if depth not in TYPE_FOR_BIT_DEPTH:
            return None
        itype = TYPE_FOR_BIT_DEPTH[depth]
        return image_processor.Plane(
            np.zeros((self.image_height, self.image_width), dtype=DTYPE[itype]),
            itype,
        )                                                     # :172-179

    def get_size(self) -> int:
        """getSize(), ListVirtualStack.java:184-186."""
        return self.n_images                                  # :185

    def get_slice_label(self, n: int):
        """getSliceLabel(int), ListVirtualStack.java:189-196."""
        if n < 1 or n > self.n_images:                        # :190
            raise ValueError(f"Argument out of range: {n}")   # :191
        if self.labels[n - 1] is not None:                    # :192
            return self.labels[n - 1]                         # :193
        return os.path.basename(self.list[n - 1])             # :195

    def get_width(self) -> int:
        """getWidth(), ListVirtualStack.java:198-200."""
        return self.image_width                               # :199

    def get_height(self) -> int:
        """getHeight(), ListVirtualStack.java:202-204."""
        return self.image_height                              # :203

    def reduce(self, factor: int) -> None:
        """reduce(int), ListVirtualStack.java:207-220."""
        if factor < 2 or self.n_images // factor < 1:         # :208
            return                                            # :209
        self.n_images = self.n_images // factor               # :210
        for i in range(self.n_images):                        # :211
            self.list[i] = self.list[i * factor]              # :212
            self.labels[i] = self.labels[i * factor]          # :213
        imp = WindowManager.current_image                     # :215
        if imp is not None:                                   # :216
            imp.set_slice(1)                                  # :217
            imp.repaint_window()                              # :218


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space on this one — `IJ_Props.txt`'s
#: `import09` has none, where three of this submenu's other rows do.
MENU_ROWS = {
    "Stack From List...": "",                                 # IJ_Props.txt import09
}
MENU_COMMAND = ListVirtualStack
