"""TRANSCRIPTION — ij/plugin/FolderOpener.java, `File ▸ Import ▸ Image Sequence…`.

The dialog arrived with [#40](https://github.com/aseeber/PyFiji/issues/40) and the
opening with [#41](https://github.com/aseeber/PyFiji/issues/41). The split was
deliberate: the dialog is 27 components across seven classes and needed six
`GenericDialog` widget kinds that did not exist, which was a ticket's worth on its own.

The eleven `add*` calls live **here** rather than in a test, for the reason
`CONTEXT.md`'s twenty-second caution records: every live bug #39 found was in a path
only tests had ever driven. A dialog whose only caller is its own assertion has never
been built by a command.


WHAT THE DIALOG IS FOR, AND WHY THE COUNT SAYS `---`
====================================================

`showDialog` reads `.import.sequence.dir` and then **lists that directory to count what
is in it** (`:570-575`). The team's remembered directory no longer exists, so
`File.list()` returns null, `countStr` stays the literal `"---"`, and that is what
[`import-sequence-dialog-fiji-586x435.png`](../../../docs/wayfinder/import-sequence-dialog-fiji-586x435.png)
shows. The consequence is three lines further on and easy to miss:
`Tools.parseDouble("---")` is NaN, `nFiles` is therefore left at the whole list's
length, and the field that looks like a broken readout is in fact the *default*
behaviour — open everything. Reproduced rather than smoothed over, because a `0` there
would import nothing and look tidier.


THE FOUR THINGS THE IMPORT IS NOT
=================================

`run` narrows `File.list()` four times and then walks it twice, and each of those has a
shape a plausible reading gets wrong. All four are measured, in
`docs/wayfinder/import-sequence.tsv` and `import-filter.tsv`.

**The dimension-establishing loop does not establish the dimensions.** `:200-215` scans
to the first file that opens and sets `width`/`height` from it; `:257-258` then assigns
both again from the first file the *main* loop opens, which is `list[start-1]`. So
`start` chooses what counts as the right size — at `start=3` the fixture folder's
reference becomes the deconvolved TIFF's 2048x2048 and the fifteen PGMs after it are
all logged as the wrong size. What the first loop lives for is the "no images here"
error, `bitDepth`/`defaultBitDepth`, and the DICOM sniff.

**`getFilteredList`'s regex arm is not an `else`.** A name the regex rejects still gets
a plain `contains` test against the *paren-stripped* filter, so legacy
`(green_cam0)` keeps eighteen names through the substring arm after `matches` has
rejected all of them. See `get_filtered_list`.

**The size skip is what makes the milestone seventeen slices, and the count alone
cannot show it.** `(green_cam0\\.pgm$)` also reaches seventeen — with an empty Log,
because it never offers the TIFF to be skipped. A PyFiji that filtered harder would
pass the slice count and diverge on the next folder.

**The slice labels are blank because of PGM, not because of `FolderOpener`.**
`PGM_Reader.openFile` writes `addSlice("", ip)`, `useInfo("")` is true, and the
filename is thrown away for the empty string. A folder of TIFFs keeps its names, and
the fixture's own 2-page TIFF shows the other branch. See `_read_planes`.


WHAT IS NOT HERE, each named at its site
========================================

  * **The macro Recorder** (`:454-484`), which is what `defaultBitDepth` exists for.
  * **`textValueChanged`** (`:788-802`) — the live Count update as a path or filter is
    typed. It relists the directory on every keystroke and the count it maintains is
    read only by the import, so a teammate typing a path and watching `---` stay put is
    looking for this.
  * `IJ.getDir("downloads")`, the preference's default. See `prefs.IMPORT_SEQUENCE_DIR`.
  * `directorySet` and the two `static` fields are here because `run` reads them;
    nothing in PyFiji sets them yet.
"""
from __future__ import annotations

import copy
import os
import re
import time
from dataclasses import replace
from functools import cmp_to_key

import numpy as np

from pyfiji.ij1 import (generic_dialog, image_converter, image_processor, macro,
                       opener, prefs, type_converter)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.file_info_virtual_stack import FileInfoVirtualStack
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FILE_SEPARATOR, FONT10, IJ
from pyfiji.ij1.image_plus import GRAY16, GRAY32, ArrayPlanes, ImagePlus, Lut
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.virtual_stack import VirtualStack

#: `types`, FolderOpener.java:20 — the `Type:` choice, in order.
TYPES = ("default", "16-bit", "32-bit", "RGB")

#: `IJ.URL2+"/docs/menus/file.html#seq1"`, FolderOpener.java:606. `IJ.URL2` is
#: `"http://imagej.net/ij"` (`IJ.java:48`), and it is the same string as `IJ.URL` —
#: two constants with one value, which is ij1's and not a transcription slip.
HELP_URL = "http://imagej.net/ij/docs/menus/file.html#seq1"

#: `excludedTypes`, FolderOpener.java:22. Suffixes, matched with `endsWith` — so
#: `.h5` excludes an HDF5 file and `.doc`/`.xls` exclude the old Office formats but not
#: `.docx`/`.xlsx`, which is ij1's list and not an oversight worth fixing here.
EXCLUDED_TYPES = (".txt", ".lut", ".roi", ".pty", ".hdr", ".java", ".ijm", ".py",
                  ".js", ".bsh", ".xml", ".rar", ".h5", ".doc", ".xls")

#: `MAX_SEPARATE`, FolderOpener.java:18. Read only by the opening, so it is here for
#: the reader rather than for a caller.
MAX_SEPARATE = 100

#: `staticSortFileNames` / `staticOpenAsVirtualStack` (`:23-24`) — class statics that
#: carry the last non-macro run's answers into the next dialog, which is why the
#: measured `Sort names numerically` is **ticked** where the other two are clear:
#: `staticSortFileNames` initialises to `true`. Module-level here for the same reason
#: `ij1/undo.py`'s slot is: ij1's is a static and a per-instance copy would not be one.
_static_sort_file_names = True
_static_open_as_virtual_stack = False


def excluded_file_type(name):
    """excludedFileType, FolderOpener.java:766-773 — a suffix match, `null` excluded."""
    if name is None:
        return True
    return any(name.endswith(suffix) for suffix in EXCLUDED_TYPES)


def trim_file_list(raw_list):
    """trimFileList, FolderOpener.java:742-764.

    Drops dotfiles, `Thumbs.db` and every excluded suffix — and **returns `None`, not
    an empty list, when nothing survives** (`:753`). That `None` is what
    `showDialog` turns into `"---"`, so an existing directory holding only `.txt`
    files produces the same readout as a directory that is not there. Two different
    facts arriving as one string, which is worth knowing before reading `---` as
    "missing".
    """
    if raw_list is None:
        return None
    kept = [n for n in raw_list
            if not (n.startswith(".") or n == "Thumbs.db" or excluded_file_type(n))]
    if not kept:
        return None                                          # :753
    return kept


