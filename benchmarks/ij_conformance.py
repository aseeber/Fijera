"""ij-conformance: arbitrate the 240-macro corpus against a real, headless ImageJ 1.54p.

Each spec in ``benchmarks/macro_corpus.py`` runs twice: once in Fijera (in this process)
and once in an unmodified ``ij-1.54p.jar`` patched in-process by Fiji's own
``net.imagej.patcher.LegacyInjector`` (ij1-patcher 1.2.6), one JVM per macro, strictly
headless (``-Djava.awt.headless=true``). The two ``METRIC`` sets are compared and every
spec lands in one of seven buckets (``CLASSIFICATIONS``). A contract v1.0 result report
(``docs/bench-contracts.md``) is built from the rows by ``build_contract_report``.

This is the versioned promotion of the Gate-0 W3-1 probe. Everything it writes goes to a
``tempfile.TemporaryDirectory`` (shim jar, fake ``user.home``, per-macro work dirs) or to
an explicit ``--out`` / ``--contract-out`` / ``--fetch-jars`` path. It never writes into
``benchmarks/``, never imports ``PySide6`` and never reads the real ``~/.imagej``.

Three environment facts the driver works around, all measured:

1.  Nashorn validates ``-cp`` with ``Paths.get()``, so it takes exactly one path. A
    *shim jar* whose manifest ``Class-Path`` lists every real jar stands in for a
    classpath.
2.  ``LegacyInjector.preinit()`` with no argument patches into the thread context loader,
    which under Nashorn cannot see ``ij-1.54p.jar``; the driver passes the ``-cp`` loader.
3.  The macro thread is ``Run$_Macro$``: ``Run$_`` so ``Macro.getOptions()`` hands
    ``HeadlessGenericDialog`` its options, ``Macro$`` so ``Macro.abort()`` throws
    (Macro.java:74). ``IJ.redirectErrorMessages`` is not forced: redirected errors titled
    ``Open``/``Reader`` do not abort (IJ.java:845-848), so forcing it changes semantics.

Guarded javassist redefinitions mirror desktop IJ1 and are reported in
``===PATCH ... hgd=... tables=... rw=...===``: ``HeadlessGenericDialog.addCheckbox`` skips
null labels (GenericDialog.java:659), text areas and image choices read the macro options
(``fix_hgd_text``/``fix_hgd_image``), and option-driven dialogs use the headless factory
for nonblocking construction (``fix_hgd_nonblocking``) and register directory and file strings
(``fix_hgd_dir_field``/``fix_hgd_file_field``). ``ChannelArranger`` and ``AVI_Reader`` skip
their AWT field wiring when the headless dialog has no field (``fix_command_dialogs``,
``cmd=...``); ``Calibrator`` skips its Open/Save button panel (``fix_calibrator_panel``,
``cal=...``). ``BatchProcessor`` skips its AWT panels, buttons, Choice listener, and
null text-area/directory reads in headless macro mode (``fix_batch_processor``, ``bp=...``).
``Analyzer.displayResults`` returns when there
is no Results TextPanel (Analyzer.java:851-858), and headless ``ResultsTable.show("Results")``
still adopts the table as the system table (ResultsTable.java:1093). ``fix_headless_tables``
emulates TextWindows for show, measurement, activation, rename and close, and
``fix_table_selection`` reads their row selection for ``Table.setSelection`` and its
getters (TextPanel.java:923-941), keyed by table identity. A
``LegacyInjector`` "after" callback patches ``GenericDialog``, ``Functions`` and ``IJ`` during preinit.
``fix_roimanager`` (default on, reported as ``rm=headless-ok(n)``, ``rm=skipped`` when off) lets a
headless JVM construct ``RoiManager`` (a ``java.awt.Frame``) without its AWT peer: the instance is
allocated without a constructor and every ``new RoiManager`` site is redirected, only when
``GraphicsEnvironment.isHeadless()``; the manager's own logic is unmodified IJ1. It runs after
the tables patch and needs ``fix_headless_tables`` (the callback returns before it otherwise).

Contract outcome mapping. ``docs/bench-contracts.md`` closes the outcome set
(``bench_core.OUTCOME_KINDS``); ``skipped`` and ``timeout`` are not in it, so the
conformance-level label is kept in each row's ``conformance_outcome`` and the contract
``outcome`` is: MATCH_EXACT/MATCH_CLOSE -> ``pass``, DIVERGENCE_BUG -> ``wrong``,
NOT_ARBITRABLE_FIJERA_EXT/LAYER_B_OR_FIJI_EXT/HEADLESS_STILL_BLOCKED -> ``blocked``
(``skipped``: a precondition for arbitration was not met, nothing was graded),
OTHER_ERROR -> ``error`` (``timeout`` or ``error``).

Usage::

    python benchmarks/ij_conformance.py --fetch-jars .ij-jars
    python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only --canaries
    python benchmarks/ij_conformance.py --core-only --core-subset --contract-out report.json
    python benchmarks/ij_conformance.py --only 01_nuclei_watershed_count --keep-log --out rows.json
    python benchmarks/ij_conformance.py --full --workers 4 --contract-out report.json
    python benchmarks/ij_conformance.py --scan --out scan.json

The Nashorn binary is resolved from ``--jjs``, then ``IJ_CONFORMANCE_JJS``, then ``PATH``,
then ``$JAVA_HOME/bin``, then ``pyfiji.bench_core.DEFAULT_JJS``, then the JRE bundled in
``--fiji-dir``. Jars come from ``--jars-dir`` (or ``IJ_CONFORMANCE_JARS_DIR``), else
``--fiji-dir/jars``, else ``C:/Utility/Fiji.app/jars`` when present; every pinned jar is
SHA-256 checked before use.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator

#: Zero writes into the tracked tree, bytecode caches for `benchmarks/` included.
sys.dont_write_bytecode = True

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pyfiji.bench_core import (
    CONTRACT_SCHEMA_VERSION,
    DEFAULT_JJS,
    assert_no_pyside6_imported,
    parse_metrics,
    validate_metric_lines,
    validate_result_report,
)

HARNESS_VERSION = "ij-conformance-1.0.0"
REFERENCE_ENGINE = "ij-1.54p+ij1-patcher-1.2.6"
EVIDENCE_TIER = "imagej-verified"

#: The only Fiji install this machine's owner keeps; used only when it exists.
DEFAULT_FIJI_DIR = pathlib.Path("C:/Utility/Fiji.app")

#: name -> (sha256, URL). Nothing runs against a jar whose digest differs.
PINNED_JARS: dict[str, tuple[str, str]] = {
    "ij-1.54p.jar": (
        "2e1a09961dfb41cee66ddc821b2577a41a072566ce45a49bae69267099741e20",
        "https://maven.scijava.org/content/repositories/public/net/imagej/ij/1.54p/ij-1.54p.jar",
    ),
    "ij1-patcher-1.2.6.jar": (
        "f23e419d0aa70da433005a1d4250d2b139c728d7cc7a581569f406243f4b191b",
        "https://maven.scijava.org/content/repositories/public/net/imagej/ij1-patcher/1.2.6/"
        "ij1-patcher-1.2.6.jar",
    ),
    "javassist-3.30.2-GA.jar": (
        "eba37290994b5e4868f3af98ff113f6244a6b099385d9ad46881307d3cb01aaf",
        "https://maven.scijava.org/content/repositories/public/org/javassist/javassist/3.30.2-GA/"
        "javassist-3.30.2-GA.jar",
    ),
}

ABS_TOL = 1e-3  # == bench_core.MacroSpec.compare_tol
REL_TOL = 0.01
PER_MACRO_TIMEOUT_S = 150
DRIVER_TIMEOUT_MS = 90000

#: A fast core-jar subset, every one MATCH_EXACT under the hardened driver.
CORE_SUBSET = (
    "01_nuclei_watershed_count",
    "02_spot_counting_find_maxima",
    "04_threshold_methods_compare",
    "05_rgb_split_channel_means",
    "09_zstack_focus_profile",
    "18_calibrated_particle_sizing",
    "19_overlay_annotations_flatten",
    "20_morphology_open_close_clean",
    "23_array_stats_sort_rank",
    "26_redirect_mask_to_fluor_quant",
)

NOT_ARBITRABLE = "NOT_ARBITRABLE_FIJERA_EXT"
CLASSIFICATIONS = (
    "MATCH_EXACT",
    "MATCH_CLOSE",
    "DIVERGENCE_BUG",
    "HEADLESS_STILL_BLOCKED",
    "LAYER_B_OR_FIJI_EXT",
    "OTHER_ERROR",
    NOT_ARBITRABLE,
)
MATCH_KINDS = ("MATCH_EXACT", "MATCH_CLOSE")
#: The classifications ImageJ grades; only their evidence-valid rows are comparable.
GRADED_KINDS = (*MATCH_KINDS, "DIVERGENCE_BUG")
_SKIPPED_KINDS = (NOT_ARBITRABLE, "LAYER_B_OR_FIJI_EXT", "HEADLESS_STILL_BLOCKED")


class ConformanceEnvError(RuntimeError):
    """The machine cannot run the reference engine (no Nashorn, a missing or bad jar)."""


# ===================================================================== jjs driver

_DRIVER_JS = r"""
// One macro, one JVM. Patch before any ij.* class is resolved, then run the
// macro on a Run$_Macro$ thread so HeadlessGenericDialog will construct.
var System = Java.type("java.lang.System");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var SC = Java.type("java.nio.charset.StandardCharsets");
var Hashtable = Java.type("java.util.Hashtable");
var JThread = Java.type("java.lang.Thread");
var BufferedReader = Java.type("java.io.BufferedReader");
var InputStreamReader = Java.type("java.io.InputStreamReader");

function readAll(p) {
    return String(new java.lang.String(Files.readAllBytes(Paths.get(p)), SC.UTF_8));
}
function frames(e, n) {
    try {
        var st = e.getStackTrace();
        var out = [];
        for (var i = 0; i < st.length && i < n; i++) out.push(String(st[i]));
        return out.join(" | ");
    } catch (x) { return ""; }
}

var job = JSON.parse(readAll(arguments[0]));

