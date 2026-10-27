// What ij1's own ij.macro.Tokenizer, Program and Interpreter do, measured by ij1 itself with
// no Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/macro_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/macro_reference.js
//   .venv/Scripts/python.exe tools/macro_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs. **Neither lock.** `ij.macro.Interpreter` reaches `WindowManager` by name
// -- the grep `docs/agents/measuring.md` section 3 prescribes -- and what makes that safe
// here is the same arm `tools/plot_reference.js` relies on plus one more: `run(String,String)`
// sets batch mode when `IJ.getInstance()` is null (`Interpreter.java:103-104`), and this
// script sets `java.awt.headless` before the first AWT class loads, so the one path that
// could put a window on somebody's desktop -- `Interpreter.error` -> `showError` ->
// `new GenericDialog` (`:1410-1429`) -- throws `HeadlessException` instead of showing.
// `env.headless` is the witness and `--measure` refuses the reference if it is not `true`.
//
// Writes `docs/wayfinder/macro-reference.tsv` and `docs/wayfinder/macro-env.tsv`.
// Findings in `docs/wayfinder/macro-language.md`
// ([#578](https://github.com/aseeber/PyFiji/issues/578)).
//
// WHY A WHOLE-LANGUAGE REFERENCE AND NOT ONLY THE COMMITTED CELL
// ==============================================================
// `command-effects.tsv:315` drives one expression -- `v=v+50*sin(d/10)` -- and that
// expression touches four of the interpreter's branches: a variable read, `+`, `*`, and one
// built-in. A port that got `getTerm`'s precedence table backwards, or `(int)` narrowing in
// `&`, or `round`'s `Math.floor(arg+0.5)`, or the tokenizer's hex and scientific-notation
// look-aheads, reproduces that digest and is wrong on the second expression anybody types.
// So the `tok` group grades the token stream itself -- the raw `int[]` ij1 packs a token and
// a symbol-table address into -- and the `expr`, `str` and `pgm` groups grade evaluation.
//
// AND THE TOKEN STREAM IS THE HALF THAT CANNOT BE GRADED FROM VALUES
// ==================================================================
// `ij.macro.Tokenizer` is a thin shell over `java.io.StreamTokenizer` configured at
// `Tokenizer.java:20-26`, and three of those six calls change what a number is:
// `ordinaryChar('-')` takes the sign off every literal, `ordinaryChar('.')` stops a leading
// dot starting one (but *not* a trailing one, because `StreamTokenizer.nextToken`'s inner
// loop tests `c=='.'` literally rather than through the syntax table), and
// `whitespaceChars(128,255)` undoes the constructor's own `wordChars(160,255)`. None of the
// three is visible in the value of a well-formed expression. They are visible in `code[]`.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). `docs/agents/measuring.md` section 1 has the list.

// **Before any AWT class loads.** See the header: this is the guard that makes a macro error
// throw rather than show a dialog on an unattended desktop.
var System = Java.type("java.lang.System");
System.setProperty("java.awt.headless", "true");

var GraphicsEnvironment = Java.type("java.awt.GraphicsEnvironment");
var Tokenizer = Java.type("ij.macro.Tokenizer");
var Program = Java.type("ij.macro.Program");
var Interpreter = Java.type("ij.macro.Interpreter");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageMath = Java.type("ij.plugin.filter.ImageMath");
var WindowManager = Java.type("ij.WindowManager");
var Roi = Java.type("ij.gui.Roi");
var Prefs = Java.type("ij.Prefs");
var Double_ = Java.type("java.lang.Double");
var IJ = Java.type("ij.IJ");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var ByteArray = Java.type("byte[]");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/macro-reference.tsv";
var ENV = REPO + "/docs/wayfinder/macro-env.tsv";

function step(msg) { System.out.println("[macro] " + msg); }

// #89's rule: a reference that touched a preference without saying so would be measuring
// this desktop rather than ij1. The `cell` group runs `ImageMath.applyMacro`, whose `:257`
// is `Prefs.set(MACRO_KEY, macro)` -- so this count is *expected* to move by one, and the
// env table records both sides rather than asserting it did not.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeyCount() {
    var t = IJPREFS_FIELD.get(null);
    if (t === null) { return 0; }
    var n = 0, e = t.keys();
    while (e.hasMoreElements()) { e.nextElement(); n++; }
    return n;
}
var PREF_KEYS_BEFORE = prefKeyCount();

var rows = [];

// **The value column is escaped here and nowhere else.** A macro source and a string
// constant can both hold a tab or a newline, and one of each does -- `strings` is
// `s=\"hi\";t='there';u=\"tab\\there\"`, whose third symbol carries a literal tab. Written
// raw that splits the TSV row in two and the fourth column reads `tab`, which is a
// *shorter correct-looking value* rather than a parse error: the port came back with
// `tab\there` and the reference said `tab`, and the reference was wrong. `tools/macro_survey.py`
// has the matching unescape.
function escape(value) {
    return String(value).replace(/\\/g, "\\\\").replace(/\n/g, "\\n")
                        .replace(/\r/g, "\\r").replace(/\t/g, "\\t");
}

function row(group, kase, field, value) {
    rows.push([group, kase, field, escape(value)].join("\t"));
}

// ---------------------------------------------------------------------------------------
// Reflection: the three pieces of `Program` a token dump needs and no accessor returns.
// `lineNumbers` and `stLoc` are package-private fields; `systemTable` is a package-private
// static, and its length is what every symbol-table address in `code[]` is measured from.
var LINE_NUMBERS = Program.class.getDeclaredField("lineNumbers");
LINE_NUMBERS.setAccessible(true);
var ST_LOC = Program.class.getDeclaredField("stLoc");
ST_LOC.setAccessible(true);
var SYSTEM_TABLE = Program.class.getDeclaredField("systemTable");
SYSTEM_TABLE.setAccessible(true);
var HAS_VARS = Program.class.getDeclaredField("hasVars");
HAS_VARS.setAccessible(true);
var HAS_FUNCTIONS = Program.class.getDeclaredField("hasFunctions");
HAS_FUNCTIONS.setAccessible(true);
var MACRO_COUNT = Program.class.getDeclaredField("macroCount");
MACRO_COUNT.setAccessible(true);

// ---------------------------------------------------------------------------------------
// GROUP `tok` -- the token stream, source by source.
//
// Each case records every `code[i]` as the **raw packed int** ij1 built, beside its line
// number and ij1's own `decodeToken` rendering. The raw int is the whole point: its low 12
// bits are the token and its high 24 are a symbol-table index, so a port whose system table
// is one symbol short, or whose `lookupWord` returns a different slot, differs here and
// nowhere in any value.
var TOKEN_SOURCES = [
    // The committed cell's own expression, first.
    ["cell", "v=v+50*sin(d/10)"],
    // `ImageMath.applyMacro:245-248` wraps it, and `PCStart=23` is a hard-coded index into
    // exactly this stream. If the wrapper tokenizes to anything but 23 tokens before the
    // body, every pixel after the first runs the wrong statement.
    ["wrapper", "var v,x,y,z,w,h,d,a;\nfunction dummy() {}\nv=v+50*sin(d/10);\n"],
    ["ops", "v=1+2*3-4/5%6"],
    // `&`, `|`, `^`, `<<` and `>>` sit in `getTerm`, i.e. at *multiplicative* precedence,
    // which no C-family language does.
    ["bitwise", "v=1+2&3|4^5<<6>>7"],
    ["compare", "v=(1==2)+(1!=2)+(1>2)+(1>=2)+(1<2)+(1<=2)"],
    ["logical", "v=(1&&0)+(1||0)+(!0)+(~5)"],
    ["assignops", "v=1;v+=2;v-=3;v*=4;v/=5;v++;v--"],
    // `ordinaryChar('-')` at `Tokenizer.java:20`: the minus never joins the literal.
    ["negative", "v=-5;w=3-2;h=3 - -2"],
    // `tokenValue==0.0` at `:56-57` sends *every* zero through `getHexConstant`, which then
    // has to push back whatever followed it.
    ["zero", "v=0;w=0.0;h=0+1"],
    ["hex", "v=0xff;w=0x1F;h=0xdeadbeef"],
    // `tryScientificNotation` at `:217-243`, all three shapes: a word that already carries
    // the exponent, and the two where `-` and `+` arrive as separate ordinary tokens.
    ["sci", "v=1e3;w=1.5E-2;h=2.5e+1;d=1e0"],
    ["decimal", "v=1.5;w=0.25;h=100.0"],
    ["strings", "s=\"hi\";t='there';u=\"tab\\there\";r=\"a\"+\"b\""],
    // `wordChars('_','_')` at `:23`.
    ["underscore", "x_1=2;_y=3;v=x_1+_y"],
    ["slashslash", "v=1; // a comment\nv=2"],
    ["slashstar", "/* a\n   block */\nv=3"],
    // `addSpacesToEmptyLines` at `:280-291` fires only when the source holds both `/*` and
    // `*/`, and it changes the line numbers of everything after an empty line.
    ["emptylines", "v=1;\n\n/* c */\n\nv=2;\n"],
    ["nolines", "v=1;\n\n\nv=2;\n"],
    ["ifelse", "if (v>1) {w=1;} else {w=2;}"],
    ["forloop", "for (i=0;i<3;i++) {v+=i;}"],
    ["whileloop", "while (v<3) {v++;}"],
    ["doloop", "do {v++;} while (v<3)"],
    // `addUserFunctions` at `:246-278` rewrites `code[]` in place, twice: once to retype the
    // declaration and once for every call site.
    ["userfunc", "function f(a,b) {return a+b;}\nv=f(1,2);"],
    // A user function whose name collides with a built-in takes `:255-258`, the arm that
    // **adds a new symbol** rather than retyping the existing one.
    ["override", "function sin(a) {return a;}\nv=sin(2);"],
    ["macroblock", "macro \"Test\" {v=1;}"],
    ["globals", "var g=1;\nfunction h() {}\n"],
    ["dotted", "s=\"abc\";v=s.length;"],
    ["array", "a=newArray(3);a[0]=1;v=a[0];"],
    ["builtins", "v=sin(0)+cos(0)+sqrt(4)+pow(2,3)+minOf(1,2)+maxOf(1,2)"]
];

