"""TRANSCRIPTION — ij/gui/Overlay.java, the three `crop` overloads and nothing else.

**PyFiji has no `Overlay` class**, by [ADR 0007](../../../docs/adr/0007-image-data-model.md)
§6: an image's `overlay` is a plain list of `Roi`, because ij1's `Overlay` adds label, font
and background properties nothing here needs and *"inventing half of one would be worse than
saying so"*. So this module is four functions over a list, and it exists because
`ij.plugin.Duplicator` calls `Overlay.crop` on **all four** of its doors
([#94](https://github.com/aseeber/PyFiji/issues/94)) — nine call sites in one file, and the
only reason a duplicate's overlay is not simply the original's.

THREE OVERLOADS, AND ONE OF THEM IS NOT LIKE THE OTHER TWO
==========================================================

    crop(Rectangle)             :223-240   returns a NEW overlay; keeps whatever
                                           intersects; translates the survivors
    crop(int, int)              :246-257    MUTATES IN PLACE, returns void; reads only
                                           `getPosition()`
    crop(int,int,int,int,int,int) :263-289  MUTATES IN PLACE, returns void; reads only
                                           the (c,z,t) triple

Same name, same class, three signatures, and the first one is a *function* while the other
two are *procedures*. `Duplicator` relies on that difference in one line — `:281`'s
`imp2.setOverlay(overlay.crop(rect))` installs a copy, while `:340`'s `overlay2.crop(c,c,z,z,
t,t)` edits the copy it has already made. Reproduced as `crop_rect` (returns a new list) and
two `crop_*` that take a list and return it edited, so a caller reading the Python cannot
mistake one for the other.

**The positions are two mutually exclusive fields**, and that is `ij1/roi.py`'s note: a
`Roi` carries a flat stack index *or* a (c,z,t) triple, never both. `crop_slices` reads the
flat one and `crop_czt` the triple, so an overlay mixing the two is the only input that
distinguishes the overloads — which is why `docs/wayfinder/duplicator-reference.tsv`'s `ovl`
specimen carries one ROI of each kind.

WHAT IS NOT HERE
================

`Overlay`'s other thirty-odd methods — `drawLabels`, `setLabelColor`, `setLabelFont`,
`drawBackgrounds`, the `scalableLabels` flag, `indexOf`, `contains`, `measure`. None is
reached from `Duplicator`, and ADR 0007 §6 already declines the properties they are about.

**The three name-keyed ones came off that list with
[#367](https://github.com/aseeber/PyFiji/issues/367)**: `getIndex(String)`, `remove(String)`
and `add(Roi,String)`, which `ij.plugin.Grid` uses as its whole handle on the ROI it draws
(`Grid.java:41`, `:121`, `:140`, `:143`, `:187`). They are here rather than in `ij1/grid.py`
for this module's own reason — they are `Overlay`'s methods, and the next class to name an
overlay entry should find them under the class that owns the name.

`duplicate()` is here only because `crop_rect`'s `bounds==null` arm is a call to it
(`:224-225`).

**`translate(double,double)` was on that list and is not any more**
([#447](https://github.com/aseeber/PyFiji/issues/447)): `ij.plugin.filter.Translator.run:38`
is its one caller in ij1's tree, `translate_double` below is the overload, and what the list
had really been naming was `Roi.setLocation(double,double)` one class down — which is still
absent and now refuses by name. The float arm of a *selection*, not of an overlay.

**The first four of those are a refused row and not only a gap**, since
[#318](https://github.com/aseeber/PyFiji/issues/318): `Image > Overlay > Labels...` is the
dialog over them, `ij1/overlay_labels.py` is where it stops, and its `MENU_GAPS` sentence is
what a click now says. Read that module before moving ADR 0007 §6 — the row it refuses is
the one that would have forced the move, and it found a second absence under the properties.
"""
from __future__ import annotations


