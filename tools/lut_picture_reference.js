// `Image > Color > Show LUT`'s whole 326x188 picture, drawn by Java2D with no Fiji
// running -- `LutViewer.run:23-119` statement for statement, with one substitution that is
// named below.
//
// Run:
//   .venv/Scripts/python.exe tools/glyph_grey_survey.py --measure-lut
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/lut_picture_reference.js
//
// The middle line is what the flag runs, spelled out here because `tools/fiji_locks.py`
// reads this header to decide which lock the instrument needs. Neither lock: a bare JVM
// with one jar on the classpath, no Fiji, no window, no pointer.
//
// Writes `docs/wayfinder/lut-viewer-picture.png` and
// `docs/wayfinder/lut-viewer-picture.tsv`. Findings in `docs/wayfinder/drawstring-rows.md`
// ([#629](https://github.com/aseeber/PyFiji/issues/629)).
//
// WHY THIS EXISTS WHEN THE ROW ALREADY HAS A COMMITTED CELL
// =========================================================
// `command-effects.tsv:173` carries `img.px=2c623b95`, one digest over 61,288 pixels, and
// a digest is the worst possible debugging oracle: it says *not this* and nothing else.
// This reference is the same picture as an image, so a port that misses can be told WHICH
// pixels it misses and whether they are a glyph, a line or the one column `:53` never
// paints. It is also independent of the cell -- different JVM run, different instrument --
// so the two agreeing is evidence and not bookkeeping.
//
// THE ONE SUBSTITUTION, AND WHAT IT COSTS
// =======================================
// `:48` is `IJ.getInstance().createImage(imageWidth, imageHeight)`, and `IJ.getInstance()`
// is null without a Fiji. A `BufferedImage` of `TYPE_INT_RGB` stands in: opaque, like the
// `Win32GraphicsConfig.createAcceleratedImage` offscreen ij1 gets, and zero-filled, which
// is what `ij1/lut_viewer.CREATED_IMAGE_PIXEL` reads off the JDK rather than measures. So
// this reference **shares that reading** and cannot grade it. What grades it is the
// committed cell: `:53`'s `fillRect(-1, 0, 326, 188)` leaves column 325 unpainted, so those
// 188 pixels are inside `img.px` and a wrong initial raster shows up there.
//
// The LUT is the 256-entry grayscale ramp, built explicitly rather than taken off a
// processor's default, so the asset says which table it drew rather than inheriting one.
// `command-effects.tsv:173` records `img.lut=256:f3a25aa9` on both specimens and
// `tests/test_lut_viewer.py` is where that ramp and this one are joined.
//
// NASHORN, ES5.1 -- `new Color(v,v,v)` resolves to the float constructor unless every
// component is coerced with `| 0`, and `drawString`'s third argument is a Double unless the
// signature is named in brackets. Both cost a run in `tools/glyph_pixels_reference.js`.
var System = Java.type("java.lang.System");
var Font = Java.type("java.awt.Font");
var Color = Java.type("java.awt.Color");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var RenderingHints = Java.type("java.awt.RenderingHints");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var LookUpTable = Java.type("ij.LookUpTable");
var ImageIO = Java.type("javax.imageio.ImageIO");
var File = Java.type("java.io.File");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var PNG = REPO + "/docs/wayfinder/lut-viewer-picture.png";
var TSV = REPO + "/docs/wayfinder/lut-viewer-picture.tsv";

function step(msg) { System.out.println("[lut-picture] " + msg); }

// The 256-entry grayscale ramp `ij.process.ByteProcessor` defaults to.
var ramp = Java.to((function () {
    var a = [];
    for (var i = 0; i < 256; i++) a.push(i);
    return a;
})(), "byte[]");
var cm = new IndexColorModel(8, 256, ramp, ramp, ramp);
var lut = new LookUpTable(cm);

var guiScale = 1;                                           // Prefs.getGuiScale(), :15
var xMargin = (35 * guiScale) | 0;                          // :28
var yMargin = (20 * guiScale) | 0;                          // :29
var width = (256 * guiScale) | 0;                           // :30
var height = (128 * guiScale) | 0;                          // :31
var barHeight = (12 * guiScale) | 0;                        // :34

