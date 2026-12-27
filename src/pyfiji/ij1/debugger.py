"""TRANSCRIPTION — ij/macro/Debugger.java, the headless macro debugger protocol.

`Debugger.java:1-10` declares the debug-mode constants and the single
`debug(Interpreter interp, int mode)` hook invoked on statement/line transitions in
`Interpreter.doStatement:271-274`.

PyFiji keeps the ij1 constant names (`NOT_DEBUGGING`, `STEP`, `TRACE`, `FAST_TRACE`,
`RUN_TO_COMPLETION`) and adds `RUN_TO_EXPRESSION = 5` alongside `RUN_TO_CARET = 6` for
conditional-expression runs. `MacroDebugger` implements the `Debugger` interface
synchronously and headless-safely — driving step, trace, fast-trace, run-to-completion,
run-to-caret, run-to-expression, and line breakpoints via callbacks, iterators/generators,
or scripted command sequences without spawning background GUI threads.
"""
from __future__ import annotations

import inspect
import math
import time
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from pyfiji.ij1 import variable as variable_module

#: `Debugger.java:5-6` + `RUN_TO_EXPRESSION` / `RUN_TO_CARET` mode constants.
NOT_DEBUGGING = 0
STEP = 1
TRACE = 2
FAST_TRACE = 3
RUN_TO_COMPLETION = 4
RUN_TO_EXPRESSION = 5
RUN_TO_CARET = 6

_MODE_ALIASES: dict[str, int] = {
    "not_debugging": NOT_DEBUGGING,
    "stop": NOT_DEBUGGING,
    "step": STEP,
    "trace": TRACE,
    "fast_trace": FAST_TRACE,
    "fast-trace": FAST_TRACE,
    "run": RUN_TO_COMPLETION,
    "run_to_completion": RUN_TO_COMPLETION,
    "run-to-completion": RUN_TO_COMPLETION,
    "run_to_expression": RUN_TO_EXPRESSION,
    "run-to-expression": RUN_TO_EXPRESSION,
    "run_to_caret": RUN_TO_CARET,
    "run-to-caret": RUN_TO_CARET,
}

_TYPE_NAMES: dict[int, str] = {
    variable_module.VALUE: "number",
    variable_module.ARRAY: "array",
    variable_module.STRING: "string",
}

_SAFE_WATCH_FUNCS: dict[str, Any] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "len": len,
    "lengthOf": len,
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "sqrt": math.sqrt,
    "pow": pow,
    "floor": math.floor,
    "ceil": math.ceil,
}


def resolve_debug_mode(mode: str | int) -> int:
    """Resolve a mode integer or string alias (`'trace'`, `'step'`, ...) to a `Debugger` constant."""
    if isinstance(mode, bool):
        raise ValueError(f"Unknown debug mode: {mode!r}")
    if isinstance(mode, int):
        if NOT_DEBUGGING <= mode <= RUN_TO_CARET:
            return mode
        raise ValueError(f"Unknown debug mode: {mode!r}")
    if isinstance(mode, str):
        key = mode.strip().lower()
        if key in _MODE_ALIASES:
            return _MODE_ALIASES[key]
        raise ValueError(f"Unknown debug mode: {mode!r}")
    raise TypeError(f"Unsupported debug mode type: {type(mode).__name__}")


def _extract_variable_value(var) -> tuple[Any, str]:
    """Return `(python_value, type_name)` for an `ij1.variable.Variable`."""
    vtype = var.get_type()
    if vtype == variable_module.ARRAY:
        arr = var.get_array() or []
        logical_len = var.get_array_size()
        items = []
        for elem in arr[:logical_len]:
            if elem is None:
                items.append(None)
            elif elem.get_type() == variable_module.STRING:
                items.append(elem.get_string())
            elif elem.get_type() == variable_module.ARRAY:
                items.append(_extract_variable_value(elem)[0])
            else:
                items.append(elem.get_value())
        return items, "array"
    if vtype == variable_module.STRING:
        return var.get_string(), "string"
    return var.get_value(), "number"


