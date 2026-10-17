// What the AWT Windows peers make of GenericDialog's field kinds.
//
// Runs under the bundled JRE's Nashorn shell -- technique 3 in
// docs/agents/measuring.md -- so no Fiji starts, IJ_Prefs.txt is never opened, and
// the always-on-top capture problem does not apply. What this measures is not
// Java2D: it is the *native Win32 peer's* preferred size, which is the thing
// GenericDialog's GridBagLayout is fed and the thing PyFiji has to reproduce.
//
//   jjs.exe -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/awt_dialog_peers.js
//
// **The `-cp` arrived with [#578](https://github.com/aseeber/PyFiji/issues/578)** and only
// the last section needs it: every kind above is `java.awt`'s and `ij.gui.MultiLineLabel`
// is not. Run without it and the file is written whole up to that point and then throws,
// which is the failure mode the per-row `flush()` below was written for.
//
// Why more than one specimen per kind: #36 measured the ZProjection dialog as
// shown, which gives exactly ONE TextField (columns=4) and ONE Choice (6 items).
// One point cannot separate "columns x charWidth + pad" from anything else that
// happens to pass through it -- CONTEXT.md's hundred-and-thirty-fourth caution -- so
// each kind is swept here. Every row is a peer's own answer, not arithmetic of ours.
//
// The font is Arial 12, because docs/wayfinder/font-faces.md:143 settles that
// `Dialog 12` resolves to Arial at 12 px on this JDK.

var Frame = Java.type("java.awt.Frame");
var Label = Java.type("java.awt.Label");
var Button = Java.type("java.awt.Button");
var TextField = Java.type("java.awt.TextField");
var Choice = Java.type("java.awt.Choice");
var Checkbox = Java.type("java.awt.Checkbox");
var Panel = Java.type("java.awt.Panel");
var Font = Java.type("java.awt.Font");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");

// UTF-8 explicitly: a bare FileWriter writes the platform charset, which on this
// box is windows-1252 (docs/agents/measuring.md).
var OUT = "F:/PyFiji/docs/wayfinder/awt-peer-metrics.tsv";
var w = new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8");

function row() {
    var cells = [];
    for (var i = 0; i < arguments.length; i++) cells.push(String(arguments[i]));
    w.write(cells.join("\t") + "\n");
    w.flush();                      // flush per row: a throw must not lose the run
}

row("kind", "detail", "prefW", "prefH", "minW", "minH", "textAdvance");

var f = new Frame("peers");
var font = new Font("Dialog", Font.PLAIN, 12);
f.setFont(font);
f.setLayout(null);
f.pack();                           // realise the peers; nothing is ever shown

var fm = f.getFontMetrics(font);

function measure(kind, detail, comp, text) {
    f.add(comp);
    comp.setFont(font);
    var p = comp.getPreferredSize();
    var m = comp.getMinimumSize();
    var adv = text === null ? "" : fm.stringWidth(text);
    row(kind, detail, p.width, p.height, m.width, m.height, adv);
    f.remove(comp);
}

// -- the font itself, so a reader can check the advances above -----------------
row("font", "family=" + font.getFamily() + " name=" + font.getName()
    + " size=" + font.getSize(), fm.getAscent(), fm.getDescent(),
    fm.getHeight(), fm.charWidth("0".charCodeAt(0)), "");

var METHODS = ["Average Intensity", "Max Intensity", "Min Intensity",
               "Sum Slices", "Standard Deviation", "Median"];
function choiceOf(items) {
    var c = new Choice();
    for (var i = 0; i < items.length; i++) c.addItem(items[i]);
    return c;
}

