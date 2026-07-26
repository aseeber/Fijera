"""The preferences registry, and the rule it encodes.

`CONTEXT.md`'s tenth caution says a preference must be read at startup *and*
written on save, and that a setting missing either end is a session variable
wearing a preference's name. `prefs.Key` computes `persisted` from exactly that,
so these tests check the rule holds rather than that someone typed the right
boolean.
"""
import pytest

from pyfiji.ij1 import prefs


@pytest.fixture(autouse=True)
def clean():
    prefs.reset()
    yield
    prefs.reset()


def test_persistence_is_derived_from_both_ends_existing():
    """The rule as a type, not as a comment. A key with a load and no save cannot
    claim to persist."""
    assert prefs.Key("k", 0, load="a:1", save="b:2").persisted
    assert not prefs.Key("k", 0, load="a:1").persisted
    assert not prefs.Key("k", 0, save="b:2").persisted
    assert not prefs.Key("k", 0).persisted


def test_the_two_persisted_keys_cite_both_ends():
    persisted = [k for k in prefs.REGISTRY if k.persisted]
    assert {k.name for k in persisted} == {
        "roicolor", "prefs.options bit USE_INVERTING_LUT"}
    for k in persisted:
        assert k.load and k.save


def test_every_session_scoped_key_says_why_it_is_not_persisted():
    """A bare `persisted=False` would be an assertion; the note is the evidence.
    Four of them, each failing the check a different way."""
    session = [k for k in prefs.REGISTRY if not k.persisted]
    assert len(session) == 4
    for k in session:
        assert k.note, f"{k.name} claims to be session-scoped without saying why"


def test_defaults_match_what_ij1_serves_with_no_prefs_file():
    assert prefs.get(prefs.ROICOLOR) == (255, 255, 0)
    assert prefs.get(prefs.USE_INVERTING_LUT) is False
    assert prefs.get(prefs.DO_SCALING) is True          # hard-coded true, :15
    assert prefs.get(prefs.AUTO_CONTRAST) is False
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 0    # 0 = autoscaling


def test_a_session_set_is_visible_and_a_reset_undoes_it():
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 12
    prefs.reset()
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 0


def test_the_registry_reads_no_file():
    """Whether PyFiji reads ~/.imagej/IJ_Prefs.txt is still an open question on
    the map, so this module must not have quietly answered it."""
    assert not hasattr(prefs, "load")
    assert not hasattr(prefs, "save")


def test_the_legal_16bit_ranges_are_ij1s():
    """ImagePlus.setDefault16bitRange, :3193-3197 — anything else falls back to
    0 rather than raising, so 11 is not a range."""
    from pyfiji.ij1.image_plus import LEGAL_16BIT_RANGES
    assert LEGAL_16BIT_RANGES == (0, 8, 10, 12, 14, 15, 16)
    assert 11 not in LEGAL_16BIT_RANGES
