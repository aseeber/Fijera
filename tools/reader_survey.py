"""Measure what pure-Python readers make of files Bio-Formats itself wrote.

    java -cp "C:/Utility/Fiji.app/jars/*;C:/Utility/Fiji.app/jars/bio-formats/*" \
         jdk.nashorn.tools.Shell tools/bf_reference.js -- build/bf-reference
    python tools/reader_survey.py

`tools/bf_reference.js` writes the specimens; this reads them back with every
candidate that is importable and reports what survived. The findings are in
`docs/wayfinder/pure-python-readers.md` (#5) -- this is the command that
regenerates them, so no row of that table has to be taken on trust.

Nothing here needs Fiji at run time. It needs Fiji *once*, to generate the
reference; after that `build/bf-reference` is ordinary files.

THREE VERDICTS, NOT ONE, AND THE THIRD IS WHY
--------------------------------------------
A reader can return every pixel and still not return them in the file's order.
`bioio` hands back TCZYX where an ImageJ hyperstack is TZCYX, so a flat
plane-by-plane comparison scores it 6/30 -- which is not a defect in bioio but a
defect in the comparison. So `content` is measured as a *multiset* of plane
digests, order thrown away, and `order` is reported separately. The first draft
of this file conflated them and produced a false finding about bioio
transposing Z and C, which a specimen with self-identifying planes refuted.
That is the same trap #18 hit from the other side: **measure the other library,
never model it** -- and here the thing being modelled was its axis order.

WHAT A ROW IS EVIDENCE OF
------------------------
That the reader recovers what Bio-Formats 7.0.0 put in a file *of that format*.
It is not evidence about the ~150 formats Bio-Formats only reads: it writes
fifteen, so nine specimens exist and nothing else can be measured this way.
`pure-python-readers.md` marks those rows as source readings rather than
measurements, and does not average the two together.

AND DO NOT READ A WRITER'S LOSS AS A READER'S
--------------------------------------------
`bf-readback.tsv` is Bio-Formats reading its own output, and three formats lose
something there before Python is involved: the ICS writer keeps only the last
series, the plain TIFF writer emits an ImageJ header claiming `images=30` into a
60-page file, and the JPEG writer keeps one plane of five and alters it. Read the
BIO-FORMATS' OWN READ-BACK section before reading any Python row against the
same file.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as md
import pathlib
import sys
import warnings

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_REF = HERE.parent / "build" / "bf-reference"

# What tools/bf_reference.js asked FakeReader for. Kept here rather than parsed
# out of the OME-XML so a wrong specimen is a visible disagreement between two
# files and not a silently shared assumption.
SPECS = {
    "ref": {"shape": (60, 48, 64), "dtype": "<u2", "series": 2,
            "z": 5, "c": 3, "t": 2},
    "ref8": {"shape": (5, 48, 64), "dtype": "u1", "series": 1,
             "z": 5, "c": 1, "t": 1},
}
CAL = (0.325, 0.325, 1.5)          # micrometres, X, Y, Z

# A JVM in the dependency closure is what the map's hard constraint rules out.
# Names, not imports: the point is to catch it before anything is loaded.
JVM_BRIDGES = {"scyjava", "jpype1", "jpype", "jgo", "pyjnius", "py4j",
               "bioformats-jar", "python-bioformats", "javabridge", "jdk4py"}

CANDIDATES = ["tifffile", "imageio", "pydicom", "nibabel", "pyometiff",
              "ome_types", "bioio", "zarr", "nd2", "readlif", "pylibCZIrw",
              "czifile", "oiffile", "liffile", "sdtfile", "mrcfile", "h5py",
              "roifile", "aicsimageio", "bioio_bioformats"]

# Which pure-Python package, if any, covers each reader in Bio-Formats' own
# registry. Keyed on the reader class so the join against `readers.txt` is
# exact, and so a reader added by a Bio-Formats upgrade shows up as
# `unclassified` rather than being quietly absorbed into a percentage.
#
# The verdict is about the *format*, from each package's own documentation or
# source -- only the nine formats with a specimen in `build/bf-reference` are
# measured, and REPORT_COVERAGE marks which those are. Do not average the two.
COVERAGE = {
    # -- TIFF and its dialects: one package, fourteen named variants
    **{k: ("tifffile", "full") for k in (
        "TiffDelegateReader OMETiffReader PyramidTiffReader ZeissLSMReader "
        "MetamorphReader MetamorphTiffReader MicromanagerReader NDPIReader "
        "VentanaReader SVSReader ImarisTiffReader SEQReader GelReader "
        "ImprovisionTiffReader NikonTiffReader PhotoshopTiffReader "
        "FEITiffReader SimplePCITiffReader NikonElementsTiffReader SISReader "
        "ZeissTIFFReader VectraReader SlidebookTiffReader MikroscanTiffReader "
        "IonpathMIBITiffReader TrestleReader MIASReader FluoviewReader "
        "LeicaSCNReader BioRadSCNReader PCORAWReader AFIReader NDPISReader "
        "ImaconReader LEOReader JPKReader FlexReader").split()},
    # -- everything else with a package behind it
    "APNGReader": ("imageio/pillow", "full"),
    "JPEGReader": ("imageio/pillow", "full"),
    "GIFReader": ("imageio/pillow", "full"),
    "BMPReader": ("imageio/pillow", "full"),
    "PCXReader": ("imageio/pillow", "full"),
    "TargaReader": ("imageio/pillow", "full"),
    "PSDReader": ("psd-tools", "pixels"),
    "PGMReader": ("imageio/pillow", "full"),
    "FitsReader": ("astropy.io.fits", "full"),
    "ZipReader": ("zipfile + tifffile", "full"),
    "ZarrReader": ("zarr / ome-zarr", "full"),
    "DicomReader": ("pydicom", "full"),
    "NiftiReader": ("nibabel", "full"),
    "AnalyzeReader": ("nibabel", "full"),
    "MINCReader": ("nibabel", "pixels"),
    "Ecat7Reader": ("nibabel", "pixels"),
    "MRCReader": ("mrcfile", "full"),
    "IMODReader": ("mrcfile", "pixels"),
    "NRRDReader": ("pynrrd", "full"),
    "ZeissCZIReader": ("pylibCZIrw / czifile", "full"),
    "ZeissQuickStartCZIReader": ("pylibCZIrw / czifile", "full"),
    "ND2Reader": ("nd2", "full"),
    "LIFReader": ("readlif / liffile", "full"),
    "LOFReader": ("liffile", "pixels"),
    "XLEFReader": ("liffile", "pixels"),
    "FV1000Reader": ("oiffile", "full"),
    "SDTReader": ("sdtfile", "full"),
    "SPCReader": ("lfdfiles", "pixels"),
    "ImarisHDFReader": ("h5py", "pixels"),
    "CellH5Reader": ("h5py", "pixels"),
    "VeecoReader": ("h5py", "pixels"),
    "BDVReader": ("h5py", "pixels"),
    "ImarisReader": ("h5py", "pixels"),
    "OMEXMLReader": ("ome-types", "metadata"),
    "JPEG2000Reader": ("glymur / imagecodecs", "pixels"),
    "JPXReader": ("glymur / imagecodecs", "pixels"),
    "QTReader": ("imageio-ffmpeg", "pixels"),
    "AVIReader": ("imageio-ffmpeg", "pixels"),
    "MNGReader": ("imageio-ffmpeg", "pixels"),
    "TextReader": ("numpy.loadtxt", "full"),
    "FilePatternReader": ("glob + any of the above", "full"),
    "URLReader": ("urllib + any of the above", "full"),
}
REPORT_COVERAGE = {   # the formats a specimen in build/bf-reference measures
    "OMETiffReader", "TiffDelegateReader", "ICSReader", "APNGReader",
    "OMEXMLReader", "DicomReader", "AVIReader", "JPEGReader",
}


# ---------------------------------------------------------------- comparison

def spec_of(name: str) -> str:
    return "ref8" if name.startswith("ref8") else "ref"


def source(ref: pathlib.Path, spec: str) -> np.ndarray:
    s = SPECS[spec]
    return np.fromfile(ref / f"{spec}-planes.raw", s["dtype"]).reshape(s["shape"])


def to_planes(a) -> np.ndarray | None:
    """Reduce whatever a reader returned to a stack of (48, 64) planes.

    The trailing-samples case is real and not a curiosity: Bio-Formats' AVI
    writer stores a greyscale plane as RGB, so imageio hands back (t, 48, 64, 3)
    and bioio (t, c, z, 48, 64, 3). Collapsing it is only sound when the three
    samples agree -- otherwise a genuine colour image would be silently
    flattened to its red channel and scored as a match.
    """
    a = np.asarray(a)
    # The `(48, 64)` clause states the intent -- only collapse a samples axis
    # that is actually attached to a plane -- but it is currently *subsumed* by
    # the shape check below: searched over every 3-, 4- and 5-dimensional shape
    # drawn from {1,2,3,4,5,48,64}, dropping it changes no result. So a mutation
    # of it survives the tests by being equivalent rather than untested (the
    # distinction #24 recorded). It earns its place the day the plane size
    # becomes a parameter, and not before.
    if a.ndim >= 3 and a.shape[-1] in (3, 4) and a.shape[-3:-1] == (48, 64):
        if all(np.array_equal(a[..., 0], a[..., i])
               for i in range(1, a.shape[-1])):
            a = a[..., 0]
        else:
            return None
    a = np.squeeze(a)
    if a.ndim < 2 or a.shape[-2:] != (48, 64):
        return None
    return a.reshape(-1, 48, 64)


def digest(p: np.ndarray) -> str:
    return hashlib.md5(np.ascontiguousarray(p).tobytes()).hexdigest()[:8]


def verdict(got, spec: str, src: np.ndarray) -> dict:
    """planes / content / order -- see the module docstring on why three."""
    p = to_planes(got)
    if p is None:
        return {"planes": f"shape {np.asarray(got).shape}", "content": "-",
                "order": "-"}
    n_src = len(src)
    if p.dtype != src.dtype:
        return {"planes": f"{len(p)}/{n_src}",
                "content": f"dtype {p.dtype} != {src.dtype}", "order": "-"}
    want = [digest(x) for x in src]
    have = [digest(x) for x in p]
    pool = list(want)
    matched = 0
    for h in have:                      # multiset containment: order-independent
        if h in pool:
            pool.remove(h)
            matched += 1
    ordered = sum(int(a == b) for a, b in zip(have, want, strict=False))
    return {"planes": f"{len(p)}/{n_src}",
            "content": f"{matched}/{len(have)}",
            "order": "exact" if ordered == n_src == len(have)
                     else f"{ordered}/{len(have)}"}


# ------------------------------------------------------------------- readers
# Each adapter returns (array_or_None, facts_dict). `series` is what the reader
# says the file holds; `all_series` is the array with every series concatenated,
# because several readers return only the first from their obvious call.

def read_tifffile(path):
    import tifffile
    with tifffile.TiffFile(path) as t:
        facts = {"series": len(t.series),
                 "axes": ",".join(s.axes for s in t.series),
                 "ome": bool(t.ome_metadata), "imagej": bool(t.is_imagej)}
        ij = t.imagej_metadata or {}
        if ij:
            facts["ij_hdr"] = (f"images={ij.get('images')} z={ij.get('slices')}"
                               f" c={ij.get('channels')} t={ij.get('frames')}")
            if "spacing" in ij:
                facts["cal_z"] = ij["spacing"]
        res = t.pages[0].tags.get("XResolution")
        unit = t.pages[0].tags.get("ResolutionUnit")
        if res is not None and res.value[0]:
            # XResolution is pixels per ResolutionUnit, so the pixel size is its
            # reciprocal -- and the number is uninterpretable without the unit,
            # which is how 3.3e-05 cm gets misread as a wrong answer.
            per = res.value[1] / res.value[0]
            name = str(unit.value).rsplit(".", 1)[-1].lower() if unit else "?"
            scale = {"centimeter": 1e4, "inch": 25400.0}.get(name)
            facts["cal_x"] = (f"{per * scale:g} um" if scale
                              else f"{per:g} /{name}")
        parts = []
        for i in range(len(t.series)):
            a = to_planes(t.asarray(series=i))
            if a is not None:
                parts.append(a)
        return (np.concatenate(parts) if parts else None), facts


def read_imageio(path):
    import imageio.v3 as iio
    return iio.imread(path, index=...), {}


def read_pydicom(path):
    import pydicom
    ds = pydicom.dcmread(path)
    facts = {"syntax": str(ds.file_meta.TransferSyntaxUID.name),
             "frames": ds.get("NumberOfFrames")}
    # The calibration is not necessarily a top-level attribute: for slide
    # microscopy Bio-Formats puts it in PixelMeasuresSequence, nested in the
    # functional groups, and a top-level read reports it as absent.
    for elem in ds.iterall():
        if elem.keyword == "PixelSpacing":
            facts["cal_xy"] = f"{float(elem.value[0]) * 1000:g} um"
        elif elem.keyword == "SliceThickness":
            facts["cal_z"] = f"{float(elem.value) * 1000:g} um"
    return ds.pixel_array, facts


def read_pyometiff(path):
    from pyometiff import OMETIFFReader
    arr, meta, _xml = OMETIFFReader(fpath=path).read()
    return arr, {"series": 1,
                 "cal": (meta.get("PhysicalSizeX"), meta.get("PhysicalSizeY"),
                         meta.get("PhysicalSizeZ"))}


def read_ome_types(path):
    import ome_types
    o = (ome_types.from_tiff(path) if path.suffix in (".tif", ".tiff")
         else ome_types.from_xml(pathlib.Path(path).read_text(encoding="utf-8")))
    px = o.images[0].pixels
    return None, {"series": len(o.images),
                  "cal": (px.physical_size_x, px.physical_size_y,
                          px.physical_size_z),
                  "channels": len(px.channels),
                  "dimorder": str(px.dimension_order).rsplit(".", 1)[-1],
                  "metadata only": True}


def read_bioio(path):
    from bioio import BioImage
    im = BioImage(path)
    pps = im.physical_pixel_sizes
    facts = {"series": len(im.scenes), "dims": "".join(im.dims.order),
             "channels": len(im.channel_names),
             "cal": tuple(None if v is None else round(v, 6)
                          for v in (pps.X, pps.Y, pps.Z)),
             "plugin": type(im.reader).__module__.split(".")[0]}
    parts = []
    for sc in im.scenes:
        im.set_scene(sc)
        a = to_planes(im.data)
        if a is not None:
            parts.append(a)
    return (np.concatenate(parts) if parts else None), facts


READERS = {
    "tifffile": (read_tifffile, {".tif", ".tiff"}),
    "imageio": (read_imageio, None),
    "pydicom": (read_pydicom, {".dcm"}),
    "pyometiff": (read_pyometiff, {".tif"}),
    "ome_types": (read_ome_types, {".tif", ".ome"}),
    "bioio": (read_bioio, None),
}


# ------------------------------------------------------------------- reports

def installed():
    """name -> (version, on-disk bytes) for whatever is importable here."""
    out = {}
    for name in CANDIDATES:
        for probe in (name, name.replace("_", "-")):
            try:
                dist = md.distribution(probe)
            except md.PackageNotFoundError:
                continue
            total = 0
            for f in dist.files or ():
                try:
                    total += (dist.locate_file(f)).stat().st_size
                except OSError:
                    pass
            out[name] = (dist.version, total)
            break
    return out


def report_chain(out):
    """The dispatch chain, counted from the artifacts Fiji actually installs."""
    print("\nTHE DISPATCH CHAIN -- Bio-Formats is third in line, not first",
          file=out)
    fiji = pathlib.Path(r"C:\Utility\Fiji.app")
    if not fiji.exists():
        print("  no Fiji install at C:/Utility/Fiji.app -- skipped", file=out)
        return
    import zipfile
    reg = None
    for jar in (fiji / "jars" / "bio-formats").glob("formats-api-*.jar"):
        z = zipfile.ZipFile(jar)
        reg = z.read("loci/formats/readers.txt").decode("utf-8")
    if reg:
        rows = [ln for ln in reg.splitlines()
                if ln.strip() and not ln.startswith("#")]
        ext = sum(1 for ln in rows if "type=external" in ln)
        print(f"  3. Bio-Formats readers.txt      {len(rows):4d} readers"
              f"   ({ext} declared external)", file=out)
    heft = fiji / "plugins" / "IO_-4.2.1.jar"
    if heft.exists():
        z = zipfile.ZipFile(heft)
        blob = z.read("HandleExtraFileTypes.class")
        # Count the dotted plugin names it dispatches to. Crude but exact
        # enough: they are the only dotted identifiers in the constant pool.
        import re
        names = set(re.findall(rb"[a-z][\w.]*\.[A-Z]\w+", blob))
        print(f"  2. HandleExtraFileTypes         {len(names):4d} delegate "
              f"classes in {heft.name}", file=out)
    print("  1. ij.io.Opener.getFileType       19 own types "
          "(Opener.java:30-34, 1.54p)", file=out)
    print("  4. SciJava IOService              last resort, "
          "after Bio-Formats declines", file=out)


def classify(reg):
    """verdict -> reader classes, for the registry given.

    A reader COVERAGE does not name falls in `none`. That default is the whole
    safety property: it means a Bio-Formats upgrade adding readers moves the
    percentage *down* rather than leaving it flattering and stale.
    """
    buckets = {}
    for cls in reg:
        _pkg, verdict = COVERAGE.get(cls, (None, "none"))
        buckets.setdefault(verdict, []).append(cls)
    return buckets


def report_coverage(out):
    """Join COVERAGE against the installed registry -- nothing silently absorbed."""
    print("\nCOVERAGE OF BIO-FORMATS' REGISTRY -- per reader, not averaged",
          file=out)
    reg = _registry()
    if reg is None:
        print("  no Bio-Formats jar found -- skipped", file=out)
        return
    buckets = classify(reg)
    total = len(reg)
    for verdict, label in (("full", "pixels + metadata"),
                           ("pixels", "pixels, metadata partial"),
                           ("metadata", "metadata only"),
                           ("none", "no pure-Python path found")):
        n = len(buckets.get(verdict, ()))
        print(f"  {verdict:9s} {n:4d} / {total}  {100 * n / total:5.1f}%  "
              f"{label}", file=out)
    unclassified = [c for c in COVERAGE if c not in reg]
    if unclassified:
        print(f"\n  in COVERAGE but not in this registry ({len(unclassified)}): "
              f"{' '.join(sorted(unclassified))}", file=out)
    print(f"\n  measured against a generated specimen: "
          f"{len(REPORT_COVERAGE & set(reg))} of {total} "
          f"-- Bio-Formats writes 15 formats, so the rest are source readings",
          file=out)
    named = sorted({p for p, _ in COVERAGE.values()})
    print(f"  packages the covered rows name ({len(named)}): "
          f"{', '.join(named)}", file=out)
    if buckets.get("none"):
        print(f"\n  the {len(buckets['none'])} with no path, "
              f"which is what a slice has to miss to matter:", file=out)
        line = ""
        for c in sorted(buckets["none"]):
            short = c.removesuffix("Reader")
            if len(line) + len(short) > 72:
                print(f"    {line}", file=out)
                line = ""
            line += short + " "
        if line:
            print(f"    {line}", file=out)


def _registry():
    """Reader class names from the installed Bio-Formats, in registry order."""
    import zipfile
    for jar in pathlib.Path(
            r"C:\Utility\Fiji.app\jars\bio-formats").glob("formats-api-*.jar"):
        txt = zipfile.ZipFile(jar).read("loci/formats/readers.txt").decode()
        return [ln.split("#")[0].strip().split("[")[0].rsplit(".", 1)[-1]
                for ln in txt.splitlines()
                if ln.strip() and not ln.startswith("#")]
    return None


def report_readback(ref, out):
    print("\nBIO-FORMATS' OWN READ-BACK -- read this before any Python row",
          file=out)
    tsv = ref / "bf-readback.tsv"
    if not tsv.exists():
        print(f"  {tsv} absent -- run tools/bf_reference.js", file=out)
        return
    with open(tsv, encoding="utf-8") as _fh:
        rows = [ln.rstrip("\n").split("\t") for ln in _fh][1:]
    # Planes are counted per *file*, summed over its series. Per row, a
    # two-series file's first row looks like half the specimen and reads as a
    # loss when nothing was lost.
    totals = {}
    for r in rows:
        if len(r) >= 13:
            totals[r[0]] = totals.get(r[0], 0) + int(r[11])
    print(f"  {'file':13s} {'s':>2s} {'z':>2s} {'c':>2s} {'t':>2s} "
          f"{'planes':>6s}  {'reader':22s} note", file=out)
    for r in rows:
        if len(r) < 13:
            print(f"  {r[0]:13s} ERROR {r[-1][:60]}", file=out)
            continue
        spec = SPECS[spec_of(r[0])]
        note = ""
        if totals[r[0]] < spec["shape"][0]:
            note = f"{spec['shape'][0] - totals[r[0]]} planes lost"
        if (int(r[4]), int(r[5]), int(r[6])) != (spec["z"], spec["c"], spec["t"]):
            note = (note + ", " if note else "") + "z/c/t not preserved"
        print(f"  {r[0]:13s} {r[1]:>2s} {r[4]:>2s} {r[5]:>2s} {r[6]:>2s} "
              f"{r[11]:>6s}  {r[12]:22s} {note}", file=out)


def report_readers(ref, have, out):
    print("\nWHAT EACH CANDIDATE MAKES OF THEM -- planes / content / order",
          file=out)
    files = sorted(p for p in ref.iterdir()
                   if p.suffix not in (".raw", ".xml", ".tsv"))
    src = {s: source(ref, s) for s in SPECS}
    print(f"  {'reader':11s} {'file':13s} {'planes':>7s} {'content':>8s} "
          f"{'order':>7s}  facts", file=out)
    for name, (fn, exts) in READERS.items():
        if name not in have:
            continue
        for f in files:
            if exts is not None and not (f.suffix in exts
                                         or (f.name.endswith(".ome.tif")
                                         and ".tif" in exts)):
                continue
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                try:
                    arr, facts = fn(f)
                except Exception as e:
                    msg = str(e).splitlines()[0] if str(e) else ""
                    print(f"  {name:11s} {f.name:13s} {'-':>7s} {'-':>8s} "
                          f"{'-':>7s}  {type(e).__name__}: {msg[:52]}", file=out)
                    continue
            v = ({"planes": "-", "content": "-", "order": "-"} if arr is None
                 else verdict(arr, spec_of(f.name), src[spec_of(f.name)]))
            extra = "  ".join(f"{k}={val}" for k, val in facts.items())
            print(f"  {name:11s} {f.name:13s} {v['planes']:>7s} "
                  f"{v['content']:>8s} {v['order']:>7s}  {extra[:76]}", file=out)


def dist_sizes():
    """canonical name -> on-disk bytes, for every distribution installed."""
    out = {}
    for d in md.distributions():
        name = (d.metadata["Name"] or "").lower().replace("_", "-")
        if not name:
            continue
        total = 0
        for f in d.files or ():
            try:
                total += d.locate_file(f).stat().st_size
            except OSError:
                pass
        out[name] = total
    return out


def requires(name, seen=None):
    """Transitive Requires-Dist closure, extras excluded."""
    seen = seen if seen is not None else set()
    canon = name.lower().replace("_", "-")
    if canon in seen:
        return seen
    seen.add(canon)
    try:
        reqs = md.distribution(canon).requires or []
    except md.PackageNotFoundError:
        return seen
    for r in reqs:
        if "extra ==" in r:            # an optional extra is not install weight
            continue
        dep = r.split(";")[0].strip()
        for sep in ("[", "(", "<", ">", "=", "!", "~", " "):
            dep = dep.split(sep)[0]
        if dep:
            requires(dep, seen)
    return seen


def report_weight(have, out):
    print("\nWEIGHT AND THE JVM -- on disk in this interpreter", file=out)
    sizes = dist_sizes()
    bridges = sorted(set(sizes) & JVM_BRIDGES)
    # numpy is in every closure and PyFiji already depends on it, so a raw
    # closure total says "44 MB" about a 1.2 MB reader. The marginal figure --
    # closure minus what PyFiji ships anyway -- is the one a packaging decision
    # turns on.
    baseline = requires("numpy") | {"pillow"}
    base_mb = sum(sizes.get(c, 0) for c in baseline) / 1e6
    print(f"  baseline already in PyFiji: {' '.join(sorted(baseline))} "
          f"= {base_mb:.1f} MB, excluded from 'marginal'", file=out)
    print(f"\n  {'candidate':20s} {'version':14s} {'itself':>9s} "
          f"{'marginal':>9s} {'deps':>5s}  biggest added dep", file=out)
    rows = []
    for name, (ver, size) in have.items():
        closure = requires(name)
        added = closure - baseline
        marginal = sum(sizes.get(c, 0) for c in added)
        worst = max(added, key=lambda c: sizes.get(c, 0), default=None)
        jvm = sorted(closure & JVM_BRIDGES)
        rows.append((marginal, name, ver, size, len(added) - 1,
                     worst, sizes.get(worst, 0), jvm))
    for marginal, name, ver, size, ndeps, worst, wsize, jvm in sorted(
            rows, reverse=True, key=lambda r: r[0]):
        tag = f"{worst} {wsize / 1e6:.1f} MB" if worst and worst != name else "-"
        if jvm:
            tag += f"   JVM: {','.join(jvm)}"
        print(f"  {name:20s} {ver:14s} {size / 1e6:6.1f} MB "
              f"{marginal / 1e6:6.1f} MB {ndeps:>5d}  {tag}", file=out)
    absent = [c for c in CANDIDATES if c not in have]
    print(f"\n  JVM bridge anywhere in this interpreter: {bridges or 'none'}"
          f"   <- the map's hard constraint", file=out)
    if absent:
        print(f"  not installed here ({len(absent)}): {' '.join(absent)}",
              file=out)
        # Deliberately not a PyFiji dependency: these are candidates under
        # survey, and #5 chose none of them. Install into a throwaway
        # environment, never the repo's -- `bioio_bioformats` especially, which
        # downloads a JRE on its first read.
        pip = " ".join(a.replace("_", "-") for a in absent
                       if a not in ("aicsimageio", "bioio_bioformats"))
        print(f"\n  to reproduce the rows above:\n"
              f"    uv venv /tmp/rv && uv pip install --python /tmp/rv "
              f"{pip}", file=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", type=pathlib.Path, default=DEFAULT_REF,
                    help="reference directory tools/bf_reference.js wrote")
    args = ap.parse_args(argv)
    out = sys.stdout
    have = installed()
    report_chain(out)
    report_coverage(out)
    if not args.dir.exists():
        print(f"\nno reference at {args.dir} -- run tools/bf_reference.js first",
              file=out)
    else:
        report_readback(args.dir, out)
        report_readers(args.dir, have, out)
    report_weight(have, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
