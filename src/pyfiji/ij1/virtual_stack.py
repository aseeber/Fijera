"""TRANSCRIPTION — ij/VirtualStack.java, disk-resident and generator virtual stacks.

ij1's javadoc is one line: *"This class represents an array of disk-resident images."*
Both halves are transcribed:

    the FLAT half      nSlices, bitDepth, indexes, cTable, and the eleven one-line
                       methods over them -- `size`, `isVirtual`, `setBitDepth`,
                       `setIndexes`, `translate`, `getPixels`, `saveChanges`, `trim`
                       and `sortDicom`.
    the NAMES half     `path`, `names[]`, `labels[]`, and `getProcessor:149-232`'s
                       two arms (`path == null` generator at `:150-180` and directory-backed
                       `Opener.openTempImage` load at `:181-232`).

WHERE IT SITS IN ADR 0007
=========================
`VirtualStack extends ImageStack` (`VirtualStack.java:13`), and ADR 0007 §5 put ij1's
laziness seam on `image_plus.PlaneSource` for exactly that reason — its docstring has said
*"Stands in for `ij.ImageStack`"* and named this subclass since the decision was taken, and
the ADR's *"what this does not decide"* lists *"whether a lazy `PlaneSource` is ever
built"*. So this class is a `PlaneSource` and the ADR is read rather than amended.

Two consequences, and both are divergences worth naming:

* **`shape` and `dtype` are derived through ij1's own accessors**, not stored. A
  `PlaneSource` must answer `(nT, nZ, nC, H, W)` and a dtype; an `ImageStack` answers
  `getWidth()`, `getHeight()`, `getSize()` and `getBitDepth()`, each of which a subclass
  may override — `FileInfoVirtualStack` overrides the first three. Deriving is what makes
  the override reach the image.
* **`getBitDepth()` is 0 until something sets it**, which is ij1's field initialiser and
  not an oversight: `FileInfoVirtualStack.open` builds its `ImagePlus` at `:120` and calls
  `setBitDepth` at `:124`, four statements *later*. ij1 survives that order because
  `ImagePlus.setStack:846` reads `newStack.getProcessor(currentSlice)` and takes the depth
  off the processor. `image_type` below does the same thing for the same reason, and that
  is why constructing a virtual `ImagePlus` reads **one** slice rather than none.

WHAT `getStack()` ANSWERS, AND THE DIVERGENCE THAT IS NOT PAID HERE
===================================================================
In ij1 `imp.getStack()` on a virtual image **is** this object, so `imp.getStack().isVirtual()`
is true and `Converter.convert:57`'s `wasVirtual` is live. In PyFiji `image_stack.stack_of`
builds a resident `Stack` view and materialises every plane, so its `is_virtual()` is still
`ImageStack`'s base-class `false`. **The question *"is this image virtual?"* is therefore
asked of the plane source here** — `imp.planes.is_virtual()`, which `image_plus.PlaneSource`
answers `False` and this class and `FilePlanes` answer `True`. `file_saver.py` and
`hyper_stack_converter.py` are the three readers and all three ask it that way as of #581;
`image_stack.Stack.is_virtual` says the same thing from the other end.

Not paid because it is a different ticket: ninety-four sites call `stack_of`, and a virtual
image reaching any of them reads the whole stack where ij1 reads one slice. That is a
divergence in **cost** and not in pixels — every one of those sites then uses the planes —
except at the two `is_virtual()` readers, which is why those two are the ones moved.
"""
from __future__ import annotations

import copy
import pathlib

import numpy as np

from pyfiji.ij1.image_plus import BIT_DEPTH, COLOR_RGB, DTYPE, GRAY8, GRAY16, GRAY32, PlaneSource

#: `VirtualStack.java:14` — `private static final int INITIAL_SIZE = 100`. The length of
#: the `names`/`labels` arrays the `(w,h,cm,path)` constructor allocates, doubled by
#: `addSlice` when it fills. Named here because the names half is refused and a reader
#: pricing it should see what it is made of.
INITIAL_SIZE = 100

