// Generate reference image files with the Bio-Formats Fiji itself installs.
//
// Run:
//   java -cp "C:/Utility/Fiji.app/jars/*;C:/Utility/Fiji.app/jars/bio-formats/*" \
//        jdk.nashorn.tools.Shell tools/bf_reference.js [outdir]
//
// `jjs` cannot be used here even though it is the same engine: its `-cp` rejects
// a wildcard, and the classpath is two directories of jars. `java` with
// `jdk.nashorn.tools.Shell` is the same Nashorn with a classpath that works.
// Fiji's bundled JRE has both; see the map's Notes for why the JRE and not a JDK.
//
// WHAT THIS IS EVIDENCE OF, AND WHAT IT IS NOT
// -------------------------------------------
// The file under test is written by the very library PyFiji has to do without,
// in the version the team's Fiji bundles (Bio-Formats 7.0.0 under Fiji 2.14.0),
// from `FakeReader` so the pixels are deterministic and no sample file has to be
// found or shipped. So "tifffile reads this" means it read something Bio-Formats
// wrote, not something that merely resembles it.
//
// It is *not* evidence about the ~150 formats Bio-Formats only reads. Bio-Formats
// writes fifteen (`loci/formats/writers.txt`), so a generated specimen exists for
// nine of them and for nothing else. `docs/wayfinder/pure-python-readers.md`
// marks which of its rows rest on this and which rest on a source reading.
//
// TWO OUTPUTS, BECAUSE THEY ANSWER DIFFERENT QUESTIONS
// ---------------------------------------------------
// `<spec>-planes.raw` is the pixels straight out of FakeReader, before any
// writer touched them -- the ground truth every candidate is compared against.
// `bf-readback.tsv` is what Bio-Formats makes of each file it just wrote. Without
// the second, a lossy or lossy-ish *writer* reads as a broken Python *reader*:
// three of the nine formats here lose something in Bio-Formats' own round trip,
// and one of those losses would otherwise have been filed against Python.

var ImageReader = Java.type("loci.formats.ImageReader");
var ImageWriter = Java.type("loci.formats.ImageWriter");
var FormatTools = Java.type("loci.formats.FormatTools");
var ServiceFactory = Java.type("loci.common.services.ServiceFactory");
var OMEXMLService = Java.type("loci.formats.services.OMEXMLService");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");

var OUT = (typeof $ARG !== "undefined" && $ARG.length > 0) ? $ARG[0]
    : "build/bf-reference";
new File(OUT).mkdirs();

// One specimen exercising every axis the coverage table has a column for: two
// series, three channels, five z, two timepoints, 16-bit, and a physical pixel
// size so spatial calibration has something to survive.
var SPEC = "ref&sizeX=64&sizeY=48&sizeZ=5&sizeC=3&sizeT=2&pixelType=uint16" +
    "&series=2&physicalSizeX=0.325&physicalSizeY=0.325&physicalSizeZ=1.5.fake";

// DicomWriter refuses multiple timepoints and AVIWriter and JPEGWriter refuse
// anything but 8-bit, so DICOM and AVI -- both formats ij1 reads *natively*, and
// so both load-bearing -- need their own specimen rather than being written down
// as gaps in Bio-Formats.
var SPEC8 = "ref8&sizeX=64&sizeY=48&sizeZ=5&sizeC=1&sizeT=1&pixelType=uint8" +
    "&physicalSizeX=0.325&physicalSizeY=0.325&physicalSizeZ=1.5.fake";

var JOBS = [
    {spec: SPEC, prefix: "ref", targets: ["ome.tif", "tif", "ics", "png", "ome"]},
    {spec: SPEC8, prefix: "ref8", targets: ["dcm", "avi", "jpg", "tif", "ics"]}
];

var factory = new ServiceFactory();
var service = factory.getInstance(OMEXMLService.class);

function md5(bytes) {
    var d = MessageDigest.getInstance("MD5").digest(bytes);
    var s = "";
    for (var i = 0; i < d.length; i++)
        s += (((d[i] & 255) < 16) ? "0" : "") +
            java.lang.Integer.toHexString(d[i] & 255);
    return s;
}

function describe(r) {
    var out = [];
    for (var s = 0; s < r.getSeriesCount(); s++) {
        r.setSeries(s);
        out.push("s" + s + " " + r.getSizeX() + "x" + r.getSizeY() +
            " z" + r.getSizeZ() + " c" + r.getSizeC() + " t" + r.getSizeT() +
            " " + FormatTools.getPixelTypeString(r.getPixelType()) +
            " planes=" + r.getImageCount());
    }
    return out.join(" | ");
}