def duplicate(overlay):
    """`Overlay.duplicate()`, Overlay.java:333-340 — a new overlay of **cloned** ROIs.

        Roi[] rois = toArray();
        Overlay overlay2 = create();
        for (int i=0; i<rois.length; i++) overlay2.add((Roi)rois[i].clone());

    ij1's also copies the label/font/background properties through `create()`
    (`:318-331`); PyFiji has none of them, so this is the loop.

    The clone matters: `crop_rect` below translates the survivors, and without it a
    duplicate's overlay would drag the source's ROIs across the image.

    **The citation said `:196-203` until [#447](https://github.com/aseeber/PyFiji/issues/447)**,
    which is `translate(double,double)` — the method the function below is about. Two
    neighbouring docstrings citing each other's line ranges is what a stale number looks
    like when nothing checks it."""
    if overlay is None:
        return None
    return [roi.clone() for roi in overlay]


def translate(overlay, dx, dy):
    """`Overlay.translate(int,int)`, Overlay.java:188-191, in place — **and it is not the
    integer arm.**

        public void translate(int dx, int dy) {
            for (int i=0; i<size(); i++) get(i).translate(dx,dy);
        }

    ij1 calls `Roi.translate(double,double)` (`Roi.java:293-302`) per ROI, **not**
    `setLocation` — and that method has two arms, chosen by `subPixelResolution() ||
    !intArgs`. Widening two ints does not make `intArgs` false, but a **subpixel** selection
    makes the first disjunct true, so a whole-pixel move of a subpixel ROI goes through
    `setLocation(double,double)` and not through the int overload.

    **This docstring said ij1 *"calls `roi.setLocation(r.x+dx, r.y+dy)` per ROI"* until
    [#447](https://github.com/aseeber/PyFiji/issues/447)**, and the body did exactly that —
    which is the `else` branch taken unconditionally. For every ROI in this tree's references
    the two agree, because `sub_pixel` defaults to `False` (`roi.py`'s field) and only
    `roi.of_doubles` sets it; for a subpixel one PyFiji was answering the wrong branch
    silently. `Roi.translate` is now transcribed and refuses the float arm by name, so the
    same input is a named absence rather than a wrong picture.

    `crop_rect` below is the one caller here (`:235-236`'s `overlay2.translate(-dx,-dy)`)."""
    for roi in overlay:
        roi.translate(dx, dy)                                    # :190
    return overlay


def translate_double(overlay, dx, dy):
    """`Overlay.translate(double,double)`, Overlay.java:196-199 — *"Marcel Boeglin, October
    2013"*.

        public void translate(double dx, double dy) {
            for (int i=0; i<size(); i++) get(i).translate(dx,dy);
        }

    **Character for character the same body as `translate` above**, and the two exist only
    so that a `double` caller does not have to cast. `ij.plugin.filter.Translator.run:38` is
    that caller and the only one in ij1's tree that reaches this overload
    ([#447](https://github.com/aseeber/PyFiji/issues/447)); a *"what is not here"* line in
    this module's header named it absent until that ticket, and what was absent was the
    `Roi.translate` underneath rather than this loop.

    Kept as a second function rather than folded into the first, because ij1 has two methods
    and a reader looking for the overload a row calls should find it under that name."""
    for roi in overlay:
        roi.translate(dx, dy)                                    # :198
    return overlay


def get_index(overlay, name):
    """`Overlay.getIndex(String)`, Overlay.java:114-122 — **and it searches backwards.**

        if (name==null) return -1;
        Roi[] rois = toArray();
        for (int i=rois.length-1; i>=0; i--) {
            if (name.equals(rois[i].getName())) return i;
        }
        return -1;

    So an overlay carrying two ROIs of the same name hands back the **last**, where every
    other `indexOf` in this tree hands back the first. `remove_named` below then takes out
    both, which is the pair's whole behaviour on a duplicate: find one, remove two.

    `ij.plugin.Grid.run:41` is the caller this arrived for
    ([#367](https://github.com/aseeber/PyFiji/issues/367)) — it asks for `|GRID|` so that
    `showDialog:188` can put the ROI back if the dialog is cancelled, and it is the only class
    in ij1's tree that keeps a handle on the overlay entry it is about to replace.

    **`name==null` is `-1` and not an error**, which matters because `Grid` reaches here only
    behind an `overlay!=null` ternary and would otherwise have two guards for one absence."""
    if name is None:                                            # :115
        return -1
    for i in range(len(overlay) - 1, -1, -1):                   # :117-120
        if overlay[i].name == name:                             # :118
            return i                                            # :119
    return -1                                                   # :121


