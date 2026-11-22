"""PyFiji workflow scoreboard -- the runner.

    .venv\\Scripts\\python.exe workflows\\run.py                     # every workflow
    .venv\\Scripts\\python.exe workflows\\run.py 3 7                 # some of them
    .venv\\Scripts\\python.exe workflows\\run.py --out-dir DIR 8 10  # write into DIR
    .venv\\Scripts\\python.exe workflows\\run.py --out-dir DIR --report

Each workflow runs in its own subprocess (`--worker N`), which writes one JSON line per
step to `<out-dir>/tmp/wN/steps.jsonl`; the parent merges them into
`<out-dir>/scoreboard.json` and `<out-dir>/scoreboard.md`. When `--out-dir` is omitted,
output goes to a fresh temporary directory so the repository stays clean. See README.md
for grading.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
_VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
PY = _VENV_PY if _VENV_PY.exists() else pathlib.Path(sys.executable)

OUTCOMES = ["pass", "wrong", "refused", "absent", "error", "timeout",
            "options-unverified", "needs-network", "ungraded", "blocked"]


def _import_defs():
    root_str = str(ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    from workflows import defs
    return defs


# ===================================================================== worker side
KEYS_SEEN: set = set()
MACRO_ERRORS: list = []


class _HeadlessTextWindow:
    """Minimal headless TextWindow satisfying ij1's TextWindow / WindowManager protocol."""

    def __init__(self, title, headings, lines, width, height):
        from pyfiji.ij1 import text_window
        from pyfiji.ij1.text_panel import TextPanel
        from pyfiji.ij1.window_manager import WindowManager

        title2, is_results_table = text_window.is_results_title(title)
        self.text_panel = TextPanel(title)
        self.text_panel.set_column_headings(headings)
        if lines is not None:
            self.text_panel.append_list(lines)
        self.text_panel.parent = self
        self.title = title2
        if title2 != title:
            self.text_panel.set_title(title2)
        self.is_results_table = is_results_table
        WindowManager.add_window(self)
        WindowManager.set_window(self)

    def get_title(self):
        return self.title

    def set_title(self, title):
        self.title = title

    def get_text_panel(self):
        return self.text_panel

    def get_results_table(self):
        return (self.text_panel.get_results_table()
                if self.text_panel is not None else None)

    def append(self, text):
        self.text_panel.append(text)

    def set_column_headings(self, headings):
        self.text_panel.set_column_headings(headings)

    def update_display(self):
        pass

    def scroll_to_top(self):
        pass

    def sync_selection_from_model(self):
        pass

    def to_front(self):
        pass

    def close(self, show_dialog=True):
        from pyfiji.ij1 import analyzer, event_listener, text_window
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        title = self.get_title()
        if title == text_window.RESULTS_TITLE:
            if show_dialog and not analyzer.reset_counter():
                return
            IJ.set_text_panel(None)
        elif title == text_window.LOG_TITLE:
            IJ.notify_event_listeners(event_listener.LOG_WINDOW_CLOSED)
        elif title == text_window.DEBUG_TITLE:
            pass
        elif self.text_panel is not None and self.text_panel.rt is not None:
            self.text_panel.rt.reset()
        WindowManager.remove_window(self)
        self.text_panel.flush()


