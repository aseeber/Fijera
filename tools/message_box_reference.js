// What `IJ.showMessageWithCancel` really is, and what `MaximumFinder`'s threshold warning
// really does -- asked of ij1 1.54p rather than read off it. [#167]
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/message_box_reference.js \
//        > docs/wayfinder/message-box.tsv
//
// `tests/test_plugin_filter_runner.py` reads that file back. Findings in
// `docs/wayfinder/the-message-box.md`.
//
// [#194] added the last five rows, and they are the other two call sites PyFiji has plus
// the question that decides what each owes on the arm this file cannot drive. The whole of
// that question is `addMessage`'s `text.indexOf('\n')>=0` (`GenericDialog.java:792-796`),
// and `getMessage()` (`:1651`) hands back the `theLabel` it chose -- so **which component a
// message builds is measurable with no window at all**, and this file asks rather than
// reading the string. It is asked because reading it is what went wrong: #167's own findings
// doc and #194's body both call `ZProjector.lutMessage` single-line, and it is three.
//
// NO FIJI LAUNCH, AND NO WINDOW -- `oval_mask_reference.js`'s technique, with a gate
// =================================================================================
// `docs/agents/measuring.md`'s third technique: the bundled JRE's `jjs` with
// `ij-1.54p.jar` on the classpath. Nothing here opens a window, and the last column of
// every row says so by counting `java.awt.Window.getWindows()` on the way in and out.
//
// **The gate matters more than the speed.** `Macro.getOptions()` returns null unless the
// current thread's name starts with `Run$_` (`Macro.java:86-95`), and under `jjs` the
// thread is `main` -- so a `Macro.setOptions` on the wrong thread writes an entry nothing
// can read, `GenericDialog` latches `macro=false` in its constructor, and `showDialog`
// blocks inside `setVisible(true)` until the process is killed. #93 lost a launch that way.
// So every row runs inside a thread named `Run$_167`, and `optionsVisible()` asserts the
// gate is really open before anything touches a dialog. A row that cannot see its own
// options refuses to run rather than opening a modal box on somebody's desktop.
//
// WHICH ARM THIS MEASURES, ASKED ONCE AND RECORDED HERE
// ====================================================
// `docs/agents/measuring.md`'s #144 rule: a harness that suppresses a prompt has answered
// it on the user's behalf. Macro options are ij1's own suppression and they answer **OK** --
// `showDialog` calls `dispose()` and returns, `wasCanceled` is false, and
// `showMessageWithCancel` returns true. That is the whole of row `box under macro`, and it
// is not an artefact of the harness: it is the arm every reference in this repo is taken on
// and the arm PyFiji's own dialog walks.
//
// The other arm -- a real window with a real Cancel -- is **deliberately not measured
// here**, because measuring it means opening an application-modal dialog with no operator
// and no dismisser daemon, in a JVM that is not Fiji. The `arm` column says `macro` on
// every row so that no reader mistakes this table for both.
var IJ = Java.type('ij.IJ');
var Macro = Java.type('ij.Macro');
var ImagePlus = Java.type('ij.ImagePlus');
var ByteProcessor = Java.type('ij.process.ByteProcessor');
var ImageProcessor = Java.type('ij.process.ImageProcessor');
var GenericDialog = Java.type('ij.gui.GenericDialog');
var MaximumFinder = Java.type('ij.plugin.filter.MaximumFinder');
var Window = Java.type('java.awt.Window');
var Thread = Java.type('java.lang.Thread');

var OPTIONS = 'prominence=10 above light output=[Single Points] ';

// **Two counts, and the difference between them is the whole control.** A `GenericDialog`
// *is* a `java.awt.Dialog`, so constructing one adds it to `Window.getWindows()` whether or
// not anybody shows it -- and `dispose()` does not take it out again straight away. So the
// count alone reads as "a window opened" when nothing was displayed. `isShowing()` is the
// question that was meant: it is false for every window here, on the way in and out.
function windows() { return Window.getWindows().length; }

function showing() {
    var all = Window.getWindows(), n = 0;
    for (var i = 0; i < all.length; i++) if (all[i].isShowing()) n++;
    return n;
}

