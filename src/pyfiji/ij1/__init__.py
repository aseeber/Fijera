"""TRANSCRIPTION — ImageJ1's appearance and behaviour, read from ij1 source.

One module per ij1 source file, named after it, so any citation resolves to
exactly one module here:

    imagej.py            ij/ImageJ.java
    ij.py                ij/IJ.java          (two different upstream files:
                                            ij/ImageJ.java is the AWT Frame,
                                            ij/IJ.java the static facade)
    menus.py             ij/Menus.java
    toolbar.py           ij/gui/Toolbar.java
    progress_bar.py      ij/gui/ProgressBar.java
    image_canvas.py      ij/gui/ImageCanvas.java
    image_window.py      ij/gui/ImageWindow.java  (also ij/gui/StackWindow.java,
                                            ij/gui/ImageLayout.java and
                                            ij/gui/ScrollbarWithLabel.java — the
                                            frame height spans all four; plus the
                                            location cascade and the insets #49
                                            needed to derive `img.win`)
    image_plus.py        ij/ImagePlus.java  (also stands in for ij/ImageStack.java
                                            — see ADR 0007 on why the stack is a
                                            PlaneSource and not its own module)
    composite_image.py   ij/CompositeImage.java  (the three display modes, the mode
                                            clamp, setupLuts and the one line of
                                            updateImage that decides whether a
                                            channel's LUT reaches the front
                                            processor. **Not a subclass** — ADR 0007
                                            made composite a mode, so this is a
                                            function over an ImagePlus. The blend
                                            itself is unbuilt; see its docstring)
    color_processor.py   ij/process/ColorProcessor.java  (setMinAndMax — the
                                            truncation, the 256-entry table and
                                            applyTable, a *third* display-range rule
                                            where the other two processors round
                                            (#55) — plus `pack_rgb` (:30-41's own
                                            0xFFrrggbb layout) and `is_grayscale`
                                            (:1391-1401's full r==g==b scan), both
                                            #57's)
    awt_image.py         **NOT an ij1 file**, and one of the two entries here that are
                                            not — `shortfall.py` below is the other. It
                                            stands in for java.awt.Image plus
                                            java.awt.image.ColorModel as the JDK's own
                                            six decoders produce them — the surface
                                            ImagePlus.setImage reads — because these
                                            sixteen `File ▸ Open Samples` rows have no
                                            ij1 arithmetic to transcribe: `Opener`
                                            hands the bytes to the JDK and keeps what
                                            comes back (:700, :754). So its target is
                                            another implementation and its evidence is
                                            ADR 0015's rather than a transcription's.
                                            Pillow is imported here and nowhere else
                                            in `src/`. #57
    dicom.py             ij/plugin/DICOM.java  (DicomDecoder's tag walk, getHeaderInfo,
                                            getDicomInfo and the uncompressed
                                            single-frame RGB arm of DICOM.run. Every
                                            other pixel type, the compressed and
                                            big-endian transfer syntaxes, palettes,
                                            multi-frame studies and the ACR/NEMA
                                            fallback are refused by name.
                                            `dicom_dictionary.txt` beside it is
                                            DicomDictionary.dict's 5126 entries —
                                            84% of the class, and a data table)
    window_manager.py    ij/WindowManager.java
    executer.py          ij/Executer.java
    commands.py          ij/plugin/Commands.java  (only its `undo` argument; the
                                            other ten raise, see its docstring)
    command_finder.py    ij/plugin/CommandFinder.java  (the row set, the four
                                            columns and the match rule; the
                                            window is ui/command_finder.py and
                                            the boundary is ADR 0013)
    undo.py              ij/Undo.java
    opener.py            ij/io/Opener.java  (getFileType's whole switch and three of
                                            its twenty readers — TIFF, PGM and the
                                            zipped TIFF #49 added — plus the header
                                            half of ij/io/FileOpener.java and six
                                            fields of ij/io/FileInfo.java. The seam
                                            between tifffile and transcription is
                                            ADR 0012; openURL is the warm half only)
    pgm_reader.py        ij/plugin/PGM_Reader.java  (four greyscale branches of
                                            six; ij1 reaches it by
                                            IJ.runPlugIn, not by a method)
    converter.py         ij/plugin/Converter.java
    thresholder.py       ij/plugin/Thresholder.java  (the two `Process ▸ Binary` rows, and the
                                            class `Apply LUT` hands its work to — #146's finding,
                                            and `CONTEXT.md`'s hundred-and-thirtieth caution.
                                            `convertStack`, `applyThreshold`'s 8-bit arm and
                                            `applyShortOrFloatThreshold`; the seven arms a
                                            click reaches and a macro does not refuse by name)
    lut_applier.py       ij/plugin/filter/LutApplier.java  (**five lines of it** — the
                                            `ip.isThreshold()` branch at `:27-32`, which is
                                            the whole of what this row's two recorded cells
                                            cover. `:33-102` has zero reference rows out of
                                            424 and refuses in eight named pieces)
    auto_thresholder.py  ij/process/AutoThresholder.java  (its seventeen **method names**,
                                            which `Thresholder` draws in a dialog, and
                                            nothing else: the seventeen algorithms behind
                                            them refuse, because every arm that would call
                                            `setAutoThreshold` is itself refused)
    image_converter.py   ij/process/ImageConverter.java
    stack_converter.py   ij/process/StackConverter.java
    type_converter.py    ij/process/TypeConverter.java  (all eight per-pair conversions
                                            and all four public dispatchers as of #86 —
                                            it was the 16-bit-to-8-bit path alone until
                                            `Image Calculator` reached the other seven)
    image_processor.py   ij/process/ImageProcessor.java  (the `Plane` value object standing
                                            in for the part of a processor a `copyBits`
                                            reads — pixels, display range, colour model and
                                            calibration table — plus the four `convertTo*`
                                            doors at `:2480-2552` and the `copyBits`
                                            dispatch, which is abstract there. **Not the
                                            class ADR 0007 declined**: no ROI, no mask, no
                                            snapshot, no threshold, no drawing. See its
                                            docstring for why a parameter object was the
                                            alternative to a six-argument clump — #86)
    blitter.py           ij/process/Blitter.java  (also ij/process/ByteBlitter.java,
                                            ShortBlitter.java, FloatBlitter.java and
                                            ColorBlitter.java — an interface of 15 constants
                                            and one method, four times over, and the four
                                            disagree in ways `docs/wayfinder/
                                            image-calculator.md` measured before any of it
                                            was written. Two modes and three type branches
                                            are named absences: see the docstring — #86)
    image_calculator.py  ij/plugin/ImageCalculator.java  (`Process ▸ Image Calculator...`,
                                            the first row that computes pixels from **two**
                                            images. `duplicateStack` and the menu arm's
                                            `IJ.setupDialog` raise by name; the Recorder
                                            block and the batch-mode window selection are
                                            named absences — #86)
    file_info.py         ij/io/FileInfo.java  (the transport, **both ends** as of #89 —
                                            it lived in `opener.py` with six fields while
                                            tifffile was the only decoder, and
                                            `File ▸ Save As ▸ Tiff...` supplied the other
                                            end. `getType`'s GRAY16_UNSIGNED fall-through
                                            is transcribed as the bug it is)
    image_writer.py      ij/io/ImageWriter.java  (five pixel formats, the chunk loop for
                                            the progress rather than the bytes, and the
                                            four virtual-stack arms refused by name — #89)
    tiff_encoder.py      ij/io/TiffEncoder.java  (header, IFD, description, scale, colour
                                            map, the eight metadata types and the stack's
                                            IFD chain. Its constructor computes everything
                                            and **edits its caller's FileInfo** — #89)
    file_saver.py        ij/io/FileSaver.java  (**PyFiji's first writer.** The two TIFF
                                            path arms, `getDescriptionString` and — since
                                            #482 — `getPath`; the other ten formats refuse
                                            by their own encoder's name and `save()` whole
                                            — #89, #482)
    save_dialog.py       ij/io/SaveDialog.java  (`OpenDialog`'s writing sibling: both
                                            constructors, `isMacro`, `setExtension` and the
                                            AWT arm over `ui/save_dialog`. The class
                                            eighteen menu labels stopped at — #482)
    writer.py            ij/plugin/filter/Writer.java  (eleven `File ▸ Save As` rows in one
                                            `arg.equals` chain, one arm built. #106 built
                                            the runner and #482 the chooser, so `Tiff...`
                                            runs and the other ten name their encoders
                                            — #89, #106, #482)
    lut.py               ij/process/LUT.java
    calibration.py       ij/measure/Calibration.java
    prefs.py             ij/Prefs.java  (reads IJ_Prefs.txt; ADR 0011)
    generic_dialog.py    ij/gui/GenericDialog.java  (nine of its add* kinds, the five
                                            read-back queues and the layout, over a
                                            `measure(text, font=None)` seam; the
                                            widgets are ui/generic_dialog.py)
    gui.py               ij/gui/GUI.java  (only `center` — the rule behind 22 call
                                            sites, whose vertical divisor is 4;
                                            everything else there is a guiScale
                                            early return on this install — #42)
    folder_opener.py     ij/plugin/FolderOpener.java  (showDialog, the four list
                                            narrowings and both walks; four dialog
                                            answers and DICOM raise by name — #41)
    macro.py             ij/Macro.java  (only the options protocol a dialog reads —
                                            no interpreter; see its docstring)
    animator.py          ij/plugin/Animator.java  (the plain-stack branch; the two
                                            hyperstack loops raise by name)
    z_projector.py       ij/plugin/ZProjector.java  (all six methods for 8-, 16- and
                                            32-bit input, and the All-time-frames
                                            checkbox; RGB, doHyperStackProjection and
                                            float-AVG's double accumulator raise by
                                            name)
    url_opener.py        ij/plugin/URLOpener.java  (two of its four arguments:
                                            `"cache"` is `Cache Sample Images ` (#48)
                                            and a sample name opens that sample —
                                            eleven rows do (#49, #50). The URL dialog
                                            and the macro install raise by name, as
                                            does the CompositeImage gate, whose two
                                            arms are detected in full and handed to
                                            #51)
    plugin_installer.py  ij/plugin/PluginInstaller.java  (only `download(String,
                                            String)`, the fetch the sample cache
                                            borrows; nothing of the installer itself)
    drag_and_drop.py     ij/plugin/DragAndDrop.java  (the whole class **except**
                                            `run(String)`, which is four AWT
                                            `DropTarget` registrations and so is
                                            `ui/`'s — the omission is deliberate and
                                            its docstring says so. The right-edge rule
                                            is *measured*, not read: its two terms are
                                            in different coordinate spaces. `openFile`'s
                                            four other arms, `openURL` and the Linux
                                            and macOS branches raise or are named
                                            absences — #62)
    open_dialog.py       ij/io/OpenDialog.java  (only the four `private static` fields a
                                            **drop** writes, `:196-198`, plus their
                                            getters. The chooser itself forks on
                                            `Prefs.useJFileChooser` and which arm Fiji
                                            takes is #61's measurement, so
                                            `show_dialog` raises by name — #62)
    roi.py               ij/gui/Roi.java
    oval_mask.py         ij/gui/OvalRoi.java's `getMask()`, and **named after the method
                                            rather than the file** — the one entry here
                                            that breaks the rule above while still coming
                                            from an ij1 file. `OvalRoi` is a `Roi`
                                            subclass and ADR 0007 declined the subclass
                                            tree, so the one method anything reaches is a
                                            module and the other twenty are named absences
                                            in it. A citation still resolves to exactly
                                            one place. The promised name is `get_mask`;
                                            the module name is PyFiji's own — #121
    roi_decoder.py       ij/io/RoiDecoder.java  (the selection and the overlay a TIFF
                                            carries in tags 50838 and 50839. **Was
                                            missing from this map** until #60 added the
                                            two modules below and noticed — #54 built it
                                            and did not list it)
    text_roi.py          ij/gui/TextRoi.java  (only `updateBounds`, `:489-504`, which is
                                            the one method that decides a number: it
                                            re-measures the box the file carried, so a
                                            text overlay's bounds are AWT's and not the
                                            decoder's — #60)
    arrow.py             ij/gui/Arrow.java  (`calculatePoints` and the stroked-outline
                                            box `getBounds` reports, `:290-295`. The
                                            drawing, the double-headed flip and the
                                            outline width are named absences — #60)
    image_roi.py         ij/gui/ImageRoi.java  (the ROI whose pixels are another image's.
                                            **A module of functions and not a subclass**,
                                            which is `oval_mask.py`'s ruling above applied
                                            to a whole class rather than to one method:
                                            ADR 0007 §6 declines the subclass tree and its
                                            #152 addendum names `ImageRoi` first among the
                                            eleven it declines, so the state is three fields
                                            on the one `Roi` keyed by `SUBTYPE_IMAGE` and
                                            the behaviour is here. `draw`, `setComposite`
                                            and `makeZeroTransparent` are named absences —
                                            Java2D and an alpha channel a `Plane` has not
                                            got — and `getSerializedImage` is a fourth of a
                                            different kind: `FileSaver.serialize`, the TIFF
                                            in a byte array that `RoiDecoder` reads back
                                            through `TiffDecoder.getTiffInfo` — #519)
    byte_processor.py    ij/process/ByteProcessor.java  (the LUT ramp, plus `copyBits` and
                                            `setPixels(int,FloatProcessor)` — the twelve
                                            lines where `Image Calculator`'s type coercion
                                            actually lives, and the `temporaryFloat` arm
                                            that routes two of fifteen modes through float
                                            on a condition about the *source* — #86)
    short_processor.py   ij/process/ShortProcessor.java  (the same three methods, and the
                                            **one word** that differs: `convertToShort(false)`
                                            where `ByteProcessor` passes `true`, so a 16-bit
                                            destination does not scale its source and an
                                            8-bit one does — #86)
    float_processor.py   ij/process/FloatProcessor.java  (create8BitImage's *fourth*
                                            display-range rule — `255.0/(max-min)`
                                            where 16-bit uses `256.0/(max-min+1)` —
                                            plus findMinAndMax's NaN skip and, alone
                                            among the four, Java's `(int)` and
                                            `(float)` casts, because a float plane
                                            can hold NaN and ij1 does not guard for
                                            it (#63))
    contrast_adjuster.py ij/plugin/frame/ContrastAdjuster.java
    fonts.py             ij1's logical families, resolved through the JDK's own
                                            fontconfig.properties — it used to guess and
                                            no longer does, which is why it opens
                                            TRANSCRIPTION (its docstring, and ADR 0003)
    shortfall.py         **NOT an ij1 file either, and it cites none.** It holds
                                            `NotTranscribed`, the one exception raised
                                            wherever PyFiji has not built something ij1
                                            does — so its subject is the *gap between*
                                            ij1 and PyFiji, which is a thing only a
                                            partial reproduction has and no ij1 source
                                            file describes. It lived in
                                            `image_converter.py` until #118, from when
                                            `Converter` was the only command and a
                                            conversion was the only shortfall there was.
                                            It imports nothing from this package, which
                                            is what makes `except NotTranscribed` cost a
                                            plugin one module (#118)

**Three of these hold a module-level singleton**, `ij.py`, `window_manager.py` and
`undo.py`, because ij1's `IJ`, `WindowManager` and `Undo` are classes of static
methods over static state. They are *instances* behind a module name so that a test
can swap one; the reasoning is in `ij.py`'s docstring and in
docs/adr/0008-command-layer.md. `undo.py` is the one where the staticness is itself
the decision rather than an accident of ij1's style: **there is one undo slot for the
whole application**, so undo does not survive switching windows, and reproducing that
is docs/adr/0010-undo.md. `prefs.py` holds module state too but is not one of the
three: it is a registry of *values* with module-level functions over it, matching
`Prefs`'s own shape, and the state includes the loaded file — which is why
`prefs.load` belongs to the entry point and to nothing else (docs/adr/0011-preferences.md).
ADR 0010
also fixes what a **command** is — a class named after its ij1 plugin, reached by
menu label through `executer.py` — which is the shape every command after
`converter.py` follows, and it is why the UI holds no command identity of its own.

**A command runs on its own thread, and this package makes it** —
`threading.Thread`, in `executer.py`, because ij1's `Executer` makes its own
(`Executer.java:47`) and `threading` is stdlib rather than a toolkit. So `ij1/`
is where the threading lives and *not* where the Qt hop lives: every listener here
is called synchronously exactly as ij1 calls its own, and `pyfiji.ui.command_thread`
marshals. docs/adr/0009-command-threading.md is the whole of it, including why
`executer.run` and `executer.do_command` both exist and differ.

**Three modules here read `threading.current_thread()`, and each is transcribing a
place ij1 reads `Thread.currentThread()`**: `image_plus.py`'s lock, which is a
counter owned by a thread; `window_manager.py`'s temp current image, which is a table
keyed by one; and `executer.py`, which names the thread it is about to start. All
three looked like simpler things while PyFiji had one thread — `CONTEXT.md`'s
eleventh caution.

Colours and constants live in the module transcribing the class that *defines*
them, never collected into a shared colours module: that is what keeps a citation
checkable by opening one file. Where one module imports another, it is because
ij1 has the same dependency (toolbar.py imports ROI_COLOR because
Toolbar.drawButton calls Roi.getColor()).

**One third-party reader, in one place.** `tifffile` is imported by `opener.py` and
by nothing else (docs/adr/0012-reader-packages.md), and PGM is transcribed rather
than delegated. The seam is worth knowing before adding a format: tifffile supplies
the file's *structure* and its tags, and this package transcribes what ij1 does with
them — so `TiffDecoder`'s IFD walk is absent by decision while
`FileOpener.setCalibration` is present line by line. The one thing tifffile's own
parse gets wrong for an ij1 file is the `ImageDescription`, which is a Java
`Properties` document with `\\uXXXX` escapes; that goes through `prefs.parse_properties`.


WHAT A PLUGIN MAY IMPORT, AND WHAT IS PROMISED ABOUT IT
=======================================================

A third-party Python plugin imports from this package directly — there is no facade,
because a facade would be a second place for the surface to be wrong and would break
the one-module-per-ij1-source-file rule above. ADR 0020's #102 addendum is the whole
decision; this is the part a reader of the package needs.

**A name that transcribes an ij1 name is promised, and PyFiji is not the one promising
it.** `add_numeric_field` *is* `addNumericField`: renaming it breaks the citation it
carries, so the surface can only grow. The promise attaches to THE PIN below rather
than to `pyfiji.__version__` — a transcribed name lasts as long as the ij1 1.54p method
it transcribes does — because PyFiji's version measures how many rows are built and
would never fire semver's break signal.

**Five things in these modules are PyFiji's own and are NOT promised.** They exist
where ij1 reached something PyFiji reaches differently, and the TRANSCRIPTION label on
a module cannot distinguish them:

    generic_dialog.measurer, GenericDialog(measure=...)   the text-measuring seam
    image_plus.show_listener, generic_dialog.show_listener,
        IJ.status_listener, IJ.progress_listener, ...     how ui/ installs itself
    macro.batch_mode, macro.set_options                   #101's display-free run
    shortfall.NotTranscribed, executer.NeedsMechanism,
        executer.NotIj1                                   ADR 0018's; ij1 has none
    image_processor.Plane                                 the object ADR 0007 chose

Not off limits — a plugin setting `macro.batch_mode` is doing what #101 measured — but
they may move without the pin moving.

**A plugin passes no measurer.** `ui/generic_dialog.install` supplies the module-level
one and no *command* is a caller of that seam; a plugin's rows are ordinary commands.
Passing one lays the dialog out in a font the host is not using, silently.

THE PIN
=======

Every citation in this package is a repo-relative path and line number in:

    repo     https://github.com/imagej/ImageJ
    version  1.54u  (ij/ImageJ.java, VERSION)
    commit   4c4975d6df7cf89334e7bc7bb56c48f7b204f244   (2026-07-22)

Open any one of them at:

    https://github.com/imagej/ImageJ/blob/4c4975d/<path>#L<line>

**Line numbers are pinned to that commit and drift against master.** Moving the
pin means re-checking every citation; do not bump it casually.

**There are two pins, and the newer one is the correct one.** ADR 0005 fixes the
spec at ij1 **1.54p**, the release the team's Fiji actually wraps, so the modules
added while resolving #6 — `image_plus.py`, `lut.py`, `calibration.py`,
`prefs.py`, and the `Roi` value object in `roi.py` — cite **1.54p** and were read
against that tree, as do `command_finder.py` from #15 and the `version`/`freeMemory`
additions to `imagej.py` and `ij.py` beside it, and `opener.py` and `pgm_reader.py`
from #31, whose citations
into `Opener`, `FileOpener`, `TiffDecoder`, `TiffEncoder`, `ImageReader`,
`CompositeImage`, `ColorProcessor` and `PGM_Reader` were all read there. Everything
older cites 1.54u and so runs one release ahead until re-cited. Bumping the whole
package to 1.54p is the right end state and is a re-checking job, not an edit to
this docstring.

**`results_table.py` cites 1.54p** (#122), and it is where the pin costs something
rather than merely being recorded: `ResultsTable`'s formatting depends on which
`DecimalFormat` in a ten-element array a value reaches and on a `counter<25` guard, so
every line number in it is a line inside one method rather than a method's own. Read
against 1.54p, and `docs/wayfinder/results-table.tsv` was measured out of the
same jar.

**`oval_mask.py` cites 1.54p** (#121), and re-citing one neighbour proved the point of
the whole paragraph: `OvalRoi.getMask` had been cited as `:290-310` in three documents,
which in 1.54p is `draw`'s handles and `drawPixels`. It is `:403-425`. A citation copied
between documents is never re-checked by any of them, so the drift shows up only when
somebody finally opens the file — `CONTEXT.md`'s seventy-ninth caution.

ImageJ 1.x is **public domain** — developed at the NIH by a federal employee,
so not subject to copyright under 17 U.S.C. §105 (upstream `LICENSE.txt`).
Nothing restricts quoting its source, which is why the load-bearing
transcriptions below quote the original Java verbatim rather than only citing it.

The team's own install is Fiji/ImageJ2 2.14.0 wrapping ij1 **1.54p**, running in
legacy mode — so the windows on screen are these classes.

**There IS a Fiji install on this machine and it runs** — `C:\\Utility\\Fiji.app`.
An earlier version of this docstring said otherwise, and that claim is withdrawn:
several of these modules are now asserted against Fiji's own pixels. Prefer
measuring to reading, and see `docs/agents/measuring.md` first.

Related: docs/adr/0001-fidelity-target.md fixes the Windows branch at
gui.scale 1.0, and every per-platform fork below is resolved that way.
"""