class _HeadlessEditor:
    """Pure-Python Editor double for workflow scoring without Qt."""

    def __init__(self, rows, columns, font_size, options):
        self.rows = rows
        self.columns = columns
        self.font_size = font_size
        self.options = options
        self.title = ""
        self.path = ""
        self._text = ""

    def open(self, directory, name):
        from pyfiji.ij1.window_manager import WindowManager

        self.path = directory + name
        self.title = name
        try:
            self._text = pathlib.Path(self.path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            self._text = ""
        WindowManager.add_window(self)
        WindowManager.set_window(self)

    def create(self, name, text):
        from pyfiji.ij1.window_manager import WindowManager

        self.title = name
        self._text = text or ""
        WindowManager.add_window(self)
        WindowManager.set_window(self)

    def get_title(self):
        return self.title

    def get_text(self):
        return self._text

    def to_front(self):
        pass

    def close(self):
        from pyfiji.ij1.window_manager import WindowManager

        WindowManager.remove_window(self)


def install_hooks():
    """Record every option key a dialog looks up, and every macro error message."""
    from pyfiji import ext
    from pyfiji.ij1 import editor, macro, generic_dialog
    from pyfiji.ij1 import image_plus, interpreter, text_window

    ext.install(None)

    text_window.show_listener = lambda title, headings, lines, width, height: (
        _HeadlessTextWindow(title, headings, lines, width, height)
    )

    def _open_file_window(path, width, height):
        p = pathlib.Path(path)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        return _HeadlessTextWindow(p.name, "", text_window.read_lines(text), width, height)

    text_window.file_show_listener = _open_file_window
    editor.show_listener = lambda rows, columns, font_size, options: (
        _HeadlessEditor(rows, columns, font_size, options)
    )

    def _show_image(imp):
        from pyfiji.ij1.image_canvas import ImageCanvas
        from pyfiji.ij1.image_window import ImageWindow
        from pyfiji.ij1.window_manager import WindowManager

        win = ImageWindow(imp)
        win.canvas = ImageCanvas(imp, win)
        imp.win = win
        WindowManager.set_current_image(imp)
        return win

    image_plus.show_listener = _show_image

    orig_get = macro.get_value

    def get_value(options, key, default_value):
        try:
            KEYS_SEEN.add(macro.trim_key(key))
        except Exception:
            KEYS_SEEN.add(str(key).split(" ")[0].lower())
        return orig_get(options, key, default_value)
    macro.get_value = get_value

    orig_match = generic_dialog.is_match

    def is_match(s1, s2):
        KEYS_SEEN.add(s2.strip().lower())
        return orig_match(s1, s2)
    generic_dialog.is_match = is_match

    orig_finish = interpreter.Interpreter.finish_up

    def finish_up(self):
        defs = _import_defs()
        try:
            from pyfiji.ij1.window_manager import WindowManager as W
            ts = defs.titles()
            defs.MACRO_END.clear()
            defs.MACRO_END.update(cur=W.current_image, titles=ts,
                                  images={t: W.get_image_by_title(t) for t in ts})
        except Exception as e:                                                # noqa: BLE001
            defs.MACRO_END.update(error=repr(e))
        return orig_finish(self)
    interpreter.Interpreter.finish_up = finish_up

    orig_error = interpreter.Interpreter.error

    def error(self, message):
        MACRO_ERRORS.append(str(message))
        return orig_error(self, message)
    interpreter.Interpreter.error = error


def parse_keys(options):
    keys = []
    for m in re.finditer(r"([^\s=\[]+)=(\[[^\]]*\]|\S*)|(\[[^\]]*\])|(\S+)", options or ""):
        if m.group(1):
            keys.append(m.group(1).lower())
        elif m.group(4):
            keys.append(m.group(4).lower())
    return keys


def where(exc):
    tb = traceback.extract_tb(exc.__traceback__)
    if not tb:
        return ""
    f = tb[-1]
    p = pathlib.Path(f.filename)
    try:
        p = p.resolve().relative_to(ROOT)
    except ValueError:
        p = pathlib.Path(p.name)
    return f"{p.as_posix()}:{f.lineno}"


def parse_logged_traceback(text):
    """Executer.run swallows a crash into IJ.log as 'Exception\\n \\n<traceback>'."""
    files = re.findall(r'File "([^"]+)", line (\d+)', text)
    last = [l for l in text.strip().splitlines() if l.strip()][-1] if text.strip() else ""
    typ, _, msg = last.partition(":")
    loc = ""
    if files:
        fp, ln = files[-1]
        p = pathlib.Path(fp)
        try:
            p = p.resolve().relative_to(ROOT)
        except ValueError:
            p = pathlib.Path(p.name)
        loc = f"{p.as_posix()}:{ln}"
    return typ.strip().split(".")[-1], msg.strip(), loc


class Ctx:
    def __init__(self, tmp):
        self.tmp = tmp
        self.store = {}
        self.last_before = None
        self.tainted = None

    def logs_since(self, b):
        from pyfiji.ij1.ij import IJ
        return list(IJ.logs[b["log_n"]:])

    def macro_errors_since(self, b):
        return MACRO_ERRORS[b["merr_n"]:]


def snapshot(ctx):
    defs = _import_defs()
    from pyfiji.ij1.ij import IJ
    wm = defs._wm()
    imp = defs.cur()
    d = dict(id=None, title=None, bits=None, w=None, h=None, n=None, px=None, lut=None,
             range=None, slice=None, ov=0, thr=(None, None), roi=None)
    if imp is not None:
        d.update(id=imp.id, title=imp.title, bits=imp.bit_depth(), w=imp.width, h=imp.height,
                 n=imp.stack_size(), slice=imp.current_slice, roi=defs.roi_type(imp))
        for k, fn in (("px", lambda: defs.px(imp)), ("lut", lambda: defs._lut_bytes(imp)),
                      ("range", lambda: imp.display_range()), ("ov", lambda: defs._ov_n(imp)),
                      ("thr", lambda: (imp.min_threshold, imp.max_threshold))):
            try:
                d[k] = fn()
            except Exception:
                pass
    d.update(ids=set(wm.get_id_list() or ()), titles=set(defs.titles()), nres=_safe(defs.nres, 0),
             rm=_safe(defs._rm_count, 0), nonimg=list(_safe(wm.get_non_image_titles, ())),
             log_n=len(IJ.logs), merr_n=len(MACRO_ERRORS))
    return d


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


class StepThread:
    """ONE long-lived thread runs every pre, snapshot, step and check of a workflow.

    It has to be one thread: in batch mode `ImagePlus.show()` makes the image the *temp
    current image of the calling thread* (ij1's `setTempCurrentImage`), so a step run on a
    fresh thread would not see the image its precondition just showed. A timed-out job
    leaves its thread stuck; the next job gets a new thread (and the per-thread current
    image is lost, which is why later steps are noted as running after a timeout)."""

    def __init__(self):
        self._new()

    def _new(self):
        self.q = queue.Queue()
        threading.Thread(target=self._loop, args=(self.q,), daemon=True, name="step").start()

    @staticmethod
    def _loop(q):
        while True:
            fn, box, ev = q.get()
            try:
                box["value"] = fn()
            except BaseException as e:          # noqa: BLE001 -- graded, not swallowed
                box["exc"] = e
            ev.set()

    def call(self, fn, timeout):
        box, ev = {}, threading.Event()
        self.q.put((fn, box, ev))
        if not ev.wait(timeout):
            self._new()
            return "timeout", None
        if "exc" in box:
            return "exc", box["exc"]
        return "ok", box.get("value")


_X = None


def in_thread(fn, timeout):
    global _X
    if _X is None:
        _X = StepThread()
    return _X.call(fn, timeout)


def classify_exception(e, rec):
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.interpreter import MacroError, MacroCanceled
    rec["exc_type"] = type(e).__name__
    rec["where"] = where(e)
    if isinstance(e, NotTranscribed):
        rec["outcome"] = "refused"
        rec["message"] = str(e)[:200]
    elif isinstance(e, MacroError):
        rec["outcome"] = "error"
        rec["message"] = (e.message or "")[:200] + f" (macro line {e.line_number}: {str(e.line)[:60]})"
    elif isinstance(e, MacroCanceled):
        rec["outcome"] = "error"
        msg = MACRO_ERRORS[-1] if MACRO_ERRORS else "macro canceled"
        rec["message"] = msg[:200]
    else:
        rec["outcome"] = "error"
        rec["message"] = f"{type(e).__name__}: {str(e)[:180]}"


def _run_main(fn):
    """Run ``fn`` directly on the worker's main thread (required for Qt widgets)."""
    try:
        return "ok", fn()
    except BaseException as e:                                                  # noqa: BLE001
        return "exc", e


def grade_step(ctx, st, wf_id, idx, main_thread=False):
    defs = _import_defs()
    from pyfiji.ij1 import executer, macro
    call = (lambda fn, _t: _run_main(fn)) if main_thread else in_thread
    macro.batch_mode = True
    KEYS_SEEN.clear()
    opts = (st["options"] or "").replace("{tmp}", str(ctx.tmp).replace("\\", "/"))
    rec = dict(wf=str(wf_id), idx=idx, name=st["name"], label=st["label"], options=opts,
               api=st["api_desc"] or None, expect=st["expect"], outcome=None, observed="",
               message="", where="", notes=[])
    if ctx.tainted:
        rec["notes"].append(f"runs after a timeout in step {ctx.tainted}")
    if "needs-network" in st["flags"]:
        rec.update(outcome="needs-network", observed="declared, not run (no network)")
        return rec
    if "ungraded" in st["flags"]:
        rec.update(outcome="ungraded", observed="ungraded: needs the Qt event harness",
                   message=st["api_desc"])
        return rec
    if st["label"] is not None and st["api"] is None:
        if not (st["label"] in executer.COMMANDS or executer.answers(st["label"])):
            rec.update(outcome="absent", observed=f"{st['label']!r} is not a PyFiji command")
            return rec
    # -- precondition
    if st["pre"] is not None:
        status, val = call(lambda: st["pre"](ctx), 60)
        if status == "exc":
            if isinstance(val, defs.Blocked):
                rec.update(outcome="blocked", observed=f"precondition: {val}")
                return rec
            classify_exception(val, rec)
            rec["notes"].append("raised in the step's precondition (setup), not the step")
            if rec["outcome"] == "refused":
                rec["outcome"] = "blocked"
                rec["observed"] = f"precondition refused: {rec['message']}"
            return rec
        if status == "timeout":
            rec.update(outcome="timeout", observed="precondition timed out")
            ctx.tainted = idx
            return rec
    status, b = call(lambda: snapshot(ctx), 60)
    if status != "ok":
        rec.update(outcome="error", observed=f"runner snapshot failed: {b!r}"[:200], message=f"runner: {b!r}"[:200])
        return rec
    ctx.last_before = b
    # -- the step
    if st["api"] is not None:
        action = lambda: st["api"](ctx)                                       # noqa: E731
    else:
        action = lambda: executer.run_with_options(st["label"], opts)        # noqa: E731
    t0 = time.time()
    status, val = call(action, st["timeout"])
    rec["seconds"] = round(time.time() - t0, 2)
    if status == "timeout":
        rec.update(outcome="timeout", observed=f"no return within {st['timeout']} s")
        ctx.tainted = idx
        return rec
    if status == "exc":
        classify_exception(val, rec)
        s, lk = call(lambda: [i.title for i in [defs.cur()] if i is not None and i.locked], 10)
        if s == "ok" and lk:
            rec["notes"].append(f"image {lk[0]!r} left locked after the exception")
    else:
        logs = ctx.logs_since(b)
        crash = [l for l in logs if isinstance(l, str) and l.startswith("Exception")]
        if crash:
            typ, msg, loc = parse_logged_traceback(crash[-1])
            if typ == "NotTranscribed":
                rec.update(outcome="refused", exc_type=typ, message=msg[:200], where=loc)
            else:
                rec.update(outcome="error", exc_type=typ, message=f"{typ}: {msg[:180]}", where=loc)
            rec["notes"].append("exception caught by Executer and logged (ij1's catch Throwable)")
    ij_errors = [l for l in ctx.logs_since(b) if isinstance(l, str) and l.startswith("<<error>>")]
    if ij_errors:
        rec["ij_error"] = ij_errors[-1][:200]
    if rec["outcome"] is None:
        status, res = call(lambda: st["check"](ctx, b) if st["check"] else (False, "no check defined"), 120)
        if status == "timeout":
            res = (False, "check timed out")
        elif status == "exc":
            e = res
            if isinstance(e, defs.Blocked):
                res = (False, f"check could not find its subject: {e}")
            else:
                res = (False, f"check raised {type(e).__name__}: {str(e)[:150]} @ {where(e)}")
        good, observed = res[0], res[1]
        rec["observed"] = str(observed)[:300]
        rec["outcome"] = res[2] if len(res) > 2 else ("pass" if good else "wrong")
        if ij_errors and not good:
            rec["observed"] += f" | IJ.error: {ij_errors[-1][10:150]}"
    # -- option keys
    if st["label"] is not None and st["api"] is None and opts:
        keys = parse_keys(opts)
        ignored = [k for k in keys if k not in KEYS_SEEN]
        rec["keys_ignored"] = ignored
        # Downgrade only when a dialog WAS read (so our key really missed its fields), or the
        # step passed without reading any key at all. A step that stopped before its dialog
        # (an IJ.error, say) keeps its `wrong`: the keys were never the question.
        if ignored and rec["outcome"] in ("pass", "wrong") and (KEYS_SEEN or rec["outcome"] == "pass"):
            rec["notes"].append(f"ran as {rec['outcome']}; option keys never looked up: {ignored}")
            rec["ran_as"] = rec["outcome"]
            rec["outcome"] = "options-unverified"
    if "options-unverified" in st["flags"] and rec["outcome"] in ("pass", "wrong"):
        rec["ran_as"] = rec["outcome"]
        rec["outcome"] = "options-unverified"
    # -- fallback, so later steps are graded on their own merits
    if rec["outcome"] not in ("pass",) and st["fallback"] is not None:
        status, val = call(lambda: st["fallback"](ctx), 60)
        rec["notes"].append("fallback applied" if status == "ok" else f"fallback failed: {val!r}"[:120])
    return rec


def grade_probe(ctx, p, idx):
    defs = _import_defs()
    from pyfiji.ij1 import macro
    macro.batch_mode = True
    code = p["code"].replace("{tmp}", str(ctx.tmp).replace("\\", "/"))
    rec = dict(wf="7L", idx=idx, name=f"macro: {p['name']}", label=None, options="", api=code,
               expect=p["expect"] if isinstance(p["expect"], str) else
               (f"/{p['expect'].pattern}/" if p["expect"] is not None else "check"),
               outcome=None, observed="", message="", where="", notes=[])
    if p["pre"] is not None:
        status, val = in_thread(lambda: p["pre"](ctx), 30)
        if status != "ok":
            rec.update(outcome="blocked", observed=f"precondition: {val!r}"[:200])
            return rec
    _, b = in_thread(lambda: snapshot(ctx), 60)
    status, val = in_thread(lambda: defs.run_macro(code), 30)
    logs = [str(l) for l in ctx.logs_since(b)]
    if status == "timeout":
        rec.update(outcome="timeout", observed="no return within 30 s")
        return rec
    from pyfiji.ij1.interpreter import MacroCanceled, MacroError
    if status == "exc":
        if p["expect"] == "EXIT" and isinstance(val, MacroCanceled) and not isinstance(val, MacroError):
            good = not any("after" in l for l in logs)
            rec.update(outcome="pass" if good else "wrong", observed=f"exit stopped the macro; log {logs[-1:]}")
            return rec
        classify_exception(val, rec)
        return rec
    if p["expect"] == "EXIT":
        rec.update(outcome="wrong", observed=f"macro did not stop; log {logs[-2:]}")
        return rec
    try:
        if p["check"] is not None:
            s, v = in_thread(lambda: p["check"](ctx), 60)
            if s != "ok":
                raise v if isinstance(v, BaseException) else RuntimeError("check timed out")
            good, obs = v
        elif isinstance(p["expect"], str):
            last = logs[-1] if logs else None
            good, obs = last == p["expect"], f"log {last!r}"
        else:
            last = logs[-1] if logs else ""
            good, obs = bool(p["expect"].fullmatch(last)), f"log {last!r}"
    except Exception as e:                                                    # noqa: BLE001
        good, obs = False, f"check raised {type(e).__name__}: {e}"[:200]
    rec.update(outcome="pass" if good else "wrong", observed=str(obs)[:200])
    return rec


def worker(wf_id, out):
    out_path = pathlib.Path(out).resolve()
    tmp = out_path.parent
    (tmp / "prefs").mkdir(parents=True, exist_ok=True)
    os.chdir(tmp)
    from pyfiji.ij1 import prefs
    prefs.set_pyfiji_prefs_dir(tmp / "prefs")
    from pyfiji.ij1 import executer, macro                                     # noqa: F401
    macro.batch_mode = True
    install_hooks()
    defs = _import_defs()
    wf = defs.WORKFLOWS[wf_id]
    ctx = Ctx(tmp)
    fh = open(out_path, "a", encoding="utf-8")

    def emit(rec):
        rec.pop("_", None)
        fh.write(json.dumps(rec, default=str) + "\n")
        fh.flush()
    main_thread = bool(wf.get("main_thread"))
    status, val = _run_main(lambda: wf["setup"](ctx)) if main_thread else in_thread(lambda: wf["setup"](ctx), 120)
    if status != "ok":
        for i, st in enumerate(wf["steps"]):
            emit(dict(wf=str(wf_id), idx=i, name=st["name"], label=st["label"], outcome="blocked",
                      observed=f"workflow setup failed: {val!r}"[:200], notes=[]))
        fh.close()
        os._exit(0)
    for i, st in enumerate(wf["steps"]):
        try:
            emit(grade_step(ctx, st, wf_id, i, main_thread=main_thread))
        except Exception as e:                                                # noqa: BLE001
            emit(dict(wf=str(wf_id), idx=i, name=st["name"], label=st["label"], outcome="error",
                      message=f"runner: {type(e).__name__}: {e}"[:200], where=where(e), notes=["runner fault"]))
    if wf_id == 7:
        status, val = in_thread(lambda: defs.probe_setup(ctx), 60)
        for i, p in enumerate(defs.PROBES):
            try:
                emit(grade_probe(ctx, p, i) if status == "ok" else
                     dict(wf="7L", idx=i, name=f"macro: {p['name']}", outcome="blocked",
                          observed=f"probe setup failed: {val!r}"[:200], notes=[]))
            except Exception as e:                                            # noqa: BLE001
                emit(dict(wf="7L", idx=i, name=f"macro: {p['name']}", outcome="error",
                          message=f"runner: {type(e).__name__}: {e}"[:200], where=where(e), notes=["runner fault"]))
    fh.close()
    os._exit(0)          # daemon threads stuck in a timed-out step must not hold the exit


# ===================================================================== parent side
def step_names(wf_id):
    defs = _import_defs()
    wf = defs.WORKFLOWS[wf_id]
    names = [(str(wf_id), i, s["name"], s["timeout"]) for i, s in enumerate(wf["steps"])]
    if wf_id == 7:
        names += [("7L", i, f"macro: {p['name']}", 30) for i, p in enumerate(defs.PROBES)]
    return names


def run_workflows(ids, out_dir, parallel=3):
    tmp_root = pathlib.Path(out_dir) / "tmp"
    procs = {}
    pending = list(ids)
    results = {}
    while pending or procs:
        while pending and len(procs) < parallel:
            w = pending.pop(0)
            d = tmp_root / f"w{w}"
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True, exist_ok=True)
            out = d / "steps.jsonl"
            log = open(d / "worker.log", "w", encoding="utf-8")
            budget = sum(t for *_, t in step_names(w)) + 180
            p = subprocess.Popen([str(PY), str(HERE / "run.py"), "--worker", str(w), "--out", str(out)],
                                 stdout=log, stderr=subprocess.STDOUT, cwd=str(d),
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8", "QT_QPA_PLATFORM": "offscreen"})
            procs[w] = (p, time.time(), budget, out, log)
            print(f"workflow {w}: started (budget {budget} s)", flush=True)
        time.sleep(1)
        for w in list(procs):
            p, t0, budget, out, log = procs[w]
            done = p.poll() is not None
            if not done and time.time() - t0 > budget:
                p.kill()
                done = True
            if done:
                log.close()
                recs = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()] if out.exists() else []
                seen = {(r["wf"], r["idx"]) for r in recs}
                for wf, i, name, _ in step_names(w):
                    if (wf, i) not in seen:
                        recs.append(dict(wf=wf, idx=i, name=name, outcome="timeout",
                                         observed=f"worker ended (exit {p.returncode}) before this step reported",
                                         notes=[]))
                with open(out, "a", encoding="utf-8") as fh:
                    for r in recs:
                        if (r["wf"], r["idx"]) not in seen:
                            fh.write(json.dumps(r) + "\n")
                results[w] = recs
                del procs[w]
                print(f"workflow {w}: {collections.Counter(r['outcome'] for r in recs)}", flush=True)
    return results