function pad3(i) {
    var s = "" + i;
    while (s.length < 3) { s = "0" + s; }
    return s;
}

function dumpTokens() {
    for (var k = 0; k < TOKEN_SOURCES.length; k++) {
        var name = TOKEN_SOURCES[k][0], src = TOKEN_SOURCES[k][1];
        var pgm;
        try {
            pgm = (new Tokenizer()).tokenize(src);
        } catch (e) {
            row("tok", name, "outcome", "THREW " + e);
            continue;
        }
        var sysLoc = SYSTEM_TABLE.get(null).length - 1;
        var code = pgm.getCode();
        var lines = LINE_NUMBERS.get(pgm);
        var table = pgm.getSymbolTable();
        var n = pgm.getSize() + 1;   // getSize() returns `pc`, the index of the last token
        row("tok", name, "src", src);
        row("tok", name, "n", n);
        row("tok", name, "sysLoc", sysLoc);
        row("tok", name, "stLoc", ST_LOC.getInt(pgm));
        row("tok", name, "hasVars", HAS_VARS.getBoolean(pgm));
        row("tok", name, "hasFunctions", HAS_FUNCTIONS.getBoolean(pgm));
        row("tok", name, "macroCount", MACRO_COUNT.getInt(pgm));
        for (var i = 0; i < n; i++) {
            row("tok", name, "t" + pad3(i),
                code[i] + " " + lines[i] + " " + pgm.decodeToken(code[i]));
        }
        for (var j = sysLoc + 1; j <= ST_LOC.getInt(pgm); j++) {
            // **`sym.toString()` and not `sym.type + " " + sym.value + " " + sym.str`.**
            // Written the second way first, and it measured Nashorn rather than ij1:
            // `docs/agents/measuring.md` section 1's rule is that Nashorn prints a Java
            // `double` as a *JavaScript* number, so a symbol holding 50.0 came out `50`
            // and a null `str` came out as the empty string. `Symbol.toString:33-35` is
            // the Java concatenation, where the same two are `50.0` and `null`. 166 of
            // the 839 `tok` cells moved when this line changed and no other cell did.
            row("tok", name, "s" + pad3(j), table[j].toString());
        }
        row("tok", name, "outcome", "OK");
    }
    step(TOKEN_SOURCES.length + " token sources");
}

// ---------------------------------------------------------------------------------------
// The evaluation harness, built to be `ImageMath.applyMacro`'s shape and not a convenience
// of its own: the same `var v,x,y,z,w,h,d,a;` header, the same `function dummy() {}`, the
// same `run(code, null)` then `setVariable` then `run(23)`. A harness that called
// `Interpreter.eval` instead would measure a *different* path -- `eval` sets `evaluating`,
// which changes `toString`'s formatting at `:1566-1567` and sends output to `evalOutput`.
var PC_START = 23;

function harness(body) {
    return "var v,x,y,z,w,h,d,a;\nfunction dummy() {}\n" + body + ";\n";
}

// An 8x8 ramp as the temp current image, because `applyMacro:233-234` installs one and some
// of the built-ins this grades would otherwise have no processor to ask.
function tempImage() {
    var ip = new ByteProcessor(8, 8);
    for (var y = 0; y < 8; y++) {
        for (var x = 0; x < 8; x++) { ip.putPixel(x, y, (y * 8 + x) & 255); }
    }
    return new ImagePlus("t", ip);
}

//: name -> the bindings `setVariable` applies between the two runs. `v` is always bound, as
//: `applyMacro` binds it for every pixel; the rest are bound only where a case names them.
function bind(interp, bindings) {
    interp.setVariable("v", bindings.v === undefined ? 0.0 : bindings.v);
    var keys = ["x", "y", "z", "w", "h", "d", "a"];
    for (var i = 0; i < keys.length; i++) {
        if (bindings[keys[i]] !== undefined) {
            interp.setVariable(keys[i], bindings[keys[i]]);
        }
    }
}

function runBody(body, bindings) {
    var interp = new Interpreter();
    var temp = WindowManager.getTempCurrentImage();
    WindowManager.setTempCurrentImage(tempImage());
    try {
        interp.run(harness(body), null);
        if (interp.wasError()) { return null; }
        bind(interp, bindings || {});
        interp.run(PC_START);
        return interp;
    } finally {
        WindowManager.setTempCurrentImage(temp);
    }
}

