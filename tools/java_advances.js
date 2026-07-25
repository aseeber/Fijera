// Java2D's own advance widths for ij1's sample strings, at every em size 7-24.
//
//     jjs tools/java_advances.js > docs/wayfinder/java2d-advances.txt
//
// Run with the jjs in Fiji's bundled JRE, so the numbers come from the same JVM
// Fiji uses and no Fiji is launched:
//
//   C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe
//
// See docs/wayfinder/fiji-vs-imagej1.md §3 for why that works and what it cannot
// reach. Companion to tools/java_text_ref.js, which writes glyph *pixels*; this
// writes only the metric, because an advance width is an integer that either
// matches or does not, and that is what makes it assertable.
//
// WHAT THIS IS EVIDENCE ABOUT
//
// `FontMetrics.stringWidth` for a Java font at a pixel em. On Windows that is
// also what GDI's GetTextExtentPoint32 returns for the same face and em -- they
// were measured against each other and agree to the pixel -- so this single
// column is the target for both what ij1 *draws* with a Graphics and what Windows
// lays out for the native menu bar. That equivalence is the reason
// pyfiji.fiji_menubar can pin the menu bar's item widths at all.
//
// It says nothing about vertical metrics, which do NOT agree between Java2D, GDI
// and Qt -- see https://github.com/aseeber/PyFiji/issues/18.
var BI = Java.type('java.awt.image.BufferedImage');
var Font = Java.type('java.awt.Font');

// Must stay in step with SAMPLES in tools/hinting_sweep.py -- the file format is
// positional, so a reordering here silently mislabels every column there.
var SAMPLES = ['File', 'Edit', 'Image', 'Process', 'Analyze', 'Plugins', 'Window',
               'Help', '0123456789', '512x512 pixels; 8-bit; 256K',
               'ImageJ 1.54p; Java 1.8.0_322', '>>'];

var g = new BI(10, 10, BI.TYPE_INT_ARGB).createGraphics();
var out = [];
for (var size = 7; size <= 24; size++) {
    // 'SansSerif' is the family 45 ij1 sites ask for; ADR 0003 establishes that it
    // and the 'SanSerif' typo in Menus.java both resolve to Arial on Windows.
    g.setFont(new Font('SansSerif', Font.PLAIN, size));
    var fm = g.getFontMetrics();
    var row = [];
    for (var i = 0; i < SAMPLES.length; i++)
        row.push(fm.stringWidth(SAMPLES[i]));
    out.push(size + ':' + row.join(','));
}
g.dispose();
print(out.join(';'));