#: `setBitDepth(int)`'s four legal arguments (`:301`'s javadoc: *"8, 16, 24 or 32"*)
#: against `image_plus`' type tag. ij1 stores the depth and derives the processor class
#: from it (`getProcessor:152-157`); ADR 0007 stores the type tag and derives the depth,
#: so the mapping is here and `BIT_DEPTH` is its inverse. **24 is `COLOR_RGB` and not a
#: 24-bit integer** — the same asymmetry `image_plus.BIT_DEPTH` records.
#:
#: **Two of ADR 0007's five tags share a depth and only one of them is what `setBitDepth`
#: means by it**: an eight-bit `setBitDepth` is a `ByteProcessor` (`getProcessor:153`),
#: which is `GRAY8`, and the indexed-colour tag is the other one. `BIT_DEPTH` is not
#: injective, so a plain inversion would keep whichever of the pair it happened to visit
#: last; the filter below excludes the palette tag deliberately rather than relying on
#: that order. It is written as the tag's own value rather than imported by name, so that
#: this comprehension does not depend on the one constant it is about.
TYPE_FOR_BIT_DEPTH = {depth: image_type
                      for image_type, depth in BIT_DEPTH.items()
                      if image_type != 3}                     # COLOR_256, image_plus.py

#: The sentence the names half refuses by. One mechanism per sentence
#: (`thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule), and it names the **method** rather
#: Legacy description constant retained for tests; both `getProcessor` arms are now
#: transcribed (`VirtualStack.java:149-232`).
GET_PROCESSOR_SENTENCE = (
    "VirtualStack.getProcessor's own two arms (VirtualStack.java:149-232) -- the "
    "names/path arm and the path==null Terabyte generator arm")