def remove_named(overlay, name):
    """`Overlay.remove(String)`, Overlay.java:82-88, in place — **all of them, not the first.**

        if (name==null) return;
        for (int i=size()-1; i>=0; i--) {
            if (name.equals(get(i).getName())) remove(i);
        }

    Backwards, because it removes as it goes — the shape of every in-place filter in ij1 and
    the reason a forward loop here would skip entries.

    **`get_index` above finds one and this removes every one**, so the pair is not symmetric.
    `Grid.drawGrid:140` relies on the plural: it removes `|GRID|` and adds a fresh one on
    every listener call, and a macro click calls the listener twice
    ([#367](https://github.com/aseeber/PyFiji/issues/367)), so without it a scripted grid
    would leave two.

    A list of `Roi` per ADR 0007 §6, so `remove(int)`'s `index>=0` guard (`:71-74`) has no
    counterpart: the loop cannot produce a negative index."""
    if name is None:                                            # :83
        return overlay
    for i in range(len(overlay) - 1, -1, -1):                   # :84
        if overlay[i].name == name:                             # :85
            del overlay[i]                                      # :86
    return overlay


def add_named(overlay, roi, name):
    """`Overlay.add(Roi,String)`, Overlay.java:44-47 — **the name goes on the ROI.**

        public void add(Roi roi, String name) {
            roi.setName(name);
            add(roi);
        }

    Two statements, and the first is a mutation of the caller's object: an overlay does not
    keep a side table of names, so a ROI added under a name **is** renamed, and a caller that
    had its own name for it has lost it. `ij.plugin.filter.RoiWriter` is the class where that
    matters most ([#430](https://github.com/aseeber/PyFiji/issues/430)); here it is what lets
    `remove_named` find a grid a different session drew.

    `add(Roi)` (`:38-41`) drops a null rather than appending one, which this overload cannot
    reach: `roi.setName` would have thrown first."""
    roi.name = name                                             # :45
    if roi is not None:                                         # :39
        overlay.append(roi)                                     # :40
    return overlay


def crop_rect(overlay, bounds):
    """`Overlay.crop(Rectangle)`, Overlay.java:223-240 — a **new** overlay.

        if (bounds==null) return duplicate();
        for (Roi roi: toArray()) {
            Rectangle roiBounds = roi.getBounds();
            if (roiBounds.width==0) roiBounds.width=1;
            if (roiBounds.height==0) roiBounds.height=1;
            if (bounds.intersects(roiBounds)) overlay2.add((Roi)roi.clone());
        }
        int dx = bounds.x>0?bounds.x:0;
        int dy = bounds.y>0?bounds.y:0;
        if (dx>0 || dy>0) overlay2.translate(-dx, -dy);

    **Three things a source reading gets wrong, all measured in the `ovl` group.**

    * **The zero-size bump is on the ROI and not on the bounds** (`:230-231`). A ROI with a
      zero-width box is widened to 1 so it can still intersect; a *crop rectangle* of zero
      width is left alone, and `Rectangle.intersects` is false for it — so cropping to
      nothing keeps nothing, while a zero-width ROI can still survive. The reference's
      `1,1,0x0` row is `n0`.
    * **The translation is clamped at zero, not signed** (`:235-236`). A selection hanging
      off the top-left has a negative origin, and `dx = bounds.x>0?bounds.x:0` makes the
      shift **zero** rather than negative — so the survivors are *not* moved to line up with
      the cropped pixels. That is ij1's answer, and it is the arm a `>=` or a bare
      `-bounds.x` would get wrong in a way only a negative-origin specimen can see.
    * **Positions are untouched.** This overload renumbers nothing; the two below are what
      renumber. So a duplicate cropped by rectangle *and* by slice goes through two of these
      in order, and the order is ij1's.

    `Rectangle.intersects` is `!isEmpty() && !r.isEmpty() && ...`, so either box being empty
    is false before the coordinate tests run.
    """
    if bounds is None:                                          # :224-225
        return duplicate(overlay)
    bx, by, bw, bh = (int(v) for v in bounds)
    out = []
    for roi in overlay:                                         # :227-234
        rx, ry, rw, rh = roi.bounds_rect()
        if rw == 0:                                             # :230
            rw = 1
        if rh == 0:                                             # :231
            rh = 1
        if _intersects((bx, by, bw, bh), (rx, ry, rw, rh)):     # :232
            out.append(roi.clone())                             # :233
    dx = bx if bx > 0 else 0                                    # :235
    dy = by if by > 0 else 0                                    # :236
    if dx > 0 or dy > 0:                                        # :237-238
        translate(out, -dx, -dy)
    return out


