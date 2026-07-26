// Java2D's own glyph pixels at ij1's text sizes, in both modes ij1 uses.
//
// Writes docs/wayfinder/text-java2d-<mode>-<size>.png, the reference
// tools/text_diff.py compares against. Run from the repo root with the `jjs`
// in Fiji's bundled JRE -- NOT a Fiji launch, so nothing can touch IJ_Prefs.txt:
//
//   C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe \
//       tools/java_text_ref.js
//
// jjs ships in the JRE as well as the JDK, which is what makes this possible --
// the bundled Java is a JRE, so there is no javac and no way to compile a probe.
//
// WHAT THIS IS A REFERENCE FOR, AND WHAT IT IS NOT
// -----------------------------------------------
// It pins Java2D's *glyph rasterisation and advance widths* at ij1's sizes, with
// the same logical family ij1 asks for and the two hints ij1 actually sets. That
// is what PyFiji has to reproduce wherever it draws text itself.
//
// It is NOT a picture of any widget: it says nothing about where a widget puts
// its baseline, and nothing at all about the menu bar, which is a native
// java.awt.MenuBar measured and drawn by Windows rather than by Java2D.
//
// The two modes are both real. Java2.setAntialiasedText(g, true) sets
// VALUE_TEXT_ANTIALIAS_LCD_HRGB (Java2.java:26), and twenty files call it; only
// five sites ask for the greyscale VALUE_TEXT_ANTIALIAS_ON, Toolbar.java:294
// among them. So `lcd` is ij1's common case and `grey` is the exception.
var BufferedImage = Java.type('java.awt.image.BufferedImage');
var Color = Java.type('java.awt.Color');
var Font = Java.type('java.awt.Font');
var RH = Java.type('java.awt.RenderingHints');
var ImageIO = Java.type('javax.imageio.ImageIO');
var File = Java.type('java.io.File');

// Strings ij1 actually draws, at the sizes it draws them.
//   12  ImageWindow.drawInfo's subtitle          (ImageWindow.java:299-302)
//   13  the status line                          (ImageJ.java:179)
//   15  the menu bar's eight top-level labels    (Menus.java:1674)
//   19  the toolbar's More Tools ">>"            (Toolbar.java icons[22])
var SAMPLES = [[12, "512x512 pixels; 8-bit; 256K"],
               [13, "ImageJ 1.54p; Java 1.8.0_322"],
               [15, "File Edit Image Process Analyze Plugins Window Help"],
               [19, ">>"]];
var W = 400, H = 30, PEN_X = 10, BASELINE = 20;
var BG = new Color(237, 237, 237);   // ImageJ.backgroundColor

function render(size, text, mode) {
    var img = new BufferedImage(W, H, BufferedImage.TYPE_INT_RGB);
    var g = img.createGraphics();
    g.setColor(BG);
    g.fillRect(0, 0, W, H);
    g.setRenderingHint(RH.KEY_TEXT_ANTIALIASING,
        mode === 'grey' ? RH.VALUE_TEXT_ANTIALIAS_ON
                        : RH.VALUE_TEXT_ANTIALIAS_LCD_HRGB);
    var f = new Font("SansSerif", Font.PLAIN, size);
    g.setFont(f);
    g.setColor(Color.black);
    g.drawString(text, PEN_X, BASELINE);
    var fm = g.getFontMetrics(f);
    var adv = fm.stringWidth(text);
    g.dispose();
    ImageIO.write(img, "png",
        new File("docs/wayfinder/text-java2d-" + mode + "-" + size + ".png"));
    print("  " + mode + " " + size + "px  advance=" + adv +
          " ascent=" + fm.getAscent() + " descent=" + fm.getDescent());
}

// THE STATUS LABEL (#18)
// ----------------------
// The one reference here that is a *widget* rather than a pen stroke, and the only
// place the current application lays text out from FontMetrics instead of from a
// transcribed constant: ij1's status line is a JLabel (ImageJ.java:113,177), so
// Swing centres it with the composite metrics described in pyfiji.ij1.fonts.
//
// A JLabel is lightweight, so paint() needs no peer and no window -- the same move
// that got the toolbar reference, and immune to the always-on-top capture problem.
// The bounds are Fiji's own measured ones (fiji_status_bar.LABEL_H is 18); the width
// is cropped to 300 because Fiji's 870 px label is mostly empty.
//
// No antialiasing hint is set, deliberately: BasicLabelUI draws through
// SwingUtilities2, which honours the desktop's own hints, and that is exactly what
// Fiji's status line does. So this asset pins *placement*, and its shading is the
// desktop's rather than a mode ij1 chose.
function label(size, box_h, path) {
    var JLabel = Java.type('javax.swing.JLabel');
    var SwingConstants = Java.type('javax.swing.SwingConstants');
    var LW = 300;
    var img = new BufferedImage(LW, box_h, BufferedImage.TYPE_INT_RGB);
    var g = img.createGraphics();
    g.setColor(BG);
    g.fillRect(0, 0, LW, box_h);
    var l = new JLabel("ImageJ 1.54p; Java 1.8.0_322");
    l.setFont(new Font("SansSerif", Font.PLAIN, size));
    l.setForeground(Color.black);
    l.setHorizontalAlignment(SwingConstants.LEFT);
    l.setVerticalAlignment(SwingConstants.CENTER);
    l.setSize(LW, box_h);
    l.paint(g);
    var fm = g.getFontMetrics(l.getFont());
    g.dispose();
    ImageIO.write(img, "png", new File(path));
    print("  JLabel " + size + "px in " + box_h + "px box -> " + LW + "x" + box_h +
          "   FontMetrics " + fm.getAscent() + "/" + fm.getDescent() + "/" +
          fm.getLeading() + "/" + fm.getHeight() +
          "   baseline " + (box_h / 2 - fm.getHeight() / 2 + fm.getAscent()));
}

print("Java2D text reference, " + PEN_X + "," + BASELINE + " on " + W + "x" + H +
      " of " + BG);
for (var i = 0; i < SAMPLES.length; i++) {
    render(SAMPLES[i][0], SAMPLES[i][1], 'grey');
    render(SAMPLES[i][0], SAMPLES[i][1], 'lcd');
}
print("Swing's own status label");
label(13, 18, "docs/wayfinder/statuslabel-swing-300x18.png");
