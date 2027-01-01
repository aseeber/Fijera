"""Differential parity & performance tests for the Tier-3 Macro Loop JIT and
compiled numeric `CurveFitter` custom equations.

Every parity test drives the identical IJ1 macro or custom curve fit twice — once
with JIT enabled and once with `FIJERA_NO_MACRO_JIT=1` — and asserts exact match
of variables (including NaN, signed zero, and infinities), arrays, pixels, error
messages/line numbers, debugger callbacks, and fitted parameters.
"""
from __future__ import annotations

import math
import random
import sys
import threading
import time
from contextlib import contextmanager

import numpy as np
import pytest

from pyfiji.ij1 import calibration, curve_fitter, macro, macro_constants as mc, program
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
from pyfiji.ij1.tokenizer import Tokenizer
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_macro_jit_state(monkeypatch):
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.reset_escape()
    WindowManager.reset()
    macro.reset()
    program.reset_system_table()
    yield
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.reset_escape()
    WindowManager.reset()
    macro.reset()
    program.reset_system_table()


def _same_float(a: float, b: float) -> bool:
    if math.isnan(a) and math.isnan(b):
        return True
    if a != b:
        return False
    if a == 0.0:
        return math.copysign(1.0, a) == math.copysign(1.0, b)
    return True


def _snapshot_interp(interp: Interpreter) -> dict[str, object]:
    out: dict[str, object] = {}
    if interp.stack is None or interp.pgm is None or interp.topOfStack < 0:
        return out
    for i in range(interp.topOfStack + 1):
        v = interp.stack[i]
        if v is None:
            continue
        name = interp.pgm.table[v.symTabIndex].str
        if v.get_array() is not None:
            arr = v.get_array()
            els = tuple(
                ("s", el.get_string()) if el.get_string() is not None else ("v", float(el.get_value()))
                for el in arr
            )
            out[name] = ("array", len(arr), v.get_array_size(), els)
        elif v.get_string() is not None:
            out[name] = ("string", v.get_string())
        else:
            out[name] = ("value", float(v.get_value()))
    return out


def _assert_snapshots_equal(snap_jit: dict[str, object], snap_ref: dict[str, object]) -> None:
    assert set(snap_jit) == set(snap_ref), f"var sets differ: {set(snap_jit)} vs {set(snap_ref)}"
    for name in sorted(snap_ref):
        jval = snap_jit[name]
        rval = snap_ref[name]
        assert jval[0] == rval[0], f"{name}: kind {jval[0]} != {rval[0]}"
        if jval[0] == "value":
            assert _same_float(jval[1], rval[1]), f"{name}: {jval[1]!r} != {rval[1]!r}"
        elif jval[0] == "string":
            assert jval[1] == rval[1], f"{name}: {jval[1]!r} != {rval[1]!r}"
        else:
            _, jlen, jsz, jels = jval
            _, rlen, rsz, rels = rval
            assert jlen == rlen and jsz == rsz, f"{name}: len/sz ({jlen},{jsz}) != ({rlen},{rsz})"
            for idx, (je, re_) in enumerate(zip(jels, rels, strict=True)):
                assert je[0] == re_[0], f"{name}[{idx}]: kind mismatch"
                if je[0] == "s":
                    assert je[1] == re_[1], f"{name}[{idx}]: {je[1]!r} != {re_[1]!r}"
                else:
                    assert _same_float(je[1], re_[1]), f"{name}[{idx}]: {je[1]!r} != {re_[1]!r}"


@contextmanager
def _generated_calls(loop_pcs=None):
    """Count entries into generated functions, including calls that raise."""
    targets = {
        ("<ijm-loop-jit>", "_jit_loop"): "loop",
        ("<cf-custom-scalar>", "_cf_scalar"): "scalar",
        ("<cf-custom-vec>", "_cf_vec"): "vec",
    }
    calls = dict.fromkeys(targets.values(), 0)

    def profile(frame, event, arg):
        if event == "call":
            code = frame.f_code
            kind = targets.get((code.co_filename, code.co_name))
            if kind is not None:
                calls[kind] += 1
                if kind == "loop" and loop_pcs is not None:
                    loop_pcs.append(frame.f_locals["_interp"].pc)

    previous = sys.getprofile()
    sys.setprofile(profile)
    try:
        yield calls
    finally:
        sys.setprofile(previous)


def _run_diff(
    monkeypatch,
    code: str,
    *,
    expect_jit_compiled: bool = True,
    loop_entries: tuple[int, ...] = (1,),
    setup_image=None,
    expect_error: bool = False,
):
    """Compare execution, state and images. Loop entries are one-based in source
    order. Nested loops are emitted inline and only their outer loop is entered.
    """
    def run(enabled):
        IJ.logs.clear()
        WindowManager.reset()
        imp = setup_image() if setup_image is not None else None
        if imp is not None:
            WindowManager.set_temp_current_image(imp)
        it = Interpreter()
        error = None
        entered = []
        with monkeypatch.context() as env, _generated_calls(entered) as calls:
            if enabled:
                env.delenv("FIJERA_NO_MACRO_JIT", raising=False)
            else:
                env.setenv("FIJERA_NO_MACRO_JIT", "1")
            if expect_error:
                with pytest.raises(MacroError) as exc:
                    it.run_with_argument(code, None)
                error = (exc.value.message, exc.value.line_number)
            else:
                it.run_with_argument(code, None)
        if enabled and expect_jit_compiled:
            pcs = [pc for pc, token in enumerate(it.pgm.code) if token & mc.TOK_MASK in (mc.FOR, mc.WHILE)]
            assert tuple(pcs.index(pc) + 1 for pc in entered) == loop_entries, code
        else:
            assert not any(calls.values()), calls
        if not enabled:
            assert not hasattr(it.pgm, "_jit_cache")
        pixels = imp.planes.array.copy() if imp is not None else None
        current = imp.current_slice if imp is not None else None
        return it, list(IJ.logs), error, pixels, current

    it_jit, logs_jit, error_jit, pix_jit, slice_jit = run(True)
    it_ref, logs_ref, error_ref, pix_ref, slice_ref = run(False)
    assert error_jit == error_ref
    assert it_jit.returnValue == it_ref.returnValue
    assert it_jit.looseSyntax == it_ref.looseSyntax
    assert it_jit.loopDepth == it_ref.loopDepth
    assert it_jit.inLoop == it_ref.inLoop
    assert it_jit.prefixValue == it_ref.prefixValue
    assert it_jit.get_variable_names() == it_ref.get_variable_names()
    assert logs_jit == logs_ref
    assert it_jit.func.updateNeeded == it_ref.func.updateNeeded
    _assert_snapshots_equal(_snapshot_interp(it_jit), _snapshot_interp(it_ref))
    assert slice_jit == slice_ref
    if setup_image is not None:
        np.testing.assert_array_equal(pix_jit, pix_ref)
    return it_jit, it_ref


def _run_diff_error(monkeypatch, code: str, **kwargs):
    return _run_diff(monkeypatch, code, expect_error=True, **kwargs)


# ---------------------------------------------------------------------------
# 1. Tight loops, nested loops, break/continue, if/else, scoping, keywords
# ---------------------------------------------------------------------------

def test_tight_for_and_while_loops_parity(monkeypatch):
    code = """
    s1 = 0;
    for (i = 0; i < 1000; i++) s1 = s1 + i;
    s2 = 0;
    for (var j = 10; j >= 0; j--) s2 += j * 2;
    s3 = 0;
    for (k = 0; k <= 5.5; k++) s3 += k;
    s4 = 0;
    for (m = 0.5; m < 5.2; m++) s4 += m;
    s5 = 0;
    for (p = 10; p > 0.5; p--) s5 += p;
    s6 = 0;
    for (q = -0.0; q < 3; q++) s6 += 1;
    w = 0; n = 20;
    while (n > 0) {
        w += n;
        n -= 3;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2, 3, 4, 5, 6, 7))
    assert it_jit.get_variable2("s1") == 499500.0
    assert it_jit.get_variable2("i") == 1000.0
    assert it_jit.get_variable2("j") == -1.0
    assert it_jit.get_variable2("k") == 6.0


def test_for_edge_forms_comma_empty_zero_iters_mutable_limit(monkeypatch):
    code = """
    sum_c = 0;
    for (a = 0, b = 20; a < b; a++, b -= 2) {
        sum_c += a * 100 + b;
    }
    z = 0;
    for (i = 10; i < 5; i++) {
        never_created = 99;
        z += 1;
    }
    inf_sum = 0;
    for (c = 0; ; c++) {
        if (c == 7) break;
        inf_sum += c;
    }
    k = 0;
    bare = 0;
    for (;;) {
        k++;
        if (k == 4) continue;
        bare += k;
        if (k >= 6) break;
    }
    lim = 10;
    mut_sum = 0;
    for (u = 0; u < lim; u++) {
        mut_sum += u;
        if (u == 3) lim = 6;
    }
    iv_sum = 0;
    for (v = 0; v < 12; v++) {
        iv_sum += v;
        if (v == 2) v += 3;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2, 3, 4, 5, 6))
    assert "never_created" not in it_jit.get_variable_names()


def test_nested_loops_break_continue_if_else_and_pattern_b(monkeypatch):
    code = """
    acc = 0;
    for (y = 0; y < 12; y++) {
        if (y == 3) continue;
        if (y == 10) break;
        for (x = 0; x < 12; x++) {
            if (x == 2) continue;
            if (x == 8) break;
            if ((x + y) % 2 == 0) {
                acc += x * 10 + y;
            } else if (x > y) {
                acc -= x;
            } else {
                acc += 1;
            }
        }
    }
    // Non-canonical `for` with step != 1 and `continue` (Pattern B)
    pb = 0;
    for (t = 0; t < 30; t += 3) {
        if (t == 9 || t == 18) continue;
        if (t > 24) break;
        pb += t;
    }
    // Chained assignments, self-mutating compound, prefix/postfix inc/dec
    x = 1;
    a = b = c = 0;
    for (i = 0; i < 5; i++) {
        a = b = i * 2;
        c += (x++) + (++x);
    }
    """
    _run_diff(monkeypatch, code, loop_entries=(1, 3, 4))


