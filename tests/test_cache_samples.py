"""`Cache Sample Images ` — and why an empty observable is not a passing grade.

**This row's observable is `-`.** #43's effect reference measured what every one of
Fiji's 422 commands changes, and this row changes nothing it has a column for: no
image opens, no window appears, no title changes, no preference moves. So the
evidence that reaches this file cannot be *"the observable matched"* — there is none
to match, and a test that asserted the absence would be asserting that nothing
happened, which is also what a completely broken implementation does.

What **is** the evidence, in the three parts #48 decomposes the row into:

1. **The name list.** `getSampleImageNames` (`URLOpener.java:185-204`) walks the live
   submenu and reduces 45 rows to 36 names by three subtractions. Asserted against
   the committed inventory — `docs/wayfinder/open-samples-menu.tsv`, written by a
   Fiji that had the real menu up — with **no network at all**.
2. **The URL arithmetic.** `imageURL` (`:108-110`) is the `images.location`
   preference plus the name, unless the name already carries a scheme. All 36
   asserted, which covers both branches: 30 relative and 6 absolute.
3. **The bytes.** 36 files in the git-ignored build tree, verified against a
   committed table of label, argument, byte count and SHA-256. The download loop
   itself (`:152-183`) has no observable either; what it has is a *result*, and the
   result is checkable.

**ij1 has no existence check in that loop** (`:166-181`), so clicking the row twice
re-downloads 63.0 MiB. Reproduced, and stated here because a reimplementation that
quietly skipped existing files would be *better* software and a worse transcription —
ADR 0005 makes the running Fiji the target.

**Absent bytes fail by name; they never skip.** A skip here is a green tick that
measured nothing. The contrast is `test_zproject_reference.py`'s one deliberate skip,
which guards a folder that exists on one teammate's machine — a property of the
*machine*, unfixable from here. Missing samples are fixable: the fixture fetches what
it lacks, and only fails — naming the file and the tool that fixes it — when the
fetch fails too.
"""
from __future__ import annotations

import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import fiji_rows
import samples_survey as ss

from pyfiji.ij1 import executer, menus, prefs, url_opener

SUBMENU = "File > Open Samples"


@pytest.fixture()
def _fiji_rows(app):
    """The rows an install adds to `File ▸ Open Samples`, **built** — `tests/fiji_rows.py`.

    This file asserts all **36** sample rows, and six of them come from the install rather
    than from `IJ_Props.txt`: five out of `plugins/Samples_-2.0.3.jar` and
    `plugins/TopoJ_-2.0.1.jar`, and `Tracks for TrackMate (807K)` through `fiji_hooks`'
    class-path sweep instead — a distinction the docstring got wrong until
    [#236](https://github.com/aseeber/PyFiji/issues/236) could read the manifest. #68
    deleted the hand-written table that stood in for those jars, so a bare tree has 30 —
    which is what ij1 shows with no `plugins/` too, and what `cacheSampleImages` would cache
    there.

    **This used to replay the thirteen out of the same file the assertions compare
    against**, which made six of `test_the_thirtysix_names_are_the_arguments_fiji_itself_held`'s
    36 elements vacuous: the fixture wrote the TSV's own `entry` cell into
    `get_commands()` and the expected side re-read that column. The window reads them out of
    the jars, so both sides are independent and all 36 are a comparison.
    """
    fiji_rows.needs_install()
    win = fiji_rows.build()
    yield win
    win.close()
    win.deleteLater()


DIGESTS = ss.read_digests()


@pytest.fixture(scope="session")
def samples():
    """The 36 files in the build tree, topped up if any are missing.

    **Not `cache_sample_images`**, deliberately: that method has no existence check
    and would re-fetch 63.0 MiB every session one file went astray. This fetches only
    what is absent, through the same `download` transcription, and returns
    `label -> reason` for whatever it failed to get so the per-file test can say why.

    Session-scoped so the top-up happens once for all 36 assertions.
    """
    ss.SAMPLES.mkdir(parents=True, exist_ok=True)
    failures = {}
    for row in DIGESTS:
        path = ss.SAMPLES / row["file"]
        if ss.matches(path, row) is None:
            continue
        try:
            data = ss.fetch(row["url"])
        except Exception as e:
            failures[row["label"]] = f"fetch failed: {type(e).__name__}: {e}"
            continue
        path.write_bytes(data)
    return failures


def measured_entries():
    """label -> `entry`, for every row of the committed inventory that has one.

    The `entry` column is `Menus.getCommands()`' value as the running Fiji held it,
    which makes this file the only place PyFiji has ij1's own command string for the
    five `.ijm` rows — see `test_the_quote_split_drops_a_macro_row`.
    """
    return {row["label"]: row["entry"]
            for row in ss.read_menu() if row["entry"]}