// ---------------------------------------------------------------------------------------
// GROUP `expr` -- one numeric expression per case, recorded as the raw bit pattern of the
// double ij1 left in `v`.
//
// The bits and not the printed form, for the reason `docs/agents/measuring.md` section 1
// gives about Nashorn printing a Java double as a JavaScript number: `1.0` comes out `1`,
// and a reference that recorded the rendering would make every integral result mismatch for
// a formatting reason while nothing was wrong. `d` is carried beside it so a human reading
// the TSV can see what the row is about.
var EXPRS = [
    // --- precedence -----------------------------------------------------------------
    ["prec_mul", "v=1+2*3", {}],
    ["prec_mul2", "v=2*3+1", {}],
    ["prec_paren", "v=(1+2)*3", {}],
    ["prec_chain", "v=1+2-3+4", {}],
    ["prec_divmul", "v=8/4*2", {}],
    // `&` at multiplicative precedence: `1+2&3` is `1+(2&3)`, which is 3 and not 1.
    ["prec_and", "v=1+2&3", {}],
    ["prec_shift", "v=1+1<<3", {}],
    ["prec_unary", "v=-2*-3", {}],
    ["prec_notpar", "v=!(1>2)", {}],
    // --- arithmetic, including the parts Java leaves total where Python raises ---------
    ["div_exact", "v=10/4", {}],
    ["div_zero", "v=1/0", {}],
    ["div_negzero", "v=-1/0", {}],
    ["div_zerozero", "v=0/0", {}],
    ["mod", "v=10%3", {}],
    ["mod_neg", "v=-10%3", {}],
    ["mod_negdiv", "v=10%-3", {}],
    ["mod_float", "v=10.5%3", {}],
    ["mod_zero", "v=10%0", {}],
    // --- the (int) narrowings in getTerm and getFactor --------------------------------
    ["bit_and", "v=6&3", {}],
    ["bit_or", "v=6|3", {}],
    ["bit_xor", "v=6^3", {}],
    ["bit_notint", "v=~5", {}],
    ["bit_truncpos", "v=2.9&3", {}],
    ["bit_truncneg", "v=-2.9&3", {}],
    ["shift_left", "v=1<<4", {}],
    ["shift_right", "v=256>>3", {}],
    // `(int)-1 >> 1` is -1 in Java and the shift is arithmetic, not logical.
    ["shift_rightneg", "v=-1>>1", {}],
    ["shift_wrap", "v=1<<33", {}],
    ["shift_overflow", "v=1<<31", {}],
    // `(int)` of a double past Integer.MAX_VALUE saturates (JLS 5.1.3), it does not wrap.
    ["cast_saturate", "v=1e18&-1", {}],
    ["cast_nan", "v=(0/0)&255", {}],
    // --- constants and literals --------------------------------------------------------
    ["const_pi", "v=PI", {}],
    ["const_nan", "v=NaN", {}],
    ["const_true", "v=true", {}],
    ["const_false", "v=false", {}],
    ["lit_hex", "v=0xff", {}],
    ["lit_sci", "v=1.5e-3", {}],
    ["lit_sciplus", "v=2.5e+2", {}],
    ["lit_decimal", "v=0.1+0.2", {}],
    // --- the math built-ins, at edge values -------------------------------------------
    ["sin_0", "v=sin(0)", {}],
    ["sin_pi", "v=sin(PI)", {}],
    ["sin_cell", "v=sin(d/10)", {"d": 22.627416997969522}],
    ["cos_0", "v=cos(0)", {}],
    ["cos_pi", "v=cos(PI)", {}],
    ["tan_0", "v=tan(0)", {}],
    ["tan_halfpi", "v=tan(PI/2)", {}],
    ["exp_0", "v=exp(0)", {}],
    ["exp_1", "v=exp(1)", {}],
    ["exp_big", "v=exp(1000)", {}],
    ["log_1", "v=log(1)", {}],
    ["log_0", "v=log(0)", {}],
    ["log_neg", "v=log(-1)", {}],
    ["sqrt_4", "v=sqrt(4)", {}],
    ["sqrt_neg", "v=sqrt(-1)", {}],
    ["sqrt_2", "v=sqrt(2)", {}],
    ["abs_neg", "v=abs(-3.5)", {}],
    ["abs_nan", "v=abs(0/0)", {}],
    ["floor_pos", "v=floor(2.7)", {}],
    ["floor_neg", "v=floor(-2.1)", {}],
    // `round` is `Math.floor(arg+0.5)` (`Functions.java:415`), which is **not**
    // `Math.round` and not Python's banker's rounding: -2.5 goes to -2, not -3 or -2.
    ["round_half", "v=round(0.5)", {}],
    ["round_neghalf", "v=round(-0.5)", {}],
    ["round_2half", "v=round(2.5)", {}],
    ["round_neg2half", "v=round(-2.5)", {}],
    ["round_big", "v=round(1e17+0.5)", {}],
    ["atan_1", "v=atan(1)", {}],
    ["asin_1", "v=asin(1)", {}],
    ["asin_2", "v=asin(2)", {}],
    ["acos_0", "v=acos(0)", {}],
    ["acos_2", "v=acos(2)", {}],
    ["pow_23", "v=pow(2,3)", {}],
    ["pow_00", "v=pow(0,0)", {}],
    ["pow_negfrac", "v=pow(-8,1/3)", {}],
    ["pow_neg1", "v=pow(2,-1)", {}],
    ["minof", "v=minOf(3,5)", {}],
    ["maxof", "v=maxOf(3,5)", {}],
    ["minof_nan", "v=minOf(0/0,1)", {}],
    ["maxof_nan", "v=maxOf(0/0,1)", {}],
    ["atan2_00", "v=atan2(0,0)", {}],
    ["atan2_11", "v=atan2(1,1)", {}],
    ["atan2_neg", "v=atan2(-1,-1)", {}],
    // --- comparisons and booleans, as numbers -----------------------------------------
    ["cmp_eq", "v=(1==1)", {}],
    ["cmp_neq", "v=(1!=1)", {}],
    ["cmp_gt", "v=(2>1)", {}],
    ["cmp_gte", "v=(2>=2)", {}],
    ["cmp_lt", "v=(1<2)", {}],
    ["cmp_lte", "v=(2<=2)", {}],
    ["cmp_nan", "v=((0/0)==(0/0))", {}],
    ["logic_and", "v=(1&&0)", {}],
    ["logic_or", "v=(1||0)", {}],
    ["logic_both", "v=((1<2)&&(3>2))", {}],
    ["logic_chain", "v=((0||0)||1)", {}],
    ["not_0", "v=!0", {}],
    ["not_1", "v=!1", {}],
    // `compareToIgnoreCase`, so string equality in this language is case-blind.
    ["strcmp_eq", "v=(\"abc\"==\"abc\")", {}],
    ["strcmp_case", "v=(\"abc\"==\"ABC\")", {}],
    ["strcmp_lt", "v=(\"abc\"<\"abd\")", {}],
    // --- variables, assignment operators and the two increments ------------------------
    ["var_plus", "v=v+1", {"v": 41}],
    ["var_bound", "v=x*y", {"x": 6, "y": 7}],
    ["var_cell", "v=v+50*sin(d/10)", {"v": 18, "d": 22.627416997969522}],
    ["assign_plus", "v=1;v+=2", {}],
    ["assign_minus", "v=10;v-=3", {}],
    ["assign_mul", "v=3;v*=4", {}],
    ["assign_div", "v=10;v/=4", {}],
    ["inc_post", "v=1;w=v++;v=v*10+w", {}],
    ["inc_pre", "v=1;w=++v;v=v*10+w", {}],
    ["dec_post", "v=5;w=v--;v=v*10+w", {}],
    ["dec_pre", "v=5;w=--v;v=v*10+w", {}],
    ["chain_assign", "v=w=3", {}],
    // --- statements --------------------------------------------------------------------
    ["if_true", "if (1<2) v=10; else v=20", {}],
    ["if_false", "if (1>2) v=10; else v=20", {}],
    ["if_noelse", "v=7; if (1>2) v=10", {}],
    ["if_nested", "if (1<2) { if (2<3) v=1; else v=2; } else v=3", {}],
    ["for_sum", "v=0; for (i=0;i<5;i++) v+=i", {}],
    ["for_nested", "v=0; for (i=0;i<3;i++) for (j=0;j<3;j++) v++", {}],
    ["for_break", "v=0; for (i=0;i<10;i++) { if (i==5) break; v+=i; }", {}],
    // `doFor`'s catch at `:637-643` handles `BREAK` and lets every other `MacroException`
    // fall through -- so a `continue` reaches the increment rather than skipping it.
    ["for_continue", "v=0; for (i=0;i<5;i++) { if (i==2) continue; v+=i; }", {}],
    ["for_multi", "v=0; for (i=0,j=10;i<j;i++,j--) v++", {}],
    ["while_sum", "v=0; i=0; while (i<5) { v+=i; i++; }", {}],
    ["while_break", "v=0; i=0; while (i<10) { if (i==4) break; v+=i; i++; }", {}],
    ["do_once", "v=0; i=10; do { v++; i++; } while (i<5)", {}],
    ["do_loop", "v=0; i=0; do { v+=i; i++; } while (i<5)", {}],
    ["block", "{ v=1; v+=2; }", {}],
    // --- user functions -----------------------------------------------------------------
    ["func_add", "function f(a,b) {return a+b;} v=f(3,4)", {}],
    ["func_recur", "function fact(n) {if (n<=1) return 1; return n*fact(n-1);} v=fact(5)", {}],
    ["func_noret", "function g(a) {} v=1", {}],
    ["func_local", "function g(a) {b=a*2; return b;} b=99; v=g(3)+b", {}],
    ["func_nested", "function f(a){return a+1;} function g(a){return f(a)*2;} v=g(3)", {}],
    // --- arrays ---------------------------------------------------------------------------
    ["arr_new", "a=newArray(3); a[0]=5; a[1]=6; v=a[0]+a[1]", {}],
    ["arr_len", "a=newArray(4); v=a.length", {}],
    ["arr_init", "a=newArray(1,2,3); v=a[2]", {}],
    // --- getPixel, the one image built-in `ImageMath.hasGetPixel` turns on ---------------
    ["getpixel", "v=getPixel(3,4)", {}],
    ["getpixel_expr", "v=getPixel(x+1,y+1)", {"x": 2, "y": 2}]
];