def scale(overlay, xscale, yscale):
    """`Overlay.scale(double,double)`, Overlay.java:343-353 — a **new** overlay.

        Overlay overlay2 = create();
        for (int i=0; i<size(); i++) {
            Roi roi = get(i);
            int position = roi.getPosition();
            roi = RoiScaler.scale(roi, xscale, yscale, false);
            roi.setPosition(position);
            overlay2.add(roi);
        }
        return overlay2;

    **The position is read before the scale and put back after it**, because
    `RoiScaler.scale` builds a fresh ROI and `copyAttributes` (`RoiScaler.java:116`) copies
    the colours, the name, the stroke and the group — and **not** the position. So the flat
    stack index survives and the (c,z,t) triple does not: `setPosition(int)` zeroes the
    triple on the way in (`roi.Roi.set_position`), so an overlay ROI addressed by channel,
    slice and frame comes out of a resize addressed by a flat index of 0, which means *every*
    plane. That is ij1's, and it is the one thing this method changes besides the geometry.

    `Resizer.java:177` is the caller: `imp.setOverlay(overlay.scale(newWidth/origWidth,
    newHeight/origHeight))`, with the two factors computed against the **ROI's** dimensions
    where a reader would expect the image's — see `resizer.Resizer.run`. `centered=false`
    is hard-coded here, which is what keeps `RoiScaler`'s centroid arm out of reach.
    """
    from pyfiji.ij1 import roi_scaler

    out = []                                                    # :344, `create()`
    for roi in overlay:                                         # :345-351
        position = roi.position                                 # :347
        scaled = roi_scaler.scale(roi, xscale, yscale, False)    # :348
        scaled.set_position(position)                           # :349
        out.append(scaled)                                      # :350
    return out                                                  # :352