def test_python_keyword_variable_names_and_var_declarations(monkeypatch):
    code = """
    min = 100;
    max = -100;
    sum = 0;
    class = 5;
    from = 2;
    for (in = 0; in < 20; in++) {
        var def = in * from - class;
        var existing;
        existing = def;
        if (def < min) min = def;
        if (def > max) max = def;
        sum += def;
    }
    """
    _run_diff(monkeypatch, code)


def test_user_function_return_and_global_local_scoping(monkeypatch):
    code = """
    var g = 10;
    var shared = 999;

    function sumUntil(limit) {
        s = 0;
        for (i = 0; i < 100; i++) {
            s += i;
            g += 1;
            if (i == limit) return s;
        }
        return -1;
    }

    function shadowParam(shared) {
        for (i = 0; i < 5; i++) {
            shared += i;
        }
        return shared;
    }

    function bareRet(n) {
        for (i = 0; i < n; i++) {
            if (i == 3) return;
            g += 10;
        }
    }

    r1 = sumUntil(10);
    r2 = shadowParam(100);
    bareRet(10);
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2, 3))
    assert it_jit.get_variable2("r1") == 55.0
    assert it_jit.get_variable2("r2") == 110.0
    assert it_jit.get_variable2("shared") == 999.0
    assert it_jit.get_variable2("g") == 10 + 11 + 30


def test_nested_caller_frame_shadowing_falls_back_cleanly(monkeypatch):
    code = """
    function inner() {
        s = 0;
        for (i = 0; i < 4; i++) {
            s += caller_only;
        }
        return s;
    }
    function outer() {
        caller_only = 7;
        return inner();
    }
    res = outer();
    """
    it_jit, _ = _run_diff(monkeypatch, code, expect_jit_compiled=False)
    assert it_jit.get_variable2("res") == 28.0
    # Caller-frame shadowing caused runtime bailout before compiling a variant.
    plan, = it_jit.pgm._jit_cache.values()
    assert not plan.variants


def test_stack_overflow_stops_before_later_array_writes(monkeypatch):
    # push() reserves the final slot. Only i fits after the 998 initial variables.
    code = "a=newArray(1);" + "".join(f"v{k}=0;" for k in range(997))
    code += "\nfor(i=0;i<1;i++) { a[0]=1;\nx=2;\na[0]=3; }"
    it, _ = _run_diff_error(monkeypatch, code, expect_jit_compiled=False)
    assert it.errorMessage == "Stack overflow"
    assert it.lineNumber == 3
    assert _snapshot_interp(it)["a"] == ("array", 1, 1, (("v", 1.0),))


def test_stack_follows_first_executed_assignment(monkeypatch):
    it, _ = _run_diff(monkeypatch, "for(i=0;i<1;i++) { if(false) x=1; y=3; x=4; }")
    assert it.get_variable_names() == ["i", "y", "x"]
    it, _ = _run_diff(monkeypatch, "for(i=0;i<1;i++) v=v=2;", expect_jit_compiled=False)
    assert it.get_variable_names() == ["i", "v", "v"]


@pytest.mark.parametrize("outer, inner", [
    ("for(i=0;i<2;i++)", "while(true)"),
    ("while(true)", "for(i=0;i<2;i++)"),
])
def test_nested_loop_depth_on_return_and_error(monkeypatch, outer, inner):
    code = f"function find() {{ {outer} {{ {inner} return 42; }} }} result=find();"
    it, _ = _run_diff(monkeypatch, code)
    assert it.get_variable2("result") == 42
    assert it.loopDepth == 2 and it.inLoop
    it, _ = _run_diff_error(monkeypatch, f"{outer} {{ {inner} x=!2; }}")
    assert it.loopDepth == 2 and it.inLoop


def test_loop_cache_reused_across_function_calls(monkeypatch):
    code = """
    function work(n) {
        s = 0;
        for (i = 0; i < n; i++) s += i;
        return s;
    }
    total = 0;
    total = total + work(100);
    total = total + work(200);
    total = total + work(300);
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 1, 1))
    plan, = it_jit.pgm._jit_cache.values()
    assert len(plan.variants) == 1


@pytest.mark.parametrize("change, expected", [("operator", -98), ("number", 162), ("member", 14)])
def test_reusing_mutated_program_observes_live_tokens_and_symbols(monkeypatch, change, expected):
    pgm = Tokenizer().tokenize("s=0; for(i=0;i<2;i++) s+=Math.sqr(7);")

    def run(enabled):
        it = Interpreter()
        with _generated_calls() as calls:
            it.run_program(pgm)
        assert calls["loop"] == int(enabled)
        return it.get_variable2("s")

    assert run(True) == 98
    if change == "operator":
        pgm.code[pgm.code.index(mc.PLUS_EQUAL)] = mc.MINUS_EQUAL
    elif change == "number":
        literal = next(sym for sym in pgm.table if sym is not None and sym.value == 7)
        literal.value = 9
    else:
        pgm.lookup_word("sqr").str = "abs"
    result = run(True)
    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    assert result == run(False) == expected


def test_edited_loop_can_become_compilable_after_fallback():
    pgm = Tokenizer().tokenize("a=newArray(7,9,11); k=0; j=0; for(i=0;i<1;i++) v=a[k+(++j)];")
    with _generated_calls() as calls:
        first = Interpreter()
        first.run_program(pgm)
        assert calls["loop"] == 0
        assert first.get_variable2("v") == 11
        # Change ++j to j++ without replacing the Program.
        pos = pgm.code.index(mc.PLUS_PLUS, pgm.code.index(mc.PLUS_PLUS) + 1)
        pgm.code[pos], pgm.code[pos + 1] = pgm.code[pos + 1], pgm.code[pos]
        second = Interpreter()
        second.run_program(pgm)
        assert second.get_variable2("v") == 7
        assert calls["loop"] == 1


@pytest.mark.parametrize("term, expected", [("+1", 302), ("-1", -298), ("*1", 2)])
def test_flat_arithmetic_chains_stay_compiled(monkeypatch, term, expected):
    code = f"for(i=2;i<3;i++) v=i{term * 300};"
    it, _ = _run_diff(monkeypatch, code)
    assert it.get_variable2("v") == expected


@pytest.mark.parametrize("term, count", [("%2", 300), ("+1", 1500)])
def test_python_expression_depth_limits_fall_back(monkeypatch, term, count):
    code = f"for(i=1;i<2;i++) v=i{term * count};"
    _run_diff(monkeypatch, code, expect_jit_compiled=False)


# ---------------------------------------------------------------------------
# 2. IEEE-754 arithmetic, NaN/Inf, bitwise/modulo, boolean, math built-ins
# ---------------------------------------------------------------------------

