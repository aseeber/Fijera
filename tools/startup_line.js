// Fiji's assembled startup status line, built by ij1's own expression.
//
// For https://github.com/aseeber/PyFiji/issues/15. fiji-vs-imagej1.md records that
// this line "was not captured", because `--run` replaces the label with
// "Running command: ..." before any script can read it, and offers a reconstruction
// from measured substitutions instead. The reconstruction used the wrong accessor:
// ImageJ.java:247 counts plugins, not commands, which is why stock ij1's line said
// 414 where its command table held 416.
//
// So rather than read the label (gone) or reconstruct in prose (wrong once already),
// evaluate ij1's own two expressions -- ImageJ.version() at :416-417 and the
// concatenation at :242-247 -- in Fiji's JVM against Fiji's own Menus.
//
// Two traps, both paid for once. `Menus.getPluginCount()` and `getMacroCount()` are
// **instance** methods (Menus.java:1223,1227) over `private static int nPlugins,
// nMacros` (:65), so a static call throws -- and a throw before `w.close()` loses
// every row, because a FileWriter only flushes on close. Hence reflection for the
// counts, a guard round every read, and a flush after every row: a five-minute
// launch that writes 0 bytes is the worst possible outcome of a measurement.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/startup_line.js
var IJ     = Java.type("ij.IJ");
var Menus  = Java.type("ij.Menus");
var ImageJ = Java.type("ij.ImageJ");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File   = Java.type("java.io.File");
var Runtime = Java.type("java.lang.Runtime");

var OUT = "F:/PyFiji/build/searchbar";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/startup-line.tsv"), "UTF-8");
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
    w.flush();
}
function priv(cls, name) {
    try {
        var f = cls.class.getDeclaredField(name);
        f.setAccessible(true);
        var v = f.get(null);
        return v === null ? "null" : String(v);
    } catch (e) { return "ERR:" + e; }
}
function safe(fn) {
    try { return String(fn()); } catch (e) { return "ERR:" + e; }
}

row("ImageJ.VERSION", priv(ImageJ, "VERSION"));
row("ImageJ.BUILD", priv(ImageJ, "BUILD"));
row("IJ.getVersion()", safe(function () { return IJ.getVersion(); }));
row("java.version", java.lang.System.getProperty("java.version"));
row("IJ.is64Bit()", safe(function () { return IJ.is64Bit(); }));

// The two counts the line shows. Instance methods over private statics, so the
// statics are the readable end -- the same shape as TiffDecoder.dInfo.
var nPlugins = priv(Menus, "nPlugins");
var nMacros  = priv(Menus, "nMacros");
row("Menus.nPlugins", nPlugins);
row("Menus.nMacros", nMacros);
row("Menus.getCommands().size()", safe(function () { return Menus.getCommands().size(); }));
row("static getPluginCount() reachable?",
    safe(function () { return Menus.getPluginCount(); }));

// ImageJ.version() itself, called rather than reassembled. It is private
// (ImageJ.java:416), and it builds from VERSION+BUILD -- NOT from IJ.getVersion().
// Those differ here: VERSION reads 1.54p while IJ.getVersion() reads 2.14.0/1.54p,
// so substituting the latter would be a guess about whether Fiji patches version(),
// which is exactly the reconstruction error this script exists to stop repeating.
var version = "ERR: not called";
try {
    var m = ImageJ.class.getDeclaredMethod("version");
    m.setAccessible(true);
    version = String(m.invoke(IJ.getInstance()));
} catch (e) {
    version = "ERR:" + e;
}
row("ImageJ.version() [reflected]", version);
var reassembled = "ImageJ " + IJ.getVersion() + "; " + "Java "
                + java.lang.System.getProperty("java.version")
                + (IJ.is64Bit() ? " [64-bit]; " : " [32-bit]; ");
row("reassembled via IJ.getVersion()", reassembled);
row("version() == reassembled?", version === reassembled);

var str = Number(nMacros) === 1 ? " macro" : " macros";
row("");
row("startup.line", version + nPlugins + " commands; " + nMacros + str);

// The click readout, ImageJ.java:407 -- version() + IJ.freeMemory().
row("click.readout", version + safe(function () { return IJ.freeMemory(); }));
row("IJ.freeMemory()", safe(function () { return IJ.freeMemory(); }));

w.close();
IJ.log("startup_line.js done");
Runtime.getRuntime().halt(0);
