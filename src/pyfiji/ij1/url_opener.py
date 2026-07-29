"""TRANSCRIPTION — ij/plugin/URLOpener.java, the `"cache"` and sample-name arguments.

`URLOpener` is the class behind **37 of the 42 rows** of `File ▸ Open Samples`: every
one of `IJ_Props.txt`'s thirty `open<NN>` rows, `Cache Sample Images ` from
`Menus.java:116`, and six of Fiji's own with an absolute URL in place of a name (#47).
It is also `File ▸ Import ▸ URL...` (`import08`).

**Two of its four arguments are built** (`:27-32`): `"cache"`, which is
`Cache Sample Images `, and a **sample name**, which is the other 36 rows — see
`open_sample`. The remaining two raise —

* `""` opens a *"Enter a URL"* dialog and then dispatches on the extension across
  **five** arms (`:75-104`), two of which launch a browser.
* a path ending `StartupMacros.txt` installs macros, and PyFiji has no interpreter.

A sample name reaching `open_sample` **opens the image for eleven of the 36 and refuses
for 25**, and it refuses from *inside* rather than at the door: which rows work is a
property of ADR 0012's reader set and of the `CompositeImage` gate, not of this dispatch,
so `executer.OPEN_SAMPLES_GAPS` answers a click before it gets here and the arms below name
what is missing when one does. After #50 nothing in the submenu is silent — every row
either opens or says what is absent.

TIER (ADR 0014) — **invariant, for all twelve rows this module puts on screen.**
`Cache Sample Images ` moves nothing #43's reference has a column for, and each of the
eleven image rows has a cell identical against the 8-bit and the 16-bit specimen: the row
replaces the front image outright, so nothing about the outgoing one survives into the
observable. Measured, in `docs/wayfinder/command-effects.tsv`'s `tier` column, and asserted
against both recorded cells in `tests/test_bat_cochlea_volume.py` and
`tests/test_open_samples_rows.py` rather than as cross-specimen agreement, which an unbuilt
row satisfies for free.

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
   table of what they are — 63.0 MiB against 5.8 MiB of tracked content, so the bytes
   themselves stay in the git-ignored build tree. (Three tickets say *"24.1 MB"*; #45
   and #48 each also say *"64 MB"* a few lines away, and the measured total is
   66,067,704 bytes.)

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

from pyfiji.ij1 import menus, plugin_installer, prefs
from pyfiji.ij1.ij import IJ, get_directory
from pyfiji.ij1.image_converter import NotTranscribed
from pyfiji.ij1.image_plus import ImagePlus

#: The submenu whose rows are the sample list. ij1 asks
#: `Menus.getImageJMenu("File>Open Samples")` (`:188`) and walks the live AWT menu;
#: PyFiji asks `menus.submenu_items` for the same submenu's rows — see
#: `sample_image_rows` for what that changes and what it does not.
SUBMENU = "Open Samples>"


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

    The lookup is built from the same two tables `executer` registers against, which
    is what makes this ij1's `Menus.getCommands()` restricted to one submenu rather
    than a second notion of the command table.
    """
    commands = dict(menus.props_commands("Open Samples"))
    commands.update(menus.extra_commands(SUBMENU))
    out = []
    for row in menus.submenu_items(SUBMENU):            # :191
        label = menus.row_command(row)
        if label == "-":                                # :193 — see above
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


def refuse_composite(url_or_name, imp):
    """`URLOpener.java:41-51`'s two arms, detected and then refused.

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
    bare `mode` line would not match. And the three-way `mode=composite`/`mode=gray`/
    otherwise-COLOR pick is transcribed as a *citation only*: which mode is chosen is
    #51's, since all this does is refuse.

    **`Opener` has the identical test one layer down** (`Opener.java:1101-1114`'s
    `makeComposite`), and it does not make this one redundant. Two reasons, both real:
    `openTiff2` returns early on the multi-page path (`:1145-1148`) so `makeComposite`
    never sees a stack, and `new ImagePlus(String)` copies a `CompositeImage` back into a
    plain one field by field (`ImagePlus.java:137-158`) — so even where `Opener` wrapped,
    the wrap is gone by the time `URLOpener` looks.

    WHICH ARM EACH OF THE SIX ROWS TAKES, AND THE ONE THAT DOES NOT GET HERE
    ----------------------------------------------------------------------
    Five reach the second arm: `Confocal Series` and `Mitosis (5D stack)` at
    `channels=2`, `Fluorescent Cells` at 3, `Organ of Corti (4D stack)` at 4 and
    `Neuron (5 channels)` at 5 — the last with `mode=color` where the others have
    `mode=composite`.

    **`HeLa Cells (48-bit RGB)` never arrives**, and the first arm is therefore inert
    today. It is the one RGB48 row, and `opener.refuse_file_type` stops it during the read
    because ADR 0012 has no reader for that layout — so the arm is transcribed against a
    real `FileInfo` field and will go live the moment that reader lands, rather than being
    dropped and re-derived then. Its refusal names RGB48 either way, which is what the
    row's `executer.OPEN_SAMPLES_GAPS` entry promises a click.
    """
    from pyfiji.ij1.opener import TYPE_RGB48

    fi = imp.original_file_info()                       # :41
    if fi is not None and fi.file_type == TYPE_RGB48:   # :42 — inert, see above
        raise NotTranscribed(
            f"{url_or_name} is a 48-bit RGB TIFF (FileInfo.RGB48), so ij1 wraps it in "
            "a CompositeImage (URLOpener.java:42-43). #51 owns the per-channel LUTs "
            "that wrap is for")
    if (imp.n_channels > 1 and fi is not None           # :44
            and fi.description is not None and "mode=" in fi.description):
        mode = mode_line(fi.description)
        raise NotTranscribed(
            f"{url_or_name} opened with {imp.n_channels} channels and its ImageJ "
            f"description carries `mode=`, so ij1 wraps it in a CompositeImage "
            f"(URLOpener.java:44-50). #51 owns the three modes; this one asked for "
            + (f"`{mode}`" if mode is not None
               else "`mode=` somewhere other than the start of a line"))