function dumpExprs() {
    for (var i = 0; i < EXPRS.length; i++) {
        var name = EXPRS[i][0], body = EXPRS[i][1], bindings = EXPRS[i][2];
        row("expr", name, "src", body);
        var interp;
        try {
            interp = runBody(body, bindings);
        } catch (e) {
            row("expr", name, "outcome", "THREW " + e);
            continue;
        }
        if (interp === null) {
            row("expr", name, "outcome", "ERROR");
            continue;
        }
        var d = interp.getVariable("v");
        row("expr", name, "bits", Double_.doubleToRawLongBits(d));
        row("expr", name, "d", Double_.toString(d));
        row("expr", name, "outcome", "OK");
    }
    step(EXPRS.length + " expressions");
}

// ---------------------------------------------------------------------------------------
// GROUP `str` -- string results, read back through `getStringVariable`.
//
// `Interpreter.toString` at `:1562-1575` is what a number looks like when it reaches a
// string: integral values go through `IJ.d2s(x,0)` and the rest through `IJ.d2s(x,4,9)`
// with trailing zeros stripped. That is four decimals, not Java's `Double.toString`, and it
// is the formatting every `"x="+v` in the language produces.
var STRS = [
    ["cat_two", "s=\"a\"+\"b\""],
    ["cat_int", "s=\"n=\"+5"],
    ["cat_float", "s=\"n=\"+1.5"],
    ["cat_third", "s=\"n=\"+(1/3)"],
    ["cat_long", "s=\"n=\"+(2/3)"],
    ["cat_tiny", "s=\"n=\"+0.00001"],
    ["cat_neg", "s=\"n=\"+(-1.25)"],
    ["cat_big", "s=\"n=\"+1e10"],
    ["cat_nan", "s=\"n=\"+(0/0)"],
    ["cat_inf", "s=\"n=\"+(1/0)"],
    ["cat_expr", "s=\"\"+(1+2)"],
    ["cat_plusequal", "s=\"a\"; s+=\"b\""],
    ["escape_tab", "s=\"a\\tb\""],
    ["escape_nl", "s=\"a\\nb\""],
    ["escape_quote", "s=\"a\\\"b\""],
    ["single_quote", "s='abc'"],
    ["upper", "s=toUpperCase(\"aBc\")"],
    ["lower", "s=toLowerCase(\"aBc\")"],
    ["substr", "s=substring(\"abcdef\",1,3)"],
    ["d2s_2", "s=d2s(1.23456,2)"],
    ["d2s_0", "s=d2s(1.6,0)"],
    ["dotted_len", "s=\"abcd\"; t=\"\"+s.length"]
];

function dumpStrs() {
    for (var i = 0; i < STRS.length; i++) {
        var name = STRS[i][0], body = STRS[i][1];
        row("str", name, "src", body);
        var interp;
        try {
            interp = runBody(body, {});
        } catch (e) {
            row("str", name, "outcome", "THREW " + e);
            continue;
        }
        if (interp === null) {
            row("str", name, "outcome", "ERROR");
            continue;
        }
        var s = interp.getStringVariable("s");
        row("str", name, "s", s === null ? "<null>" : s);
        row("str", name, "outcome", "OK");
    }
    step(STRS.length + " string cases");
}

// ---------------------------------------------------------------------------------------
// GROUP `pgm` -- whole small programs, with several variables read out of each, because an
// expression grades one value and a program grades the stack it left behind.
var PGMS = [
    ["swap", "a=1;b=2;t=a;a=b;b=t", ["a", "b", "t"]],
    ["fib", "a=0;b=1;for(i=0;i<10;i++){t=a+b;a=b;b=t;}", ["a", "b", "i"]],
    ["gcd", "a=48;b=18;while(b!=0){t=b;b=a%b;a=t;}", ["a", "b"]],
    ["scope", "function f(n){m=n*2;return m;} m=7; r=f(3)", ["m", "r"]],
    ["globalvar", "var g; function f(){g=5;} f(); r=g", ["g", "r"]],
    ["accum", "s=0;n=0;for(i=1;i<=10;i++){s+=i;n++;}", ["s", "n"]],
    ["nestedbreak", "c=0;for(i=0;i<4;i++){for(j=0;j<4;j++){if(j==2)break;c++;}}", ["c", "i", "j"]],
    ["cellloop", "s=0;for(q=0;q<8;q++){s+=floor(50*sin(q/10));}", ["s", "q"]]
];

function dumpPgms() {
    for (var i = 0; i < PGMS.length; i++) {
        var name = PGMS[i][0], body = PGMS[i][1], want = PGMS[i][2];
        row("pgm", name, "src", body);
        var interp;
        try {
            interp = runBody(body, {});
        } catch (e) {
            row("pgm", name, "outcome", "THREW " + e);
            continue;
        }
        if (interp === null) {
            row("pgm", name, "outcome", "ERROR");
            continue;
        }
        for (var j = 0; j < want.length; j++) {
            var d = interp.getVariable2(want[j]);
            row("pgm", name, want[j] + ".bits", Double_.doubleToRawLongBits(d));
            row("pgm", name, want[j] + ".d", Double_.toString(d));
        }
        row("pgm", name, "outcome", "OK");
    }
    step(PGMS.length + " programs");
}

// ---------------------------------------------------------------------------------------
// GROUP `cell` -- `command-effects.tsv:315`'s own two specimens, rebuilt from arithmetic and
// run through `ImageMath.applyMacro` itself.
//
// ADR 0014's specimens, and the recipe is the one `tools/surface_plotter_survey` reproduces
// in Python: a is 64x64x17 8-bit, b is 96x64x16 16-bit with a 60000..65535 display range.
// The row's precondition puts a 32,32,16,16 ROI on both and edits pixel (0,1) by one, and
// `ImageMath` carries `SUPPORTS_MASKING`, so what `applyMacro` sees is the ROI rectangle.
// Each specimen's **own** digest is recorded beside the result, for `tools/plot_reference.js`'
// reason (#570): the rebuild is checked before the arm is.
var MD = MessageDigest.getInstance("SHA-256");

function hex8(dg) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = dg[i] & 255;
        s += (v < 16 ? "0" : "") + java.lang.Integer.toHexString(v);
    }
    return s;
}

// `command_effects.js:685-694`. A `byte[]` goes in raw; everything else goes through a
// `ByteBuffer` and is therefore big-endian.
function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") { return px; }
    var ByteBuffer = Java.type("java.nio.ByteBuffer");
    if (cn === "[S") {
        var bs = ByteBuffer.allocate(px.length * 2);
        bs.asShortBuffer().put(px);
        return bs.array();
    }
    if (cn === "[I") {
        var bi = ByteBuffer.allocate(px.length * 4);
        bi.asIntBuffer().put(px);
        return bi.array();
    }
    var bf = ByteBuffer.allocate(px.length * 4);
    bf.asFloatBuffer().put(px);
    return bf.array();
}

function stackDigest(imp) {
    var st = imp.getStack();
    MD.reset();
    for (var i = 1; i <= st.getSize(); i++) { MD.update(bytesOf(st.getPixels(i))); }
    return hex8(MD.digest());
}

// `tools/surface_plotter_survey.specimen_pixels`' arithmetic, in ES5 -- which is itself
// `tools/command_effects.js:1922-1955` written out a second time, so that two independent
// spellings of the same recipe have to agree before either is believed.
function specimen(which) {
    var w = which === "a" ? 64 : 96, h = 64, n = which === "a" ? 17 : 16;
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = which === "a" ? new ByteProcessor(w, h) : new ShortProcessor(w, h);
        for (var y = 0; y < h; y++) {
            for (var x = 0; x < w; x++) {
                var val;
                if (which === "a") {
                    val = (x * 4 + y * 7 + z * 11) % 256;
                } else if (z === 1) {
                    val = 61000 + ((x * 5 + y * 13) % 2000);
                } else {
                    val = 60000 + ((x * 5 + y * 13 + z * 29) % 5536);
                }
                ip.putPixel(x, y, val);
            }
        }
        // The four planted extremes: specimen a's slice 1 carries 0, 255, 127 and 128, and
        // specimen b's slice 2 carries the 16-bit ends.
        if (which === "a" && z === 1) {
            ip.putPixel(0, 0, 0); ip.putPixel(1, 0, 255);
            ip.putPixel(2, 0, 127); ip.putPixel(3, 0, 128);
        }
        if (which === "b" && z === 2) {
            ip.putPixel(0, 0, 65535); ip.putPixel(1, 0, 60000);
        }
        st.addSlice("s" + z, ip);
    }
    var imp = new ImagePlus("s.tif", st);
    if (which === "b") { imp.setDisplayRange(60000, 65535); }
    return imp;
}