var patchNote = "unpatched";
var hgdNote = "off";
if (job.patch) {
    var LegacyInjector = Java.type("net.imagej.patcher.LegacyInjector");
    var loader = LegacyInjector.class.getClassLoader();
    JThread.currentThread().setContextClassLoader(loader);
    // ij1-patcher 1.2.6's HeadlessGenericDialog.addCheckboxGroup forwards every label to
    // addCheckbox, including the null padding cells real GenericDialog.addCheckboxGroup
    // skips (GenericDialog.java:659). ParticleAnalyzer.showDialog passes labels[9]==null
    // (ParticleAnalyzer.java:349-360), so every Analyze Particles NPE'd in Macro.trimKey.
    // Every edit to HeadlessGenericDialog lives in this one block: a class can be defined
    // only once, by the single hgd.toClass(...) below.
    var patchHgd = job.fix_hgd_dir_field !== false || job.fix_hgd_file_field !== false;
    if (job.fix_hgd !== false || job.fix_hgd_text !== false) {
        patchHgd = true;
    }
    if (patchHgd) {
        try {
            var ClassPool = Java.type("javassist.ClassPool");
            var LoaderClassPath = Java.type("javassist.LoaderClassPath");
            var CtClass = Java.type("javassist.CtClass");
            var CtField = Java.type("javassist.CtField");
            var pool = new ClassPool(true);
            pool.appendClassPath(new LoaderClassPath(loader));
            var hgd = pool.get("net.imagej.patcher.HeadlessGenericDialog");
            var notes = [];
            if (job.fix_hgd !== false) {
                var sig = Java.to([pool.get("java.lang.String"), CtClass.booleanType], "javassist.CtClass[]");
                hgd.getDeclaredMethod("addCheckbox", sig).insertBefore("if ($1 == null || $1.length() == 0) return;");
                notes.push("null-label-skip-ok");
            }
            // ij1-patcher 1.2.6's getNextText ignores the macro options, so
            // run("Convolve...", "text1=[...]") silently convolved with Convolver's
            // built-in sum-0 kernel (Convolver.java:33, read at :99-102). Re-implement
            // GenericDialog.getNextText (GenericDialog.java:1476-1489): text1 then text2,
            // each the addTextAreas default (:828-851) overridden by Macro.getValue.
            if (job.fix_hgd_text !== false) {
                hgd.addField(CtField.make("private boolean _ijcHasText;", hgd));
                hgd.addField(CtField.make("private String _ijcText1;", hgd));
                hgd.addField(CtField.make("private String _ijcText2;", hgd));
                hgd.addField(CtField.make("private int _ijcTextIndex;", hgd));
                var sigTA = Java.to([pool.get("java.lang.String"), pool.get("java.lang.String"),
                                     CtClass.intType, CtClass.intType], "javassist.CtClass[]");
                hgd.getDeclaredMethod("addTextAreas", sigTA).insertBefore(
                    "if (!_ijcHasText) { String t = $1;" +
                    "  if (t!=null && t.endsWith(\"SCROLLBARS_BOTH\")) t = t.substring(0, t.length()-15);" +
                    "  if (t!=null && t.endsWith(\"SCROLLBARS_VERTICAL_ONLY\")) t = t.substring(0, t.length()-24);" +
                    "  _ijcHasText = true; _ijcText1 = t==null ? \"\" : t; _ijcText2 = $2; }");
                hgd.getDeclaredMethod("getNextText").setBody(
                    "{ String text = null; String o = ij.Macro.getOptions();" +
                    "  if (_ijcTextIndex==0 && _ijcHasText) {" +
                    "    text = _ijcText1; if (o!=null) text = ij.Macro.getValue(o, \"text1\", text);" +
                    "  } else if (_ijcTextIndex==1 && _ijcText2!=null) {" +
                    "    text = _ijcText2; if (o!=null) text = ij.Macro.getValue(o, \"text2\", text); }" +
                    "  _ijcTextIndex++; return text; }");
                notes.push("text-areas-ok");
            }
            // GenericDialog.java:328-338 registers Dir before the headless return.
            // FolderOpener reads it before Filter and Count (FolderOpener.java:609-618).
            if (job.fix_hgd_dir_field !== false) {
                var stringType = pool.get("java.lang.String");
                var dirSig = Java.to([stringType, stringType], "javassist.CtClass[]");
                hgd.getDeclaredMethod("addDirectoryField", dirSig).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) {" +
                    "  int columns = $2==null ? 25 : Math.min(60, Math.max(25, $2.length()));" +
                    "  addStringField($1, ij.IJ.addSeparator($2), columns); return;" +
                    "}");
                notes.push("dir-field-ok");
            }
            // GenericDialog.java:361-370 registers the path as a string field before
            // the headless return; the patcher's addFileField drops it, so AVI_Reader's
            // getNextString (AVI_Reader.java:533) read past an empty list.
            if (job.fix_hgd_file_field !== false) {
                var strT = pool.get("java.lang.String");
                hgd.getDeclaredMethod("addFileField", Java.to([strT, strT], "javassist.CtClass[]")).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) {" +
                    "  int columns = $2!=null ? Math.max($2.length(), 25) : 25;" +
                    "  if (columns>60) columns = 60;" +
                    "  addStringField($1, $2, columns); return;" +
                    "}");
                hgd.getDeclaredMethod("addFileField", Java.to([strT, strT, CtClass.intType], "javassist.CtClass[]")).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) {" +
                    "  addStringField($1, $2, $3); return;" +
                    "}");
                notes.push("file-field-ok");
            }
            hgd.toClass(loader, LegacyInjector.class.getProtectionDomain());
            hgdNote = notes.join(",");
        } catch (e) {
            hgdNote = "FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // Override the patcher's choice and image-choice methods on GenericDialog itself.
    // This keeps IJ1's saveLabel (:230-243) and getChoiceVariable (:1457-1473), including
    // numeric formatting and the stripped name if an &variable is unresolved.
    //
    // The patcher's HeadlessGenericDialog keeps its own choice list and index and looks
    // each value up by its raw label, so IJ1's one per-dialog label sequence was lost: a
    // second "Name" field read name= instead of name_0=. Every labelled field below
    // allocates its key through saveLabel in add order, as IJ1 does, and every popup
    // (plain, enum, image) shares one choice Vector and one choiceIndex.
    function patchImageChoices(gd) {
        var field = Java.type("javassist.CtField");
        var method = Java.type("javassist.CtNewMethod");
        // The patcher replaces java.awt.Dialog and both constructors call the
        // headless superclass directly. Capture the title and options in each.
        gd.addField(field.make("private String _ijcTitle;", gd));
        gd.addField(field.make("private int _ijcRadioGroups;", gd));
        var capture = "{ _ijcTitle = $1; macroOptions = ij.Macro.getOptions(); }";
        gd.getConstructor("(Ljava/lang/String;)V").insertAfter(capture);
        gd.getConstructor("(Ljava/lang/String;Ljava/awt/Frame;)V").insertAfter(capture);
        // The key saveLabel stored: trimmed, trimKey'd, and _0, _1, ... if taken.
        gd.addMethod(method.make(
            "private String _ijcKey(String label) {" +
            "  Object key = new Object();" +
            "  saveLabel(key, label);" +
            "  return (String)labels.get(key);" +
            "}", gd));
        // Fields the patcher reads at add time take the allocated key in place of the
        // label. Each overload not listed here forwards to one of these.
        gd.addMethod(method.make(
            "public void addStringField(String label, String defaultText) {" +
            "  super.addStringField(label==null ? label : _ijcKey(label), defaultText);" +
            "}", gd));
        gd.addMethod(method.make(
            "public void addNumericField(String label, double defaultValue) {" +
            "  super.addNumericField(label==null ? label : _ijcKey(label), defaultValue);" +
            "}", gd));
        gd.addMethod(method.make(
            "public void addSlider(String label, double min, double max, double defaultValue) {" +
            "  super.addSlider(label==null ? label : _ijcKey(label), min, max, defaultValue);" +
            "}", gd));
        // addCheckboxGroup forwards each cell here. IJ1 saves no label for the null and
        // empty padding cells (:659-664), so they leave the sequence alone.
        gd.addMethod(method.make(
            "public void addCheckbox(String label, boolean defaultValue) {" +
            "  if (label==null || label.length()==0) super.addCheckbox(label, defaultValue);" +
            "  else super.addCheckbox(_ijcKey(label), defaultValue);" +
            "}", gd));
        // GenericDialog.java:709-728 names an unlabelled group rbg1, rbg2, ...
        gd.addMethod(method.make(
            "public void addRadioButtonGroup(String label, String[] items, int rows, int columns, String defaultItem) {" +
            "  _ijcRadioGroups++;" +
            "  if (label==null || label.equals(\"\")) label = \"rbg\"+_ijcRadioGroups;" +
            "  super.addRadioButtonGroup(_ijcKey(label), items, rows, columns, defaultItem);" +
            "}", gd));
        // GenericDialog.java:736-776. A two-element token stands in for each AWT Choice:
        // a copy of the items and the selected index. Choice.select(String) picks the
        // first match and leaves the selection alone when there is none.
        gd.addMethod(method.make(
            "private int _ijcSelect(String[] items, String item) {" +
            "  for (int i=0; i<items.length; i++)" +
            "    if (items[i]!=null && items[i].equals(item)) return i;" +
            "  return -1;" +
            "}", gd));
        gd.addMethod(method.make(
            "public void addChoice(String label, String[] items, String defaultItem) {" +
            "  if (choice==null) choice = new java.util.Vector(4);" +
            "  if (defaultChoiceIndexes==null) defaultChoiceIndexes = new java.util.Vector(4);" +
            "  String[] copy = new String[items.length];" +
            "  System.arraycopy(items, 0, copy, 0, items.length);" +
            "  int index = copy.length==0 ? -1 : 0;" +
            "  if (defaultItem!=null && _ijcSelect(copy, defaultItem)>=0) index = _ijcSelect(copy, defaultItem);" +
            "  int[] selected = new int[1];" +
            "  selected[0] = index;" +
            "  Object[] token = new Object[2];" +
            "  token[0] = copy;" +
            "  token[1] = selected;" +
            "  choice.addElement(token);" +
            "  defaultChoiceIndexes.addElement(Integer.valueOf(index));" +
            "  saveLabel(token, label);" +
            "}", gd));
        // GenericDialog.java:1384-1399. The macro value comes back unchecked.
        gd.addMethod(method.make(
            "public String getNextChoice() {" +
            "  if (choice==null) return \"\";" +
            "  Object[] token = (Object[])choice.elementAt(choiceIndex);" +
            "  String[] items = (String[])token[0];" +
            "  int index = ((int[])token[1])[0];" +
            "  String item = index<0 ? null : items[index];" +
            "  if (macroOptions!=null) {" +
            "    item = ij.Macro.getValue(macroOptions, (String)labels.get(token), item);" +
            "    if (item!=null && item.startsWith(\"&\")) item = getChoiceVariable(item);" +
            "  }" +
            "  choiceIndex++;" +
            "  return item;" +
            "}", gd));
        // GenericDialog.java:1402-1436. A bare string variable suppresses the error
        // without a second select. IJ.error can abort before choiceIndex advances.
        gd.addMethod(method.make(
            "public int getNextChoiceIndex() {" +
            "  if (choice==null) return -1;" +
            "  Object[] token = (Object[])choice.elementAt(choiceIndex);" +
            "  String[] items = (String[])token[0];" +
            "  int[] selected = (int[])token[1];" +
            "  int index = selected[0];" +
            "  if (macroOptions!=null) {" +
            "    String label = (String)labels.get(token);" +
            "    String oldItem = index<0 ? null : items[index];" +
            "    int oldIndex = index;" +
            "    String item = ij.Macro.getValue(macroOptions, label, oldItem);" +
            "    if (item!=null && item.startsWith(\"&\")) item = getChoiceVariable(item);" +
            "    if (_ijcSelect(items, item)>=0) selected[0] = _ijcSelect(items, item);" +
            "    index = selected[0];" +
            "    if (index==oldIndex && item!=null && !item.equals(oldItem)) {" +
            "      ij.macro.Interpreter interp = ij.macro.Interpreter.getInstance();" +
            "      if (interp==null || interp.getStringVariable(item)==null)" +
            '        ij.IJ.error(_ijcTitle, "\\""+item+"\\" is not a valid choice for \\""+label+"\\"");' +
            "    }" +
            "  }" +
            "  choiceIndex++;" +
            "  return index;" +
            "}", gd));
        // The patcher's showDialog resets its own counters before and after it calls a
        // DialogListener, through a package-private resetCounters this class can neither
        // override nor call. Reset the shared choice index at the same two points.
        gd.addMethod(method.make(
            "public void showDialog() {" +
            "  choiceIndex = 0;" +
            "  super.showDialog();" +
            "  choiceIndex = 0;" +
            "}", gd));
        // GenericDialog.java:415-432: one window snapshot per dialog, then a plain choice.
        gd.addMethod(method.make(
            "public void addImageChoice(String label, String defaultImage) {" +
            "  if (windowTitles==null) {" +
            "    windowIDs = ij.WindowManager.getIDList();" +
            "    if (windowIDs==null) windowIDs = new int[0];" +
            "    windowTitles = new String[windowIDs.length];" +
            "    for (int i=0; i<windowIDs.length; i++) {" +
            "      ij.ImagePlus image = ij.WindowManager.getImage(windowIDs[i]);" +
            "      windowTitles[i] = image==null ? \"\" : image.getTitle();" +
            "    }" +
            "  }" +
            "  addChoice(label, windowTitles, defaultImage);" +
            "}", gd));
        gd.addMethod(method.make(
            "public ij.ImagePlus getNextImage() {" +
            "  int index = getNextChoiceIndex();" +
            "  return index<0 ? null : ij.WindowManager.getImage(windowIDs[index]);" +
            "}", gd));
    }
    // Headless TextWindow emulation, part 1 of 2 (part 2 is the _headlessTables registry
    // on ResultsTable below). This changes the conformance harness, not ImageJ itself.
    // Functions.getRT(String) (Functions.java:7637-7669) finds a titled table only as a
    // TextWindow in WindowManager and returns null for any title but "Results", so every
    // Table.*(..., "Title") call errored '"Title" table not found' (:7626-7633).
    // ij.macro.Functions is defined during preinit, too early for a javassist edit after
    // it, so this re-does LegacyInjector.preinit(loader) step for step (new
    // LegacyEnvironment, disableInitializer, noPluginClassLoader,
    // suppressIJ1ScriptDiscovery, applyPatches) with an injector of our own. Its "after"
    // callbacks run inside injectHooks, on the patcher's CodeHacker, before loadClasses()
    // defines the patched classes. Use the same pool for the later ResultsTable definition
    // so the callback can compile against its registry fields.
    var preinitDone = false;
    var tablePool = null;
    var patchTables = job.fix_results_window !== false && job.fix_headless_tables !== false;
    var useCallback = job.fix_hgd_nonblocking !== false;
    if (job.fix_hgd_image !== false || patchTables) {
        useCallback = true;
    }
    if (job.fix_roimanager !== false) {
        useCallback = true;
    }
    if (job.fix_headless_clipboard !== false || job.fix_headless_histogram !== false) {
        useCallback = true;
    }
    if (job.fix_headless_text_windows !== false) {
        useCallback = true;
    }
    if (useCallback) {
        var applying = false;
        try {
            var GE = Java.type("java.awt.GraphicsEnvironment");
            var LegacyEnvironment = Java.type("net.imagej.patcher.LegacyEnvironment");
            var injector = new LegacyInjector();
            var afterField = LegacyInjector.class.getDeclaredField("after");
            afterField.setAccessible(true);
            var imageNote = job.fix_hgd_image !== false ? ",image-choice-FAILED-callback-not-run" : "";
            var nonblockingNote = job.fix_hgd_nonblocking !== false ? ",nonblocking-FAILED-callback-not-run" : "";
            var tablesNote = patchTables ? "tables=FAILED-callback-not-run" : "";
            // The RoiManager patch runs after the tables patch (own try/catch, own note), so
            // a RoiManager failure never overwrites tablesNote. The callback returns before it
            // when patchTables is off (:504), which leaves the patch unapplied, not failed.
            var rmNote = job.fix_roimanager === false ? "rm=skipped"
                : (patchTables ? "rm=FAILED-callback-not-run" : "rm=skipped-no-tables");
            // The clipboard and histogram bridges follow the same rule (own try/catch, own
            // note). A skipped note must not contain FAILED: _driver_errors flags that word.
            var clipNote = job.fix_headless_clipboard === false ? "clip=skipped"
                : (patchTables ? "clip=FAILED-callback-not-run" : "clip=skipped-no-tables");
            var histNote = job.fix_headless_histogram === false ? "hist=skipped"
                : (patchTables ? "hist=FAILED-callback-not-run" : "hist=skipped-no-tables");
            var twNote = job.fix_headless_text_windows === false ? "tw=skipped"
                : (patchTables ? "tw=FAILED-callback-not-run" : "tw=skipped-no-tables");
            // LegacyInjector$Callback is package-private, which Nashorn cannot implement;
            // a java.lang.reflect.Proxy can.
            var callbackIface = java.lang.Class.forName("net.imagej.patcher.LegacyInjector$Callback", false, loader);
            var Handler = Java.type("java.lang.reflect.InvocationHandler");
            afterField.get(injector).add(java.lang.reflect.Proxy.newProxyInstance(loader,
                Java.to([callbackIface], "java.lang.Class[]"), new Handler({
                invoke: function (proxy, method, args) {
                    if (method.getName() !== "call") return null;
                    var hacker = args[0];
                    try {
                        // Use CtMethods directly so every compilation failure reaches FAILED.
                        var getCt = hacker.getClass().getDeclaredMethod("getClass", java.lang.String.class);
                        getCt.setAccessible(true);
                        if (job.fix_hgd_image !== false) {
                            try {
                                patchImageChoices(getCt.invoke(hacker, "ij.gui.GenericDialog"));
                                imageNote = ",image-choice-ok";
                            } catch (e) {
                                imageNote = ",image-choice-FAILED " + String(e).replace(/\r?\n/g, " ");
                            }
                        }
                        var funcs = getCt.invoke(hacker, "ij.macro.Functions");
                        // Only the createNonBlocking constructor (Functions.java:4011).
                        // GUI.java:273-278 chooses GenericDialog headlessly. Return before
                        // the original constructor so getStringArg consumes the title once.
                        if (job.fix_hgd_nonblocking !== false) {
                            try {
                                var line = funcs.getDeclaredMethod("doDialog").insertAt(4011,
                                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) {" +
                                    "  gd = ij.gui.GUI.newNonBlockingDialog(getStringArg()); return null;" +
                                    "}");
                                if (line != 4011) throw "unexpected doDialog insertion line " + line;
                                nonblockingNote = ",nonblocking-ok";
                            } catch (e) {
                                nonblockingNote = ",nonblocking-FAILED " + String(e).replace(/\r?\n/g, " ");
                            }
                        }
                        if (!patchTables) return null;
                        var ij = getCt.invoke(hacker, "ij.IJ");
                        tablePool = funcs.getClassPool();
                        var rt = tablePool.get("ij.measure.ResultsTable");
                        var field = Java.type("javassist.CtField");
                        // WindowManager.getNonImageWindows() preserves opening order
                        // (WindowManager.java:195-204). Showing an existing table keeps its slot.
                        rt.addField(field.make(
                            "public static java.util.LinkedHashMap _headlessTables = new java.util.LinkedHashMap();", rt));
                        rt.addField(field.make("public static ij.measure.ResultsTable _headlessFront;", rt));
                        // Each emulated TextWindow's TextPanel state, keyed by the identity of
                        // the table registered for it: {selStart, selEnd, iRowCount} and the
                        // labels of its last setColumnHeadings (TextPanel.java:50,124-145). A
                        // closed or replaced table drops its entry, so a reused title starts at
                        // (-1, -1). iRowCount counts the rows the window last displayed, which
                        // Table.set and Table.reset leave alone until the next show.
                        rt.addField(field.make(
                            "public static java.util.IdentityHashMap _headlessPanels = new java.util.IdentityHashMap();", rt));
                        rt.addField(field.make(
                            "public static java.util.IdentityHashMap _headlessHeadings = new java.util.IdentityHashMap();", rt));
                        var newMethod = Java.type("javassist.CtNewMethod");
                        [
                            "public int[] _headlessPanel() {" +
                            "  int[] p = (int[])_headlessPanels.get(this);" +
                            "  if (p==null) { p = new int[3]; p[0] = -1; p[1] = -1; _headlessPanels.put(this, p); }" +
                            "  return p;" +
                            "}",
                            // ResultsTable.java:1078-1131. Every show resets the panel through
                            // setColumnHeadings, except one more row on the system table,
                            // which the Results window appends (:1086-1091).
                            "public void _headlessShowPanel(String name) {" +
                            "  String n = name==null ? \"Results\" : name;" +
                            "  Object old = _headlessTables.get(n);" +
                            "  if (old!=null && old!=this) { _headlessPanels.remove(old); _headlessHeadings.remove(old); }" +
                            "  String h = getColumnHeadings();" +
                            "  int[] p = (int[])_headlessPanels.get(this);" +
                            "  if (old==this && p!=null && n.equals(\"Results\") && p[2]>0 && p[2]==size()-1" +
                            "      && getResultsTable()==this && h.equals(_headlessHeadings.get(this))) {" +
                            "    p[2] = size(); return;" +
                            "  }" +
                            "  p = _headlessPanel(); p[0] = -1; p[1] = -1; p[2] = size();" +
                            "  _headlessHeadings.put(this, h);" +
                            "}",
                            // TextPanel.java:923-930.
                            "public void _headlessResetSelection() {" +
                            "  int[] p = _headlessPanel(); p[0] = -1; p[1] = -1;" +
                            "}",
                            // TextPanel.java:933-941, clamping to the displayed rows. With none,
                            // both ends land on -1.
                            "public void _headlessSetSelection(int startLine, int endLine) {" +
                            "  int[] p = _headlessPanel();" +
                            "  int rowCount = p[2];" +
                            "  if (startLine>endLine) endLine = startLine;" +
                            "  if (startLine<0) startLine = 0;" +
                            "  if (endLine<0) endLine = 0;" +
                            "  if (startLine>=rowCount) startLine = rowCount-1;" +
                            "  if (endLine>=rowCount) endLine = rowCount-1;" +
                            "  p[0] = startLine; p[1] = endLine;" +
                            "}",
                            // TextPanel.java:1127-1135.
                            "public int _headlessSelectionStart() { int[] p = _headlessPanel(); return p[0]; }",
                            "public int _headlessSelectionEnd() { int[] p = _headlessPanel(); return p[1]; }",
                            // TextPanel.java:898-903, through Analyzer.resetCounter (:958).
                            "public void _headlessClearPanel() {" +
                            "  int[] p = _headlessPanel(); p[0] = -1; p[1] = -1; p[2] = 0;" +
                            "}",
                            // Analyzer.java:848-864: the first row resets the headings, and
                            // each Measure appends one line to the Results window.
                            "public void _headlessAppendRow() {" +
                            "  int[] p = _headlessPanel();" +
                            "  if (size()==1) { p[0] = -1; p[1] = -1; _headlessHeadings.put(this, getColumnHeadings()); }" +
                            "  p[2] = size();" +
                            "}"
                        ].forEach(function (src) { rt.addMethod(newMethod.make(src, rt)); });
                        var str = tablePool.get("java.lang.String");
                        var one = Java.to([str], "javassist.CtClass[]");
                        var two = Java.to([str, str], "javassist.CtClass[]");
                        // Functions.java:7637-7686. Keep applyMacroTable first, then front,
                        // cached, Results, and finally the first surviving non-Log table.
                        funcs.getDeclaredMethod("getRT", one).insertBefore(
                            "if (java.awt.GraphicsEnvironment.isHeadless() &&" +
                            "    ($1!=null || interp.applyMacroTable==null)) {" +
                            "  ij.measure.ResultsTable r = null;" +
                            "  if ($1==null) {" +
                            "    r = ij.measure.ResultsTable.getActiveTable();" +
                            "    if (r==null) r = currentTable;" +
                            "  }" +
                            "  String name = $1==null ? \"Results\" : $1;" +
                            "  if (r==null) r = ij.measure.ResultsTable.getResultsTable(name);" +
                            "  if (r==null && name.equals(\"Results\")) {" +
                            "    java.util.Iterator it = ij.measure.ResultsTable._headlessTables.values().iterator();" +
                            "    while (it.hasNext()) {" +
                            "      ij.measure.ResultsTable t = (ij.measure.ResultsTable)it.next();" +
                            "      if (!\"Log\".equals(t.getTitle())) { r = t; break; }" +
                            "    }" +
                            "  }" +
                            "  if (r!=null) { currentTable = r; return r; }" +
                            "}");
                        // getResult and getValue("results.count") use a separate overload
                        // (Functions.java:1300-1323). Leave nResults and error handling to IJ.
                        var boolArg = Java.to([tablePool.get("boolean")], "javassist.CtClass[]");
                        funcs.getDeclaredMethod("getResultsTable", boolArg).insertBefore(
                            "if (java.awt.GraphicsEnvironment.isHeadless() &&" +
                            "    ij.plugin.filter.Analyzer.getResultsTable().size()==0) {" +
                            "  ij.measure.ResultsTable r = ij.measure.ResultsTable.getActiveTable();" +
                            "  if (r!=null && r.size()>0) return r;" +
                            "}");
                        // Table.create reuses and resets an existing table without showing it.
                        funcs.getDeclaredMethod("toFront", one).insertBefore(
                            "if (java.awt.GraphicsEnvironment.isHeadless() && $1!=null) {" +
                            "  ij.measure.ResultsTable r = ij.measure.ResultsTable.getResultsTable($1);" +
                            "  if (r!=null) ij.measure.ResultsTable._headlessFront = r;" +
                            "  return;" +
                            "}");
                        // Inside the non-image branch, after the TextWindow loop. Reuse IJ's
                        // case-insensitive matcher and wildcard rules (Functions.java:3312-3377).
                        // Bare close() and close("*") never reach this line.
                        var closeLine = funcs.getDeclaredMethod("close").insertAt(3376,
                            "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                            "  java.util.Map tables = ij.measure.ResultsTable._headlessTables;" +
                            "  java.util.Iterator it = tables.keySet().iterator();" +
                            "  while (it.hasNext()) {" +
                            "    String key = (String)it.next();" +
                            "    if (wm.match(key, pattern)) {" +
                            "      Object r = tables.get(key);" +
                            "      if (r==ij.measure.ResultsTable._headlessFront) {" +
                            "        ij.measure.ResultsTable._headlessFront = null; currentTable = null;" +
                            "      }" +
                            "      if (r==currentTable) currentTable = null;" +
                            "      if (r==unUpdatedTable) unUpdatedTable = null;" +
                            "      if (key.equals(\"Results\")) {" +
                            "        resultsPending = false; ij.plugin.filter.Analyzer.resetCounter();" +
                            "      }" +
                            // The disposed TextPanel takes its selection with it.
                            "      ij.measure.ResultsTable._headlessPanels.remove(r);" +
                            "      ij.measure.ResultsTable._headlessHeadings.remove(r);" +
                            "      it.remove();" +
                            "    }" +
                            "  }" +
                            "}");
                        if (closeLine != 3376) throw new Error("Functions.close line " + closeLine);
                        // Functions.java:7342,7359,7372: each Table.*Selection call looks for a
                        // TextWindow titled rt.getTitle(). Read the emulated window there and
                        // return; with none, IJ1's own branch errors (:7351,:7378) or returns
                        // -1 (:7365).
                        var selectionNote = "";
                        if (job.fix_table_selection !== false) {
                            var findWindow =
                                "if (java.awt.GraphicsEnvironment.isHeadless() &&" +
                                "    ij.measure.ResultsTable._headlessTables.get(title)!=null) {" +
                                "  ij.measure.ResultsTable w =" +
                                "    (ij.measure.ResultsTable)ij.measure.ResultsTable._headlessTables.get(title);";
                            var selectionHooks = [
                                ["setSelection", 7342, findWindow +
                                 "  if (from==-1 && to==-1) w._headlessResetSelection();" +
                                 "  else w._headlessSetSelection((int)from, (int)to);" +
                                 "  return null;" +
                                 "}"],
                                ["getSelectionStart", 7359, findWindow +
                                 "  return new ij.macro.Variable((double)w._headlessSelectionStart());" +
                                 "}"],
                                ["getSelectionEnd", 7372, findWindow +
                                 "  return new ij.macro.Variable((double)w._headlessSelectionEnd());" +
                                 "}"]
                            ];
                            selectionHooks.forEach(function (hook) {
                                var at = funcs.getDeclaredMethod(hook[0]).insertAt(hook[1], hook[2]);
                                if (at != hook[1]) throw new Error("Functions." + hook[0] + " line " + at);
                            });
                            selectionNote = ",selection-ok";
                        }
                        // IJ.java:644-675 selects the front table, falling back to an open
                        // Results window. A fresh Analyzer table alone is not an open window.
                        ij.getDeclaredMethod("renameResults", one).insertBefore(
                            "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                            "  ij.measure.ResultsTable r = ij.measure.ResultsTable._headlessFront;" +
                            "  if (r==null) r = ij.measure.ResultsTable.getResultsTable(\"Results\");" +
                            "  if (r!=null) ij.IJ.renameResults(r.getTitle(), $1);" +
                            "  return;" +
                            "}");
                        // TextPanel.java:659-675 detaches Results before showing the same
                        // rows under a new name. setResultsTable(null) creates a fresh table
                        // (Analyzer.java:1047-1057); show("Results") adopts the reverse move.
                        ij.getDeclaredMethod("renameResults", two).insertBefore(
                            "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                            "  java.util.Map tables = ij.measure.ResultsTable._headlessTables;" +
                            "  ij.measure.ResultsTable r = (ij.measure.ResultsTable)tables.get($1);" +
                            "  if (r==null) { ij.IJ.error(\"Rename\", \"\\\"\"+$1+\"\\\" not found\"); return; }" +
                            // Only a move to Results disposes the source window
                            // (TextPanel.java:667-675). Retitling keeps its original slot.
                            "  if (!tables.containsKey($2) && !\"Results\".equals($2)) {" +
                            "    java.util.LinkedHashMap renamed = new java.util.LinkedHashMap();" +
                            "    java.util.Iterator it = tables.keySet().iterator();" +
                            "    while (it.hasNext()) {" +
                            "      String key = (String)it.next();" +
                            "      renamed.put(key.equals($1) ? $2 : key, tables.get(key));" +
                            "    }" +
                            "    ij.measure.ResultsTable._headlessTables = renamed;" +
                            "  } else if (!$1.equals($2)) tables.remove($1);" +
                            "  if ($1.equals(\"Results\")) {" +
                            "    ij.plugin.filter.Analyzer.setResultsTable(null);" +
                            "    ij.plugin.filter.Analyzer.resetCounter();" +
                            "  }" +
                            "  r.show($2); return;" +
                            "}");
                        // Interpreter.java:2097-2098 would otherwise restore a displaced
                        // table at macro exit after rename or Overlay.measure.
                        var discardDisplaced =
                            "if (java.awt.GraphicsEnvironment.isHeadless() && unUpdatedTable!=null) {" +
                            "  String name = unUpdatedTable.getTitle();" +
                            "  if (name!=null && ij.measure.ResultsTable._headlessTables.get(name)!=unUpdatedTable)" +
                            "    unUpdatedTable = null;" +
                            "}";
                        funcs.getDeclaredMethod("renameResults").insertAfter(discardDisplaced);
                        funcs.getDeclaredMethod("overlay").insertAfter(discardDisplaced);
                        tablesNote = "tables=functions-getRT-ok,lifecycle-ok" + selectionNote;
                    } catch (e) {
                        tablesNote = (patchTables ? "tables=" : "callback=") + "FAILED " + String(e).replace(/\r?\n/g, " ");
                    }
                    // Headless TextWindow emulation for print("[Title]", ...) and getList("window.titles")
                    // (Functions.java:3693-3762, 4933-4938). Own try/catch and note; guarded on isHeadless().
                    if (job.fix_headless_text_windows !== false) {
                        try {
                            var twFld = Java.type("javassist.CtField");
                            rt.addField(twFld.make(
                                "public static java.util.LinkedHashMap _headlessTextWindows = new java.util.LinkedHashMap();", rt));
                            funcs.getDeclaredMethod("printToWindow", one).insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  String title = $1.substring(1, $1.length()-1);" +
                                "  java.util.Map tables = ij.measure.ResultsTable._headlessTables;" +
                                "  java.util.Map tws = ij.measure.ResultsTable._headlessTextWindows;" +
                                "  if (tables.containsKey(title) || tws.containsKey(title)) {" +
                                "    String s2 = getLastString();" +
                                "    java.util.ArrayList lines = (java.util.ArrayList)tws.get(title);" +
                                "    if (lines==null) { lines = new java.util.ArrayList(); tws.put(title, lines); }" +
                                "    if (s2.startsWith(\"\\\\Headings:\")) {" +
                                "      Object rt0 = tables.get(title);" +
                                "      if (rt0!=null) ij.measure.ResultsTable._headlessHeadings.put(rt0, s2.substring(10));" +
                                "    } else if (s2.startsWith(\"\\\\Update:\")) {" +
                                "      String v = s2.substring(8);" +
                                "      if (lines.isEmpty()) lines.add(v); else lines.set(lines.size()-1, v);" +
                                "    } else if (s2.startsWith(\"\\\\Update\")) {" +
                                "      int ci = s2.indexOf(':');" +
                                "      if (ci==-1) lines.add(s2);" +
                                "      else {" +
                                "        int ln = (int)ij.util.Tools.parseDouble(s2.substring(7, ci), -1.0);" +
                                "        if (ln<0) interp.error(\"Row index<0 or NaN\");" +
                                "        while (ln>=lines.size()) lines.add(\"\");" +
                                "        lines.set(ln, s2.substring(ci+1));" +
                                "      }" +
                                "    } else if (s2.equals(\"\\\\Clear\")) {" +
                                "      lines.clear();" +
                                "      Object rt0 = tables.get(title);" +
                                "      if (rt0!=null) ((ij.measure.ResultsTable)rt0)._headlessClearPanel();" +
                                "    } else if (s2.equals(\"\\\\Close\")) {" +
                                "      tws.remove(title);" +
                                "      Object rt0 = tables.remove(title);" +
                                "      if (rt0!=null) {" +
                                "        if (rt0==ij.measure.ResultsTable._headlessFront) { ij.measure.ResultsTable._headlessFront = null; currentTable = null; }" +
                                "        if (rt0==currentTable) currentTable = null;" +
                                "        if (rt0==unUpdatedTable) unUpdatedTable = null;" +
                                "        if (title.equals(\"Results\")) { resultsPending = false; ij.plugin.filter.Analyzer.resetCounter(); }" +
                                "        ij.measure.ResultsTable._headlessPanels.remove(rt0);" +
                                "        ij.measure.ResultsTable._headlessHeadings.remove(rt0);" +
                                "      }" +
                                "    } else {" +
                                "      lines.add(s2);" +
                                "    }" +
                                "    return;" +
                                "  }" +
                                "}");
                            var wmCt = getCt.invoke(hacker, "ij.WindowManager");
                            wmCt.getDeclaredMethod("getNonImageTitles").insertAfter(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  java.util.LinkedHashSet seen = new java.util.LinkedHashSet();" +
                                "  if ($_!=null) { for (int i=0; i<$_.length; i++) seen.add($_[i]); }" +
                                "  java.util.Iterator it1 = ij.measure.ResultsTable._headlessTextWindows.keySet().iterator();" +
                                "  while (it1.hasNext()) seen.add(it1.next());" +
                                "  java.util.Iterator it2 = ij.measure.ResultsTable._headlessTables.keySet().iterator();" +
                                "  while (it2.hasNext()) seen.add(it2.next());" +
                                "  $_ = (String[])seen.toArray(new String[seen.size()]);" +
                                "}");
                            twNote = "tw=headless-ok";
                        } catch (e) {
                            twNote = "tw=FAILED " + String(e).replace(/\r?\n/g, " ");
                        }
                    }
                    // Headless String.copy / String.paste / List.copyResults (Functions.java:5059-5085):
                    // the system clipboard throws HeadlessException, so it becomes an in-JVM string.
                    // Own try/catch and note; every rewrite is guarded on isHeadless().
                    if (job.fix_headless_clipboard !== false) {
                        try {
                            var fld = Java.type("javassist.CtField");
                            funcs.addField(fld.make("public static String _ijcClip;", funcs));
                            // Functions.java:5059-5065
                            funcs.getDeclaredMethod("copyStringToClipboard").insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  _ijcClip = getStringArg(); return null; }");
                            // Functions.java:5067-5075
                            funcs.getDeclaredMethod("getClipboardContents").insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  interp.getParens(); return _ijcClip==null ? \"\" : _ijcClip; }");
                            // Functions.java:5077-5085 with IJ.java:639-641 and TextPanel.java:768-812,814-822
                            funcs.getDeclaredMethod("copyResults").insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  interp.getParens();" +
                                "  ij.measure.ResultsTable rt = (ij.measure.ResultsTable)ij.measure.ResultsTable._headlessTables.get(\"Results\");" +
                                "  if (rt==null) interp.error(\"No results\");" +
                                "  int[] p = rt._headlessPanel();" +
                                "  int ss = p[0]; int se = p[1]; int n = p[2];" +
                                "  boolean all = (ss==-1 || se==-1);" +
                                "  if (all) { ss = 0; se = n-1; if (se-ss+1<=0) return null; }" +
                                "  String labels = (String)ij.measure.ResultsTable._headlessHeadings.get(rt);" +
                                "  StringBuffer sb = new StringBuffer();" +
                                "  boolean hasRN = rt.showRowNumbers();" +
                                "  if (ij.Prefs.copyColumnHeaders && labels!=null && !labels.equals(\"\") && ss==0 && se==n-1) {" +
                                "    String s0 = labels;" +
                                "    if (hasRN && ij.Prefs.noRowNumbers) { int ix = s0.indexOf(\"\\t\"); if (ix!=-1) s0 = s0.substring(ix+1); }" +
                                "    sb.append(s0); sb.append('\\n');" +
                                "  }" +
                                "  for (int i=ss; i<=se; i++) {" +
                                "    String s = rt.getRowAsString(i);" +
                                "    if (s.endsWith(\"\\t\")) s = s.substring(0, s.length()-1);" +
                                "    if (hasRN && ij.Prefs.noRowNumbers && labels!=null && !labels.equals(\"\")) {" +
                                "      int ix = s.indexOf(\"\\t\"); if (ix!=-1) s = s.substring(ix+1);" +
                                "    }" +
                                "    sb.append(s);" +
                                "    if (i<se || se>ss) sb.append('\\n');" +
                                "  }" +
                                "  _ijcClip = sb.toString();" +
                                "  if (all) { p[0] = -1; p[1] = -1; }" +
                                "  return null;" +
                                "}");
                            // IJ.java:639-641: textPanel!=null means a Results window is open.
                            clipNote = "clip=headless-ok";
                        } catch (e) {
                            clipNote = "clip=FAILED " + String(e).replace(/\r?\n/g, " ");
                        }
                    }
                    // Headless HistogramWindow shell (HistogramWindow.java:57-72 minus super(plot), which
                    // reaches Frame.<init>). Same ReflectionFactory allocation as the RoiManager shell.
                    // Only the AWT peer constructor is skipped; list/XValues/YValues are IJ1's own.
                    if (job.fix_headless_histogram !== false) {
                        try {
                            var hwCt = getCt.invoke(hacker, "ij.gui.HistogramWindow");
                            var hpCt = getCt.invoke(hacker, "ij.gui.HistogramPlot");
                            var hFld = Java.type("javassist.CtField");
                            var hMeth = Java.type("javassist.CtNewMethod");
                            hwCt.addField(hFld.make("public static java.util.IdentityHashMap _ijcWins = new java.util.IdentityHashMap();", hwCt));
                            // HistogramWindow.java:57-72 minus super(plot) (ImageWindow -> Frame peer).
                            hwCt.addMethod(hMeth.make(
                                "public static ij.gui.HistogramWindow _ijcNew(ij.gui.HistogramPlot plot, ij.ImagePlus srcImp) {" +
                                "  ij.gui.HistogramWindow hw = null;" +
                                "  try {" +
                                "    sun.reflect.ReflectionFactory rf = sun.reflect.ReflectionFactory.getReflectionFactory();" +
                                "    java.lang.reflect.Constructor oc = Object.class.getDeclaredConstructor(new Class[0]);" +
                                "    java.lang.reflect.Constructor k = rf.newConstructorForSerialization(ij.gui.HistogramWindow.class, oc);" +
                                "    hw = (ij.gui.HistogramWindow)k.newInstance(new Object[0]);" +
                                "    java.lang.reflect.Field tf = java.awt.Frame.class.getDeclaredField(\"title\");" +
                                "    tf.setAccessible(true); tf.set(hw, plot.getTitle());" +
                                "  } catch (Exception e) { throw new RuntimeException(\"alloc \"+e); }" +
                                "  hw.srcImageID = srcImp.getID(); hw.frame = plot.frame; hw.histogram = plot.histogram;" +
                                "  hw.cal = plot.cal; hw.stats = plot.stats; hw.yMax = plot.yMax;" +
                                "  return hw;" +
                                "}", hwCt));
                            // HistogramPlot.java:369-381 with the window shell instead of the Frame.
                            hpCt.getDeclaredMethod("show").insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  ij.gui.HistogramWindow hw = ij.gui.HistogramWindow._ijcNew(this, ij.WindowManager.getImage(srcImageID));" +
                                "  ij.gui.HistogramWindow._ijcWins.put(this, hw);" +
                                "  try {" +
                                "    ij.measure.ResultsTable rt = hw.getResultsTable();" +
                                "    int col = rt.getColumnIndex(\"value\"); float[] xv = rt.getColumn(col);" +
                                "    col = rt.getColumnIndex(\"count\"); float[] yv = rt.getColumn(col);" +
                                "    setProperty(\"XValues\", xv); setProperty(\"YValues\", yv);" +
                                "  } catch (Exception e) {}" +
                                "  super.show();" +
                                "  return;" +
                                "}");
                            // Functions.java:7300-7313: the window is the shell registered above.
                            funcs.getDeclaredMethod("tableList").insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  ij.ImagePlus img0 = ij.WindowManager.getCurrentImage();" +
                                "  if (img0!=null) {" +
                                "    Object hw0 = ij.gui.HistogramWindow._ijcWins.get(img0);" +
                                "    if (hw0!=null) { ((ij.gui.HistogramWindow)hw0).showList(); return null; }" +
                                "  }" +
                                "}");
                            // Histogram.java:131: the headless dialog has no Checkbox vector.
                            var hgEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                            var hgCall = Java.type("javassist.expr.MethodCall");
                            getCt.invoke(hacker, "ij.plugin.Histogram").getDeclaredMethod("showDialog",
                                Java.to([getCt.invoke(hacker, "ij.ImagePlus")], "javassist.CtClass[]")).instrument(new hgEditor({
                                edit: function (m) {
                                    if (m instanceof hgCall && m.getClassName() === "java.util.Vector" && m.getMethodName() === "elementAt")
                                        m.replace("if (java.awt.GraphicsEnvironment.isHeadless() && $0==null) $_ = null; else $_ = $proceed($$);");
                                }
                            }));
                            histNote = "hist=headless-ok";
                        } catch (e) {
                            histNote = "hist=FAILED " + String(e).replace(/\r?\n/g, " ");
                        }
                    }
                    // Headless RoiManager. RoiManager extends PlugInFrame extends java.awt.Frame
                    // (RoiManager.java:30, PlugInFrame.java:8). Both RoiManager() (:88) and
                    // RoiManager(boolean) (:107) call super("ROI Manager"), which reaches
                    // Window.<init> and GraphicsEnvironment.checkHeadless(): HeadlessException,
                    // so even the "invisible" manager has no headless path. The field
                    // initialisers new Checkbox(...) (:53-54) throw the same way. No bytecode
                    // can skip super(...), so the instance is allocated without running any
                    // constructor: sun.reflect.ReflectionFactory.newConstructorForSerialization
                    // (c, Object.<init>) (present on the Zulu 8 JDK of the local Fiji and of
                    // .github/workflows/ij-conformance.yml). That skips only the AWT peer
                    // constructors; every manager operation (rois, JList, DefaultListModel,
                    // addRoi, runCommand, combine/and/xor, measure, multiMeasure, open, save,
                    // flatten) is the unmodified IJ1 1.54p code. _ijcInit restores each
                    // non-default initialiser of RoiManager.java:47-80 (rois, the two
                    // Checkboxes, defaultLineWidth, firstTime, recordShowAll, translateX/Y,
                    // multiCropShow) and the constructor bodies (:94-101, :108-111).
                    // Untested: show, dispose, toFront and setLocation touch the frame peer.
                    // Every rewrite is guarded on GraphicsEnvironment.isHeadless().
                    if (job.fix_roimanager !== false) {
                        try {
                            var rmCt = getCt.invoke(hacker, "ij.plugin.frame.RoiManager");
                            var rmPool = rmCt.getClassPool();
                            var rmMethod = Java.type("javassist.CtNewMethod");
                            [
                                "public static Object _ijcAlloc(Class c) {" +
                                "  try {" +
                                "    sun.reflect.ReflectionFactory rf = sun.reflect.ReflectionFactory.getReflectionFactory();" +
                                "    java.lang.reflect.Constructor oc = Object.class.getDeclaredConstructor(new Class[0]);" +
                                "    java.lang.reflect.Constructor k = rf.newConstructorForSerialization(c, oc);" +
                                "    return k.newInstance(new Object[0]);" +
                                "  } catch (Exception e) { throw new RuntimeException(\"alloc \"+e); }" +
                                "}",
                                "public void _ijcInit() {" +
                                "  try {" +
                                "    java.lang.reflect.Field tf = java.awt.Frame.class.getDeclaredField(\"title\");" +
                                "    tf.setAccessible(true); tf.set(this, \"ROI Manager\");" +
                                "    java.lang.reflect.Field pf = ij.plugin.frame.PlugInFrame.class.getDeclaredField(\"title\");" +
                                "    pf.setAccessible(true); pf.set(this, \"ROI Manager\");" +
                                "  } catch (Exception e) { throw new RuntimeException(\"init \"+e); }" +
                                "  rois = new java.util.ArrayList();" +
                                "  showAllCheckbox = (java.awt.Checkbox)_ijcAlloc(java.awt.Checkbox.class);" +
                                "  labelsCheckbox = (java.awt.Checkbox)_ijcAlloc(java.awt.Checkbox.class);" +
                                "  list = new javax.swing.JList();" +
                                "  listModel = new javax.swing.DefaultListModel();" +
                                "  list.setModel(listModel);" +
                                "  defaultLineWidth = 1; firstTime = true; translateX = 10.0; translateY = 10.0;" +
                                "  multiCropShow = true; recordShowAll = true; errorMessage = null;" +
                                "}",
                                // RoiManager.java:89-101 and :108-111.
                                "public static ij.plugin.frame.RoiManager _ijcNew(boolean visible) {" +
                                "  if (visible && instance!=null) return (ij.plugin.frame.RoiManager)instance;" +
                                "  ij.plugin.frame.RoiManager rm = (ij.plugin.frame.RoiManager)_ijcAlloc(ij.plugin.frame.RoiManager.class);" +
                                "  rm._ijcInit();" +
                                "  if (visible && !(ij.IJ.isMacro() && ij.macro.Interpreter.getBatchModeRoiManager()!=null)) instance = rm;" +
                                "  return rm;" +
                                "}"
                            ].forEach(function (src) { rmCt.addMethod(rmMethod.make(src, rmCt)); });
                            var NewExpr = Java.type("javassist.expr.NewExpr");
                            var RmEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                            var rmHits = 0;
                            // Functions.java:3118, Interpreter.java:2280, OverlayCommands.java:379,
                            // RoiManager.getRoiManager (:2072).
                            ["ij.macro.Functions", "ij.macro.Interpreter", "ij.plugin.OverlayCommands",
                             "ij.plugin.frame.RoiManager"].forEach(function (cn) {
                                getCt.invoke(hacker, cn).instrument(new RmEditor({
                                    edit: function (e) {
                                        if (!(e instanceof NewExpr)) return;
                                        if (e.getClassName() !== "ij.plugin.frame.RoiManager") return;
                                        var vis = e.getSignature() === "()V" ? "true" : "false";
                                        e.replace("if (java.awt.GraphicsEnvironment.isHeadless()) $_ = ij.plugin.frame.RoiManager._ijcNew(" + vis + ");" +
                                                  " else $_ = $proceed($$);");
                                        rmHits++;
                                    }
                                }));
                            });
                            var rmIj = getCt.invoke(hacker, "ij.IJ");
                            var rmStr = rmPool.get("java.lang.String");
                            rmIj.getDeclaredMethod("runPlugIn",
                                Java.to([rmStr, rmStr, rmStr], "javassist.CtClass[]")).insertBefore(
                                "if (java.awt.GraphicsEnvironment.isHeadless() && $2.equals(\"ij.plugin.frame.RoiManager\")) {" +
                                "  return ij.plugin.frame.RoiManager._ijcNew(true); }");
                            if (rmHits < 4) throw new Error("only " + rmHits + " RoiManager constructions rewritten");
                            rmNote = "rm=headless-ok(" + rmHits + ")";
                        } catch (e) {
                            rmNote = "rm=FAILED " + String(e).replace(/\r?\n/g, " ");
                        }
                    }
                    return null;
                }
            })));
            var leCtor = LegacyEnvironment.class.getDeclaredConstructor(
                java.lang.ClassLoader.class, java.lang.Boolean.TYPE, LegacyInjector.class);
            leCtor.setAccessible(true);
            var env = leCtor.newInstance(loader, GE.isHeadless(), injector);
            env.disableInitializer();
            env.noPluginClassLoader();
            env.suppressIJ1ScriptDiscovery();
            applying = true;
            env.applyPatches();
            preinitDone = true;
            patchNote = "preinit-ok";
            hgdNote += imageNote + nonblockingNote;
            if (tablesNote) hgdNote += " " + tablesNote;
            if (rmNote) hgdNote += " " + rmNote;
            if (clipNote) hgdNote += " " + clipNote;
            if (histNote) hgdNote += " " + histNote;
            if (twNote) hgdNote += " " + twNote;
        } catch (e) {
            // Before applyPatches nothing is defined yet, so plain preinit is still safe.
            if (applying) {
                preinitDone = true;
                patchNote = "preinit-FAILED " + e + " :: " + frames(e, 4);
            } else {
                hgdNote += " callback=FAILED " + String(e).replace(/\r?\n/g, " ");
            }
        }
    }
    if (!preinitDone) {
        try {
            LegacyInjector.preinit(loader);
            patchNote = "preinit-ok";
        } catch (e) {
            patchNote = "preinit-FAILED " + e + " :: " + frames(e, 4);
        }
    }
    // Analyze>Color Table: LUT_Editor.run builds four Buttons and a Panel before the dialog
    // (LUT_Editor.java:44-58); new Button throws HeadlessException. Headless only, each
    // Button is null and the null receiver/argument calls are skipped. ColorPanel, applyLUT
    // and the dialog itself run unmodified. Its own block and note, so the cmd= marker stays.
    if (job.fix_lut_editor !== false) {
        try {
            var CLL = Java.type("java.lang.ClassLoader");
            var flcl = CLL.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flcl.setAccessible(true);
            if (flcl.invoke(loader, "ij.plugin.LUT_Editor") !== null) {
                hgdNote += " lut=FAILED-already-loaded";
            } else {
                var lutPool = new (Java.type("javassist.ClassPool"))(true);
                lutPool.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                var LutNew = Java.type("javassist.expr.NewExpr");
                var LutCall = Java.type("javassist.expr.MethodCall");
                var LutEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                var lutHits = {n: 0};
                var lutCt = lutPool.get("ij.plugin.LUT_Editor");
                lutCt.getDeclaredMethod("run").instrument(new LutEditor({
                    edit: function (e) {
                        if (e instanceof LutNew) {
                            if (e.getClassName() === "java.awt.Button") {
                                e.replace("if (java.awt.GraphicsEnvironment.isHeadless()) $_ = null; else $_ = $proceed($$);");
                                lutHits.n++;
                            }
                        } else if (e instanceof LutCall) {
                            var lutName = e.getMethodName();
                            if (lutName === "addActionListener" && e.getClassName().indexOf("java.awt.") === 0) {
                                e.replace("if (!(java.awt.GraphicsEnvironment.isHeadless() && $0==null)) $proceed($$);");
                                lutHits.n++;
                            } else if (lutName === "add" && e.getSignature().indexOf("(Ljava/awt/Component;)") === 0) {
                                e.replace("if (java.awt.GraphicsEnvironment.isHeadless() && $1==null) $_ = null; else $_ = $proceed($$);");
                                lutHits.n++;
                            }
                        }
                    }
                }));
                if (lutHits.n == 0) throw new Error("LUT_Editor.run has no Button call");
                lutCt.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " lut=lut-editor-ok";
            }
        } catch (e) {
            hgdNote += " lut=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // Command dialogs that reach into the AWT fields of their GenericDialog. The
    // patcher's HeadlessGenericDialog returns null from getStringFields and
    // getNumericFields, so the field wiring alone NPE'd before showDialog. Each guard
    // fires only on a null field in a headless JVM and is scoped to one method; macro
    // option parsing, validation and the command's real work run unchanged.
    if (job.fix_command_dialogs !== false) {
        try {
            var CL2 = Java.type("java.lang.ClassLoader");
            var flc2 = CL2.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flc2.setAccessible(true);
            if (flc2.invoke(loader, "ij.plugin.ChannelArranger") !== null ||
                flc2.invoke(loader, "ij.plugin.AVI_Reader") !== null) {
                hgdNote += " cmd=FAILED-already-loaded";
            } else {
                var cmdPool = new (Java.type("javassist.ClassPool"))(true);
                cmdPool.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                var MethodCall = Java.type("javassist.expr.MethodCall");
                var Editor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                var headless = "java.awt.GraphicsEnvironment.isHeadless()";
                // Each table maps "Class.method" -> replacement for one call site kind.
                function guardCalls(method, table) {
                    var hits = {};
                    method.instrument(new Editor({
                        edit: function (m) {
                            if (!(m instanceof MethodCall)) return;
                            var key = m.getClassName() + "." + m.getMethodName();
                            if (table[key] === undefined) return;
                            m.replace(table[key]);
                            hits[key] = (hits[key] || 0) + 1;
                        }
                    }));
                    for (var k in table)
                        if (!hits[k]) throw new Error(method.getLongName() + " has no call to " + k);
                }
                // ChannelArranger.java:37-47. The thumbnails canvas and panel construct
                // headlessly; the order field is a null element of a null Vector.
                var ca = cmdPool.get("ij.plugin.ChannelArranger");
                guardCalls(ca.getDeclaredMethod("run", Java.to([cmdPool.get("java.lang.String")], "javassist.CtClass[]")), {
                    "java.util.Vector.elementAt":
                        "if (" + headless + " && ($0==null || $1>=$0.size())) $_ = null; else $_ = $proceed($$);",
                    "java.awt.TextField.addTextListener":
                        "if (!(" + headless + " && $0==null)) $proceed($$);"
                });
                // AVI_Reader.java:525-527,544-546. An empty Last field reads as "0"
                // (reading to the end); with no field the dialog's own default stands.
                var avi = cmdPool.get("ij.plugin.AVI_Reader");
                guardCalls(avi.getDeclaredMethod("showDialog"), {
                    "java.util.Vector.lastElement":
                        "if (" + headless + " && ($0==null || $0.isEmpty())) $_ = null; else $_ = $proceed($$);",
                    "java.awt.TextField.setText":
                        "if (!(" + headless + " && $0==null)) $proceed($$);",
                    "java.awt.TextField.getText":
                        "if (" + headless + " && $0==null) $_ = \"0\"; else $_ = $proceed($$);"
                });
                ca.toClass(loader, LegacyInjector.class.getProtectionDomain());
                avi.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " cmd=channel-arranger-ok,avi-reader-ok";
            }
        } catch (e) {
            hgdNote += " cmd=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // Emulate the desktop "Results" window. With no ImageJ frame IJ.getTextPanel() is
    // null forever (IJ.java:730-733), so Analyzer.displayResults' "delete rt rows added
    // by particle analyzer" block (Analyzer.java:851-858) deleted every earlier row on
    // each Measure. And ResultsTable.show("Results") adopts `this` as the system table
    // (ResultsTable.java:1093-1094), which headless skips at :1066; MaximumFinder
    // output=Count (MaximumFinder.java:797-820) relies on that adoption.
    if (job.fix_results_window !== false) {
        try {
            var CL = Java.type("java.lang.ClassLoader");
            var flc = CL.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flc.setAccessible(true);
            if (flc.invoke(loader, "ij.plugin.filter.Analyzer") !== null ||
                flc.invoke(loader, "ij.measure.ResultsTable") !== null) {
                hgdNote += " rw=FAILED-already-loaded";
            } else {
                var pool2 = tablePool;
                if (pool2==null) {
                    pool2 = new (Java.type("javassist.ClassPool"))(true);
                    pool2.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                }
                var an = pool2.get("ij.plugin.filter.Analyzer");
                var rtc = pool2.get("ij.measure.ResultsTable");
                var sigS = Java.to([pool2.get("java.lang.String")], "javassist.CtClass[]");
                // IJ.write appends without raising an existing Results window
                // (Analyzer.java:845-864). Only its first appearance takes focus.
                an.getDeclaredMethod("displayResults").insertBefore(
                    "if (ij.IJ.getTextPanel()==null) {" +
                    (job.fix_headless_tables !== false ?
                     "  if (rt==ij.plugin.filter.Analyzer.getResultsTable() &&" +
                     "      ij.measure.ResultsTable._headlessTables.get(\"Results\")!=rt) rt.show(\"Results\");" +
                     "  else if (ij.measure.ResultsTable._headlessTables.get(\"Results\")==rt) rt._headlessAppendRow();" : "") +
                    "  return; }");
                rtc.getDeclaredMethod("show", sigS).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ($1==null || $1.equals(\"Results\"))) {" +
                    "  if (this!=ij.plugin.filter.Analyzer.getResultsTable()) ij.plugin.filter.Analyzer.setResultsTable(this);" +
                    "  if (size()>0) ij.plugin.filter.Analyzer.setUnsavedMeasurements(true);" +
                    "  return;" +
                    "}");
                // Part 2: register before the early returns above and at ResultsTable.java:1066.
                // Keep the title on the object too, for Table.update and deferred show calls.
                if (job.fix_headless_tables !== false) {
                    rtc.addMethod(Java.type("javassist.CtNewMethod").make(
                        "public void _headlessRegister(String name) {" +
                        "  _headlessShowPanel(name);" +
                        "  title = name==null ? \"Results\" : name;" +
                        "  _headlessTables.put(title, this); _headlessFront = this;" +
                        "}", rtc));
                    rtc.getDeclaredMethod("show", sigS).insertBefore(
                        "if (java.awt.GraphicsEnvironment.isHeadless()) _headlessRegister($1);");
                    // Overlay.measure bypasses show (Functions.java:6867-6872). Check
                    // before Analyzer converts a null detach into a fresh, hidden table.
                    an.getDeclaredMethod("setResultsTable").insertBefore(
                        "if (java.awt.GraphicsEnvironment.isHeadless() && $1!=null)" +
                        "  $1._headlessRegister(\"Results\");");
                    rtc.getDeclaredMethod("getResultsTable", sigS).insertAfter(
                        "if ($_==null && $1!=null && java.awt.GraphicsEnvironment.isHeadless())" +
                        "  $_ = (ij.measure.ResultsTable)_headlessTables.get($1);");
                    rtc.getDeclaredMethod("getActiveTable").insertAfter(
                        "if ($_==null && java.awt.GraphicsEnvironment.isHeadless()) $_ = _headlessFront;");
                    // Analyzer.java:955-958 clears an open Results window with the counter.
                    an.getDeclaredMethod("resetCounter").insertAfter(
                        "if ($_ && java.awt.GraphicsEnvironment.isHeadless() &&" +
                        "    ij.measure.ResultsTable._headlessTables.get(\"Results\")!=null)" +
                        "  ((ij.measure.ResultsTable)ij.measure.ResultsTable._headlessTables.get(\"Results\"))._headlessClearPanel();");
                    // Analyzer's own IJ.isResultsWindow() sites (Analyzer.java:430,450 reset()
                    // when it is false) read the emulated Results window. Scoped to Analyzer:
                    // hooking IJ.isResultsWindow itself sends MeasurementsWriter.java:21-26 down
                    // the null-TextPanel branch and saveAs("Results") writes nothing.
                    var anEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                    var anCall = Java.type("javassist.expr.MethodCall");
                    var anHits = 0;
                    an.instrument(new anEditor({
                        edit: function (m) {
                            if (m instanceof anCall && m.getClassName() === "ij.IJ" && m.getMethodName() === "isResultsWindow") {
                                m.replace("if (java.awt.GraphicsEnvironment.isHeadless())" +
                                          " $_ = ij.measure.ResultsTable._headlessTables.get(\"Results\")!=null;" +
                                          " else $_ = $proceed($$);");
                                anHits++;
                            }
                        }
                    }));
                    if (anHits == 0) throw new Error("Analyzer has no IJ.isResultsWindow call");
                    hgdNote += " rw=headless-tables-ok";
                }
                rtc.toClass(loader, LegacyInjector.class.getProtectionDomain());
                an.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " rw=results-window-sync-ok";
            }
        } catch (e) {
            hgdNote += " rw=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // Analyze>Calibrate... builds its Open.../Save... button panel before the dialog
    // reads any option (Calibrator.java:100,123-133); new Panel() throws HeadlessException.
    // Headless only, the panel is null and never added. The macro option reads
    // (Calibrator.java:109-114) and calibrate(imp) (Calibrator.java:137) are untouched.
    if (job.fix_calibrator_panel !== false) {
        try {
            var CL3 = Java.type("java.lang.ClassLoader");
            var flc3 = CL3.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flc3.setAccessible(true);
            if (flc3.invoke(loader, "ij.plugin.filter.Calibrator") !== null) {
                hgdNote += " cal=FAILED-already-loaded";
            } else {
                var calPool = new (Java.type("javassist.ClassPool"))(true);
                calPool.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                var CalCall = Java.type("javassist.expr.MethodCall");
                var CalEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                var calHeadless = "java.awt.GraphicsEnvironment.isHeadless()";
                // "Class.method" -> replacement; a call site that has gone is an error.
                var guardCalibratorCalls = function (method, table) {
                    var hits = {};
                    method.instrument(new CalEditor({
                        edit: function (m) {
                            if (!(m instanceof CalCall)) return;
                            var key = m.getClassName() + "." + m.getMethodName();
                            if (table[key] === undefined) return;
                            m.replace(table[key]);
                            hits[key] = (hits[key] || 0) + 1;
                        }
                    }));
                    for (var k in table)
                        if (!hits[k]) throw new Error(method.getLongName() + " has no call to " + k);
                };
                var calc = calPool.get("ij.plugin.filter.Calibrator");
                guardCalibratorCalls(calc.getDeclaredMethod("showDialog", Java.to([calPool.get("ij.ImagePlus")], "javassist.CtClass[]")), {
                    "ij.plugin.filter.Calibrator.makeButtonPanel":
                        "if (" + calHeadless + ") $_ = null; else $_ = $proceed($$);",
                    "ij.gui.GenericDialog.addPanel":
                        "if (!(" + calHeadless + " && $1==null)) $proceed($$);"
                });
                calc.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " cal=calibrator-ok";
            }
        } catch (e) {
            hgdNote += " cal=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // Process>Batch>Virtual Stack... / Macro...: BatchProcessor builds AWT Panels,
    // Buttons, TextFields, and attaches an ItemListener to choices.elementAt(1)
    // (BatchProcessor.java:121-143, :266-303), then reads inputDir/outputDir/TextArea1
    // in run() (:82, :96, :114-117). In headless macro mode (GraphicsEnvironment.isHeadless()
    // && Macro.getOptions()!=null), skip AWT panel/button construction, null-guard the
    // Choice cast/listener, and read Prefs/macro field when the AWT fields are null.
    // Latch _ijcHeadlessMacro in showDialog() because inner runMacro() calls can clear
    // Macro.getOptions() before run() finishes (:114-117). processVirtualStack() and
    // runBatchMacro() execute unmodified IJ1 1.54p code.
    if (job.fix_batch_processor !== false) {
        try {
            var CL4 = Java.type("java.lang.ClassLoader");
            var flc4 = CL4.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flc4.setAccessible(true);
            if (flc4.invoke(loader, "ij.plugin.BatchProcessor") !== null) {
                hgdNote += " bp=FAILED-already-loaded";
            } else {
                var bpPool = new (Java.type("javassist.ClassPool"))(true);
                bpPool.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                var bp = bpPool.get("ij.plugin.BatchProcessor");
                var bpField = Java.type("javassist.CtField");
                bp.addField(bpField.make("private boolean _ijcHeadlessMacro;", bp));
                bp.addField(bpField.make("private String _ijcLastDirKey = \"batch.output\";", bp));
                bp.addField(bpField.make("private Object _ijcSavedInterp;", bp));
                bp.addField(bpField.make("private Object _ijcSavedTable;", bp));
                bp.addField(bpField.make("private Object _ijcSavedActs;", bp));
                bp.addField(bpField.make("private boolean _ijcSavedBatch;", bp));
                bp.addField(bpField.make("private ij.ImagePlus _ijcSavedTemp;", bp));
                var gdSig = Java.to([bpPool.get("ij.gui.GenericDialog")], "javassist.CtClass[]");
                bp.getDeclaredMethod("addPanels", gdSig).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) return;");
                bp.getDeclaredMethod("addButtons", gdSig).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) return;");
                var BpEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                var BpCall = Java.type("javassist.expr.MethodCall");
                var BpFieldAccess = Java.type("javassist.expr.FieldAccess");
                var showDialogMethod = bp.getDeclaredMethod("showDialog");
                showDialogMethod.insertBefore(
                    "_ijcHeadlessMacro = java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null;");
                var showHits = {};
                showDialogMethod.instrument(new BpEditor({
                    edit: function (m) {
                        if (!(m instanceof BpCall)) return;
                        var key = m.getClassName() + "." + m.getMethodName();
                        if (key === "java.util.Vector.elementAt") {
                            m.replace("if (_ijcHeadlessMacro && ($0==null || $1>=$0.size() || !($0.elementAt($1) instanceof java.awt.Choice))) $_ = null; else $_ = $proceed($$);");
                            showHits[key] = (showHits[key] || 0) + 1;
                        } else if (key === "java.awt.Choice.addItemListener") {
                            m.replace("if (!(_ijcHeadlessMacro && $0==null)) $proceed($$);");
                            showHits[key] = (showHits[key] || 0) + 1;
                        }
                    }
                }));
                ["java.util.Vector.elementAt", "java.awt.Choice.addItemListener"].forEach(function (k) {
                    if (!showHits[k]) throw new Error(showDialogMethod.getLongName() + " has no call to " + k);
                });
                var runMethod = bp.getDeclaredMethod("run", Java.to([bpPool.get("java.lang.String")], "javassist.CtClass[]"));
                var runHits = {};
                runMethod.instrument(new BpEditor({
                    edit: function (e) {
                        if (e instanceof BpFieldAccess && e.isReader() && e.getClassName() === "ij.plugin.BatchProcessor") {
                            var fn = e.getFieldName();
                            if (fn === "inputDir") {
                                e.replace("$_ = $proceed($$); _ijcLastDirKey = \"batch.input\";");
                                runHits[fn] = (runHits[fn] || 0) + 1;
                            } else if (fn === "outputDir") {
                                e.replace("$_ = $proceed($$); _ijcLastDirKey = \"batch.output\";");
                                runHits[fn] = (runHits[fn] || 0) + 1;
                            }
                        } else if (e instanceof BpCall) {
                            var key = e.getClassName() + "." + e.getMethodName();
                            if (key === "java.awt.TextField.getText") {
                                e.replace("if (_ijcHeadlessMacro && $0==null) $_ = ij.Prefs.get(_ijcLastDirKey, \"\"); else $_ = $proceed($$);");
                                runHits[key] = (runHits[key] || 0) + 1;
                            } else if (key === "java.awt.TextArea.getText") {
                                e.replace("if (_ijcHeadlessMacro && $0==null) $_ = (this.macro==null ? \"\" : this.macro); else $_ = $proceed($$);");
                                runHits[key] = (runHits[key] || 0) + 1;
                            }
                        }
                    }
                }));
                ["inputDir", "outputDir", "java.awt.TextField.getText", "java.awt.TextArea.getText"].forEach(function (k) {
                    if (!runHits[k]) throw new Error(runMethod.getLongName() + " has no access/call to " + k);
                });
                // Headless open images live in Interpreter.imageTable rather than AWT ImageWindows,
                // and Interpreter.finishUp() clears static instance/batchMode/imageTable/imageActivations
                // when runBatchMacro() exits. Save and restore the caller's Interpreter state around
                // runMacro() in headless macro mode so post-batch commands still see open images.
                var runMacroMethod = bp.getDeclaredMethod("runMacro",
                    Java.to([bpPool.get("java.lang.String"), bpPool.get("ij.ImagePlus")], "javassist.CtClass[]"));
                runMacroMethod.insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && _ijcHeadlessMacro) {" +
                    "  try {" +
                    "    java.lang.reflect.Field fInst = ij.macro.Interpreter.class.getDeclaredField(\"instance\"); fInst.setAccessible(true);" +
                    "    java.lang.reflect.Field fTab = ij.macro.Interpreter.class.getDeclaredField(\"imageTable\"); fTab.setAccessible(true);" +
                    "    java.lang.reflect.Field fAct = ij.macro.Interpreter.class.getDeclaredField(\"imageActivations\"); fAct.setAccessible(true);" +
                    "    _ijcSavedInterp = fInst.get(null);" +
                    "    _ijcSavedTable = fTab.get(null);" +
                    "    _ijcSavedActs = fAct.get(null);" +
                    "    _ijcSavedBatch = ij.macro.Interpreter.batchMode;" +
                    "    _ijcSavedTemp = ij.WindowManager.getTempCurrentImage();" +
                    "    fTab.set(null, null);" +
                    "    fAct.set(null, null);" +
                    "  } catch (Exception ex) { throw new RuntimeException(ex); }" +
                    "}");
                runMacroMethod.insertAfter(
                    "if (java.awt.GraphicsEnvironment.isHeadless() && _ijcHeadlessMacro) {" +
                    "  try {" +
                    "    java.lang.reflect.Field fInst = ij.macro.Interpreter.class.getDeclaredField(\"instance\"); fInst.setAccessible(true);" +
                    "    java.lang.reflect.Field fTab = ij.macro.Interpreter.class.getDeclaredField(\"imageTable\"); fTab.setAccessible(true);" +
                    "    java.lang.reflect.Field fAct = ij.macro.Interpreter.class.getDeclaredField(\"imageActivations\"); fAct.setAccessible(true);" +
                    "    fInst.set(null, _ijcSavedInterp);" +
                    "    ij.macro.Interpreter.batchMode = _ijcSavedBatch;" +
                    "    fTab.set(null, _ijcSavedTable);" +
                    "    fAct.set(null, _ijcSavedActs);" +
                    "    ij.WindowManager.setTempCurrentImage(_ijcSavedTemp);" +
                    "  } catch (Exception ex) { throw new RuntimeException(ex); }" +
                    "}", true);
                bp.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " bp=batch-processor-ok";
            }
        } catch (e) {
            hgdNote += " bp=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
    // ImageInfo ("Show Info...") and ThreadLister ("Threads") open non-image TextWindows
    // on desktop IJ1 (ImageInfo.java:521-526, ThreadLister.java:20). Record their titles
    // in ResultsTable._headlessTextWindows when running headlessly.
    if (job.fix_headless_text_windows !== false && patchTables) {
        try {
            var CL5 = Java.type("java.lang.ClassLoader");
            var flc5 = CL5.class.getDeclaredMethod("findLoadedClass", java.lang.String.class);
            flc5.setAccessible(true);
            if (flc5.invoke(loader, "ij.plugin.ImageInfo") !== null ||
                flc5.invoke(loader, "ij.plugin.ThreadLister") !== null) {
                hgdNote += " twp=FAILED-already-loaded";
            } else {
                var twPool = tablePool;
                if (twPool==null) {
                    twPool = new (Java.type("javassist.ClassPool"))(true);
                    twPool.appendClassPath(new (Java.type("javassist.LoaderClassPath"))(loader));
                }
                var CtInt = Java.type("javassist.CtClass").intType;
                var infoCt = twPool.get("ij.plugin.ImageInfo");
                infoCt.getDeclaredMethod("showInfo",
                    Java.to([twPool.get("ij.ImagePlus"), twPool.get("java.lang.String"), CtInt, CtInt],
                            "javassist.CtClass[]")).insertBefore(
                    "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                    "  String t = \"Info for \" + $1.getTitle();" +
                    "  java.util.ArrayList lines = new java.util.ArrayList();" +
                    "  lines.add($2);" +
                    "  ij.measure.ResultsTable._headlessTextWindows.put(t, lines);" +
                    "  return;" +
                    "}");
                var tlCt = twPool.get("ij.plugin.ThreadLister");
                var TlNew = Java.type("javassist.expr.NewExpr");
                var TlEditor = Java.extend(Java.type("javassist.expr.ExprEditor"));
                var tlHits = {n: 0};
                tlCt.getDeclaredMethod("run", Java.to([twPool.get("java.lang.String")], "javassist.CtClass[]")).instrument(new TlEditor({
                    edit: function (e) {
                        if (e instanceof TlNew && e.getClassName() === "ij.text.TextWindow") {
                            e.replace(
                                "if (java.awt.GraphicsEnvironment.isHeadless()) {" +
                                "  java.util.ArrayList lines = new java.util.ArrayList();" +
                                "  lines.add($2);" +
                                "  ij.measure.ResultsTable._headlessTextWindows.put($1, lines);" +
                                "  $_ = null;" +
                                "} else $_ = $proceed($$);");
                            tlHits.n++;
                        }
                    }
                }));
                if (tlHits.n == 0) throw new Error("ThreadLister.run has no TextWindow construction");
                infoCt.toClass(loader, LegacyInjector.class.getProtectionDomain());
                tlCt.toClass(loader, LegacyInjector.class.getProtectionDomain());
                hgdNote += " twp=text-window-plugins-ok";
            }
        } catch (e) {
            hgdNote += " twp=FAILED " + String(e).replace(/\r?\n/g, " ");
        }
    }
}
print("===PATCH " + patchNote + " hgd=" + hgdNote + "===");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var KeyEvent = Java.type("java.awt.event.KeyEvent");
var Interpreter = Java.type("ij.macro.Interpreter");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var Prefs = Java.type("ij.Prefs");

// Menus.pluginsTable = ij1's own menu builder (AWT a no-op under the patcher; plugins.dir
// left unset so it never walks an install) + IJ_Props.txt + the caller's plugins.config.
function seedPluginsTable(extra) {
    var menusErr = "";
    try { Menus.updateImageJMenus(); } catch (e) { menusErr = String(e); }
    var table = Menus.getCommands();
    if (table === null) table = new Hashtable();
    print("===MENUS builtins=" + table.size() + " err=" + menusErr + "===");
    var is = IJ.class.getResourceAsStream("/IJ_Props.txt");
    if (is !== null) {
        var br = new BufferedReader(new InputStreamReader(is, SC.UTF_8));
        var line;
        while ((line = br.readLine()) !== null) {
            line = line.trim();
            if (line.length === 0 || line.charAt(0) === '#') continue;
            var eq = line.indexOf('=');
            if (eq < 0) continue;
            var rhs = line.substring(eq + 1);
            var q1 = rhs.indexOf('"');
            if (q1 < 0) continue;
            var q2 = rhs.indexOf('"', q1 + 1);
            if (q2 < 0) continue;
            var label = rhs.substring(q1 + 1, q2);
            // Menus.java:529-538, transcribed: a trailing [shortcut] leaves the label only when it
            // converts to a positive, non-function-key code; no trim afterwards, as in IJ1.
            if (label.length > 0 && label.charAt(label.length - 1) === ']') {
                var ob = label.lastIndexOf('[');
                if (ob > 0) {
                    var sc = label.substring(ob + 1, label.length - 1);
                    var kc = Menus.convertShortcutToCode(sc);
                    var isFKey = kc >= KeyEvent.VK_F1 && kc <= KeyEvent.VK_F12;
                    if (kc > 0 && !isFKey) label = label.substring(0, ob);
                }
            }
            var comma = rhs.indexOf(',', q2 + 1);
            if (comma < 0) continue;
            var cmd = rhs.substring(comma + 1).trim();
            if (cmd.length > 0) table.put(label, cmd);
        }
        br.close();
    }
    var builtins = {
        "Convert to Mask": "ij.plugin.Thresholder(\"mask\")",
        "Measure": "ij.plugin.filter.Analyzer",
        "Clear Results": "ij.plugin.filter.Analyzer(\"clear\")",
        "Split Channels": "ij.plugin.ChannelSplitter",
        "Crop": "ij.plugin.filter.Resizer(\"crop\")",
        "Fill Holes": "ij.plugin.filter.Binary(\"fill\")",
        "Watershed": "ij.plugin.filter.EDM(\"watershed\")",
        "Dilate": "ij.plugin.filter.Binary(\"dilate\")",
        "Erode": "ij.plugin.filter.Binary(\"erode\")",
        "Open": "ij.plugin.filter.Binary(\"open\")",
        "Close-": "ij.plugin.filter.Binary(\"close\")",
        "Find Edges": "ij.plugin.filter.Filters(\"edge\")",
        "Flip Vertically": "ij.plugin.filter.Transformer(\"flipv\")",
        "Rotate 90 Degrees Left": "ij.plugin.filter.Transformer(\"left\")",
        "Flatten": "ij.plugin.OverlayCommands(\"flatten\")",
        "8-bit": "ij.plugin.Converter(\"8-bit\")",
        "RGB Color": "ij.plugin.Converter(\"RGB Color\")",
        "Fire": "ij.plugin.LutLoader(\"fire\")",
        "Draw": "ij.plugin.filter.Filler(\"draw\")",
        "Fill": "ij.plugin.filter.Filler(\"fill\")",
        "Select None": "ij.plugin.Selection(\"none\")",
        "Distance Map": "ij.plugin.filter.EDM(\"edm\")",
        "Outline": "ij.plugin.filter.Binary(\"outline\")",
        "Skeletonize": "ij.plugin.filter.Binary(\"skel\")"
    };
    for (var k in builtins) if (!table.containsKey(k)) table.put(k, builtins[k]);
    if (extra) for (var k2 in extra) if (!table.containsKey(k2)) table.put(k2, extra[k2]);

    var field = Menus.class.getDeclaredField("pluginsTable");
    field.setAccessible(true);
    field.set(null, table);
    return table;
}

var table = seedPluginsTable(job.extra_commands);
Prefs.blackBackground = true;
if (job.redirect_errors) IJ.redirectErrorMessages(true);

if (job.dump_commands) {
    var keys = java.util.Collections.list(table.keys());
    java.util.Collections.sort(keys);
    for (var i = 0; i < keys.size(); i++) print("===CMD " + keys.get(i));
    print("===CMDCOUNT " + keys.size());
    System.exit(0);
}

var code = readAll(job.ijm_path);
var box = { err: "", ms: 0.0, interp: null, exc: "" };
var t0 = System.nanoTime();
var threadName = job.thread_name ? job.thread_name : "Run$_Macro$";
var th = new java.lang.Thread(function () {
    try {
        box.interp = new Interpreter();
        box.interp.run(code);
    } catch (e) {
        box.err = String(e) + " :: " + frames(e, 6);
        box.exc = String(e);
    }
}, threadName);
th.setDaemon(true);
th.start();
th.join(job.timeout_ms);
if (th.isAlive()) box.err = "PROBE_TIMEOUT after " + job.timeout_ms + "ms";
box.ms = (System.nanoTime() - t0) / 1e6;

function str(x) { return (x === null || x === undefined) ? null : String(x); }
var diag = { thread: threadName, redirect_errors: !!job.redirect_errors };
try { diag.ij_error_message = str(IJ.getErrorMessage()); } catch (e) { diag.ij_error_message = "DIAG-FAILED " + e; }
try { diag.ij_log = str(IJ.getLog()); } catch (e) { diag.ij_log = "DIAG-FAILED " + e; }
try {
    diag.interp_was_error = box.interp !== null ? !!box.interp.wasError() : null;
    diag.interp_error_message = box.interp !== null ? str(box.interp.getErrorMessage()) : null;
} catch (e) { diag.interp_was_error = null; diag.interp_error_message = "DIAG-FAILED " + e; }
try {
    var abortField = Java.type("ij.Macro").class.getDeclaredField("abort");
    abortField.setAccessible(true);
    diag.macro_abort_flag = !!abortField.getBoolean(null);
} catch (e) { diag.macro_abort_flag = null; }
diag.exception = box.exc;
try { diag.n_results = ResultsTable.getResultsTable().size(); } catch (e) { diag.n_results = null; }
print("===JOB_DIAG " + JSON.stringify(diag) + "===");
print("===JOB_END MS=" + box.ms.toFixed(3) + " ERR=" + String(box.err).replace(/\r?\n/g, " ") + "===");
System.exit(0);
"""


# ===================================================================== jars & environment

def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_jars(dest: pathlib.Path | str, *, timeout_s: float = 120.0) -> list[pathlib.Path]:
    """Download every pinned jar into ``dest``, SHA-256 verified before it is moved into place.

    A jar already present with the pinned digest is not downloaded again. A download whose
    digest differs is deleted and raises ``ConformanceEnvError``; nothing unverified is
    ever left under its final name.
    """
    dest = pathlib.Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for name, (want, url) in PINNED_JARS.items():
        final = dest / name
        if final.is_file() and sha256_file(final) == want:
            print(f"[fetch] {name}: present, sha256 ok")
            out.append(final)
            continue
        part = dest / (name + ".part")
        h = hashlib.sha256()
        try:
            with urllib.request.urlopen(url, timeout=timeout_s) as resp, open(part, "wb") as fh:
                while True:
                    chunk = resp.read(1 << 16)
                    if not chunk:
                        break
                    h.update(chunk)
                    fh.write(chunk)
        except Exception:
            part.unlink(missing_ok=True)
            raise
        got = h.hexdigest()
        if got != want:
            part.unlink(missing_ok=True)
            raise ConformanceEnvError(f"{name}: sha256 mismatch from {url}: got {got}, pinned {want}")
        os.replace(part, final)
        print(f"[fetch] {name}: downloaded, sha256 ok")
        out.append(final)
    return out


def resolve_jars_dir(jars_dir: str | None = None, fiji_dir: str | None = None) -> pathlib.Path:
    """``--jars-dir`` -> ``IJ_CONFORMANCE_JARS_DIR`` -> ``--fiji-dir/jars`` -> the default Fiji's."""
    for cand in (jars_dir, os.environ.get("IJ_CONFORMANCE_JARS_DIR")):
        if cand:
            return pathlib.Path(cand)
    if fiji_dir:
        return pathlib.Path(fiji_dir) / "jars"
    if (DEFAULT_FIJI_DIR / "jars").is_dir():
        return DEFAULT_FIJI_DIR / "jars"
    raise ConformanceEnvError(
        "no jars: pass --jars-dir (or set IJ_CONFORMANCE_JARS_DIR), --fiji-dir, "
        "or fetch them with --fetch-jars DIR"
    )


def core_jars(jars_dir: pathlib.Path) -> list[pathlib.Path]:
    """The three pinned jars in ``jars_dir``, ij first, each SHA-256 checked."""
    out = []
    for name, (want, _url) in PINNED_JARS.items():
        p = pathlib.Path(jars_dir) / name
        if not p.is_file():
            raise ConformanceEnvError(f"missing pinned jar {p} (fetch with --fetch-jars DIR)")
        got = sha256_file(p)
        if got != want:
            raise ConformanceEnvError(f"{p}: sha256 {got} differs from the pin {want}")
        out.append(p)
    return out


def _bundled_jjs(fiji_dir: pathlib.Path) -> pathlib.Path | None:
    for pat in ("java/*/*/jre/bin/jjs*", "java/*/*/bin/jjs*", "java/*/jre/bin/jjs*"):
        for p in sorted(fiji_dir.glob(pat)):
            if p.is_file() and p.stem == "jjs":
                return p
    return None


def resolve_jjs(jjs: str | None = None, fiji_dir: str | None = None) -> pathlib.Path:
    """``--jjs`` -> ``IJ_CONFORMANCE_JJS`` -> PATH -> ``$JAVA_HOME/bin`` -> DEFAULT_JJS -> bundled."""
    for cand in (jjs, os.environ.get("IJ_CONFORMANCE_JJS")):
        if cand:
            p = pathlib.Path(cand)
            if not p.is_file():
                raise ConformanceEnvError(f"Nashorn binary {p} does not exist")
            return p
    found = shutil.which("jjs")
    if found:
        return pathlib.Path(found)
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        for name in ("jjs", "jjs.exe"):
            p = pathlib.Path(java_home) / "bin" / name
            if p.is_file():
                return p
    if pathlib.Path(DEFAULT_JJS).is_file():
        return pathlib.Path(DEFAULT_JJS)
    for root in ([pathlib.Path(fiji_dir)] if fiji_dir else []) + [DEFAULT_FIJI_DIR]:
        if root.is_dir():
            p = _bundled_jjs(root)
            if p is not None:
                return p
    raise ConformanceEnvError(
        "no Nashorn (jjs) found: pass --jjs, set IJ_CONFORMANCE_JJS, or put a Java 8 JDK on PATH"
    )


# ===================================================================== shim jar

def _fold_manifest(name: str, value: str) -> bytes:
    """One manifest attribute folded to <=72 bytes per physical line (JAR spec), CRLF-ended."""
    b = f"{name}: {value}".encode()
    lines = [b[:72]]
    i = 72
    while i < len(b):
        lines.append(b" " + b[i:i + 71])
        i += 71
    return b"".join(line + b"\r\n" for line in lines)


def make_shim(jars: Iterable[pathlib.Path | str], path: pathlib.Path) -> pathlib.Path:
    """A one-entry jar at ``path`` whose manifest ``Class-Path`` names every jar as a ``file:`` URL.

    The only way to give Nashorn's single-path ``-cp`` more than one jar. ``as_uri`` percent-
    encodes anything outside ASCII, so folding by bytes never splits a character.
    """
    urls = " ".join(pathlib.Path(j).resolve().as_uri() for j in jars)
    manifest = b"Manifest-Version: 1.0\r\n" + _fold_manifest("Class-Path", urls) + b"\r\n"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
    return path


_CONFIG_LINE = re.compile(r'^\s*([^,#][^,]*),\s*"([^"]+)"\s*,\s*(.+?)\s*$')


def fiji_plugin_jars(fiji_dir: pathlib.Path, core: list[pathlib.Path]) -> list[pathlib.Path]:
    """Every jar of a Fiji install that could add an IJ1 command, the core jars first so they win."""
    core_names = {p.name for p in core}
    extra = sorted(p for p in (fiji_dir / "plugins").rglob("*.jar"))
    libs = sorted(p for p in (fiji_dir / "jars").rglob("*.jar") if p.name not in core_names)
    return list(core) + extra + libs


def scan_plugins_config(jars: Iterable[pathlib.Path]) -> dict[str, str]:
    """Label -> ``class("arg")`` for every ``plugins.config`` entry in ``jars``."""
    out: dict[str, str] = {}
    for j in jars:
        try:
            with zipfile.ZipFile(j) as z:
                if "plugins.config" not in z.namelist():
                    continue
                text = z.read("plugins.config").decode("utf-8", "replace")
        except Exception:
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = _CONFIG_LINE.match(line)
            if m:
                label, cls = m.group(2).strip(), m.group(3).strip()
                if label and cls and label not in out:
                    out[label] = cls
    return out


class Engine:
    """Where and how the reference IJ1 runs: Nashorn, the shim jar, the fake home."""

    def __init__(self, jjs: pathlib.Path, shim: pathlib.Path, fake_home: pathlib.Path,
                 extra_commands: dict[str, str] | None = None, n_jars: int = 3,
                 timeout_s: int = PER_MACRO_TIMEOUT_S) -> None:
        self.jjs = jjs
        self.shim = shim
        self.fake_home = fake_home
        self.extra_commands = dict(extra_commands or {})
        self.n_jars = n_jars
        self.timeout_s = timeout_s


@contextlib.contextmanager
def open_engine(*, jjs: str | None = None, jars_dir: str | None = None, fiji_dir: str | None = None,
                core_only: bool = False, fake_home: str | None = None) -> Iterator[Engine]:
    """Resolve the environment and build the shim inside a temp dir that is removed afterwards."""
    exe = resolve_jjs(jjs, fiji_dir)
    core = core_jars(resolve_jars_dir(jars_dir, fiji_dir))
    fiji_root = pathlib.Path(fiji_dir) if fiji_dir else (DEFAULT_FIJI_DIR if DEFAULT_FIJI_DIR.is_dir() else None)
    with tempfile.TemporaryDirectory(prefix="ij_conformance_") as td:
        tdp = pathlib.Path(td)
        home = pathlib.Path(fake_home) if fake_home else tdp / "fakehome"
        home.mkdir(parents=True, exist_ok=True)
        jars, extra = list(core), {}
        if not core_only and fiji_root is not None and (fiji_root / "jars").is_dir():
            jars = fiji_plugin_jars(fiji_root, core)
            extra = scan_plugins_config(jars)
        shim = make_shim(jars, tdp / "_shim.jar")
        print(f"[setup] jjs={exe} jars={len(jars)} plugins.config labels={len(extra)} "
              f"{'core-only' if len(jars) == 3 else 'fiji'}")
        yield Engine(exe, shim, home, extra, n_jars=len(jars))


# ===================================================================== jjs invocation

def _as_text(x) -> str:
    if x is None:
        return ""
    if isinstance(x, bytes):
        return x.decode("utf-8", "replace")
    return x


def run_jjs(job: dict, engine: Engine, timeout_s: int | None = None) -> dict:
    """One driver JVM for one job; returns the parsed markers, body lines and error evidence."""
    timeout_s = timeout_s or engine.timeout_s
    with tempfile.TemporaryDirectory(prefix="ij_conformance_job_") as td:
        jd = pathlib.Path(td)
        (jd / "driver.js").write_text(_DRIVER_JS, encoding="utf-8")
        (jd / "job.json").write_text(json.dumps(job), encoding="utf-8")
        cmd = [
            str(engine.jjs),
            "-J-Djava.awt.headless=true",
            "-J-Dfile.encoding=UTF-8",
            f"-J-Duser.home={engine.fake_home}",
            "-J-Xmx1g",
            "-cp", str(engine.shim),
            str(jd / "driver.js"),
            "--", str(jd / "job.json"),
        ]
        try:
            # ImageJ prints Windows-1252 bytes (the micron sign is 0xb5) on calibrated
            # macros; a strict decode raises inside subprocess's reader thread.
            # cwd=jd: the JVM's relative paths land in the job's temp dir, never the checkout.
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout_s, cwd=jd)
            out, err, rc = p.stdout or "", p.stderr or "", p.returncode
        except subprocess.TimeoutExpired as exc:
            out, err, rc = _as_text(exc.stdout), _as_text(exc.stderr), -9
            out += "\n===JOB_END MS=0 ERR=PROCESS_TIMEOUT===\n"
    return parse_driver_output(out, err, rc, dump_commands=bool(job.get("dump_commands")))


def parse_driver_output(out: str, err: str, rc: int | None, *, dump_commands: bool = False) -> dict:
    patch_note, job_ms, job_err = "", None, ""
    diag: dict = {}
    body: list[str] = []
    window: list[str] = []  # body lines between ===PATCH and ===JOB_DIAG, the only metric source
    markers = []
    marker_errors = []
    for line in out.splitlines():
        # Table.create("Results") calls showRowNumbers(false) (ResultsTable.java:888-890).
        # HeadlessToolkit.beep writes BEL without a newline before the next metric or marker.
        line = line.lstrip("\x07")
        s = line.strip()
        if s.startswith("METRIC"):
            if "PATCH" not in markers or "JOB_DIAG" in markers:
                where = "before ===PATCH===" if "PATCH" not in markers else "after ===JOB_DIAG==="
                marker_errors.append(f"METRIC {where}: {s[:120]}")
            else:
                window.append(line)
            body.append(line)
            continue
        m = re.match(r"^===PATCH (.*)===$", s)
        if m:
            markers.append("PATCH")
            patch_note = m.group(1)
            continue
        m = re.match(r"^===JOB_DIAG (.*)===$", s)
        if m:
            markers.append("JOB_DIAG")
            try:
                diag = json.loads(m.group(1))
                if not isinstance(diag, dict):
                    raise ValueError("expected a JSON object")
            except (ValueError, RecursionError) as exc:
                marker_errors.append(f"malformed ===JOB_DIAG===: {exc}")
                diag = {}
            continue
        m = re.match(r"^===JOB_END MS=([0-9]+(?:\.[0-9]+)?) ERR=(.*)===$", s)
        if m:
            markers.append("JOB_END")
            job_ms, job_err = float(m.group(1)), m.group(2).strip()
            if not math.isfinite(job_ms):
                job_ms = None
            continue
        if s.startswith(("===PATCH", "===JOB_DIAG", "===JOB_END")):
            marker_errors.append(f"malformed driver marker: {s[:120]}")
        body.append(line)
    expected = ["PATCH"] if dump_commands else ["PATCH", "JOB_DIAG", "JOB_END"]
    if markers != expected:
        marker_errors.append(f"expected driver markers {expected}, got {markers}")
    r = {
        "rc": rc, "patch": patch_note, "ms": job_ms, "err": job_err,
        "stdout_lines": body, "stderr": err.strip()[:4000],
        "marker_errors": marker_errors, "dump_commands": dump_commands,
        "diag": diag,
        "ij_error_message": diag.get("ij_error_message"),
        "ij_log": diag.get("ij_log"),
        "interp_was_error": diag.get("interp_was_error"),
        "interp_error_message": diag.get("interp_error_message"),
    }
    r["error_reasons"] = _driver_errors(r) if dump_commands else ij1_error_reasons(r)
    if r["error_reasons"] and not r["err"]:
        # Loud and fatal: a clean exit with any IJ1-side error evidence is an error.
        r["err"] = "IJ1_ERROR: " + " | ".join(r["error_reasons"])[:600]
    r["metrics"], r["metric_issues"] = merge_ij1_metrics(window, r["ij_log"])
    return r


def merge_ij1_metrics(stdout_lines: list[str], ij_log) -> tuple[dict, list[str]]:
    """IJ1's metrics from both raw streams, and every reason they cannot be trusted.

    ``print`` reaches stdout and the Log window alike; a key either stream carries is a
    measurement. An identical repeat is one measurement, a disagreement is no measurement,
    and a malformed ``METRIC`` line in the log fails as it would on stdout.
    """
    log_lines = str(ij_log).splitlines() if isinstance(ij_log, str) else []
    issues = [f"IJ1 log: {v}" for v in validate_metric_lines(log_lines)]
    out_m, log_m = parse_metrics(stdout_lines), parse_metrics(log_lines)
    for k in sorted(set(out_m) & set(log_m)):
        if out_m[k] != log_m[k]:
            issues.append(f"IJ1 stdout vs log conflict: {k} stdout={out_m[k]!r} log={log_m[k]!r}")
    return {**log_m, **out_m}, issues


#: Lines IJ1 / the patcher print that are not errors.
_BENIGN_LINE = re.compile(r"^(NOTICE: Please restart ImageJ|===MENUS |METRIC |\s*$)")
#: IJ1 error text: Interpreter.error ("Macro Error: ..."), IJ.error's message, stack traces.
_IJ1_ERR_TEXT = re.compile(
    r"Macro Error|Unrecognized command|not a valid command|No window with|No results found|"
    r"out of range|could not be found|not found|Cannot instantiate headless dialog|"
    r"File is not in a supported format|Unsupported format|Exception\b|\bError:|^\s+at [\w.$]+\(",
    re.I,
)


def _driver_errors(r: dict) -> list[str]:
    """Infrastructure failures cannot serve as evidence of a macro abort."""
    reasons = list(r.get("marker_errors", []))
    if r.get("rc") != 0:
        reasons.append(f"JVM exit code {r.get('rc')}")
    patch = r.get("patch") or ""
    if not patch:
        reasons.append("no ===PATCH=== marker")
    elif not re.match(r"preinit-ok hgd=\S+", patch) or "FAILED" in patch:
        reasons.append(f"patch={patch!r}")
    if r.get("dump_commands"):
        return reasons
    if r.get("ms") is None:
        reasons.append("no valid ===JOB_END=== marker")
    diag = r.get("diag") or {}
    if not diag:
        reasons.append("no ===JOB_DIAG=== marker")
    elif (not isinstance(diag.get("interp_was_error"), bool)
          or not isinstance(diag.get("exception"), str)
          or any(k not in diag or not isinstance(diag[k], (str, type(None)))
                 for k in ("ij_error_message", "ij_log", "interp_error_message"))
          or any(str(v).startswith("DIAG-FAILED") for v in diag.values())):
        reasons.append("invalid ===JOB_DIAG=== error fields")
    return reasons


def ij1_error_reasons(r: dict) -> list[str]:
    """Every piece of IJ1-side error evidence in one driver result. Empty = clean run."""
    reasons = _driver_errors(r)
    diag = r.get("diag") or {}
    if r.get("ij_error_message"):
        reasons.append(f"IJ.getErrorMessage()={r['ij_error_message']!r}")
    if r.get("interp_was_error") or r.get("interp_error_message"):
        reasons.append(f"Interpreter.wasError() msg={r.get('interp_error_message')!r}")
    if diag.get("exception"):
        reasons.append(f"exception={diag['exception']!r}")
    log_lines = str(r.get("ij_log") or "").splitlines()
    for src, lines in (("stdout", r.get("stdout_lines") or []), ("log", log_lines),
                       ("stderr", (r.get("stderr") or "").splitlines())):
        for ln in lines:
            if _BENIGN_LINE.match(ln):
                continue
            if _IJ1_ERR_TEXT.search(ln):
                reasons.append(f"{src}: {ln.strip()[:200]}")
                break  # first hit per stream is enough evidence
    return reasons


# ===================================================================== corpus & static scan

def load_specs() -> list:
    import benchmarks.macro_corpus as mc
    return list(mc.MACROS)


_RUN_RE = re.compile(r'\brun\(\s*"([^"]+)"')
#: The Fijera-extension escape hatch: a macro handing control to a Python script. Real
#: ImageJ cannot run it, so the spec is not arbitrable by IJ1 at all.
PYMACRO_RE = re.compile(r'\brunMacro\s*\([^)]*\.py["\']')
_ANY_PY_RE = re.compile(r'\.py["\']')
_PYFIJI_RE = re.compile(r"pyfiji", re.I)


def is_fijera_ext(ijm: str) -> bool:
    return bool(PYMACRO_RE.search(ijm))


def scan_corpus(specs=None, core_cmds: set[str] | None = None,
                fiji_cmds: set[str] | None = None) -> dict:
    """Static census: Fijera-extension specs, ``run()`` commands, and (given a command set)
    which specs are pure IJ1. Offline; ``pure_ij1_*`` is ``None`` without a command set."""
    specs = load_specs() if specs is None else list(specs)
    rows = []
    for s in specs:
        cmds = sorted(set(_RUN_RE.findall(s.ijm)))
        ext = is_fijera_ext(s.ijm)
        row = {
            "id": s.id, "category": s.category, "fiji_compatible": s.fiji_compatible,
            "commands": cmds,
            "not_arbitrable_fijera_ext": ext,
            "mentions_dot_py": bool(_ANY_PY_RE.search(s.ijm)),
            "mentions_pyfiji_in_ijm": bool(_PYFIJI_RE.search(s.ijm)),
            "uses_roi_manager": "roiManager(" in s.ijm,
            "uses_analyze_particles": "Analyze Particles" in s.ijm,
        }
        for key, known in (("core", core_cmds), ("fiji", fiji_cmds)):
            if known is None:
                row[f"missing_from_{key}"] = None
                row[f"pure_ij1_{key}"] = None
            else:
                # ij1 looks a label up after trimming (`run("AVI... ", ...)`).
                missing = [c for c in cmds if c.strip() not in known]
                row[f"missing_from_{key}"] = missing
                row[f"pure_ij1_{key}"] = not missing and not ext
        rows.append(row)
    n_ext = sum(r["not_arbitrable_fijera_ext"] for r in rows)

    def _count(key):
        vals = [r[key] for r in rows]
        return None if any(v is None for v in vals) else sum(vals)

    return {
        "n": len(rows),
        "n_fijera_ext": n_ext,
        "fijera_ext_ids": [r["id"] for r in rows if r["not_arbitrable_fijera_ext"]],
        "dot_py_but_not_runmacro_ids": [r["id"] for r in rows
                                        if r["mentions_dot_py"] and not r["not_arbitrable_fijera_ext"]],
        "arbitrable_ceiling": len(rows) - n_ext,
        "pure_ij1_core": _count("pure_ij1_core"),
        "pure_ij1_fiji": _count("pure_ij1_fiji"),
        "uses_roi_manager": sum(r["uses_roi_manager"] for r in rows),
        "uses_analyze_particles": sum(r["uses_analyze_particles"] for r in rows),
        "rows": rows,
    }


def dump_commands(engine: Engine) -> set[str]:
    r = run_jjs({"patch": True, "dump_commands": True, "extra_commands": engine.extra_commands,
                 "ijm_path": "", "timeout_ms": 1000}, engine, timeout_s=300)
    if r["err"]:
        raise ConformanceEnvError(r["err"])
    return {ln[7:].strip() for ln in r["stdout_lines"] if ln.startswith("===CMD ")}


# ===================================================================== differential run

def run_fijera(spec):
    from pyfiji.bench_core import isolated_pyfiji_runtime, run_single_macro
    with isolated_pyfiji_runtime():
        return run_single_macro(spec, measure_memory=False)


def run_ij1_source(ijm_text: str, wd: pathlib.Path, engine: Engine, name: str = "job",
                   **job_opts) -> dict:
    """Run IJM text (``{WORKDIR}`` -> ``wd``) through the hardened driver."""
    ijm = wd / f"{name}.ijm"
    ijm.write_text(ijm_text.replace("{WORKDIR}", str(wd).replace("\\", "/")), encoding="utf-8")
    job = {"patch": True, "dump_commands": False, "extra_commands": engine.extra_commands,
           "ijm_path": str(ijm), "timeout_ms": DRIVER_TIMEOUT_MS}
    job.update(job_opts)
    return run_jjs(job, engine)


def run_ij1(spec, engine: Engine) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"ij_conformance_{spec.id[:24]}_") as td:
        wd = pathlib.Path(td)
        spec.setup(wd)
        return run_ij1_source(spec.ijm, wd, engine, name="spec")


def skipped_ij1_result(reason: str) -> dict:
    """The IJ1 side of a spec no JVM was launched for."""
    return {"rc": None, "patch": "", "ms": None, "err": "", "skipped": reason,
            "stdout_lines": [], "stderr": "", "metrics": {}, "error_reasons": [], "diag": {}}


_AWT_PAT = re.compile(
    r"HeadlessException|java\.awt\.|Cannot instantiate headless dialog|"
    r"GraphicsEnvironment|HeadlessGenericDialog|PlugInFrame|javax\.swing",
    re.I,
)
_ABSENT_PAT = re.compile(
    r"Unrecognized command|not a valid command|Unrecognized macro|unrecognized function|"
    r"ClassNotFoundException|NoClassDefFoundError|Plugin not found|could not be found",
    re.I,
)
_FIJI_EXT_TRACE_PAT = re.compile(r"\bloci\.plugins\.")
#: Fijera-only non-Python macro extensions (nested local/global #include, custom .mb4 extra reader)
#: on specs explicitly marked ``fiji_compatible=False``.
_FIJERA_EXT_ERR_PAT = re.compile(
    r"Include file not found:|"
    r"Unsupported format or file not found:[\s\S]{0,400}\.mb4\b",
    re.I,
)


def compare(spec, py_r, ij_r: dict, keep_log: bool = False) -> dict:
    """Agreement requires identical, nonempty key sets and valid output on both sides.

    Nonfinite numbers always diverge, even two NaNs or infinities of the same sign.
    Neither tolerance establishes agreement for a nonfinite measurement.
    """
    py_m, ij_m = dict(py_r.metrics), dict(ij_r.get("metrics") or {})
    shared = sorted(set(py_m) & set(ij_m))
    # parse_metrics keeps only the last value for a repeated key.
    metric_errors = [
        f"{side}: {issue}"
        for side, lines in (("PyFiji", py_r.logs), ("IJ1", ij_r.get("stdout_lines") or []))
        for issue in validate_metric_lines(lines)
    ]
    # The IJ1 Log window's METRIC lines, already merged into ij_m by parse_driver_output.
    metric_errors += list(ij_r.get("metric_issues") or [])
    if not py_m or py_m.keys() != ij_m.keys():
        metric_errors.append(f"expected equal nonempty metric keys (py={sorted(py_m)}, ij1={sorted(ij_m)})")
    diffs_abs, diffs_rel, detail, nonfinite = [], [], [], []
    for k in shared:
        pv, iv = py_m[k], ij_m[k]
        try:
            pf, ivf = float(pv), float(iv)
        except ValueError:
            if pv != iv:
                diffs_abs.append(k)
                diffs_rel.append(k)
                detail.append(f"{k}: py={pv!r} ij1={iv!r}")
            continue
        if not (math.isfinite(pf) and math.isfinite(ivf)):
            diffs_abs.append(k)
            diffs_rel.append(k)
            detail.append(f"{k}: nonfinite metric py={pv!r} ij1={iv!r}")
            nonfinite.append(f"nonfinite metric {k}: py={pv!r} ij1={iv!r}")
            continue
        d = abs(pf - ivf)
        if d > ABS_TOL:
            diffs_abs.append(k)
            scale = max(abs(pf), abs(ivf), 1e-12)
            if d / scale > REL_TOL:
                diffs_rel.append(k)
            detail.append(f"{k}: py={pf:.6g} ij1={ivf:.6g} (abs={d:.6g}, rel={d / scale:.4%})")

    err = ij_r.get("err") or ""
    blob = " ".join([err, ij_r.get("stderr") or "", " | ".join(ij_r.get("error_reasons") or [])])
    if is_fijera_ext(spec.ijm):
        # Static, and first: whatever IJ1 would print, it would run a different program.
        cls = NOT_ARBITRABLE
        detail.append("runMacro(*.py) Fijera-extension escape; real ImageJ cannot arbitrate")
    elif _driver_errors(ij_r):
        cls = "OTHER_ERROR"
    elif err or ij_r.get("error_reasons"):
        stdout_blob = "\n".join(
            ln for ln in (ij_r.get("stdout_lines") or []) if not _BENIGN_LINE.match(ln)
        )
        if _AWT_PAT.search(blob):
            cls = "HEADLESS_STILL_BLOCKED"
        elif _ABSENT_PAT.search(blob) or (
            not spec.fiji_compatible
            and (
                _FIJI_EXT_TRACE_PAT.search(f"{blob}\n{stdout_blob}")
                or _FIJERA_EXT_ERR_PAT.search(f"{blob}\n{stdout_blob}")
            )
        ):
            cls = "LAYER_B_OR_FIJI_EXT"
        else:
            cls = "OTHER_ERROR"
    elif metric_errors:
        cls = "DIVERGENCE_BUG"
        detail[:0] = metric_errors
    elif not diffs_abs:
        cls = "MATCH_EXACT"
    elif not diffs_rel:
        cls = "MATCH_CLOSE"
    else:
        cls = "DIVERGENCE_BUG"

    # A clean IJ1 run that disagrees only because Fijera itself errored is not a
    # differential finding about ImageJ.
    if cls in ("MATCH_EXACT", "MATCH_CLOSE", "DIVERGENCE_BUG") and py_r.errors:
        cls = "OTHER_ERROR"
        detail.append(f"PyFiji side errored: {py_r.errors[0][:160]}")

    # Only a clean run on both sides whose measurements are complete, well-formed and
    # finite is evidence; a DIVERGENCE_BUG without it is a failure the rate cannot count.
    evidence_issues = metric_errors + nonfinite
    if cls not in GRADED_KINDS:
        evidence_issues.insert(0, f"no comparable run: {cls}")

    row = {
        "id": spec.id, "category": spec.category, "title": spec.title,
        "fiji_compatible": spec.fiji_compatible,
        "not_arbitrable_fijera_ext": is_fijera_ext(spec.ijm),
        "classification": cls,
        "ij1_err": err, "ij1_ms": ij_r.get("ms"), "ij1_rc": ij_r.get("rc"),
        "ij1_skipped": ij_r.get("skipped") or "",
        "ij1_patch": (ij_r.get("patch") or "")[:512],
        "ij1_error_message": ij_r.get("ij_error_message"),
        "ij1_interp_was_error": ij_r.get("interp_was_error"),
        "ij1_interp_error_message": ij_r.get("interp_error_message"),
        "ij1_error_reasons": ij_r.get("error_reasons") or [],
        "ij1_stderr_head": (ij_r.get("stderr") or "")[:400],
        "pyfiji_ms": py_r.wall_ms, "pyfiji_errors": list(py_r.errors[:2]),
        "n_shared_metrics": len(shared),
        "py_only_metrics": sorted(set(py_m) - set(ij_m)),
        "ij1_only_metrics": sorted(set(ij_m) - set(py_m)),
        "n_diff_abs": len(diffs_abs), "n_diff_rel": len(diffs_rel),
        "diff_detail": detail[:12],
        "py_metrics": py_m, "ij1_metrics": ij_m,
        "evidence_valid": not evidence_issues,
        "evidence_issues": evidence_issues[:20],
    }
    if keep_log:
        row["ij1_stdout_lines"] = ij_r.get("stdout_lines") or []
        row["ij1_log"] = ij_r.get("ij_log")
    return row


def run_specs(specs, engine: Engine, workers: int = 4, keep_log: bool = False,
              force_run_ext: bool = False) -> list[dict]:
    """IJ1 JVMs run in a thread pool over isolated temp dirs; Fijera runs sequentially in
    the main thread meanwhile, since its runtime is process-global. Fijera-extension specs
    launch no JVM unless ``force_run_ext``."""
    from concurrent.futures import ThreadPoolExecutor
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = {s.id: pool.submit(run_ij1, s, engine) for s in specs
                if force_run_ext or not is_fijera_ext(s.ijm)}
        py = {s.id: run_fijera(s) for s in specs}
        for s in specs:
            if s.id not in futs:
                ij_r = skipped_ij1_result("NOT_ARBITRABLE_FIJERA_EXT: no JVM launched")
            else:
                try:
                    ij_r = futs[s.id].result()
                except Exception as exc:  # a driver crash is an error row, never a skip
                    ij_r = {"rc": None, "patch": "", "ms": None, "err": f"DRIVER_CRASH {exc!r}",
                            "stdout_lines": [], "stderr": "", "metrics": {}, "error_reasons": []}
            row = compare(s, py[s.id], ij_r, keep_log=keep_log)
            rows.append(row)
            print(f"  {s.id:52s} {row['classification']:26s} shared={row['n_shared_metrics']:2d} "
                  f"diff={row['n_diff_abs']:2d} {(row['ij1_err'] or row['ij1_skipped'])[:90]}")
    return rows


# ===================================================================== canaries

#: Pinned IJ1 1.54p reports these via IJ.error or Interpreter.abort. Macro_Runner
#: tries to display a dialog when asked to run the Python file in headless mode.
_CANARY_ERRORS = {
    "canary_select_window": 'No window with the title "no_such_window" found.',
    "canary_unknown_cmd": 'Unrecognized command: "No Such Command"',
    "canary_runmacro_py": "Cannot instantiate headless dialog except in macro mode",
}

#: (name, macro, metric that must NOT appear if IJ1 aborts, must_error)
CANARIES = (
    ("canary_select_window", 'selectWindow("no_such_window");\nprint("METRIC ok=1");\n', "ok", True),
    ("canary_unknown_cmd", 'run("No Such Command");\nprint("METRIC ok=1");\n', "ok", True),
    ("canary_runmacro_py", 'runMacro("{WORKDIR}/x.py");\nprint("METRIC ok=1");\n', "ok", True),
    ("probe_open_missing", 'open("{WORKDIR}/does_not_exist_12345.tif");\nprint("METRIC after_open=1");\n',
     "after_open", False),
    ("probe_unknown_cmd_msg", 'run("Definitely Unknown Command XYZ");\nprint("METRIC after_run=1");\n',
     "after_run", False),
)


def run_canaries(engine: Engine, **job_opts) -> tuple[list[dict], bool]:
    """The three fatal canaries must each produce IJ1-side error evidence; the probes are recorded."""
    rows, ok = [], True
    for name, macro, metric, must_error in CANARIES:
        with tempfile.TemporaryDirectory(prefix=f"ij_conformance_{name}_") as td:
            wd = pathlib.Path(td)
            (wd / "x.py").write_text("import pyfiji.api\n", encoding="utf-8")
            try:
                r = run_ij1_source(macro, wd, engine, name=name, **job_opts)
            except OSError as exc:
                r = parse_driver_output("", str(exc), None)
                r["err"] = f"DRIVER_CRASH {exc!r}"
        is_err = bool(r["err"])
        log_lines = str(r.get("ij_log") or "").splitlines()
        aborted = metric not in r["metrics"] and metric not in parse_metrics(log_lines)
        # The driver either caught Macro.abort() or promoted reported IJ1 evidence
        # to IJ1_ERROR. A timeout or unrelated JVM exception is never a canary hit.
        passed = not must_error or (
            aborted and not _driver_errors(r)
            and r["err"].startswith(("IJ1_ERROR: ", "java.lang.RuntimeException: Macro canceled"))
            and r["diag"]["exception"] in ("", "java.lang.RuntimeException: Macro canceled")
            and _CANARY_ERRORS[name] in (r.get("ij_error_message"), r.get("interp_error_message"))
            and not validate_metric_lines(r["stdout_lines"] + log_lines)
        )
        row = {
            "name": name, "macro": macro, "must_error": must_error,
            "ij1_side_error": is_err,
            "aborted_before_metric": aborted,
            "err": r["err"], "ij_error_message": r.get("ij_error_message"),
            "interp_error_message": r.get("interp_error_message"),
            "error_reasons": r.get("error_reasons"), "metrics": r["metrics"],
            "patch": r["patch"], "rc": r["rc"], "ms": r["ms"],
            "pass": passed,
        }
        ok &= row["pass"]
        rows.append(row)
        print(f"[canary] {name:24s} err={'YES' if is_err else 'no ':3s} "
              f"aborted_before_metric={row['aborted_before_metric']!s:5s} "
              f"{'PASS' if row['pass'] else 'FAIL'}  "
              f"msg={r.get('ij_error_message') or r.get('interp_error_message')!r}")
    return rows, ok


# ===================================================================== contract report

def contract_outcome(row: dict) -> tuple[str, str]:
    """(contract ``outcome`` in ``OUTCOME_KINDS``, conformance-level label) for one row."""
    cls = row["classification"]
    if cls in MATCH_KINDS:
        return "pass", "pass"
    if cls == "DIVERGENCE_BUG":
        return "wrong", "wrong"
    if cls in _SKIPPED_KINDS:
        return "blocked", "skipped"
    err = row.get("ij1_err") or ""
    if "TIMEOUT" in err:
        return "error", "timeout"
    return "error", "error"


def row_evidence(row: dict) -> tuple[bool, list[str]]:
    """``(evidence_valid, evidence_issues)`` for one ``compare`` row.

    A row ``compare`` wrote carries its own verdict. A historical row, written before the
    fields existed, is re-derived conservatively from what it kept: a graded row with
    nonempty, equal-keyed, finite metrics is evidence unless the raw streams it kept
    under ``--keep-log`` (``ij1_stdout_lines``, ``ij1_log``) say otherwise.
    """
    if "evidence_valid" in row:
        return row["evidence_valid"] is True, list(row.get("evidence_issues") or [])
    cls = row.get("classification")
    if cls not in GRADED_KINDS:
        return False, [f"no comparable run: {cls}"]
    py_m, ij_m = dict(row.get("py_metrics") or {}), dict(row.get("ij1_metrics") or {})
    issues = []
    if not py_m or py_m.keys() != ij_m.keys():
        issues.append(f"expected equal nonempty metric keys (py={sorted(py_m)}, ij1={sorted(ij_m)})")
    for side, m in (("py", py_m), ("ij1", ij_m)):
        for k, v in sorted(m.items()):
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(f):
                issues.append(f"nonfinite metric {k}: {side}={v!r}")
    if "ij1_stdout_lines" in row or "ij1_log" in row:
        lines = [str(x) for x in row.get("ij1_stdout_lines") or []]
        issues += [f"IJ1: {v}" for v in validate_metric_lines(lines)]
        issues += merge_ij1_metrics(lines, row.get("ij1_log"))[1]
    return not issues, issues


def template_hash(specs) -> str:
    """sha256 over the evaluated specs' ids and IJM sources, in id order."""
    h = hashlib.sha256()
    for s in sorted(specs, key=lambda s: s.id):
        h.update(s.id.encode("utf-8") + b"\0" + s.ijm.encode("utf-8") + b"\0")
    return "sha256:" + h.hexdigest()


def _fijera_version() -> str:
    try:
        from importlib.metadata import version
        return version("fijera")
    except Exception:
        import pyfiji
        return str(getattr(pyfiji, "__version__", "unknown"))


def _pct(k: int, n: int) -> float:
    return round(100.0 * k / n, 2) if n else 0.0


def build_contract_report(rows: list[dict], specs=None, *, release_date: str | None = None,
                          fijera_version: str | None = None, template_hash_value: str | None = None,
                          canaries: list[dict] | None = None) -> dict:
    """A contract v1.0 result report (``validate_result_report(report) == []``) from ``rows``.

    ``specs`` (the evaluated MacroSpecs) feed ``template_hash``; without them the hash is
    taken over the row ids alone, or ``template_hash_value`` is used as given.
    """
    counts = Counter(r["classification"] for r in rows)
    n = len(rows)
    evidence = [row_evidence(r) for r in rows]
    results = []
    for r, (ev_ok, ev_issues) in zip(rows, evidence, strict=True):
        outcome, label = contract_outcome(r)
        res = {
            "template_id": r["id"],
            "seed": 0,
            "outcome": outcome,
            "metrics": dict(r.get("py_metrics") or {}),
            "conformance_outcome": label,
            "classification": r["classification"],
            "ij1_metrics": dict(r.get("ij1_metrics") or {}),
            "diff_detail": list(r.get("diff_detail") or []),
            "ij1_err": r.get("ij1_err") or "",
            "ij1_ms": r.get("ij1_ms"),
            "pyfiji_ms": r.get("pyfiji_ms"),
            "detail": "; ".join(r.get("diff_detail") or []) or (r.get("ij1_err") or "")[:300],
            "evidence_valid": ev_ok,
            "evidence_issues": ev_issues,
        }
        if isinstance(r.get("pyfiji_ms"), (int, float)) and r["pyfiji_ms"] >= 0:
            res["wall_ms"] = float(r["pyfiji_ms"])
        results.append(res)

    if template_hash_value is None:
        if specs is not None:
            template_hash_value = template_hash(specs)
        else:
            h = hashlib.sha256("\n".join(sorted(r["id"] for r in rows)).encode("utf-8"))
            template_hash_value = "sha256:" + h.hexdigest()

    # The comparable population is the graded rows whose evidence is valid: a malformed,
    # partial, conflicting or nonfinite DIVERGENCE_BUG still fails, but is not a measured
    # disagreement between the engines and cannot move the rate.
    graded = [(r["classification"], ok) for r, (ok, _) in zip(rows, evidence, strict=True)
              if r["classification"] in GRADED_KINDS]
    n_verified = sum(ok for cls, ok in graded if cls in MATCH_KINDS)
    n_wrong = sum(ok for cls, ok in graded if cls == "DIVERGENCE_BUG")
    comparable = n_verified + n_wrong
    n_invalid = len(graded) - comparable
    n_ext = counts[NOT_ARBITRABLE]
    n_other = n - n_verified - n_ext
    report = {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "fijera_version": fijera_version or _fijera_version(),
        "template_hash": template_hash_value,
        "evidence_tier": EVIDENCE_TIER,
        "release_date": release_date or datetime.date.today().isoformat(),
        "reference_engine": REFERENCE_ENGINE,
        "n": n,
        "classification_counts": {k: counts[k] for k in CLASSIFICATIONS if counts[k]},
        "tiers_summary": {
            "imagej_verified": {"n": n_verified, "pct": _pct(n_verified, n)},
            "fijera_ext": {"n": n_ext, "pct": _pct(n_ext, n)},
            "blocked_or_other": {"n": n_other, "pct": _pct(n_other, n)},
        },
        "tiers": {
            "imagej-verified": {"n_rows": comparable, "pass": n_verified,
                                "pass_rate": round(n_verified / comparable, 4) if comparable else 0.0},
            "fijera-trusted": {"n_rows": n - comparable, "pass": 0, "pass_rate": 0.0},
        },
        "engine_disagreement_rate": round(n_wrong / comparable, 4) if comparable else 0.0,
        "evidence_validity": {
            "n_comparable": comparable,
            "n_agree": n_verified,
            "n_disagree": n_wrong,
            "n_graded_evidence_invalid": n_invalid,
            "n_rows_rederived": sum("evidence_valid" not in r for r in rows),
            "rule": ("comparable = MATCH_EXACT/MATCH_CLOSE/DIVERGENCE_BUG rows from clean runs "
                     "whose metrics are nonempty, equal-keyed, well-formed, finite and "
                     "consistent across IJ1 stdout and Log; engine_disagreement_rate = "
                     "n_disagree / n_comparable"),
        },
        "self_judging_disclosure": (
            f"Only the {comparable} of {n} rows where both engines produced comparable "
            f"measurements are arbitrated by unmodified ImageJ 1.54p (patched in-process by "
            f"ij1-patcher 1.2.6, headless); the other {n - comparable} are not graded here "
            f"and carry no ImageJ verdict, among them {n_invalid} rows that fail because their "
            f"measurements were empty, partial, malformed, conflicting or nonfinite, which "
            f"therefore stay out of the disagreement rate."
        ),
        "results": results,
    }
    if canaries is not None:
        report["canaries"] = [{k: c[k] for k in ("name", "must_error", "ij1_side_error",
                                                 "aborted_before_metric", "pass", "err")}
                              for c in canaries]
    return report


# ===================================================================== main

def _write_json(path: str, data: dict) -> None:
    p = pathlib.Path(path)
    if p.parent:
        p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")
    print(f"[out] wrote {p}")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--canaries", action="store_true",
                    help="3 fatal-error canaries + 2 probes; exit 1 unless all 3 error")
    ap.add_argument("--scan", action="store_true", help="static census of the 240 specs")
    ap.add_argument("--only", default="", help="comma-separated spec ids")
    ap.add_argument("--core-subset", action="store_true",
                    help=f"the {len(CORE_SUBSET)}-spec core-jar subset; exit 1 unless all MATCH_EXACT")
    ap.add_argument("--full", action="store_true", help="all 240 specs")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--keep-log", action="store_true", help="keep ij1_stdout_lines / ij1_log in rows")
    ap.add_argument("--out", default="", help="raw rows / scan JSON path")
    ap.add_argument("--contract-out", default="", help="contract v1.0 report JSON path")
    ap.add_argument("--core-only", action="store_true", help="only the 3 pinned jars on the classpath")
    ap.add_argument("--force-run-ext", action="store_true",
                    help="launch a JVM for NOT_ARBITRABLE_FIJERA_EXT specs too")
    ap.add_argument("--jjs", default=None, help="Nashorn binary")
    ap.add_argument("--jars-dir", default=None, help="directory holding the pinned jars")
    ap.add_argument("--fiji-dir", default=None, help="a Fiji install (jars, plugins, bundled JRE)")
    ap.add_argument("--fake-home", default=None, help="user.home for the JVM (default: a temp dir)")
    ap.add_argument("--fetch-jars", default=None, metavar="DIR",
                    help="download and SHA-256 verify the pinned jars into DIR")
    ap.add_argument("--release-date", default=None, help="contract release_date (default: today)")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rc = 0
    try:
        if args.fetch_jars:
            fetch_jars(args.fetch_jars)

        if args.scan:
            scan = scan_corpus()
            print(f"[scan] fijera-ext (runMacro *.py) {scan['n_fijera_ext']}/{scan['n']}; "
                  f"arbitrable ceiling {scan['arbitrable_ceiling']}; "
                  f"roiManager {scan['uses_roi_manager']}; "
                  f"Analyze Particles {scan['uses_analyze_particles']}")
            if args.out and not (args.only or args.full or args.core_subset):
                _write_json(args.out, scan)

        want_specs = bool(args.only or args.full or args.core_subset)
        if args.canaries or want_specs:
            with open_engine(jjs=args.jjs, jars_dir=args.jars_dir or args.fetch_jars,
                             fiji_dir=args.fiji_dir,
                             core_only=args.core_only, fake_home=args.fake_home) as engine:
                canaries = None
                if args.canaries:
                    canaries, ok = run_canaries(engine)
                    if not ok:
                        print("[canary] HARD FAIL: a fatal canary did not abort as expected")
                        rc = 1
                    else:
                        print(f"[canary] {sum(c['must_error'] for c in canaries)}/3 fatal canaries pass")
                if want_specs:
                    rc = max(rc, _run_spec_phase(args, engine, canaries))
                elif args.out:
                    _write_json(args.out, {"canaries": canaries})
    except ConformanceEnvError as exc:
        print(f"[env] {exc}", file=sys.stderr)
        return 2
    return rc


def _run_spec_phase(args, engine: Engine, canaries: list[dict] | None) -> int:
    specs = load_specs()
    by_id = {s.id: s for s in specs}
    if args.full:
        chosen = specs
    else:
        want = [x.strip() for x in args.only.split(",") if x.strip()]
        if args.core_subset:
            want += [w for w in CORE_SUBSET if w not in want]
        missing = [w for w in want if w not in by_id]
        if missing:
            print(f"[only] unknown spec ids: {missing}", file=sys.stderr)
            return 2
        chosen = [by_id[w] for w in want]
    rows = run_specs(chosen, engine, workers=args.workers, keep_log=args.keep_log,
                     force_run_ext=args.force_run_ext)
    counts = Counter(r["classification"] for r in rows)
    print(f"[specs] {len(rows)} specs: {dict(counts)}")
    rc = 0
    if args.core_subset:
        bad = [r["id"] for r in rows if r["id"] in CORE_SUBSET and r["classification"] != "MATCH_EXACT"]
        if bad:
            print(f"[core-subset] FAIL: not MATCH_EXACT: {bad}")
            rc = 1
        else:
            print(f"[core-subset] {len(CORE_SUBSET)}/{len(CORE_SUBSET)} MATCH_EXACT")
    if args.out:
        _write_json(args.out, {"n": len(rows), "classification_counts": dict(counts),
                               "canaries": canaries, "rows": rows})
    report = build_contract_report(rows, chosen, release_date=args.release_date, canaries=canaries)
    violations = validate_result_report(report)
    if violations:
        print(f"[contract] {len(violations)} violation(s): {violations[:5]}")
        rc = 1
    else:
        print("[contract] validate_result_report == []")
    if args.contract_out:
        _write_json(args.contract_out, report)
    return rc


def cli() -> int:
    """The command-line entry: ``main`` plus the display-free guarantee, checked after the run."""
    rc = main()
    assert_no_pyside6_imported()
    return rc


if __name__ == "__main__":
    raise SystemExit(cli())
