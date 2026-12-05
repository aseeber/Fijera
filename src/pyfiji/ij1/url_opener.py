"""TRANSCRIPTION — ij/plugin/URLOpener.java, three of its four arguments.

`URLOpener` is the class behind **37 of the 42 rows** of `File ▸ Open Samples`: every
one of `IJ_Props.txt`'s thirty `open<NN>` rows, `Cache Sample Images ` from
`Menus.java:116`, and six of Fiji's own with an absolute URL in place of a name (#47).
It is also `File ▸ Import ▸ URL...` (`import08`).

**All four arguments are built.** `"cache"` is `Cache Sample Images `
(`:28-29`), a **sample name** is the other 36 rows (`:32-60`, see `open_sample`),
`""` — as of #56 — is `File ▸ Import ▸ URL...`: a *"Enter a URL"* dialog (`:64-67`) and
then a five-way dispatch on what was typed (`:75-104`), and a path ending
`StartupMacros.txt` installs macros through `MacroInstaller`.

**The two halves are not the same code with a different argument**, which is the cheapest
thing to get wrong here. `:83-103` is `:32-60` minus `convertGrayJpegTo8Bits` and minus
the `flybrain`/`t1-head` mid-slice jump, and one layer down the readers differ again —
`openJpegOrGifUsingURL` (`Opener.java:668-677`) is two lines where `openJpegOrGif`
(`:698-746`) is forty. Diffing the two arms is how `open_url_image` was written and what
its docstring records.

A sample name reaching `open_sample` **opens the image for 34 of the 36 and refuses for
2** — read the split off `executer`'s two dictionaries, not off this sentence, which has been
wrong four times. It refuses from *inside* rather than at the door: which rows work is a
property of ADR 0012's reader set, not of this dispatch, so `executer.OPEN_SAMPLES_GAPS`
answers a click before it gets here and the arms below name what is missing when one does.
After #50 nothing in the submenu is silent — every row either opens or says what is absent,
and after #57 the two that refuse name an AWT surface rather than a decoder.

TIER (ADR 0014) — **invariant, for all thirty-five rows this module puts on screen.**
`Cache Sample Images ` moves nothing #43's reference has a column for, and **every** image
row has a cell identical against the 8-bit and the 16-bit specimen: the row replaces the
front image outright, so nothing about the outgoing one survives into the observable.
Measured, in `docs/wayfinder/command-effects.tsv`'s `tier` column, and asserted against both
recorded cells in `tests/test_bat_cochlea_volume.py`, `tests/test_open_samples_rows.py`,
`tests/test_composite_image.py` and `tests/test_jdk_decoded_rows.py` rather than as
cross-specimen agreement, which an unbuilt row satisfies for free. (This said *"each of the
eleven image rows"* through #52, #55 and #57 while the heading above it was corrected three
times — the same drift the paragraph below warns about, in the paragraph doing the warning.)

WHAT THIS ROW'S EVIDENCE IS, SINCE IT HAS NO OBSERVABLE
------------------------------------------------------
#43's effect reference has a column for every kind of change a Fiji command makes to
the running application, and `Cache Sample Images ` moves **none** of them: no image,
no window, no title, no preference. Its whole effect is a directory filling up, which
is off the instrument. So *"the observable matched"* is not available here and an
assertion that nothing happened would pass against an empty method.

The evidence is by decomposition, and `tests/test_cache_samples.py` says the same
thing from the other side:

1. `sample_image_names` reduces the 45 rows of the live submenu to 36 names, asserted
   against the inventory a Fiji with the real menu up wrote (`#47`).
2. `image_url` turns each into a URL from the `images.location` preference, all 36
   asserted, both branches covered.
3. The bytes land, and `docs/wayfinder/open-samples-digests.tsv` is the committed
   table of what they are — 66,067,704 bytes against `tools/samples_survey.py`'s
   `TRACKED_BYTES`, so the bytes themselves stay in the git-ignored build tree.
   (Three tickets say *"24.1 MB"*; #45 and #48 each also say *"64 MB"* a few lines
   away, and the measured total is the figure above. ~~*"a tracked tree an order of
   magnitude smaller"*~~ — true at #48's 5.8 MiB and **false** by
   [#630](https://github.com/aseeber/PyFiji/issues/630), where the tracked tree passed
   56.6 MB and the ratio reached 1.17. #48 removed a stale *number* from this claim and
   left a stale *magnitude*; both figures are now written down and no multiple is.)

**And ij1 has no existence check** (`:166-181`): clicking the row twice downloads
63.0 MiB twice. That is reproduced. ADR 0005 makes the running Fiji the target, so a
faithful reimplementation is not quietly more considerate than the original — and
`test_a_second_click_downloads_everything_again` is the tripwire that keeps it that
way.

`Opener.updateUrl` is **not** on this path. It rewrites `nih.gov` hosts (`:513-524`)
and `cacheSampleImages` calls `download` directly, so none of the 36 URLs is touched
by it — worth stating because `Opener.openURL` *does* call it two lines in, and the two
paths look interchangeable until you need one of them to be.
"""
from __future__ import annotations

import os
import urllib.request