# ===================================================================== reports
def blocker_key(rec):
    msg = rec.get("message") or ""
    if rec["outcome"] == "refused":
        for pat, fmt in ((r"the macro language's `([^`]+)`", "macro built-in {}"),
                         (r"^ij1 answers this row with ([\w.]+)", "unbuilt class {}"),
                         (r"^PyFiji does not build (\S+)", "not ij1: {}"),
                         (r"getFileType returned (\S+)", "Opener.openImage: no reader for file type '{}'"),
                         (r"reaches (Macro_Runner\.\w+)", "{}"),
                         (r"^PyFiji has no (.+?)(?:,| which| itself| for | --| —|: | yet|$)", "{}")):
            m = re.search(pat, msg)
            if m:
                return fmt.format(m.group(1)[:110])
        m = re.match(r"^([A-Za-z_][\w$]*(?:\.[\w$]+)+(?:\([^)]*\))?)", msg)
        if m:
            return m.group(1)
        m = re.match(r"^([A-Z][A-Z_]{3,})\b", msg)
        if m:
            return m.group(1)
        return re.split(r" — |\. |, which", msg)[0][:110]
    return f"{(rec.get('message') or '')[:100]} @ {rec.get('where', '')}"


def write_reports(results, out_dir):
    defs = _import_defs()
    out_dir = pathlib.Path(out_dir)
    rows = [r for w in sorted(results, key=int) for r in sorted(results[w], key=lambda r: (r["wf"], r["idx"]))]
    (out_dir / "scoreboard.json").write_text(json.dumps(dict(generated=time.strftime("%Y-%m-%d %H:%M"), steps=rows),
                                                        indent=1, default=str), encoding="utf-8")
    names = {str(k): v["name"] for k, v in defs.WORKFLOWS.items()}
    names["7L"] = "Macro language probes"
    order = [str(k) for k in sorted(defs.WORKFLOWS)]
    order.insert(order.index("7") + 1, "7L")
    by_wf = collections.defaultdict(list)
    for r in rows:
        by_wf[r["wf"]].append(r)
    main = ["pass", "wrong", "refused", "absent", "error", "timeout"]
    L = ["# PyFiji workflow scoreboard", "",
         f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `workflows/run.py`. One row per workflow; "
         "`other` = options-unverified + needs-network + ungraded + blocked (broken down below the table).", "",
         "| # | workflow | steps | pass | wrong | refused | absent | error | timeout | other |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    tot = collections.Counter()
    for wf in order:
        rs = by_wf.get(wf, [])
        if not rs:
            continue
        c = collections.Counter(r["outcome"] for r in rs)
        other = len(rs) - sum(c[k] for k in main)
        tot.update(c)
        tot["steps"] += len(rs)
        tot["other"] += other
        L.append(f"| {wf} | {names[wf]} | {len(rs)} | " + " | ".join(str(c[k]) for k in main) + f" | {other} |")
    L.append(f"| | **total** | **{tot['steps']}** | " + " | ".join(f"**{tot[k]}**" for k in main) + f" | **{tot['other']}** |")
    L += ["", "Other, broken down: " + ", ".join(f"{k} {tot[k]}" for k in OUTCOMES[6:]) + ".", ""]
    graded = [r for r in rows if r["outcome"] not in ("needs-network", "ungraded")]
    L += [f"Pass rate over graded steps (excluding needs-network and ungraded): "
          f"{tot['pass']}/{len(graded)} = {100 * tot['pass'] / max(1, len(graded)):.0f}%.", ""]

    # blockers
    blk = collections.OrderedDict()
    for r in rows:
        if r["outcome"] in ("refused", "error"):
            k = (r["outcome"], blocker_key(r))
            e = blk.setdefault(k, dict(steps=[], where=set(), sample=r.get("message", "")))
            e["steps"].append(f"{r['wf']}.{r['idx']} {r['name']}")
            if r.get("where"):
                e["where"].add(r["where"])
    ranked = sorted(blk.items(), key=lambda kv: (-len(kv[1]["steps"]), kv[0][1]))
    L += ["## Blockers", "",
          "Every distinct refusal or error, normalised to the missing method or mechanism, "
          "sorted by steps blocked. A step blocked *downstream* of one of these (precondition "
          "missing) is counted as `blocked`, not here.", "",
          "| rank | kind | blocker | steps | raised at | blocks |", "|---|---|---|---|---|---|"]
    for i, ((kind, key), e) in enumerate(ranked, 1):
        L.append(f"| {i} | {kind} | {key.replace('|', '/')} | {len(e['steps'])} | "
                 f"{', '.join(sorted(e['where']))[:120]} | {'; '.join(e['steps'])[:400].replace('|', '/')} |")
    L += ["", "## `wrong` steps (ran, check failed: potential correctness bugs)", ""]
    for r in rows:
        if r["outcome"] == "wrong":
            L.append(f"- **{r['wf']}.{r['idx']} {r['name']}** (`{r.get('label') or r.get('api')}` `{r.get('options', '')}`) "
                     f"-- expected: {r.get('expect', '')}; observed: {r.get('observed', '')}"
                     + (f"; notes: {'; '.join(r['notes'])}" if r.get("notes") else ""))
    L += ["", "## `options-unverified` steps", "",
          "A key in the options string that no dialog field looked up during the step (or a key "
          "flagged unverified in defs.py). `ran as` is what the check said.", ""]
    for r in rows:
        if r["outcome"] == "options-unverified":
            L.append(f"- {r['wf']}.{r['idx']} {r['name']} (`{r.get('label')}` `{r.get('options', '')}`) -- "
                     f"ignored keys {r.get('keys_ignored')}, ran as {r.get('ran_as')}: {r.get('observed', '')}")
    L += ["", "## `absent` and `blocked` steps", ""]
    for r in rows:
        if r["outcome"] in ("absent", "blocked", "timeout"):
            L.append(f"- {r['outcome']}: {r['wf']}.{r['idx']} {r['name']} -- {r.get('observed', '')}")
    L += ["", "## Every step", "", "| step | outcome | label / API | options | observed / message |", "|---|---|---|---|---|"]
    for r in rows:
        what = r.get("label") or (r.get("api") or "")
        detail = r.get("message") or r.get("observed") or ""
        if r.get("where"):
            detail += f" @ {r['where']}"
        if r.get("notes"):
            detail += " [" + "; ".join(r["notes"]) + "]"
        L.append(f"| {r['wf']}.{r['idx']} {r['name']} | {r['outcome']} | {str(what)[:70]} | {r.get('options', '')[:60]} | "
                 f"{detail[:260]} |".replace("\n", " "))
    (out_dir / "scoreboard.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return tot, ranked


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--worker", type=int)
    ap.add_argument("--out")
    ap.add_argument("--out-dir", type=pathlib.Path, default=None,
                    help="directory for tmp/ and scoreboard.{json,md} (defaults to a fresh temp dir)")
    ap.add_argument("--report", action="store_true",
                    help="rebuild the reports from <out-dir>/tmp/*/steps.jsonl")
    ap.add_argument("--parallel", type=int, default=3)
    a = ap.parse_args(argv)
    if a.worker is not None:
        return worker(a.worker, a.out)
    defs = _import_defs()
    if a.out_dir is None:
        if a.report:
            ap.error("--report requires --out-dir")
        out_dir = pathlib.Path(tempfile.mkdtemp(prefix="pyfiji-workflows-"))
    else:
        out_dir = a.out_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
    ids = a.ids or sorted(defs.WORKFLOWS)
    if not a.report:
        run_workflows(ids, out_dir, a.parallel)
    tmp_root = out_dir / "tmp"
    results = {}
    for w in sorted(defs.WORKFLOWS):        # merge every workflow on disk, so `run.py --out-dir D 3` keeps the rest
        f = tmp_root / f"w{w}" / "steps.jsonl"
        if f.exists():
            results[w] = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    tot, ranked = write_reports(results, out_dir)
    print(f"total {tot['steps']} steps: " + ", ".join(f"{k} {tot[k]}" for k in OUTCOMES))
    print(f"wrote {out_dir / 'scoreboard.md'}")


if __name__ == "__main__":
    main()