function dumpCell() {
    var names = ["a", "b"];
    for (var i = 0; i < names.length; i++) {
        var which = names[i];
        var imp = specimen(which);
        // The precondition's one undoable edit -- `pre_a`'s `edit=0,1:18>19` and `pre_b`'s
        // `edit=0,1:61013>61014`, which is pixel (0,1) of slice 1 raised by one. It is part
        // of the digest, so a rebuild without it reproduces nothing.
        var one = imp.getStack().getProcessor(1);
        one.putPixel(0, 1, one.getPixel(0, 1) + 1);
        row("cell", which, "pre", stackDigest(imp));
        imp.setRoi(new Roi(32, 32, 16, 16));
        var ip = imp.getProcessor();
        ip.setRoi(imp.getRoi());
        ip.setSliceNumber(1);
        try {
            ImageMath.applyMacro(ip, "v=v+50*sin(d/10)", false);
        } catch (e) {
            row("cell", which, "outcome", "THREW " + e);
            continue;
        }
        row("cell", which, "post", stackDigest(imp));
        ip.resetMinAndMax();
        row("cell", which, "dmin", ip.getMin());
        row("cell", which, "dmax", ip.getMax());
        row("cell", which, "outcome", "OK");
    }
    step("2 cell specimens");
}

// ---------------------------------------------------------------------------------------
// GROUP `jar` -- the bytes of the macro `Image ▸ Color ▸ Invert LUTs` runs.
//
// `SimpleCommands.java:60` is `IJ.runMacroFile("ij.jar:InvertAllLuts", null)` and
// `Macro_Runner.runMacroFromIJJar:218-220` reads `/macros/InvertAllLuts.txt` off a **class
// loader resource** -- so the macro is not a file on disk anywhere, it is 68 lines inside
// `ij-1.54p.jar`. PyFiji cannot read that jar at run time, so it commits a copy; this group
// is what makes the copy checkable rather than assumed.
//
// **Both the raw bytes and the decoded string, because the two disagree and ij1 picks the
// second.** `:221` is `new InputStreamReader(is)` with no charset, which is the JVM default
// (`Cp1252` on this box), and line 6 of the macro is a contributor's name with a non-ASCII
// letter in it. A port that committed the resource as UTF-8 would hold different bytes for
// the same characters; one that committed the bytes and decoded them as UTF-8 would hold
// different characters for the same bytes. Only one of the two can be reproduced from the
// other, and this group records which.
var JAR_MACROS = ["InvertAllLuts", "ShowAllLuts", "MeasureStack", "Search"];

function dumpJar() {
    var stream, i;
    for (i = 0; i < JAR_MACROS.length; i++) {
        var name = JAR_MACROS[i];
        // `runMacroFromIJJar:215-216`'s own fallback class, because `IJ.getInstance()` is
        // null here exactly as it is under a macro-driven headless run.
        stream = (new ImageStack()).getClass()
                     .getResourceAsStream("/macros/" + name + ".txt");
        if (stream === null) {
            row("jar", name, "outcome", "ERROR no such resource");
            continue;
        }
        var buf = new ByteArray(65536);
        var out = Java.type("java.io.ByteArrayOutputStream");
        var sink = new out();
        var n;
        while ((n = stream.read(buf)) > 0) { sink.write(buf, 0, n); }
        stream.close();
        var bytes = sink.toByteArray();
        MD.reset();
        MD.update(bytes);
        row("jar", name, "bytes", bytes.length);
        row("jar", name, "sha8", hex8(MD.digest()));
        // What `:221-226` hands the tokenizer: the same stream through the default charset.
        var text = new (Java.type("java.lang.String"))(bytes);
        row("jar", name, "chars", text.length());
        row("jar", name, "charset", System.getProperty("file.encoding"));
        MD.reset();
        MD.update(text.getBytes("UTF-8"));
        row("jar", name, "utf8sha8", hex8(MD.digest()));
        row("jar", name, "outcome", "OK");
    }
    step(JAR_MACROS.length + " jar resources");
}

// ---------------------------------------------------------------------------------------
// GROUP `builtin` -- one arm of one built-in per case, against an image this script owns.
//
// The committed cell for `Invert LUTs` is **one LUT digest**, so it grades the eight
// built-ins the macro calls as a single conjunction: get one of them wrong and the digest
// is wrong, with nothing to say which. These cases are the decomposition. Each runs against
// a fresh three-slice 8-bit image, because `setLut` mutates the colour model and a shared
// one would make every case after the first depend on the order they are listed in.
var BUILTIN_IMAGE = {w: 8, h: 6, n: 3};

function builtinImage() {
    var st = new ImageStack(BUILTIN_IMAGE.w, BUILTIN_IMAGE.h);
    for (var z = 1; z <= BUILTIN_IMAGE.n; z++) {
        var ip = new ByteProcessor(BUILTIN_IMAGE.w, BUILTIN_IMAGE.h);
        for (var y = 0; y < BUILTIN_IMAGE.h; y++) {
            for (var x = 0; x < BUILTIN_IMAGE.w; x++) {
                ip.putPixel(x, y, (x * 7 + y * 13 + z * 3) % 256);
            }
        }
        st.addSlice("b" + z, ip);
    }
    return new ImagePlus("b.tif", st);
}

// **One run, not `runBody`'s two.** `runBody` is `ImageMath.applyMacro`'s shape -- tokenize
// and run the whole wrapper, then re-enter at `PCStart` for every pixel -- which runs the
// body twice. Every `expr` case is idempotent so that costs nothing there; `setlut_invert`
// is not, and a double inversion is the identity. These cases are run the way
// `Macro_Runner.runMacro:162-163` runs a macro file, which is also the door the landing row
// takes.
// The interpreter is the **caller's**, so a body that unwinds still leaves one to ask what
// went wrong -- see `dumpBuiltins`' catch.
function runWith(interp, imp, body) {
    var temp = WindowManager.getTempCurrentImage();
    WindowManager.setTempCurrentImage(imp);
    try {
        interp.run(body, null);
        return interp;
    } finally {
        WindowManager.setTempCurrentImage(temp);
    }
}