# ---------------------------------------------------------------------------
# 1. The name list — no network
# ---------------------------------------------------------------------------

def test_the_walk_reduces_fortyfive_rows_to_thirtysix_names(_fiji_rows):
    """45 - 3 separators - 1 cache row - 5 macro rows = 36.

    The arithmetic is worth writing out because every term was wrong somewhere: #45
    and #47 both said there were **no** separators (there are three, #47), and both
    credited Fiji with twelve rows by counting `Cache Sample Images `, which is
    ij1's own (`Menus.java:116`).
    """
    rows = menus.menu_rows(SUBMENU)
    assert len(rows) == 45
    assert rows.count("-") == 3
    assert len(url_opener.sample_image_names()) == 36


def test_the_thirtysix_names_are_the_arguments_fiji_itself_held(_fiji_rows):
    """Against the committed inventory's `entry` column, which is the measurement.

    Not against `menus.py`'s tables, which would make the transcription its own
    judge: the inventory was written by a Fiji with the real submenu on screen, so
    the argument strings here are the ones `Menus.getCommands()` actually held.
    """
    entries = measured_entries()
    expected = []
    for row in ss.read_menu():
        entry = entries.get(row["label"], "")
        if not entry.startswith("ij.plugin.URLOpener("):
            continue
        arg = entry.split('"')[1]
        if arg == "cache":
            continue
        expected.append(arg)
    assert url_opener.sample_image_names() == expected
    assert len(expected) == 36


def test_the_three_separators_go_by_shape_and_not_by_name(_fiji_rows):
    """`:193` skips on `getActionListeners().length == 0`, with ij1's own hedge —
    `// separator?` — as the comment. It is **not** a label comparison.

    PyFiji's row is a string, so the separator *is* `"-"` and the test cannot be the
    same test. What can be asserted is that the walk drops them and that they never
    reach the parse — a name of `"-"` would be a URL of
    `http://imagej.net/images/-`, which is the failure this guards.
    """
    assert "-" not in url_opener.sample_image_names()
    assert not any(name.endswith("/-") for name in url_opener.image_urls())


def test_the_cache_row_is_dropped_by_substring_so_the_trailing_space_is_moot(_fiji_rows):
    """`:195` is `label.contains("Cache Sample Images")`, not an equality.

    The label on screen ends in a space and that space is load-bearing elsewhere —
    `Menus.getCommands()` is keyed by exact menu text — but not here, and asserting
    both halves is what says so: the row is in the menu under its spaced name, and
    absent from the names under either spelling.
    """
    assert "Cache Sample Images " in menus.menu_rows(SUBMENU)
    names = url_opener.sample_image_names()
    assert "cache" not in names
    assert not any("Cache" in name for name in names)


def test_the_quote_split_drops_a_macro_row():
    """`:198-200` — `command.split("\\"")` must yield exactly 3 fields.

    **DECLARED DIVERGENCE, and this test is where it is paid for.** In ij1 the five
    `.ijm` rows fall out *here*, at the parse: their command value is
    `script:File/Open_Samples/Spirals_.ijm`, which carries no quotes at all, so the
    split yields 1 field. In PyFiji they fall out one guard earlier, at `:197` — no
    entry in the command table — because no props value and no measured class backs a
    row whose command is a macro file, and #47 deliberately left them silent rather
    than invent one.

    So the parse guard is live code that cannot fire from `sample_image_names()`
    today. Rather than leave it uncovered, it is fed the values Fiji itself held for
    those five rows, out of the committed inventory.
    """
    entries = measured_entries()
    macros = [v for v in entries.values() if v.startswith("script:")]
    assert len(macros) == 5
    for command in macros:
        assert url_opener.sample_name(command) is None
    # And the shape that does parse, for contrast.
    assert url_opener.sample_name('ij.plugin.URLOpener("blobs.gif")') == "blobs.gif"


def test_the_walk_needs_no_qt_and_no_network(monkeypatch, _fiji_rows):
    """The names come off `menus`' own tables, so nothing here opens a socket.

    Criterion 2 asks for the assertion *"with no network access in the test"*, which
    is only worth stating if something could have opened one. `sample_image_names`
    sits one call below `image_url`, and a transcription that resolved the URL while
    enumerating would have made every later test network-bound.
    """
    def refuse(*args, **kwargs):
        raise AssertionError("sample_image_names opened a connection")

    monkeypatch.setattr(url_opener.plugin_installer, "urlopen", refuse)
    assert len(url_opener.sample_image_names()) == 36