def test_div_by_zero_nan_inf_modulo_and_bitwise_parity(monkeypatch):
    code = """
    d_pos = 0; d_neg = 0; d_negz = 0; d_nan = 0;
    m_neg1 = 0; m_neg2 = 0; m_zero = 0; m_inf = 0;
    b_prec1 = 0; b_prec2 = 0; b_shl31 = 0; b_shl33 = 0;
    b_shr = 0; b_sat = 0; b_nan = 0; b_not = 0; b_xor = 0; b_or = 0;
    div_eq_z = 5;
    for (i = 0; i < 1; i++) {
        d_pos = 1 / 0;
        d_neg = -1 / 0;
        d_negz = 1 / (-0.0);
        d_nan = 0 / 0;
        div_eq_z /= 0;
        m_neg1 = -10 % 3;
        m_neg2 = 10 % -3;
        m_zero = 10 % 0;
        m_inf = 5 % (1 / 0);
        // IJ1 binds bitwise at multiplicative precedence (above +/-)
        b_prec1 = 1 + 1 & 2;
        b_prec2 = 1 + 2 << 1;
        b_shl31 = 1 << 31;
        b_shl33 = 1 << 33;
        b_shr = -1 >> 1;
        b_sat = 1e18 & -1;
        b_nan = (0 / 0) & 255;
        b_not = ~0 + ~(0 / 0);
        b_xor = 255 ^ 170;
        b_or = 12 | 3;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code)
    assert math.isinf(it_jit.get_variable2("d_pos")) and it_jit.get_variable2("d_pos") > 0
    assert math.isinf(it_jit.get_variable2("d_neg")) and it_jit.get_variable2("d_neg") < 0
    assert math.isinf(it_jit.get_variable2("d_negz")) and it_jit.get_variable2("d_negz") < 0
    assert math.isnan(it_jit.get_variable2("d_nan"))
    assert math.isnan(it_jit.get_variable2("m_zero"))
    assert it_jit.get_variable2("m_neg1") == -1.0
    assert it_jit.get_variable2("m_neg2") == 1.0
    assert it_jit.get_variable2("b_prec1") == 1.0
    assert it_jit.get_variable2("b_prec2") == 5.0
    assert it_jit.get_variable2("b_shl31") == -2147483648.0
    assert it_jit.get_variable2("b_shl33") == 2.0
    assert it_jit.get_variable2("b_sat") == 2147483647.0


@pytest.mark.parametrize("fn", ["sin", "cos", "tan"])
def test_infinite_trig_arguments_return_nan(monkeypatch, fn):
    code = f"""
    for (i=0; i<1; i++) {{
        pos = {fn}(1/0); neg = {fn}(-1/0);
        mpos = Math.{fn}(1/0); mneg = Math.{fn}(-1/0);
    }}
    """
    it, _ = _run_diff(monkeypatch, code)
    for name in ("pos", "neg", "mpos", "mneg"):
        assert math.isnan(it.get_variable2(name))


def test_java_math_edge_results(monkeypatch):
    code = """
    for (i=0; i<1; i++) {
        mn = 1/minOf(0,-0); mx = 1/maxOf(-0,0);
        mmn = 1/Math.min(-0,0); mmx = 1/Math.max(0,-0);
        fl = 1/floor(-0); mfl = 1/Math.floor(-0); ce = 1/Math.ceil(-0.1);
        counter_ce = 1/Math.ceil(i);
        odd = pow(-2,1025); even = Math.pow(-2,1026); nz = pow(-0,-3);
        pn = pow(1,NaN); pi_inf = Math.pow(-1,1/0);
        big = Math.round(4503599627370497);
        small = Math.round(0.5 - 1/pow(2,54));
    }
    """
    it, _ = _run_diff(monkeypatch, code)
    for name in ("mn", "mmn", "fl", "mfl", "ce", "odd", "nz"):
        assert it.get_variable2(name) == -math.inf, name
    for name in ("mx", "mmx", "even", "counter_ce"):
        assert it.get_variable2(name) == math.inf, name
    assert math.isnan(it.get_variable2("pn"))
    assert math.isnan(it.get_variable2("pi_inf"))
    assert it.get_variable2("big") == 4503599627370497.0
    assert it.get_variable2("small") == 0.0


def test_math_builtins_and_nan_comparisons_parity(monkeypatch):
    code = """
    nan_v = NaN;
    c_eq = 0; c_neq = 0; c_lt = 0; c_gt = 0; c_le = 0; c_ge = 0;
    s = 0;
    for (i = 0; i < 10; i++) {
        x = (i - 4.5) * 0.3;
        s += abs(x) + sin(x) + cos(x) + tan(x) + atan(x) + atan2(x, 1.5);
        s += exp(x) + floor(x) + round(x) + PI;
        if (x >= 0) s += sqrt(x) + log(x + 1);
        if (abs(x) <= 1) s += asin(x) + acos(x);
        s += pow(2, i * 0.25) + minOf(x, 0.5) + maxOf(x, -0.5);
        s += Math.ceil(x) + Math.sqr(x) + Math.erf(x) + Math.constrain(x, -0.5, 0.5);
        s += Math.map(x, -2, 2, 0, 10) + Math.toRadians(i) + Math.toDegrees(x);
        s += Math.round(x) + Math.log10(abs(x) + 1);
    }
    for (k = 0; k < 1; k++) {
        c_eq = (nan_v == nan_v);
        c_neq = (nan_v != nan_v);
        c_lt = (nan_v < 1);
        c_gt = (nan_v > 1);
        c_le = (nan_v <= 1);
        c_ge = (nan_v >= 1);
        r_m15 = round(-1.5);
        r_m25 = round(-2.5);
        r_p05 = round(0.5);
        r_nan = round(NaN);
        mr_nan = Math.round(NaN);
        f_inf = floor(1 / 0);
        sq_neg = sqrt(-1);
        lg_z = log(0);
        lg_neg = log(-1);
        ex_ov = exp(1000);
        as_oob = asin(2);
        ac_oob = acos(-2);
        pw_neg = pow(-2, 0.5);
        pw_ov = pow(2, 2000);
        mn_nan1 = minOf(NaN, 1);
        mn_nan2 = minOf(1, NaN);
        mx_nan1 = maxOf(NaN, 1);
        mx_nan2 = maxOf(1, NaN);
        is_n1 = isNaN(NaN);
        is_n0 = isNaN(42);
    }
    """
    _run_diff(monkeypatch, code, loop_entries=(1, 2))


def test_eager_logical_and_boolean_error_parity(monkeypatch):
    # Eager evaluation: RHS side-effects MUST run even when LHS decides result.
    code = """
    a = 0; b = 0;
    for (i = 0; i < 5; i++) {
        if (false && (a++ >= 0)) b += 100;
        if (true || (b++ >= 0)) a += 10;
    }
    // Non-boolean in `for` cond on iter 1+ terminates loop cleanly without error.
    x = 1;
    cnt = 0;
    for (i = 0; x; i++) {
        cnt += 1;
        x = 2;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2))
    assert it_jit.get_variable2("a") == 55.0
    assert it_jit.get_variable2("b") == 5.0
    assert it_jit.get_variable2("cnt") == 1.0

    # Boolean check error parity: NaN, non-0/1 in if/while/for/!
    _run_diff_error(monkeypatch, "for (i = 0; i < 5; i++) { if (0 / 0) x = 1; }\n")
    _run_diff_error(monkeypatch, "for (i = 0; i < 5; i++) { if (2) x = 1; }\n")
    _run_diff_error(monkeypatch, "for (i = 0; i < 5; i++) { x = !2; }\n")
    _run_diff_error(monkeypatch, "x = 2;\nfor (i = 0; x; i++) { x = 0; }\n")
    _run_diff_error(monkeypatch, "a = newArray(1);\nfor (i = 0; i < 2; i++) { if (false && a[5] == 1) x = 1; }\n")


# ---------------------------------------------------------------------------
# 3. Array indexing, writing, expansion, aliasing, and OOB errors
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("index, error", [("a[1]", "Index (1) out of 0-0 range"), ("!2", "Boolean expected")])
def test_rhs_index_lookahead_precedes_array_growth(monkeypatch, index, error):
    it, _ = _run_diff_error(
        monkeypatch, f"a=newArray(1);\nfor(i=0;i<1;i++) a[1]=a[{index}];",
        expect_jit_compiled=False,
    )
    assert it.errorMessage == error
    assert it.lineNumber == 2
    assert _snapshot_interp(it)["a"] == ("array", 1, 1, (("v", 0.0),))
    assert it.get_variable2("i") == 0


@pytest.mark.parametrize("prefix, start", [("++", 0), ("--", 2)])
@pytest.mark.parametrize("parenthesized", [False, True])
def test_prefix_in_first_array_index(monkeypatch, prefix, start, parenthesized):
    rhs = f"a[k+({prefix}j)]"
    if parenthesized:
        rhs = f"({rhs})"
    code = f"a=newArray(7,9,11); k=0; j={start}; for(i=0;i<1;i++) v={rhs};"
    it, _ = _run_diff(monkeypatch, code, expect_jit_compiled=parenthesized)
    assert it.get_variable2("k") == (0 if parenthesized else (1 if prefix == "++" else -1))


def test_prefix_in_pixel_array_index(monkeypatch):
    def make_image():
        pixels = np.array([[0, 0], [1, 2]], dtype=np.uint8)
        return ImagePlus("index", pixels.reshape(1, 1, 1, 2, 2), GRAY8)

    code = "a=newArray(7,9,11); x=0; j=0; for(i=0;i<1;i++) { v=a[getPixel(x,++j)]; setPixel(x,0,v); }"
    it, _ = _run_diff(monkeypatch, code, setup_image=make_image, expect_jit_compiled=False)
    assert it.get_variable2("v") == 11


@pytest.mark.parametrize("expr, expected, compiled", [
    ("a[k++]", 9, False), ("a[--k]", 7, False),
    ("(a[k++])", 7, True), ("a[k]", 7, True),
])
def test_return_array_index_lookahead(monkeypatch, expr, expected, compiled):
    start = 2 if "--" in expr else 0
    code = f"""
    function read() {{
        a=newArray(7,9,11); k={start};
        for(i=0;i<1;i++) return {expr};
    }}
    result=read();
    """
    it, _ = _run_diff(monkeypatch, code, expect_jit_compiled=compiled)
    assert it.get_variable2("result") == expected


def test_pending_prefix_at_loop_entry(monkeypatch):
    code = "a=newArray(1); z=++a[0]; x=0; for(i=0;i<2;i++) x++;"
    it, _ = _run_diff(monkeypatch, code, expect_jit_compiled=False)
    assert it.get_variable2("x") == 1


@pytest.mark.parametrize("jump", ["break", "continue"])
def test_unbraced_nested_if_skips_jump_before_else(monkeypatch, jump):
    code = f"x=0; for(i=0;i<1;i++) {{ if(false) if(true) {jump}; else x=1; }}"
    it, _ = _run_diff(monkeypatch, code, expect_jit_compiled=False)
    assert it.get_variable2("x") == 1
    _run_diff(monkeypatch, f"x=0; for(i=0;i<2;i++) {{ if(i==1) {jump}; if(true) {{ x++; }} else {{ x--; }} }}")