var mapSize = lut.getMapSize();                             // :40
var reds = lut.getReds(), greens = lut.getGreens(), blues = lut.getBlues();  // :41-43
var isGray = lut.isGrayscale();                             // :44

var imageWidth = width + 2 * xMargin;                       // :46
var imageHeight = height + 3 * yMargin;                     // :47

function scaledX(x) {                                       // :125-127
    return xMargin + Math.round(0.5 + (x + 0.5) * width * (1.0 / mapSize));
}

// `:48`, AND THE ONE STATEMENT THAT CANNOT BE SPELLED WITHOUT A FIJI.
// `IJ.getInstance().createImage(w, h)` is `Component.createImage`, which on Windows is
// `WComponentPeer.createImage` -> `Win32GraphicsConfig.createAcceleratedImage(target, w, h)`
// -> `new sun.awt.image.OffScreenImage(target, model, raster, premultiplied)`. **That
// constructor ends in `initBackground()`, which fills the raster with the COMPONENT'S
// BACKGROUND COLOUR** -- so `:48` does not hand back a zero-filled surface, and `:53`'s
// `fillRect(-1, 0, imageWidth, imageHeight)` leaving column `imageWidth-1` unpainted leaves
// 188 pixels of it showing.
//
// The component is `IJ.getInstance()`, the `ij.ImageJ` frame, and **its background is a
// public static of that class**: `ij.ImageJ.backgroundColor`. So the one statement that
// needs a running Fiji needs only a field read, and no window, peer, pointer or lock.
// `frameBackground` is that field; `offscreenProbe` drives
// `Win32GraphicsConfig.createAcceleratedImage` with a bare unrealised `Frame` to show the
// surface class and the other half of the rule -- an unrealised component's background is
// `null`, `initBackground` skips the fill, and the raster then reads back as whatever the
// allocation left. Both go into the TSV, because the substitution is the one thing in this
// reference a reader has to check rather than take.
var IJClass = Java.type("ij.ImageJ");
var bgColor = IJClass.backgroundColor;
var frameBackground = "" + bgColor;
var offscreenProbe = "-";
try {
    var ge = Java.type("java.awt.GraphicsEnvironment").getLocalGraphicsEnvironment();
    var gcfg = ge.getDefaultScreenDevice().getDefaultConfiguration();
    var probe = new (Java.type("java.awt.Frame"))();
    var method = gcfg.getClass().getMethod(
        "createAcceleratedImage", Java.type("java.awt.Component").class,
        java.lang.Integer.TYPE, java.lang.Integer.TYPE);
    var offscreen = method.invoke(gcfg, probe, 4, 4);
    offscreenProbe = offscreen.getClass().getName() + " background="
        + probe.getBackground() + " pixel=0x"
        + java.lang.Integer.toHexString(offscreen.getRGB(0, 0));
    probe.dispose();
} catch (e) {
    offscreenProbe = "" + e;
}

var img = new BufferedImage(imageWidth, imageHeight, BufferedImage.TYPE_INT_RGB);  // :48
var seed = img.createGraphics();
seed.setColor(bgColor);
seed.fillRect(0, 0, imageWidth, imageHeight);
seed.dispose();
var g = img.createGraphics();                               // :49
g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,    // :50
                   RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
g.setFont(new Font("SansSerif", Font.PLAIN, (12 * guiScale) | 0));                 // :51
g.setColor(Color.white);                                    // :52
g.fillRect(-1, 0, imageWidth, imageHeight);                 // :53
g.setColor(Color.black);                                    // :54
g.drawRect(xMargin, yMargin - 1, width + 1, height + 1);    // :55

g.setColor(isGray ? Color.black : Color.red);               // :57-60

var drawSteps = width > mapSize;                            // :62
var xShift = drawSteps ? 0.5 : 0.0;                         // :63