def _intersects(a, b):
    """`java.awt.Rectangle.intersects(Rectangle)`.

    An empty rectangle on either side is false **before** any coordinate is compared, which
    is what makes `crop_rect`'s zero-size crop keep nothing."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if aw <= 0 or ah <= 0 or bw <= 0 or bh <= 0:
        return False
    return ax < bx + bw and ay < by + bh and bx < ax + aw and by < ay + ah


def crop_slices(overlay, first_slice, last_slice):
    """`Overlay.crop(int,int)`, Overlay.java:246-257 — **in place**, returns the list.

        for (int i=size()-1; i>=0; i--) {
            Roi roi = get(i);
            int position = roi.getPosition();
            if (position>0) {
                if (position<firstSlice || position>lastSlice) remove(i);
                else roi.setPosition(position-firstSlice+1);
            }
        }

    Backwards, because it removes as it goes — the shape of every in-place filter in ij1,
    and the reason a forward loop here would skip entries.

    **`position>0` is the gate, so a ROI with no position at all is untouched and always
    survives.** That is how an overlay ROI meant for every plane keeps meaning that. And a
    ROI carrying a (c,z,t) triple has `getPosition()==0` (the setters are exclusive), so this
    overload leaves the whole hyperstack half of an overlay alone — the case that makes the
    two overloads visibly different.

    The renumbering is `position-firstSlice+1`, so a range starting at 1 is the identity and
    every other range shifts.
    """
    for i in range(len(overlay) - 1, -1, -1):                   # :247
        roi = overlay[i]
        position = roi.position                                 # :249, getPosition()
        if position > 0:                                         # :250
            if position < first_slice or position > last_slice:  # :251-252
                del overlay[i]
            else:
                roi.set_position(position - first_slice + 1)     # :254
    return overlay


def crop_czt(overlay, first_c, last_c, first_z, last_z, first_t, last_t):
    """`Overlay.crop(int,int,int,int,int,int)`, Overlay.java:263-289 — **in place**.

        int nc = lastC-firstC+1, nz = lastZ-firstZ+1, nt = lastT-firstT+1;
        boolean toCStack = nz==1 && nt==1;
        boolean toZStack = nt==1 && nc==1;
        boolean toTStack = nc==1 && nz==1;
        for (int i=size()-1; i>=0; i--) {
            c = roi.getCPosition(); z = roi.getZPosition(); t = roi.getTPosition();
            c2 = c-firstC+1; z2 = z-firstZ+1; t2 = t-firstT+1;
            if (toCStack) roi.setPosition(c2);
            else if (toZStack) roi.setPosition(z2);
            else if (toTStack) roi.setPosition(t2);
            else roi.setPosition(c2, z2, t2);
            if ((c2<1||c2>nc) && c>0 || (z2<1||z2>nz) && z>0 || (t2<1||t2>nt) && t>0)
                remove(i);
        }

    **The three `to*Stack` flags overlap and the order resolves it.** A 1×1×1 subvolume
    satisfies all three, so it becomes a *flat* position from `c2` — the first arm — and a
    reader who took them as a partition would have three candidate answers for the commonest
    case of all. Each is two of the three axes being degenerate, which is ij1 asking *"does
    the result still need a triple?"*.

    **It writes the position before deciding whether to keep the ROI**, so a removed entry
    was renumbered on the way out. Harmless because it is removed — and load-bearing for the
    reason below.

    **`z` is `getZPosition()`, which is not the `slice` field**: for a ROI carrying a flat
    position it *is* that position (`Roi.z_position`). So one pass through here converts a
    flat position into a triple, and a second pass reads the triple — which is why the
    reference measures the same overlay through both overloads and through this one twice.

    **The removal test is three `&&` pairs joined by `||`**, and each pair's second half is
    the *original* coordinate: an axis the ROI never claimed (`c==0`) cannot put it out of
    range. Without that guard a positionless ROI would be removed by every crop, because
    `c2 = 0-first+1` is 0 or less whenever `first>=1`.

    `Duplicator` guards the whole call: `run(imp,c..t)` skips it when the range is the
    **entire** volume (`:464`), so a full-volume duplicate leaves the positions alone rather
    than renumbering them to themselves. The identity is not free here — `setPosition(c2,z2,
    t2)` sets `hyperstackPosition`, which changes what `z_position()` answers next time.
    """
    nc = last_c - first_c + 1                                   # :264
    nz = last_z - first_z + 1
    nt = last_t - first_t + 1
    to_c_stack = nz == 1 and nt == 1                            # :265
    to_z_stack = nt == 1 and nc == 1                            # :266
    to_t_stack = nc == 1 and nz == 1                            # :267
    for i in range(len(overlay) - 1, -1, -1):                   # :270
        roi = overlay[i]
        c = roi.c_position()                                    # :272
        z = roi.z_position()                                    # :273
        t = roi.t_position()                                    # :274
        c2 = c - first_c + 1                                    # :275
        z2 = z - first_z + 1                                    # :276
        t2 = t - first_t + 1                                    # :277
        if to_c_stack:                                          # :278-279
            roi.set_position(c2)
        elif to_z_stack:                                        # :280-281
            roi.set_position(z2)
        elif to_t_stack:                                        # :282-283
            roi.set_position(t2)
        else:                                                   # :284-285
            roi.set_position(c2, z2, t2)
        if (((c2 < 1 or c2 > nc) and c > 0)                     # :286-287
                or ((z2 < 1 or z2 > nz) and z > 0)
                or ((t2 < 1 or t2 > nt) and t > 0)):
            del overlay[i]
    return overlay
