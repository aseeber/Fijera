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

WHAT IS TRANSCRIBED PAST THE CELL, AND WHERE IT STOPS
=====================================================
`:44-56` refuses at the first thing PyFiji does not have, and it is the superclass:
`setBitDepth` (`:48`) and `ImageStack stack = this` (`:49`) are `ij.VirtualStack`'s, which
`folder_opener.run` already names for its own `Use virtual stack` arm — ADR 0007's
`FilePlanes` is the seam it would route to (`image_plus.FilePlanes`, which exists and which
nothing routes to yet).

`openUrl` (`:119-126`) refuses too, one call in: `IJ.openUrlAsString` is not here, and the
arm is unreachable from a click because it needs a list *path* beginning `http://`.
"""
from __future__ import annotations

import io
import os

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_reader import default_charset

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
    """openUrl(String), ListVirtualStack.java:119-126 — **not transcribed**, and this is it.

        String str = IJ.openUrlAsString(url);
        if (str.startsWith("<Error: ")) { IJ.error("Stack From List", str); return null; }
        else return Tools.split(str, "\\n");

    `IJ.openUrlAsString` (`IJ.java:2004-2026`) is a `URL.openStream` read into a string with
    its own `"<Error: ...>"` sentinel, and `ij1/url_opener.py` has the *image* arm of that
    door and not this one — the same split `lut_loader._open_binary_lut:366` names. No menu
    row reaches here: it needs a list path that itself begins `http://`, and `OpenDialog`
    answers a file.
    """
    raise NotTranscribed(
        "ListVirtualStack.openUrl:120 reads the list itself over HTTP with "
        "IJ.openUrlAsString (IJ.java:2004-2026), a URL.openStream read for a non-image "
        "resource -- ij1/url_opener has opener.open_url for images only. Reached only by a "
        "list path beginning 'http://', which no menu row passes")


class ListVirtualStack:
    """ListVirtualStack, ListVirtualStack.java:13-222. `PlugIn` **and** `VirtualStack`.

    Only the `PlugIn` half is here. The stack half — `getProcessor` (`:142-181`), `getSize`,
    `getSliceLabel`, `getWidth`, `getHeight`, `deleteSlice` and `reduce` — is the superclass
    interface `run` refuses to build below, so a class with those methods and no stack
    behind them would be five method bodies nothing can call.

    `virtual` is `static` in ij1 (`:14`), so the checkbox's answer outlives the plugin
    instance and the *next* click's dialog opens with the last one's choice. Declared here
    as a module-level default for that reason, and read by nothing yet.
    """

    #: `private static boolean virtual`, `:14`.
    virtual = False

    def __init__(self):
        self.list = None                                      # :15
        self.labels = None                                    # :16
        self.n_images = 0                                     # :17
        self.image_width = 0                                  # :18
        self.image_height = 0                                 # :18
        self.imp2 = None                                      # :19

    def run(self, arg):
        """run(String), ListVirtualStack.java:21-57.

        The five guards before the stack, in ij1's order: no file chosen (`:23-24`), the
        reader answered null (`:28`), the list is empty (`:33-36`), the first entry is a URL
        (`:37`) — in which case `exists` is skipped entirely — and the first entry does not
        exist (`:38-43`). The committed cell is the last of them.

        `labels = new String[nImages]` (`:30`) is allocated **before** the empty-list guard,
        so ij1 makes a zero-length array and then reports the list is empty; the order is
        kept because `n_images` is read by the stack half and a later reader comparing the
        two files should not have to wonder.
        """
        od = OpenDialog(DIALOG_TITLE, arg)                    # :22
        name = od.get_file_name()                             # :23
        if name is None:                                      # :24
            return
        directory = od.get_directory()                        # :25
        self.list = open_list(directory + name)               # :27
        if self.list is None:                                 # :28
            return
        self.n_images = len(self.list)                        # :29
        self.labels = [None] * self.n_images                  # :30
        if len(self.list) == 0:                               # :33
            IJ.error(ERROR_TITLE, EMPTY_LIST)                 # :34
            return                                            # :35
        if not self.list[0].startswith(URL_PREFIX):            # :37
            if not file_exists(self.list[0]):                  # :38-39
                IJ.error(ERROR_TITLE, MISSING_FIRST_FILE + self.list[0])   # :40
                return                                         # :41
        raise NotTranscribed(
            "ListVirtualStack:44-49 opens the list's first image and then makes the stack "
            "out of this object, whose slices are read by VirtualStack.getProcessor's "
            "names/path arm -- one path per plane, which ij1/virtual_stack.py refuses by "
            "name while carrying that class's flat half (setBitDepth included) as of "
            "#581; folder_opener.run names the same absence for `Use virtual stack`")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space on this one — `IJ_Props.txt`'s
#: `import09` has none, where three of this submenu's other rows do.
MENU_ROWS = {
    "Stack From List...": "",                                 # IJ_Props.txt import09
}
MENU_COMMAND = ListVirtualStack