from pyfiji.ij1 import menus, opener, plugin_installer, prefs
from pyfiji.ij1.ij import IJ, URL2, get_directory
from pyfiji.ij1.image_plus import ImagePlus

#: The submenu whose rows are the sample list — `Menus.getImageJMenu("File>Open
#: Samples")` (`:188`), and PyFiji now walks the same live menu rather than a table.
#: Spelled the way `menus.find_menu` spells a path, which is the reference's spelling
#: and not ij1's `">"`; see that function for why.
SUBMENU = "File > Open Samples"


def sample_name(command):
    """`:198-200` — the name inside a command-table value, or `None`.

        String[] items = command.split("\\"");
        if (items.length!=3) continue;
        String name = items[1];

    Three fields means exactly two quotes: `ij.plugin.URLOpener("blobs.gif")` splits
    into the class, the name and `)`. Anything else is dropped, and ij1 uses that as a
    *filter* rather than as a parse failure — the five `.ijm` rows Fiji adds have a
    command value of `script:File/Open_Samples/Spirals_.ijm`, no quotes at all, so they
    fall out here and never reach the name list.

    **In PyFiji they fall out one guard earlier**, at `:197`: no props value and no
    measured class backs a row whose command is a macro file, so `menus` has no entry
    for them at all and #47 left them deliberately silent. This guard is therefore
    live code that `sample_image_rows` cannot reach today, and
    `test_the_quote_split_drops_a_macro_row` covers it with the five values Fiji
    itself held, out of the committed inventory.
    """
    items = command.split('"')
    if len(items) != 3:
        return None
    return items[1]


def sample_image_rows():
    """`getSampleImageNames`, `:185-204`, as `(label, name)` pairs.

    ij1 returns names alone. The label comes back too because the digest table needs
    a column for it and the walk is the only place the two are side by side; one walk
    with two projections beats a second walk that could disagree with the first.

    THE THREE SUBTRACTIONS, all in one loop, and each a different mechanism:

    * **Separators** (`:193`) go on `menuItem.getActionListeners().length == 0`, with
      ij1's own hedge as the comment — `// separator?`. Not a label comparison, and
      **redundant for these 45 rows**: an AWT separator's label is `-`, which has no
      command-table entry, so `:197` would drop it anyway. PyFiji's row is a string
      and a separator *is* `"-"`, so the shape this can test is that they never reach
      the parse.
    * **`Cache Sample Images `** (`:195`) goes on `label.contains(...)` — a substring,
      so the trailing space on the real label does not enter into it. That space is
      load-bearing elsewhere, because `Menus.getCommands()` is keyed by exact menu
      text; here it is not.
    * **The five `.ijm` rows** go on the quote-split — see `sample_name`.

    The lookup is `Menus.getCommands()` itself as of #68, restricted to nothing: ij1
    looks each label up in the whole command table (`:196`) and the label is the key, so
    a per-submenu table was a narrowing PyFiji had no reason for once the real one
    existed.

    **The walk is the live menu, as ij1's is** (`Menus.getImageJMenu("File>Open
    Samples")`, `:188`) — which makes the count a property of the launch. With no
    install it is **30**; the six rows Fiji's `Samples_` and `TopoJ_` jars add come back
    with [#69](https://github.com/aseeber/PyFiji/issues/69), and their command-table
    entries are `executer.FIJI_SAMPLE_ROWS`. That is the same shape ADR 0017 §4 gives
    the whole menu, applied to one submenu: ij1 with no `plugins/` caches thirty
    samples too.
    """
    commands = menus.get_commands()
    out = []
    for item in menus.find_menu(SUBMENU).items:          # :191
        label = item.label
        if item.separator:                              # :193 — see above
            continue
        if "Cache Sample Images" in label:              # :195
            continue
        command = commands.get(label)
        if command is None:                             # :196-197
            continue
        name = sample_name(command)                     # :198-200
        if name is None:
            continue
        out.append((label, name))                       # :201
    return out


def sample_image_names():
    """`getSampleImageNames`' own return: the 36 names, in menu order."""
    return [name for _label, name in sample_image_rows()]


def image_url(url_or_name):
    """`imageURL`, `:108-110`.

        return urlOrName.indexOf("://")>0 ? urlOrName : Prefs.getImagesURL()+urlOrName;

    The `>0` is transcribed rather than tidied to `>=0`: a name *starting* with `://`
    reports index 0, fails the test and gets the preference glued in front of it. No
    sample is shaped that way, so it is a defect with no consequence — which is the
    kind ADR 0005 is most insistent about, because a reimplementation that fixes it
    diverges where nobody is looking.
    """
    if url_or_name.find("://") > 0:
        return url_or_name
    return prefs.get_images_url() + url_or_name


def image_urls():
    """`image_url` over the whole list — 30 through the concatenation, 6 through the
    other arm."""
    return [image_url(name) for name in sample_image_names()]


def sample_file_name(name):
    """`:171` — `name.substring(name.lastIndexOf("/") + 1)`, the basename.

    The `+ 1` is what makes this work for a relative name too: `lastIndexOf` returns
    -1, so the substring starts at 0 and `blobs.gif` comes back whole. Six of the 36
    are absolute URLs and this is what stops them writing a nested tree.
    """
    return name[name.rfind("/") + 1:]


