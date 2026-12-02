"""TRANSCRIPTION — ij/measure/Minimizer.java, the Nelder-Mead simplex optimizer.

`Minimizer` (`Minimizer.java:1-849`) minimizes an arbitrary `UserFunction` over
`num_params` parameters using the Nelder-Mead simplex algorithm with outside and inside
contractions, simplex re-initialization within a run, and multiple restarts until two runs
agree within `max_rel_error` / `max_abs_error`.

HEADLESS EXECUTION AND DETERMINISM
==================================
ij1's `minimize` (`:194-209`) spawns a second background `Thread("Minimizer-1")` when
`maxRestarts > 0 && !useSingleThread`. In PyFiji headless execution, background threads
are never spawned: `use_single_thread` defaults to `True`, and even when
`set_maximum_threads(n)` sets `use_single_thread = False`, the two minimization passes per
restart loop run synchronously in deterministic order (`seed + 1000000 + i`, then
`seed + i`) with the exact 48-bit `java.util.Random` LCG (`_JavaRandom`).
"""
from __future__ import annotations

import math
import time

import numpy as np

# Minimizer.java:69-91 — status codes and messages.
SUCCESS = 0                                                   # :69
INITIALIZATION_FAILURE = 1                                    # :74
ABORTED = 2                                                   # :76
REINITIALIZATION_FAILURE = 3                                  # :80
MAX_ITERATIONS_EXCEEDED = 4                                   # :82
MAX_RESTARTS_EXCEEDED = 5                                     # :84

STATUS_STRING = (                                             # :86-91
    "Success",                                                # :86
    "Initialization failure; no result",                      # :87
    "Aborted",                                                # :88
    "Re-initialization failure (inaccurate result?)",         # :89
    "Max. no. of iterations reached (inaccurate result?)",    # :90
    "Max. no. of restarts reached (inaccurate result?)",      # :91
)

# Minimizer.java:94-99 — simplex coefficients and ordering indices.
_C_REFLECTION = 1.0                                           # :94
_C_CONTRACTION = 0.5                                          # :95
_C_EXPANSION = 2.0                                            # :96
_C_SHRINK = 0.5                                               # :97
_ITER_FACTOR = 750                                            # :98
_WORST = 0                                                    # :99
_NEXT_WORST = 1                                               # :99
_BEST = 2                                                     # :99


