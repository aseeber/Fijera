"""TRANSCRIPTION — ij/Prefs.java, as a registry rather than a bag of statics.

ij1 keeps preferences as ~90 public static fields on `Prefs` plus keys read
lazily at their call sites, and **nothing in the type says which of them survive
a restart**. Four have now been caught looking persisted and not being — see
`CONTEXT.md`'s tenth caution — so this module makes the distinction structural:
a `Key` cites where its *live* load and save sites are, and `persisted` is
**computed** from both existing rather than declared by hand. A key with a load
and no save cannot claim to persist, because the type will not let it.

Two persistence mechanisms in ij1, and the caution's grep has to cover both:

    a packed bitfield   `prefs.options` / `prefs.options2`, loaded once at
                        startup (`Prefs.loadOptions`) and written once
                        (`Prefs.saveOptions`). A member is a bit constant, so
                        the grep target is the constant's name, not a key.
    an individual key   read lazily at the call site through `Prefs.get`,
                        `Prefs.getColor` (`Prefs.java:809`), and written by
                        `Prefs.savePreferences` (`Prefs.java:491`).

**No file is read.** Whether PyFiji reads `~/.imagej/IJ_Prefs.txt` at all, writes
one of its own, and which of the team's 196 keys are behaviour rather than window
geometry is still open — a fog patch on the map, deliberately left there by
ADR 0007. So every key below serves its default, which is exactly what ij1 serves
on a machine with no prefs file. `set` exists because a *session*-scoped setting
is changed by a dialog at run time and has to be changeable here too.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Key:
    """One preference, with its provenance attached.

    `load` and `save` are citations of the sites that *actually run* — a line
    inside a comment is not a site. `None` means there is none, and the reason
    belongs in `note`.
    """
    name: str
    default: Any
    load: str | None = None
    save: str | None = None
    note: str = ""

    @property
    def persisted(self) -> bool:
        """A preference must be read at startup *and* written on save. Anything
        missing either end is a session variable wearing a preference's name."""
        return self.load is not None and self.save is not None


# ---------------------------------------------------------------------------
# Persisted: a live load and a live save.
# ---------------------------------------------------------------------------

ROICOLOR = Key(
    "roicolor", (255, 255, 0),
    load="Roi.java:72 via Prefs.getColor, Prefs.java:809",
    save="Prefs.java:499",
    note="Roi.ROIColor is a static initialiser, so ij1 reads it once at class "
         "load and a mid-session change does not reach existing ROIs. The team's "
         "own file records the default (roicolor=#FFFF00).",
)

USE_INVERTING_LUT = Key(
    "prefs.options bit USE_INVERTING_LUT", False,
    load="Prefs.java:567",
    save="Prefs.java:609",
    note="Bit 1<<11, Prefs.java:45. Changes exported pixels: after a 16->8-bit "
         "conversion ImageConverter.java:51-54 inverts both the LUT and the data. "
         "Absent from the team's file, so false. The only persisted preference "
         "known to reach milestone 1's pixel values.",
)

# ---------------------------------------------------------------------------
# Session-scoped: they look like preferences and are not. Each was found by the
# tenth caution's check — grep the name tree-wide, count *live* load and save
# sites — and each is a different way of failing it.
# ---------------------------------------------------------------------------

DO_SCALING = Key(
    "scale.conversions", True,
    note="Load commented out at ImageConverter.java:14; line 15 hard-codes true. "
         "Never written. Reading `scale.conversions` out of IJ_Prefs.txt would "
         "reproduce a preference ij1 does not have, which is why the key is "
         "absent from the team's file. Edit > Options > Conversions still offers "
         "it, and setDoScaling is still public and still called from macros.",
)

CALIBRATE_CONVERSIONS = Key(
    "prefs.options2 bit CALIBRATE_CONVERSIONS", False,
    note="Both ends commented out — load Prefs.java:600, save Prefs.java:633 — "
         "while the bit constant (Prefs.java:62) and the public field "
         "(Prefs.java:197) survive. useInvertingLut sits beside it and persists "
         "normally, so 'options here don't persist' is not available as a "
         "shortcut: it is these two specifically.",
)

AUTO_CONTRAST = Key(
    "prefs.autocontrast", False,
    note="Declared at Prefs.java:154 and never loaded or saved at all — no bit "
         "constant, no key, nothing commented out either. Read and written by "
         "Edit > Options > Appearance (AppearanceOptions.java:36,120) and "
         "settable from macros (Functions.java:4767), so four corroborating "
         "traces and no persistence. When true, every slice change of a "
         "single-channel non-RGB stack runs stretchHistogram(ip, 0.35) "
         "(ImagePlus.java:2012), which moves the display range and therefore "
         "the pixels a conversion would export.",
)

DEFAULT_16BIT_RANGE = Key(
    "16-bit range", 0,
    note="ImagePlus.default16bitDisplayRange (ImagePlus.java:98), reachable only "
         "through setDefault16bitRange (:3193). Edit > Options > Appearance's "
         "'16-bit range:' choice routes through ContrastAdjuster.set16bitRange "
         "(:1005-1013), which touches no Prefs at all. Legal values are 0, 8, "
         "10, 12, 14, 15, 16; anything else falls back to 0. Non-zero opens "
         "every 16-bit image at 0..2**n-1 instead of autoscaled "
         "(ImagePlus.java:3160-3161), so it changes what a conversion exports.",
)

REGISTRY: tuple[Key, ...] = (
    ROICOLOR, USE_INVERTING_LUT,
    DO_SCALING, CALIBRATE_CONVERSIONS, AUTO_CONTRAST, DEFAULT_16BIT_RANGE,
)

_session: dict[str, Any] = {}


def get(key: Key) -> Any:
    """The value in force. Its default until something in this session set it."""
    return _session.get(key.name, key.default)


def set(key: Key, value: Any) -> None:      # noqa: A001 — ij1's name is setValue
    """Change a setting for this session. Never written to disk: nothing here
    writes a file, and for the four session-scoped keys ij1 does not either."""
    _session[key.name] = value


def reset() -> None:
    """Back to defaults — a fresh launch. Tests rely on this."""
    _session.clear()