def bit_depth_to_type(bit_depth):
    """bitDepthToType, FolderOpener.java:730-739 — and `0` is `"default"`, not 8.

    8-bit has no entry: the switch falls through to `types[0]`. So a stack the user
    asked for as 8-bit and a stack they asked for as `default` are the same request,
    which is why the choice has four items where `Image ▸ Type` has nine.
    """
    return {0: TYPES[0], 16: TYPES[1], 32: TYPES[2], 24: TYPES[3]}.get(
        bit_depth, TYPES[0])


def type_to_bit_depth(type_name):
    """typeToBitDepth, FolderOpener.java:722-728 — the inverse, defaulting to 0."""
    return {"16-bit": 16, "32-bit": 32, "RGB": 24}.get(type_name, 0)


def trim_title(title):
    """trimTitle, FolderOpener.java:487-501 — a path to the window's name.

    Four things happen and only the first is obvious. **One** trailing separator is
    stripped, not all of them. The backslash is searched for *first* and the
    forward slash only if there is no backslash at all, so a path mixing both
    splits on the last backslash. And a name left ending in `:` loses it, which is
    what turns `C:\\` into `C` — measured, `import-quirks.tsv`.
    """
    if title.endswith(FILE_SEPARATOR) or title.endswith("/"):   # :488-489
        title = title[:-1]
    index = title.rfind(FILE_SEPARATOR)                         # :490
    if index != -1:
        title = title[index + 1:]
    else:                                                          # :493-497
        index = title.rfind("/")
        if index != -1:
            title = title[index + 1:]
    if title.endswith(":"):                                        # :498-499
        title = title[:-1]
    return title


def contains_regex(name, regex, legacy):
    """containsRegex, FolderOpener.java:689-706 — and it is not a `match`.

    Two arms and a swallow:

      * **legacy** is `name.matches(regex)`, a **whole-string** match, reached only
        when the caller's plugin name contains `"(legacy)"` — which happens exactly
        when a macro passed `or=` (`:131-134,178-180`).
      * **non-legacy** is `name.replaceAll(regex,"").length()!=name.length()`, a
        *find* written as a substitution. So an unanchored regex behaves like a
        search, and one that can only match the empty string reports **false**
        because deleting nothing changes no length.
      * a malformed regex is caught and returns **true** (`:697-704`), so every
        name is kept and the only record is a status-line message. Measured:
        `([)` keeps all 71 (`import-filter.tsv`).

    **The regex flavour is a declared divergence.** `re` is not
    `java.util.regex`, so a pattern using one syntax and not the other will
    disagree here — Java's `\\p{Alpha}`, possessive quantifiers and its different
    treatment of `\\Q…\\E` have no `re` equivalent. Behaviour is ij1's for every
    pattern both engines accept, which covers the parenthesised-substring idiom the
    dialog's own hint suggests.
    """
    try:
        if legacy:
            return re.fullmatch(regex, name) is not None           # :692-693
        return len(re.sub(regex, "", name)) != len(name)           # :694-695
    except re.error:                                               # :697-704
        return True


def get_filtered_list(file_list, filter_text, title):
    """getFilteredList, FolderOpener.java:645-687 — **the regex arm is not an else**.

    This is the method the ticket's *"plain substring, or the parenthesised regex"*
    turns out to be wrong about, and the shape is the reason:

        if (isRegex && containsRegex(...))  filteredImages++;
        else if (list[i].contains(filter))  filteredImages++;
        else                                list[i] = null;

    `isRegex` does not switch arms, it **adds** one — and it adds it *after* the
    parentheses have already been stripped off `filter`. So a name the regex
    rejects still gets a plain `contains` test against the paren-free filter, and
    the two ways of reaching seventeen slices are not the two the ticket named.
    Measured (`import-filter.tsv`): legacy `(green_cam0)` keeps **18**, because
    `matches` fails on every name and `contains("green_cam0")` then succeeds on
    eighteen.

    `""` and `"*"` both become `None` (`:647-648`) and a `None` filter returns the
    list untouched — so *no filter* and *filter everything* are the same request,
    and `"*"` is not a glob.

    **It nulls entries of the array it is given.** ij1 copies first only when
    `title==null` (`:651-656`), which inverts what a reader expects: the *silent*
    call is the safe one and the one that can report an error mutates its input.
    The import passes a plugin name, so it mutates; `textValueChanged` passes null,
    so it does not. Reproduced by taking a copy on the same condition, because a
    caller reusing a list would otherwise get a shorter answer the second time for
    reasons that look like a filter bug.

    Returns `None` when nothing matched (`:670-678`), and pops ij1's own error
    dialog on the way out when `title` is not `None`.
    """
    if filter_text is not None and (filter_text == "" or filter_text == "*"):
        filter_text = None                                         # :647-648
    if file_list is None or filter_text is None:                   # :649-650
        return file_list
    is_regex = False
    if title is None:                                              # :651-656
        file_list = list(file_list)
    # `length()>=2` and both parens, so `()` strips to the empty regex — which
    # `containsRegex` reports false for and `contains("")` then keeps everything.
    if len(filter_text) >= 2 and filter_text.startswith("(") \
            and filter_text.endswith(")"):                         # :657-660
        filter_text = filter_text[1:-1]
        is_regex = True
    legacy = title is not None and "(legacy)" in title             # :663
    kept = []
    for name in file_list:
        if is_regex and contains_regex(name, filter_text, legacy):
            kept.append(name)
        elif filter_text in name:                                  # :665-666
            kept.append(name)
    if not kept:                                                   # :670-678
        if title is not None:
            if is_regex:
                _error_titled(title, "None of the file names contain the regular "
                                     f"expression '{filter_text}'.")
            else:
                _error_titled(title, f"None of the {len(file_list)} files contain "
                                     f"'{filter_text}' in the name.")
        return None
    return kept


def compare_to(s1, s2):
    """java.lang.String.compareTo — over **UTF-16 code units**, then the length.

    Split out from `sort` because it is the one place the two languages disagree. Java
    compares `char`s, which are UTF-16 code units, so a supplementary character (encoded as a
    surrogate pair beginning `\\ud800`) sorts *below* `\\ue000`; Python's `<` compares code
    points and puts it above. Filenames that reach this are ASCII and both orders agree on
    them, which is why the difference is transcribed rather than argued about: a comparator
    that quietly used Python's order would be right about every name this repo has measured
    and wrong about the rule.

    `compare_ignore_case` above is the other comparator ij1 sorts names with, and the pair is
    worth reading together — that one folds case and this one does not, so `A.tif` and
    `a.tif` come out in different orders depending on which of ij1's two sorts a row used.
    """
    a = s1.encode("utf-16-be")
    b = s2.encode("utf-16-be")
    for i in range(0, min(len(a), len(b)), 2):
        u1 = int.from_bytes(a[i:i + 2], "big")
        u2 = int.from_bytes(b[i:i + 2], "big")
        if u1 != u2:
            return u1 - u2
    return (len(a) - len(b)) // 2


def already_sorted(a):
    """StringSorter.alreadySorted, StringSorter.java:27-33 — the fast path's test.

    A separate function because it is the whole of what makes `sort` cheap on an
    already-ordered listing, and because it is the reason a *stable* answer is not promised:
    a list that passes here is returned untouched and one that does not goes through an
    unstable quicksort.
    """
    for i in range(1, len(a)):                          # :28
        if compare_to(a[i], a[i - 1]) < 0:              # :29
            return False                                # :30
    return True                                         # :32