def _write(path, name, data):
    """`:172-178` — the write, and ij1's own handling of a failed one.

    An `IOException` here is **logged and swallowed**: the loop moves to the next
    sample, so a read-only directory produces 36 log lines and no dialog.

    The log line names the **argument**, not the file — `IJ.log(names[i]+": "+e)` at
    `:177`. For the six absolute-URL rows that means the whole URL appears in the log,
    which is the difference between this and the basename a reader reaches for.
    """
    try:
        with open(path, "wb") as out:                   # :173-175
            out.write(data)
    except OSError as e:                                # :176
        IJ.log(f"{name}: {e}")                          # :177


def cache_sample_images():
    """`cacheSampleImages`, `:152-183` — the row's whole behaviour.

    `IJ.getDirectory("imagej")+"samples"` (`:156`) is #46's one notion of the ImageJ
    directory, which is the real reason this ticket was blocked on that one: two
    notions would have put the cache somewhere the preferences reader was not looking.

    `mkdir` and not `mkdirs` (`:159`): a missing *parent* is a failure ij1 reports and
    returns from, not a tree it builds for you.

    **`:155`'s empty-list guard cannot fire here**, and the reason is one line ij1 has
    that this does not: `:189-190` returns an empty array when
    `Menus.getImageJMenu("File>Open Samples")` is null, which is a real state in ij1
    before the menu bar is built. PyFiji's submenu is a constant table, so the walk
    always yields 36. The guard is kept rather than dropped because it is ij1's own
    first statement about the list and a later ticket that makes the menu dynamic would
    want it; the citation says it is inert.

    The escape poll is at the **end** of the body (`:179-180`), and where it sits is
    almost entirely unobservable: the end of iteration *k* and the top of *k+1* are
    adjacent, so either position writes iteration *k*'s file, and `IJ.resetEscape()` at
    `:165` closes the one remaining difference by clearing a flag that arrived set. The
    single case that distinguishes them is escape on the **last** sample, where ij1
    beeps and a top-of-body poll would not — which is the only thing
    `test_escape_on_the_last_sample_still_beeps` can hold onto, and it was a surviving
    mutation that established that.
    """
    names = sample_image_names()                        # :153
    n = len(names)
    if n == 0:                                          # :155 — unreachable, see below
        return
    directory = get_directory("imagej") + "samples"      # :156
    if not os.path.exists(directory):                   # :157-158
        try:
            os.mkdir(directory)                         # :159
        except OSError:
            IJ.error("Unable to create directory:\n \n" + directory)   # :161
            return                                      # :162
    IJ.reset_escape()                                   # :165
    for i, name in enumerate(names):                    # :166
        IJ.show_status(f"{i + 1}/{n} ({name})")         # :167
        url = image_url(name)                           # :168
        data = plugin_installer.download(url, None)     # :169
        if data is None:                                # :170
            continue
        path = os.path.join(directory, sample_file_name(name))    # :171
        _write(path, name, data)                         # :172-178
        if IJ.escape_pressed():                         # :179
            IJ.beep()                                   # :180
            break
    IJ.show_status("")                                  # :182