// -- the size sweep, which is what makes each pad a rule rather than a value ---
// Everything below is measured at 12 px, because ADR 0001 pins gui.scale to 1.0 and
// GenericDialog takes the ImageJ frame's font. One size cannot tell `+14` from
// `something that happens to be 14 here`, nor the TextField's `7*columns` from
// `charWidth('0')*columns` -- CONTEXT.md's hundred-and-thirty-fourth caution, where a value
// measured twice was still measured once. So sweep the one thing the pads might
// depend on. `pad` columns are prefW - advance, computed here only so a reader sees
// the sweep flat; the assertions in tests/ start from the advance.
var SWEEP = ["Start slice:", "Projection type", "Cancel", "All time frames"];
for (var px = 10; px <= 16; px++) {
    var fnt = new Font("Dialog", Font.PLAIN, px);
    var g = new Frame("sweep");
    g.setFont(fnt);
    g.setLayout(null);
    g.pack();
    var m = g.getFontMetrics(fnt);
    for (var i = 0; i < SWEEP.length; i++) {
        var s = SWEEP[i];
        var kinds = [["Label", new Label(s)], ["Button", new Button(s)],
                     ["Checkbox", new Checkbox(s)]];
        for (var k = 0; k < kinds.length; k++) {
            var comp = kinds[k][1];
            g.add(comp); comp.setFont(fnt);
            var p = comp.getPreferredSize();
            row("sweep:" + kinds[k][0], "px=" + px + " " + JSON.stringify(s),
                p.width, p.height, p.width - m.stringWidth(s), "",
                m.stringWidth(s));
            g.remove(comp);
        }
    }
    for (var cols = 1; cols <= 6; cols++) {
        var tf2 = new TextField("1", cols);
        g.add(tf2); tf2.setFont(fnt);
        var p2 = tf2.getPreferredSize();
        row("sweep:TextField", "px=" + px + " columns=" + cols, p2.width, p2.height,
            p2.width - m.charWidth("0".charCodeAt(0)) * cols, "",
            m.charWidth("0".charCodeAt(0)));
        g.remove(tf2);
    }
    // `FontMetrics.getHeight()` at each swept size, which is **not** the peer row height
    // beside it: `MultiLineLabel.getPreferredSize` is `num_lines * fm.getHeight() + 12`
    // and owes nothing to a peer. Swept rather than taken from the `font` row above for
    // `PEER_ROW_HEIGHTS`' reason — one point cannot tell a rule from a coincidence, and
    // `peer_row_height` refuses outside its swept range for exactly that
    // ([#578](https://github.com/aseeber/PyFiji/issues/578)).
    row("sweep:FontMetrics", "px=" + px, "", m.getHeight(), "", m.getAscent(),
        m.getDescent());
    var ch2 = choiceOf(METHODS);
    g.add(ch2); ch2.setFont(fnt);
    var p3 = ch2.getPreferredSize();
    row("sweep:Choice", "px=" + px + " n=6", p3.width, p3.height,
        p3.width - m.stringWidth("Standard Deviation"), "",
        m.stringWidth("Standard Deviation"));
    g.dispose();
}

// -- Label: the three GenericDialog makes, plus a sweep -----------------------
var labels = ["Start slice:", "Stop slice:", "Projection type", "",
              "A", "AA", "AAAA", "iiii", "WWWW",
              "Number of images:", "Starting image:", "Increment:",
              "File name contains:", "Enter pattern:", "Scale images:",
              // ImageMath's Expression Evaluator (#578): the field label and the two
              // lines of the MultiLineLabel below it, so the dialog can be laid out in a
              // toolkit-free test. The two long ones are what decide whether the message
              // overflows the field row -- see generic_dialog.multi_line_label_size.
              "Code:",
              "v=pixel value, x,y&z=pixel coordinates, w=image width,",
              "h=image height, a=angle, d=distance from center",
              "Preview",
              // maximum_finder.THRESHOLD_WARNING's three lines (#578): the one
              // IJ.showMessageWithCancel message a built row reaches, needed so the
              // message-box dialog can be laid out in a toolkit-free test now that
              // MultiLineLabel is no longer a refusal.
              '"Above Lower Threshold" option cannot be used',
              "when finding minima (image with light background",
              "or image with dark background and inverting LUT).",
              // XYCoordinates.java:49-55's seven-line addMessage (#578). Its row keeps a
              // gap and the gap changed name when MultiLineLabel landed, so the test that
              // asserts the new one needs the real advances rather than a stand-in.
              "This plugin writes to a text file the XY coordinates and",
              "pixel value of all non-background pixels. Backround",
              "defaults to be the value of the pixel in the upper",
              "left corner of the image.",
              " ",
              "If there is a selection, this dialog is skipped and the",
              "coordinates and values of pixels in the selection are saved.",
              // and the three widget labels in the same dialog, which are what decide how
              // wide the columns the message has to fit into are.
              "Background value:", "Invert y coordinates off (0 at top of image)",
              "Suppress Log output",
              // SubstackMaker.java:155-158's dialog (#578), the third that holds a
              // MultiLineLabel and the only one of the three whose message sits beside
              // other rows -- so whether it overflows is a question about advances and
              // not, as it is for the two message-only dialogs, about zero-width columns.
              "Enter a range (e.g. 2-14), a range with increment",
              "(e.g. 1-100-2) or a list (e.g. 7,9,25,27)",
              "Slices:", "Delete slices from original stack",
              "Do not create substack"];