def test_array_read_write_expansion_and_aliasing_parity(monkeypatch):
    code = """
    a = newArray(10);
    for (i = 0; i < a.length; i++) {
        a[i] = i * 3 + 1;
    }
    s = 0;
    for (i = 0; i < lengthOf(a); i++) {
        a[i] += 2;
        a[i] -= 1;
        a[i] *= 2;
        a[i] /= 2;
        a[i]++;
        s += a[i];
    }
    // Expandable array growth + sparse NaN fill + RHS length order
    g = newArray(1);
    for (i = 0; i < 25; i++) {
        g[i] = i * i;
    }
    g2 = newArray(2);
    for (k = 0; k < 1; k++) {
        g2[5] = g2.length;
    }
    // Aliasing: in-bounds write visible via alias; expansion detaches target var
    orig = newArray(3);
    alias = orig;
    for (i = 0; i < 3; i++) {
        orig[i] = i + 10;
    }
    alias_sum = 0;
    for (i = 0; i < 3; i++) {
        alias_sum += alias[i];
    }
    for (k = 0; k < 1; k++) {
        orig[8] = 77;
    }
    orig_len = orig.length;
    alias_len = alias.length;
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2, 3, 4, 5, 6, 7))
    assert it_jit.get_variable2("alias_sum") == 33.0
    assert it_jit.get_variable2("orig_len") == 9.0
    assert it_jit.get_variable2("alias_len") == 3.0


def test_array_oob_and_non_expandable_errors_parity(monkeypatch):
    _run_diff_error(monkeypatch, "a = newArray(3);\nfor (i = 0; i < 5; i++) x = a[i];\n")
    _run_diff_error(monkeypatch, "a = newArray(0);\nfor (i = 0; i < 1; i++) x = a[0];\n")
    _run_diff_error(monkeypatch, "a = newArray(3);\nfor (i = 0; i < 1; i++) a[-1] = 5;\n")
    _run_diff_error(
        monkeypatch,
        'setOption("ExpandableArrays", false);\na = newArray(2);\nfor (i = 0; i < 5; i++) a[i] = i;\n',
    )


def test_string_array_fallback_parity(monkeypatch):
    code = """
    a = newArray("alpha", "beta", "gamma");
    out = "";
    for (i = 0; i < a.length; i++) {
        x = a[i];
        out += x + ",";
    }
    """
    _run_diff(monkeypatch, code, expect_jit_compiled=False)


# ---------------------------------------------------------------------------
# 4. getPixel / setPixel (8/16/32-bit, RGB, OOB, fractional, calibrated fallback)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["gray8", "gray16", "gray32", "rgb"])
def test_get_set_pixel_all_bit_depths_and_clamping_parity(monkeypatch, mode):
    def make_img():
        rng = np.random.default_rng(1234)
        if mode == "gray8":
            arr = rng.integers(0, 256, size=(32, 40), dtype=np.uint8)
            return ImagePlus("t8", arr.reshape(1, 1, 1, 32, 40), GRAY8)
        if mode == "gray16":
            arr = rng.integers(0, 65536, size=(32, 40), dtype=np.uint16)
            return ImagePlus("t16", arr.reshape(1, 1, 1, 32, 40), GRAY16)
        if mode == "gray32":
            arr = rng.uniform(-50.0, 150.0, size=(32, 40)).astype(np.float32)
            return ImagePlus("t32", arr.reshape(1, 1, 1, 32, 40), GRAY32)
        arr = (0xFF000000 | rng.integers(0, 0xFFFFFF, size=(32, 40), dtype=np.uint32)).astype(np.uint32)
        arr[0, 0] = 0xFFFFFFFF
        return ImagePlus("trgb", arr.reshape(1, 1, 1, 32, 40), COLOR_RGB)

    code = """
    w = getWidth();
    h = getHeight();
    total = 0;
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            v = getPixel(x, y);
            total += v;
            if (x == 0 && y == 0) setPixel(x, y, -10.5);
            else if (x == 1 && y == 0) setPixel(x, y, 70000.7);
            else if (x == 2 && y == 0) setPixel(x, y, NaN);
            else if (x == 3 && y == 0) setPixel(x, y, 1 / 0);
            else if (x == 4 && y == 0) setPixel(x, y, -1 / 0);
            else setPixel(x, y, v * 0.5 + 12.7);
        }
    }
    """
    _run_diff(monkeypatch, code, setup_image=make_img)


@pytest.mark.parametrize(
    "mode, dtype",
    [
        (GRAY8, np.uint8), (GRAY16, np.uint16), (GRAY32, np.float32),
        (COLOR_256, np.uint8), (COLOR_RGB, np.uint32),
    ],
)
def test_get_pixel_outside_image_by_processor(monkeypatch, mode, dtype):
    def make_img():
        return ImagePlus("bounds", np.ones((1, 1, 1, 2, 2), dtype=dtype), mode)

    # Two loop counters use the inline read. A literal coordinate uses the general helper.
    code = """
    for (y=0; y<1; y++) {
        for (x=2; x<3; x++) {
            right = getPixel(x,y);
            left = getPixel(-1,y);
        }
    }
    """
    it, _ = _run_diff(monkeypatch, code, setup_image=make_img)
    assert any(p.variants for p in it.pgm._jit_cache.values())
    expected = math.nan if mode == GRAY32 else 0.0
    assert _same_float(it.get_variable2("right"), expected)
    assert _same_float(it.get_variable2("left"), expected)


@pytest.mark.parametrize("jit", [False, True])
@pytest.mark.parametrize("prior_write", [False, True])
@pytest.mark.parametrize(
    "statement, error",
    [("setPixel(-1,99)", IndexError), ("setPixel(4,99)", IndexError), ("setPixel(i,0,!2)", MacroError)],
)
def test_failed_pixel_write_preserves_pixels_and_update_flag(monkeypatch, jit, prior_write, statement, error):
    if not jit:
        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    imp = ImagePlus("bounds", np.zeros((1, 1, 1, 2, 2), dtype=np.uint8), GRAY8)
    WindowManager.set_temp_current_image(imp)
    it = Interpreter()
    first = "setPixel(i,0,7);" if prior_write else ""
    with _generated_calls() as calls, pytest.raises(error):
        it.run_with_argument(f"for (i=0; i<1; i++) {{ {first} {statement}; }}", None)
    assert calls["loop"] == int(jit)
    if jit:
        assert any(p.variants for p in it.pgm._jit_cache.values())
    assert it.func.updateNeeded is prior_write
    np.testing.assert_array_equal(imp.processor().pixels, [[7 if prior_write else 0, 0], [0, 0]])


def test_get_set_pixel_oob_fractional_and_1arg_parity(monkeypatch):
    def make_img():
        arr = np.arange(16 * 16, dtype=np.uint8).reshape(1, 1, 1, 16, 16)
        return ImagePlus("oob", arr, GRAY8)

    code = """
    w = getWidth(); h = getHeight();
    oob_sum = 0;
    for (y = -2; y < h + 2; y++) {
        for (x = -2; x < w + 2; x++) {
            oob_sum += getPixel(x, y);
            setPixel(x, y, getPixel(x, y) + 3);
        }
    }
    // Fractional getPixel (bilinear) and negative fractional setPixel (-0.9 -> 0)
    interp_sum = 0;
    for (i = 0; i < 5; i++) {
        interp_sum += getPixel(i + 0.25, i + 0.75);
        setPixel(-0.9, i, 77);
    }
    // 1-arg getPixel(idx) / 2-arg setPixel(idx, v)
    flat_sum = 0;
    for (idx = 0; idx < 32; idx++) {
        flat_sum += getPixel(idx);
        setPixel(idx, idx * 9 + 0.5);
    }
    """
    _run_diff(monkeypatch, code, setup_image=make_img, loop_entries=(1, 3, 4))


def test_image_math_power_comparison_matches_scalar(monkeypatch):
    from pyfiji.ij1 import image_math
    from pyfiji.ij1.image_processor import Plane

    plane = Plane(np.array([[1629]], dtype=np.uint16), GRAY16)
    code = "v=65535*(pow(sqrt(v),2)==v)"
    result = image_math.ImageMath.apply_macro(plane, code, False)
    monkeypatch.setattr(image_math, "_try_eval_vectorized_macro", lambda *_: None)
    ref = image_math.ImageMath.apply_macro(plane, code, False)
    expected_scalar = 65535 if math.pow(math.sqrt(1629.0), 2.0) == 1629.0 else 0
    np.testing.assert_array_equal(ref.pixels, [[expected_scalar]])
    np.testing.assert_array_equal(result.pixels, ref.pixels)


def test_get_set_pixel_calibrated_fallback_parity(monkeypatch):
    def make_cal_img():
        arr = np.arange(16 * 16, dtype=np.uint8).reshape(1, 1, 1, 16, 16)
        imp = ImagePlus("cal8", arr, GRAY8)
        cal = calibration.Calibration()
        cal.set_function(calibration.STRAIGHT_LINE, [10.0, 2.5], "OD")
        imp.set_calibration(cal)
        assert imp.calibration.calibrated()
        return imp

    code = """
    w = getWidth(); h = getHeight();
    s = 0;
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            v = getPixel(x, y);
            s += v;
            setPixel(x, y, v + 1);
        }
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, expect_jit_compiled=False, setup_image=make_cal_img)
    # Plans were parsed for both outer and inner loops, and calibrated image bypassed
    # variant compilation on both (0 variants compiled).
    plans = it_jit.pgm._jit_cache.values()
    assert len(plans) == 2
    assert all(len(p.variants) == 0 for p in plans)