// Each case is `[name, body, reads]`, where `reads` names the variables to record. A name
// ending in `$` is read as a string; everything else as a double's raw bits.
var BUILTINS = [
    // --- `requires`, `Functions.java:1181-1184` ---------------------------------------
    // `IJ.versionLessThan` compares `ImageJ.VERSION` as a **string**, so the test the macro
    // writes -- `requires("1.53o")` -- is `"1.54p".compareTo("1.53o")<0`. `1.6` losing to
    // `1.54` is the shape that makes a numeric port wrong, and `req_ten` is that case.
    ["req_met", "requires(\"1.53o\"); v=1", ["v"]],
    ["req_equal", "requires(\"1.54p\"); v=2", ["v"]],
    ["req_ten", "requires(\"1.6\"); v=3", ["v"]],
    // --- `getDimensions`, `:5107-5120` ------------------------------------------------
    ["getdims", "getDimensions(w,h,c,s,f); v=w*1e6+h*1e4+c*1e2+s", ["v", "f"]],
    ["getdims_order", "getDimensions(a1,a2,a3,a4,a5); v=a4", ["v"]],
    // --- `getLut`, `:1989-2013` -------------------------------------------------------
    ["getlut_len", "getLut(r,g,b); v=r.length*1e6+g.length*1e3+b.length", ["v"]],
    ["getlut_ramp", "getLut(r,g,b); v=r[0]*1e6+r[128]*1e3+r[255]", ["v"]],
    ["getlut_unsigned", "getLut(r,g,b); v=r[200]", ["v"]],
    ["getlut_grey", "getLut(r,g,b); v=(r[77]==g[77])+(g[77]==b[77])", ["v"]],
    // --- `setLut`, `:2015-2041` -------------------------------------------------------
    ["setlut_invert",
     "getLut(r,g,b); for(i=0;i<256;i++){r[i]=255-r[i];g[i]=255-g[i];b[i]=255-b[i];}"
     + " setLut(r,g,b); getLut(p,q,t); v=p[0]*1e3+p[255]", ["v"]],
    // `(byte)reds[i]` at `:2032` is a Java **double->byte** cast: narrow to int (saturating,
    // toward zero) then keep the low eight bits. 255.9 is 255, 256 is 0 and -1 is 255.
    ["setlut_cast",
     "getLut(r,g,b); r[0]=255.9; r[1]=256; r[2]=-1; r[3]=0.9; r[4]=1e10; r[5]=-1e10;"
     + " setLut(r,g,b); getLut(p,q,t); v=p[0]*1e10+p[1]*1e8+p[2]*1e5+p[3]*1e3+p[4]",
     ["v"]],
    ["setlut_cast5", "getLut(r,g,b); r[5]=-1e10; setLut(r,g,b); getLut(p,q,t); v=p[5]",
     ["v"]],
    // `:2021-2022` -- three arrays of one length, checked before the image is touched.
    ["setlut_short",
     "getLut(r,g,b); g=newArray(4); setLut(r,g,b); v=1", ["v"]],
    // `setLut` is what clears the threshold, through `ImageProcessor.setColorModel:196`.
    // **Measured and gated**: the only way to ask a macro about a threshold is
    // `setThreshold`/`getThreshold`, two built-ins outside this slice, so the port cannot
    // drive this case -- see `macro_survey.GATED`. The `lut` group and
    // `command-effects.tsv:169` both grade the same statement from outside the language.
    ["setlut_clears_threshold",
     "setThreshold(10,20); getLut(r,g,b); setLut(r,g,b); getThreshold(lo,hi); v=lo",
     ["v"]],
    // --- `is`, `:4862-4906` -----------------------------------------------------------
    // `arg.contains("invert") && arg.contains("lut")` after `toLowerCase(Locale.US)`, so the
    // test is two substrings in any order and any case -- not the string the macro spells.
    ["is_invlut_default", "v=is(\"Inverting LUT\")", ["v"]],
    ["is_invlut_lower", "v=is(\"inverting lut\")", ["v"]],
    ["is_invlut_reordered", "v=is(\"lut inverted\")", ["v"]],
    ["is_invlut_after_setlut",
     "getLut(r,g,b); for(i=0;i<256;i++){r[i]=255-r[i];g[i]=255-g[i];b[i]=255-b[i];}"
     + " setLut(r,g,b); v=is(\"Inverting LUT\")", ["v"]],
    // The two spellings again on an image whose answer is *true*, which is what separates
    // the `contains` matching from a string equality: a default LUT answers 0 to every
    // spelling, so the three cases above agree for a reason that is not the matching.
    ["is_invlut_lower_after_setlut",
     "getLut(r,g,b); for(i=0;i<256;i++){r[i]=255-r[i];g[i]=255-g[i];b[i]=255-b[i];}"
     + " setLut(r,g,b); v=is(\"inverting lut\")", ["v"]],
    ["is_invlut_reordered_after_setlut",
     "getLut(r,g,b); for(i=0;i<256;i++){r[i]=255-r[i];g[i]=255-g[i];b[i]=255-b[i];}"
     + " setLut(r,g,b); v=is(\"lut inverted\")", ["v"]],
    ["is_invalid", "v=is(\"no such thing\")", ["v"]],
    ["is_composite", "v=is(\"composite\")", ["v"]],
    ["is_hyperstack", "v=is(\"hyperstack\")", ["v"]],
    ["is_batch", "v=is(\"batch mode\")", ["v"]],
    ["is_changes", "v=is(\"changes\")", ["v"]],
    ["is_locked", "v=is(\"locked\")", ["v"]],
    ["is_grayscale", "v=is(\"grayscale\")", ["v"]],
    ["is_binary", "v=is(\"binary\")", ["v"]],
    ["is_virtual", "v=is(\"virtual stack\")", ["v"]],
    ["is_area", "v=is(\"area\")", ["v"]],
    ["is_line", "v=is(\"line\")", ["v"]],
    ["is_inverty", "v=is(\"inverty\")", ["v"]],
    ["is_fft", "v=is(\"fft\")", ["v"]],
    ["is_global", "v=is(\"global\")", ["v"]],
    ["is_animated", "v=is(\"animated\")", ["v"]],
    // --- `Stack`, `:5328-5422` --------------------------------------------------------
    ["stack_size", "v=Stack.size", ["v"]],
    ["stack_ishyper", "v=Stack.isHyperstack", ["v"]],
    ["stack_ishyper_s", "v=Stack.isHyperStack", ["v"]],
    ["stack_setchannel", "Stack.setChannel(1); Stack.getPosition(c,z,t); v=c*100+z*10+t",
     ["v"]],
    ["stack_setslice", "Stack.setSlice(2); Stack.getPosition(c,z,t); v=c*100+z*10+t",
     ["v"]],
    ["stack_setframe", "Stack.setFrame(1); Stack.getPosition(c,z,t); v=c*100+z*10+t",
     ["v"]],
    ["stack_setpos", "Stack.setPosition(1,3,1); Stack.getPosition(c,z,t); v=c*100+z*10+t",
     ["v"]],
    ["stack_getdims", "Stack.getDimensions(w,h,c,s,f); v=w*1e6+h*1e4+c*1e2+s", ["v"]],
    ["stack_unrecognized", "Stack.nosuchthing(); v=1", ["v"]],
    // --- `Property`, `:8220-8281` -----------------------------------------------------
    ["prop_missing", "s=Property.get(\"nope\")", ["s$"]],
    ["prop_roundtrip", "Property.set(\"k\",\"one\"); s=Property.get(\"k\")", ["s$"]],
    // `:8235` -- an **empty** value is stored as null, which `ImagePlus.setProp:1530-1531`
    // reads as *remove the key*. So `Property.set(k,"")` is a delete and not a blanking.
    ["prop_empty_removes",
     "Property.set(\"k\",\"one\"); Property.set(\"k\",\"\"); s=Property.get(\"k\")",
     ["s$"]],
    // `getVariableFunction:324-325` turns `doProperty`'s null into `new Variable(NaN)`, so
    // a bare `Property.set(...)` statement evaluates to NaN -- and `doStatement:336-337`
    // drops a `"NaN"` without logging it. That is why a void member reads as an expression.
    ["prop_set_is_nan", "v=1; Property.set(\"k\",\"one\"); v=2", ["v"]],
    ["prop_getnumber",
     "Property.set(\"n\",\"3.5\"); v=Property.getNumber(\"n\")", ["v"]],
    ["prop_getnumber_missing", "v=Property.getNumber(\"nope\")", ["v"]],
    ["prop_getvalue", "Property.set(\"n\",\"7\"); v=Property.getValue(\"n\")", ["v"]],
    ["prop_getinfo", "s=Property.getInfo()", ["s$"]],
    ["prop_getlist_empty", "s=Property.getList()", ["s$"]],
    ["prop_getlist_two",
     "Property.set(\"b\",\"2\"); Property.set(\"a\",\"1\"); s=Property.getList()", ["s$"]],
    ["prop_slicelabel", "s=Property.getSliceLabel()", ["s$"]],
    ["prop_slicelabel_n", "s=Property.getSliceLabel(2)", ["s$"]],
    ["prop_unrecognized", "Property.nosuchthing(); v=1", ["v"]],
    // --- `updateDisplay`, `:1087-1093` ------------------------------------------------
    // The guard is `updateNeeded`, a field only `setLut`, `setPixel` and their kin set, so
    // a bare `updateDisplay()` is a no-op that still has to parse its empty parentheses.
    ["updatedisplay_alone", "updateDisplay(); v=1", ["v"]],
    ["updatedisplay_after_setlut",
     "getLut(r,g,b); setLut(r,g,b); updateDisplay(); v=2", ["v"]],
    // --- the macro's own two helper functions, which no built-in covers ----------------
    // `HSV_from_RGB`/`RGB_from_HSV` are ordinary user functions returning arrays, and they
    // are where the 256-step hue arithmetic lives. Graded apart from the LUT digest so a
    // disagreement says which half.
    ["hsv_grey",
     "a=HSV_from_RGB(128,128,128); v=a[0]*1e6+a[1]*1e3+a[2];"
     + " function HSV_from_RGB(r,g,b){v2=maxOf(r,maxOf(g,b));c=v2-minOf(r,minOf(g,b));"
     + "h=0;if(c>0){if(v2==r)h=256/6*(0+g-b)/c;if(v2==g)h=256/6*(2+(b-r)/c);"
     + "if(v2==b)h=256/6*(4+(r-g)/c);}h=(h+256)%256;s2=0;if(v2>0)s2=c/v2*256;"
     + "return newArray(h,s2,v2);}", ["v"]],
    ["hsv_red",
     "a=HSV_from_RGB(255,0,0); v=a[0]*1e6+a[1]*1e3+a[2];"
     + " function HSV_from_RGB(r,g,b){v2=maxOf(r,maxOf(g,b));c=v2-minOf(r,minOf(g,b));"
     + "h=0;if(c>0){if(v2==r)h=256/6*(0+g-b)/c;if(v2==g)h=256/6*(2+(b-r)/c);"
     + "if(v2==b)h=256/6*(4+(r-g)/c);}h=(h+256)%256;s2=0;if(v2>0)s2=c/v2*256;"
     + "return newArray(h,s2,v2);}", ["v"]],
    // --- #612's slice: `macros/ShowAllLuts.txt`'s drawing block ------------------------
    // **BATCH MODE IS ALREADY ON IN THIS HARNESS AND THAT IS WHY THESE CASES CAN OPEN
    // IMAGES.** `runWith` calls `interp.run(body, null)`, the two-argument overload, whose
    // `:103-104` sets batch mode when `IJ.getInstance()` is null — which it is under
    // `jjs`. So `newImage` registers its image in `Interpreter.imageTable` and shows no
    // window, exactly as `macros/ShowAllLuts.txt:6` arranges with `setBatchMode(true)`.
    // `macro_survey._no_image_j` is the port side of the same precondition.
    //
    // --- `getList`, `:4916-4955` ------------------------------------------------------
    // Three of the five keys are here and two are gated: `java.properties` and
    // `threshold.methods` name mechanisms of their own. `luts` is gated for a reason
    // neither side can fix — see `macro_survey.BUILTIN_GATES`.
    ["getlist_bad", "a=getList(\"nope\"); v=1", ["v"]],
    ["getlist_titles", "a=getList(\"image.titles\"); v=a.length", ["v"]],
    ["getlist_windows", "a=getList(\"window.titles\"); v=a.length", ["v"]],
    ["getlist_titles_after_new",
     "newImage(\"ramp\",\"8-bit Ramp\",8,8,1); a=getList(\"image.titles\"); v=a.length",
     ["v"]],
    ["getlist_titles_name",
     "newImage(\"ramp\",\"8-bit Ramp\",8,8,1); a=getList(\"image.titles\"); s=a[0]",
     ["s$"]],
    ["getlist_threshold", "a=getList(\"threshold.methods\"); v=a.length", ["v"]],
    ["getlist_props", "a=getList(\"java.properties\"); v=a.length>0", ["v"]],
    ["getlist_luts", "a=getList(\"LUTs\"); v=a.length", ["v"]],
    // --- `newImage`, `:3558-3581`, and the two type strings `ShowAllLuts.txt` asks for -
    ["newimage_ramp",
     "newImage(\"ramp\",\"8-bit Ramp\",256,32,1); getDimensions(w,h,c,s,f); v=w*1e4+h",
     ["v"]],
    // The ramp's own arithmetic, which is `NewImage.createByteImage`'s and not this
    // built-in's -- three pixels of it, so a wrong ramp is a wrong number here.
    ["newimage_ramp_px",
     "newImage(\"ramp\",\"8-bit Ramp\",256,32,1);"
     + " v=getPixel(0,0)*1e6+getPixel(128,0)*1e3+getPixel(255,31)", ["v"]],
    // **An RGB pixel is a negative number**: `ColorProcessor.getPixel` returns the packed
    // int with its alpha byte and `:983` widens it to a double, so white is -1.
    ["newimage_rgb_px", "newImage(\"luts\",\"RGB White\",8,8,1); v=getPixel(0,0)", ["v"]],
    ["newimage_stack", "newImage(\"s\",\"8-bit Ramp\",8,8,3); v=nSlices", ["v"]],
    // `:3572`'s size check runs **after** every argument is parsed.
    ["newimage_zero_w", "newImage(\"z\",\"8-bit Ramp\",0,8,1); v=1", ["v"]],
    // --- `selectWindow`, `:709-718` ---------------------------------------------------
    // The batch arm of `IJ.selectWindow(String)`: two images with no windows, and the
    // first one is found by title out of `WindowManager.getIDList`'s batch half.
    ["selectwindow_batch",
     "newImage(\"ramp\",\"8-bit Ramp\",256,32,1); newImage(\"luts\",\"RGB White\",256,48,1);"
     + " selectWindow(\"ramp\"); getDimensions(w,h,c,s,f); v=w*1e4+h", ["v"]],
    ["selectwindow_missing",
     "newImage(\"ramp\",\"8-bit Ramp\",8,8,1); selectWindow(\"nope\"); v=1", ["v"]],
    // --- `rename`, `:168` — the one built-in that is a `case` label and no method -----
    ["rename_then_select",
     "newImage(\"ramp\",\"8-bit Ramp\",8,8,1); rename(\"Lookup Tables\");"
     + " selectWindow(\"Lookup Tables\"); v=1", ["v"]],
    ["rename_old_gone",
     "newImage(\"ramp\",\"8-bit Ramp\",8,8,1); rename(\"zz\"); selectWindow(\"ramp\"); v=1",
     ["v"]],
    // --- `setBatchMode`, `:3444-3504` -------------------------------------------------
    ["batch_enter", "setBatchMode(true); v=is(\"batch mode\")", ["v"]],
    ["batch_exit", "setBatchMode(false); v=is(\"batch mode\")", ["v"]],
    ["batch_roundtrip",
     "newImage(\"a\",\"8-bit Ramp\",8,8,1); setBatchMode(false); v=is(\"batch mode\")",
     ["v"]],
    ["batch_nonboolean", "setBatchMode(2); v=1", ["v"]],
    // --- the colour setters, `:720-760` -----------------------------------------------
    // **One argument is a packed int and three are channels** (`:727`), so 255 is blue.
    ["setfg_triple", "setForegroundColor(1,2,3); v=1", ["v"]],
    ["setfg_packed", "setForegroundColor(255); v=1", ["v"]],
    ["setbg_triple", "setBackgroundColor(4,5,6); v=1", ["v"]],
    // --- `setColor`'s three arms, `:762-792` ------------------------------------------
    ["setcolor_triple", "setColor(0,0,0); v=1", ["v"]],
    ["setcolor_clamp", "setColor(-5,300,128); v=1", ["v"]],
    // `getColor`'s own thirteen-name table (`:651-685`), which is not `Colors.getColor`'s
    // eleven: `pink` is in this one and not in that one.
    ["setcolor_name", "setColor(\"pink\"); v=1", ["v"]],
    ["setcolor_badname", "setColor(\"chartreuse\"); v=1", ["v"]],
    ["setcolor_hex", "setColor(\"#0000ff\"); v=1", ["v"]],
    ["setcolor_value", "setColor(128); v=1", ["v"]],
    // --- `setJustification`, `:1125-1133`, and `setFont`, `:3180-3205` ----------------
    // An unrecognised word is left-justified and not an error.
    ["setjust_center", "setJustification(\"center\"); v=1", ["v"]],
    ["setjust_typo", "setJustification(\"centre\"); v=1", ["v"]],
    ["setfont_anti", "setFont(\"SansSerif\",12,\"antialiased\"); v=1", ["v"]],
    ["setfont_user", "setFont(\"user\"); v=1", ["v"]],
    // --- `makeRectangle`, `:877-902` --------------------------------------------------
    // `:890`'s rounded arm wants a corner diameter this port does not draw with.
    ["makerect_arc", "makeRectangle(0,0,4,4,3); v=1", ["v"]],
    // --- `drawString`, `:1095-1117` ---------------------------------------------------
    // Every case that reads a drawn pixel is **gated**, and the reason is this file's own
    // `:51`: `java.awt.headless` is `true` here and `false` in
    // `tools/glyph_pixels_reference.js`. LCD subpixel rasterization reads the desktop's
    // font-smoothing hints, so the two environments draw different pixels — measured, and
    // see `macro_survey.BUILTIN_GATES`. The case is kept so the gate has a subject.
    ["drawstring_black",
     "newImage(\"luts\",\"RGB White\",64,32,1); setFont(\"SansSerif\",12,\"antialiased\");"
     + " setJustification(\"center\"); setColor(0,0,0); drawString(\"Fire\",32,24);"
     + " v=getPixel(32,20)*1e3+getPixel(0,0)", ["v"]],
    ["drawstring_background",
     "newImage(\"luts\",\"RGB White\",64,32,1); setColor(0,0,0);"
     + " drawString(\"Fire\",0,12,\"white\"); v=getPixel(2,8)", ["v"]]
];