for (var i = 0; i < labels.length; i++)
    measure("Label", JSON.stringify(labels[i]), new Label(labels[i]), labels[i]);

// -- Button ------------------------------------------------------------------
var buttons = ["  OK  ", "Cancel", "OK", "Help", "No", "Browse...", "W"];
for (var i = 0; i < buttons.length; i++)
    measure("Button", JSON.stringify(buttons[i]), new Button(buttons[i]), buttons[i]);

// -- TextField: sweep the column count, which is the only input --------------
// GenericDialog's numeric field is columns=6 then `columns -= 2` on Windows, so
// 4 is the live one; the sweep is what shows whether the rule is linear and what
// the text has to do with it (nothing, if AWT is asking the peer for columns).
for (var cols = 1; cols <= 12; cols++)
    measure("TextField", "columns=" + cols + " text=\"1\"",
            new TextField("1", cols), "1");
// same column count, wildly different content: does the text move the answer?
measure("TextField", "columns=4 text=\"888888888888\"",
        new TextField("888888888888", 4), "888888888888");
measure("TextField", "columns=4 text=\"\"", new TextField("", 4), "");
measure("TextField", "columns=8 text=\"WWWWWWWW\"",
        new TextField("WWWWWWWW", 8), "WWWWWWWW");

// -- Choice: sweep the item set ----------------------------------------------
// the real one, then subsets that keep or drop the longest item, then a longer one
var sets = [
    METHODS,
    ["Standard Deviation"],
    ["Median"],
    ["Median", "Sum Slices"],
    METHODS.slice(0, 3),
    ["default", "name", "creation date", "modification date"],   // #40's dialog
    ["WWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"]
];
for (var i = 0; i < sets.length; i++) {
    var longest = "";
    for (var j = 0; j < sets[i].length; j++)
        if (fm.stringWidth(sets[i][j]) > fm.stringWidth(longest)) longest = sets[i][j];
    measure("Choice", "n=" + sets[i].length + " longest=" + JSON.stringify(longest),
            choiceOf(sets[i]), longest);
}
var empty = new Choice();
measure("Choice", "n=0", empty, "");

// -- Checkbox, for #40 -------------------------------------------------------
var checks = ["All time frames", "Use virtual stack", "Sort names numerically", "W"];
for (var i = 0; i < checks.length; i++)
    measure("Checkbox", JSON.stringify(checks[i]), new Checkbox(checks[i]), checks[i]);

// -- the button Panel, whose FlowLayout(CENTER,5,0) GenericDialog builds -------
// Measured as shown in #36 at 111x23 holding OK(43) and Cancel(53). 43+53+5 = 101,
// so 111 means FlowLayout adds its hgap at both ends as well as between.
var p = new Panel();
p.setFont(font);
var FlowLayout = Java.type("java.awt.FlowLayout");
p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
var ok = new Button("  OK  "); var ca = new Button("Cancel");
p.add(ok); p.add(ca);
f.add(p);
var pp = p.getPreferredSize();
row("Panel", "FlowLayout(CENTER,5,0) OK+Cancel", pp.width, pp.height, "", "", "");
p.remove(ca);
var pp1 = p.getPreferredSize();
row("Panel", "FlowLayout(CENTER,5,0) OK only", pp1.width, pp1.height, "", "", "");