function optionsVisible() { return Macro.getOptions() !== null; }

// `private static` on MaximumFinder (`:47-74`) and `private` on the instance (`:82`) --
// reflection is the readable end of both, and the distinction is the finding.
function stat(name) {
    var f = MaximumFinder.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}

function field(instance, name) {
    var f = MaximumFinder.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(instance);
}

function setField(instance, name, value) {
    var f = MaximumFinder.class.getDeclaredField(name);
    f.setAccessible(true);
    f.setBoolean(instance, value);
}

function thresholded() {
    var ip = new ByteProcessor(12, 9);
    for (var y = 0; y < 9; y++)
        for (var x = 0; x < 12; x++)
            ip.set(x, y, (x * 31 + y * 17 + 53) % 241);
    // 100..255 rather than a degenerate pair, so `resetBinaryThreshold` (`:122`) leaves it
    // alone and the `Above lower threshold` checkbox exists.
    ip.setThreshold(100, 255, ImageProcessor.NO_LUT_UPDATE);
    return new ImagePlus('g8', ip);
}

var out = [];
function row(name, answer, note) {
    out.push([name, 'macro', answer, note].join('\t'));
}

function body() {
    if (!optionsVisible()) {
        // The options are set below, so this can only mean the thread-name gate is shut.
        row('gate', 'REFUSED', 'Macro.getOptions() is null on a thread named '
            + Thread.currentThread().getName() + '; nothing driven');
        return;
    }

    // 1. What the mechanism is. Four lines over a GenericDialog, and under macro options it
    //    shows nothing and answers OK.
    var before = windows(), beforeShown = showing();
    var answered = IJ.showMessageWithCancel('Find Maxima',
        '"Above Lower Threshold" option cannot be used\n'
        + 'when finding minima (image with light background\n'
        + 'or image with dark background and inverting LUT).');
    row('box under macro', String(answered),
        'a multi-line message; Window.getWindows ' + before + ' -> ' + windows()
        + ' because a GenericDialog is a Dialog, and isShowing ' + beforeShown + ' -> '
        + showing() + ' because nobody showed it');

    // 2. The checkbox order, off ij1's own dialog. `:182` unticks index 1.
    var imp = thresholded();
    var finder = new MaximumFinder();
    var gd = new GenericDialog('Find Maxima...');
    gd.addNumericField('Prominence >', 10, 2, 6, null);
    gd.addCheckbox('Strict', false);                        // :134
    gd.addCheckbox('Exclude edge maxima', false);           // :135
    gd.addCheckbox('Above lower threshold', true);          // :136-137
    gd.addCheckbox('Light background', true);               // :138
    gd.addChoice('Output type:', ['Single Points'], 'Single Points');
    gd.addPreviewCheckbox(null, 'Preview point selection'); // :140
    var boxes = gd.getCheckboxes(), labels = [];
    for (var i = 0; i < boxes.size(); i++) labels.push(boxes.elementAt(i).getLabel());
    row('checkbox order', labels.join(' | '),
        'elementAt(1) is what :182 unticks, and :182 says it unticks the third');

    // 3. `showDialog` end to end on the provoking specimen: does it veto, or proceed?
    var flags = finder.setup('', imp);
    var returned = finder.showDialog(imp, 'Find Maxima...', null);
    row('showDialog above light',
        returned === 4096 /* DONE, PlugInFilter.java:68 */ ? 'DONE' : String(returned),
        'flags were ' + flags + '; thresholdWarningShown=' + field(finder, 'thresholdWarningShown')
        + ' useMinThreshold=' + stat('useMinThreshold'));

    // 4. The same call again, with the flag cleared by hand and `previewing` false -- the
    //    only state the `:179` veto needs. It still does not veto, because the box answers
    //    OK, which is why the flag's absence was invisible in every reference taken here.
    setField(finder, 'thresholdWarningShown', false);
    setField(finder, 'previewing', false);
    gd.resetCounters();
    var again = finder.dialogItemChanged(gd, null);
    row('flag cleared, previewing false', String(again),
        'the :179 veto needs a Cancel and a macro cannot give one; '
        + 'thresholdWarningShown=' + field(finder, 'thresholdWarningShown'));

    // 5. And with the flag set, which is the arm the real sequence takes at `:151`.
    setField(finder, 'thresholdWarningShown', true);
    gd.resetCounters();
    row('flag set, previewing false', String(finder.dialogItemChanged(gd, null)),
        'no box is built at all; same answer as the row above, which is the point');

    // 6. The condition's other side: `above` without `light` on a normal LUT never fires.
    var plain = thresholded();
    var second = new MaximumFinder();
    second.setup('', plain);
    Macro.setOptions('prominence=10 above output=[Single Points] ');
    var third = second.showDialog(plain, 'Find Maxima...', null);
    row('showDialog above only',
        third === 4096 ? 'DONE' : String(third),
        'thresholdWarningShown=' + field(second, 'thresholdWarningShown')
        + ' useMinThreshold=' + stat('useMinThreshold') + '; the branch never ran');

    // 7-11. [#194]'s two call sites, and the control they are compared against.
    //
    // `lutMessage` is `public static final` (`ZProjector.java:33-36`), so ij1 hands over the
    // real string; `LutApplier:112-115` composes its own at the call site, so that one is
    // built here the way ij1 builds it, `n` and all. The `n` is 17 because it only has to be
    // a number the message can carry -- no stack is projected here.
    //
    // **The label rows are the finding.** A message with a newline anywhere in it builds an
    // `ij.gui.MultiLineLabel` rather than a `java.awt.Label` (`:792-796`), and that Canvas is
    // the one component PyFiji's `GenericDialog` has not got. So `ij.gui.MultiLineLabel` in
    // the `answer` column is a *refusal PyFiji still owes on the windowed arm*, and
    // `java.awt.Label` would have meant the row was finished in both. All three read the
    // same, which is what says the two rows #194 paid are not different from each other and
    // not different from the row #167 already paid.
    var ZProjector = Java.type('ij.plugin.ZProjector');
    var rgbQuestion = 'Apply brightness and contrast settings\n'
        + 'to all ' + 17 + ' slices in the stack?\n \n'
        + 'NOTE: There is no Undo for this operation.';

    var sites = [
        ['Find Maxima', '"Above Lower Threshold" option cannot be used\n'
            + 'when finding minima (image with light background\n'
            + 'or image with dark background and inverting LUT).',
         'MaximumFinder.java:174-177, and the control: #167 paid this one'],
        ['ZProjection', ZProjector.lutMessage,
         'ZProjector.java:151, off the public static final at :33-36'],
        ['Update Entire Stack?', rgbQuestion,
         'LutApplier.java:112-115, composed here as ij1 composes it']
    ];

    for (var s = 0; s < sites.length; s++) {
        var title = sites[s][0], msg = sites[s][1], cite = sites[s][2];
        var newlines = msg.split('\n').length - 1;

        // The component, off ij1's own choice rather than off the string.
        var probe = new GenericDialog(title);
        probe.addMessage(msg);
        var label = probe.getMessage().getClass().getName();
        probe.dispose();
        row(title + ' message label', label,
            cite + '; ' + newlines + ' newlines over ' + (newlines + 1) + ' lines, and '
            + 'addMessage:793 asks indexOf only -- one would do');

        // And the answer, per site, so no reader has to generalise `box under macro`.
        if (title !== 'Find Maxima') {
            var was = windows(), wasShown = showing();
            row(title + ' box', String(IJ.showMessageWithCancel(title, msg)),
                cite + '; Window.getWindows ' + was + ' -> ' + windows()
                + ', isShowing ' + wasShown + ' -> ' + showing());
        }
    }
}

var thread = new Thread(function () {
    Macro.setOptions(OPTIONS);
    try {
        body();
    } catch (e) {
        row('THREW', 'THREW', String(e));
    }
    Macro.setOptions(null);
});
thread.setName('Run$_167');
thread.start();
thread.join();

print(['case', 'arm', 'answer', 'note'].join('\t'));
for (var k = 0; k < out.length; k++) print(out[k]);
