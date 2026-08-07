"""A fixture plugin's rows. Synthetic; names nothing real.

Reached as `pyfiji._plugins.Fixture_Plugin.rows` — the private parent `pyfiji.plugins`
owns, which is what keeps a third party's module names out of `sys.modules` unscoped.
"""
from . import helper


class One:
    """The row `Plugin One`, `Plugin Adjust...` and `Plugin Loose` all reach.

    One class, three labels, and the third passes an argument — which is what
    `plugins.config`'s parenthesised grammar is for and why ij1 registers `Converter`
    nine times.
    """

    def run(self, arg):
        return helper.VALUE + 1, arg


class Two:
    """The row with a declared accelerator, `[Y]`."""

    def run(self, arg):
        return "two"