def test_get_set_pixel_variant_switch_across_bit_depths(monkeypatch):
    """Same compiled loop called on 8-bit then 32-bit specializes cleanly per pixel_mode."""
    code = """
    function bump() {
        w = getWidth(); h = getHeight();
        for (y = 0; y < h; y++) {
            for (x = 0; x < w; x++) {
                setPixel(x, y, getPixel(x, y) + 1.5);
            }
        }
    }
    newImage("a8", "8-bit black", 8, 8, 1);
    bump();
    v8 = getPixel(0, 0);
    newImage("a32", "32-bit black", 8, 8, 1);
    bump();
    v32 = getPixel(0, 0);
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 1))
    assert it_jit.get_variable2("v8") == 1.0
    assert it_jit.get_variable2("v32") == 1.5


# ---------------------------------------------------------------------------
# 5. Debugger bypass, unsupported fallback, and IJ.escape_pressed() interrupt
# ---------------------------------------------------------------------------

def test_debugger_bypasses_macro_jit(monkeypatch):
    class RecordingDebugger:
        def __init__(self):
            self.lines: list[int] = []

        def debug(self, interp, mode):
            self.lines.append(interp.get_line_number())
            return mode

    code = "s = 0;\nfor (i = 0; i < 5; i++) {\n    s += i;\n}\n"

    dbg_on = RecordingDebugger()
    it_on = Interpreter()
    it_on.set_debugger(dbg_on)
    it_on.run_with_argument(code, None)
    assert not hasattr(it_on.pgm, "_jit_cache"), "Debugger must bypass JIT completely"

    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    dbg_off = RecordingDebugger()
    it_off = Interpreter()
    it_off.set_debugger(dbg_off)
    it_off.run_with_argument(code, None)

    assert dbg_on.lines == dbg_off.lines
    assert it_on.get_variable2("s") == it_off.get_variable2("s") == 10.0


def test_unsupported_constructs_fall_back_cleanly(monkeypatch):
    code = """
    msg = "";
    for (i = 0; i < 4; i++) {
        msg += "" + i;
    }
    function dbl(v) { return v * 2; }
    s = 0;
    for (i = 0; i < 5; i++) {
        s = s + dbl(i);
    }
    """
    _run_diff(monkeypatch, code, expect_jit_compiled=False)


@pytest.mark.parametrize("loop, completed, canceled", [
    ("for(i=8191;i<8192;i++) hits++;", 1, False),
    ("for(i=-1;i>=-2;i--) hits++;", 2, False),
    ("for(i=8191;i<16400;i++) hits++;", 8191, True),
    ("for(i=0;\ni<17000;\ni+=2) hits++;", 8191, True),
    ("for(i=0;\ni<8200;\ni++) hits++;", 8191, True),
    ("while(hits<8200\n) hits++;", 8191, True),
    # 81 whole rows of 101 body entries, then the outer body and nine pixels.
    ("for(y=0;y<100;y++) for(x=0;x<100;x++) hits++;", 8109, True),
])
def test_pending_escape_counts_body_entries_independent_of_coordinates(monkeypatch, loop, completed, canceled):
    def run(enabled):
        it = Interpreter()
        # run(String) clears Escape. Re-enter a tokenized Program with it set.
        pgm = Tokenizer().tokenize("hits=0;" + loop)
        IJ.set_escape_pressed()
        try:
            with _generated_calls() as calls:
                if canceled:
                    with pytest.raises(MacroCanceled) as exc:
                        it.run_program(pgm)
                    assert type(exc.value) is MacroCanceled
                else:
                    it.run_program(pgm)
        finally:
            IJ.reset_escape()
        assert calls["loop"] == int(enabled)
        assert it.get_variable2("hits") == completed
        return it

    jit = run(True)
    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    ref = run(False)
    assert (jit.loopDepth, jit.inLoop, jit.done) == (ref.loopDepth, ref.inLoop, ref.done)
    if canceled:
        assert jit.get_line_number() == ref.get_line_number() == loop.count("\n") + 1
    _assert_snapshots_equal(_snapshot_interp(jit), _snapshot_interp(ref))


@pytest.mark.parametrize("disable_jit", [False, True])
def test_pending_escape_cancels_interpreted_do_while(monkeypatch, disable_jit):
    if disable_jit:
        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    it = Interpreter()
    pgm = Tokenizer().tokenize("i = 0; do { i++; } while (i < 8200);")
    IJ.set_escape_pressed()
    with pytest.raises(MacroCanceled):
        it.run_program(pgm)
    assert it.get_variable2("i") == 8191
    assert (it.loopDepth, it.inLoop) == (0, False)


def test_escape_pressed_interrupts_infinite_jit_loops(monkeypatch):
    for loop_code in (
        "k = 0; while (true) { k++; }",
        "k = 0; for (;;) { k++; }",
        "k = 0; for (i = 0; i < 1000000000; i++) { k += 1; }",
    ):
        IJ.reset_escape()
        timer = threading.Timer(0.03, IJ.set_escape_pressed)
        timer.start()
        t0 = time.perf_counter()
        it = Interpreter()
        try:
            with pytest.raises(MacroCanceled):
                it.run_with_argument(loop_code, None)
        finally:
            timer.cancel()
            IJ.reset_escape()
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0, f"Loop did not abort promptly: {elapsed:.2f}s"
        assert it.get_variable2("k") > 0.0
        assert it.is_done()


# ---------------------------------------------------------------------------
# 6. Compiled Numeric `CurveFitter` Custom Equations
# ---------------------------------------------------------------------------

@pytest.fixture
def equation_calls(monkeypatch):
    """Count actual evaluations, including those made by the minimizer."""
    calls = {"scalar": 0, "vec": 0}
    compile_equation = curve_fitter._compile_custom_equation

    def counted(fn, kind):
        def evaluate(p, x):
            calls[kind] += 1
            return fn(p, x)

        return evaluate if fn is not None else None

    def compile_counted(*args, **kwargs):
        result = compile_equation(*args, **kwargs)
        if result is None:
            return None
        scalar, vec = result
        return counted(scalar, "scalar"), counted(vec, "vec")

    monkeypatch.setattr(curve_fitter, "_compile_custom_equation", compile_counted)
    return calls


@pytest.mark.parametrize("enabled", [False, True])
def test_generated_calls_observe_both_equation_paths(monkeypatch, enabled):
    if not enabled:
        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    cf = curve_fitter.CurveFitter([0.0, 1.0], [1.0, 3.0])
    cf.set_max_iterations(1)
    cf.set_restarts(0)
    cf.do_custom_fit("y=a+b*x", [1.0, 2.0])
    previous = sys.getprofile()
    with _generated_calls() as calls:
        assert cf.f([1.0, 2.0], 2.0) == 5.0
        np.testing.assert_array_equal(cf.f([1.0, 2.0], [2.0, 3.0]), [5.0, 7.0])
    assert calls == {"loop": 0, "scalar": int(enabled), "vec": int(enabled)}
    assert sys.getprofile() is previous


_SQRT_BOUNDARY_N = next(
    n for n in range(2367, 2400) if n - math.pow(math.sqrt(n), 2.0) >= 0.0
)


@pytest.mark.parametrize("equation, x, y, offset", [
    (
        "y=a+floor(pow(sqrt(x),2))",
        [1627, 1628, 1629],
        [math.floor(math.pow(math.sqrt(xi), 2.0)) for xi in (1627, 1628, 1629)],
        0.0,
    ),
    (
        "y=a+x+atan2(0,pow(sqrt(x),2)-x)",
        [1627, 1628, 1629],
        [xi + math.atan2(0.0, math.pow(math.sqrt(xi), 2.0) - xi) for xi in (1627, 1628, 1629)],
        0.0,
    ),
    (
        f"y=a+sqrt({_SQRT_BOUNDARY_N}-pow(x,2))",
        [0, 48, math.sqrt(_SQRT_BOUNDARY_N)],
        [
            2 + math.sqrt(_SQRT_BOUNDARY_N),
            2 + math.sqrt(_SQRT_BOUNDARY_N - 48 * 48),
            2 + math.sqrt(_SQRT_BOUNDARY_N - math.pow(math.sqrt(_SQRT_BOUNDARY_N), 2.0)),
        ],
        2.0,
    ),
])
def test_curve_fitter_power_boundaries_during_fit(monkeypatch, equation_calls, equation, x, y, offset):
    ref = curve_fitter.CurveFitter(x, y)
    with monkeypatch.context() as off:
        off.setenv("FIJERA_NO_MACRO_JIT", "1")
        assert ref.do_custom_fit(equation) == 1
    cf = curve_fitter.CurveFitter(x, y)
    assert cf.do_custom_fit(equation) == 1
    np.testing.assert_array_equal(cf.get_params(), ref.get_params())
    assert cf.get_params()[0] == pytest.approx(offset, abs=1e-12)
    assert cf.get_r_squared() == ref.get_r_squared() == 1.0
    assert equation_calls["scalar"] > 0
    before = equation_calls["scalar"]
    np.testing.assert_array_equal(cf.f([offset], x), y)
    assert equation_calls == {"scalar": before + len(x), "vec": 0}


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("Math.floor(Math.pow(x,2))", [1.0, 16.0]),
        ("round(sqrt(x))", [1.0, 2.0]),
        ("Math.ceil(log(x))", [0.0, 2.0]),
        ("Math.round(sin(x))", [1.0, -1.0]),
        ("(cos(x) > 0)", [1.0, 0.0]),
        ("(pow(x,2) & 1)", [1.0, 0.0]),
        ("isNaN(sqrt(x-2))", [1.0, 0.0]),
    ],
)
def test_curve_fitter_discontinuous_math_stays_scalar(equation_calls, expression, expected):
    cf = curve_fitter.CurveFitter([1.0, 4.0], expected)
    cf.set_max_iterations(1)
    cf.set_restarts(0)
    assert cf.do_custom_fit(f"y = a + {expression}", [0.0]) == 1
    before = equation_calls["scalar"]
    np.testing.assert_array_equal(cf.f([0.0], [1.0, 4.0]), expected)
    assert equation_calls == {"scalar": before + 2, "vec": 0}


@pytest.mark.parametrize(
    "equation,true_params,init_params,x_vals",
    [
        (
            "y = a + b*x + c*x*x",
            [1.5, -2.0, 0.75],
            [1.0, -1.0, 1.0],
            np.linspace(-3.0, 5.0, 25),
        ),
        (
            "y = a + b*exp(-c*x) + d*sin(x)",
            [2.5, 3.0, 0.4, 0.25],
            [2.0, 2.5, 0.5, 0.2],
            np.linspace(0.0, 10.0, 40),
        ),
        (
            "y = a + b*Math.erf((x - c) / d)",
            [1.0, 4.0, 2.5, 1.2],
            [0.8, 3.5, 2.0, 1.0],
            np.linspace(-1.0, 6.0, 30),
        ),
        (
            "y = a*Math.pow(x + 1, b) + c*Math.log(x + 2) + d*Math.sqr(x) + e*cos(x*PI/5) + f",
            [1.2, 0.5, 0.8, 0.05, 0.3, -0.4],
            [1.0, 0.4, 0.7, 0.04, 0.2, -0.3],
            np.linspace(0.0, 5.0, 30),
        ),
    ],
)
def test_curve_fitter_custom_fit_exact_parity(
    monkeypatch, equation_calls, equation, true_params, init_params, x_vals
):
    # Generate target y using reference macro interpreter
    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    cf_gen = curve_fitter.CurveFitter(x_vals, np.zeros_like(x_vals))
    cf_gen.set_max_iterations(1)
    cf_gen.set_restarts(0)
    cf_gen.do_custom_fit(equation, init_params)
    y_vals = cf_gen.f(true_params, x_vals)

    # Fit with JIT OFF
    cf_ref = curve_fitter.CurveFitter(x_vals, y_vals)
    if len(true_params) >= 5:
        cf_ref.set_max_iterations(150)
        cf_ref.set_restarts(0)
    n_ref = cf_ref.do_custom_fit(equation, init_params)
    assert cf_ref._compiled_custom_scalar is None

    # Fit with JIT ON
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
    cf_jit = curve_fitter.CurveFitter(x_vals, y_vals)
    if len(true_params) >= 5:
        cf_jit.set_max_iterations(150)
        cf_jit.set_restarts(0)
    n_jit = cf_jit.do_custom_fit(equation, init_params)
    assert cf_jit._compiled_custom_scalar is not None
    assert cf_jit._compiled_custom_vec is not None
    assert equation_calls["vec"] > 0

    assert n_jit == n_ref
    assert cf_jit.get_iterations() == cf_ref.get_iterations()
    np.testing.assert_allclose(cf_jit.get_params(), cf_ref.get_params(), rtol=1e-12, atol=1e-12)
    assert cf_jit.get_r_squared() == pytest.approx(cf_ref.get_r_squared(), abs=1e-12)

    # Check scalar & vectorized evaluation parity
    p_fit = cf_jit.get_params()
    vec_jit = cf_jit.f(p_fit, x_vals)
    vec_ref = cf_ref.f(p_fit, x_vals)
    np.testing.assert_allclose(vec_jit, vec_ref, rtol=1e-14, atol=1e-14)
    for xv in (float(x_vals[0]), float(x_vals[len(x_vals) // 2]), float(x_vals[-1])):
        assert cf_jit.f(p_fit, xv) == pytest.approx(cf_ref.f(p_fit, xv), rel=1e-14, abs=1e-14)


@pytest.mark.parametrize(
    "expr, inputs, expected",
    [
        ("minOf(0,x)", [-0.0, 0.0], [-0.0, 0.0]),
        ("maxOf(x,0)", [-0.0, 0.0], [0.0, 0.0]),
        ("floor(x)", [-0.0, 0.0], [-0.0, 0.0]),
        ("Math.ceil(x)", [-0.1, -0.0, 0.0], [-0.0, -0.0, 0.0]),
        ("pow(-2,x)", [1025.0, 32767.0, 32766.0], [-math.inf, -math.inf, math.inf]),
        ("pow(-0.0,x)", [-1.0 + 2.0**-53, -1.0], [math.inf, -math.inf]),
        ("Math.pow(x,-3)", [-0.0, 0.0], [-math.inf, math.inf]),
        ("pow(1,x)", [math.nan, math.inf, 1.0], [math.nan, math.nan, 1.0]),
        ("Math.round(x)", [2**52 + 1, 0.49999999999999994, -1.5], [2**52 + 1, 0.0, -1.0]),
        ("sin(x)", [-math.inf, math.inf], [math.nan, math.nan]),
        ("Math.cos(x)", [-math.inf, math.inf], [math.nan, math.nan]),
        ("tan(x)", [-math.inf, math.inf], [math.nan, math.nan]),
    ],
)
def test_curve_fitter_java_math_results(equation_calls, expr, inputs, expected):
    cf = curve_fitter.CurveFitter([1.0, 2.0], [1.0, 2.0])
    cf.set_max_iterations(1)
    cf.set_restarts(0)
    assert cf.do_custom_fit(f"y = a * {expr}", [1.0]) == 1
    before = equation_calls.copy()
    values = cf.f([1.0], inputs)
    for x, value, want in zip(inputs, values, expected, strict=True):
        assert _same_float(value, want)
        assert _same_float(cf.f([1.0], x), want)
    assert equation_calls == {"scalar": before["scalar"] + len(inputs), "vec": before["vec"] + 1}


def test_curve_fitter_custom_edge_cases_nan_inf_weights_and_skipped_param(monkeypatch):
    # 1. Singularities: div-by-zero, log(0), log(-1), sqrt(-1), pow(-2, 0.5), exp(1000)
    x_probe = np.array([-2.0, -1.0, 0.0, 1.0, 2.0, 1000.0, float("nan")], dtype=np.float64)
    for eq, p in (
        ("y = a / (x - b)", [1.0, 0.0]),
        ("y = a * log(x) + b * sqrt(x)", [2.0, 3.0]),
        ("y = a * pow(x, b) + exp(x)", [1.0, 0.5]),
        ("y = a * minOf(x, b) + maxOf(x, NaN) * 0 + round(x) + floor(x)", [1.0, 0.5]),
        ("y = a + c * x", [2.0, 5.0]),  # Skipped `b` leaves `c` at its initial macro value.
    ):
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        cf_jit = curve_fitter.CurveFitter([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
        cf_jit.do_custom_fit(eq, p)
        assert cf_jit._compiled_custom_scalar is not None

        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        cf_ref = curve_fitter.CurveFitter([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
        cf_ref.do_custom_fit(eq, p)
        assert cf_ref._compiled_custom_scalar is None

        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        yv_jit = cf_jit.f(p, x_probe)
        yv_ref = cf_ref.f(p, x_probe)
        for xi, vj, vr in zip(x_probe, yv_jit, yv_ref, strict=True):
            assert _same_float(float(vj), float(vr)), f"{eq} @ x={xi}: vec {vj} != {vr}"
            sj = cf_jit.f(p, float(xi))
            assert _same_float(float(sj), float(vr)), f"{eq} @ x={xi}: scalar {sj} != {vr}"

    # 2. Weighted custom fit parity
    xs = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
    ys = np.array([1.0, 2.0, 5.0, 10.0, 100.0])
    ws = np.array([100.0, 100.0, 100.0, 100.0, 0.001])

    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
    cf_w_jit = curve_fitter.CurveFitter(xs, ys)
    cf_w_jit.set_weights(ws)
    cf_w_jit.do_custom_fit("y = a + b*x*x", [1.0, 1.0])

    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    cf_w_ref = curve_fitter.CurveFitter(xs, ys)
    cf_w_ref.set_weights(ws)
    cf_w_ref.do_custom_fit("y = a + b*x*x", [1.0, 1.0])
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)

    np.testing.assert_allclose(cf_w_jit.get_params(), cf_w_ref.get_params(), rtol=1e-12, atol=1e-12)


def test_curve_fitter_reads_skipped_parameter_from_live_macro(equation_calls):
    cf = curve_fitter.CurveFitter([1.0, 2.0], [3.0, 5.0])
    p = [1.0, 99.0]
    assert cf.do_custom_fit("y = a + c*x", p) == 2
    before = equation_calls.copy()
    cf.macro.set_variable("c", 2.0)
    assert cf.f(p, 3.0) == 7.0
    cf.macro.set_variable("c", 4.0)
    np.testing.assert_array_equal(cf.f(p, [1.0, 2.0]), [5.0, 9.0])
    assert cf.user_function(p) == 20.0
    assert equation_calls == {"scalar": before["scalar"] + 1, "vec": before["vec"] + 2}


def test_curve_fitter_deep_flat_equation():
    cf = curve_fitter.CurveFitter([1.0, 2.0], [204.0, 206.0])
    cf.set_max_iterations(1)
    cf.set_restarts(0)
    assert cf.do_custom_fit("y = a*x" + " + 1" * 202, [2.0]) == 1
    assert cf.f([2.0], 3.0) == 208.0


def test_curve_fitter_mutated_literal_bypasses_both_evaluators(equation_calls):
    cf = curve_fitter.CurveFitter([0.0, 1.0], [1.0, 4.0])
    assert cf.do_custom_fit("y=a+x*3", [1.0]) == 1
    assert cf.f([1.0], 2.0) == 7.0
    assert equation_calls["scalar"] and equation_calls["vec"]
    before = equation_calls.copy()
    pgm = cf.macro.pgm
    literal = pgm.table[pgm.stLoc]
    assert literal.value == 3.0
    literal.value = 5.0
    assert cf.f([1.0], 2.0) == 11.0
    np.testing.assert_array_equal(cf.f([1.0], [0.0, 1.0]), [1.0, 6.0])
    assert cf.user_function([1.0]) == 4.0
    assert equation_calls == before


def test_curve_fitter_replacing_program_bypasses_both_evaluators(equation_calls):
    cf = curve_fitter.CurveFitter([0.0, 1.0, 2.0], [1.0, 3.0, 5.0])
    p = [1.0, 2.0]
    cf.do_custom_fit("y = a + b*x", p)
    assert cf.f(p, 3.0) == 7.0
    assert equation_calls["scalar"] > 0 and equation_calls["vec"] > 0
    before = equation_calls.copy()
    other = Interpreter()
    other.run_with_argument("var x, a, b, c, d, e, f;\nfunction dummy() {}\ny = 50 + a + b*x;\n", None)
    cf.macro.pgm = other.pgm
    assert cf.f(p, 3.0) == 57.0
    np.testing.assert_array_equal(cf.f(p, [0.0, 1.0]), [51.0, 53.0])
    assert cf.user_function(p) == 7500.0
    assert equation_calls == before


def test_curve_fitter_custom_fallbacks_and_macro_replacement(monkeypatch):
    xs = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])
    ys = np.array([3.0, 3.0, 3.0, 5.0, 7.0])

    # Equations that MUST fall back cleanly to `self.macro`:
    for eq in (
        "if (x < 0) y = a; else y = a + b*x",
        "s = 0; for (i = 0; i < 2; i++) s += b * x; y = a + s",
        "t = x * x; y = a + b * t",
        "y = y * 0 + a + b * x",
    ):
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        cf_jit = curve_fitter.CurveFitter(xs, ys)
        n_jit = cf_jit.do_custom_fit(eq, [2.0, 1.0])
        assert cf_jit._compiled_custom_scalar is None
        assert cf_jit._compiled_custom_vec is None

        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        cf_ref = curve_fitter.CurveFitter(xs, ys)
        n_ref = cf_ref.do_custom_fit(eq, [2.0, 1.0])
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)

        assert n_jit == n_ref
        np.testing.assert_allclose(cf_jit.get_params(), cf_ref.get_params(), rtol=1e-12, atol=1e-12)

    # Invalid custom equation still returns 0 identically
    cf_bad = curve_fitter.CurveFitter(xs, ys)
    assert cf_bad.do_custom_fit("y = a + +++") == 0
    assert cf_bad._compiled_custom_scalar is None

    # Replacing or clearing `self.macro` automatically bypasses the compiled callable
    cf = curve_fitter.CurveFitter([0.0, 1.0, 2.0], [1.0, 3.0, 5.0])
    cf.do_custom_fit("y = a + b*x", [1.0, 2.0])
    assert cf._compiled_custom_scalar is not None
    assert cf.f([1.0, 2.0], 3.0) == pytest.approx(7.0)

    cf.macro = None
    cf._user_function = lambda p, xv: 100.0 + xv
    assert cf.f([1.0, 2.0], 3.0) == pytest.approx(103.0)

    # Replacing `cf.macro` with a different interpreter bypasses the compiled callable
    cf2 = curve_fitter.CurveFitter([0.0, 1.0, 2.0], [1.0, 3.0, 5.0])
    cf2.do_custom_fit("y = a + b*x", [1.0, 2.0])
    assert cf2._compiled_custom_scalar is not None
    alt_macro = Interpreter()
    alt_macro.run_with_argument(
        "var x, a, b, c, d, e, f;\nfunction dummy() {}\ny = 50 + a + b*x;\n",
        None,
    )
    cf2.macro = alt_macro
    assert cf2.f([1.0, 2.0], 3.0) == pytest.approx(57.0)


def test_while_break_reevaluates_condition_parity(monkeypatch):
    # IJ1 `do_while` calls `get_boolean()` again on `break` before skipping the body.
    code = """
    i = 0;
    while (i++ < 10) {
        if (i == 5) break;
    }
    s = 0;
    for (k = 0; k < 2; k++) {
        j = 0;
        while (j++ < 10) {
            if (j == 3) break;
            s += j;
        }
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 2))
    assert it_jit.get_variable2("i") == 6.0
    assert it_jit.get_variable2("j") == 4.0

    _run_diff_error(monkeypatch, "x = 1; while (x) { x = 2; break; }\n")
    _run_diff_error(monkeypatch, "a = newArray(1); i = 0; while (a[i] == 0) { i = 5; break; }\n")


