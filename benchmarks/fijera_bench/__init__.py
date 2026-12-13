"""fijera-bench: a lean internal regression and stressor-mutant instrument for Fijera.

* `template_types` — the `Template` record and the seeded generator helpers.
* `public_templates` — the 20 public-derived templates and `PUBLIC_STRESSOR_MUTANTS`.
* `runner` — the subprocess-isolated grader, run as
  ``python -m benchmarks.fijera_bench.runner --mode ci-audit``.

`runner` is deliberately not imported here: it is run with ``-m``, and importing it from the
package would load it twice in that process.
"""
from __future__ import annotations

from .public_templates import PUBLIC_STRESSOR_MUTANTS, PUBLIC_TEMPLATES
from .template_types import SEEDS, Template

__all__ = ["PUBLIC_STRESSOR_MUTANTS", "PUBLIC_TEMPLATES", "SEEDS", "Template"]
