// What ij1 1.54p's `OvalRoi.getMask()` actually rasterises, for every box this
// repo has a caller for -- and the one number that decides every boundary pixel.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/oval_mask_reference.js \
//        > docs/wayfinder/oval-mask.tsv
//
// `tests/test_oval_mask_reference.py` reads that file back. Findings in
// `docs/wayfinder/plugin-mechanisms.md` ([#96]).
//
// **This reference deliberately arrived before the module, and the module has landed.**
// #96 decided the rule below is worth building and filed it as an ordinary PyFiji ticket,
// because its first consumer is `plugin_filter_runner.mask_of` and not any plugin. That is
// [#121](https://github.com/aseeber/PyFiji/issues/121) and it is built:
// `src/pyfiji/ij1/oval_mask.py`. The test asserted the *rule* against these 153 boxes while
// it did not exist and asserts the module against them now, and **the reference did not
// move** -- which is the property this ordering exists to have. Do not re-run this to make
// a failing test pass; a disagreement means the module is wrong, not the file.
//
// THE FINDING THIS EXISTS TO PIN, AND WHY IT IS A REFERENCE AND NOT A COMMENT
// ==========================================================================
// [#78](https://github.com/aseeber/PyFiji/issues/78) recorded that smFRETanalyzer's
// `createSpotsNeighborhoodMask` decides a molecule's life on one pixel of a
// `fillOval`, and concluded that *"this one needs ij1's own algorithm, not a
// substitute"* because ij1's rasterisation and `skimage.draw.disk` *"will not agree
// at the boundary"*.
//
// **Measured, that is wrong, and the way it is wrong is the whole finding.** ij1's
// oval mask *is* the plain analytic ellipse predicate
//
//     (y - cy)^2 / (h/2)^2  +  (x - cx)^2 / (w/2)^2  <=  1
//
// with `cx = (w-1)/2` and `cy = (h-1)/2` -- byte-identical to it on **all 153 boxes
// below**, square and oblong alike, 0 pixels differing anywhere. That is the same
// predicate `skimage.draw.disk` and `skimage.draw.ellipse` implement.
//
// The half pixel is the whole risk. Put the centre at the geometric middle of the
// box, `w/2`, which is what [ADR 0007](../docs/adr/0007-image-data-model.md) §6's
// *"an integer coordinate is the top-left corner of that pixel"* invites, and the
// mask is wrong at **every one of the 21 square boxes**, by 1 to 29 pixels. On the
// plugin's own `2r+1` spot at r=3 that is 9 pixels, times 199 spots.
//
// So there is no algorithm to transcribe. There is **one convention**, it is off by
// a fixed half pixel if you get it wrong, and getting it wrong is silent. That is
// precisely the kind of fact that must live in a file a test reads, not in a
// sentence a reader is trusted to have absorbed -- which is why this sweep is
// committed rather than quoted.
//
// A REFERENCE THAT DOES NOT LAUNCH FIJI, FOR `find_maxima_reference.js`'s REASON
// =============================================================================
// `OvalRoi.getMask` reaches nothing outside `ij.gui`/`ij.process`: it allocates a
// `ByteProcessor` and fills it. No window opens, no preference is read, and
// `IJ_Prefs.txt` is not merely backed up but unreachable -- `docs/agents/measuring.md`'s
// third technique, the bundled JRE's `jjs` with `ij-1.54p.jar` on the classpath.
// The sweep re-runs in about a second.
//
// TWO GROUPS, AND THE SECOND ONE IS THE LIMIT THE FIRST DOES NOT COVER
// ===================================================================
//   square      d x d for d in 1..21 -- every box the plugin makes, since its call
//               is `fillOval(x-r, y-r, 2r+1, 2r+1)` and both sides are equal
//   oblong      w x h for w != h, 1..12 each -- NOT a shape any caller in this repo
//               has, swept so that the convention is checked on the axis it could
//               differ on rather than assumed to generalise from the diagonal. It
//               does generalise: all 132 agree, which is what turns a disc rule
//               into an ellipse rule and makes the `Roi` bounding box, not a
//               radius, the thing the caller supplies
//
// `fillOval` itself is deliberately absent from the sweep. It was measured
// separately and is `getMask` painted -- identical on every square box probed --
// so a second group would assert the same pixels twice under another name. The
// equality is recorded in `plugin-mechanisms.md` §1 with the shapes it was
// checked on.
var OvalRoi = Java.type('ij.gui.OvalRoi');

function maskRow(group, w, h) {
    // Nashorn resolves `OvalRoi(int,int,int,int)` against `(double,...)` by the
    // runtime type of each argument, and a loop variable arrives as a Double. The
    // `| 0` is what makes the int overload unambiguous; without it the constructor
    // throws `NoSuchMethodException` naming both signatures.
    var wi = w | 0, hi = h | 0;
    var m = new OvalRoi(0, 0, wi, hi).getMask();
    var rows = [], area = 0;
    for (var j = 0; j < hi; j++) {
        var r = '';
        for (var i = 0; i < wi; i++) {
            var on = m.getPixel(i, j) ? 1 : 0;
            area += on;
            r += on;
        }
        rows.push(r);
    }
    print([group, wi, hi, area, rows.join(',')].join('\t'));
}

print(['group', 'w', 'h', 'area', 'mask'].join('\t'));
for (var d = 1; d <= 21; d++) maskRow('square', d, d);
for (var w = 1; w <= 12; w++)
    for (var h = 1; h <= 12; h++)
        if (w !== h) maskRow('oblong', w, h);