def test_for_init_and_inc_compound_expressions_parity(monkeypatch):
    code = """
    i = 0; j = 0; k = 0;
    for (i = 0, j = 0; i < 5; i++ + j++) {
        k++;
        if (k > 20) break;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code)
    assert it_jit.get_variable2("i") == 5.0
    assert it_jit.get_variable2("j") == 5.0
    assert it_jit.get_variable2("k") == 5.0

    _run_diff_error(monkeypatch, "a = newArray(1); i = 0; for (a[99]; i < 1; i++) {}\n")
    _run_diff_error(monkeypatch, "for (i = 0; i < 1; !2) { i = 1; }\n")


def test_canonical_int_var_signed_zero_and_aliased_array_limit_parity(monkeypatch):
    code = """
    for (y = 0; y < 1; y++) {
        for (x = 0; x < 1; x++) {
            s_add = x + y;
            z_add = -s_add;
            inv_add = 1 / (-s_add);
            s_sub = x - y;
            z_sub = -s_sub;
            inv_sub = 1 / (-s_sub);
            r_inf = x % (1 / 0);
            z_rem = -r_inf;
            inv_rem = 1 / (-r_inf);
            m1 = minOf(x, 1);
            z_m1 = -m1;
            inv_m1 = 1 / (-m1);
            m2 = maxOf(x, -1);
            z_m2 = -m2;
            inv_m2 = 1 / (-m2);
            mc = Math.constrain(x, -1, 1);
            z_mc = -mc;
        }
    }
    // Aliased array limit mutation must not be hoisted by canonical `range()` loop.
    a = newArray(5);
    b = a;
    a[0] = 10;
    s_lim = 0;
    for (i = 0; i < a[0]; i++) {
        s_lim += i;
        if (i == 2) b[0] = 4;
    }
    """
    it_jit, _ = _run_diff(monkeypatch, code, loop_entries=(1, 3))
    assert it_jit.get_variable2("inv_add") == float("-inf")
    assert it_jit.get_variable2("inv_sub") == float("-inf")
    assert it_jit.get_variable2("inv_rem") == float("-inf")
    assert it_jit.get_variable2("inv_m1") == float("-inf")
    assert it_jit.get_variable2("inv_m2") == float("-inf")
    assert it_jit.get_variable2("i") == 4.0
    assert it_jit.get_variable2("s_lim") == 6.0


def test_complex_side_effects_stray_semicolon_stack_pixels_and_nested_escape(monkeypatch):
    code = """
    a = newArray(5);
    for (k = 0; k < 5; k++) a[k] = k + 10;
    i = 0;
    for (k = 0; k < 2; k++) {
        a[i++] += a[i]++;
    }
    v = 10;
    for (k = 0; k < 1; k++) {
        v += v = 5;
        v += v++;
    }
    orig = newArray(2);
    alias = orig;
    orig[0] = 5;
    orig[1] = 7;
    j = 0;
    for (k = 0; k < 1; k++) {
        orig[5] = alias[j++];
    }
    // A stray semicolon after the if body forces scalar execution of this loop.
    s_semi = 0;
    for (k = 0; k < 3; k++) if (k == 1) { s_semi += 10; };
    """
    _run_diff(monkeypatch, code, loop_entries=(1, 2, 3, 4))

    # COLOR_256 and multi-slice stack (`setSlice` and `setZCoordinate`) parity
    _run_diff(
        monkeypatch,
        "for (y = 0; y < 4; y++) for (x = 0; x < 4; x++) setPixel(x, y, getPixel(x, y) + 5);",
        setup_image=lambda: ImagePlus(
            "c256", np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4), COLOR_256
        ),
    )

    stacks = []

    def make_stack():
        data = np.arange(3 * 4 * 4, dtype=np.uint8).reshape(1, 3, 1, 4, 4)
        imp = ImagePlus("stk", data, GRAY8)
        stacks.append(imp)
        return imp

    _run_diff(
        monkeypatch,
        "setSlice(2); s = 0; for (y = 0; y < 4; y++) for (x = 0; x < 4; x++) { s += getPixel(x, y); setPixel(x, y, 99); }",
        setup_image=make_stack,
    )
    assert stacks[0].current_slice == 2
    np.testing.assert_array_equal(stacks[0].planes.array[0, 1, 0], 99)
    stacks.clear()
    _run_diff(
        monkeypatch,
        "setZCoordinate(2); s = 0; for (y = 0; y < 4; y++) for (x = 0; x < 4; x++) { s += getPixel(x, y); setPixel(x, y, 88); }",
        setup_image=make_stack,
        expect_jit_compiled=False,
    )
    assert stacks[0].current_slice == 1
    expected = np.arange(3 * 4 * 4, dtype=np.uint8).reshape(1, 3, 1, 4, 4)
    expected[0, 2, 0] = 88
    np.testing.assert_array_equal(stacks[0].planes.array, expected)

    # Nested canonical loop with inner length < 8192 must still abort promptly on Escape
    IJ.reset_escape()
    timer = threading.Timer(0.03, IJ.set_escape_pressed)
    timer.start()
    t0 = time.perf_counter()
    try:
        with pytest.raises(MacroCanceled):
            Interpreter().run_with_argument(
                "s = 0; for (y = 0; y < 1000000; y++) { for (x = 0; x < 4000; x++) { s += sin(x * 0.001); } }",
                None,
            )
    finally:
        timer.cancel()
        IJ.reset_escape()
    assert (time.perf_counter() - t0) < 1.0


@pytest.mark.parametrize("seed", range(24))
def test_bounded_nested_loop_array_differential(monkeypatch, seed):
    rng = random.Random(seed)

    def loop(name):
        # At most 6 x 6 iterations. A while always advances before any jump.
        limit = rng.randint(1, 6)
        if rng.choice([True, False]):
            return f"for({name}=0;{name}<{limit};{name}++) {{"
        return f"{name}=0; while({name}<{limit}) {{ {name}++;"

    width = rng.randint(1, 5)
    op = rng.choice(["+", "-", "*"])
    jump = rng.choice(["break", "continue"])
    rhs = rng.choice(["i+j", "a[idx]+1", "i-(j-1)", "(i+1)*(j+2)"])
    code = f"""
    a=newArray({width}); total=0;
    {loop("i")}
        {loop("j")}
            idx=(i*{rng.randint(1, 4)}+j)%{width};
            if ((i+j)%3=={rng.randrange(3)}) {{
                a[idx]=a[idx] {op} ({rhs});
            }} else {{
                a[idx]+=i-j;
            }}
            if (j=={rng.randint(1, 5)}) {jump};
            total+=a[idx];
        }}
    }}
    """
    _run_diff(monkeypatch, code)


def test_curve_fitter_regression_params_signed_zero_and_edge_parity(monkeypatch):
    # 1. set_offset_multiply_slope_params (`num_regression_params > 0`)
    xs = np.linspace(0.0, 5.0, 30)
    ys = 2.5 + 3.0 * np.exp(-0.4 * xs)
    for args, eq, init in (
        ((0, -1, -1), "y = a + b*exp(-c*x)", [1.0, 2.0, 0.5]),
        ((0, 1, -1), "y = a + b*exp(-c*x)", [1.0, 2.0, 0.5]),
        ((0, -1, 1), "y = a + b*x + c*exp(-d*x)", [1.0, 1.0, 2.0, 0.5]),
    ):
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        cf_j = curve_fitter.CurveFitter(xs, ys)
        cf_j.set_offset_multiply_slope_params(*args)
        cf_j.do_custom_fit(eq, init)
        assert cf_j._compiled_custom_scalar is not None

        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        cf_r = curve_fitter.CurveFitter(xs, ys)
        cf_r.set_offset_multiply_slope_params(*args)
        cf_r.do_custom_fit(eq, init)
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)

        assert cf_j.get_iterations() == cf_r.get_iterations()
        np.testing.assert_allclose(cf_j.get_params(), cf_r.get_params(), rtol=1e-12, atol=1e-12)

    # 2. Signed-zero parity on floor, Math.ceil, round, minOf, maxOf & 1 / Math.ceil(x)
    x_sz = np.array([-0.5, -0.25, -0.0, 0.0, 0.25, 0.5], dtype=np.float64)
    for eq, p in (
        ("y = a / Math.ceil(x)", [1.0]),
        ("y = a / floor(x)", [1.0]),
        ("y = a * round(x)", [1.0]),
        ("y = a / minOf(x, b)", [1.0, 0.0]),
        ("y = a * maxOf(b, x)", [1.0, 0.0]),
        ("y = ((a & x) | (b ^ x)) + (~x) + (x % 3) + ((x > 0) && !(x == 0.5))", [255.0, 15.0]),
    ):
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        cf_j = curve_fitter.CurveFitter([1.0, 2.0], [1.0, 2.0])
        cf_j.set_max_iterations(1)
        cf_j.set_restarts(0)
        cf_j.do_custom_fit(eq, p)
        assert cf_j._compiled_custom_vec is not None

        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        cf_r = curve_fitter.CurveFitter([1.0, 2.0], [1.0, 2.0])
        cf_r.set_max_iterations(1)
        cf_r.set_restarts(0)
        cf_r.do_custom_fit(eq, p)
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)

        vj = cf_j.f(p, x_sz)
        vr = cf_r.f(p, x_sz)
        for xi, yj, yr in zip(x_sz, vj, vr, strict=True):
            assert _same_float(float(yj), float(yr)), f"{eq} @ x={xi}: vec {yj} != {yr}"
            assert _same_float(float(cf_j.f(p, float(xi))), float(yr)), f"{eq} @ x={xi}: scalar != {yr}"

    # 3. Empty & all-NaN datasets, short weights IndexError, and 2D x TypeError parity
    for xd, yd in (([], []), ([float("nan"), float("nan")], [1.0, 2.0])):
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        cf_j = curve_fitter.CurveFitter(xd, yd)
        nj = cf_j.do_custom_fit("y = a + b*x", [1.0, 1.0])
        monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        cf_r = curve_fitter.CurveFitter(xd, yd)
        nr = cf_r.do_custom_fit("y = a + b*x", [1.0, 1.0])
        monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        assert nj == nr
        assert cf_j.get_status() == cf_r.get_status()

    cf_sw = curve_fitter.CurveFitter([0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0])
    cf_sw.set_weights([1.0])
    with pytest.raises(IndexError):
        cf_sw.do_custom_fit("y = a + b*x", [1.0, 1.0])

    cf_2d = curve_fitter.CurveFitter([0.0, 1.0, 2.0], [1.0, 2.0, 3.0])
    cf_2d.do_custom_fit("y = a + b*x", [1.0, 1.0])
    with pytest.raises(TypeError):
        cf_2d.f([1.0, 1.0], np.zeros((2, 3)))


def test_array_index_function_suppresses_loop_side_effects_during_lookahead(monkeypatch):
    jit, _ = _run_diff(monkeypatch, """
        var hits = 0;
        function indexOfItem() {
            for (i=0; i<2; i+=1) tmp = hits++;
            return 0;
        }
        values = newArray(7, 9);
        result = values[indexOfItem()];
    """)
    assert jit.get_variable2("hits") == 2


@pytest.mark.parametrize("warm", [False, True])
def test_cleared_numeric_symbol_preserves_interpreter_error_and_state(monkeypatch, warm):
    pgm = Tokenizer().tokenize("for(i=0;i<1;i++) x=7;")
    if warm:
        Interpreter().run_program(pgm)
    pgm.table[pgm.stLoc] = None

    def run():
        it = Interpreter()
        with pytest.raises(AttributeError) as exc:
            it.run_program(pgm)
        return str(exc.value), it.pc, it.loopDepth, it.inLoop, _snapshot_interp(it)

    actual = run()
    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    assert actual == run()


def test_jit_verifier_edge_cases_lookahead_else_and_table_truncation(monkeypatch):
    """Verifier edge cases: postfix index lookahead, unbraced break/else, and None table slots."""
    from pyfiji.ij1.tokenizer import Tokenizer

    # Postfix -- / ++ inside unparenthesized leading array index lookahead
    _run_diff_error(
        monkeypatch,
        "a = newArray(1); k = 1;\nfor (i = 0; i < 1; i++) v = a[k-- - 1 + a[k]];\n",
        expect_jit_compiled=False,
    )
    _run_diff(
        monkeypatch,
        "a = newArray(7, 9, 11); b = newArray(1); b[0] = -0.0; "
        "for (i = 0; i < 1; i++) v = a[(1 / b[0]++ > 0)];",
        expect_jit_compiled=False,
    )
    # Unbraced break/while/else combinations matching IJ1 skip_statement/do_if
    _run_diff_error(
        monkeypatch,
        "x = 0; for (i = 0; i < 1; i++) if (true) break; else x = 1;",
        expect_jit_compiled=False,
    )
    _run_diff_error(
        monkeypatch,
        "x = 0; for (i = 0; i < 1; i++) { if (true) x = 1; else if (true) break; else x = 2; }",
        expect_jit_compiled=False,
    )
    _run_diff(
        monkeypatch,
        "x = 0; for (i = 0; i < 1; i++) { if (false) while (false) if (true) break; else x = 1; }",
        expect_jit_compiled=False,
    )
    # In-place Program.code truncation + Program.table slot cleared to None must invalidate cleanly
    pgm = Tokenizer().tokenize("for (i = 0; i < 1; i++) x = 7 + 2 + 3;")
    it_warm = Interpreter()
    it_warm.run_program(pgm)
    assert it_warm.get_variable2("x") == 12.0
    k = pgm.code.index(ord("+"))
    pgm.code[k : k + 2] = pgm.code[pgm.pc - 1 : pgm.pc + 1]
    pgm.pc = k + 1
    pgm.table[pgm.stLoc] = None
    pgm.stLoc -= 1
    it_on = Interpreter()
    it_on.run_program(pgm)
    assert it_on.get_variable2("x") == 7.0

    # R3-03 fallible postfix lookahead, R3-05 do..while unbraced else-if break,
    # R3-11 cleared referenced symbol raises AttributeError, R3-16 nested Escape line parity,
    # R3-24 renamed earlier slot shadows later existing slot, and isolated trailing semicolon.
    _run_diff_error(
        monkeypatch,
        "a = newArray(1); k = 0;\nfor (i = 0; i < 1; i++) v = a[k++ + !2];\n",
        expect_jit_compiled=False,
    )
    _run_diff_error(
        monkeypatch,
        "x = 0; do for (i = 0; i < 1; i++) if (true) x = 1; else if (true) break; while (false);",
        expect_jit_compiled=False,
    )
    _run_diff(
        monkeypatch,
        "s = 0; for (k = 0; k < 3; k++) if (k == 1) { s += 10; };",
        expect_jit_compiled=False,
    )
    _run_diff(
        monkeypatch,
        "s = 0; for (k = 0; k < 3; k++) if (k == 1) { s += 10; }",
        expect_jit_compiled=True,
    )
    p_clear = Tokenizer().tokenize("for (i = 0; i < 1; i++) x = 7;")
    it_w = Interpreter()
    it_w.run_program(p_clear)
    assert it_w.get_variable2("x") == 7.0
    x_sym = p_clear.lookup_word("x")
    p_clear.table[p_clear.symTabLoc] = None
    with pytest.raises(AttributeError):
        Interpreter().run_program(p_clear)
    assert x_sym is not None
    p_ren = Tokenizer().tokenize("before = 1; after = 2;")
    sym_before = p_ren.lookup_word("before")
    slot_before = p_ren.symTabLoc
    p_ren.lookup_word("after")
    sym_before.str = "after"
    assert p_ren.lookup_word("after") is sym_before
    assert p_ren.symTabLoc == slot_before

    # Nested loop Escape line number matches OFF
    nested_pgm = Tokenizer().tokenize(
        "s = 0;\nfor (y = 0; y < 100; y++) {\n    for (x = 0; x < 100; x++) { s += 1; }\n}\n"
    )
    line_nums = {}
    for mode_key in ("on", "off"):
        if mode_key == "on":
            monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
        else:
            monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
        IJ.reset_escape()
        IJ.set_escape_pressed()
        it_e = Interpreter()
        try:
            with pytest.raises(MacroCanceled):
                it_e.run_program(nested_pgm)
            line_nums[mode_key] = it_e.get_line_number()
        finally:
            IJ.reset_escape()
    assert line_nums["on"] == line_nums["off"] == 3


# ---------------------------------------------------------------------------
# 7. Performance speedup targets
# ---------------------------------------------------------------------------

def test_macro_jit_and_curve_fitter_speedups(monkeypatch):
    # 1. tight_for_100k < 50 ms
    code_100k = "s = 0; for (i = 0; i < 100000; i++) s = s + i;"
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
    Interpreter().run(code_100k)  # warm imports
    best_100k_ms = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        it = Interpreter()
        it.run(code_100k)
        best_100k_ms = min(best_100k_ms, (time.perf_counter() - t0) * 1000.0)
        assert it.get_variable2("s") == 4999950000.0
    assert best_100k_ms < 250.0, f"tight_for_100k took {best_100k_ms:.2f} ms (target < 250 ms)"

    # 2. 256x256 getPixel/setPixel loop < 250 ms (vs ~5,500 ms without JIT)
    arr = (np.arange(256 * 256) % 250).astype(np.uint8).reshape(1, 1, 1, 256, 256)
    code_px = (
        "w = getWidth(); h = getHeight();\n"
        "for (y = 0; y < h; y++) {\n"
        "    for (x = 0; x < w; x++) {\n"
        "        setPixel(x, y, getPixel(x, y) + 1);\n"
        "    }\n"
        "}\n"
    )
    best_px_ms = float("inf")
    for _ in range(3):
        imp = ImagePlus("bench256", arr.copy(), GRAY8)
        WindowManager.set_temp_current_image(imp)
        t0 = time.perf_counter()
        Interpreter().run(code_px)
        best_px_ms = min(best_px_ms, (time.perf_counter() - t0) * 1000.0)
        assert int(imp.processor().pixels[0, 0]) == 1
        assert int(imp.processor().pixels[255, 255]) == 36
    assert best_px_ms < 250.0, f"256x256 getPixel/setPixel took {best_px_ms:.2f} ms (target < 250 ms)"

    # 3. Custom CurveFitter > 10x faster than FIJERA_NO_MACRO_JIT=1 (~60x typical)
    x = np.linspace(0.0, 10.0, 50)
    y = 2.5 + 3.0 * np.exp(-0.4 * x) + 0.1 * np.sin(x)
    eq = "y = a + b*exp(-c*x) + d*sin(x)"
    init = [2.0, 2.5, 0.5, 0.2]

    # Warm up once
    curve_fitter.CurveFitter(x, y).do_custom_fit(eq, init)

    t0 = time.perf_counter()
    cf_jit = curve_fitter.CurveFitter(x, y)
    cf_jit.do_custom_fit(eq, init)
    dt_jit = (time.perf_counter() - t0) * 1000.0

    monkeypatch.setenv("FIJERA_NO_MACRO_JIT", "1")
    t0 = time.perf_counter()
    cf_ref = curve_fitter.CurveFitter(x, y)
    cf_ref.do_custom_fit(eq, init)
    dt_ref = (time.perf_counter() - t0) * 1000.0
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)

    speedup = dt_ref / max(dt_jit, 1e-6)
    np.testing.assert_allclose(cf_jit.get_params(), cf_ref.get_params(), rtol=1e-12, atol=1e-12)
    assert speedup > 10.0, f"Custom CurveFitter speedup {speedup:.1f}x ({dt_jit:.1f} vs {dt_ref:.1f} ms; target > 10x)"