// -- and the dialog's own insets rule, GenericDialog.java:1820-1823 -----------
var Dialog = Java.type("java.awt.Dialog");
var d = new Dialog(f, "insets", true);
d.pack();
var ins = d.getInsets();
row("Dialog", "bare java.awt.Dialog insets",
    ins.top, ins.left, ins.bottom, ins.right, "");

// -- the Choice's one-pixel disagreement -------------------------------------
// #36 measured the Choice in the real dialog at 132x22; the Frame-parented peer
// above reports 132x21. The *placement* already says which number the layout used
// -- y=104 in a 23px row is 103+(23-21)/2 -- so 21 is the preferred height and 22
// is what the realised widget occupies. These two rows ask whether the container
// is what moves it: same Choice, same font, parented to a Dialog rather than a
// Frame, read before and after the peer exists.
var d2 = new Dialog(f, "choice", true);
d2.setFont(font);
d2.setLayout(null);
var c2 = choiceOf(METHODS);
c2.setFont(font);
d2.add(c2);
var pre = c2.getPreferredSize();
row("Choice", "in Dialog, before pack", pre.width, pre.height, "", "",
    fm.stringWidth("Standard Deviation"));
d2.pack();
var post = c2.getPreferredSize();
var b2 = c2.getBounds();
row("Choice", "in Dialog, after pack (preferred)", post.width, post.height,
    "", "", "");
row("Choice", "in Dialog, after pack (bounds)", b2.width, b2.height, "", "", "");
d2.dispose();

// ===========================================================================
// THE SEVENTH, EIGHTH AND NINTH KINDS -- #545
// ===========================================================================
// Everything above is #37's and is unchanged; everything below is new, and it
// exists because three `GenericDialog` methods gate eleven menu rows on a peer
// nobody had asked Windows about. `generic_dialog.GenericDialog.SLIDER_ABSENT`
// said it in as many words -- *"docs/wayfinder/awt-peer-metrics.tsv has rows for
// Button, Checkbox, Choice, Label, Panel and TextField and has never held a
// seventh"*. These sections are that seventh, eighth and ninth.
//
// The sections are APPENDED rather than interleaved on purpose: the 190 rows
// above have to come out byte-identical to the committed table, which is the
// only available control on whether this JVM, this font and this desktop are
// still the ones #37 measured. A row inserted in the middle would have made
// that diff unreadable.

var Scrollbar = Java.type("java.awt.Scrollbar");
var TextArea = Java.type("java.awt.TextArea");
var GridBagLayout = Java.type("java.awt.GridBagLayout");
var GridBagConstraints = Java.type("java.awt.GridBagConstraints");
var Insets = Java.type("java.awt.Insets");
var BorderLayout = Java.type("java.awt.BorderLayout");

// -- Scrollbar, for GenericDialog.addSlider:952 ------------------------------
// `new Scrollbar(Scrollbar.HORIZONTAL, (int)defaultValue, 1, (int)minValue,
// (int)maxValue+1)` -- the four numbers are the SCALED ones, which is why
// `Rotate...`'s -90..90 arrives here as -900..901. `GUI.fixScrollbar` (:264-267)
// is the only other thing done to it and it sets a background colour, so it
// cannot move a size.
//
// The question this sweep answers is whether a horizontal Scrollbar's preferred
// size depends on ANY of its four numbers or on the font. If it does not, the
// port needs one constant rather than a rule -- and a constant nobody swept is
// exactly CONTEXT.md's hundred-and-thirty-fourth caution.
function scrollbarRow(detail, orient, value, visible, min, max, fnt) {
    var sb = new Scrollbar(orient, value, visible, min, max);
    var holder = new Frame("sb");
    holder.setLayout(null);
    holder.add(sb);
    if (fnt !== null) sb.setFont(fnt);
    holder.pack();
    var p = sb.getPreferredSize();
    var m = sb.getMinimumSize();
    row("Scrollbar", detail, p.width, p.height, m.width, m.height, "");
    holder.dispose();
}