def wrap_composite(url_or_name, imp):
    """`URLOpener.java:42-51`'s two arms. Returns the image, wrapped or not.

    `:41` is the `getOriginalFileInfo()` fetch and is **not** here — the caller does it and
    passes the result in, which is why the span starts at `:42`. Both callers cite `:41`
    (resp. `:88`) on their own line.

        FileInfo fi = imp.getOriginalFileInfo();                          // :41
        if (fi!=null && fi.fileType==FileInfo.RGB48)                      // :42
            imp = new CompositeImage(imp, IJ.COMPOSITE);                  // :43
        else if (imp.getNChannels()>1 && fi!=null && fi.description!=null
                 && fi.description.indexOf("mode=")!=-1) {                // :44
            int mode = IJ.COLOR;                                          // :45
            if (fi.description.indexOf("mode=composite")!=-1)             // :46
                mode = IJ.COMPOSITE;
            else if (fi.description.indexOf("mode=gray")!=-1)             // :48
                mode = IJ.GRAYSCALE;
            imp = new CompositeImage(imp, mode);                          // :50
        }

    **THE SECOND ARM IS GATED ON THE DESCRIPTION, NOT ON THE CHANNEL COUNT.** Both
    conditions are needed and the description is the one a reading drops: a multi-channel
    TIFF with no `mode=` line in its ImageJ header is shown as a **plain** `ImagePlus`,
    channels and all. This function used to test `n_channels > 1` alone, and the two
    disagree — that version would refuse a row ij1 opens. No `File ▸ Open Samples` row is
    shaped that way (all five that reach the second arm carry `mode=composite` or
    `mode=color`), so the difference is unobservable *here* and is exactly the kind ADR
    0005 says to get right anyway.

    `mode=` and not `mode` — the substring includes the equals sign, so a header with a
    bare `mode` line would not match, and `indexOf` means *anywhere* in the description
    rather than at the start of a line. Both are `composite_image.mode_for`'s.

    **`Opener` has a similar test one layer down** (`Opener.java:1101-1115`'s
    `makeComposite`, transcribed as `opener.make_composite`), and it does not make this one
    redundant: `new ImagePlus(String)` copies a `CompositeImage` back into a plain one
    field by field (`ImagePlus.java:143-156`), so whatever the reader wrapped arrives here
    unwrapped. **Nor are the two gates the same** — `makeComposite` also accepts an image
    whose header said `hyperstack=true` without naming a mode, and rejects a packed RGB
    one, where this arm tests only the count and the `mode=`.

    That copy is why `open_as_hyperstack` is set *here* for every `File ▸ Open Samples`
    row and not by `FileOpener`'s `hyperstack=` line: the flag is not on the copy list,
    so the one that decides each row's slider band is `CompositeImage.java:95-96`'s
    `channels!=stackSize`.

    WHICH ARM EACH OF THE SIX ROWS TAKES
    ------------------------------------
    Five reach the second arm: `Confocal Series` and `Mitosis (5D stack)` at
    `channels=2`, `Fluorescent Cells` at 3, `Organ of Corti (4D stack)` at 4 and
    `Neuron (5 channels)` at 5 — the last with `mode=color` where the others have
    `mode=composite`. That one difference is the whole of why `Neuron`'s `img.lut` is red
    and three of the others' is the grayscale ramp; see `composite_image`.

    **`HeLa Cells (48-bit RGB)` takes the first arm**, which #52 made live by building the
    RGB48 read. Its own file is already a composite by then — `FileOpener.java:135-142`
    wrapped it — and the copy above undid that, so this re-wraps it, with `IJ.COMPOSITE`
    hard-coded at `:43` rather than read off the description. The row still refuses, one
    layer further on: its overlay holds a `TextRoi`, which `roi_decoder` refuses by name
    (#54), so #60 is what it waits on now.
    """
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.opener import TYPE_RGB48

    fi = imp.original_file_info()                       # :41
    if fi is not None and fi.file_type == TYPE_RGB48:   # :42
        # `:43` — COMPOSITE unconditionally, **not** `rgb48_mode_for(fi.description)`. So a
        # 48-bit RGB TIFF whose header says `mode=color` is blended here even though
        # `FileOpener.java:137-138` honoured that line one layer down, and the copy in
        # between is what makes the disagreement reachable.
        return composite_image.wrap(
            imp, composite_image.COMPOSITE, channel_luts=fi.channel_luts,
            display_ranges=fi.display_ranges)
    if (imp.n_channels > 1 and fi is not None           # :44
            and fi.description is not None and "mode=" in fi.description):
        return composite_image.wrap(
            imp, composite_image.mode_for(fi.description),   # :45-49
            channel_luts=fi.channel_luts,
            display_ranges=fi.display_ranges)                # :50
    return imp