def mode_line(description):
    """The `mode=…` line of a description, or `None`. **Not an ij1 method.**

    ij1 has nothing like this — it calls `indexOf` three times and keeps an int. This
    exists so a click on one of the five refusing rows says *which* mode the file asked
    for, since that is what #51 has to reproduce and `mode=color` versus `mode=composite`
    is what one of the five turns on.

    Returns `None` rather than a sentence for the case where `mode=` matched ij1's
    `indexOf` but is not at the start of a line: a function that returned prose as its
    value would make every caller print it, including one that wanted to branch. The
    caller above turns the `None` into words.
    """
    for line in description.splitlines():
        if line.startswith("mode="):
            return line
    return None


def open_sample(url_or_name):
    """`URLOpener.run`'s sample arm, `:32-60` — one row, on screen.

    **All eleven of #45's rows resolve through this and ADR 0012's TIFF reader**, and
    each one's whole observable is asserted against Fiji's own two cells —
    `tests/test_bat_cochlea_volume.py` for the first and
    `tests/test_open_samples_rows.py` for the other ten. Between them they cover the
    branches this function has: the mid-stack jump at `:58-60` (two rows), the fi fill at
    `:52-56` (all eleven), and the gate at `:41-51` (none of the eleven, five of the
    twenty-five refusals).

    THE FI FILL IS THE ONLY LINE HERE WITH A LASTING EFFECT
    ------------------------------------------------------
    `:52-56` is the whole reason a sample's `img.fi` names a URL at all::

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

    * **`:37-38`, `convertGrayJpegTo8Bits`** for a `COLOR_RGB` result. No zipped-TIFF
      row can be RGB and every JPEG row is in `executer.OPEN_SAMPLES_GAPS`.
    * **`:39`, `WindowManager.checkForDuplicateName = true`**, which makes the *next*
      `addWindow` rename a colliding title. PyFiji's `make_unique_name` exists
      (`window_manager.py`) and nothing sets a flag to arm it; the eleven sample titles
      are distinct and the precondition's two windows are `second` and `s.tif`, so no
      measured row can collide. A row opened twice would, and that is a real gap.
    * **`:41-51`, the `CompositeImage` gate's two arms** — detected in full and then
      refused, in `refuse_composite`; `#51` owns the wrap itself and
      `executer.OPEN_SAMPLES_GAPS` names the six rows. Detected rather than skipped,
      because a multi-channel sample opened as a plain image looks like a success and
      would produce a plausible picture with a wrong observable.
    * **`:57`, `Opener.getLoadRate`**, the *"(2.3MB/sec)"* suffix `show` puts in the
      status line. It needs a start time this has (`:33`) and a formatter this does not,
      and the status line is not in #43's reference.
    * **`:58-60`, the `flybrain`/`t1-head` mid-slice jump.** `imp.setSlice(size/2)`
      for exactly two title prefixes, and `Fly Brain` is one of the eleven — so it is
      transcribed rather than dropped, since the row it changes is in scope.
    """
    url = image_url(url_or_name)                        # :35
    imp = ImagePlus.from_path_or_url(url)               # :36
    if imp is None:
        return
    refuse_composite(url_or_name, imp)                  # :41-51
    fi = imp.original_file_info()                       # :52
    if fi is not None and not fi.url:                   # :53
        fi.url = url                                    # :54
        imp.file_info = fi                              # :55 — see above
    imp.show()                                          # :57
    title = imp.title                                   # :58
    if title is not None and title.startswith(("flybrain", "t1-head")):   # :59
        imp.set_slice(imp.stack_size() // 2)            # :60
    return imp


class URLOpener:
    """`URLOpener.run`'s argument dispatch, `:25-32`. Two of four arms are built."""

    def run(self, arg):
        if arg == "cache":                              # :28
            cache_sample_images()                       # :29
        elif arg == "":
            raise NotTranscribed(
                "URLOpener's Enter-a-URL dialog and its five extension "
                "arms (URLOpener.java:64-104)")
        elif arg.endswith("StartupMacros.txt"):         # :30
            raise NotTranscribed(
                "URLOpener.openTextFile's macro install (URLOpener.java:124-150)")
        else:
            open_sample(arg)                            # :32-60
