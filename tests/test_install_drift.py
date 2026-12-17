"""`tools/install_drift.py`'s `findings()` seam, over a synthetic install in `tmp_path`.

Never touches a real Fiji: every install here is built from a few bytes on disk.
"""
import hashlib
import os
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import install_drift as id_mod

INVENTORY_HEADER = ("menu\tpath\tidx\tdepth\tlabel\ttrailing\tkind\tn_items\tenabled\taccel\t"
                    "accel_shift\taccel_text\taction\tgenerator\tgenerator_by\tjar\tprops_key\t"
                    "props_value\tentry\tklass\targ\torigin\tiface\tsuper")
EXE_BYTES = b"fake launcher"


@pytest.fixture(autouse=True)
def _restore_globals():
    from pyfiji.ij1 import menus, prefs

    home, jars = prefs._imagej_dir, menus._jar_files
    yield
    if home is None:        # set_home_dir cannot put the unset state back
        prefs._imagej_dir = None
    else:
        prefs.set_home_dir(home)
    menus._jar_files = jars


def _inventory_row(label, jar):
    cols = [""] * 24
    cols[0], cols[1], cols[4], cols[6] = "Plugins", f"Plugins > {label}", label, "entry"
    cols[15] = f"plugins/{jar}"
    return "\t".join(cols)


def _build(tmp_path):
    """A clean install plus its three manifests; returns `(install, kwargs)`."""
    app = tmp_path / "Fiji.app"
    (app / "jars").mkdir(parents=True)
    (app / "plugins").mkdir()
    (app / "luts").mkdir()
    (app / "ImageJ-win64.exe").write_bytes(EXE_BYTES)
    (app / "jars" / "imagej-launcher-5.0.0.jar").write_bytes(b"x")
    with zipfile.ZipFile(app / "plugins" / "Demo_-1.0.jar", "w") as z:
        z.writestr("plugins.config", 'Plugins, "Demo", demo.Demo_\n')
    (app / "luts" / "Ramp_One.lut").write_bytes(b"\0" * 768)

    manifest = tmp_path / "env.tsv"
    manifest.write_text(
        "key\tvalue\nlauncher\tImageJ-win64.exe\n"
        f"launcher_bytes\t{len(EXE_BYTES)}\n"
        f"launcher_sha256_12\t{hashlib.sha256(EXE_BYTES).hexdigest()[:12]}\n"
        "launcher_jar\timagej-launcher-5.0.0.jar\n", encoding="utf-8")
    inventory = tmp_path / "inventory.tsv"
    inventory.write_text(INVENTORY_HEADER + "\n" + _inventory_row("Demo", "Demo_-1.0.jar") + "\n",
                         encoding="utf-8")
    listing = tmp_path / "luts.tsv"
    listing.write_text("# measured\nfilename\tlabel\nRamp_One.lut\tRamp One\n", encoding="utf-8")
    return app, {"manifest": manifest, "inventory": inventory, "listing": listing}


def test_lut_label_rule():
    assert id_mod.lut_label("Fixture_Ramp.lut") == "Fixture Ramp"
    assert id_mod.lut_label("fixture invert.lut") == "fixture invert"
    assert id_mod.lut_label("foo_bar baz.lut") == "foo_bar baz"


def test_clean_install_has_no_findings(tmp_path):
    app, kw = _build(tmp_path)
    assert id_mod.findings(app, **kw) == []


@pytest.mark.parametrize("arg", ["absent", None])
def test_missing_install(tmp_path, arg):
    path = None if arg is None else tmp_path / arg
    got = id_mod.findings(path)
    assert len(got) == 1 and got[0].startswith("missing-install:")


def test_launcher_bytes_drift(tmp_path):
    app, kw = _build(tmp_path)
    (app / "ImageJ-win64.exe").write_bytes(EXE_BYTES + b"!")
    got = id_mod.findings(app, **kw)
    assert got and all(g.startswith("launcher: launcher ") for g in got)
    assert any("launcher_bytes" in g for g in got)


def test_launcher_missing_manifest(tmp_path):
    app, kw = _build(tmp_path)
    kw["manifest"] = tmp_path / "nope.tsv"
    got = id_mod.findings(app, **kw)
    assert got == ["launcher: no committed launcher identity at nope.tsv -- "
                   "run tools/launch_forms.py --parse"]


def test_gained_lut_and_jar(tmp_path):
    app, kw = _build(tmp_path)
    (app / "luts" / "Extra_Map.lut").write_bytes(b"\0" * 768)
    with zipfile.ZipFile(app / "plugins" / "New_-1.0.jar", "w") as z:
        z.writestr("plugins.config", 'Plugins, "Fresh", new.Fresh_\n')
    got = id_mod.findings(app, **kw)
    assert sorted(got) == sorted([
        "gained: 'Fresh' (jar New_-1.0.jar)",
        "gained: 'Extra Map' (lut Extra_Map.lut)",
    ])


def test_lost_lut_and_jar(tmp_path):
    app, kw = _build(tmp_path)
    (app / "luts" / "Ramp_One.lut").unlink()
    (app / "plugins" / "Demo_-1.0.jar").unlink()
    got = id_mod.findings(app, **kw)
    assert sorted(got) == sorted([
        "lost: 'Demo' (jar Demo_-1.0.jar)",
        "lost: 'Ramp One' (lut Ramp_One.lut)",
    ])


def test_main_requires_ijpath():
    with pytest.raises(SystemExit) as exc:
        id_mod.main(["--check"])
    assert exc.value.code == 2