// the five menu rows' own numbers, each named by the caller that produces it
scrollbarRow("HORIZONTAL value=150 visible=1 min=-900 max=901  (Rotator.java:149)",
             Scrollbar.HORIZONTAL, 150, 1, -900, 901, font);
scrollbarRow("HORIZONTAL value=0 visible=1 min=-1000 max=1001  (Translator.java:49)",
             Scrollbar.HORIZONTAL, 0, 1, -1000, 1001, font);
scrollbarRow("HORIZONTAL value=50 visible=1 min=0 max=251  (ImageMath.java:171)",
             Scrollbar.HORIZONTAL, 50, 1, 0, 251, font);
scrollbarRow("HORIZONTAL value=16 visible=1 min=0 max=33  (CircularRoiMaker.java:38)",
             Scrollbar.HORIZONTAL, 16, 1, 0, 33, font);
scrollbarRow("HORIZONTAL value=4 visible=1 min=1 max=51  (RankFilters.java:127)",
             Scrollbar.HORIZONTAL, 4, 1, 1, 50, font);

// the sweep: each of the four numbers moved on its own, then the orientation
scrollbarRow("HORIZONTAL value=0 visible=1 min=0 max=1", Scrollbar.HORIZONTAL, 0, 1, 0, 1, font);
scrollbarRow("HORIZONTAL value=0 visible=1 min=0 max=100000",
             Scrollbar.HORIZONTAL, 0, 1, 0, 100000, font);
scrollbarRow("HORIZONTAL value=0 visible=1000 min=0 max=2000",
             Scrollbar.HORIZONTAL, 0, 1000, 0, 2000, font);
scrollbarRow("HORIZONTAL value=0 visible=0 min=0 max=0", Scrollbar.HORIZONTAL, 0, 0, 0, 0, font);
scrollbarRow("VERTICAL value=0 visible=1 min=0 max=100", Scrollbar.VERTICAL, 0, 1, 0, 100, font);
scrollbarRow("HORIZONTAL default constructor", Scrollbar.HORIZONTAL, 0, 10, 0, 100, null);

// and the font sweep, because every other kind here turned out to have one
for (var px = 10; px <= 16; px++)
    scrollbarRow("HORIZONTAL value=150 visible=1 min=-900 max=901 px=" + px,
                 Scrollbar.HORIZONTAL, 150, 1, -900, 901,
                 new Font("Dialog", Font.PLAIN, px));