function dumpBuiltins() {
    for (var i = 0; i < BUILTINS.length; i++) {
        var name = BUILTINS[i][0], body = BUILTINS[i][1], reads = BUILTINS[i][2];
        row("builtin", name, "src", body);
        var interpSoFar = new Interpreter();
        var interp;
        try {
            interp = runWith(interpSoFar, builtinImage(), body);
        } catch (e) {
            // **An expected outcome and not a failed case.** Five of these bodies ask a
            // built-in for something it refuses -- a short LUT array, an unrecognised
            // `Stack` member, a version this build is older than -- and ij1 answers with
            // `Interpreter.error`, which ends in `throw new RuntimeException(MACRO_CANCELED)`
            // after a dialog this headless JVM turns into a `HeadlessException`. The
            // message is the thing the port has to reproduce, so it is recorded as a value
            // rather than counted as a hole. `--measure`'s `rows.threw` gate reads `THREW `
            // and `outcome ERROR`, which is why neither word is spelled here.
            row("builtin", name, "outcome", "REFUSED");
            // **`getErrorMessage` and not the exception.** `Interpreter.error:1358` writes
            // `errorMessage` as its first statement and only reaches `showError` -- the
            // `HeadlessException`'s thrower -- twenty lines later, so the field holds ij1's
            // own sentence even when the dialog is what unwound the stack. The exception's
            // own `toString` says only that this JVM has no display, which is a fact about
            // the instrument and not about the built-in.
            row("builtin", name, "refusal", String(interpSoFar.getErrorMessage()));
            continue;
        }
        if (interp.wasError()) {
            row("builtin", name, "outcome", "REFUSED");
            row("builtin", name, "refusal", String(interp.getErrorMessage()));
            continue;
        }
        for (var j = 0; j < reads.length; j++) {
            var what = reads[j];
            if (what.charAt(what.length - 1) === "$") {
                var key = what.substring(0, what.length - 1);
                var s = interp.getStringVariable(key);
                row("builtin", name, key + ".s", s === null ? "<null>" : s);
            } else {
                row("builtin", name, what + ".bits",
                    Double_.doubleToRawLongBits(interp.getVariable(what)));
            }
        }
        row("builtin", name, "outcome", "OK");
    }
    step(BUILTINS.length + " built-in cases");
}

