// What `HDF5Factory.configure(...).writer()` actually writes, measured with the writer the
// reference used rather than read off h5py's documentation.
//
// Run (the JRE's own launcher, because jjs's `-cp` takes one path and this needs the whole
// jars directory — jhdf5 pulls in `base` and `commons-io` and extracts a native library):
//
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/java.exe" \
//       -cp "C:/Utility/Fiji.app/jars/*" jdk.nashorn.tools.Shell \
//       tools/hdf5_writer_reference.js -- <a throwaway directory>
//
// It writes **specimens**, not a table: five `.h5` files whose structure and digests
// `tools/hdf5_writer_survey.py` reads back with h5py, into
// `docs/wayfinder/hdf5-writer.tsv`. The split is deliberate — the port's file will be read
// with h5py, so reading the reference's file with h5py too makes the comparison
// instrument-for-instrument, and the committed artifact is a table rather than 66 KB of
// binary. See [#137](https://github.com/aseeber/PyFiji/issues/137).
//
// WHY THIS REFERENCE EXISTS AT ALL
// ===============================
// `smFRETAnalyzer.saveToHDF5File` (`:193-224`) is the plugin's only call into JHDF5 and the
// only one of the four outputs with **no committed copy in any form** — 66 KB of binary
// carrying its digest alone. Two things about it could not be settled by reading:
//
//   * **the container.** `writeString` on a 30-character string, `writeInt` on a value that
//     went through `.shortValue()`, `writeDoubleMatrix` and `writeFloatMatrix` — each of
//     those has a dtype, a rank, a storage layout and (for the strings) a padding rule and a
//     character set, and h5py's defaults are not all the same as JHDF5's. The `matrix` calls
//     come back **chunked**; h5py's `create_dataset(data=...)` is contiguous unless told.
//   * **whether `canonical_sha256` is even well-posed on this file.** `the-bar.md` §3's rule
//     replaces the run directory with `<run>`, which is **shorter than the path it
//     replaces** — and an `.h5` records its own object sizes and offsets. The three
//     `pathlen_*` specimens below are two runs of the same path length and one a character
//     longer, so the survey can measure whether the digest survives the difference.
//
// The specimens carry synthetic run directories (`C:/aaa/bbb`), so every digest this
// produces is reproducible on any machine with the install's jars and names nobody's home.
var HDF5Factory = Java.type("ch.systemsx.cisd.hdf5.HDF5Factory");
var File = Java.type("java.io.File");
var System = Java.type("java.lang.System");

var out = arguments.length > 0 ? String(arguments[0]) : null;
if (out === null) {
    System.err.println("usage: ... hdf5_writer_reference.js -- <a throwaway directory>");
    exit(2);
}
var dir = new File(out);
dir.mkdirs();

var DOUBLES = Java.type("double[][]");
var DOUBLE = Java.type("double[]");
var FLOATS = Java.type("float[][]");
var FLOAT = Java.type("float[]");

function doubleMatrix(rows) {
    var m = new DOUBLES(rows.length);
    for (var i = 0; i < rows.length; i++) {
        m[i] = new DOUBLE(rows[i].length);
        for (var j = 0; j < rows[i].length; j++) m[i][j] = rows[i][j];
    }
    return m;
}

function floatMatrix(rows) {
    var m = new FLOATS(rows.length);
    for (var i = 0; i < rows.length; i++) {
        m[i] = new FLOAT(rows[i].length);
        for (var j = 0; j < rows[i].length; j++) m[i][j] = rows[i][j];
    }
    return m;
}

// Three molecules over four frames, so every matrix here is 3x4 rather than square: a
// survey that read a matrix transposed could not report the right dims.
var SPOTS = [[10, 20, 3.5, 1.25], [30, 40, 4.5, 2.25], [50, 60, 5.5, 3.25]];
var MOLECULES = SPOTS.length, FRAMES = 4;
var SPOTS_FIELDS = "[x, y, snr, prominence]";      // `columnHeaders.toString()`, `:207`

function traces(sign) {
    var rows = [];
    for (var i = 0; i < MOLECULES; i++) {
        var row = [];
        for (var j = 0; j < FRAMES; j++) row.push(sign * (100 * (i + 1) + j));
        rows.push(row);
    }
    return floatMatrix(rows);
}

/**
 * `saveToHDF5File`'s seven writes, in the order it makes them.
 *
 * Seven, not six: `writeDoubleMatrix("spots", spots)` at `:208` sits between the metadata
 * and the traces and no document in this repository had listed it.
 */