// -- addSlider's nested GridBagLayout panel, GenericDialog.java:1002-1016 ----
// Built here EXACTLY as ij1 builds it, constraint for constraint:
//
//     pc.gridx=0; pc.gridy=0; pc.gridwidth=1; pc.ipadx=85; pc.anchor=WEST;
//     panel.add(s, pc);
//     pc.ipadx=0; pc.gridx=1; pc.insets=new Insets(5,5,0,0); pc.anchor=EAST;
//     panel.add(tf, pc);
//
// `ipadx` is the whole reason this cannot be `panel_size`: GridBagLayout adds it
// to the component's preferred width BEFORE the column is sized, and nothing in
// `arrange_grid` has ever seen one. The panel is parented into a packed Frame so
// its children have peers, then laid out, so the `x/y/w/h` columns below are the
// layout's own answer and not arithmetic of ours.
//
// The `detail` column names the TEXT FIELD'S COLUMN COUNT, which is ij1's
// `int columns = 4 + digits - 2; if (columns<4) columns=4; if (minValue<0.0)
// columns++; ... if (IJ.isWindows()) columns -= 2;` (:924-932, :983-985) worked
// through for each caller. Those counts are transcribed in
// `generic_dialog.slider_columns` and the rows here are what grade the PICTURE
// they produce; `docs/wayfinder/rotator-reference.tsv`'s `slider` group grades
// the arithmetic itself off a real `GenericDialog`.
function sliderPanelRows(detail, sbArgs, columns, text, fnt) {
    var sb = new Scrollbar(Scrollbar.HORIZONTAL, sbArgs[0], sbArgs[1],
                           sbArgs[2], sbArgs[3]);
    var tf = new TextField(text, columns);
    var panel = new Panel();
    var pgrid = new GridBagLayout();
    var pc = new GridBagConstraints();
    panel.setLayout(pgrid);
    pc.gridx = 0; pc.gridy = 0;
    pc.gridwidth = 1;
    pc.ipadx = 85;
    pc.anchor = GridBagConstraints.WEST;
    panel.add(sb, pc);
    pc.ipadx = 0;
    pc.gridx = 1;
    pc.insets = new Insets(5, 5, 0, 0);
    pc.anchor = GridBagConstraints.EAST;
    panel.add(tf, pc);

    var holder = new Frame("slider");
    holder.setLayout(new BorderLayout());
    holder.setFont(fnt);
    holder.add(panel, BorderLayout.CENTER);
    holder.pack();
    sb.setFont(fnt); tf.setFont(fnt);
    panel.setSize(panel.getPreferredSize());
    panel.doLayout();

    var pp = panel.getPreferredSize();
    row("SliderPanel", detail + " (panel preferred)", pp.width, pp.height, "", "", "");
    var bs = sb.getBounds();
    row("SliderPanel", detail + " (scrollbar bounds x,y,w,h)",
        bs.x, bs.y, bs.width, bs.height, "");
    var bt = tf.getBounds();
    row("SliderPanel", detail + " (field bounds x,y,w,h)",
        bt.x, bt.y, bt.width, bt.height, "");
    holder.dispose();
}

sliderPanelRows("Rotate... Angle: columns=3 text=\"15.00\"",
                [150, 1, -900, 901], 3, "15.00", font);
sliderPanelRows("Translate... X offset: columns=3 text=\"0.0\"",
                [0, 1, -1000, 1001], 3, "0.0", font);
sliderPanelRows("Gamma... Value: columns=2 text=\"1.00\"",
                [50, 1, 0, 251], 2, "1.00", font);
sliderPanelRows("Make Circular Selection... Radius: columns=2 text=\"16\"",
                [16, 1, 0, 33], 2, "16", font);
sliderPanelRows("Remove Outliers... Radius: columns=2 text=\"2.0\"",
                [4, 1, 1, 50], 2, "2.0", font);
// the column sweep, so the panel's width is a rule rather than five values
for (var sc = 1; sc <= 6; sc++)
    sliderPanelRows("sweep columns=" + sc, [150, 1, -900, 901], sc, "1", font);

// -- TextArea, for GenericDialog.addTextAreas:841 ----------------------------
// `new TextArea(text, rows, columns, scrollbars)` at `new Font("SansSerif",
// Font.PLAIN, (int)(14*Prefs.getGuiScale()))` -- 14 under ADR 0001's 1.0 scale,
// and SansSerif rather than the dialog's own Dialog 12, which is the one place
// in this class where a component picks its own face.
//
// `scrollbars` arrives as a SUFFIX ON text1 (`:832-839`), so all three values are
// reachable from a caller that never names the constant; every one is swept.
var SANS = new Font("SansSerif", Font.PLAIN, 14);
function textAreaRow(detail, text, rows_, cols_, bars, fnt) {
    var ta = new TextArea(text, rows_, cols_, bars);
    var holder = new Frame("ta");
    holder.setLayout(null);
    holder.add(ta);
    ta.setFont(fnt);
    holder.pack();
    var p = ta.getPreferredSize();
    var m = ta.getMinimumSize();
    row("TextArea", detail, p.width, p.height, m.width, m.height, "");
    holder.dispose();
}