// ---------------------------------------------------------------------------------------
// GROUP `lut` -- `Image ▸ Color ▸ Invert LUTs` end to end, on both ADR 0014 specimens.
//
// `command-effects.tsv:169` records `img.lut=256:f3a25aa9>256:6791bece` and
// `img.thr=51-199>none` and nothing else, so this group is the committed cell re-taken with
// the terms the cell could not carry: the value `runMacroFile` returned, whether the
// `imageProperties` map gained the macro's `CompositeProjection` key, and the state after
// a **second** click -- which is the one thing a single cell can never say about a toggle.
//
// `img.prop` in the cell is not that key: `command_effects.js:1763` reads
// `imp.getProperties()`, which is ij1's `properties` map, and `Property.set` writes the
// *other* one (`ImagePlus.java:1525-1534`'s `imageProperties`, reached by
// `getImageProperties`). So the committed cell is blind to the second half of this macro,
// and that blindness is the reason this group exists rather than a note about it.
var LUT_THRESHOLDS = {a: [51, 199], b: [61259, 62009]};

function lutStr(ip) {
    var cm = ip.getColorModel();
    if (cm === null) { return "none"; }
    if (!(cm instanceof IndexColorModel)) { return "direct"; }
    var n = cm.getMapSize();
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(g); MD.update(b);
    return n + ":" + hex8(MD.digest());
}

function thrStr(ip) {
    var lo = ip.getMinThreshold();
    return lo === ImageProcessor.NO_THRESHOLD ? "none" : lo + "-" + ip.getMaxThreshold();
}

function propList(imp) {
    var p = imp.getImageProperties();
    var keys = [], e = p.keys();
    while (e.hasMoreElements()) { keys.push(String(e.nextElement())); }
    keys.sort();
    var s = "";
    for (var i = 0; i < keys.length; i++) {
        s += (i ? ";" : "") + keys[i] + "=" + p.getProperty(keys[i]);
    }
    return keys.length + (s.length ? ":" + s : "");
}

function dumpLut() {
    var names = ["a", "b"];
    for (var i = 0; i < names.length; i++) {
        var which = names[i];
        var imp = specimen(which);
        var ip = imp.getProcessor();
        ip.setThreshold(LUT_THRESHOLDS[which][0], LUT_THRESHOLDS[which][1],
                        ImageProcessor.NO_LUT_UPDATE);
        row("lut", which, "lut.before", lutStr(ip));
        row("lut", which, "thr.before", thrStr(ip));
        row("lut", which, "prop.before", propList(imp));
        var temp = WindowManager.getTempCurrentImage();
        WindowManager.setTempCurrentImage(imp);
        var returned, returned2;
        try {
            returned = IJ.runMacroFile("ij.jar:InvertAllLuts", null);
            row("lut", which, "returned", returned === null ? "<null>" : returned);
            row("lut", which, "lut.after", lutStr(imp.getProcessor()));
            row("lut", which, "thr.after", thrStr(imp.getProcessor()));
            row("lut", which, "prop.after", propList(imp));
            row("lut", which, "inverted.after",
                imp.isInvertedLut() ? "true" : "false");
            // The toggle's second half. Nothing in `command-effects.tsv` can reach it,
            // because a cell is one click.
            returned2 = IJ.runMacroFile("ij.jar:InvertAllLuts", null);
            row("lut", which, "returned2", returned2 === null ? "<null>" : returned2);
            row("lut", which, "lut.twice", lutStr(imp.getProcessor()));
            row("lut", which, "prop.twice", propList(imp));
        } catch (e) {
            row("lut", which, "outcome", "THREW " + e);
            WindowManager.setTempCurrentImage(temp);
            continue;
        } finally {
            WindowManager.setTempCurrentImage(temp);
        }
        row("lut", which, "outcome", "OK");
    }
    step("2 lut specimens");
}

// ---------------------------------------------------------------------------------------
dumpTokens();
dumpExprs();
dumpStrs();
dumpPgms();
dumpCell();
dumpJar();
dumpBuiltins();
dumpLut();

var threw = 0;
for (var i = 0; i < rows.length; i++) {
    if (rows[i].indexOf("\tTHREW ") >= 0 || rows[i].indexOf("\toutcome\tERROR") >= 0) {
        threw++;
    }
}

function write(path, text) {
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path), "UTF-8"));
    w.write(text);
    w.close();
}

rows.sort();
write(OUT, "group\tcase\tfield\tvalue\n" + rows.join("\n") + "\n");

var env = [
    ["ij.version", Java.type("ij.IJ").getVersion()],
    ["java.version", System.getProperty("java.version")],
    ["headless", GraphicsEnvironment.isHeadless()],
    ["prefs.before", PREF_KEYS_BEFORE],
    ["prefs.after", prefKeyCount()],
    ["cases.tok", TOKEN_SOURCES.length],
    ["cases.expr", EXPRS.length],
    ["cases.str", STRS.length],
    ["cases.pgm", PGMS.length],
    ["cases.jar", JAR_MACROS.length],
    ["cases.builtin", BUILTINS.length],
    ["rows", rows.length],
    ["rows.threw", threw]
];
var out = "key\tvalue\n";
for (var i = 0; i < env.length; i++) { out += env[i][0] + "\t" + env[i][1] + "\n"; }
write(ENV, out);
step("wrote " + rows.length + " rows, " + threw + " bad");