# ---------------------------------------------------------------------------
# 2. The URL arithmetic
# ---------------------------------------------------------------------------

def test_the_images_location_is_read_and_not_written_down():
    """Criterion 4. `Prefs.load:329` reads it out of the props file; `IJ_Props.txt:437`
    is the value, and #47 measured the running Fiji holding exactly it.
    """
    assert prefs.get_images_url() == "http://imagej.net/images/"
    assert prefs.props()["images.location"] == prefs.get_images_url()
    assert ss.quirk("images.location") == prefs.get_images_url()


def test_all_thirtysix_urls_cover_both_branches(_fiji_rows):
    """Criterion 3. `:109` is one ternary and both arms are exercised by the data:
    thirty relative names take the concatenation, six absolute ones take themselves.
    """
    urls = url_opener.image_urls()
    assert len(urls) == 36
    prefix = prefs.get_images_url()
    relative = [u for u in urls if u.startswith(prefix)]
    absolute = [u for u in urls if not u.startswith(prefix)]
    assert len(relative) == 30
    assert len(absolute) == 6
    assert sorted(absolute) == [
        "http://fiji.sc/samples/FakeTracks.tif",
        "http://fiji.sc/samples/Sintered_Alumina.tif.zip",
        "http://imagej.net/media/centipede-drawing.jpg",
        "http://imagej.net/media/centipede-mivart.png",
        "http://samples.fiji.sc/_malaria_parasites.tif",
        "http://samples.fiji.sc/first-instar-brain.zip",
    ]


def test_the_scheme_test_is_index_greater_than_zero_not_at_least_zero():
    """`:109` is `indexOf("://")>0`, and the `>` is transcribed rather than tidied.

    A name that *starts* with `://` reports index 0, fails the test and gets the
    preference glued in front of it. No sample is shaped that way, so this is a
    defect with no consequence — which is exactly the kind ADR 0005 says to
    reproduce, because the alternative is a reimplementation that diverges where
    nobody is looking.
    """
    assert url_opener.image_url("://odd") == prefs.get_images_url() + "://odd"
    assert url_opener.image_url("h://odd") == "h://odd"


def test_the_measured_urls_are_the_ones_the_digest_table_recorded(_fiji_rows):
    """The table is the fixture's judge, so its URL column has to be this arithmetic.

    Otherwise the bytes could be verified against a digest fetched from somewhere
    else entirely and every test below would still pass.
    """
    assert [row["url"] for row in DIGESTS] == url_opener.image_urls()


# ---------------------------------------------------------------------------
# 3. The download loop, over a stubbed transport
# ---------------------------------------------------------------------------

def imagej_at(monkeypatch, path):
    """Point `IJ.getDirectory("imagej")` at `path` — **both rungs, not one**.

    `prefs.imagej_dir` walks four rungs and only two of them can answer here: rung 1 is
    `Menus.getImageJPath()` and rung 2 is `Prefs.ImageJDir`. Setting rung 2 alone was enough
    while every test in this file built the bare tree, because nothing had ever run
    `setup_plugins_and_macros_paths` against an install and rung 1 was `None`.

    Since [#236](https://github.com/aseeber/PyFiji/issues/236) the fixture builds a window
    against `C:\\Utility\\Fiji.app`, so rung 1 answers first and six tests wrote their
    samples into the install's directory rather than into `tmp_path` — visibly, as a
    `FileNotFoundError` on a `tmp_path/samples` nobody had made. Setting both is not a
    workaround: `prefs.imagej_dir`'s own docstring argues the two rungs agree by
    construction, since every arm of `setupPluginsAndMacrosPaths` that assigns `ImageJPath`
    derives it from `getHomeDir()`. This is that identity, held by hand.
    """
    monkeypatch.setattr(prefs, "_imagej_dir", str(path))
    monkeypatch.setattr(menus, "_imagej_path", str(path) + os.sep)


def test_the_cache_goes_beside_the_imagej_directory(tmp_path, monkeypatch, _fiji_rows):
    """`:156` — `IJ.getDirectory("imagej")+"samples"`, which is #46's one notion.

    Both halves matter: the directory is created (`:157-164`) and the file lands
    under its **basename**, so an absolute argument does not write a nested tree.
    """
    imagej_at(monkeypatch, tmp_path)
    got = {}

    def fake_download(url, name):
        got[url] = name
        return b"x" * 7

    monkeypatch.setattr(url_opener.plugin_installer, "download", fake_download)
    url_opener.cache_sample_images()

    samples = tmp_path / "samples"
    assert samples.is_dir()
    assert len(list(samples.iterdir())) == 36
    assert (samples / "blobs.gif").read_bytes() == b"x" * 7
    assert (samples / "_malaria_parasites.tif").exists()
    # `download(url, null)` — the second argument is what suppresses its own status
    # line, so the only status this row shows is the loop's own `i+1/n`.
    assert set(got.values()) == {None}