// the eight ij1 callers' own (rows, columns), named by the one that produces each
textAreaRow("rows=20 columns=14 SCROLLBARS_NONE  (Calibrator.java:98)",
            "", 20, 14, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=10 columns=30 SCROLLBARS_NONE  (Convolver.java:81)",
            "", 10, 30, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=5 columns=28 SCROLLBARS_NONE  (Commands.java:99)",
            "", 5, 28, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=12 columns=48 SCROLLBARS_NONE  (ResultsTableMacros.java:52)",
            "", 12, 48, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=15 columns=50 SCROLLBARS_NONE  (Startup.java:61)",
            "", 15, 50, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=15 columns=60 SCROLLBARS_NONE  (BatchProcessor.java:134)",
            "", 15, 60, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=20 columns=40 SCROLLBARS_NONE  (PlotDialog.java:245)",
            "", 20, 40, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=5 columns=30 SCROLLBARS_NONE  (RoiProperties.java:193)",
            "", 5, 30, TextArea.SCROLLBARS_NONE, SANS);
// the three scrollbar modes on one shape, which is what :832-839 can reach
textAreaRow("rows=20 columns=14 SCROLLBARS_BOTH",
            "", 20, 14, TextArea.SCROLLBARS_BOTH, SANS);
textAreaRow("rows=20 columns=14 SCROLLBARS_VERTICAL_ONLY",
            "", 20, 14, TextArea.SCROLLBARS_VERTICAL_ONLY, SANS);
textAreaRow("rows=20 columns=14 SCROLLBARS_HORIZONTAL_ONLY",
            "", 20, 14, TextArea.SCROLLBARS_HORIZONTAL_ONLY, SANS);
// the sweep: rows alone, then columns alone, so each term is separable
for (var tr = 1; tr <= 6; tr++)
    textAreaRow("sweep rows=" + tr + " columns=14 SCROLLBARS_NONE",
                "", tr, 14, TextArea.SCROLLBARS_NONE, SANS);
for (var tc = 1; tc <= 6; tc++)
    textAreaRow("sweep rows=20 columns=" + tc + " SCROLLBARS_NONE",
                "", 20, tc, TextArea.SCROLLBARS_NONE, SANS);
// does the CONTENT move it, the way it does not for a TextField?
textAreaRow("rows=20 columns=14 SCROLLBARS_NONE text=\"WWWWWWWWWWWWWWWWWWWW\"",
            "WWWWWWWWWWWWWWWWWWWW", 20, 14, TextArea.SCROLLBARS_NONE, SANS);
textAreaRow("rows=20 columns=14 SCROLLBARS_NONE text=20 lines",
            "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n11\n12\n13\n14\n15\n16\n17\n18\n19\n20",
            20, 14, TextArea.SCROLLBARS_NONE, SANS);
// and the font sweep, at the dialog's own face as well as SansSerif 14
for (var tp = 10; tp <= 16; tp++)
    textAreaRow("sweep rows=20 columns=14 SCROLLBARS_NONE SansSerif px=" + tp,
                "", 20, 14, TextArea.SCROLLBARS_NONE,
                new Font("SansSerif", Font.PLAIN, tp));

// -- the PLAIN Panel, whose vgap is the term `panel_size` assumes away --------
// `addTextAreas` wraps its areas in a bare `new Panel()` (`:830`), whose layout
// is `FlowLayout()` = `FlowLayout(CENTER, 5, 5)` -- **vgap 5**, where all three
// panels `panel_size` was written for pass 0 and its docstring says so
// (*"vgap is 0 at all three call sites, so it never adds a row"*). These rows
// are what tell a 5 from a 0 at the one call site that has one.
function plainPanelRow(detail, kids, fnt) {
    var panel = new Panel();
    var holder = new Frame("pp");
    holder.setLayout(null);
    holder.add(panel);
    for (var i = 0; i < kids.length; i++) { panel.add(kids[i]); kids[i].setFont(fnt); }
    holder.pack();
    var p = panel.getPreferredSize();
    row("PlainPanel", detail, p.width, p.height, "", "", "");
    holder.dispose();
}
plainPanelRow("new Panel() + one TextArea(20,14)",
              [new TextArea("", 20, 14, TextArea.SCROLLBARS_NONE)], SANS);
