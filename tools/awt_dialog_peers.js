// What the AWT Windows peers make of GenericDialog's field kinds.
//
// Runs under the bundled JRE's Nashorn shell -- technique 3 in
// docs/agents/measuring.md -- so no Fiji starts, IJ_Prefs.txt is never opened, and
// the always-on-top capture problem does not apply. What this measures is not
// Java2D: it is the *native Win32 peer's* preferred size, which is the thing
// GenericDialog's GridBagLayout is fed and the thing PyFiji has to reproduce.
//
//   jjs.exe tools/awt_dialog_peers.js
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
              "File name contains:", "Enter pattern:", "Scale images:"];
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

w.close();
f.dispose();
print("wrote " + OUT);