def sort(a):
    """StringSorter.sort(String[]), StringSorter.java:7-25 — **in place**, and a quicksort.

        public static void sort(String[] a) {
            if (a==null) return;
            if (!alreadySorted(a)) sort(a, 0, a.length - 1);
        }

    ij1's own comment calls it *"A simple QuickSort for String arrays"* (`:3`). It mutates
    and returns nothing, which is what the list argument is for — `next_image_opener.get_next`
    calls it exactly as `:122` does, on the array it just listed.

    **Not `list.sort()`**, for two reasons that are the same reason twice: the partition at
    `:14-25` is an unstable Hoare quicksort, so equal elements come out in an order
    `sorted()` would not produce, and the comparator is `compare_to` above rather than
    Python's. Names in one directory are distinct, so no measured row can tell the two apart
    — which is precisely why the algorithm is here rather than a call that happens to agree.

    `ij.util.StringSorter`'s other two methods have been in this module since
    `File > Import > Image Sequence...`; this is the third, and
    [#334](https://github.com/aseeber/PyFiji/issues/334) is what wanted it.
    """
    if a is None:                                       # :8
        return                                          # :9
    if not already_sorted(a):                           # :10
        _sort_range(a, 0, len(a) - 1)                   # :11


def _sort_range(a, from_, to):
    """StringSorter.sort(String[], int, int), StringSorter.java:14-25 — the partition.

    `center` is read **once**, before the swaps, so it is a value and not a moving pivot —
    which is what makes the two inner `while`s terminate. Transcribed with the same two
    bounds tests ij1 has (`i < to`, `j > from`), which are what keep the scan inside the
    range rather than relying on the pivot being present.
    """
    i, j = from_, to                                    # :15
    center = a[(from_ + to) // 2]                       # :16
    while True:                                         # :17
        while i < to and compare_to(center, a[i]) > 0:  # :18
            i += 1
        while j > from_ and compare_to(center, a[j]) < 0:   # :19
            j -= 1
        if i < j:                                       # :20
            a[i], a[j] = a[j], a[i]
        if i <= j:                                      # :21
            i += 1
            j -= 1
        if i > j:                                       # :22
            break
    if from_ < j:                                       # :23
        _sort_range(a, from_, j)
    if i < to:                                          # :24
        _sort_range(a, i, to)


def rank(data):
    """Tools.rank(String[]), Tools.java:305-319 — and it is **case-insensitive**.

    The comparator is `String.compareToIgnoreCase`, which nothing about
    `sortNumerically`'s name suggests, so a folder mixing `A.tif` and `a.tif` sorts
    differently from `Arrays.sort`. Transcribed as Java's own two-stage compare
    rather than as a `str.lower()` key, for two reasons: `lower()` on some
    codepoints changes a string's *length* (`İ` becomes two characters) and would
    stop the comparison being character-by-character, and the tail is a **length**
    difference rather than a character one.

    `Arrays.sort` on an `Integer[]` with a comparator is TimSort and therefore
    **stable**, so names that fold equal keep their input order. `sorted` is
    TimSort too, which is why this is a plain sort of indices and not a tie-break.
    """
    return sorted(range(len(data)), key=cmp_to_key(
        lambda i, j: compare_ignore_case(data[i], data[j])))


def compare_ignore_case(s1, s2):
    """String.CASE_INSENSITIVE_ORDER — upper, then lower, then the length.

    Public since [#306](https://github.com/aseeber/PyFiji/issues/306), which gave it a
    second caller: `ij.plugin.Hotkeys` sorts two of its lists with
    `Arrays.sort(list, String.CASE_INSENSITIVE_ORDER)` (`Hotkeys.java:150,194`) where
    `Tools.rank` above spells the same order as `compareToIgnoreCase`. One comparator,
    two ij1 spellings, and the second one is what decides which shortcut
    `Remove Shortcut...` offers first."""
    for c1, c2 in zip(s1, s2):
        u1, u2 = c1.upper(), c2.upper()
        if u1 != u2:
            l1, l2 = u1.lower(), u2.lower()
            if l1 != l2:
                return (ord(l1[0]) > ord(l2[0])) - (ord(l1[0]) < ord(l2[0]))
    return (len(s1) > len(s2)) - (len(s1) < len(s2))


def padded_names(names):
    """StringSorter.getPaddedNames, StringSorter.java:49-110 — **per ordinal**.

    Each name's *n*-th run of digits is zero-padded to the widest *n*-th run
    anywhere in the set — not to a single global width. So `a1b22` and `a11b2` pad
    to `a01b022` and `a11b002`, which is what puts `a2b111` between them. Measured:
    `import-quirks.tsv`'s `sortNumerically per-ordinal padding`.

    A name with no digits contributes nothing to any width and passes through
    unchanged, because `numberLengths` stays 0 and the pad loop runs zero times.

    `maxNums = maxLen/2 + 1` (`:59`) is exactly enough and the `+1` is what makes
    it so: a name holding *k* digit runs needs 2k−1 characters, and one with
    anything *after* its last run needs 2k, so k < maxNums whenever the pad loop
    can still advance past the final run. Sized the same way here, so a name that
    would overrun ij1's array overruns this list at the same place.
    """
    n_names = len(names)
    max_len = max((len(name) for name in names), default=0)
    max_nums = max_len // 2 + 1
    number_starts = [[0] * max_nums for _ in range(n_names)]
    number_lengths = [[0] * max_nums for _ in range(n_names)]
    max_digits = [0] * max_nums

    # (a) where each digit run starts and how long it is. The run is closed by a
    # non-digit **or by the last character** (`:75`), which is why a name ending in
    # a digit does not lose its final run.
    for jj, name in enumerate(names):
        in_number = False
        n_numbers = 0
        n_digits = 0
        for pos, ch in enumerate(name):
            is_digit = "0" <= ch <= "9"
            if is_digit:
                n_digits += 1
                if not in_number:
                    number_starts[jj][n_numbers] = pos
                    in_number = True
            if in_number and (not is_digit or pos == len(name) - 1):
                in_number = False
                if max_digits[n_numbers] < n_digits:
                    max_digits[n_numbers] = n_digits
                number_lengths[jj][n_numbers] = n_digits
                n_numbers += 1
                n_digits = 0

    # (b) the padding. `numIndex` advances on reaching a recorded start, so after
    # the last run it points at a defaulted 0 that no later position can equal.
    out = []
    for jj, name in enumerate(names):
        num_index = 0
        dest = []
        for src_ptr, ch in enumerate(name):
            if src_ptr == number_starts[jj][num_index]:
                num_len = number_lengths[jj][num_index]
                if num_len > 0:
                    dest.append("0" * (max_digits[num_index] - num_len))
                num_index += 1
            dest.append(ch)
        out.append("".join(dest))
    return out


def sort_numerically(names):
    """StringSorter.sortNumerically, StringSorter.java:38-46 — pad, rank, permute.

    Returns a new list; ij1's returns a new array and leaves its argument alone,
    unlike `Arrays.sort`. The padded names are only ever the sort *key* — what comes
    back is the originals in the padded order.

    The fixture folder cannot test this: its z values are all five digits, so
    numeric and lexical order agree and #35 measured them agreeing. The
    discriminating case is a four-digit name beside a five-digit one, which
    `import-quirks.tsv` carries three of.
    """
    padded = padded_names(names)
    return [names[i] for i in rank(padded)]


class FolderOpener:
    """FolderOpener, FolderOpener.java:17-808 — the dialog half."""

    def __init__(self):
        self.sort_file_names = True                          # :25
        self.sort_by_meta_data = True                        # :26
        self.open_as_virtual_stack = False                   # :27
        self.directory = None                                # :28
        self.directory_set = False                           # :29
        self.filter = None                                   # :30
        self.legacy_regex = None                             # :31
        self.open_as_separate_images = False
        self.bit_depth = 0                                   # :37
        #: `defaultBitDepth` (`:38`) — set beside `bitDepth` by the dimension loop
        #: and read only by the macro recorder, to decide whether `bitdepth=` is
        #: worth recording (`:456-457`). PyFiji has no Recorder, so nothing reads
        #: it; kept because it is *set* on a path that runs, and a reader looking
        #: for why `bitDepth` is assigned twice needs it.
        self.default_bit_depth = 0
        self.n_files = 0                                     # :39
        self.start = 1
        self.step = 1
        self.scale = 100.0
        #: `image` (`:33`) — where `open(path)` leaves its result (`:69`). The
        #: static entry points read it; `run` alone does not need it.
        self.image = None
        # The five the two loops carry between them. ij1 has them as locals of
        # `run` (`:186-193`); they are fields here only because #41 split that
        # 130-line method into `_read_planes` and `_finish` for readability, which
        # is a shape divergence and not a behaviour one.
        self._min = float("inf")
        self._max = float("-inf")
        self._calibration = Calibration()
        self._all_same_calibration = True                    # :191
        self._info1 = None
        self._fi = None
        self._overlay = None

    # -- the dialog ---------------------------------------------------------
    def show_dialog(self):
        """showDialog, FolderOpener.java:552-642. Eleven `add*` calls, in this order.

        **The order is the contract**, not a stylistic choice: `GenericDialog`'s five
        queues are positional, so `getNextString` reads Dir, Filter and Count in the
        order they were added and nothing else. `Type:`'s choice sits between the
        first two string fields and does not disturb them, because each kind has its
        own queue — which is the property that makes this readable at all and the trap
        `ij1/generic_dialog.py`'s docstring opens with.

        Three `setInsets` calls, and they are why three of the twelve measured rows
        carry insets no `add*` would have produced: `(5,0,0,0)` on the Dir row where
        `addStringField` gives `(5,0,5,0)`, and `(2,55,10,0)`/`(0,55,0,0)` on the two
        hints where `addMessage` gives `(10,20,0,0)`.

        **`Count:` is a string field, not a numeric one**, which is the only way `---`
        can be in it. And it is 6 columns to `Start:`'s 6 — 66 px against 52, because
        only `addNumericField` subtracts two on Windows.

        Returns `False` on cancel, as ij1 does.
        """
        options = macro.get_options()
        if options is not None:                              # :554-563
            # The compatibility rewrites, for macros recorded by an older ImageJ.
            # Applied to the *stored* options so every later `getNext*` sees them,
            # which is what `Macro.setOptions` does at `:563`.
            rewritten = options
            for old, new in (("open=", "dir="), ("file=", "filter="),
                             ("starting=", "start="), ("number=", "count="),
                             ("increment=", "step="), ("inc=", "step=")):
                rewritten = rewritten.replace(old, new)
            if rewritten != options:
                macro.set_options(rewritten.strip())
                options = macro.get_options()
            if "convert_to_rgb" in options:                  # :564-565
                self.bit_depth = 24

        count_str = "---"                                    # :567
        if not self.directory_set and options is None:       # :568-569
            self.directory = prefs.get(prefs.IMPORT_SEQUENCE_DIR)
        if self.directory is not None and options is None:   # :570
            # `!IJ.isMacro()`. PyFiji has no `Interpreter`, so "under a macro" is
            # exactly "this thread has options" — the same test the constructor of
            # every `GenericDialog` makes.
            names = trim_file_list(_listing(self.directory))  # :571-573
            count_str = str(len(names)) if names is not None else "---"  # :574

        gd = GenericDialog("Import Image Sequence")           # :576
        gd.set_insets(5, 0, 0)                                # :577
        gd.add_directory_field("Dir:", self.directory)         # :578
        gd.set_insets(2, 55, 10)                              # :579
        gd.add_message("drag and drop target", FONT10,               # :580
                       generic_dialog.DARK_GRAY)
        gd.add_choice("Type:", TYPES, bit_depth_to_type(self.bit_depth))  # :581
        gd.add_string_field("Filter:", "", 10)                # :582
        gd.set_insets(0, 55, 0)                               # :583
        gd.add_message("enclose regex in parens", FONT10,            # :584
                       generic_dialog.DARK_GRAY)
        gd.add_numeric_field("Start:", self.start, 0, 6, "")   # :585
        gd.add_string_field("Count:", count_str, 6)            # :586
        gd.add_numeric_field("Step:", self.step, 0, 6, "")     # :587
        # `:588-600` wires TextListeners onto five of the fields so the Count field
        # updates live as the directory or filter is typed. NOT TRANSCRIBED: it needs
        # `textValueChanged`, which relists the directory on every keystroke, and the
        # count it maintains is only read by the import. Named rather than absent
        # because a teammate typing a path and seeing `---` stay put is looking for it.
        gd.add_numeric_field("Scale:", self.scale, 0, 6, "%")  # :601
        gd.add_checkbox("Sort names numerically", self.sort_file_names)   # :602
        gd.add_checkbox("Use virtual stack", self.open_as_virtual_stack)  # :603
        gd.add_checkbox("Open as separate images", False)      # :604
        gd.add_help(HELP_URL)                                  # :605
        gd.show_dialog()                                       # :606
        if gd.was_canceled:                                    # :607-608
            return False

        self.directory = gd.get_next_string()                  # :609
        index = gd.get_next_choice_index()                     # :611
        self.bit_depth = type_to_bit_depth(TYPES[index])       # :612
        self.filter = gd.get_next_string()                     # :613
        if self.legacy_regex is not None:                      # :614-615
            self.filter = "(" + self.legacy_regex + ")"
        self.start = int(gd.get_next_number())                 # :617
        count_str = gd.get_next_string()                       # :618
        count = _parse_double(count_str)                       # :619
        if not _is_nan(count):                                 # :620-621
            self.n_files = int(count)
        self.step = int(gd.get_next_number())                  # :622
        if self.step < 1:                                      # :623-624
            self.step = 1
        self.scale = gd.get_next_number()                      # :625
        if self.scale < 5.0:                                   # :626
            self.scale = 5.0
        if self.scale > 100.0:                                 # :627
            self.scale = 100.0
        self.sort_file_names = gd.get_next_boolean()            # :628
        if not self.sort_file_names:                            # :629-630
            self.sort_by_meta_data = False
        self.open_as_virtual_stack = gd.get_next_boolean()      # :631
        if self.open_as_virtual_stack:                          # :632-633
            self.scale = 100.0
        self.open_as_separate_images = gd.get_next_boolean()    # :634
        if self.open_as_separate_images:                        # :635-636
            self.open_as_virtual_stack = True
        if macro.get_options() is None:                         # :637-640
            global _static_sort_file_names, _static_open_as_virtual_stack
            _static_sort_file_names = self.sort_file_names
            if not self.open_as_separate_images:
                _static_open_as_virtual_stack = self.open_as_virtual_stack
        return True

    # -- the entry point ---------------------------------------------------
    def run(self, arg=""):
        """run, FolderOpener.java:118-244 — as far as the dialog, then refuses.

        The prologue is transcribed because it decides *whether there is a dialog*:
        a non-empty `arg` is a directory and skips it entirely (`:121-122`), which is
        how `IJ.run("Image Sequence...", "…")` opens a folder without asking. Only
        after that does ij1 start listing files, and that is where this stops.

        `arg` is reassigned to `None` in the else branch (`:128`) so the later
        `if (arg==null)` tests *which branch was taken* rather than what the caller
        passed. Kept as ij1 wrote it, because the alternative — a second boolean —
        would be a line this repo invented.
        """
        is_macro = macro.get_options() is not None             # :119
        if not self.directory_set:                             # :120-121
            self.directory = None
        if arg is not None and arg != "":                      # :122-123
            self.directory = arg
        else:
            if not is_macro:                                   # :125-128
                self.sort_file_names = _static_sort_file_names
                self.open_as_virtual_stack = _static_open_as_virtual_stack
            arg = None                                         # :129
            options = macro.get_options()
            if options is not None:                            # :131-135
                self.legacy_regex = macro.get_value(options, "or", "") or None
        if arg is None:                                        # :137-138
            if not self.show_dialog():
                return None
        if self.directory is None or len(self.directory) == 0:  # :140-143
            _error("No directory specified.     ")
            return None

        # -- the walk, :144-158 --------------------------------------------
        # `File.list()` is null for a path that is missing *and* for one that is a
        # plain file, and both take the retry: ij1 tries the **parent** and adopts
        # it as the directory if that works. So dragging a file in imports its
        # folder, which is the behaviour and not a fallback worth tidying.
        file_list = _listing(self.directory)
        if file_list is None:                                  # :146-158
            parent = _parent(self.directory)
            if parent is not None:
                file_list = _listing(parent)
            if file_list is not None:
                self.directory = parent
            else:
                _error("Directory not found: " + self.directory)
                return None
        if not (self.directory.endswith("/")
                or self.directory.endswith("\\")):             # :159-160
            self.directory += "/"
        # :161-162. **A declared divergence, and a small one** — ADR 0011 keeps
        # every write in the session, so PyFiji never commits a directory over the
        # team's own. Smaller here than for `.zproject.method` because the guard
        # already excludes both scripted doors: `arg==null` fails when a path was
        # passed and `!isMacro` fails under macro options, so only a real click
        # reaches it.
        if arg is None and not is_macro:
            prefs.set(prefs.IMPORT_SEQUENCE_DIR, self.directory)

        # -- the four narrowings, :164-185 ---------------------------------
        # Subdirectories out. ij1 rebuilds the array only when something was
        # dropped (`:169-170`), which is invisible from outside and kept because
        # the `<` is the kind of comparison a mutation lands on.
        kept = [name for name in file_list
                if not os.path.isdir(self.directory + name)]   # :165-168
        if len(kept) < len(file_list):                         # :169-170
            file_list = kept
        title = trim_title(self.directory)                     # :172-174
        file_list = trim_file_list(file_list)                  # :175
        if file_list is None:                                  # :176-177
            return None
        plugin_name = "Sequence Reader"                        # :178
        if self.legacy_regex is not None:                      # :179-180
            plugin_name += "(legacy)"
        file_list = get_filtered_list(file_list, self.filter, plugin_name)  # :181
        if file_list is None:                                  # :182-183
            return None
        # `sortFileNames || IJ.isMacOSX()` (`:184`) — the checkbox, *or* the
        # platform unconditionally. ADR 0001 pins Windows, so the second term is
        # false here and the checkbox decides; on a Mac the checkbox cannot turn
        # the sort off at all, which is a divergence between two of ij1's own
        # platforms rather than one of PyFiji's.
        if self.sort_file_names:                               # :184-185
            file_list = sort_numerically(file_list)

        IJ.reset_escape()                                      # :195
        # `:197-198`, and it is **dead**: `:227-228` assigns the same thing under
        # `nFiles<1` with nothing between the two reading it, so breaking this one is
        # repaired by that one. Reproduced as ij1 wrote it with the redundancy named,
        # which is what #40 settled for its own two no-op lines. It also survived a
        # mutation for exactly that reason — see `import-sequence.md` §7.
        if self.n_files == 0:                                  # :197-198
            self.n_files = len(file_list)

        # -- the loop that does not establish the dimensions, :200-215 ------
        # It reads as the loop that finds `width`/`height`, and both are **dead**:
        # the main loop reassigns them at `:257-258` from the first file *it*
        # opens, which is a different file whenever `start > 1`. Measured — with
        # `start=3` the reference size becomes the deconvolved TIFF's 2048x2048 and
        # the fifteen PGMs after it are all skipped (`import-sequence.tsv`).
        #
        # What it does live for is the three things nothing else does: the
        # "no images here" error, `bitDepth`/`defaultBitDepth`, and the DICOM
        # sniff. Kept as ij1 wrote it, dead assignment included, because deleting
        # it would hide why `start` can invert which files are skipped.
        width = height = 0
        dicom_images = False
        for name in file_list:                                 # :201-215
            imp = self._open(name)
            if imp is not None:
                width = imp.width                              # dead; see above
                height = imp.height                            # dead; see above
                if self.bit_depth == 0:                        # :207-210
                    self.bit_depth = imp.bit_depth()
                    self.default_bit_depth = self.bit_depth
                info = imp.info                                # :211-213
                if info is not None and "7FE0,0010" in info:
                    dicom_images = True
                break
        if width == 0:                                         # :216-221
            _error("This folder does not appear to contain\n"
                   "any TIFF, JPEG, BMP, DICOM, GIF, FITS or PGM files.\n \n"
                   f'   "{self.directory}"')
            return None
        IJ.show_status("")                                     # :222
        t0 = time.monotonic()                                  # :223
        if dicom_images and not self.sort_file_names:           # :226-227
            file_list = sort_numerically(file_list)

        if self.n_files < 1:                                   # :227-228
            self.n_files = len(file_list)
        if self.start < 1 or self.start > len(file_list):      # :229-230
            self.start = 1
        if self.start + self.n_files - 1 > len(file_list):     # :231-232
            self.n_files = len(file_list) - self.start + 1

        # -- the loop that does, :237-372 ----------------------------------
        planes, labels = self._read_planes(file_list, title,
                                           dicom_images=dicom_images)
        empty = (planes is None
                 or (planes.get_size() == 0
                     if hasattr(planes, "get_size")
                     else len(planes) == 0))
        if empty:
            # `stack!=null && stack.size()>0` (`:376`) — nothing built, nothing
            # shown, and no error either. A folder whose every file failed to open
            # after the first one succeeded exits silently.
            IJ.show_progress(1.0)                              # :453
            return None
        return self._finish(planes, labels, title, file_list, arg, t0)

    # -- the two halves of the opening -------------------------------------
    def _open(self, name):
        """`opener.setSilentMode(true); openTempImage(directory, list[i])`.

        `IJ.redirectErrorMessages(true)` wraps both call sites (`:197-199`,
        `:274-276`) so a file that fails to open writes to the Log window instead
        of popping a dialog. PyFiji has no redirection because `IJ.error` already
        only logs (`ij1/ij.py`), so the wrapper has nothing to switch — named here
        rather than left as a silent absence.
        """
        return opener.open_temp_image(self.directory, name)

    def _read_planes(self, file_list, title, dicom_images=False):
        """The main loop, FolderOpener.java:237-372 — planes and labels, in order.

        Four things in here are not what they look like.

        **`width`/`height` are set from the first file *this* loop opens**
        (`:257-258`), which is `list[start-1]` and not `list[0]`. Everything after
        it is measured against that, so `start` chooses what counts as the right
        size. See `run`'s comment on the dimension loop.

        **The stride counter advances before the size check.** `(counter++ %
        step) != 0` (`:238-239`) runs at the top of every iteration, and the
        wrong-size `continue` is further down (`:301`), so a skipped file still
        consumes its place in the stride. With 18 names, one bad size at index 2
        and `step=2`, that is 9 taken and 8 kept — measured, `import-sequence.tsv`.

        **`count` counts slices added, not files looked at**, so `nFiles` bounds
        the stack and not the walk (`:369-371`).

        **The label is thrown away for an empty string.** `label = imp.getTitle()`
        (`:304`), then for a single-plane file `useInfo(getSliceLabel(1))` decides
        whether to replace it (`:310-313`) — and `PGM_Reader.openFile` writes
        `addSlice("", ip)` (`PGM_Reader.java:117-118,122-123,148-149,170-171`), so
        the label is `""`, `useInfo("")` is true, and the filename is discarded.
        **That is PGM's doing, not `FolderOpener`'s**: a folder of TIFFs whose
        slice labels are null keeps its filenames. The 2-page TIFF in the fixture
        folder shows the other branch — `stackSize>1` never reaches the
        replacement and its labels come back `…tif:1` and `…tif:2`.
        """
        self._overlay = None
        virtual_stack = self.open_as_virtual_stack or self.open_as_separate_images
        width = height = 0
        stack = None                                           # ij1's `stack==null`
        file_info_stack = False
        imp = None
        stack_size = 1
        labels = []
        count = 0
        counter = 0
        for i in range(self.start - 1, len(file_list)):         # :242
            if (counter % self.step) != 0:                     # :243-244
                counter += 1
                continue
            counter += 1
            name = file_list[i]
            if name == "RoiSet.zip":                           # :248-250
                IJ.open(self.directory + name)
                continue
            if not virtual_stack or stack is None:             # :251-254
                imp = self._open(name)
                stack_size = imp.stack_size() if imp is not None else 1
            if imp is not None and stack is None:              # :256-288
                width = imp.width                              # :257-258
                height = imp.height
                if self.bit_depth == 0:                        # :263-264
                    self.bit_depth = imp.bit_depth()
                self._fi = imp.original_file_info()            # :265
                lo, hi = imp.display_range()                   # :267-268
                self._min, self._max = float(lo), float(hi)
                self._calibration = imp.calibration            # :269
                cm = imp.lut.palette if imp.lut is not None else None  # :270
                if virtual_stack:                              # :271-280
                    if stack_size > 1:                         # :272-274
                        stack = FileInfoVirtualStack()
                        file_info_stack = True
                    else:                                      # :275-280
                        stack = VirtualStack(width, height, cm, self.directory)
                    if self.bit_depth != 0:                    # :285-286
                        stack.set_bit_depth(self.bit_depth)
                else:
                    stack = []                                 # :281-284
                self._info1 = imp.info                         # :287
            if imp is None:                                    # :289-290
                continue
            if imp.width != width or imp.height != height:     # :291-303
                # :300 — the only record that this happened. A stack one slice
                # short and a log line, and nothing else.
                IJ.log(f"{name}: wrong size; {width}x{height} expected, "
                       f"{imp.width}x{imp.height} found")
                continue
            label = name                                       # :304, via getTitle
            if stack_size == 1:                                # :305-315
                info = imp.info
                if info is not None:                           # :306-309
                    if use_info(info):
                        label += "\n" + info
                elif imp.stack_size() > 0:                     # :310-314
                    slice_label = _slice_label(imp, 1)
                    if use_info(slice_label):
                        label = slice_label
            if abs(imp.calibration.pixel_width
                   - self._calibration.pixel_width) > 0.0000000001:   # :316-317
                self._all_same_calibration = False
            overlay2 = imp.overlay                             # :319
            if overlay2 is not None and not virtual_stack:     # :320
                if self._overlay is None:                      # :321
                    self._overlay = Overlay()                  # :322
                for j in range(len(overlay2)):                 # :323
                    roi = overlay2[j].clone()                  # :324
                    if roi.position == 0:                      # :325-326
                        roi.set_position(count + 1)            # :327
                    self._overlay.add(roi)                     # :328
            if virtual_stack:                                  # :331-335
                if file_info_stack:                            # :332-333
                    _open_as_file_info_stack(stack, self.directory + name, self._fi)
                else:                                          # :334-335
                    stack.add_slice(name)
            else:                                              # :336-370
                for slice_n in range(1, stack_size + 1):       # :337-369
                    label2 = label
                    if stack_size > 1:                         # :341-347
                        slice_label = _slice_label(imp, slice_n)
                        # `<=15` and not `<15`, and the else arm needs a *non-empty*
                        # label2 — so a file whose own label was blanked above gets
                        # neither the label nor the `:n`.
                        if slice_label is not None and len(slice_label) <= 15:
                            label2 += ":" + slice_label
                        elif label2 is not None and label2 != "":
                            label2 += ":" + str(slice_n)
                    c, z, t = imp.position_from_index(slice_n)
                    plane = imp.plane(c, z, t)
                    palette = imp.lut.palette if imp.lut is not None else None
                    plane_type = imp.image_type
                    bit_depth2 = imp.bit_depth()
                    if bit_depth2 != self.bit_depth:           # :349-363
                        if (dicom_images and self.bit_depth == 16
                                and bit_depth2 == 32 and self.scale == 100.0):
                            self.bit_depth = 32                # :352
                            stack = [
                                (np.asarray(p, dtype=np.float32) - np.float32(32768.0))
                                for p in stack
                            ]                                  # :353-361
                            plane_type = GRAY32
                        else:
                            lo, hi = imp.display_range()
                            src_plane = Plane(plane, imp.image_type, dmin=lo, dmax=hi,
                                              palette=palette)
                            do_scaling = image_converter.get_do_scaling()
                            if self.bit_depth == 8:
                                converted = type_converter.convert_to_byte(
                                    src_plane, do_scaling)
                            elif self.bit_depth == 16:
                                converted = type_converter.convert_to_short(
                                    src_plane, do_scaling)
                            elif self.bit_depth == 32:
                                c_table = (
                                    imp.calibration.c_table()
                                    if hasattr(imp.calibration, "c_table") else None
                                )
                                converted = type_converter.convert_to_float(
                                    src_plane, c_table)
                            elif self.bit_depth == 24:
                                converted = type_converter.convert_to_rgb(src_plane)
                            else:
                                converted = src_plane
                            plane = converted.pixels
                            plane_type = converted.image_type
                            palette = converted.palette
                    if self.scale < 100.0:                     # :364-365
                        dst_w = int(width * self.scale / 100.0)
                        dst_h = int(height * self.scale / 100.0)
                        plane = image_processor.resize(
                            Plane(plane, plane_type, palette=palette),
                            dst_w, dst_h).pixels
                    # :366-367 — the running min/max, over every slice of every file.
                    self._min = min(self._min, float(plane.min()))
                    self._max = max(self._max, float(plane.max()))
                    stack.append(plane)
                    labels.append(label2)
            count += 1                                         # :371
            IJ.show_status(f"!{count}/{self.n_files}")         # :372
            IJ.show_progress_index(count, self.n_files)        # :373
            if count >= self.n_files:                          # :374-375
                break
            if IJ.escape_pressed():                            # :376
                IJ.beep()
                break
        return stack, labels

    def _finish(self, planes, labels, title, file_list, arg, t0):
        """The assembly, FolderOpener.java:376-455 — and then `show`.

        The display range is set **only for 16- and 32-bit** (`:378-379`). An 8-bit
        stack keeps whatever `ImageStack.addSlice` recorded from its *first* slice
        (`ImageStack.java:60-63`), which `getProcessor` then applies to every one —
        so the rule is not "no range" but "slice one's range", and PyFiji's
        `reset_display_range` is the equivalent because the model has one range.

        `fi.fileFormat = UNKNOWN` and `fi.fileName = ""` (`:382-384`) deliberately
        break the link back to any one file: an imported stack cannot be saved over
        its source. **There is an `opener.FileInfo` since #49 and this still attaches
        none**, which is the same outcome by the same intent: `original_file_info()`
        returns `None`, `img.fi` reads `none`, and nothing in the result names a source
        file. That is also why `Slice_Label` is only set for a one-slice stack. Writing
        `FileInfo(file_format=FORMAT_UNKNOWN, file_name="")` would be closer to ij1's
        letter and would put a `-|-` where ij1's own reference records `none` — the
        distinction being that ij1 *has* a FileInfo it then blanks, and here the
        `ImagePlus` never had one to blank.
        """
        is_virtual = isinstance(planes, VirtualStack)
        if is_virtual:
            ip1 = planes.get_processor(1)                      # ImagePlus.java:846
            planes._derived_type = ip1.image_type
            luts = (
                None
                if ip1.palette is None
                else [ip1.palette if isinstance(ip1.palette, Lut) else Lut(ip1.palette)]
            )
            imp2 = ImagePlus(title, planes, ip1.image_type, luts=luts)  # :385
            imp2.is_virtual = lambda: imp2.planes.is_virtual()
            props = planes.get_properties()                    # :395-399
            if props is not None and props.get("FHT") is not None:
                imp2.set_property("FHT", props.get("FHT"))
        else:
            arr = np.stack(planes)                             # :384-385
            imp2 = ImagePlus(title, ArrayPlanes(arr))
            imp2.slice_labels = labels
        imp2.set_overlay(self._overlay)                        # :394
        if imp2.image_type in (GRAY16, GRAY32):                # :386-387
            imp2.set_display_range(self._min, self._max)
        else:
            imp2.reset_display_range()
        if self._all_same_calibration:                         # :400-409
            cal = replace(self._calibration)
            if self.scale != 100.0 and cal.scaled():           # :402-405
                cal.pixel_width /= self.scale / 100.0
                cal.pixel_height /= self.scale / 100.0
            if cal.pixel_width != 1.0 and cal.pixel_depth == 1.0:  # :406-407
                cal.pixel_depth = cal.pixel_width
            imp2.calibration = cal
        if self._info1 is not None and self._info1.rfind("7FE0,0010") > 0:  # :410-424
            from pyfiji.ij1 import dicom_tools, image_stack

            if is_virtual:
                stack = planes
                if self.sort_by_meta_data:                     # :411-412
                    stack = dicom_tools.sort(stack)
                imp2.set_stack(None, stack, imp2.image_type)   # :413
            else:
                stack = image_stack.stack_of(imp2)
                if self.sort_by_meta_data:                     # :411-412
                    stack = dicom_tools.sort(stack)
                arr = np.stack(
                    [stack.get_pixels(i) for i in range(1, stack.size() + 1)]
                )
                imp2.set_stack(None, ArrayPlanes(arr), imp2.image_type)  # :413
                imp2.slice_labels = [
                    stack.get_slice_label(i) for i in range(1, stack.size() + 1)
                ]
            voxel_depth = dicom_tools.get_voxel_depth(stack)   # :414
            if voxel_depth > 0.0:                              # :415-419
                cal = imp2.calibration
                cal.pixel_depth = voxel_depth
                imp2.calibration = cal
            if imp2.image_type in (GRAY16, GRAY32):            # :420-423
                imp2.set_display_range(self._min, self._max)
                imp2.update_and_draw()
        if imp2.stack_size() == 1:                             # :425-431
            # `list[start-1]`, clamped — the one place the *file name* survives
            # into the result, and only when there is exactly one slice.
            idx = self.start - 1
            if idx < 0 or idx >= len(file_list):
                idx = 0
            imp2.slice_label_prop = file_list[idx]
            if self._info1 is not None:
                imp2.info = self._info1
        if arg is None:                                        # :433-450
            # Release the per-slice `"!"` status-bar protection from `:372` so
            # `imp2.show(time_str)` (`:444`) displays the elapsed time cleanly on the
            # same thread (in desktop ij1, window activation on the EDT clears it).
            IJ.protect_status_bar(False)
            # `(System.currentTimeMillis()-t0)/1000.0 + " seconds"` (`:434`).
            # Two details make the string ij1's rather than merely similar: the
            # elapsed time is **integer milliseconds** before the divide, so the
            # value has at most three decimals; and Java's `Double.toString` prints
            # the shortest form that round-trips, which is what Python's `str` of a
            # float does too — so `0.49 seconds`, not `0.490 seconds`.
            ms = int((time.monotonic() - t0) * 1000)
            time_str = f"{ms / 1000.0} seconds"                # :434
            if self.open_as_separate_images:                   # :435
                if imp2.stack_size() > MAX_SEPARATE and not IJ.is_macro():  # :436
                    ok = IJ.show_message_with_cancel(          # :437-439
                        "Import>Image Sequence",
                        f"Are you sure you want to open {imp2.stack_size()} "
                        "separate windows?\nThis may cause the system to become "
                        "very slow or stall.",
                    )
                    if not ok:                                 # :440
                        return None
                self._open_as_separate_images(imp2)            # :442
            else:
                imp2.show(time_str)                            # :444
            if is_virtual and getattr(planes, "_last_overlay", None) is not None:  # :445-449
                imp2.set_overlay(planes._last_overlay)
        IJ.show_progress(1.0)                                  # :454
        # `:455-484` records the call for the macro recorder. PyFiji has no
        # Recorder (ADR 0008), so the whole block is absent — including the
        # `bitDepth!=defaultBitDepth` test that `defaultBitDepth` exists for.
        self.image = imp2
        return imp2

    def _open_as_separate_images(self, imp):
        """openAsSeparateImages, FolderOpener.java:507-519."""
        stack = imp.planes                                     # :508
        directory = stack.get_directory()                      # :509
        skip = 0                                               # :510
        for n in range(1, stack.size() + 1):                   # :511
            imp2 = IJ.open_image(directory + stack.get_file_name(n))  # :512
            if skip <= 0:                                      # :513
                if imp2 is not None:
                    imp2.show()                                # :514
                    skip = imp2.stack_size() - 1               # :515
            else:                                              # :516
                skip -= 1                                      # :517


def _open_as_file_info_stack(stack: FileInfoVirtualStack, path: str, first_fi=None) -> None:
    """openAsFileInfoStack, FolderOpener.java:525-550."""
    from pyfiji.ij1 import file_info as fi_module          # noqa: PLC0415

    d = os.path.dirname(path)
    name = os.path.basename(path)
    info = opener.get_tiff_info(d, name)                   # :526
    if not info:                                           # :527-528
        return
    n = info[0].n_images                                   # :529
    if len(info) == 1 and n > 1:                           # :530
        base = first_fi if first_fi is not None else info[0]
        size = base.width * base.height * base.bytes_per_pixel()  # :531
        for i in range(n):                                 # :532
            fi = copy.copy(info[0])                        # :533
            fi.n_images = 1                                # :534
            fi.long_offset = fi.get_offset() + i * (size + fi.get_gap())  # :535
            stack.add_image(fi)                            # :536
    else:                                                  # :538
        for fi in info:                                    # :539
            if fi.file_type == fi_module.RGB48:            # :540
                for slice_n in range(1, 4):                # :541
                    fi2 = copy.copy(fi)                    # :542
                    fi2.slice_number = slice_n             # :543
                    stack.add_image(fi2)                   # :544
            else:
                stack.add_image(fi)                        # :547


def use_info(info):
    """useInfo, FolderOpener.java:521-523 — **and it is true for `""`**.

        return info!=null && !(info.startsWith("Software")||info.startsWith("ImageDescription"));

    The empty string is not null and starts with neither word, so it passes — and
    that one line is why every slice of an imported PGM folder has a blank label.
    See `_read_planes`' label block for the chain it sits in.
    """
    return info is not None and not (info.startswith("Software")
                                     or info.startswith("ImageDescription"))


def _error_titled(title, msg):
    """`IJ.error(title, msg)` with a caller-supplied title — `getFilteredList`'s."""
    IJ.error(title, msg)


def _error(msg):
    """FolderOpener.error, FolderOpener.java:503-505 — note the title.

    `"Import>Image Sequence"` with a bare `>` and no spaces, which is neither the
    menu path as displayed nor the command name. Reproduced verbatim: it is what a
    teammate sees in the dialog's title bar.
    """
    IJ.error("Import>Image Sequence", msg)


def _listing(directory):
    """`new File(directory).list()` — the names, or `None` if it is not a directory.

    ij1's `File.list()` returns null for a path that is missing *or* is a plain file,
    and both land on the same `"---"`. `os.listdir` raises instead, so the null is
    reproduced here rather than left to a caller's `try`.
    """
    try:
        return sorted(os.listdir(directory))
    except OSError:
        return None


def _slice_label(imp, n):
    """`imp.getStack().getSliceLabel(n)` — the **raw** label, not the short one.

    `ImageStack.getSliceLabel` returns `label[n-1]` verbatim (`ImageStack.java:262
    -267`); `getShortSliceLabel` is the one that truncates and strips a suffix, and
    `FolderOpener` does not use it. So an empty label arrives here as `""` and a
    missing one as `None`, which is the distinction `use_info` turns on.
    """
    labels = imp.slice_labels
    if not labels or not (1 <= n <= len(labels)):
        return None
    return labels[n - 1]


def _parent(directory):
    """`new File(directory).getParent()` — `None` at a filesystem root.

    Java's is *lexical*: it returns the text before the last separator without
    touching the disk, and `null` when there is none. Two things have to be
    reproduced rather than delegated. `File`'s constructor **normalises away a
    trailing separator**, so `getParent()` of `C:/a/b/` is `C:/a` and not `C:/a/b`;
    and at a root it is `null` where `os.path.dirname` gives `""`, which would then
    be listed as the *current working directory* — a silently wrong import in place
    of ij1's "Directory not found".
    """
    stripped = directory.rstrip("/\\")
    if not stripped or stripped.endswith(":"):
        return None
    parent = os.path.dirname(stripped)
    if not parent or parent == stripped:
        return None
    return parent


def _parse_double(s):
    """Tools.parseDouble(String) — NaN rather than an exception (`Tools.java:78-85`).

    The one line that makes `"---"` benign. `float("---")` raises where
    `Double.parseDouble` inside ij1's try/catch yields NaN, and the caller's
    `!Double.isNaN(count)` then leaves `nFiles` alone.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


def _is_nan(x):
    """`Double.isNaN` — the identity comparison, because `math.isnan` would reject the
    `None` a missing option could still be here."""
    return x != x

#: `IJ_Props.txt`'s `import01`, and the other props value that is a bare class name. The dialog is
#: built and answered; `run` then refuses at the opening (#40), which is `FolderOpener.run`'s own
#: boundary and what #41 replaces.
#:
#: **And it is in the menu as of #41**, which measured the submenu #40 had to leave empty:
#: `File ▸ Import` has **53** rows in Fiji, ij1's twelve and forty-one of Fiji's own
#: (`docs/wayfinder/import-menu.tsv`). So the row is reachable by click as well as by `IJ.run` and
#: Ctrl+L, and it is one of the two **clickable leaves** that do anything.
#: `url_opener.MENU_ROWS`' `URL...` is the other, as of #56.
#:
#: **The denominator is 49 and not 53**, corrected by #153, which is the third instance of a
#: count being right about its arithmetic and wrong about the population it counted over.
#: `import-menu.tsv`'s 53 rows are **49 items, three separators and one submenu**
#: (`QuickPALM`, whose own three leaves are a level down and not among the 49) — and
#: `command-inventory.tsv` splits the same submenu the same way, which is two references
#: agreeing rather than one being quoted. A separator cannot do anything, so *"two of the
#: fifty-three"* quantified over a set four of whose members were never eligible. Fifty-three
#: is still the right number for *rows in the menu*, which is what #41 measured and said.
MENU_ROWS = {"Image Sequence...": ""}                     # import01
MENU_COMMAND = FolderOpener