class VirtualStack(PlaneSource):
    """VirtualStack, VirtualStack.java:13-359 — a `PlaneSource` whose planes are on disk."""

    def __init__(self, width: int = 0, height: int = 0, color_model=None,
                 path: str | None = None):
        #: `ImageStack.java:17-18`'s `width`/`height`, through `super(width, height)` at
        #: `:30`. Read by `get_width`/`get_height`, which `FileInfoVirtualStack` overrides.
        self.width = int(width)
        self.height = int(height)
        self.color_model = color_model
        #: `:15` — the directory the names are relative to, and the discriminator
        #: `getProcessor:150` branches on.
        if path is not None:                                       # :41-47
            from pyfiji.ij1.ij import add_separator

            self.path = add_separator(path)                        # :43-44
            self.names = []                                        # :45
            self.labels = []                                       # :46
        else:
            self.path = None                                       # :15
            self.names = None                                      # :17
            self.labels = None                                     # :18
        self.n_slices = 0                                          # :16
        #: `:19`'s `private int bitDepth`, and **0 is its initial value and a real
        #: state**: `getBitDepth`'s javadoc is *"or 0 if the bit depth is not known"*.
        #: ADR 0007 carries the type tag instead and `None` is the same state, which is
        #: `image_stack.Stack`'s own convention (`:197`, *"`image_type=None` is ij1's
        #: `bitDepth == 0`"*).
        self.image_type = None                                # :19
        self.delay = 0                                        # :20
        self.properties = None                                # :21
        self.generate_data = False                            # :22
        #: `:23` — *"used to translate non-CZT hyperstack slice numbers"*, written only by
        #: `set_indexes` and read only by `translate`. `HyperStackConverter.reorderVirtualStack`
        #: is its one caller in ij1 and `ij1/hyper_stack_converter.py` is its one caller here.
        self.indexes = None                                   # :23
        #: `ImageStack.java:23`'s `protected float[] cTable`, which `getProcessor` hands to
        #: every processor it builds. Nothing in this port writes one — the same reading
        #: `image_stack.Stack.get_processor` records for its own copy of that statement —
        #: so the guard below is transcribed and the field stays `None`.
        self.c_table = None
        #: Not ij1's. ADR 0007's `PlaneSource` answers five axes where an `ImageStack`
        #: answers one, and `None` is *"nobody has declared them"* — which `shape` resolves
        #: with ij1's own rule for an unlabelled stack, `nSlices=stackSize, nChannels=1,
        #: nFrames=1` (`ImagePlus.java:1358-1362`). `reshaped` is what sets it.
        self._dims = None
        #: Not ij1's either, and the only thing this class remembers — a *type tag*, never
        #: a plane. See `image_type_tag`, which is where the one read happens and why.
        self._derived_type = None
        self._last_overlay = None

    # -- the PlaneSource contract -----------------------------------------

    @property
    def shape(self):
        """`(nT, nZ, nC, H, W)`, derived rather than stored.

        Through `get_size`, `get_height` and `get_width` and not off the fields, because
        `FileInfoVirtualStack` overrides all three — `getSize` answers `nImages` and the
        geometry comes from `info[0]`, and a `shape` reading `self.n_slices` would report
        an empty stack for every image this port actually builds.
        """
        n_t, n_z, n_c = self._dims if self._dims is not None else (1, self.get_size(), 1)
        return (n_t, n_z, n_c, self.get_height(), self.get_width())

    @property
    def image_type_tag(self) -> int:
        """ADR 0007's type tag for this stack, reading slice 1 when nobody has set one.

        **`ImagePlus.setStack:846` is the statement this reproduces**, not an invention:

            ImageProcessor newIP = newStack.getProcessor(currentSlice);   // :846
            ...
            setProcessor2(title, newIP, newStack);                        // :850

        ij1 learns a stack's pixel type from slice 1 whenever it builds an `ImagePlus` over
        one, which is why `FileInfoVirtualStack.open` can call `setBitDepth` four statements
        *after* `new ImagePlus(fi.fileName, this)` and still be right. `get_bit_depth()`
        below therefore stays ij1's literal `return bitDepth` with its 0, and this is the
        other question — *what are the pixels* — asked where ADR 0007 asks it.

        **The derived answer is remembered and the pixels are not**, which is the one place
        this class caches anything. ij1 reads `getProcessor(1)` once at `:846` and takes
        both the type and the colour model off that one processor; the port's constructor
        takes a plane source and asks it separately for a dtype, so without a slot the same
        construction would read slice 1 twice. `_derived_type` is a *type tag*, not a
        plane: `plane()` below re-reads every time, as `VirtualStack.getProcessor` does.
        It is deliberately **not** `image_type`, because that field is ij1's `bitDepth` and
        `get_bit_depth()` must go on answering 0 until `setBitDepth` runs.
        """
        if self.image_type is not None:
            return self.image_type
        if self._derived_type is None:
            self._derived_type = self.get_processor(1).image_type   # ImagePlus.java:846
        return self._derived_type

    @property
    def dtype(self):
        return np.dtype(DTYPE[self.image_type_tag])

    def plane(self, t: int, z: int, c: int) -> np.ndarray:
        """One plane, zero-based — `PlaneSource.plane` over ij1's one-based `getProcessor`.

        The ravel is ADR 0007's own: the canonical axes are in ij1's stack order, c fastest
        and t slowest, so the flat index `ImagePlus.getStackIndex` computes
        (`ImagePlus.java:1916-1924`) *is* the C-order ravel of `(nT, nZ, nC)`. Nothing is
        cached, because ij1 caches nothing either — `getProcessor` re-reads every time, so
        a slice the user scrolls back to is read again.
        """
        n_t, n_z, n_c = self.shape[:3]
        n = int(np.ravel_multi_index((t, z, c), (n_t, n_z, n_c))) + 1
        return self.get_processor(n).pixels

    def reshaped(self, nT: int, nZ: int, nC: int) -> "VirtualStack":
        """The same stack, re-cut into `(nT, nZ, nC)` — `ImagePlus.setDimensions`.

        **A shallow copy, not a mutation**, and ij1 is why: `setDimensions` writes three
        integers on the *`ImagePlus`* and never touches the stack (`:1349-1362`), so two
        images may share one `ImageStack` and disagree about its axes — which is exactly
        what `CompositeImage`'s constructor produces. A copy reproduces that; mutating
        `self` would make the second image's reshape reach the first.

        `copy.copy` rather than a constructor call so a subclass keeps its own state:
        `FileInfoVirtualStack` carries `info` and `n_images`, and the copy shares the
        `FileInfo` list by reference, which is what ij1's single object does.
        """
        out = copy.copy(self)
        out._dims = (nT, nZ, nC)
        return out

    def is_virtual(self) -> bool:
        """isVirtual, VirtualStack.java:282-285 — *"Always return true."*

        The override of `image_stack.Stack.is_virtual`'s base-class `false`, and the
        predicate every *"is this image virtual?"* question in this port is asked through.
        See the module docstring for why it is asked of the plane source and not of
        `imp.getStack()`.
        """
        return True                                           # :284

    # -- the flat half ------------------------------------------------------

    def get_width(self) -> int:
        """`ImageStack.getWidth()`. Overridden by `FileInfoVirtualStack`."""
        return self.width

    def get_height(self) -> int:
        """`ImageStack.getHeight()`. Overridden by `FileInfoVirtualStack`."""
        return self.height

    def size(self) -> int:
        """size, VirtualStack.java:250-252 — `return getSize()`."""
        return self.get_size()                                # :251

    def get_size(self) -> int:
        """getSize, VirtualStack.java:254-256."""
        return self.n_slices                                  # :255

    def get_pixels(self, n: int):
        """getPixels, VirtualStack.java:128-134 — the processor's array, or `None`.

            ImageProcessor ip = getProcessor(n);
            if (ip!=null) return ip.getPixels(); else return null;
        """
        ip = self.get_processor(n)                            # :129
        return None if ip is None else ip.pixels              # :130-133

    def set_pixels(self, pixels, n: int) -> None:
        """setPixels, VirtualStack.java:136-137 — **empty**, and so is this.

        One of five methods ij1 leaves blank on this class because a disk-resident stack
        has nothing to write through. `addSlice(String,Object)`, `addSlice(String,
        ImageProcessor)` and its three-argument overload (`:97-106`) are the others, each
        carrying ij1's own `/** Does nothing. */`; they are not written here because
        nothing in this port calls an `addSlice` on a plane source at all.
        """

    def add_slice(self, file_name: str) -> None:
        """addSlice(String), VirtualStack.java:77-94 — append a filename to the stack."""
        if file_name is None:                                 # :78-79
            raise ValueError("'fileName' is null!")
        if file_name.startswith("."):                         # :80-81
            return
        if self.names is None:                                # :82-83
            raise ValueError("VirtualStack(w,h,cm,path) constructor not used")
        self.n_slices += 1                                    # :84
        self.names.append(file_name)                          # :93
        self.labels.append(None)                              # :46, :90

    def delete_slice(self, n: int) -> None:
        """deleteSlice(int), VirtualStack.java:109-118."""
        if self.n_slices == 0:                                # :110-111
            return
        if n < 1 or n > self.n_slices:                        # :112-113
            raise ValueError(f"Argument out of range: {n}")
        del self.names[n - 1]                                 # :114-116
        if self.labels is not None:
            del self.labels[n - 1]
        self.n_slices -= 1                                    # :117

    def get_processor(self, n: int):
        """getProcessor(int), VirtualStack.java:149-232 — generator or directory-backed load.

        When `self.path is None` (`:150-180`), allocates a fresh plane of `bitDepth` (8, 16,
        24, or 32; `None` if 0), optionally fills `generate_data` ramp, and draws the slice
        label. When `self.path is not None` (`:181-232`), opens `names[n-1]` from `path` via
        `Opener.openTempImage`, updates `labels[n-1]`, coerces to `bitDepth` if set, and
        pads to `(width, height)`.
        """
        if self.path is None:                                 # :150-180
            from pyfiji.ij1 import image_processor              # noqa: PLC0415
            from pyfiji.ij1.ij import IJ                      # noqa: PLC0415
            from pyfiji.ij1.window_manager import WindowManager  # noqa: PLC0415

            w, h = self.get_width(), self.get_height()        # :152
            bit_depth = self.get_bit_depth()
            ip = None
            if bit_depth == 8:                                # :154
                ip = image_processor.Plane(np.zeros((h, w), dtype=np.uint8), GRAY8)
            elif bit_depth == 16:                             # :155
                ip = image_processor.Plane(np.zeros((h, w), dtype=np.uint16), GRAY16)
            elif bit_depth == 24:                             # :156
                ip = image_processor.Plane(np.zeros((h, w), dtype=np.uint32), COLOR_RGB)
            elif bit_depth == 32:                             # :157
                ip = image_processor.Plane(np.zeros((h, w), dtype=np.float32), GRAY32)
            if ip is None:
                return None
            hlabel = None                                     # :159
            if self.generate_data:                            # :160
                value = 0                                     # :161
                img = WindowManager.current_image             # :162
                if img is not None and img.stack_size() == self.n_slices:  # :163
                    value = img.current_slice - 1             # :164
                if bit_depth == 16:                           # :165
                    value *= 256                              # :166
                if bit_depth != 32:                           # :167
                    ramp = value + np.arange(w * h, dtype=np.int64)
                    ip = image_processor.Plane(
                        ramp.astype(ip.pixels.dtype).reshape(h, w),
                        ip.image_type,
                    )                                         # :168-169
                if img is not None and img.is_hyperstack():   # :171
                    pos = img.position_from_index(n)          # :172
                    hlabel = f"{pos[0]} {pos[1]} {pos[2]} {n}"  # :173
            ip = self._label(
                ip, hlabel if hlabel is not None else str(n), (255, 255, 255)
            )                                                 # :176
            if self.delay > 0:                                # :177
                IJ.wait(self.delay)                           # :178
            return ip                                         # :179

        from pyfiji.ij1 import (folder_opener, image_processor,  # noqa: PLC0415
                              opener as opener_module, type_converter)

        n = self.translate(n)                                 # :181
        imp = opener_module.open_temp_image(                  # :182-186
            self.path, self.names[n - 1], silent_mode=True)
        ip = None
        depth_this_image = 0
        if imp is not None:                                   # :189
            info = imp.info                                   # :194
            if info is not None:                              # :195
                if folder_opener.use_info(info):              # :196
                    self.labels[n - 1] = info                 # :197
            else:                                             # :198
                slice_label = folder_opener._slice_label(imp, 1)  # :199
                if folder_opener.use_info(slice_label):       # :200
                    self.labels[n - 1] = "Label: " + slice_label  # :201
            depth_this_image = imp.bit_depth()                # :203
            ip = imp.processor()                              # :204
            self._last_overlay = getattr(imp, "overlay", None)  # :205
            self.properties = (getattr(imp, "properties", None)
                               if imp.get_property("FHT") is not None else None)  # :206
        else:                                                 # :207
            f = (pathlib.Path(self.path) / self.names[n - 1]  # :208
                 if self.path else pathlib.Path(self.names[n - 1]))
            msg = "Error opening " if f.exists() else "File not found: "  # :209
            ip = image_processor.Plane(                       # :210-211
                np.full((self.height, self.width), 255, dtype=np.uint8), GRAY8)
            ip = self._label(ip, msg + self.names[n - 1], (0, 0, 0))  # :212
            depth_this_image = 8                              # :213
        target_type = self.image_type
        if target_type is not None and depth_this_image != BIT_DEPTH.get(target_type, 0):  # :215
            if target_type == GRAY8:                          # :217
                ip = type_converter.convert_to_byte(ip, True)
            elif target_type == GRAY16:                       # :218
                ip = type_converter.convert_to_short(ip, True)
            elif target_type == COLOR_RGB:                    # :219
                ip = type_converter.convert_to_rgb(ip)
            elif target_type == GRAY32:                       # :220
                ip = type_converter.convert_to_float(ip)
        if ip.width != self.width or ip.height != self.height:  # :223
            ip2 = ip.create_processor(self.width, self.height)  # :224
            ip = image_processor.insert(ip2, ip, 0, 0)        # :225
        return ip                                             # :231

    def _label(self, ip, msg: str, color):
        """label(ImageProcessor, String, Color), VirtualStack.java:234-242."""
        from pyfiji.ij1 import image_processor                # noqa: PLC0415

        size = self.get_height() // 20                        # :235
        if size < 9:                                          # :236
            size = 9
        ip, _cy = image_processor.draw_string(                # :237-241
            ip, msg, size, size * 2, size, "PLAIN", True, color)
        return ip

    def save_changes(self, n: int) -> int:
        """saveChanges, VirtualStack.java:245-247 — *"Currently not implemented"*, `-1`.

        **It has no caller anywhere in the 1.54p tree** — `grep -rn saveChanges ij/` finds
        this declaration and three unrelated local variables in `Converter.java`. So the -1
        is a protocol nobody speaks and the method exists for a subclass that might
        (`ij.plugin.FolderOpener`'s editable virtual stack is the documented intent).
        Transcribed anyway, with the caller set **measured rather than assumed**: a first
        draft of this docstring asserted `ImagePlus.setSlice` as the reader, which is the
        shape [#580](https://github.com/aseeber/PyFiji/issues/580) found a #317 docstring
        in — a plausible sentence about ij1's own call graph that nothing in this repo
        grades.
        """
        return -1                                             # :246

    def get_slice_label(self, n: int):
        """getSliceLabel, VirtualStack.java:259-270 — over the **names** half.

            if (labels==null) return null;
            String label = labels[n-1];
            if (label==null) return names[n-1];
            else if (label.startsWith("Label: ")) return label.substring(7, ...);
            else return names[n-1]+"\\n"+label;

        Complete as written and it answers `None` for every stack this port builds, because
        `labels` is allocated only by the `(w,h,cm,path)` constructor. That is the guard
        doing its job rather than a stub: the method is the names half's and its first line
        is what makes the names half optional.
        """
        if self.labels is None:                               # :260-261
            return None
        label = self.labels[n - 1]                            # :262
        if label is None:                                     # :263-264
            return self.names[n - 1]
        if label.startswith("Label: "):                       # :266-267
            return label[7:]
        return f"{self.names[n - 1]}\n{label}"                # :268-269

    def set_slice_label(self, label, n: int) -> None:
        """setSliceLabel, VirtualStack.java:279-280 — *"Does nothing."*"""

    def get_image_array(self):
        """getImageArray, VirtualStack.java:274-276 — *"Returns null."*

        Read by `ImagePlus.setStack:830-834`, which throws *"Stack pixel array null"* for a
        stack whose first array is null — **under `if (!newStack.isVirtual())`**, so this
        null and that guard are one pair of statements and neither makes sense alone.
        """
        return None                                           # :275

    def trim(self) -> None:
        """trim, VirtualStack.java:288-289 — *"Does nothing."*"""

    def get_directory(self):
        """getDirectory, VirtualStack.java:292-294. Overridden by `FileInfoVirtualStack`."""
        from pyfiji.ij1.ij import add_separator

        return add_separator(self.path)                       # :293

    def get_file_name(self, n: int):
        """getFileName, VirtualStack.java:297-299. Overridden by `FileInfoVirtualStack`."""
        return self.names[n - 1]                              # :298

    def set_bit_depth(self, bit_depth: int) -> None:
        """setBitDepth, VirtualStack.java:302-305 — *"Sets the bit depth (8, 16, 24 or 32)."*

        ij1 assigns whatever it is handed and `getProcessor` later switches on it with no
        `default`, so an illegal value silently produces a null processor. Here the value
        becomes a type tag, and an illegal one raises — because ADR 0007's store has no way
        to spell *"a depth no processor class answers"* and a silent `None` would be a
        worse lie than the exception.
        """
        if bit_depth not in TYPE_FOR_BIT_DEPTH:
            raise ValueError(f"setBitDepth({bit_depth}): ij1's four are 8, 16, 24 and 32")
        self.image_type = TYPE_FOR_BIT_DEPTH[bit_depth]       # :303

    def get_bit_depth(self) -> int:
        """getBitDepth, VirtualStack.java:307-309 — *"or 0 if the bit depth is not known"*.

        Literally `return bitDepth`, zero included. `image_type_tag` above is the other
        question — *what are the pixels* — and it reads slice 1 rather than answering 0,
        which is the split `ImagePlus.setStack:846` relies on.
        """
        return 0 if self.image_type is None else BIT_DEPTH[self.image_type]   # :308

    def sort_dicom(self, strings, info, max_digits: int):
        """sortDicom(String[], String[], int), VirtualStack.java:311-323."""
        n = self.size()                                       # :312
        names2 = list(self.names)                             # :313-315
        for i in range(n):                                    # :316
            tail = strings[i][len(strings[i]) - max_digits:]  # :317
            try:
                slice_idx = int(float(tail.strip()))
            except ValueError:
                slice_idx = 0
            if slice_idx == 0:                                # :318
                return None
            self.names[i] = names2[slice_idx - 1]             # :319
            self.labels[i] = info[slice_idx - 1]              # :320
        return self                                           # :322

    def get_properties(self):
        """getProperties, VirtualStack.java:325-328.

        *"Returns the ImagePlus Properties associated with the current slice, or null."*
        Written by `getProcessor:206`, for an image carrying an `FHT` property and nothing
        else — so it is `None` here for the same reason `path` is.
        """
        return self.properties                                # :327

    def set_indexes(self, indexes) -> None:
        """setIndexes, VirtualStack.java:330-333.

        *"Sets the table that translates slice numbers of hyperstacks not in default CZT
        order."* One writer in ij1 (`HyperStackConverter.reorderVirtualStack:112`) and one
        reader (`translate`), and the pair is ij1's answer to reordering a stack whose
        planes are not in memory: it permutes **an index table** instead of the pixels.
        Declared and not paid by [#580](https://github.com/aseeber/PyFiji/issues/580),
        which could not reach it because nothing in the tree built a virtual stack.
        """
        self.indexes = None if indexes is None else list(indexes)    # :332

    def translate(self, n: int) -> int:
        """translate, VirtualStack.java:335-340 — one-based in, one-based out.

            int n2 = (indexes!=null && indexes.length==getSize()) ? indexes[n-1]+1 : n;

        **The length test is the whole guard**, and it is why a stale table is ignored
        rather than fatal: `deleteSlice` changes `getSize()` and leaves `indexes` alone.
        `+1` because the table holds zero-based destinations and slice numbers are
        one-based.
        """
        if self.indexes is not None and len(self.indexes) == self.get_size():   # :337
            if n < 1:
                raise IndexError(n - 1)
            return self.indexes[n - 1] + 1
        return n