function writeSpecimen(path, run, frames) {
    new File(path)["delete"]();
    var w = HDF5Factory.configure(path).writer();
    w.writeString("spot-json-file", run + "/hel1_spotf_finding.json");             // :198
    // `backgroundAverageNFrames` is an `Integer` and `:199` narrows it through
    // `.shortValue()` before widening it back for `writeInt` — so the dataset is int32 and the
    // value in it went through 16 bits on the way. The shift is that narrowing, written at the
    // site so a reader of this file meets it; the specimen **cannot exercise it**, because 30
    // survives 16 bits unchanged. What the conversion does to 40000 is asserted in the port's
    // own suite against its transcription, not measured here.
    w.writeInt("background-average-n-frames", (frames << 16) >> 16);               // :199
    w.writeString("spot-json-file-contents",                                      // :202
                  '{"root name": "' + run + '/hel1", "image name": "' + run + '/hel1.tif"}');
    w.writeString("spots-fields", SPOTS_FIELDS);                                  // :205
    w.writeDoubleMatrix("spots", doubleMatrix(SPOTS));                            // :206
    w.writeFloatMatrix("target-traces", traces(1));                               // :218
    w.writeFloatMatrix("source-traces", traces(-1));                              // :219
    w.close();                                                                    // :221
    return new File(path).length();
}

var rows = [];
function record(specimen, property, value) {
    rows.push(specimen + "\t" + property + "\t" + value);
}

// -- the structure specimen ---------------------------------------------------------------
var SPECIMEN_RUN = "C:/aaa/bbb";
record("specimen", "bytes", writeSpecimen(out + "/specimen.h5", SPECIMEN_RUN, 30));
record("specimen", "run", SPECIMEN_RUN);
record("specimen", "molecules", MOLECULES);
record("specimen", "frames", FRAMES);
record("specimen", "spots_fields", SPOTS_FIELDS);

// -- the container's own cost: one int32 and nothing else ----------------------------------
// If h5py cannot match *this*, no care taken over the seven datasets makes the bytes equal.
// Written twice, because "the two writers differ" and "this writer is not deterministic" are
// different findings and only a second copy separates them.
function writeMinimal(path) {
    new File(path)["delete"]();
    var w = HDF5Factory.configure(path).writer();
    w.writeInt("background-average-n-frames", 30);
    w.close();
    return new File(path).length();
}
record("minimal", "bytes", writeMinimal(out + "/minimal.h5"));
record("minimal_again", "bytes", writeMinimal(out + "/minimal_again.h5"));

// -- is `canonical_sha256` well-posed? -----------------------------------------------------
// `a` and `c` differ in the *content* of a same-length run directory; `b` is one character
// longer. Under a length-preserving rule all three canonicalise alike.
var LENGTHS = [["pathlen_a", "C:/aaa/bbb"], ["pathlen_c", "C:/aaa/ccc"],
               ["pathlen_b", "C:/aaa/bbbb"]];
for (var i = 0; i < LENGTHS.length; i++) {
    var name = LENGTHS[i][0], run = LENGTHS[i][1];
    record(name, "bytes", writeSpecimen(out + "/" + name + ".h5", run, 30));
    record(name, "run", run);
    record(name, "run_chars", run.length);
}

record("env", "jhdf5_jar", "jhdf5-19.04.1.jar");
record("env", "java_version", System.getProperty("java.version"));
print("specimen\tproperty\tvalue");
for (var k = 0; k < rows.length; k++) print(rows[k]);