function channel(bytes) {
    var x1 = scaledX(-0.5);
    var y1 = yMargin + height - 1 - Math.round(((bytes[0] & 0xff) - 0.5) * guiScale / 2);
    for (var i = 0; i < mapSize; i++) {
        var x2 = scaledX(i + xShift);
        var y2 = yMargin + height - 1
                 - Math.round(((bytes[i] & 0xff) - 0.5) * guiScale / 2);
        if (drawSteps) {
            if (i > 0) g.drawLine(x1 | 0, y1 | 0, x1 | 0, y2 | 0);
            g.drawLine(x1 | 0, y2 | 0, x2 | 0, y2 | 0);
        } else if (i > 0) {
            g.drawLine(x1 | 0, y1 | 0, x2 | 0, y2 | 0);
        }
        x1 = x2;
        y1 = y2;
    }
}

channel(reds);                                              // :64-76
if (!isGray) {                                              // :78-108
    g.setColor(Color.green);
    channel(greens);
    g.setColor(Color.blue);
    channel(blues);
}

var x = xMargin;                                            // :110
var y = yMargin + height + Math.round(2 * guiScale);        // :111
lut.drawColorBar(g, x | 0, y | 0, width | 0, barHeight | 0);                       // :112

y += barHeight + ((15 * guiScale) | 0);                     // :114
g.setColor(Color.black);                                    // :115
g["drawString(java.lang.String,int,int)"]("0", (x - ((4 * guiScale) | 0)) | 0, y | 0);  // :116
g["drawString(java.lang.String,int,int)"]("" + (mapSize - 1),                      // :117
    (x + width - ((10 * guiScale) | 0)) | 0, y | 0);
g["drawString(java.lang.String,int,int)"]("255", ((7 * guiScale) | 0) | 0,         // :118
    (yMargin + ((4 * guiScale) | 0)) | 0);
g.dispose();                                                // :119

ImageIO.write(img, "png", new File(PNG));

// The digest `command-effects.tsv` records: a running SHA-256 over every pixel as four
// big-endian bytes of the int `ColorProcessor.getPixels()` hands back -- which carries the
// opaque alpha, because `new ImagePlus(String, Image)` grabs through a `PixelGrabber` into
// a `TYPE_INT_ARGB` int. `TYPE_INT_RGB.getRGB` already answers with 0xff on top.
var px = img.getRGB(0, 0, imageWidth, imageHeight, null, 0, imageWidth);
var md = MessageDigest.getInstance("SHA-256");
for (var i = 0; i < px.length; i++) {
    var v = px[i] | 0;
    md.update((v >> 24) & 0xff); md.update((v >> 16) & 0xff);
    md.update((v >> 8) & 0xff); md.update(v & 0xff);
}
var d = md.digest(), digest = "";
for (var j = 0; j < 4; j++) {
    var bv = d[j] & 0xff;
    digest += (bv < 16 ? "0" : "") + java.lang.Integer.toHexString(bv);
}

// What the unpainted column holds, read off the raster rather than asserted: `:53` is
// `fillRect(-1, 0, imageWidth, imageHeight)`, one pixel left of the origin, so column
// `imageWidth-1` keeps the surface's initial content.
var lastColumn = {};
for (var r = 0; r < imageHeight; r++)
    lastColumn[px[r * imageWidth + (imageWidth - 1)] & 0xffffffff] = true;

var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(TSV), "UTF-8"));
w.write("key\tvalue\n");
function row(k, v) { w.write(k + "\t" + v + "\n"); w.flush(); }
row("jar", "ij-1.54p.jar");
row("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
row("surface", "BufferedImage.TYPE_INT_RGB, seeded with ij.ImageJ.backgroundColor, which "
    + "is what OffScreenImage.initBackground fills createAcceleratedImage's raster with");
row("frameBackground", frameBackground);
row("offscreenProbe", offscreenProbe);
row("imageWidth", imageWidth);
row("imageHeight", imageHeight);
row("mapSize", mapSize);
row("isGrayscale", "" + isGray);
row("drawSteps", "" + drawSteps);
row("barHeight", barHeight);
row("textBaseline", y);
row("digest", digest);
row("lastColumn", Object.keys(lastColumn).join(","));
row("png", "docs/wayfinder/lut-viewer-picture.png");
w.close();

step("digest " + digest + ", " + imageWidth + "x" + imageHeight
     + ", last column " + Object.keys(lastColumn).join(","));
System.exit(0);