def open_sample(url_or_name):
    """`URLOpener.run`'s sample arm, `:32-60` — one row, on screen.

    **All eleven of #45's rows resolve through this and ADR 0012's TIFF reader**, and
    each one's whole observable is asserted against Fiji's own two cells —
    `tests/test_bat_cochlea_volume.py` for the first and
    `tests/test_open_samples_rows.py` for the other ten. Between them they cover the
    branches this function has: the mid-stack jump at `:57-59` (two rows), the fi fill at
    `:52-55` (all eleven), and the gate at `:41-51` (none of the eleven, five of the
    twenty-five refusals).

    THE FI FILL IS THE ONLY LINE HERE WITH A LASTING EFFECT
    ------------------------------------------------------
    `:52-55` is the whole reason a sample's `img.fi` names a URL at all::

        FileInfo fi = imp.getOriginalFileInfo();
        if (fi!=null && (fi.url==null || fi.url.length()==0)) {
            fi.url = url;
            imp.setFileInfo(fi);
        }

    The guard is on the URL being **absent or empty**, and `open_zip`'s stream path
    leaves it empty rather than null (`TiffDecoder.java:90`) — so the empty test is the
    live one and the null test is dead on this path. Between them `open_zip` and this
    produce the row's two-part cell: the archive on disk, then the URL it came from.

    `setFileInfo(fi)` is a **no-op through a mutation**: `fi` is already the object
    `getOriginalFileInfo` returned, so the field is set before the setter is called.
    ij1's own call does one thing this cannot — `setFileInfo` nulls `fi.pixels` and
    fires a `SAVED` notification when `fi.imageSaved` is set (`ImagePlus.java:916-925`)
    — and neither field exists here. Transcribed as the assignment it is, with the two
    absent effects named.

    NOT TRANSCRIBED, and each one is somebody's ticket rather than a shortcut:

    * **`:38-39`, `convertGrayJpegTo8Bits`** for a `COLOR_RGB` result. **Still not
      transcribed here, and #57 is why it is not needed here**: no zipped-TIFF row can be
      RGB, and the eleven JPEG rows reach the *same* call one layer down, inside
      `opener.open_jpeg_or_gif` (`Opener.java:708-709`). Two call sites in ij1, one of them
      unreachable from this path — so a transcription of this line would fire on nothing and
      a reader who saw it missing would look for the collapse in the wrong module.
    * **`:40`, `WindowManager.checkForDuplicateName = true`**, which makes the *next*
      `addWindow` rename a colliding title. PyFiji's `make_unique_name` exists
      (`window_manager.py`) and nothing sets a flag to arm it; the eleven sample titles
      are distinct and the precondition's two windows are `second` and `s.tif`, so no
      measured row can collide. A row opened twice would, and that is a real gap.
    * **`:56`, `Opener.getLoadRate`**, the *"(2.3MB/sec)"* suffix `show` puts in the
      status line. It needs a start time this has (`:33`) and a formatter this does not,
      and the status line is not in #43's reference.
    * **`:57-59`, the `flybrain`/`t1-head` mid-slice jump.** `imp.setSlice(size/2)`
      for exactly two title prefixes, and `Fly Brain` is one of the eleven — so it is
      transcribed rather than dropped, since the row it changes is in scope.

    **THE `fi` FETCH IS BEFORE THE GATE, AND THAT IS ij1's ORDER** (`:41`, then `:42-51`).
    It was after until a review noticed: ij1 captures the `FileInfo` from the image the
    reader returned and then reuses **that object** through the gate and the fill, so when
    the gate replaces `imp` with a `CompositeImage` the fill still writes the original's
    `FileInfo` and `setFileInfo` attaches it to the new one. Fetching afterwards asks the
    *wrapped* image instead — a different object, and on a path where the lazy branch could
    supply one where ij1 had null.

    **No test distinguishes the two orders, and that was measured rather than assumed.** The
    whole suite passes either way, and the mutant that puts the fetch back after the gate is
    kept in #56's sweep as an *expected* survivor. A specimen was built to try to separate
    them — `FluorescentCells.tif`'s bytes, lifted out of its zip and served at a `.tif` URL,
    which is the only way to reach the gate *and* the fill on one image — and it did not:
    `wrap_composite` returned the same object, so both orders read the same `FileInfo`.
    Corrected anyway, because ADR 0005 is about the original's order and not about what a
    test happens to be able to see.
    """
    url = image_url(url_or_name)                        # :34
    imp = ImagePlus.from_path_or_url(url)               # :35
    if imp is None:
        return
    fi = imp.original_file_info()                       # :41 — BEFORE the gate, as ij1 does
    imp = wrap_composite(url_or_name, imp)              # :42-51
    if fi is not None and not fi.url:                   # :52
        fi.url = url                                    # :53
        imp.file_info = fi                              # :54 — see above
    imp.show()                                          # :56
    title = imp.title                                   # :57
    if title is not None and title.startswith(("flybrain", "t1-head")):   # :58
        imp.set_slice(imp.stack_size() // 2)            # :59
    return imp


#: `URLOpener.url`'s **initialiser**, `:18`, named separately from the field it initialises.
#:
#: ij1 has one static with an initial value and no way to ask what that value was. PyFiji
#: needs to: `_url` below is process-wide by construction, so anything that wants *"what a
#: fresh session offers"* — a test, `url_open_survey --check` — has to compare against
#: something a previous dialog cannot have moved. One constant and one variable, where ij1
#: has the variable only, and the duplication is what makes the session-start state
#: assertable at all.
#:
#: **The root is not the samples' root.** `IJ.URL2` is `http://imagej.net/ij` (`ij.URL2`),
#: so this resolves under `/ij/images/` while `image_url` above reads the `images.location`
#: preference, `http://imagej.net/images/`. That is why the one measured cold-path cell in
#: #43's whole reference is this row's: the default is not one of the 36 cached samples, so
#: `openCachedImage` misses.
DEFAULT_URL = URL2 + "/images/clown.gif"

#: `URLOpener.url`, `:18` — **the static field**, so the dialog remembers within a session:
#: it is reassigned from `getNextString()` on every use (`:71`) and the *first* dialog of a
#: session therefore offers `clown.gif` while a later one offers whatever was last entered.
#: Module-level for the reason `folder_opener`'s two statics and `undo`'s slot are: ij1's is
#: a static and a per-instance copy would not be one.
_url = DEFAULT_URL


def java_trim(s):
    """`String.trim()`, and **not** Python's `strip()`.

    Java trims characters `<= U+0020` only (`String.java`'s own contract: *"whose value is
    less than or equal to `'U+0020'`"*). Python's `str.strip()` removes every Unicode
    whitespace character, so a URL pasted with a no-break space (U+00A0) — which a browser's
    address bar and a PDF both produce — would be trimmed here and **not** by ij1, and the
    request would go to a different string. One line, and it is the difference between
    reproducing `:72` and improving on it, which ADR 0005 forbids.

    Reachable, unlike most of this class's off-by-ones: the argument is whatever a user
    pasted into the dialog.
    """
    return s.strip("".join(chr(c) for c in range(0x21)))


def no_extension(url):
    """noExtension, URLOpener.java:112-122 — *"is this a web page?"*, by the last dot.

        if (url.contains(".jpg?")||url.contains(".jpeg?")||url.contains(".png?"))
            return false;
        int lastSlash = url.lastIndexOf("/");
        if (lastSlash==-1) lastSlash = 0;
        int lastDot = url.lastIndexOf(".");
        if (lastDot==-1 || lastDot<lastSlash || (url.length()-lastDot)>6)
            return true;  // no extension
        else return false;

    **The early return is the whole reason the method is not two lines** (`:113-114`): a
    thumbnail URL like `…/photo.jpg?w=600` has its last dot inside the query string, so
    every test below it would call it extensionless and send it to a browser. Three
    extensions get the exemption and `.gif?` does **not** — the same omission
    `Opener.openURL:460` has, in a second class, which is worth noticing precisely because
    the two lists were written to match and one of them is short.

    Three clauses under it, and each catches a different shape:

    * **`lastDot==-1`** — `http://example.com/page`.
    * **`lastDot<lastSlash`** — a dot in a *directory* name and none in the last segment.
      `…/v1.2/page` is the obvious example and does **not** discriminate: it is 7 characters
      from its last dot, so the length rule below catches it anyway. `http://x/a.b/cd` is
      the one that does — 5 characters, so without this clause it would be called an
      extension. A mutation sweep found that gap: the clause survived deletion until the
      short specimen was added.
    * **`lastSlash` is reset from -1 to 0 (`:116`) and the reset cannot be observed.** For a
      string with no slash, `lastDot` is either -1 — in which case the first clause has
      already returned true — or `>= 0`, and `0 <= lastDot` is neither `< -1` nor `< 0`. So
      both spellings agree on every possible input. Transcribed because it is ij1's line and
      recorded as inert, in the shape `CONTEXT.md`'s twelfth caution asks for: the *proof*
      of inertness rather than a claim that it matters.
    * **`(url.length()-lastDot)>6`** — the length rule, and the one a reading gets wrong.
      It counts the dot **and** everything after it, so five characters of extension pass
      and six do not: `.tiff` (5) is an extension and `.tiffff` (7) is a web page. The
      boundary is `.xxxxx`, exactly 6 including the dot.

    **`>6` and not `>=6`** is measurable from a URL nobody would write by hand and matters
    for one real case: `.jpeg?` and `.html#` are both six, which is why the two live-looking
    clauses above and beside it do not overlap by accident.
    """
    if ".jpg?" in url or ".jpeg?" in url or ".png?" in url:   # :113
        return False                                          # :114
    # `:115-121`, and they are **byte for byte** `Opener.isText`'s `:299-305` — so the six
    # lines live in one place and this is the caller with the query-string prefix in front.
    # #61 found the duplication; it was inlined here until then, and a findings document
    # briefly claimed the shared home before the delegation existed.
    return opener.looks_extensionless(url)                    # :115-121


def enter_a_url_dialog(url):
    """`:64-67` — the dialog, built but not shown. Four statements, no new field kinds.

        GenericDialog gd = new GenericDialog("Enter a URL");
        gd.setInsets(10, 32, 0);
        gd.addMessage("Enter URL of an image, macro or web page", null, Color.darkGray);
        gd.addStringField("URL:", url, 45);

    Separated from `run`'s dispatch so that the layout can be asserted without a fetch —
    ij1 has no such method, and the alternative is a test that reaches into the middle of
    `run`.

    **The font argument is `null`**, where `FolderOpener`'s two hints pass `IJ.font10`
    (`FolderOpener.java:580,584`). So this message keeps the dialog's own 12 px font and is
    a 23 px row where theirs are 21 — the one three-argument `addMessage` in the built set
    that does not change the row height. Only the colour is shared, which is why
    `generic_dialog.DARK_GRAY` moved there.

    **45 columns puts the field past `addStringField`'s `columns<=8` boundary** (`:300`),
    so its `gridwidth` is `REMAINDER` and it is the last item of its row — the same rule
    the Import dialog's `Dir:` at 60 takes and `Count:` at 6 does not. And a string field
    does **not** narrow itself by two the way a numeric one does (`:184`), so 45 columns is
    45 columns.

    **Four statements, three of them `gd.` calls** — the construction plus `setInsets`,
    `addMessage` and `addStringField`. #56's ticket says "three calls", counting the three;
    `test_the_dialog_is_the_four_calls_ij1_makes` counts the statements. Same dialog.

    `setInsets(10, 32, 0)` applies to the **message only** — the flag is consumed by the
    next `add*` — so the string field takes `addStringField`'s own `(5,0,5,0)`.
    """
    from pyfiji.ij1.generic_dialog import DARK_GRAY, GenericDialog

    gd = GenericDialog("Enter a URL")                                     # :64
    gd.set_insets(10, 32, 0)                                              # :65
    gd.add_message("Enter URL of an image, macro or web page",             # :66
                   None, DARK_GRAY)
    gd.add_string_field("URL:", url, 45)                                  # :67
    return gd


def open_url_image(url):
    """`:83-103` — the fifth arm, and the only one that puts an image on screen.

        IJ.showStatus("Opening: " + url);
        double startTime = System.currentTimeMillis();
        ImagePlus imp = new ImagePlus(url);
        WindowManager.checkForDuplicateName = true;
        ...the CompositeImage gate...
        if (fi!=null && (fi.url==null || fi.url.length()==0)) { fi.url = url; ... }
        imp.show(Opener.getLoadRate(startTime,imp));

    **This is `:32-60`'s arm with three lines missing, and the differences are asserted
    rather than noted** (the ticket's own criterion). Against `open_sample`:

    * **No `convertGrayJpegTo8Bits`** (`:38-39` has it, this does not). So a grey JPEG
      fetched here stays `COLOR_RGB` where the same file as a *sample* collapses to 8-bit —
      and it is missing **twice over**, because `openJpegOrGifUsingURL` does not call it
      either where `openJpegOrGif` does (`Opener.java:708-709`). Two omissions, one
      outcome; a reader who patched only one would still be right, which is why both are
      named.
    * **No mid-slice jump** (`:57-59` has it, this does not). `flybrain` and `t1-head`
      opened *by URL* stay on slice 1 — reachable, since both are real sample names and
      `imageURL` would accept either, and it is ij1's own asymmetry rather than an
      oversight worth fixing.
    * **`IJ.showStatus("Opening: " + url)`** (`:84`) is here and not there.

    THE `fi.url` FILL IS DEAD ON THIS ARM FOR EVERY IMAGE THIS ARM CAN OPEN
    =====================================================================
    `:99-102` guards on the URL being absent or empty, and `getOriginalFileInfo` has
    already filled it: the outer `ImagePlus(String)` set its own `url` field
    (`ImagePlus.java:154-155`, since `://` is guaranteed by the prefixing at `:73-74`), and
    the lazy branch (`:2461-2469`) puts that into a fresh `FileInfo` the moment `:88` asks.
    So on the GIF/JPEG arm the fill cannot fire, and the URL in `img.fi` is the *lazy
    constructor's*, not this line's.

    It is **live on the `.tif` arm**, and that is the whole difference between the two:
    `openTiff(InputStream, name)` supplies a real `FileInfo` whose `url` is the empty
    string (`TiffDecoder.java:90`), so `fileInfo` is not null, the lazy branch is skipped,
    and the or-empty test is what fills it. Same four lines, two paths, one reachable
    branch each — which is why they are transcribed here rather than assumed inert.

    NOT TRANSCRIBED, both shared with `open_sample`'s list
    ----------------------------------------------------
    `:87`'s `WindowManager.checkForDuplicateName = true` (nothing arms
    `make_unique_name`) and `:103`'s `Opener.getLoadRate` (the *"(2.3MB/sec)"* status
    suffix, which is not in #43's reference).

    **THE `fi` FETCH IS BEFORE THE GATE, AND THAT IS ij1's ORDER** (`:88`, then `:89-98`).
    It was after until a review noticed: ij1 captures the `FileInfo` from the image the
    reader returned and then reuses **that object** through the gate and the fill, so when
    the gate replaces `imp` with a `CompositeImage` the fill still writes the original's
    `FileInfo` and `setFileInfo` attaches it to the new one. Fetching afterwards asks the
    *wrapped* image instead — a different object, and on a path where the lazy branch could
    supply one where ij1 had null.

    **No test distinguishes the two orders, and that was measured rather than assumed.** The
    whole suite passes either way, and the mutant that puts the fetch back after the gate is
    kept in #56's sweep as an *expected* survivor. A specimen was built to try to separate
    them — `FluorescentCells.tif`'s bytes, lifted out of its zip and served at a `.tif` URL,
    which is the only way to reach the gate *and* the fill on one image — and it did not:
    `wrap_composite` returned the same object, so both orders read the same `FileInfo`.
    Corrected anyway, because ADR 0005 is about the original's order and not about what a
    test happens to be able to see.
    """
    IJ.show_status("Opening: " + url)                   # :84
    imp = ImagePlus.from_path_or_url(url)               # :86
    if imp is None:
        return None
    fi = imp.original_file_info()                       # :88 — BEFORE the gate, as ij1 does
    imp = wrap_composite(url, imp)                      # :89-98 — the SAME function as :42-51
    if fi is not None and not fi.url:                   # :99 — live on `.tif`, dead on GIF
        fi.url = url                                    # :100
        imp.file_info = fi                              # :101
    imp.show()                                          # :103
    return imp


class URLOpener:
    """`URLOpener.run`'s argument dispatch, `:25-32` and `:64-105`. Three of four arms.

    **The empty argument is not a fourth case of the same shape** — it is the whole other
    half of the class. `:27-62` is one `if (!urlOrName.equals(""))` block that `return`s at
    `:61`, so an empty argument falls past all three named arms to the dialog. Written here
    as a leading guard rather than as `run`'s last `else`, because that is the control flow:
    ij1's three arms are *nested inside* the non-empty test.
    """

    def run(self, arg):
        global _url

        if arg != "":                                   # :27
            if arg == "cache":                          # :28
                cache_sample_images()                   # :29
            elif arg.endswith("StartupMacros.txt"):     # :30
                self.open_text_file(arg, True)          # :31
            else:
                open_sample(arg)                        # :32-60
            return                                      # :61

        gd = enter_a_url_dialog(_url)                   # :64-67
        gd.show_dialog()                                # :68
        # `:69` is `gd.wasCanceled()`, the **method** — which aborts the macro as it reads
        # (`GenericDialog.java:1175-1180`). Every ij1 caller uses it; a first draft's comment
        # here said "a field, as ij1's is" and #94's `abort` column is what disproved it.
        if gd.was_canceled:                             # :69
            return                                      # :70
        # **The static is written before the trim**, so a session remembers exactly what
        # was typed — spaces and all — and the trimmed copy is local. Transcribed in ij1's
        # order because the two differ: `url = gd.getNextString()` at `:71` assigns the
        # field, `url = url.trim()` at `:72` assigns the *local* `url`, which shadows it
        # inside `run`. So the next dialog offers the **untrimmed** string.
        _url = gd.get_next_string()                     # :71
        url = java_trim(_url)                           # :72
        if "://" not in url:                            # :73
            url = "http://" + url                       # :74
        if url.endswith("/"):                           # :75
            from pyfiji.ij1.browser_launcher import BrowserLauncher

            BrowserLauncher().run(url[:-1])             # :76
            return None
        if (url.endswith((".html", ".htm", ".pdf"))     # :77
                or url.find(".html#") > 0 or no_extension(url)):
            from pyfiji.ij1.browser_launcher import BrowserLauncher

            BrowserLauncher().run(url)                  # :78
            return None
        if url.endswith((".txt", ".ijm", ".js", ".java")):        # :79
            self.open_text_file(url, False)             # :80
            return None
        if url.endswith((".jar", ".class")):            # :81
            IJ.open(url)                                # :82
            return None
        return open_url_image(url)                      # :83-104
        # `:105`'s `IJ.register(URLOpener.class)` is **not transcribed**: its whole purpose
        # is ij1's own comment — *"keeps this class from being GC'd"* — and Python's module
        # object already holds this class for the process's life. A no-op with a citation
        # would be a line that cannot be wrong.

    def open_text_file(self, url_string: str, install: bool) -> None:
        """`URLOpener.openTextFile(String, boolean)`, `URLOpener.java:124-150`."""
        text = None
        try:                                            # :126
            with urllib.request.urlopen(url_string, timeout=30) as resp:  # :127-128
                raw = resp.read().decode("utf-8", errors="replace")
            lines = raw.splitlines()
            text = "\n".join(lines) + ("\n" if lines or raw else "")      # :131-133
        except (OSError, ValueError) as exc:            # :135
            if not (install and url_string.endswith("StartupMacros.txt")):  # :136
                IJ.error("URL Opener", str(exc))        # :137
            text = None                                 # :138
        if text is not None:                            # :140
            if install:                                 # :141
                from pyfiji.ij1.macro_installer import MacroInstaller

                MacroInstaller().install(text)          # :142
            else:                                       # :143
                from pyfiji.ij1 import editor

                index = url_string.rfind("/")           # :144
                title = (url_string[index + 1:]         # :145-146
                         if index != -1 and index <= len(url_string) - 1
                         else url_string)
                editor.open_editor().create(title, text)  # :147

#: The two rows this class answers **outside** `File ▸ Open Samples`, whose 36 are registered by
#: `executer.register_open_samples` off the command table rather than from a list.
#:
#: `Cache Sample Images ` is `Menus.java:116` — the trailing space is the install's own. It is the
#: one row of `File ▸ Open Samples` that opens no image at all: it fills the sample cache, and
#: #48's whole difficulty is that this makes its observable empty, which this module's docstring
#: is where to read. Declared here rather than left to the sample loop, because that loop only
#: fills gaps; the other three arms of `URLOpener.run` still raise by name.
#:
#: `URL...` is `import08` and the **empty** argument — the whole other half of this class
#: (`:64-105`), which #56 built. The default `arg` is `""`, so this says exactly what ij1's props
#: value says: `"URL...",ij.plugin.URLOpener`, nothing after the class. It is the second of
#: `File ▸ Import`'s **49 clickable leaves** to do anything (~~*"fifty-three rows"*~~ until
#: #153 — 53 is the row count and four of those are three separators and a submenu; see
#: `folder_opener.MENU_ROWS`, which owns the reasoning), and the only row anywhere that takes
#: `Opener.openURL`'s **cold** path — see `opener.open_url`.
#: Both of `MENU_ROWS`' labels run. Declared under
#: [#141](https://github.com/aseeber/PyFiji/issues/141)'s contract, and this module is where the
#: contract's **scope** matters: it covers `MENU_ROWS` and nothing else, so the 36
#: `File ▸ Open Samples` rows `executer.register_open_samples` registers off the command table are
#: not in it. Widening it to name them would put a typed list of 36 labels here, which is the
#: shape ADR 0014:147 forbids — *"a query against the reference rather than a list somebody
#: typed"* — and the loop that registers them is the query.
#:
#: The other three arms of `run` still raise by name, and they are arms of the **empty** argument
#: rather than labels of their own: a `/`-terminated URL, a web page, a text file and a jar are
#: four things `URL...` can be handed, and no label-keyed declaration can distinguish them. See
#: `commands.BUILT_LABELS` for that limit stated once.
BUILT_LABELS = ("Cache Sample Images ", "URL...")

MENU_ROWS = {
    "Cache Sample Images ": "cache",                      # Menus.java:116
    "URL...": "",                                         # import08
}
MENU_COMMAND = URLOpener