plainPanelRow("new Panel() + two TextArea(20,14)  (Calibrator.java:98)",
              [new TextArea("", 20, 14, TextArea.SCROLLBARS_NONE),
               new TextArea("", 20, 14, TextArea.SCROLLBARS_NONE)], SANS);
plainPanelRow("new Panel() + one TextArea(10,30)  (Convolver.java:81)",
              [new TextArea("", 10, 30, TextArea.SCROLLBARS_NONE)], SANS);
// the control: the same panel holding Buttons, where the committed
// FlowLayout(CENTER,5,0) rows above give a vgap of 0 to compare against
plainPanelRow("new Panel() + OK + Cancel  (default FlowLayout, vgap 5)",
              [new Button("  OK  "), new Button("Cancel")], font);
// -- addPanel's own callers, measured but NOT yet built (#545) ---------------
// These are here so the ticket that builds `addPanel` has its numbers rather
// than owing them. The 45-column field is `BatchConverter.addPanels`' and
// `BatchProcessor.addPanels`' input/output path field.
plainPanelRow("new Panel() + Button(\"Input...\") + TextField(45)",
              [new Button("Input..."), new TextField("", 45)], font);
plainPanelRow("new Panel() + Button(\"Browse...\") + TextField(45)",
              [new Button("Browse..."), new TextField("", 45)], font);

// -- ij.gui.MultiLineLabel, the one `addMessage` component that is not a peer ----------
//
// **The only section here that needs `-cp`**, and the reason the command line at the top
// of this file grew one ([#578](https://github.com/aseeber/PyFiji/issues/578)):
// `MultiLineLabel` is ij1's own class and not `java.awt`'s.
//
// It is also the only kind in this file whose preferred size is **not** the native peer's.
// `MultiLineLabel.java:74-78` computes it:
//
//     new Dimension(Math.max(min_width, max_width + 2*margin_width),
//                   num_lines * line_height + 2*margin_height)
//
// with both margins 6, `max_width` the widest `fm.stringWidth(line)` and `line_height`
// `fm.getHeight()`. So the measurement a port needs is **two FontMetrics numbers and a
// `StringTokenizer`**, not a peer sweep — and the rows below drive the real class anyway,
// so the arithmetic is graded rather than re-derived.
//
// `measure()` runs from `addNotify()` (`:67-70`), so the component has to be added to a
// realised container before it answers anything: a bare `new MultiLineLabel(s)` reports
// 12x12, which is `max(0, 0+12)` by `0*0+12` with the font still null. That 12x12 is the
// trap this section exists to keep a port out of.
//
// **`StringTokenizer` skips empty tokens**, which is the other half: `"a\nb\n"` is *two*
// lines and not three, and `"a\n\nb"` is two as well. The `trailing` and `blank` rows are
// those two.
var MultiLineLabel = Java.type("ij.gui.MultiLineLabel");

function multiLineRow(detail, text) {
    var comp = new MultiLineLabel(text);
    f.add(comp);
    comp.setFont(font);
    var p = comp.getPreferredSize();
    var m = comp.getMinimumSize();
    row("MultiLineLabel", detail, p.width, p.height, m.width, m.height, "");
    f.remove(comp);
}

// `ImageMath.getMacro:416`'s message, the live caller and the one with a trailing newline.
multiLineRow("ImageMath Expression Evaluator help (2 lines, trailing \\n)",
             "v=pixel value, x,y&z=pixel coordinates, w=image width,\n"
             + "h=image height, a=angle, d=distance from center\n");
multiLineRow("two lines, no trailing newline", "first line\nsecond line");
multiLineRow("two lines, second much wider",
             "a\nthe second line is considerably wider than the first");
multiLineRow("three lines", "one\ntwo\nthree");
multiLineRow("trailing newline only (one token)", "only one line\n");
multiLineRow("blank line between (StringTokenizer drops it)", "above\n\nbelow");
multiLineRow("leading newline", "\nafter a leading newline");

w.close();
f.dispose();
print("wrote " + OUT);