def test_a_second_click_downloads_everything_again(tmp_path, monkeypatch, _fiji_rows):
    """`:166-181` has **no existence check**, so 63.0 MiB arrives twice.

    Faithful, deliberate, and the module docstring says so out loud. This test is
    the tripwire against a later tidy-up: a `if f.exists(): continue` would make
    PyFiji quietly better than Fiji, which is the one thing ADR 0005 rules out.
    """
    imagej_at(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(url_opener.plugin_installer, "download",
                        lambda url, name: calls.append(url) or b"y")
    url_opener.cache_sample_images()
    url_opener.cache_sample_images()
    assert len(calls) == 72


def test_a_download_that_fails_is_skipped_and_the_rest_continue(tmp_path,
                                                               monkeypatch,
                                                               _fiji_rows):
    """`:170` — `if (data==null) continue`. One 404 does not abort the other 35."""
    imagej_at(monkeypatch, tmp_path)

    def fake_download(url, name):
        return None if url.endswith("blobs.gif") else b"z"

    monkeypatch.setattr(url_opener.plugin_installer, "download", fake_download)
    url_opener.cache_sample_images()
    samples = tmp_path / "samples"
    assert not (samples / "blobs.gif").exists()
    assert len(list(samples.iterdir())) == 35


def test_escape_breaks_the_loop_and_beeps(tmp_path, monkeypatch, _fiji_rows):
    """`:179-180` — `if (IJ.escapePressed()) {IJ.beep(); break;}`.

    Escape during the third download: three files written, one beep, and the loop stops
    rather than fetching the other 33. #32 established that escape is polled where ij1
    polls it and not wherever is convenient.
    """
    imagej_at(monkeypatch, tmp_path)
    beeps = []
    monkeypatch.setattr(url_opener.IJ, "beep", lambda: beeps.append(1))
    calls = []

    def fake_download(url, name):
        calls.append(url)
        if len(calls) == 3:
            url_opener.IJ.set_escape_pressed()
        return b"q"

    monkeypatch.setattr(url_opener.plugin_installer, "download", fake_download)
    url_opener.cache_sample_images()
    assert len(calls) == 3
    assert len(list((tmp_path / "samples").iterdir())) == 3
    assert beeps == [1]


def test_escape_on_the_last_sample_still_beeps(tmp_path, monkeypatch, _fiji_rows):
    """**Where the poll SITS is observable in exactly one place, and this is it.**

    A mutation that moved the poll from the end of the loop body (`:179`) to the top
    passed all 102 tests, and it took a while to see why: the two positions are
    adjacent, so nothing can happen between them. Escape raised during iteration *k*
    is seen at the end of *k* one way and at the top of *k+1* the other, and either
    way iteration *k*'s file is already written. `IJ.resetEscape()` at `:165` closes
    the one remaining gap by clearing a flag that arrived set, so a top-of-body poll
    on the first iteration cannot fire either.

    The mutant is **equivalent except on the last sample**. Escape raised during
    iteration 35 of 36: ij1's end-of-body poll fires, beeps and breaks out of a loop
    that was about to end anyway; a top-of-body poll never runs again, so the beep
    never happens. So the beep is the whole observable, and 36 samples in, it is the
    only thing that says the poll is where ij1 put it.
    """
    imagej_at(monkeypatch, tmp_path)
    beeps = []
    monkeypatch.setattr(url_opener.IJ, "beep", lambda: beeps.append(1))
    calls = []

    def fake_download(url, name):
        calls.append(url)
        if len(calls) == 36:
            url_opener.IJ.set_escape_pressed()
        return b"q"

    monkeypatch.setattr(url_opener.plugin_installer, "download", fake_download)
    url_opener.cache_sample_images()
    assert len(calls) == 36
    assert len(list((tmp_path / "samples").iterdir())) == 36
    assert beeps == [1]


def test_reset_escape_comes_before_the_loop(tmp_path, monkeypatch, _fiji_rows):
    """`:165` — a stale escape from a previous command must not kill this one.

    Asserted by leaving the flag set on the way in: without `resetEscape` the very
    first poll would break and one file would be written instead of 36.
    """
    imagej_at(monkeypatch, tmp_path)
    monkeypatch.setattr(url_opener.plugin_installer, "download",
                        lambda url, name: b"w")
    url_opener.IJ.set_escape_pressed()
    url_opener.cache_sample_images()
    assert len(list((tmp_path / "samples").iterdir())) == 36


def test_a_directory_that_cannot_be_made_reports_and_returns(tmp_path, monkeypatch):
    """`:158-164` — `mkdir`, singular, then `IJ.error` and **return**, not raise.

    `mkdir` and not `mkdirs`: a missing parent is a failure rather than a tree ij1
    builds for you. Modelled by pointing the ImageJ directory at a path whose parent
    does not exist.
    """
    imagej_at(monkeypatch, tmp_path / "absent" / "deeper")
    errors = []
    monkeypatch.setattr(url_opener.IJ, "error",
                        lambda title, msg=None: errors.append((title, msg)))
    monkeypatch.setattr(url_opener.plugin_installer, "download",
                        lambda url, name: pytest.fail("reached the loop"))
    url_opener.cache_sample_images()
    assert len(errors) == 1
    # One argument, so ij1's own dialog title is `"ImageJ"` and the whole text is the
    # message — `IJ.error(String)` rather than `IJ.error(String, String)`, which is
    # what `plugin_installer.download` uses.
    assert "Unable to create directory" in errors[0][0]
    assert errors[0][1] is None


# ---------------------------------------------------------------------------
# 3b. `PluginInstaller.download`, over a stubbed connection
# ---------------------------------------------------------------------------
# The loop above stubs this out, so without these the transcription of
# `PluginInstaller.java:152-198` would be asserted only by the 36 real files — which
# exercise one path through it and neither of the two defects it reproduces.

class FakeResponse:
    """Enough of `HTTPResponse` for `download`: `length`, `read(n)`, `close()`.

    `length` is `getContentLength()`'s answer — `None` where Java returns -1, which is
    what `urlopen` gives for a chunked reply.
    """

    def __init__(self, data, length=..., chunk=None):
        self.data = data
        self.length = len(data) if length is ... else length
        self.chunk = chunk
        self.pos = 0
        self.closed = False

    def read(self, n):
        n = min(n, self.chunk) if self.chunk else n
        out = self.data[self.pos:self.pos + n]
        self.pos += len(out)
        return out

    def close(self):
        self.closed = True


def stub_response(monkeypatch, response):
    monkeypatch.setattr(url_opener.plugin_installer, "urlopen",
                        lambda url, *a, **k: response)
    return response


def test_download_returns_the_bytes_and_closes_the_stream(monkeypatch):
    """The ordinary path, and `:181`'s close — which is inside the `try`, so it is
    skipped on failure. Reading in several passes is the normal case rather than the
    exception: `:172-176` loops until `n` reaches the content length."""
    response = stub_response(monkeypatch, FakeResponse(b"0123456789", chunk=3))
    assert url_opener.plugin_installer.download("http://x/y.tif", None) == b"0123456789"
    assert response.closed


def test_a_short_read_returns_a_zero_padded_buffer(monkeypatch):
    """**DEFECT REPRODUCED.** `:170` allocates `new byte[len]` from the header and
    `:174-175` breaks when the stream ends early, so a truncated transfer comes back
    full-length with zeros on the end and the caller cannot tell.

    Faithful and worth an assertion, because the tidy version — returning what actually
    arrived — is what a reimplementation writes by default. Here a server that promises
    10 bytes and sends 4 yields `b"abcd"` plus six zeros.
    """
    stub_response(monkeypatch, FakeResponse(b"abcd", length=10))
    assert url_opener.plugin_installer.download("http://x/y", None) == b"abcd" + b"\0" * 6


def test_an_unknown_length_allocates_fifty_megabytes_and_trims(monkeypatch):
    """`:165-166` and `:192-197` — the other side of that allocation.

    With no `Content-Length` ij1 allocates `maxLength` (50 MB) and then copies down to
    what arrived, so the padding above cannot happen on this path. `MAX_LENGTH` reads
    like a cap on the transfer and is nothing of the kind, which is why it is
    transcribed under ij1's own name.
    """
    stub_response(monkeypatch, FakeResponse(b"xyz", length=None))
    assert url_opener.plugin_installer.download("http://x/y", None) == b"xyz"
    assert url_opener.plugin_installer.MAX_LENGTH == 52428800


def test_a_failure_reports_through_a_dialog_and_returns_none(monkeypatch):
    """`:182-188` — never raises, which is what lets the caller's `if (data==null)
    continue` be the whole of its error handling.

    **The message text is a declared divergence and the assertion says which part is
    which.** `:183`'s `""+e` is `Throwable.toString()`, so ij1 gets a *fully qualified*
    class name (`java.io.FileNotFoundException`) where Python has only `OSError`. What is
    reproduced is the shape: class name, colon, message, and `:184-185`'s append of the
    URL when the text does not already carry one — so every failure dialog names its file
    exactly once. A review caught `str(e)` alone here, which dropped the class name and
    made that guard fire on different inputs than ij1's.
    """
    def boom(url, *a, **k):
        raise OSError("host unreachable")

    monkeypatch.setattr(url_opener.plugin_installer, "urlopen", boom)
    errors = []
    monkeypatch.setattr(url_opener.IJ, "error",
                        lambda title, msg=None: errors.append((title, msg)))
    assert url_opener.plugin_installer.download("http://x/y.tif", None) is None
    assert errors[0][0] == "Plugin Installer"
    assert errors[0][1] == "OSError: host unreachable\n   http://x/y.tif"


def test_a_failure_whose_text_already_names_the_url_is_not_doubled(monkeypatch):
    """The other half of `:184-185`. ij1's `FileNotFoundException` carries the URL, so
    the guard exists to stop it appearing twice — and urllib's messages usually do not,
    which is why this branch is exercised deliberately rather than incidentally."""
    def boom(url, *a, **k):
        raise OSError("cannot reach http://x/y.tif")

    monkeypatch.setattr(url_opener.plugin_installer, "urlopen", boom)
    errors = []
    monkeypatch.setattr(url_opener.IJ, "error",
                        lambda title, msg=None: errors.append((title, msg)))
    url_opener.plugin_installer.download("http://x/y.tif", None)
    assert errors[0][1] == "OSError: cannot reach http://x/y.tif"


def test_the_progress_bar_is_filled_on_both_paths(monkeypatch):
    """`:188-190` — `IJ.showProgress(1.0)` is in the `finally`, so a failed download
    does not leave the bar part-full."""
    def boom(url, *a, **k):
        raise OSError("nope")

    monkeypatch.setattr(url_opener.plugin_installer, "urlopen", boom)
    monkeypatch.setattr(url_opener.IJ, "error", lambda *a, **k: None)
    url_opener.IJ.progress.clear()
    url_opener.plugin_installer.download("http://x/y", None)
    assert url_opener.IJ.progress[-1] == 1.0


def test_the_name_argument_is_a_flag_and_the_cache_passes_none(monkeypatch):
    """`:167-168`, `:177-178` and `:191` are all guarded on `name!=null`, and
    `cacheSampleImages` hands `null` (`URLOpener.java:169`).

    So the only status line the row ever shows is its own `i+1/n (name)`. Asserted from
    both sides: with a name there are status lines, without one there are none — and the
    progress bar is reported either way (`:179`).
    """
    stub_response(monkeypatch, FakeResponse(b"q" * 2048, chunk=1024))
    url_opener.IJ.statuses.clear()
    url_opener.plugin_installer.download("http://x/dir/y.tif", None)
    assert url_opener.IJ.statuses == []

    stub_response(monkeypatch, FakeResponse(b"q" * 2048, chunk=1024))
    url_opener.IJ.statuses.clear()
    url_opener.plugin_installer.download("http://x/dir/y.tif", "y.tif")
    assert url_opener.IJ.statuses[0] == "Downloading /dir/y.tif"
    assert "Downloading y.tif (1/2k)" in url_opener.IJ.statuses
    assert url_opener.IJ.statuses[-1] == ""


def test_url_file_is_the_path_and_the_query(monkeypatch):
    """`URL.getFile()`, reached only by the branch above. None of the 36 sample URLs
    carries a query, so the second half is transcription rather than need."""
    assert url_opener.plugin_installer.url_file("http://x/a/b.gif") == "/a/b.gif"
    assert url_opener.plugin_installer.url_file("http://x/a/b.gif?v=2") == "/a/b.gif?v=2"


# ---------------------------------------------------------------------------
# 4. The row on the menu
# ---------------------------------------------------------------------------

def test_the_row_no_longer_refuses():
    """Criterion 1's second half. It was `NotBuilt` naming
    `ij.plugin.URLOpener("cache")` after #47; it is the real thing now.
    """
    factory, arg = executer.COMMANDS["Cache Sample Images "]
    assert factory is url_opener.URLOpener
    assert arg == "cache"


def test_the_one_arm_of_the_plugin_still_refusing_names_the_interpreter(monkeypatch):
    """`URLOpener.run` is a four-way branch (`:27-32`, `:64-105`) and all four arms are now
    built; the `StartupMacros.txt` arm delegates to `MacroInstaller.install`."""
    import io
    import urllib.request

    from pyfiji.ij1 import macro_installer

    installed = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    monkeypatch.setattr(
        urllib.request, "urlopen", lambda url, timeout=30: _Resp(b"macro \"Hi\" { }\n"))
    monkeypatch.setattr(
        macro_installer.MacroInstaller, "install", lambda self, text: installed.append(text))
    url_opener.URLOpener().run("http://x/StartupMacros.txt")
    assert installed == ['macro "Hi" { }\n']


def test_the_empty_argument_reaches_the_dialog_rather_than_a_refusal(monkeypatch):
    """#56. `File ▸ Import ▸ URL...`'s whole half of the class — see
    `tests/test_import_url.py` for what it does; here, only that it is no longer a gap."""
    from pyfiji.ij1 import browser_launcher, macro

    # `_url` is a **static** (`URLOpener.java:18`), so it has to go back: without this the
    # URL typed here reached five tests in `test_import_url.py`, which is the row's own
    # session memory working across files it was never meant to cross.
    saved = url_opener._url
    launched = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run", lambda self, url: launched.append(url))
    macro.set_options("url=[http://example.com/page.html]")
    try:
        url_opener.URLOpener().run("")
        assert launched == ["http://example.com/page.html"]
    finally:
        macro.set_options(None)
        url_opener._url = saved


def test_the_registry_still_answers_every_image_row(_fiji_rows):
    """#47's guarantee, re-asserted because each ticket moves one row out of it.

    Thirty-six image rows plus the cache row: **37 entries and 37 that run**, since #60
    took the last two. The guarantee has not changed shape — it is that no row is
    registered to something that cannot answer it — but the way it can now fail has: for
    the first time there is no refusal left to lose, so what this counts is that every one
    of the 37 is registered *and* that none of them is a refusal class.

    The refusal count went 25 (#47) → 20 (#52) → 18 (#55) → 2 (#57) → **0**, and it is read
    off `executer.OPEN_SAMPLES_GAPS` rather than written here, which is the discipline that
    comment history is the argument for.

    **Scoped to the image rows since [#236](https://github.com/aseeber/PyFiji/issues/236)**,
    which built the submenu instead of replaying it and so registered the five `.ijm` macro
    rows the replay had left silent. They are 42 of the 42 leaves rather than 37 now, and
    the five are `NeedsMechanism` naming a macro interpreter — which is a refusal, and
    counting it here would say #45's submenu had regressed when it has not moved.
    `tests/test_open_samples.py` owns the macros' half of the partition.
    """
    macros = {label for label, (factory, _arg) in executer.COMMANDS.items()
              if factory is executer.NeedsMechanism}
    rows = [r for r in menus.menu_rows(SUBMENU) if r != "-" and r not in macros]
    registered = [r for r in rows if r in executer.COMMANDS]
    assert len(registered) == 37
    refusing = [label for label in registered
                if executer.COMMANDS[label][0] in
                (executer.NotBuilt, executer.NeedsMechanism)]
    assert refusing == []
    assert len(executer.OPEN_SAMPLES_GAPS) == len(refusing)
    # And the five that are excluded are exactly the macros, not a row that has quietly
    # acquired a refusal: 42 leaves, 37 image rows, 5 interpreters.
    assert len([r for r in menus.menu_rows(SUBMENU) if r != "-"]) == 42
    assert len([r for r in menus.menu_rows(SUBMENU) if r in macros]) == 5


# ---------------------------------------------------------------------------
# 5. The bytes
# ---------------------------------------------------------------------------

def test_the_digest_table_covers_every_sample_once(_fiji_rows):
    labels = [row["label"] for row in DIGESTS]
    assert len(labels) == 36
    assert len(set(labels)) == 36
    assert [row["argument"] for row in DIGESTS] == url_opener.sample_image_names()
    for row in DIGESTS:
        assert len(row["sha256"]) == 64
        assert int(row["bytes"]) > 0


def test_the_table_totals_the_size_that_kept_it_out_of_the_repository():
    """**63.0 MiB, not the 24.1 MB three tickets claim** — measured, and #48 says both.

    #45 and #48 each give two figures: *"24.1 MB against a 6.3 MB repository"* in the
    fixture paragraph and *"re-downloads 64 MB"* a few lines away. The second is the
    right one. The 36 files total 66,067,704 bytes, which is 63.0 MiB, against
    `samples_survey.TRACKED_BYTES` of tracked content — so the samples are larger than the
    repository, not the fraction "24.1 MB" would have made them, and ADR 0012's refusal of
    a 15.1 MB dependency carries further than the ticket thought rather than less far.

    **The multiple is deliberately not written down here.** It used to say *"eleven times
    the repository"*, which was 63.0/5.8 when #48 measured it and 63.0/7.66 by
    [#58](https://github.com/aseeber/PyFiji/issues/58) — a derived figure that goes stale
    whenever either term moves, in the one place a reader would trust it most. The
    numerator is pinned below and the denominator has its own test — in
    `tests/test_tracked_size.py`, since
    [#117](https://github.com/aseeber/PyFiji/issues/117) gave the ratchet around it a
    pre-commit hook and a home. The ratio is left to be computed rather than remembered.

    **~~*"several times the repository"*~~ WAS THE SAME MISTAKE WITH THE DIGITS REMOVED**
    ([#630](https://github.com/aseeber/PyFiji/issues/630)). That landing crossed
    `tools/tracked_size.py`'s band and re-measured `TRACKED_BYTES` at 56,652,998, which puts
    the ratio at **1.17** — so the sentence above was false, and so were the same claim in
    `samples_survey`'s module docstring and *"an order of magnitude smaller"* in
    `ij1/url_opener.py`. The paragraph above solved the staleness of the **number** and the
    three places that quoted it then wrote a **magnitude**, which goes stale by exactly the
    same mechanism and is harder to notice because it does not look like a measurement. All
    three now give both measured figures and no multiple, which is what *"left to be
    computed"* has to mean if it is to mean anything.

    Pinned exactly rather than as a range: it is a property of 36 files whose digests
    are committed beside it, so a wobble here means one of them changed upstream and
    that is a finding, not a tolerance.
    """
    assert sum(int(row["bytes"]) for row in DIGESTS) == 66_067_704


def test_the_table_says_what_agreed_with_it():
    """CONTEXT.md's **thirty-first** caution, applied to the asset this ticket added.

    A digest table written from the bytes it certifies has agreed with nothing on its
    own: it can only say *the bytes I downloaded are the bytes I downloaded*. What breaks
    the circle here is the 36 files ij1's own `Cache Sample Images ` left in the team's
    install the day before, and all 36 match — so that fact travels **in the asset**,
    beside the digits, rather than in a findings document a later reader may not open.
    """
    assert ss.env("WHAT AGREED WITH THIS TABLE") == "36/36 identical"
    assert ss.env("total bytes") == str(sum(int(r["bytes"]) for r in DIGESTS))
    assert ss.env("relative vs absolute arguments") == "30 relative, 6 already absolute"


def test_a_cross_check_that_found_nothing_does_not_exit_zero(tmp_path, capsys):
    """**Found by review, and it is the failure the pane exists to refuse.**

    `pane_check`'s cross-check read `return 1 if differ else 0`, counting only digest
    *mismatches* — so an install with no `samples/` files at all printed its absences and
    exited 0. A cross-check that measured nothing must not read like one that agreed.

    Three outcomes, all asserted: no flag is *not run* and exits 0 (an omission the pane
    announces), an empty install fails, and a wrong file fails.
    """
    assert ss.pane_check(None) == 0
    assert "not run" in capsys.readouterr().out

    empty = tmp_path / "install"
    (empty / "samples").mkdir(parents=True)
    assert ss.pane_check(str(empty)) == 1
    assert "0/36 identical" in capsys.readouterr().out

    (empty / "samples" / DIGESTS[0]["file"]).write_bytes(b"not the sample")
    assert ss.pane_check(str(empty)) == 1


def test_matches_is_the_one_comparison_all_three_readers_use(samples, tmp_path):
    """`ss.matches` — extracted because the same exists/length/digest question was
    written out three times, in both `--check` panes and in this file."""
    row = DIGESTS[0]
    missing = tmp_path / row["file"]
    assert ss.matches(missing, row) == "absent"
    missing.write_bytes(b"short")
    assert ss.matches(missing, row) == f"5 bytes, {row['bytes']} expected"
    missing.write_bytes(b"x" * int(row["bytes"]))
    assert ss.matches(missing, row) == "digest differs"
    assert ss.matches(ss.SAMPLES / row["file"], row) is None


@pytest.mark.parametrize("label", [row["label"] for row in DIGESTS])
def test_each_sample_on_disk_is_the_bytes_the_table_names(samples, label):
    """Fails by name, never skips — criterion 7.

    The `samples` fixture fetches what the build tree lacks and reports what it
    could not get; this then names the one file that is wrong or missing, which is
    the difference between a red suite you can act on and one that says
    *"36 files missing"*.
    """
    row = next(r for r in DIGESTS if r["label"] == label)
    why = ss.matches(ss.SAMPLES / row["file"], row)
    assert why is None, (
        f"{row['file']}: {why}. From {row['url']} — run "
        f"`python tools/samples_survey.py --fetch`. {samples.get(label, '')}")
