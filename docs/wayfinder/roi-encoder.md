# RoiEncoder: the branch Save As Tiff refused, and the class no census could find

[#123](https://github.com/aseeber/PyFiji/issues/123)'s findings. The subject is
`ij/io/RoiEncoder.java` — 480 lines, the writing half of the ROI blob PyFiji has decoded
since [#60](https://github.com/aseeber/PyFiji/issues/60). Built at
`src/pyfiji/ij1/roi_encoder.py`; the reference is
[`roi-encoder-reference.tsv`](roi-encoder-reference.tsv), 35 blobs ij1 1.54p produced under
`jjs` with no Fiji running, each recorded whole as hex.

## 1. Why it was on no list, and why that turned out to matter

[#78](https://github.com/aseeber/PyFiji/issues/78) enumerated every ij1 class map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s port names — 159 call sites, 44 APIs.
`RoiEncoder` is in none of them, because the plugin never names it: `FileSaver` calls it on
the plugin's behalf at `FileSaver.java:117-118`. It nonetheless decides **199 ROI blobs** of
`_spotf_qc_image.tif`, a documented output of
[#79](https://github.com/aseeber/PyFiji/issues/79)'s reference run.

That is the case that forced [#96](https://github.com/aseeber/PyFiji/issues/96)'s test to be
about the **output byte** rather than the call site, and this ticket is where the cost of
that landed: a whole stage blocked by a class the port does not know exists.

**The general form is worth keeping.** A census of a program's own calls measures what the
program says; a host framework calls things *for* it, and those are invisible to the census
and equally load-bearing. Ask of every framework entry point what it does on the caller's
behalf — `FileSaver` alone reaches `RoiEncoder`, `TiffEncoder`, `ImageWriter` and
`Plot.toByteArray`, and the plugin names none of the four.

## 2. `roundedRectArcSize` is 8, not 0 — and it is nine bytes of every blob

[`plugin-mechanisms.md`](plugin-mechanisms.md) §3 decoded the 199 blobs out of #79's file and
tabulated six header fields. **Five are right and the sixth is wrong.**

`smFRETSpotFinder.getSpotOverlay` calls `ij/gui/Roi.<init>(DDDDI)` with
`(x+0.5-size, y+0.5-size, 2*size, 2*size, (int)(2*size))`. That is the **double** five-argument
constructor, so two things happen that the plain `Roi(x, y, w, h)` both §3 and
[#134](https://github.com/aseeber/PyFiji/issues/134)'s body describe would not do:

* `Roi.java:183-187` sets `subPixel`, so `RoiEncoder.write` takes its `:162-183` arm, writes
  four float32s at 18..33 and sets options bit **128** — which §3 *did* record, and which is
  only reachable this way;
* the fifth argument is the **corner diameter**, `8` here, and `:202-206` writes it at
  offset 54.

Measured, as the reference's `spotbox` row, against `rect8` — the plain int rectangle at the
same place with the same colour as the control. The two agree on stored type, on bounds, on
the stroke colour and on every field a human would list, and differ in **nine of 128 bytes**.

> **Read from the bytecode, because there is no source.** The jar ships no sources and the
> bundled JDK is a JRE, so there is no `javap`. The constant pool and the method body were
> parsed directly out of `smFRETSpotFinder.class` — the constant pool alone settles it
> (`Roi.<init>(DDDDI)V` is present and `(IIII)V` is not), and the body gives the argument
> order and the `+ 0.5`. That is `measuring.md` §2's rule met from an unusual direction: when
> the question is a *rule* and the source is unavailable, the class file is still a reading
> and not a guess.

The lesson is about the earlier reading rather than about the plugin. §3's table came out of a
decoder somebody wrote for the occasion, and a decoder that reads the wrong offset returns a
plausible zero. **A field recorded as zero deserves more suspicion than a field recorded as
anything else**, because zero is what a bug returns.

## 3. What is refused, and the line it is drawn on

PyFiji's `Roi` is one flat value object where ij1 has eleven subclasses, and #60 kept only what
decides type and bounds. So the arms `roi_encoder` refuses are exactly the ones whose payload
the *decoder* threw away — **a writer cannot round-trip what the reader discarded**:

| refused | what ij1 writes that PyFiji's `Roi` has nowhere to hold |
| --- | --- |
| `Arrow` | style byte, head-size byte, two option bits (`:214-222`) |
| `TextRoi` | font name, size, style, justification, draw-string mode, angle, the text (`:354-382`) |
| `PointRoi` | point type, size, one int per point (`:229-237`, `:447-453`) |
| `ShapeRoi` | a `float[]` of `java.awt.geom` path segments (`:304-336`) |
| `EllipseRoi`, `RotatedRectRoi`, `ImageRoi` | four floats and a parameter; an embedded image |
| a sub-pixel polygon | a second, float copy of every vertex (`:130-144`) |

**Two of those are indistinguishable from plain geometry, and that is the trap.** An `Arrow`
reports the runtime type `LINE` and a `TextRoi` reports `RECTANGLE` — `roi_decoder`'s own
docstring names this, and it is why #54 read two sample rows off the wrong cell. Without a
mark, the encoder would re-encode a decoded arrow as a plain line and silently drop the
arrowhead: a confident wrong answer, which is the one thing these two modules exist not to
give. `Roi.subtype` is that mark, set by the decoder in the two arms that already know.

## 4. One thing is answered wrongly on purpose, and it is one byte

`saveStrokeWidthAndColor` writes `Color.getRGB()` **whole**, alpha included, and `RoiDecoder`
reads only the low three bytes back. So a translucent fill survives ij1's *writer* and not its
*reader*, and PyFiji's `Roi` — holding `(r, g, b)` — cannot express one. `roi_encoder._argb`
writes `0xFF` and says so.

Refusing would be the worse answer: the colour is not missing, one byte of it is, and
declining to save an overlay because somebody set a 50% fill loses a whole file to save a
byte. The reference's `fillalpha` row is the measured case, held by name in
`tools/roi_encoder_survey.py`, and `tests/test_roi_encoder.py` asserts that the difference is
**exactly** the alpha byte of the fill colour and nothing else — a held row with an unbounded
cost is not held, it is ignored.

## 5. What the round trip found that the reference could not

The reference proves the encoder writes ij1's bytes. It cannot prove the *decoder* reads them,
because both sides of a byte comparison are the encoder. The second tier —
`decode(encode(roi))` over every arm both halves support — is what caught two things:

**Five fields the decoder was reading past.** `cornerDiameter`, `strokeWidth`,
`scaleStrokeWidth`, `group` and `properties` were all in the format and none of them on the
`Roi`. Each is now decoded, and each had to be, because #123's acceptance criterion is a round
trip and a round trip cannot invent what was dropped. `scaleStrokeWidth` has a surprise in it:
`RoiDecoder.java:189-191` seeds it **true** and only a `version>=228` blob may clear it, so the
*absence* of the bit means opposite things on an old blob and a current one.

**A pixel missing from every line and open polyline.** `roi_decoder` computed a line's bounds
as the bare min/max envelope of its endpoints. ij1 does not: `setIntBounds`
(`Roi.java:531-542`) has two arms, and for a line or a point it **rounds** the origin and
reaches to `floor(far + 1.5)`, because an integer line coordinate is a pixel's *centre* and
`draw` therefore touches half a pixel past each end. `PolygonRoi.java:580-582` spells the same
rule as a bare `width++; height++` for `POLYLINE`, `FREELINE`, `ANGLE` and `POINT`.

A line from (2,3) to (20,30) is **19×28**, not 18×27. A single `PointRoi` is **1×1**, not
0×0 — which is what gives a one-click point an area at all. The old expectation was
hand-derived from the endpoints and nothing had measured it; `tests/test_roi_decoder.py` now
carries the corrected value with the reason.

**Both are the same shape of finding**: a reader that discards or approximates is invisible
until something has to write the value back. A decoder alone can be wrong in a direction no
test looks.

## 6. The independent witness, and why one row of another table is load-bearing

`tiff-writer-reference.tsv`'s two `group=gap` rows carry a rectangle's 128-byte blob **inside
a TIFF**, measured at [#89](https://github.com/aseeber/PyFiji/issues/89) through `FileSaver`
rather than through `RoiEncoder`, months earlier and for a different ticket.
`roi_encoder_survey.py --compare` extracts it and checks it against this table's `rect1x1`
row.

That is `measuring.md`'s *"a checksum table written from the bytes it certifies has agreed
with nothing"*, applied to a whole reference. Without it, every check in
`tests/test_roi_encoder.py` would be one instrument agreeing with itself. The two rows have
therefore stopped being a record of a gap and become part of another file's evidence, which is
why they keep the group name `gap` — and why a test says so, so that renaming it cannot
silently leave this table alone with its own opinion.

## 7. What it cost, and what turned green

`src/pyfiji/ij1/roi_encoder.py` is the transcription; `roi.py` gained six fields and two
functions (`of_doubles`, `int_bounds`); `roi_decoder.py` gained the five fields and the
line-convention correction; `file_saver.py`'s `_refuse_roi_and_overlay` became
`_save_roi_and_overlay` plus `get_overlay`.

- `tools/roi_encoder_survey.py --compare` → **83 cells, 0 disagreeing**
- `tools/tiff_writer_survey.py --compare` → **2400 cells** (was 2352 plus two rows asserted to
  refuse), and the two `withroi` files are now written byte for byte
- `File ▸ Save As ▸ Tiff...` no longer refuses an image carrying a selection or an overlay,
  which is the path **a user with no plugin installed reaches**: draw a rectangle, save.
- stage 2 of the port went to **6 of 6 files** and every stage-2 row green — see
  [`the-bar.md`](the-bar.md) §5.