// ---- write
for (var j = 0; j < JOBS.length; j++) {
    var job = JOBS[j];
    print("SPEC " + job.spec);
    for (var i = 0; i < job.targets.length; i++) {
        var ext = job.targets[i];
        var path = OUT + "/" + job.prefix + "." + ext;
        var reader = new ImageReader();
        var meta = service.createOMEXMLMetadata();
        reader.setMetadataStore(meta);
        reader.setId(job.spec);
        if (i === 0) print("  SOURCE " + describe(reader));
        var writer = new ImageWriter();
        try {
            writer.setMetadataRetrieve(meta);
            new File(path).delete();
            writer.setId(path);
            var written = 0;
            for (var s = 0; s < reader.getSeriesCount(); s++) {
                reader.setSeries(s);
                // A single-series format throws here rather than on setId, so
                // the series loop is what discovers the limit.
                try { writer.setSeries(s); } catch (e) { break; }
                for (var p = 0; p < reader.getImageCount(); p++) {
                    writer.saveBytes(p, reader.openBytes(p));
                    written++;
                }
            }
            writer.close();
            print("  OK   " + ext + "  " + new File(path).length() +
                " bytes, " + written + " planes");
        } catch (e) {
            // Leave nothing behind: a half-written file from a failed writer
            // reads back as a corrupt format rather than as an absent one.
            try { writer.close(); } catch (e2) {}
            new File(path).delete();
            print("  FAIL " + ext + "  " + e);
        }
        reader.close();
    }
}

// ---- the source pixels, every series concatenated in Bio-Formats' own order
for (var j = 0; j < JOBS.length; j++) {
    var r = new ImageReader();
    r.setId(JOBS[j].spec);
    var os = new FileOutputStream(OUT + "/" + JOBS[j].prefix + "-planes.raw");
    var n = 0;
    for (var s = 0; s < r.getSeriesCount(); s++) {
        r.setSeries(s);
        for (var p = 0; p < r.getImageCount(); p++) { os.write(r.openBytes(p)); n++; }
    }
    os.close();
    print("PLANES " + JOBS[j].prefix + "  " + n);
    r.close();
}

// ---- and the OME-XML Bio-Formats derived, so metadata has a target too
var r = new ImageReader();
var meta = service.createOMEXMLMetadata();
r.setMetadataStore(meta);
r.setId(SPEC);
var fw = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/ref-omexml.xml"), "UTF-8");
fw.write(service.getOMEXML(meta));
fw.close();
r.close();

// ---- read back
var lines = ["file\tseries\tsizeX\tsizeY\tsizeZ\tsizeC\tsizeT\tpixelType\trgb" +
    "\tinterleaved\tlittle\tplanes\treader\tplaneMD5"];
var files = new File(OUT).listFiles();
for (var i = 0; i < files.length; i++) {
    var f = files[i], n = f.getName();
    if (n.indexOf("planes.raw") >= 0 || n.indexOf("omexml") >= 0 ||
        n.indexOf(".tsv") >= 0) continue;
    var rr = new ImageReader();
    try {
        rr.setId(f.getAbsolutePath());
        var which = rr.getReader().getClass().getSimpleName();
        for (var s = 0; s < rr.getSeriesCount(); s++) {
            rr.setSeries(s);
            var ds = [];
            for (var p = 0; p < rr.getImageCount(); p++) ds.push(md5(rr.openBytes(p)));
            lines.push([n, s, rr.getSizeX(), rr.getSizeY(), rr.getSizeZ(),
                rr.getSizeC(), rr.getSizeT(),
                FormatTools.getPixelTypeString(rr.getPixelType()),
                rr.isRGB(), rr.isInterleaved(), rr.isLittleEndian(),
                rr.getImageCount(), which, ds.join(",")].join("\t"));
        }
        print("READBACK " + n + "  " + which + "  series=" + rr.getSeriesCount());
    } catch (e) {
        lines.push([n, "ERROR", e].join("\t"));
        print("READBACK " + n + "  FAILED " + e);
    }
    try { rr.close(); } catch (e2) {}
}
var tw = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/bf-readback.tsv"), "UTF-8");
tw.write(lines.join("\n") + "\n");
tw.close();
print("\nbf-readback.tsv  " + (lines.length - 1) + " rows in " + OUT);