def _jdiv(a: float, b: float) -> float:
    """IEEE-754 double division matching Java (`±Infinity` / `NaN` on zero divisor)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.float64(a) / np.float64(b))


def _jmax(a: float, b: float) -> float:
    """Java `Math.max(double, double)`: propagates `NaN` from either operand."""
    if math.isnan(a) or math.isnan(b):
        return float("nan")
    return a if a >= b else b


class _JavaRandom:
    """Exact 48-bit LCG from `java.util.Random` (`Minimizer.java:425`, `:672-673`, `:723`)."""

    _MULTIPLIER = 0x5DEECE66D
    _ADDEND = 0xB
    _MASK = (1 << 48) - 1

    def __init__(self, seed: int) -> None:
        self._seed = (int(seed) ^ self._MULTIPLIER) & self._MASK

    def _next(self, bits: int) -> int:
        self._seed = (self._seed * self._MULTIPLIER + self._ADDEND) & self._MASK
        return self._seed >> (48 - bits)

    def next_float(self) -> float:
        return self._next(24) / float(1 << 24)

    def next_double(self) -> float:
        return ((self._next(26) << 27) + self._next(27)) / float(1 << 53)


class Minimizer:
    """`ij.measure.Minimizer`, `Minimizer.java:67-849`."""

    SUCCESS = SUCCESS
    INITIALIZATION_FAILURE = INITIALIZATION_FAILURE
    ABORTED = ABORTED
    REINITIALIZATION_FAILURE = REINITIALIZATION_FAILURE
    MAX_ITERATIONS_EXCEEDED = MAX_ITERATIONS_EXCEEDED
    MAX_RESTARTS_EXCEEDED = MAX_RESTARTS_EXCEEDED
    STATUS_STRING = STATUS_STRING

    def __init__(self) -> None:
        self.num_params = 0                                   # :101
        self.num_vertices = 0                                 # :102
        self.num_extra_array_elements = 0                     # :103
        self.user_function = None                             # :104
        self.max_rel_error = 1e-10                            # :105
        self.max_abs_error = 1e-100                           # :106
        self.param_resolutions = None                         # :107
        self.max_iter = 0                                     # :108
        self.total_num_iter = 0                               # :109
        self.num_completed_minimizations = 0                  # :110
        self.max_restarts = 2                                 # :111
        self.random_seed = 0                                  # :112
        self.use_single_thread = True                         # :113-114, headless single-thread
        self.status = 0                                       # :115
        self.was_initialized = False                          # :116
        self.result = None                                    # :117
        self.results_vector = None                            # :118
        self.ij_status_string = None                          # :119
        self.check_escape = False                             # :120
        self.next_iteration_for_status = 10                   # :121
        self.start_time = 0                                   # :122

    def set_function(self, user_function, num_params: int) -> None:
        """`setFunction(UserFunction, int)`, `Minimizer.java:144-153`."""
        if self.max_iter <= 0:                                # :145
            self.max_iter = _ITER_FACTOR * num_params * num_params  # :146
            if self.max_restarts > 0:                         # :147
                self.max_iter *= 2                            # :148
        self.user_function = user_function                    # :150
        self.num_params = int(num_params)                     # :151
        self.num_vertices = self.num_params + 1               # :152

    def minimize(self, initial_params=None, initial_param_variations=None) -> int:
        """`minimize(double[], double[])`, `Minimizer.java:187-234`."""
        from pyfiji.ij1.ij import IJ

        self.status = SUCCESS                                 # :188
        self.results_vector = []                              # :189
        max_loop_count = self.max_restarts + 1                # :190
        if self.use_single_thread:                            # :191
            max_loop_count *= 2
        for i in range(max_loop_count):                       # :192
            if self.max_restarts > 0 and not self.use_single_thread:  # :194
                # :195-206 — run deterministically without spawning a background thread.
                self._minimize_once(
                    initial_params, initial_param_variations,
                    self.random_seed + 1000000 + i)           # :199
            self._minimize_once(
                initial_params, initial_param_variations,
                self.random_seed + i)                         # :207
            if len(self.results_vector) == 0 and self.result is None:  # :211
                return self.status                            # :212
            if self.result is None:                           # :213
                self.result = self.results_vector[0]          # :214
            for r in self.results_vector:                     # :215
                if self._value(r) < self._value(self.result):  # :216
                    self.result = r                           # :217
            if self.status not in (
                SUCCESS, REINITIALIZATION_FAILURE, MAX_ITERATIONS_EXCEEDED
            ):                                                # :218
                return self.status                            # :219
            if self.total_num_iter >= self.max_iter:          # :220
                return MAX_ITERATIONS_EXCEEDED                # :221
            best_val = self._value(self.result)
            self.results_vector = [                           # :222-226
                r for r in self.results_vector
                if self._below_error_limit(self._value(r), best_val, 1.0)
            ]
            if len(self.results_vector) >= 2:                 # :227
                return SUCCESS
        if self.ij_status_string is not None:                 # :229
            IJ.show_status("")                                # :230
        return MAX_RESTARTS_EXCEEDED if self.max_restarts > 0 else self.status  # :231-233

    def minimize_once(self, initial_params=None, initial_param_variations=None) -> int:
        """`minimizeOnce(double[], double[])`, `Minimizer.java:259-263`."""
        self.status = SUCCESS                                 # :260
        self._minimize_once(initial_params, initial_param_variations, self.random_seed)  # :261
        return self.status                                    # :262

    def get_params(self) -> np.ndarray:
        """`getParams()`, `Minimizer.java:272-278`."""
        if self.result is None:                               # :273
            self.result = np.full(                            # :274-275
                self.num_params + 1 + self.num_extra_array_elements,
                np.nan, dtype=np.float64)
        return self.result                                    # :277

    def get_function_value(self) -> float:
        """`getFunctionValue()`, `Minimizer.java:285-291`."""
        if self.result is None:                               # :286
            self.result = np.full(self.num_params + 1, np.nan, dtype=np.float64)  # :287-288
        return self._value(self.result)                       # :290

    def get_iterations(self) -> int:
        """`getIterations()`, `Minimizer.java:296-298`."""
        return self.total_num_iter                            # :297

    def set_max_iterations(self, x: int) -> None:
        """`setMaxIterations(int)`, `Minimizer.java:309-311`."""
        self.max_iter = int(x)                                # :310

    def get_max_iterations(self) -> int:
        """`getMaxIterations()`, `Minimizer.java:315-317`."""
        return self.max_iter                                  # :316

    def set_max_restarts(self, n: int) -> None:
        """`setMaxRestarts(int)`, `Minimizer.java:337-339`."""
        self.max_restarts = int(n)                            # :338

    def get_max_restarts(self) -> int:
        """`getMaxRestarts()`, `Minimizer.java:342-344`."""
        return self.max_restarts                              # :343

    def get_completed_minimizations(self) -> int:
        """`getCompletedMinimizations()`, `Minimizer.java:350-352`."""
        return self.num_completed_minimizations               # :351

    def set_random_seed(self, n: int) -> None:
        """`setRandomSeed(int)`, `Minimizer.java:356-358`."""
        self.random_seed = int(n)                             # :357

    def set_max_error(self, max_rel_error: float, max_abs_error: float | None = None) -> None:
        """`setMaxError(double)` / `setMaxError(double, double)`, `Minimizer.java:363-375`."""
        self.max_rel_error = float(max_rel_error)             # :364, :373
        if max_abs_error is not None:                         # :372
            self.max_abs_error = float(max_abs_error)         # :374

    def set_param_resolutions(self, param_resolutions) -> None:
        """`setParamResolutions(double[])`, `Minimizer.java:381-383`."""
        self.param_resolutions = (                            # :382
            None if param_resolutions is None
            else [float(v) for v in param_resolutions]
        )

    def set_maximum_threads(self, num_threads: int) -> None:
        """`setMaximumThreads(int)`, `Minimizer.java:388-390`."""
        self.use_single_thread = int(num_threads) <= 1        # :389

    def abort(self) -> None:
        """`abort()`, `Minimizer.java:396-398`."""
        self.status = ABORTED                                 # :397

    def set_status_and_esc(self, ij_status_string, check_escape: bool) -> None:
        """`setStatusAndEsc(String, boolean)`, `Minimizer.java:406-409`."""
        self.ij_status_string = ij_status_string              # :407
        self.check_escape = bool(check_escape)                # :408

    def set_extra_array_elements(self, num_extra_array_elements: int) -> None:
        """`setExtraArrayElements(int)`, `Minimizer.java:414-416`."""
        self.num_extra_array_elements = int(num_extra_array_elements)  # :415

    def _minimize_once(self, initial_params, initial_param_variations, seed: int) -> None:
        """`minimizeOnce(double[], double[], int)`, `Minimizer.java:424-460`."""
        random = _JavaRandom(seed)                            # :425
        simp = self._make_simplex(initial_params, initial_param_variations, random)  # :426
        if simp is None:                                      # :427
            self.status = (                                   # :428
                REINITIALIZATION_FAILURE if self.was_initialized else INITIALIZATION_FAILURE
            )
            return                                            # :429
        self.was_initialized = True                           # :431
        if self.start_time == 0:                              # :432
            self.start_time = int(time.time() * 1000)         # :433
        best_vertex_number = self._minimize_simplex(simp)     # :435
        best_value_so_far = self._value(simp[best_vertex_number])  # :436
        reinitialisation_failure = False                      # :438
        while self.status in (SUCCESS, REINITIALIZATION_FAILURE):  # :439
            param_variations = self._make_new_param_variations(  # :440-441
                simp, best_vertex_number, initial_params, initial_param_variations)
            if not self._reinitialize_simplex(                # :442
                simp, best_vertex_number, param_variations, random
            ):
                reinitialisation_failure = True               # :443
                break                                         # :444
            best_vertex_number = self._minimize_simplex(simp)  # :447
            if self._below_error_limit(                       # :448
                self._value(simp[best_vertex_number]), best_value_so_far, 2.0
            ):
                break
            best_value_so_far = self._value(simp[best_vertex_number])  # :449
        if reinitialisation_failure:                         # :451
            self.status = REINITIALIZATION_FAILURE            # :452
        elif self.status in (SUCCESS, REINITIALIZATION_FAILURE):  # :453
            self.num_completed_minimizations += 1             # :454
        if self.results_vector is not None:                   # :456
            self.results_vector.append(simp[best_vertex_number])  # :457
        else:                                                 # :458
            self.result = simp[best_vertex_number]            # :459

    def _minimize_simplex(self, simp) -> int:
        """`minimize(double[][])`, `Minimizer.java:466-565`."""
        from pyfiji.ij1.ij import IJ

        n_elem = self.num_params + 1 + self.num_extra_array_elements
        center = np.zeros(n_elem, dtype=np.float64)           # :468
        reflected = np.zeros(n_elem, dtype=np.float64)        # :469
        second_try = np.zeros(n_elem, dtype=np.float64)       # :470

        worst, next_worst, best = self._order(simp)           # :472-475
        this_num_iter = 0                                     # :479
        while True:                                           # :480
            self.total_num_iter += 1                          # :481
            this_num_iter += 1                                # :482
            self._simplex_step(                               # :484-522
                simp, worst, next_worst, best, center, reflected, second_try)
            check_param_resolution = (                        # :523-524
                self.param_resolutions is not None
                and self._below_resolution_limit_pair(simp[worst], simp[best])
            )
            worst, next_worst, best = self._order(simp)       # :525-528
            if check_param_resolution:                        # :530
                if self._below_resolution_limit(simp, best):  # :531
                    break                                     # :532
            if self._below_error_limit(                       # :533
                self._value(simp[best]), self._value(simp[worst]), 4.0
            ):
                self._get_center(simp, -1, second_try)        # :534
                self._evaluate(second_try)                    # :535
                if self._value(second_try) < self._value(simp[best]):  # :536
                    self._copy_vertex(second_try, simp[best])  # :537
            if self._below_error_limit(                       # :539
                self._value(simp[best]), self._value(simp[worst]), 4.0
            ):
                break                                         # :540
            if (
                self.total_num_iter > self.max_iter
                or this_num_iter > 4 * (self.max_iter // 10)
            ):                                                # :541
                self.status = MAX_ITERATIONS_EXCEEDED         # :542
            if self.status != SUCCESS:                        # :543
                break                                         # :544
            if (
                (self.ij_status_string is not None or self.check_escape)
                and self.total_num_iter > self.next_iteration_for_status
            ):                                                # :545
                now = int(time.time() * 1000)                 # :546
                self.next_iteration_for_status = self.total_num_iter + int(
                    self.total_num_iter * 500 // max(1, now - self.start_time + 1)
                )                                             # :547
                if now - self.start_time > 1000:              # :548
                    if self.check_escape and IJ.escape_pressed():  # :549
                        self.status = ABORTED                 # :550
                        IJ.reset_escape()                     # :551
                        IJ.show_status(str(self.ij_status_string) + " ABORTED")  # :552
                        break                                 # :553
                    if self.ij_status_string is not None:     # :555
                        status_str = (                        # :556
                            f"{self.ij_status_string}{self.total_num_iter} "
                            f"({self.max_iter} max)"
                        )
                        if self.check_escape:                 # :557
                            status_str += " ESC to stop"
                        IJ.show_status(status_str)            # :558
        return best                                           # :564

    def _simplex_step(
        self, simp, worst: int, next_worst: int, best: int,
        center: np.ndarray, reflected: np.ndarray, second_try: np.ndarray,
    ) -> None:
        """One Nelder-Mead step (`iteration:` block, `Minimizer.java:484-522`)."""
        self._get_center(simp, worst, center)                 # :485
        self._get_vertex_and_evaluate(center, simp[worst], -_C_REFLECTION, reflected)  # :487
        if self._value(reflected) <= self._value(simp[best]):  # :488
            self._get_vertex_and_evaluate(center, simp[worst], -_C_EXPANSION, second_try)  # :490
            if self._value(second_try) <= self._value(reflected):  # :491
                self._copy_vertex(second_try, simp[worst])    # :492
                return                                        # :494
        if self._value(reflected) < self._value(simp[next_worst]):  # :497
            self._copy_vertex(reflected, simp[worst])         # :498
            return                                            # :500
        elif self._value(reflected) < self._value(simp[worst]):  # :501
            self._get_vertex_and_evaluate(center, simp[worst], -_C_CONTRACTION, second_try)  # :503
            if self._value(second_try) <= self._value(reflected):  # :504
                self._copy_vertex(second_try, simp[worst])    # :505
                return                                        # :507
        elif self._value(reflected) > self._value(simp[worst]) or math.isnan(self._value(reflected)):  # :509
            self._get_vertex_and_evaluate(center, simp[worst], _C_CONTRACTION, second_try)  # :511
            if self._value(second_try) < self._value(simp[worst]):  # :512
                self._copy_vertex(second_try, simp[worst])    # :513
                return                                        # :515
        self._shrink_simplex_and_evaluate(simp, best)         # :519

    def _get_vertex_and_evaluate(
        self, center: np.ndarray, worst_vertex: np.ndarray, how_far: float, new_vertex: np.ndarray
    ) -> None:
        """`getVertexAndEvaluate(double[], double[], double, double[])`, `Minimizer.java:570-574`."""
        for i in range(self.num_params):                      # :571
            new_vertex[i] = (1.0 - how_far) * center[i] + how_far * worst_vertex[i]  # :572
        self._evaluate(new_vertex)                            # :573

    def _get_center(self, simp, exclude_vertex: int, center: np.ndarray) -> None:
        """`getCenter(double[][], int, double[])`, `Minimizer.java:579-591`."""
        center.fill(0.0)                                      # :580
        n_v = 0                                               # :581
        for v in range(self.num_vertices):                    # :582
            if v != exclude_vertex:                           # :583
                for i in range(self.num_params):              # :584
                    center[i] += simp[v][i]                   # :585
                n_v += 1                                      # :586
        norm = _jdiv(1.0, float(n_v))                         # :588
        for i in range(self.num_params):                      # :589
            center[i] *= norm                                 # :590

    def _shrink_simplex_and_evaluate(self, simp, best: int) -> None:
        """`shrinkSimplexAndEvaluate(double[][], int)`, `Minimizer.java:593-600`."""
        for v in range(self.num_vertices):                    # :594
            if v != best:                                     # :595
                for i in range(self.num_params):              # :596
                    simp[v][i] = _C_SHRINK * simp[v][i] + (1.0 - _C_SHRINK) * simp[best][i]  # :597
                self._evaluate(simp[v])                       # :598

    def _below_error_limit(self, highest: float, lowest: float, sensitivity: float) -> bool:
        """`belowErrorLimit(double, double, double)`, `Minimizer.java:604-608`."""
        abs_error = sensitivity * abs(highest - lowest)       # :605
        rel_error = _jdiv(abs_error, _jmax(abs(highest), abs(lowest)) + 1e-100)  # :606
        return rel_error < self.max_rel_error or abs_error < self.max_abs_error  # :607

    def _make_simplex(self, initial_params, initial_param_variations, random: _JavaRandom):
        """`makeSimplex(double[], double[], Random)`, `Minimizer.java:611-636`."""
        from pyfiji.ij1 import options
        from pyfiji.ij1.ij import IJ

        n_elem = self.num_params + 1 + self.num_extra_array_elements
        simp = [np.zeros(n_elem, dtype=np.float64) for _ in range(self.num_vertices)]  # :612
        if initial_params is not None:                        # :615
            for i in range(self.num_params):                  # :616
                if i < len(initial_params) and math.isnan(float(initial_params[i])):  # :617
                    if options.debug_mode:                    # :618
                        IJ.log(f"Warning: Initial Parameter[{i}] is NaN")
            n_copy = min(len(initial_params), self.num_params)  # :619
            for i in range(n_copy):
                simp[0][i] = float(initial_params[i])
        self._evaluate(simp[0])                               # :621
        if math.isnan(self._value(simp[0])):                  # :622
            if options.debug_mode:                            # :623
                self._show_vertex(simp[0], "Warning: Initial Parameters yield NaN:")
            self._find_valid_initial_params(simp[0], initial_param_variations, random)  # :624
        if math.isnan(self._value(simp[0])):                  # :626
            if options.debug_mode:                            # :627
                IJ.log("Error: Could not find initial parameters not yielding NaN:")
            return None                                       # :628
        if self._initialize_simplex(simp, initial_param_variations, random):  # :630
            return simp                                       # :631
        if options.debug_mode:                                # :633
            self._show_simplex(simp, "Error: Could not make simplex vertices not yielding NaN")
        return None                                           # :634

    def _below_resolution_limit(self, simp, best: int) -> bool:
        """`belowResolutionLimit(double[][], int)`, `Minimizer.java:640-645`."""
        for v in range(self.num_vertices):                    # :641
            if v != best and not self._below_resolution_limit_pair(simp[v], simp[best]):  # :642
                return False                                  # :643
        return True                                           # :644

    def _below_resolution_limit_pair(self, vertex1: np.ndarray, vertex2: np.ndarray) -> bool:
        """`belowResolutionLimit(double[], double[])`, `Minimizer.java:648-653`."""
        for i in range(self.num_params):                      # :649
            if abs(vertex1[i] - vertex2[i]) >= self.param_resolutions[i]:  # :650
                return False                                  # :651
        return True                                           # :652

    def _find_valid_initial_params(
        self, params: np.ndarray, initial_param_variations, random: _JavaRandom
    ) -> None:
        """`findValidInitalParams(double[], double[], Random)`, `Minimizer.java:657-679`."""
        max_attempts = 50 * self.num_params * self.num_params  # :658
        if max_attempts <= 0:
            return
        range_multiply_log = math.log(1e20) / max(1, max_attempts - 1)  # :660
        first_params = [0.0] * self.num_params                # :661
        variations = [0.0] * self.num_params                  # :662
        for i in range(self.num_params):                      # :663
            p_i = float(params[i])
            first_params[i] = 0.0 if math.isnan(p_i) else p_i  # :664
            variations[i] = (                                 # :665
                float(initial_param_variations[i])
                if initial_param_variations is not None
                else 0.1 * first_params[i]
            )
            if (
                math.isnan(variations[i])
                or abs(variations[i]) < 1e-10
                or abs(variations[i]) > 1e10
            ):                                                # :666
                variations[i] = 0.1                           # :667
        for attempt in range(max_attempts):                   # :669
            for i in range(self.num_params):                  # :670
                multiplier = (                                # :671-672
                    1.0 if attempt < max_attempts // 10
                    else math.exp(range_multiply_log * attempt * 2.0 * (random.next_double() - 0.5))
                )
                params[i] = multiplier * (
                    first_params[i] + 2.0 * (random.next_double() - 0.5) * variations[i]
                )                                             # :673
            self._evaluate(params)                            # :675
            if not math.isnan(self._value(params)):           # :677
                return

    def _reinitialize_simplex(
        self, simp, best_vertex_number: int, param_variations, random: _JavaRandom
    ) -> bool:
        """`reInitializeSimplex(double[][], int, double[], Random)`, `Minimizer.java:686-693`."""
        if best_vertex_number != 0:                           # :687
            simp[0], simp[best_vertex_number] = simp[best_vertex_number], simp[0]  # :688-690
        return self._initialize_simplex(simp, param_variations, random)  # :692

    def _initialize_simplex(self, simp, param_variations, random: _JavaRandom) -> bool:
        """`initializeSimplex(double[][], double[], Random)`, `Minimizer.java:699-750`."""
        variations = [0.0] * self.num_params                  # :700
        for i in range(self.num_params):                      # :701
            rng = (                                           # :702-703
                float(param_variations[i])
                if param_variations is not None and i < len(param_variations)
                else 0.1 * abs(float(simp[0][i]))
            )
            if rng < 1e-100 or math.isnan(rng):               # :704
                rng = 0.01                                    # :705
            if abs(_jdiv(rng, float(simp[0][i]))) < 1e-10:    # :706
                rng = abs(float(simp[0][i]) * 1e-10)          # :707
            variations[i] = rng                               # :708
        max_attempts = 100 * self.num_params                  # :711
        for v in range(1, self.num_vertices):                 # :712
            num_tries = 0                                     # :713
            while True:                                       # :714
                if num_tries > max_attempts:                  # :715
                    return False                              # :716
                num_tries += 1                                # :715
                for i in range(self.num_params):              # :722
                    simp[v][i] = 2.0 * random.next_float() - 1.0  # :723
                if num_tries < max_attempts // 3:             # :724
                    for v2 in range(1, v):                    # :726
                        length_sqr = 0.0                      # :727
                        inner_product = 0.0                   # :728
                        for i in range(self.num_params):      # :729
                            x2 = (simp[v2][i] - simp[0][i]) / variations[i]  # :730
                            length_sqr += x2 * x2             # :731
                            inner_product += x2 * simp[v][i]  # :732
                        scale = _jdiv(inner_product, length_sqr)
                        for i in range(self.num_params):      # :734
                            simp[v][i] -= ((simp[v2][i] - simp[0][i]) / variations[i]) * scale  # :735
                sum_sqr = 0.0                                 # :737
                for i in range(self.num_params):              # :738
                    sum_sqr += simp[v][i] * simp[v][i]        # :739
                if sum_sqr >= 1e-14:                          # :740
                    if num_tries > 2 and sum_sqr > 1e-6:      # :741
                        sum_sqr = 1.0                         # :742
                    root_sum_sqr = math.sqrt(sum_sqr)
                    for i in range(self.num_params):          # :743
                        simp[v][i] = simp[0][i] + simp[v][i] / root_sum_sqr * variations[i]  # :744
                    self._evaluate(simp[v])                   # :745
                if not (
                    math.isnan(self._value(simp[v]))
                    and self.status in (SUCCESS, REINITIALIZATION_FAILURE)
                ):                                            # :746
                    break
        return True                                           # :749

    def _make_new_param_variations(
        self, simp, best_vertex_number: int, initial_params, initial_param_variations
    ) -> list[float]:
        """`makeNewParamVariations(double[][], int, double[], double[])`, `Minimizer.java:767-797`."""
        param_variations = [0.0] * self.num_params            # :769
        related_to = [0.0] * self.num_params                  # :770
        log_typical_relative_variation = 0.0                  # :771
        for i in range(self.num_params):                      # :772
            for v in range(self.num_vertices):                # :774
                if v != best_vertex_number:                   # :775
                    delta = abs(float(simp[v][i]) - float(simp[best_vertex_number][i]))  # :776
                    param_variations[i] += delta * delta      # :777
            param_variations[i] = 10.0 * math.sqrt(param_variations[i])  # :779
            init_i = (
                0.0 if initial_params is None or i >= len(initial_params)
                else float(initial_params[i])
            )
            related_to[i] = (                                 # :780-782
                float(initial_param_variations[i])
                if initial_param_variations is not None
                and len(initial_param_variations) >= self.num_params
                else _jmax(abs(init_i), abs(float(simp[best_vertex_number][i])))
            )
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = _jdiv(param_variations[i], related_to[i])
                log_rel = 0.0 if param_variations[i] > related_to[i] else float(np.log(ratio))  # :783-784
            log_typical_relative_variation += log_rel         # :785
        log_typical_relative_variation = _jdiv(log_typical_relative_variation, float(self.num_params))  # :787
        with np.errstate(over="ignore"):
            typical_relative_variation = float(np.exp(log_typical_relative_variation))  # :788
        worst_ratio = 1e-3                                    # :789
        for i in range(self.num_params):                      # :790
            if (
                param_variations[i] < related_to[i]
                and _jdiv(param_variations[i], related_to[i])
                < typical_relative_variation * worst_ratio
            ):                                                # :791
                param_variations[i] = related_to[i] * typical_relative_variation * worst_ratio  # :792
            if self.param_resolutions is not None and param_variations[i] < 10.0 * self.param_resolutions[i]:  # :793
                param_variations[i] = 10.0 * self.param_resolutions[i]  # :794
        return param_variations                               # :796

    def _evaluate(self, vertex: np.ndarray) -> None:
        """`evaluate(double[])`, `Minimizer.java:802-804`."""
        fn = self.user_function
        if hasattr(fn, "user_function"):
            val = fn.user_function(vertex, 0.0)               # :803
        elif hasattr(fn, "userFunction"):
            val = fn.userFunction(vertex, 0.0)                # :803
        else:
            val = fn(vertex, 0.0)                             # :803
        vertex[self.num_params] = float(val)                  # :803

    def _value(self, vertex: np.ndarray) -> float:
        """`value(double[])`, `Minimizer.java:808-810`."""
        return float(vertex[self.num_params])                 # :809

    def _copy_vertex(self, new_vertex: np.ndarray, vertex: np.ndarray) -> None:
        """`copyVertex(double[], double[])`, `Minimizer.java:813-815`."""
        vertex[:] = new_vertex                                # :814

    def _order(self, simp) -> tuple[int, int, int]:
        """`order(double[][], int[])`, `Minimizer.java:819-832`."""
        worst = 0                                             # :820
        best = 0                                              # :820
        for i in range(self.num_vertices):                    # :821
            vi = self._value(simp[i])
            if vi < self._value(simp[best]):                  # :822
                best = i
            if vi > self._value(simp[worst]):                 # :823
                worst = i
        next_worst = best                                     # :825
        for i in range(self.num_vertices):                    # :826
            if i != worst and self._value(simp[i]) > self._value(simp[next_worst]):  # :827
                next_worst = i                                # :828
        return worst, next_worst, best                        # :829-831

    def _show_simplex(self, simp, heading: str) -> None:
        """`showSimplex(double[][], String)`, `Minimizer.java:835-839`."""
        from pyfiji.ij1.ij import IJ

        IJ.log("Minimizer: " + heading)                       # :836
        for i in range(self.num_vertices):                    # :837
            self._show_vertex(simp[i], None)                  # :838

    def _show_vertex(self, vertex: np.ndarray, heading: str | None) -> None:
        """`showVertex(double[], String)`, `Minimizer.java:840-848`."""
        from pyfiji.ij1.ij import IJ, d2s

        if heading is not None:                               # :841
            IJ.log(heading)                                   # :842
        s = ""                                                # :843
        for j in range(self.num_params):                      # :844
            s += "  " + d2s(float(vertex[j]), 8, 12)          # :845
        s += " -> " + d2s(self._value(vertex), 8, 12)         # :846
        IJ.log(s)                                             # :847