def _evaluate_expression_value(expr: str, variables: list[dict[str, Any]]) -> Any:
    """Evaluate a sandboxed expression against current macro variables."""
    env: dict[str, Any] = {entry["name"]: entry["value"] for entry in variables}
    env.update(_SAFE_WATCH_FUNCS)
    env["true"] = True
    env["false"] = False
    env["NaN"] = float("nan")
    env["PI"] = math.pi
    return eval(expr, {"__builtins__": {}}, env)


def _evaluate_expression_condition(expr: str, interp, variables: list[dict[str, Any]]) -> bool:
    """Evaluate a simple condition expression against the current macro variables."""
    try:
        return bool(_evaluate_expression_value(expr, variables))
    except Exception:
        return False


class MacroDebugger:
    """Synchronous, headless-safe implementation of `ij.macro.Debugger`.

    Supports:
      * `STEP`, `TRACE`, `FAST_TRACE`, `RUN_TO_COMPLETION`, `RUN_TO_EXPRESSION`,
        and `RUN_TO_CARET` modes.
      * Line breakpoints (`set_breakpoints`, `toggle_breakpoint`, `has_breakpoint`,
        `clear_breakpoints`, `get_breakpoints`).
      * Variable table inspection (`get_variables(interp)`) returning clean
        `{"name": ..., "value": ..., "type": ...}` entries.
      * Scripted command sequences (list/iterable/generator), coroutine generators
        receiving each debug event via `.send(event)`, or `step_callback`.
      * Optional editor line highlighting when an editor with `ta` is attached.
    """

    NOT_DEBUGGING = NOT_DEBUGGING
    STEP = STEP
    TRACE = TRACE
    FAST_TRACE = FAST_TRACE
    RUN_TO_COMPLETION = RUN_TO_COMPLETION
    RUN_TO_EXPRESSION = RUN_TO_EXPRESSION
    RUN_TO_CARET = RUN_TO_CARET

    def __init__(
        self,
        editor=None,
        *,
        mode: int = STEP,
        step_callback: Callable[..., Any] | None = None,
        commands: Iterable[Any] | None = None,
        step_generator=None,
        breakpoints: Iterable[int] | None = None,
        run_to_line: int = 0,
        expression: Callable[..., bool] | str | None = None,
        watch: Iterable[str] | None = None,
        max_steps: int | None = None,
        trace_delay_ms: float = 0.0,
        fast_trace_delay_ms: float = 0.0,
    ) -> None:
        if max_steps is not None and int(max_steps) < 0:
            raise ValueError("max_steps must be >= 0")
        self.editor = editor
        self.mode: int = int(mode)
        self.step_callback = step_callback
        self._commands: Iterator[Any] | None = iter(commands) if commands is not None else None
        self._step_generator = step_generator
        self._generator_primed = False
        self.breakpoints: set[int] = {int(line) for line in (breakpoints or ())}
        self.run_to_line: int = int(run_to_line)
        self.expression = expression
        self.watch: list[str] = [str(w) for w in (watch or ())]
        self.max_steps: int | None = int(max_steps) if max_steps is not None else None
        self.trace_delay_ms: float = float(trace_delay_ms)
        self.fast_trace_delay_ms: float = float(fast_trace_delay_ms)

        self.previous_line: int = 0
        self.aborted: bool = False
        self.finished: bool = False
        self.max_steps_reached: bool = False
        self.events: list[dict[str, Any]] = []
        self.lines_visited: list[int] = []
        self.current_line: int = 0
        self.last_highlight: tuple[int, int] | None = None
        self._interp = None

    # -- mode control helpers ------------------------------------------------

    def step(self, interp=None) -> int:
        """Switch debugger mode to `STEP` (`Editor.java:872`)."""
        return self._apply_mode(STEP, interp)

    def trace(self, interp=None) -> int:
        """Switch debugger mode to `TRACE` (`Editor.java:874`)."""
        return self._apply_mode(TRACE, interp)

    def fast_trace(self, interp=None) -> int:
        """Switch debugger mode to `FAST_TRACE` (`Editor.java:876`)."""
        return self._apply_mode(FAST_TRACE, interp)

    def run_to_completion(self, interp=None) -> int:
        """Switch debugger mode to `RUN_TO_COMPLETION` (`Editor.java:878`)."""
        return self._apply_mode(RUN_TO_COMPLETION, interp)

    def run_to_caret(self, line: int, interp=None) -> int:
        """Run until 1-based `line` is reached, then break into `STEP` (`Editor.java:1005-1013`)."""
        self.run_to_line = int(line)
        return self._apply_mode(RUN_TO_CARET, interp)

    def run_to_expression(self, expression: Callable[..., bool] | str, interp=None) -> int:
        """Run until `expression` evaluates truthy, then break into `STEP`."""
        self.expression = expression
        return self._apply_mode(RUN_TO_EXPRESSION, interp)

    def abort(self, interp=None) -> None:
        """Mark the session aborted and stop the attached interpreter (`Editor.java:881-883`)."""
        self.aborted = True
        self.finished = True
        target = interp if interp is not None else self._interp
        if target is not None:
            target.abort_macro()

    def finish(self) -> None:
        """Mark the debug session finished cleanly."""
        self.finished = True

    def _apply_mode(self, mode: int, interp=None) -> int:
        self.mode = int(mode)
        target = interp if interp is not None else self._interp
        if target is not None:
            target.set_debug_mode(self.mode)
        return self.mode

    # -- breakpoints ---------------------------------------------------------

    def set_breakpoints(self, lines: Iterable[int]) -> set[int]:
        """Replace active 1-based line breakpoints."""
        self.breakpoints = {int(line) for line in lines}
        return set(self.breakpoints)

    def toggle_breakpoint(self, line: int) -> bool:
        """Toggle a 1-based line breakpoint; return `True` if now enabled."""
        ln = int(line)
        if ln in self.breakpoints:
            self.breakpoints.remove(ln)
            return False
        self.breakpoints.add(ln)
        return True

    def has_breakpoint(self, line: int) -> bool:
        """Return `True` if a breakpoint is active on 1-based `line`."""
        return int(line) in self.breakpoints

    def clear_breakpoints(self) -> None:
        """Remove all breakpoints."""
        self.breakpoints.clear()

    def get_breakpoints(self) -> list[int]:
        """Return sorted 1-based breakpoint line numbers."""
        return sorted(self.breakpoints)

    # -- variable inspection -------------------------------------------------

    def get_variables(self, interp) -> list[dict[str, Any]]:
        """Return clean variable table entries (`name`, `value`, `type`) from `interp`."""
        if interp is None or interp.stack is None or interp.pgm is None or interp.topOfStack < 0:
            return []
        entries: list[dict[str, Any]] = []
        for i in range(interp.topOfStack + 1):
            var = interp.stack[i]
            if var is None:
                continue
            sym_idx = var.symTabIndex
            if sym_idx < 0 or sym_idx >= len(interp.pgm.table):
                continue
            sym = interp.pgm.table[sym_idx]
            name = sym.str if sym is not None else ""
            value, type_name = _extract_variable_value(var)
            entries.append({
                "name": name,
                "value": value,
                "type": type_name,
                "global": i <= interp.topOfGlobals,
                "display": repr(var),
            })
        return entries

    def evaluate_watch(
        self,
        expr: str,
        interp=None,
        *,
        variables: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Evaluate one watch expression against current macro variables."""
        if variables is None:
            target = interp if interp is not None else self._interp
            variables = self.get_variables(target)
        try:
            value = _evaluate_expression_value(expr, variables)
            return {"expression": expr, "value": value, "ok": True}
        except Exception as exc:
            return {"expression": expr, "error": str(exc), "ok": False}

    def evaluate_watches(
        self,
        interp=None,
        *,
        variables: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Evaluate all configured `self.watch` expressions."""
        if not self.watch:
            return {}
        if variables is None:
            target = interp if interp is not None else self._interp
            variables = self.get_variables(target)
        results: dict[str, Any] = {}
        for expr in self.watch:
            res = self.evaluate_watch(expr, interp, variables=variables)
            results[expr] = res["value"] if res["ok"] else {"error": res["error"]}
        return results

    def get_state(self, interp=None) -> dict[str, Any]:
        """Return a snapshot of debugger state (`mode`, `current_line`, `breakpoints`, `variables`)."""
        target = interp if interp is not None else self._interp
        return {
            "mode": self.mode,
            "current_line": self.current_line,
            "breakpoints": self.get_breakpoints(),
            "aborted": self.aborted,
            "finished": self.finished,
            "max_steps_reached": self.max_steps_reached,
            "steps": len(self.events),
            "variables": self.get_variables(target),
        }

    # -- Debugger hook -------------------------------------------------------

    def _highlight_editor_line(self, line: int) -> None:
        """Select 1-based `line` in `self.editor.ta` if a Qt editor is attached (`Editor.java:1732-1754`)."""
        ed = self.editor
        if ed is None:
            return
        ta = getattr(ed, "ta", None)
        if ta is None or not hasattr(ta, "toPlainText") or not hasattr(ta, "textCursor"):
            return
        text = ta.toPlainText().replace("\r\n", "\n")
        if not text or line <= 0:
            return
        lines = text.splitlines(keepends=True)
        if line > len(lines):
            return
        start = sum(len(lines[idx]) for idx in range(line - 1))
        end = start + len(lines[line - 1].rstrip("\n"))
        cursor = ta.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, cursor.MoveMode.KeepAnchor)
        ta.setTextCursor(cursor)
        self.last_highlight = (start, end)

    def clear_highlight(self) -> None:
        """Collapse the debug-line selection if it still matches `last_highlight` (`Editor.java:1046-1047`)."""
        if self.last_highlight is None or self.editor is None:
            return
        ta = getattr(self.editor, "ta", None)
        if ta is None or not hasattr(ta, "textCursor"):
            return
        cursor = ta.textCursor()
        if (cursor.selectionStart(), cursor.selectionEnd()) == self.last_highlight:
            cursor.setPosition(self.last_highlight[0])
            ta.setTextCursor(cursor)
        self.last_highlight = None

    def _apply_command_result(self, cmd: Any, interp) -> None:
        """Interpret a mode integer, command string, or `(command, arg)` tuple."""
        if cmd is None:
            return
        if isinstance(cmd, tuple) and len(cmd) == 2:
            action, arg = cmd
            key = str(action).strip().lower()
            if key in ("run_to_caret", "run-to-caret", "caret"):
                self.run_to_caret(int(arg), interp)
                return
            if key in ("run_to_expression", "run-to-expression", "expr"):
                self.run_to_expression(arg, interp)
                return
        if isinstance(cmd, str):
            key = cmd.strip().lower()
            if key == "abort":
                self.abort(interp)
                return
            if key in _MODE_ALIASES:
                self._apply_mode(_MODE_ALIASES[key], interp)
                return
            raise ValueError(f"Unknown debugger command: {cmd!r}")
        if isinstance(cmd, int):
            self._apply_mode(cmd, interp)
            return
        raise TypeError(f"Unsupported debugger command type: {type(cmd).__name__}")

    def _next_scripted_command(self, event: dict[str, Any], interp) -> bool:
        """Pull the next scripted command or coroutine yield if configured; return True if handled."""
        if self._commands is not None:
            try:
                cmd = next(self._commands)
            except StopIteration:
                return False
            self._apply_command_result(cmd, interp)
            return True
        if self._step_generator is not None:
            try:
                if not self._generator_primed:
                    next(self._step_generator)
                    self._generator_primed = True
                cmd = self._step_generator.send(event)
            except StopIteration:
                return False
            self._apply_command_result(cmd, interp)
            return True
        return False

    def _invoke_callback(self, event: dict[str, Any], interp) -> None:
        if self.step_callback is None:
            return
        try:
            sig = inspect.signature(self.step_callback)
            n_params = len([
                p for p in sig.parameters.values()
                if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
            ])
            has_varargs = any(p.kind == p.VAR_POSITIONAL for p in sig.parameters.values())
        except (TypeError, ValueError):
            n_params = 1
            has_varargs = False
        if has_varargs or n_params >= 3:
            res = self.step_callback(self, interp, event["mode"])
        elif n_params == 2:
            res = self.step_callback(interp, event["mode"])
        elif n_params == 1:
            res = self.step_callback(event)
        else:
            res = self.step_callback()
        if res is not None:
            self._apply_command_result(res, interp)

    def _expression_triggered(self, interp, variables: list[dict[str, Any]]) -> bool:
        if self.expression is None:
            return False
        if callable(self.expression):
            try:
                sig = inspect.signature(self.expression)
                n_params = len(sig.parameters)
            except (TypeError, ValueError):
                n_params = 1
            if n_params >= 2:
                return bool(self.expression(interp, variables))
            if n_params == 1:
                return bool(self.expression(variables))
            return bool(self.expression())
        if isinstance(self.expression, str):
            return _evaluate_expression_condition(self.expression, interp, variables)
        return False

    def debug(self, interp, mode: int) -> int:
        """`Debugger.debug(Interpreter, int)`, `Editor.java:1706-1775`.

        Called before each statement in `Interpreter.do_statement` when
        `interp.debug_mode != NOT_DEBUGGING`.
        """
        self._interp = interp
        self.mode = int(mode)

        if self.aborted:
            interp.abort_macro()
            return 0
        if self.editor is not None and getattr(self.editor, "_closed", False):  # :1719-1722
            self.aborted = True
            self.finished = True
            interp.abort_macro()
            return 0

        n = interp.get_line_number()                              # :1711
        breakpoint_hit = n in self.breakpoints and n != self.previous_line

        if mode == RUN_TO_COMPLETION:                             # :1709-1710
            if breakpoint_hit:
                mode = STEP
                self._apply_mode(STEP, interp)
            else:
                return 0
        elif mode == RUN_TO_CARET:                                # :1712-1718
            if n == self.run_to_line or breakpoint_hit:
                mode = STEP
                self._apply_mode(STEP, interp)
            else:
                return 0
        elif mode == RUN_TO_EXPRESSION:
            variables = self.get_variables(interp)
            if self._expression_triggered(interp, variables) or breakpoint_hit:
                mode = STEP
                self._apply_mode(STEP, interp)
            else:
                return 0
        elif breakpoint_hit and mode in (TRACE, FAST_TRACE):
            mode = STEP
            self._apply_mode(STEP, interp)

        if n == self.previous_line:                               # :1723-1726
            self.previous_line = 0
            return 0

        if self.max_steps is not None and len(self.events) >= self.max_steps:
            self.max_steps_reached = True
            self.abort(interp)
            return 0

        self.previous_line = n                                    # :1731
        self.current_line = n
        self.lines_visited.append(n)
        self._highlight_editor_line(n)

        variables = self.get_variables(interp)
        event: dict[str, Any] = {
            "line": n,
            "mode": mode,
            "variables": variables,
            "breakpoint": breakpoint_hit,
            "interp": interp,
        }
        if self.watch:
            event["watches"] = self.evaluate_watches(interp, variables=variables)
        self.events.append(event)

        handled = self._next_scripted_command(event, interp)
        if not handled:
            self._invoke_callback(event, interp)

        if mode == FAST_TRACE and self.fast_trace_delay_ms > 0:   # :1769-1770
            time.sleep(self.fast_trace_delay_ms / 1000.0)
        elif mode == TRACE and self.trace_delay_ms > 0:           # :1771-1772
            time.sleep(self.trace_delay_ms / 1000.0)
        return 0
